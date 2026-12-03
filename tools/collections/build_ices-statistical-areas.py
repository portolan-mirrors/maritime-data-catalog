#!/usr/bin/env python3
"""Build the `fisheries/ices-statistical-areas` collection end to end.

    python tools/collections/build_ices-statistical-areas.py [--refresh] [--skip-tiles]

Downloads the two ICES shapefile products and writes:

  staging/publish/fisheries/ices-statistical-areas/ices-statistical-areas.parquet
  staging/publish/fisheries/ices-statistical-areas/ices-statistical-areas-subdivided.parquet
  staging/publish/fisheries/ices-statistical-areas/ices-statistical-rectangles.parquet
  staging/publish/fisheries/ices-statistical-areas/ices-statistical-areas.pmtiles
  staging/publish/fisheries/ices-statistical-areas/ices-statistical-rectangles.pmtiles
  catalog/fisheries/ices-statistical-areas/{collection.json,README.md,AGENTS.md,styles/*.json}

The ICES GeoNetwork record carries no field descriptions, so the column meanings below come
from the ICES statistical-rectangle coding page (for the rectangles), from the record's own
abstract, and from FAO's area-code structure. Columns whose meaning ICES does not publish
say so. Every number in the generated docs is computed here.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
from marcommon import (  # noqa: E402
    PUBLIC_BASE, browser_url, catalog_dir, checksum, coll_path, download, gpio_sort,
    log as _log, match, pmtiles_layers, publish_dir, source_dir, step, style_doc, tmp_dir,
    tylertoo, write_collection, write_readme, write_style_files,
)
from fisheries_subdivide import MAX_VERTICES, subdivide_rows  # noqa: E402

ID = "ices-statistical-areas"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
RECTS = OUT / "ices-statistical-rectangles.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
RECT_PMTILES = OUT / "ices-statistical-rectangles.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

AREAS_URL = "https://gis.ices.dk/shapefiles/ICES_areas.zip"
RECTS_URL = "https://gis.ices.dk/shapefiles/ICES_StatRec_mapto_ICES_Areas.zip"
AREAS_SHP = "ICES_Areas_20160601_cut_dense_3857.shp"
RECTS_SHP = "StatRec_map_Areas_Full_20170124.shp"
RECORD = ("https://gis.ices.dk/geonetwork/srv/api/records/"
          "c784a0a3-752f-4b50-b02f-f225f6c815eb")
POLICY = "https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx"
# The bare `ices.dk` host serves the ICES homepage for this path; only the `www` host
# serves the policy. The GeoNetwork record itself links the bare host.
SF = "https://gis.ices.dk/sf/index.html"
STATREC_PAGE = "https://www.ices.dk/data/maps/Pages/ICES-statistical-rectangles.aspx"
MAPSERVER = ("https://gis.ices.dk/gis/rest/services/ICES_reference_layers/"
             "ICES_Areas/MapServer")
EMODNET = "https://ows.emodnet-humanactivities.eu/wfs"
ATTRIBUTION = "ICES Spatial Facility, ICES, Copenhagen."
FAO_README = "../fao-major-fishing-areas/README.md"
FAO_PARQUET = (f"{PUBLIC_BASE}/fisheries/fao-major-fishing-areas/"
               "fao-major-fishing-areas.parquet")

# The areas shapefile is EPSG:3857 (its own file name says so); the rectangles are
# EPSG:4326. Both become CRS84.
AREAS_CRS = "EPSG:3857"

RECT_LAYER = "ices-statistical-rectangles"

# Levels: ICES ships only the finest unit in each place, so the level is read from which of
# the code components the row fills. The names follow FAO's hierarchy, which the ICES record
# points at ("the divisions and subdivisions of FAO Major Fishing area 27").
LEVEL_SQL = """
    CASE WHEN "Unit" IS NOT NULL THEN 'UNIT'
         WHEN "SubDivisio" IS NOT NULL THEN 'SUBDIVISION'
         WHEN "Division" IS NOT NULL THEN 'DIVISION'
         WHEN "SubArea" IS NOT NULL THEN 'SUBAREA'
         ELSE 'MAJOR' END
"""
LEVEL_RANK = {"MAJOR": 1, "SUBAREA": 2, "DIVISION": 3, "SUBDIVISION": 4, "UNIT": 5}
RANK_SQL = """
    CASE WHEN "Unit" IS NOT NULL THEN 5
         WHEN "SubDivisio" IS NOT NULL THEN 4
         WHEN "Division" IS NOT NULL THEN 3
         WHEN "SubArea" IS NOT NULL THEN 2
         ELSE 1 END::INTEGER
"""


def log(msg):
    _log(ID, msg)


def connect():
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    return con


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def extract() -> tuple[Path, Path]:
    out = []
    for url, name, shp in ((AREAS_URL, "ICES_areas.zip", AREAS_SHP),
                           (RECTS_URL, "ICES_StatRec_mapto_ICES_Areas.zip", RECTS_SHP)):
        z = download(url, SRC / name)
        d = SRC / Path(name).stem
        d.mkdir(exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if "/" in n or ".." in n:
                    raise SystemExit(f"unexpected path in zip: {n}")
                zf.extract(n, d)
        out.append(d / shp)
    return out[0], out[1]


def build_areas(shp: Path) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.execute(f"""
        CREATE TEMP TABLE raw AS
        SELECT * EXCLUDE geom,
               ST_MakeValid(ST_Transform(geom, '{AREAS_CRS}', 'EPSG:4326',
                                         always_xy := true)) AS g
        FROM st_read('{shp.as_posix()}')
    """)
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    invalid_before = con.execute(f"""
        SELECT count(*) FROM st_read('{shp.as_posix()}') WHERE NOT ST_IsValid(geom)
    """).fetchone()[0]
    sql = f"""
    SELECT "Area_Full"                        AS area_full,
           "Area_27"                          AS area_27,
           "Major_FA"                         AS major_fa,
           "SubArea"                          AS subarea,
           "Division"                         AS division,
           "SubDivisio"                       AS subdivision,
           "Unit"                             AS unit,
           ({LEVEL_SQL})                      AS area_level,
           ({RANK_SQL})                       AS area_level_rank,
           "Major_FA" || '.' || "SubArea"     AS fao_subarea_code,
           "Area_km2"                         AS area_km2,
           "OBJECTID"                         AS objectid,
           "OBJECTID_1"                       AS objectid_1,
           ST_NPoints(g)                      AS vertex_count,
           ST_AsWKB(g)                        AS geometry
    FROM raw
    ORDER BY area_full
    """
    tmp = TMP / "areas.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check (areas): " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"areas in shapefile {n_raw}, written {n}, invalid before ST_MakeValid {invalid_before}")
    return {"rows_in": n_raw, "rows": n, "invalid_before": invalid_before}


SUBDIV_KEYS = ["area_full", "area_27", "major_fa", "subarea", "division", "subdivision",
               "unit", "area_level", "area_level_rank", "fao_subarea_code", "area_km2"]


def build_subdivided() -> dict:
    import pyarrow as pa
    import pyarrow.parquet as pq

    con = connect()
    cols = ", ".join(SUBDIV_KEYS)
    rows = con.execute(f"SELECT {cols}, geometry FROM '{PARQUET}'").fetchall()
    parts = subdivide_rows(rows, wkb_index=len(SUBDIV_KEYS))
    names = [*SUBDIV_KEYS, "part_index", "geometry"]
    table = pa.table({name: [r[i] for r in parts] for i, name in enumerate(names)})
    tmp = TMP / "subdiv.parquet"
    pq.write_table(table, tmp, compression="zstd")
    log("gpio check (subdivided): " + gpio_sort(tmp, SUBDIV, row_group_size=2048))
    tmp.unlink()
    stats = con.execute(f"""
        SELECT count(*), max(ST_NPoints(geometry)), round(avg(ST_NPoints(geometry)), 1)
        FROM '{SUBDIV.as_posix()}'""").fetchone()
    log(f"subdivided rows {stats[0]}, max vertices {stats[1]}, mean {stats[2]}")
    return {"rows": stats[0], "max_vertices": stats[1], "mean_vertices": stats[2]}


def build_rects(shp: Path) -> dict:
    con = connect()
    con.execute(f"""
        CREATE TEMP TABLE raw AS
        SELECT * EXCLUDE geom, ST_MakeValid(geom) AS g
        FROM st_read('{shp.as_posix()}')
    """)
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    sql = """
    SELECT "ICESNAME"                                  AS ices_name,
           substr("ICESNAME", 1, 2)                    AS rect_row,
           substr("ICESNAME", 3, 2)                    AS rect_column,
           "SOUTH"                                     AS south,
           "WEST"                                      AS west,
           "NORTH"                                     AS north,
           "EAST"                                      AS east,
           "stat_x"                                    AS centre_lon,
           "stat_y"                                    AS centre_lat,
           "AREA_KM2"                                  AS area_km2,
           "Area_27"                                   AS area_27,
           CASE WHEN "Area_27" IS NOT NULL THEN '27.' || "Area_27" END AS area_full,
           CASE WHEN "Area_27" IS NOT NULL
                THEN '27.' || split_part("Area_27", '.', 1) END       AS fao_subarea_code,
           CASE WHEN "Area_27" IS NOT NULL
                THEN split_part("Area_27", '.', 1) END               AS subarea,
           "AreasList"                                 AS areas_list,
           "Perc"                                      AS overlap_pct_list,
           "MaxPer"                                    AS max_overlap_pct,
           "RNDMaxPer"                                 AS max_overlap_pct_rounded,
           CASE WHEN "AreasList" IS NULL THEN 0
                ELSE len(str_split("AreasList", ', ')) END            AS area_count,
           CAST("ID" AS BIGINT)                        AS rect_id,
           "OBJECTID"                                  AS objectid,
           ST_AsWKB(g)                                 AS geometry
    FROM raw
    ORDER BY ices_name
    """
    tmp = TMP / "rects.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check (rectangles): " + gpio_sort(tmp, RECTS, row_group_size=2048))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{RECTS}'").fetchone()[0]
    log(f"rectangles in shapefile {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
AREA_PROPS = ["area_full", "area_27", "subarea", "division", "subdivision", "unit",
              "area_level", "area_level_rank", "fao_subarea_code", "area_km2"]
RECT_PROPS = ["ices_name", "rect_row", "rect_column", "area_27", "area_full", "subarea",
              "area_count", "max_overlap_pct_rounded", "area_km2"]


def build_tiles(f) -> dict:
    t = tylertoo(
        PARQUET, PMTILES, layer=ID, name="ICES statistical areas",
        description=(f"ICES statistical areas: {f['n']} division, subdivision and unit "
                     "polygons inside FAO major fishing area 27"),
        attribution=ATTRIBUTION, include=AREA_PROPS,
        extra=["--min-zoom", "0", "--feature-order", "area_level_rank:asc"],
        # Fixed, not `auto`: 66 large polygons make tylertoo's density estimate pick a
        # very low zoom, which loses the Baltic and Kattegat boundaries.
        max_zoom="9")
    r = tylertoo(
        RECTS, RECT_PMTILES, layer=RECT_LAYER, name="ICES statistical rectangles",
        description=(f"ICES statistical rectangles: {f['rects']} cells of 0.5 degrees "
                     "latitude by 1 degree longitude, each mapped to its ICES areas"),
        attribution=ATTRIBUTION, include=RECT_PROPS,
        extra=["--min-zoom", "0"], max_zoom="9")
    log(f"areas pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    log(f"rect pmtiles {RECT_PMTILES.stat().st_size:,} bytes z{r['zmin']}-{r['zmax']}, "
        f"z0 max tile {r['z0_bytes']:,} B, max tile {r['max_tile_bytes']:,} B")
    return {"areas": t, "rects": r}


# ---------------------------------------------------------------------------
# Part 3: styles (fisheries teal; ICES takes the cooler, blue-leaning position so it stays
# distinct from fao-major-fishing-areas in a card grid)
# ---------------------------------------------------------------------------
LEVEL_COLORS = [("DIVISION", "#063d45"), ("SUBDIVISION", "#0f7f8c"), ("UNIT", "#6fcfd9")]
SUBAREA_RAMP = ["#052f36", "#07414b", "#0a5460", "#0e6775", "#117c8b", "#1794a4",
                "#2eabba", "#52bfcb", "#77d0da", "#9adee5", "#bbe9ee", "#d8f4f6"]
SIZE_BANDS = [(25000, "#0f7f8c"), (100000, "#1794a4"), (300000, "#52bfcb"),
              (800000, "#9adee5"), (1200000, "#d8f4f6")]
SIZE_BASE = "#052f36"
MONO = "#0f7f8c"
RECT_FALLBACK = "#6b7b80"


def fill(layer_id: str, colour, *, source: str, source_layer: str, opacity=0.78,
         outline="#02262c", outline_width=None) -> list[dict]:
    return [
        {"id": layer_id, "type": "fill", "source": source, "source-layer": source_layer,
         "paint": {"fill-color": colour, "fill-opacity": opacity}},
        {"id": layer_id + "-outline", "type": "line", "source": source,
         "source-layer": source_layer,
         "paint": {"line-color": outline,
                   "line-width": outline_width or
                   ["interpolate", ["linear"], ["zoom"], 0, 0.3, 4, 0.7, 9, 1.2],
                   "line-opacity": 0.8}},
    ]


STYLES = [
    {"file": "level.json", "default": True, "title": "Area level",
     "description": "Fill by the level each ICES area sits at, read from which code "
                    "components it fills: dark teal for a division (`27.4.a`), mid teal for "
                    "a subdivision (`27.3.d.24`), pale teal for a unit (`27.3.d.28.1`). ICES "
                    "publishes only the finest unit in each place, so the polygons do not "
                    "overlap and every row is a leaf."},
    {"file": "subarea.json", "default": False, "title": "ICES subarea",
     "description": "Fill by `subarea`, the first code component after 27, which is the "
                    "level most ICES advice is organised by: 1 and 2 Barents Sea and "
                    "Norwegian Sea, 3 Skagerrak to Baltic, 4 North Sea, 5 Iceland and Faroes, "
                    "6 west of Scotland, 7 Celtic Seas and Channel, 8 Bay of Biscay, 9 "
                    "Iberian waters, 10 Azores, 12 and 14 the north-west Atlantic and East "
                    "Greenland. Dark to pale teal in code order."},
    {"file": "area-size.json", "default": False, "title": "Area size",
     "description": "Stepped fill on ICES's own `Area_km2` column: under 25,000 square "
                    "kilometres, then 25,000 to 100,000, 100,000 to 300,000, 300,000 to "
                    "800,000, 800,000 to 1,200,000 and above. It separates the small managed "
                    "Baltic and North Sea units from the ocean-scale offshore divisions, "
                    "which matters because a join to a big division says much less about a "
                    "vessel than a join to a small one."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One teal fill at low opacity with a thin outline, for use as a "
                    "reference overlay under another layer. A constant colour carries no "
                    "legend in the data browser."},
    {"file": "rectangles.json", "default": False, "title": "Statistical rectangles",
     "description": "The 0.5 by 1 degree statistical rectangles, the grid European logbooks "
                    "and catch returns use, filled by the ICES subarea each rectangle mostly "
                    "falls in and grey where the rectangle meets no ICES area at all. This "
                    "style reads the companion `ices-statistical-rectangles.pmtiles`, not "
                    "the areas tiles."},
]


def write_styles(f) -> None:
    s = {}
    levels = [(k, c) for k, c in LEVEL_COLORS if k in f["level_counts"]]
    s["level.json"] = style_doc(ID, PMTILES.name, "ICES statistical areas by level",
                                fill("level", match("area_level", levels),
                                     source=ID, source_layer=ID), ATTRIBUTION)
    subs = [(k, SUBAREA_RAMP[i % len(SUBAREA_RAMP)])
            for i, k in enumerate(f["subarea_order"])]
    s["subarea.json"] = style_doc(ID, PMTILES.name, "ICES statistical areas by subarea",
                                  fill("subarea", match("subarea", subs),
                                       source=ID, source_layer=ID), ATTRIBUTION)
    s["area-size.json"] = style_doc(ID, PMTILES.name, "ICES statistical areas by size",
                                    fill("size", step("area_km2", SIZE_BASE, SIZE_BANDS),
                                         source=ID, source_layer=ID), ATTRIBUTION)
    s["monochrome.json"] = style_doc(ID, PMTILES.name, "ICES statistical areas, plain overlay",
                                     fill("mono", MONO, source=ID, source_layer=ID,
                                          opacity=0.3), ATTRIBUTION)
    rect_subs = [(k, SUBAREA_RAMP[i % len(SUBAREA_RAMP)])
                 for i, k in enumerate(f["rect_subarea_order"])]
    s["rectangles.json"] = style_doc(
        ID, RECT_PMTILES.name, "ICES statistical rectangles by subarea",
        fill("rect", match("subarea", rect_subs, fallback=RECT_FALLBACK),
             source=RECT_LAYER, source_layer=RECT_LAYER, opacity=0.7,
             outline="#02262c",
             outline_width=["interpolate", ["linear"], ["zoom"], 2, 0.1, 5, 0.3, 9, 0.6]),
        ATTRIBUTION, source_id=RECT_LAYER)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts and docs
# ---------------------------------------------------------------------------
def facts(sub: dict, areas: dict) -> dict:
    con = connect()
    p, rp, sp = PARQUET.as_posix(), RECTS.as_posix(), SUBDIV.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    f: dict = {"sub": sub, "invalid_before": areas["invalid_before"]}
    f["n"] = rows(f"SELECT count(*) FROM '{p}'")[0][0]
    f["with_geom"] = rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), "
                          f"max(bbox.ymax) FROM '{p}'")[0])
    f["level_counts"] = dict(rows(f"SELECT area_level, count(*) FROM '{p}' GROUP BY 1 "
                                  "ORDER BY min(area_level_rank)"))
    f["subarea_counts"] = rows(f"""SELECT subarea, count(*) n,
        string_agg(area_full, ', ' ORDER BY area_full) codes, round(sum(area_km2)) km2
        FROM '{p}' GROUP BY 1 ORDER BY CAST(subarea AS INTEGER)""")
    f["subarea_order"] = [r[0] for r in f["subarea_counts"]]
    f["km2"] = rows(f"SELECT round(min(area_km2)), round(max(area_km2)), round(sum(area_km2)) "
                    f"FROM '{p}'")[0]
    f["biggest"] = rows(f"SELECT area_full, round(area_km2) FROM '{p}' "
                        "ORDER BY area_km2 DESC LIMIT 3")
    f["smallest"] = rows(f"SELECT area_full, round(area_km2) FROM '{p}' "
                         "ORDER BY area_km2 LIMIT 3")
    f["vertices"] = rows(f"SELECT sum(vertex_count), max(vertex_count), "
                         f"round(avg(vertex_count)) FROM '{p}'")[0]
    f["invalid"] = rows(f"SELECT count(*) FROM '{p}' WHERE NOT ST_IsValid(geometry)")[0][0]
    f["parts"] = rows(f"SELECT count(*) FROM (SELECT UNNEST(ST_Dump(geometry)) FROM '{p}')")[0][0]
    f["spanning"] = rows(f"""SELECT count(*) FROM (
        SELECT UNNEST(ST_Dump(geometry)).geom AS part FROM '{p}')
        WHERE ST_XMax(part) - ST_XMin(part) > 180""")[0][0]
    f["overlaps"] = rows(f"""SELECT count(*) FROM '{p}' a JOIN '{p}' b
        ON a.area_full < b.area_full AND ST_Intersects(a.geometry, b.geometry)
        AND ST_Area(ST_Intersection(a.geometry, b.geometry)) > 0.0001""")[0][0]
    # Rectangles
    f["rects"] = rows(f"SELECT count(*) FROM '{rp}'")[0][0]
    f["rects_mapped"] = rows(f"SELECT count(*) FROM '{rp}' WHERE area_27 IS NOT NULL")[0][0]
    f["rects_multi"] = rows(f"SELECT count(*) FROM '{rp}' WHERE area_count > 1")[0][0]
    f["rects_max_areas"] = rows(f"SELECT max(area_count) FROM '{rp}'")[0][0]
    f["rect_bbox"] = list(rows(f"SELECT min(west), min(south), max(east), max(north) "
                               f"FROM '{rp}'")[0])
    f["rect_grid"] = rows(f"""SELECT count(*) FROM '{rp}'
        WHERE round((north - south) * 10) = 5 AND round((east - west) * 10) = 10""")[0][0]
    f["rect_km2"] = rows(f"SELECT min(area_km2), max(area_km2) FROM '{rp}'")[0]
    f["rect_rows"] = rows(f"SELECT min(rect_row), max(rect_row) FROM '{rp}'")[0]
    f["rect_cols"] = [r[0] for r in rows(f"SELECT DISTINCT rect_column FROM '{rp}' ORDER BY 1")]
    f["rect_letters"] = sorted({c[0] for c in f["rect_cols"]})
    f["rect_subarea_order"] = [r[0] for r in rows(
        f"SELECT subarea, count(*) FROM '{rp}' WHERE subarea IS NOT NULL "
        "GROUP BY 1 ORDER BY CAST(subarea AS INTEGER)")]
    f["rect_unmapped_sample"] = [r[0] for r in rows(
        f"SELECT ices_name FROM '{rp}' WHERE area_27 IS NULL ORDER BY ices_name LIMIT 4")]
    f["rect_example"] = rows(f"""SELECT ices_name, south, west, north, east, area_27,
        areas_list, max_overlap_pct_rounded FROM '{rp}' WHERE ices_name = '37F3'""")[0]
    f["rect_multi_example"] = rows(f"""SELECT ices_name, areas_list, overlap_pct_list, area_27
        FROM '{rp}' WHERE area_count > 1 ORDER BY ices_name LIMIT 1""")[0]
    # The cross-join this collection exists for
    f["fao_match"] = rows(f"""SELECT count(*) FROM '{p}' i
        WHERE EXISTS (SELECT 1 FROM read_parquet('{FAO_LOCAL}') a
                      WHERE a.fao_code = i.area_full)""")[0][0] if FAO_LOCAL.exists() else None
    f["subdiv_parts"] = rows(f"SELECT count(*), max(ST_NPoints(geometry)) FROM '{sp}'")[0]
    f["probe"] = rows(f"""SELECT area_full, area_level, round(area_km2) FROM '{p}'
        WHERE ST_Contains(geometry, ST_Point(3.5, 54.5))""")
    f["probe_rect"] = rows(f"""SELECT ices_name, area_27, areas_list FROM '{rp}'
        WHERE ST_Contains(geometry, ST_Point(3.5, 54.5))""")
    return f


FAO_LOCAL = publish_dir("fao-major-fishing-areas") / "fao-major-fishing-areas.parquet"

LICENSE_LINE = (
    "ICES states the terms twice, and this collection quotes both. The "
    f"[GeoNetwork record]({RECORD}) says only: \"Data is available under the terms of the "
    f"ICES Data Policy.\" The [ICES Data Policy page]({POLICY}) states that \"All public "
    "data are under the Creative Commons (CC BY 4.0) licence\", and lists the exclusions "
    "from public access as commercial catch data, VMS and logbook data, some biodiversity "
    "data and the Vulnerable Marine Ecosystems portal. Statistical areas are none of those, "
    f"so CC BY 4.0 is the reading this catalog takes. The [ICES Spatial Facility]({SF}) adds "
    "the user obligations: \"ICES Spatial datasets are freely available for download\", "
    "\"Data sources must be duly acknowledged\", \"Correct and appropriate data "
    "interpretation is solely the responsibility of data users\" and \"Data Users must not "
    "expressly or otherwise imply ICES substantiation of their work, results, conclusions "
    "and/or recommendations\". The minimum citation it asks for is \"ICES Spatial Facility, "
    "ICES, Copenhagen.\" **The open classification here is still provisional**: the registry "
    "entry records that the full policy document behind "
    "[doi:10.17895/ices.pub.8883](https://doi.org/10.17895/ices.pub.8883) could not be "
    "retrieved, and that accessions@ices.dk has not yet confirmed redistribution in writing."
)


def description(f) -> str:
    return (
        f"The grid European fisheries data is actually reported in: ICES's {f['n']} "
        "statistical areas, plus the "
        f"{f['rects']:,} statistical rectangles mapped to them. ICES describes the areas as "
        "data that \"delineates the divisions and subdivisions of FAO Major Fishing area "
        f"27\", used \"as bounding areas for calculation of fish statistics, e.g. catch per "
        f"unit effort (CPUE) and stock estimates\" ([GeoNetwork record]({RECORD})). This is "
        "the collection that makes the North-East Atlantic usable: "
        f"[FAO's own layer]({FAO_README}) carries Area 27 and its subdivisions, but every "
        "ICES stock assessment, logbook entry and catch return is keyed to an ICES division "
        f"(`27.4.b`) or a statistical rectangle (`37F3`), and the rectangles are a "
        "0.5-degree by 1-degree grid FAO does not publish at all. Unlike the FAO layer the "
        "ICES areas do not overlap, so a position matches exactly one area. Three "
        f"GeoParquet files ship here: the areas, the areas subdivided into parts of at most "
        f"{MAX_VERTICES} vertices for fast joins, and the rectangles. "
        "The [agent guide](AGENTS.md) carries the joins, including the one that links an "
        "ICES `area_full` straight to FAO's `fao_code`."
    )


def readme_body(f, tiles) -> str:
    sub = f["sub"]
    subareas = "\n".join(
        f"| {s} | {n} | {km2:,.0f} | {codes} |" for s, n, codes, km2 in f["subarea_counts"])
    levels = "\n".join(f"| `{k}` | {v} |" for k, v in f["level_counts"].items())
    probe = ", ".join(f"`{c}` ({lv})" for c, lv, _ in f["probe"]) or "no area"
    prect = ", ".join(f"`{r[0]}` (area {r[1]})" for r in f["probe_rect"]) or "no rectangle"
    rx = f["rect_example"]
    mx = f["rect_multi_example"]
    big = ", ".join(f"`{c}` ({k:,.0f} km2)" for c, k in f["biggest"])
    small = ", ".join(f"`{c}` ({k:,.0f} km2)" for c, k in f["smallest"])
    fao_line = (f"All {f['n']} ICES `area_full` codes also occur as a "
                f"`fao_code` in [fao-major-fishing-areas]({FAO_README}), so the two "
                "collections join on that one column."
                if f["fao_match"] == f["n"] else
                f"{f['fao_match']} of the {f['n']} ICES `area_full` codes occur as a "
                f"`fao_code` in [fao-major-fishing-areas]({FAO_README})."
                if f["fao_match"] is not None else
                "The overlap with FAO's own codes is not measured in this build, because the "
                "FAO collection was not built yet when it ran.")
    return f"""
{description(f)}

{LICENSE_LINE}

Release: the GeoNetwork record gives edition **20051103** and a publication date of
2005-11-03. The files themselves are newer and carry their vintage in their names:
`{AREAS_SHP}` for the areas and `{RECTS_SHP}` for the rectangles. Both zips were last
modified on the server on 2025-05-05.

## What a row is

**Areas file.** One ICES statistical area, at the finest level ICES draws in that place.
ICES ships no parent rows, so the {f['n']} polygons tile Area 27 once and do not overlap:
a probe at 3.5 E, 54.5 N returns {probe}. This is the opposite of the FAO layer, where the
same point matches one row per level.

| `area_level` | Rows |
|---|---:|
{levels}

By subarea, which is the grouping most ICES advice uses:

| `subarea` | Areas | Area (km2) | `area_full` codes |
|---|---:|---:|---|
{subareas}

Largest: {big}. Smallest: {small}. Total {f['km2'][2]:,.0f} square kilometres, as ICES's own
`Area_km2` column reports it.

**Rectangles file.** One ICES statistical rectangle: {f['rects']:,} cells, every one of them
0.5 degrees of latitude by 1 degree of longitude ({f['rect_grid']:,} of {f['rects']:,} match
that shape exactly), covering {f['rect_bbox'][0]:.0f} to {f['rect_bbox'][2]:.0f} degrees
longitude and {f['rect_bbox'][1]:.0f} to {f['rect_bbox'][3]:.0f} degrees latitude. ICES
states the coding system: "Latitudinal rows, with intervals of 30', are numbered (two-digits)
from 01 at the southern boundary (latitude 36°00'N) and increasing northwards to 99" and
"Longitudinal columns, with intervals of 1°, are coded according to an alphanumeric system,
beginning with A0 at the western boundary (longitude 44°00'W)", with the letter I omitted and
the northern coordinate stated first ([ICES statistical rectangles]({STATREC_PAGE})). So
rectangle `{rx[0]}` runs {rx[1]:.1f} to {rx[3]:.1f} degrees north and {rx[2]:.1f} to
{rx[4]:.1f} degrees east, and ICES maps it to area `{rx[5]}`. The probe point above falls in
{prect}.

## Quirks

- **{f['rects'] - f['rects_mapped']:,} rectangles map to no ICES area.** The grid is a plain
  lat/lon lattice, so it covers land, the Mediterranean and water outside Area 27. On those
  rows `area_27`, `area_full`, `areas_list` and `overlap_pct_list` are all null. Examples:
  {', '.join('`' + r + '`' for r in f['rect_unmapped_sample'])}. Filter on
  `area_27 IS NOT NULL` when you want only rectangles that report into an ICES area.
- **{f['rects_multi']:,} rectangles straddle more than one area** (up to
  {f['rects_max_areas']}). `areas_list` holds every area the rectangle touches and
  `overlap_pct_list` the matching percentages in the same order. `area_27` is the single
  largest share, and `max_overlap_pct` says how large. For `{mx[0]}`: areas `{mx[1]}` with
  percentages `{mx[2]}`, so `area_27` is `{mx[3]}`. A rectangle is therefore a lossy key for
  an area, which is a real source of error when catch data reported by rectangle is rolled up
  by area.
- **The areas shapefile is in Web Mercator.** ICES ships `{AREAS_SHP}` in {AREAS_CRS},
  despite the GeoNetwork record stating EPSG:4326. This build reprojects it to CRS84. The
  rectangles shapefile really is EPSG:4326.
- **The record's bounding box says 90 degrees north.** The data reaches
  {f['bbox'][3]:.2f} degrees for the areas and {f['rect_bbox'][3]:.0f} degrees for the
  rectangles, and the ICES rectangle page states the system stops at 85°30'N. Use the
  computed extent in [collection.json](collection.json), not the record's.
- **Validity.** {f['invalid']:,} of the {f['n']} area polygons fail `ST_IsValid` after this
  build runs `ST_MakeValid`; {f['invalid_before']:,} of them failed before it. {f['overlaps']:,} pairs of areas
  overlap by more than a rounding error.
- **No antimeridian problem.** {f['parts']:,} polygon parts, {f['spanning']:,} of which span
  more than 180 degrees of longitude. Longitudes run
  {f['bbox'][0]:.0f} to {f['bbox'][2]:.0f} degrees, well inside -180 to 180.
- **No country column.** ICES areas are statistical, not jurisdictional, so there is no
  sovereign and no `iso3`. For "whose water is this", join to the maritime-zones group.
- **ArcGIS artefacts.** `objectid`, `objectid_1` and `rect_id` are ArcGIS row numbers that
  ICES left in the export. They are stable within this release only. Key on `area_full` or
  `ices_name`.
- **Large polygons.** {f['vertices'][0]:,} vertices across the {f['n']} areas, up to
  {f['vertices'][1]:,} on one row, mean {f['vertices'][2]:,.0f}. That is why
  `{SUBDIV.name}` exists: {sub['rows']:,} parts, at most {sub['max_vertices']:,} vertices
  each, mean {sub['mean_vertices']:.1f}. The rectangles need no such file, with
  five vertices each.
- **ICES asks that you do not imply its endorsement.** The Spatial Facility terms require
  that "Data Users must not expressly or otherwise imply ICES substantiation of their work,
  results, conclusions and/or recommendations". ICES does not endorse this mirror.

## Relationship to the FAO layer

{fao_line} `area_full` is FAO's code spelling (`27.3.d.28.1`) and `area_27` is the same code
with the leading `27.` removed, which is the spelling ICES uses in its own advice. Keep both:
fisheries data in the wild uses either.

What ICES adds over FAO inside Area 27 is the rectangle grid, which FAO does not publish,
and a non-overlapping partition at the finest level, which saves the caller from picking a
level. What FAO adds is the parent rows and the rest of the world.

## Fixing the data

ICES maintains the layers through the ICES Spatial Facility and asks users to "inform ICES of
any suspected problems in the data" at accessions@ices.dk. The live service is the
[ICES Areas MapServer]({MAPSERVER}). Raise corrections with ICES, not against this mirror.
EMODnet Human Activities also serves the same areas as the layer `emodnet:icesareas` on its
[WFS]({EMODNET}) under CC BY 4.0, which is the fallback source if the ICES terms turn out to
restrict mirroring.

## Further reading

- [ICES GeoNetwork record for the statistical areas]({RECORD}) (abstract, purpose, terms)
- [ICES Data Policy]({POLICY}) (the CC BY 4.0 statement and its exclusions)
- [ICES Spatial Facility]({SF}) (availability, user obligations, minimum citation)
- [ICES statistical rectangles]({STATREC_PAGE}) (the rectangle coding system this collection
  quotes, including the missing A4 to A9 columns and the sub-rectangle fifth character)
- [FAO major fishing areas]({FAO_README}) in this catalog (Area 27 and the rest of the world)
- This catalog's [fishing-zones dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/fishing-zones.md)
"""


def agents_md(f, tiles) -> str:
    base = f"{PUBLIC_BASE}/{coll_path(ID)}"
    url = f"{base}/{PARQUET.name}"
    surl = f"{base}/{SUBDIV.name}"
    rurl = f"{base}/{RECTS.name}"
    sub = f["sub"]
    return f"""# Agent guide: ICES statistical areas and rectangles

Three polygon files. Areas: {f['n']} rows, {f['with_geom']} with geometry, one per finest
ICES area, non-overlapping. Subdivided areas: {sub['rows']:,} parts of at most
{sub['max_vertices']:,} vertices. Rectangles: {f['rects']:,} rows, a 0.5 by 1 degree lattice.
All GeoParquet 2.0, WKB geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd.

Areas: `{url}`
Areas subdivided, for joins: `{surl}`
Rectangles: `{rurl}`
Tiles: `{PMTILES.name}` (layer `{ID}`) and `{RECT_PMTILES.name}` (layer `{RECT_LAYER}`).

License: ICES Data Policy. The policy page states "All public data are under the Creative
Commons (CC BY 4.0) licence" ([policy]({POLICY})); the classification here is provisional
until accessions@ices.dk confirms it. Cite "ICES Spatial Facility, ICES, Copenhagen." and do
not imply ICES endorses the result.

## Keys

| Column | File | Use |
|---|---|---|
| `area_full` | areas, rectangles | The FAO-style code, `27.4.b`. Unique in the areas file. The join key to [fao-major-fishing-areas]({FAO_README})'s `fao_code`, and the rectangles file carries it for the rectangle's dominant area. |
| `area_27` | areas, rectangles | The same code without the leading `27.`, which is how ICES advice spells it (`4.b`). Null on a rectangle that meets no ICES area. |
| `subarea` | areas, rectangles | First code component after 27 (`4`). The level most ICES advice groups by. |
| `fao_subarea_code` | areas, rectangles | Derived. `27.` plus `subarea`, so it joins to FAO's `subarea_code`. |
| `ices_name` | rectangles | The four-character rectangle code, `37F3`. Unique. The key European logbooks and catch returns use. |
| `area_level`, `area_level_rank` | areas | `DIVISION`, `SUBDIVISION` or `UNIT`, and 3, 4 or 5. Derived from which code components the row fills. |

## Quirks a query will hit

- The areas do **not** overlap and have no parent rows, so a point matches exactly one area.
  No level filter is needed, unlike the FAO layer.
- {f['rects'] - f['rects_mapped']:,} of {f['rects']:,} rectangles have `area_27 IS NULL`:
  land, the Mediterranean, or water outside Area 27. Filter them out for a fisheries join.
- {f['rects_multi']:,} rectangles touch more than one area. `area_27` is only the largest
  share; read `areas_list`, `overlap_pct_list` and `max_overlap_pct` before trusting it.
- `overlap_pct_list` and `areas_list` are comma-and-space separated text, in matching order.
  Split both and zip them.
- The source areas shapefile is {AREAS_CRS}, not the EPSG:4326 the record claims. This file
  is already reprojected, so no further transform is needed.
- `objectid`, `objectid_1` and `rect_id` are ArcGIS row numbers. Do not key on them.
- Geometry is (longitude, latitude). DuckDB's `ST_Distance_Sphere` wants (latitude,
  longitude), so wrap in `ST_FlipCoordinates` for distances.

## Recipes (all run against this release)

Areas per level and subarea:

```sql
SELECT subarea, area_level, count(*) AS n, round(sum(area_km2)) AS km2
FROM read_parquet('{url}')
GROUP BY subarea, area_level
ORDER BY CAST(subarea AS INTEGER), area_level;
```

Label sample vessel positions with their ICES area and their statistical rectangle. This is
the join the collection exists for:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),     -- southern North Sea
         (265123456, 18.5, 56.5),    -- Baltic, east of Gotland
         (235123456, -5.5, 50.0),    -- western Channel
         (257123456, 15.0, 69.5),    -- Norwegian Sea
         (251123456, -24.5, 64.0)    -- Icelandic waters
)
SELECT v.mmsi, a.area_full, a.area_27, a.area_level, r.ices_name
FROM vessels v
JOIN read_parquet('{url}') a
  ON ST_Contains(a.geometry, ST_Point(v.lon, v.lat))
LEFT JOIN read_parquet('{rurl}') r
  ON ST_Contains(r.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The same join over many positions, from the subdivided file, with the `bbox` filter that
makes it cheap:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),
         (265123456, 18.5, 56.5),
         (235123456, -5.5, 50.0)
)
SELECT v.mmsi, p.area_full, p.area_level, round(p.area_km2) AS area_km2
FROM vessels v
JOIN read_parquet('{surl}') p
  ON v.lon BETWEEN p.bbox.xmin AND p.bbox.xmax
 AND v.lat BETWEEN p.bbox.ymin AND p.bbox.ymax
 AND ST_Contains(p.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

ICES area joined to FAO's own row for the same code, which is how an ICES-keyed catch figure
reaches an FAO-keyed one:

```sql
SELECT i.area_full, i.area_level, a.name_en AS fao_name_en, a.status
FROM read_parquet('{url}') i
JOIN read_parquet('{FAO_PARQUET}') a
  ON a.fao_code = i.area_full
ORDER BY i.area_full
LIMIT 15;
```

Rectangles that straddle several areas, worst first. Use it to judge how much error a
rectangle-to-area roll-up introduces:

```sql
SELECT ices_name, area_count, areas_list, overlap_pct_list, max_overlap_pct_rounded
FROM read_parquet('{rurl}')
WHERE area_count > 1
ORDER BY max_overlap_pct_rounded, ices_name
LIMIT 15;
```

Decode a rectangle code back to its corner, and check it against ICES's stated rule that
row 01 starts at 36°00'N in 30' steps and column A0 starts at 44°00'W in 1° steps:

```sql
SELECT ices_name, rect_row, rect_column, south, west,
       36.0 + (CAST(rect_row AS INTEGER) - 1) * 0.5 AS south_from_code
FROM read_parquet('{rurl}')
WHERE ices_name IN ('37F3', '40F5', '45G0', '01A0')
ORDER BY ices_name;
```

## How these files were built

`tools/collections/build_{ID}.py` downloads `ICES_areas.zip` and
`ICES_StatRec_mapto_ICES_Areas.zip`, reads both shapefiles with DuckDB spatial, reprojects
the areas from {AREAS_CRS} to CRS84 with `ST_Transform(..., always_xy := true)`, runs
`ST_MakeValid` on both, derives `area_level`, `area_level_rank`, `fao_subarea_code`,
`vertex_count` for the areas and `area_full`, `subarea`, `area_count`, `rect_row`,
`rect_column` for the rectangles, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The subdivided
companion is cut with `tools/collections/fisheries_subdivide.py`, which splits each polygon
along the longer side of its bounding box until every part holds at most {MAX_VERTICES}
vertices. Tiles:

```
{tiles['areas']['command']}
```

```
{tiles['rects']['command']}
```

Area tiles cover z{tiles['areas']['zmin']}-z{tiles['areas']['zmax']}, largest z0 tile
{tiles['areas']['z0_bytes']:,} bytes, largest tile {tiles['areas']['max_tile_bytes']:,} bytes.
Rectangle tiles cover z{tiles['rects']['zmin']}-z{tiles['rects']['zmax']}, largest z0 tile
{tiles['rects']['z0_bytes']:,} bytes, largest tile
{tiles['rects']['max_tile_bytes']:,} bytes.
"""


# ---------------------------------------------------------------------------
def columns(f) -> list[dict]:
    levels = ", ".join(f"`{k}` ({v} rows)" for k, v in f["level_counts"].items())
    subs = ", ".join(f"`{s}`" for s in f["subarea_order"])
    nofields = (f"The [ICES GeoNetwork record]({RECORD}) carries no field descriptions "
                "(its feature-catalogue block is empty), so the meaning below is read from "
                "the column name, from the record's abstract and from FAO's area-code "
                "structure, not from an ICES data dictionary.")
    return [
        {"name": "area_full", "type": "string", "description":
         f"Source column `Area_Full`. The full FAO-style area code, for example `27.4.b` or "
         f"`27.3.d.28.1`: major fishing area 27, then one dot-separated component per level. "
         f"Unique across all {f['n']} rows and the key to use. It is the same spelling as "
         f"`fao_code` in [fao-major-fishing-areas]({FAO_README}), so the two collections join "
         f"on it directly. {nofields}"},
        {"name": "area_27", "type": "string", "description":
         "Source column `Area_27`. `area_full` with the leading `27.` removed, for example "
         "`4.b`. This is the spelling ICES uses in its own advice and stock summaries, so "
         "incoming ICES-keyed data usually carries this form rather than the full code."},
        {"name": "major_fa", "type": "string", "description":
         "Source column `Major_FA`. The FAO major fishing area, `27` on every row: ICES "
         "areas exist only inside the North-East Atlantic. Kept so the column set matches "
         "the FAO collection's `area_code`."},
        {"name": "subarea", "type": "string", "description":
         f"Source column `SubArea`. The first code component after 27, filled on every row. "
         f"Values here: {subs}. This is the grouping most ICES advice and most ICES ecoregion "
         "work uses, so it is the column to group on."},
        {"name": "division", "type": "string", "description":
         "Source column `Division`. The division letter within the subarea (`a`, `b`, `c`, "
         "`d`, ...), filled on every row in this file. Combine with `subarea` for a division "
         "code, or read `area_full`, which already has it."},
        {"name": "subdivision", "type": "string", "description":
         f"Source column `SubDivisio`. The subdivision number within the division, for "
         f"example `24` in `27.3.d.24`. Null on the {f['level_counts'].get('DIVISION', 0)} "
         "rows that stop at division level."},
        {"name": "unit", "type": "string", "description":
         f"Source column `Unit`. The unit number within the subdivision, for example `1` in "
         f"`27.3.d.28.1`. Filled on only {f['level_counts'].get('UNIT', 0)} rows: the two "
         "Baltic units in 27.3.d.28 and the two Faroe Plateau units in 27.5.b.1, which split "
         "by whether the water is inside the NEAFC Regulatory Area."},
        {"name": "area_level", "type": "string", "description":
         f"Derived. Which level of the FAO code hierarchy the row is at, read from the "
         f"deepest of `subarea`, `division`, `subdivision` and `unit` that is filled: "
         f"{levels}. ICES publishes only the finest unit in each place, so no row is a parent "
         "of another and the areas tile Area 27 exactly once."},
        {"name": "area_level_rank", "type": "int32", "description":
         "Derived. 1 for `MAJOR`, 2 `SUBAREA`, 3 `DIVISION`, 4 `SUBDIVISION`, 5 `UNIT`, so "
         "the hierarchy sorts without a CASE expression, and matching "
         f"[fao-major-fishing-areas]({FAO_README})'s column of the same name. Only 3, 4 and 5 "
         "occur here."},
        {"name": "fao_subarea_code", "type": "string", "description":
         "Derived. `27.` followed by `subarea`, for example `27.4`. It exists so a row joins "
         f"straight to `subarea_code` in [fao-major-fishing-areas]({FAO_README}) and picks up "
         "FAO's subarea name."},
        {"name": "area_km2", "type": "double", "description":
         f"Source column `Area_km2`. The area in square kilometres as ICES computed it; ICES "
         f"does not publish the projection it used. Range {f['km2'][0]:,.0f} to "
         f"{f['km2'][1]:,.0f}, total {f['km2'][2]:,.0f}. Treat it as ICES's own figure, not "
         "as a measurement of this collection's geometry, which was reprojected."},
        {"name": "objectid", "type": "int64", "description":
         "Source column `OBJECTID`. An ArcGIS row number ICES left in the export. Stable "
         "within this release only. Key on `area_full`."},
        {"name": "objectid_1", "type": "int64", "description":
         "Source column `OBJECTID_1`. A second ArcGIS row number, left over from an earlier "
         "edit of the layer. ICES documents neither column. Key on `area_full`."},
        {"name": "vertex_count", "type": "int64", "description":
         f"Derived. `ST_NPoints` of the geometry, up to {f['vertices'][1]:,}, mean "
         f"{f['vertices'][2]:,.0f}. The source is the 'cut_dense' variant, which carries a "
         "dense coastline, which is why the subdivided companion asset exists."},
        {"name": "geometry", "type": "geometry", "description":
         f"Polygon or MultiPolygon (WKB, OGC:CRS84, longitude -180 to 180). Reprojected from "
         f"the source's {AREAS_CRS} with `ST_Transform(..., always_xy := true)` and passed "
         f"through `ST_MakeValid`; {f['invalid_before']:,} of the {f['n']} source polygons failed "
         f"`ST_IsValid` "
         "before that step. The polygons follow a dense coastline on their landward edges and "
         "straight lat/lon lines offshore. No part crosses the antimeridian."},
        {"name": "bbox", "type": "struct", "description":
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
         "degrees, written by `gpio sort hilbert --add-bbox`. Filter on it before calling "
         "`ST_Contains` to skip most row groups."},
    ]


RECT_NOTE = (
    "The ICES statistical rectangles, the 0.5 degree by 1 degree grid European logbooks and "
    "catch returns are keyed to, each mapped to the ICES areas it overlaps. {rows:,} rows. "
    "Columns: `ices_name` (ICES's four-character code, `37F3`, unique), `rect_row` and "
    "`rect_column` (the two halves of that code), `south`, `west`, `north`, `east` (the "
    "cell's bounds in degrees), `centre_lon` and `centre_lat` (ICES's `stat_x` and `stat_y`), "
    "`area_km2` (ICES's own integer area), `area_27` (the single ICES area with the largest "
    "share of the cell, null on {unmapped:,} rows that meet no ICES area), `area_full` and "
    "`fao_subarea_code` and `subarea` (derived from `area_27`), `areas_list` (every area the "
    "cell touches), `overlap_pct_list` (the matching percentages, same order), "
    "`max_overlap_pct` and `max_overlap_pct_rounded` (the largest share), `area_count` "
    "(derived count of areas, up to {maxareas}), `rect_id` and `objectid` (ArcGIS row "
    "numbers) and `geometry` + `bbox`. The coding system is stated on ICES's statistical "
    "rectangles page."
)
SUBDIV_NOTE = (
    "The same {n} areas, cut into parts of at most {mv} vertices each along the longer side "
    "of each part's bounding box, so a point-in-polygon join over millions of vessel "
    "positions reads few bytes per probe. {rows:,} rows, at most {max} vertices, mean "
    "{mean:.1f}. Columns: `area_full`, `area_27`, `major_fa`, `subarea`, `division`, "
    "`subdivision`, `unit`, `area_level`, `area_level_rank`, `fao_subarea_code`, `area_km2` "
    "(all as in the main file), `part_index` (0-based part number within the area) and "
    "`geometry` + `bbox`. Aggregate by `area_full` to get back one row per area. The "
    "un-subdivided file stays the default asset."
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the sources")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    if args.refresh:
        download(AREAS_URL, SRC / "ICES_areas.zip", force=True)
        download(RECTS_URL, SRC / "ICES_StatRec_mapto_ICES_Areas.zip", force=True)
    areas_shp, rects_shp = extract()
    areas = build_areas(areas_shp)
    sub = build_subdivided()
    build_rects(rects_shp)
    f = facts(sub, areas)
    tiles = (build_tiles(f) if not args.skip_tiles or not PMTILES.exists()
             else {"areas": {"command": "(skipped)", "zmin": 0, "zmax": 9, "z0_bytes": 0,
                             "max_tile_bytes": 0},
                   "rects": {"command": "(skipped)", "zmin": 0, "zmax": 9, "z0_bytes": 0,
                             "max_tile_bytes": 0}})
    write_styles(f)
    extra_assets = {
        "data-subdivided": {
            "href": f"./{SUBDIV.name}",
            "type": "application/vnd.apache.parquet",
            "title": "ICES statistical areas, subdivided for point-in-polygon joins",
            "description": SUBDIV_NOTE.format(n=f["n"], mv=MAX_VERTICES, rows=sub["rows"],
                                              max=sub["max_vertices"],
                                              mean=sub["mean_vertices"]),
            "roles": ["data"],
            "file:size": SUBDIV.stat().st_size,
            "file:checksum": checksum(SUBDIV),
            "table:primary_geometry": "geometry",
            "table:row_count": sub["rows"],
        },
        "data-rectangles": {
            "href": f"./{RECTS.name}",
            "type": "application/vnd.apache.parquet",
            "title": "ICES statistical rectangles, GeoParquet (0.5 by 1 degree grid)",
            "description": RECT_NOTE.format(rows=f["rects"],
                                            unmapped=f["rects"] - f["rects_mapped"],
                                            maxareas=f["rects_max_areas"]),
            "roles": ["data"],
            "file:size": RECTS.stat().st_size,
            "file:checksum": checksum(RECTS),
            "table:primary_geometry": "geometry",
            "table:row_count": f["rects"],
        },
        "pmtiles-rectangles": {
            "href": f"./{RECT_PMTILES.name}",
            "type": "application/vnd.pmtiles",
            "title": f"ICES statistical rectangles, PMTiles (layer: {RECT_LAYER})",
            "description": "Tiles for the rectangle grid, read by the "
                           "'Statistical rectangles' style.",
            "roles": ["visual"],
            "file:size": RECT_PMTILES.stat().st_size,
            "file:checksum": checksum(RECT_PMTILES),
            "pmtiles:layers": list(pmtiles_layers(RECT_PMTILES)),
        },
    }
    write_collection(
        collection_id=ID,
        title="ICES statistical areas and rectangles",
        description=description(f),
        keywords=["fisheries", "ICES", "statistical areas", "statistical rectangles",
                  "North-East Atlantic", "FAO area 27", "catch statistics", "polygons"],
        bbox=f["bbox"], temporal=("2005-11-03T00:00:00Z", None),
        row_count=f["n"], columns=columns(f), data_path=PARQUET,
        data_title="ICES statistical areas, GeoParquet (polygons, finest level only)",
        pmtiles_path=PMTILES,
        pmtiles_title=f"ICES statistical areas, PMTiles (layer: {ID})",
        styles=STYLES, extra_assets=extra_assets,
        extra_fields={"maritime:rectangle_count": f["rects"],
                      "maritime:subdivided_max_vertices": MAX_VERTICES},
    )
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
