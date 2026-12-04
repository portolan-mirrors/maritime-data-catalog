#!/usr/bin/env python3
"""Build the `fisheries/fao-major-fishing-areas` collection end to end.

    python tools/collections/build_fao-major-fishing-areas.py [--refresh] [--skip-tiles]

Downloads the FAO Fisheries GeoServer WFS copy of `fifao:FAO_AREAS_ERASE` (CC BY 4.0)
and writes:

  staging/publish/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet
  staging/publish/fisheries/fao-major-fishing-areas/fao-major-fishing-areas-subdivided.parquet
  staging/publish/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.pmtiles
  catalog/fisheries/fao-major-fishing-areas/{collection.json,README.md,AGENTS.md,styles/*.json}

Column meanings come from FAO's own feature-catalogue record (the `_dsd` companion of
the GeoNetwork record); see FEATURE_CATALOGUE below. Area names, codes and the level
hierarchy come from the CWP Handbook page. Every number in the generated docs is
computed here.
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
    log as _log, match, publish_dir, source_dir, step, style_doc, tmp_dir, tylertoo,
    write_collection, write_readme, write_style_files,
)
from fisheries_subdivide import MAX_VERTICES, subdivide_rows  # noqa: E402

ID = "fao-major-fishing-areas"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

LAYER = "fifao:FAO_AREAS_ERASE"
URL = ("https://www.fao.org/fishery/geoserver/wfs?service=WFS&version=2.0.0"
       f"&request=GetFeature&typeNames={LAYER}&outputFormat=SHAPE-ZIP")
ZIP_NAME = "FAO_AREAS_ERASE.zip"
SHP_NAME = "FAO_AREAS_ERASE.shp"
RECORD = ("https://www.fao.org/fishery/geonetwork/srv/api/records/"
          "ac02a460-da52-11dc-9d70-0017f293bd28")
FEATURE_CATALOGUE = (
    "https://www.fao.org/fishery/geonetwork/srv/eng/csw?service=CSW&request=GetRecordById"
    "&version=2.0.2&outputSchema=http://www.isotc211.org/2005/gfc&elementSetName=full"
    "&id=ac02a460-da52-11dc-9d70-0017f293bd28_dsd")
CWP = "https://www.fao.org/cwp-on-fishery-statistics/handbook/general-concepts/main-water-areas"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/legalcode"
DB_TERMS = "https://www.fao.org/contact-us/terms/db-terms-of-use/en/"
WFS = "https://www.fao.org/fishery/geoserver/wfs"
ATTRIBUTION = "(c) FAO"
ICES_README = "../ices-statistical-areas/README.md"

# Encoding: the shapefile ships a .cst of ISO-8859-1 and the French and Spanish name
# columns carry accented characters, so GDAL needs telling or the read fails.
SHAPE_ENCODING = "ISO-8859-1"

# FAO's feature catalogue lists the level labels; the shapefile holds the upper-case
# forms. The pairing is by the catalogue's own order and wording.
LEVEL_DESC = {
    "MAJOR": "Major areas",
    "SUBAREA": "Subareas",
    "DIVISION": "Divisions",
    "SUBDIVISION": "Sub-divisions",
    "SUBUNIT": "Sub-units",
}
LEVEL_RANK = {"MAJOR": 1, "SUBAREA": 2, "DIVISION": 3, "SUBDIVISION": 4, "SUBUNIT": 5}
STATUS_DESC = {"endorsed": "Endorsed by CWP", "draft": "Draft"}


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def extract() -> Path:
    z = download(URL, SRC / ZIP_NAME)
    d = SRC / "x"
    d.mkdir(exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if "/" in n or ".." in n:
                raise SystemExit(f"unexpected path in zip: {n}")
            zf.extract(n, d)
    return d / SHP_NAME


def connect():
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    return con


def _case(column: str, mapping: dict[str, str]) -> str:
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in mapping.items())
    return f"CASE {column} {whens} END"


def build_parquet(shp: Path) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect()
    # DuckDB's st_read passes open options straight to GDAL; the shapefile's .prj
    # declares latitude first, and GDAL does not apply that axis order here, so the
    # coordinates arrive as (latitude, longitude) and need flipping.
    con.execute(f"""
        CREATE TEMP TABLE raw AS
        SELECT * EXCLUDE geom,
               ST_MakeValid(ST_FlipCoordinates(geom)) AS g
        FROM st_read('{shp.as_posix()}', open_options = ['ENCODING={SHAPE_ENCODING}'])
    """)
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    # The sub-ocean column is an integer FAO does not define. Build a label for it from
    # the major-area codes that carry each value, so a reader can see what it groups.
    con.execute("""
        CREATE TEMP TABLE sub AS
        SELECT SUBOCEAN AS code, OCEAN AS ocean,
               string_agg(DISTINCT F_AREA, ', ' ORDER BY F_AREA) AS areas
        FROM raw GROUP BY 1, 2
    """)
    sql = f"""
    SELECT r.ID                                    AS fao_id,
           r.F_CODE                                AS fao_code,
           r.F_LEVEL                               AS area_level,
           {_case('r.F_LEVEL', LEVEL_DESC)}        AS area_level_desc,
           {LEVEL_RANK_SQL}                        AS area_level_rank,
           r.F_STATUS                              AS status,
           {_case('r.F_STATUS', STATUS_DESC)}      AS status_desc,
           r.F_NAME                                AS name,
           r.NAME_EN                               AS name_en,
           r.NAME_FR                               AS name_fr,
           r.NAME_ES                               AS name_es,
           r.OCEAN                                 AS ocean,
           r.SUBOCEAN                              AS subocean,
           s.ocean || ' ' || s.code || ' (areas ' || s.areas || ')' AS subocean_label,
           r.F_AREA                                AS area_code,
           r.F_SUBAREA                             AS subarea_code,
           r.F_DIVISION                            AS division_code,
           r.F_SUBDIVIS                            AS subdivision_code,
           r.F_SUBUNIT                             AS subunit_code,
           NOT EXISTS (SELECT 1 FROM raw c
                       WHERE c.F_CODE <> r.F_CODE
                         AND starts_with(c.F_CODE, r.F_CODE || '.')) AS is_leaf,
           ST_NPoints(r.g)                         AS vertex_count,
           ST_AsWKB(r.g)                           AS geometry
    FROM raw r JOIN sub s ON s.code = r.SUBOCEAN AND s.ocean = r.OCEAN
    ORDER BY r.F_CODE
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in shapefile {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n}


LEVEL_RANK_SQL = ("CASE r.F_LEVEL " +
                  " ".join(f"WHEN '{k}' THEN {v}" for k, v in LEVEL_RANK.items()) +
                  " END::INTEGER")

SUBDIV_KEYS = ["fao_id", "fao_code", "area_level", "area_level_rank", "status",
               "name_en", "ocean", "area_code", "subarea_code", "division_code",
               "subdivision_code", "subunit_code", "is_leaf"]


def build_subdivided() -> dict:
    """The companion file: the same areas cut into parts of at most 256 vertices."""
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
    # Small row groups: the point of this file is that a bbox filter skips most of it.
    log("gpio check (subdivided): " + gpio_sort(tmp, SUBDIV, row_group_size=2048))
    tmp.unlink()
    stats = con.execute(f"""
        SELECT count(*), max(ST_NPoints(geometry)), round(avg(ST_NPoints(geometry)), 1)
        FROM '{SUBDIV.as_posix()}'""").fetchone()
    log(f"subdivided rows {stats[0]}, max vertices {stats[1]}, mean {stats[2]}")
    return {"rows": stats[0], "max_vertices": stats[1], "mean_vertices": stats[2]}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["fao_id", "fao_code", "area_level", "area_level_desc", "area_level_rank",
              "status", "status_desc", "name_en", "ocean", "subocean", "subocean_label",
              "area_code", "subarea_code", "division_code", "is_leaf"]


def build_tiles(f) -> dict:
    t = tylertoo(
        PARQUET, PMTILES, layer=ID, name="FAO major fishing areas",
        description=(f"FAO Major Fishing Areas for Statistical Purposes: {f['n']} polygons "
                     "across five nested levels, marine areas only"),
        attribution=ATTRIBUTION, include=TILE_PROPS,
        # Coarsest level first, so the finer polygons that sit inside it draw on top.
        extra=["--min-zoom", "0", "--feature-order", "area_level_rank:asc"],
        # Fixed, not `auto`: the areas are a handful of very large polygons, so tylertoo's
        # density estimate puts `auto` at z1, which drops the boundary detail a reader
        # zooming into the Baltic needs.
        max_zoom="8")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles (fisheries teal; FAO takes the green-leaning position of the family)
# ---------------------------------------------------------------------------
OCEAN_COLORS = [("Atlantic", "#0a4f46"), ("Pacific", "#128a7a"),
                ("Indian", "#3fb8a4"), ("Arctic", "#8fe0d1")]
LEVEL_COLORS = [("MAJOR", "#073f38"), ("SUBAREA", "#0f6d60"), ("DIVISION", "#1aa191"),
                ("SUBDIVISION", "#55cbb8"), ("SUBUNIT", "#9fe8db")]
STATUS_COLORS = [("endorsed", "#0f7d6e"), ("draft", "#d98c1f")]
MONO = "#128a7a"
SUBOCEAN_RAMP = ["#07332d", "#0a4f46", "#0f6d60", "#128a7a", "#17a693", "#2dbba7",
                 "#52c9b8", "#75d6c7", "#95e0d4", "#b4eae1", "#d2f3ee"]


def fill(layer_id: str, colour, *, source: str, opacity=0.78, outline="#04312c",
         source_layer: str | None = None) -> list[dict]:
    sl = source_layer or source
    return [
        {"id": layer_id, "type": "fill", "source": source, "source-layer": sl,
         "paint": {"fill-color": colour, "fill-opacity": opacity}},
        {"id": layer_id + "-outline", "type": "line", "source": source, "source-layer": sl,
         "paint": {"line-color": outline, "line-width":
                   ["interpolate", ["linear"], ["zoom"], 0, 0.3, 4, 0.6, 9, 1.1],
                   "line-opacity": 0.8}},
    ]


STYLES = [
    {"file": "ocean.json", "default": True, "title": "Ocean",
     "description": "Fill by FAO's `OCEAN` column: dark teal Atlantic, mid teal Pacific, "
                    "light teal Indian, pale teal Arctic. The five levels nest, so a "
                    "major area, its subarea and its division stack on the same water; "
                    "the finer level draws on top."},
    {"file": "level.json", "default": False, "title": "Statistical level",
     "description": "Fill by FAO's `F_LEVEL` column, darkest for a major area and palest "
                    "for a sub-unit. It shows how far FAO has subdivided each ocean: "
                    "Area 27 and Area 21 reach sub-unit level, the Pacific areas mostly "
                    "stop at the major level."},
    {"file": "status.json", "default": False, "title": "Endorsed or draft",
     "description": "Teal where FAO's `F_STATUS` is `endorsed` (endorsed by the "
                    "Coordinating Working Party on Fishery Statistics), amber where it is "
                    "`draft`. The draft polygons are boundaries FAO publishes but CWP has "
                    "not endorsed, so do not report statistics against them."},
    {"file": "subocean.json", "default": False, "title": "Sub-ocean group",
     "description": "Fill by a derived label that pairs FAO's undefined `SUBOCEAN` integer "
                    "with the major-area codes that carry it, for example 'Atlantic 2 "
                    "(areas 21, 27)'. FAO documents the column only as 'Subocean', so the "
                    "label is this catalog's reading of the data, not FAO's definition."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One teal fill at low opacity with a thin outline, for use as a "
                    "reference overlay under another layer. A constant colour carries no "
                    "legend in the data browser."},
]


def write_styles(f) -> None:
    present = lambda pairs, key: [(k, c) for k, c in pairs if k in f[key]]
    s = {}
    s["ocean.json"] = style_doc(ID, PMTILES.name, "FAO fishing areas by ocean",
                                fill("ocean", match("ocean", present(OCEAN_COLORS, "ocean_counts")),
                                     source=ID), ATTRIBUTION)
    s["level.json"] = style_doc(ID, PMTILES.name, "FAO fishing areas by statistical level",
                                fill("level", match("area_level", present(LEVEL_COLORS, "level_counts")),
                                     source=ID), ATTRIBUTION)
    s["status.json"] = style_doc(ID, PMTILES.name, "FAO fishing areas by CWP status",
                                 fill("status", match("status", present(STATUS_COLORS, "status_counts")),
                                      source=ID), ATTRIBUTION)
    labels = list(f["subocean_labels"])
    pairs = [(lbl, SUBOCEAN_RAMP[i % len(SUBOCEAN_RAMP)]) for i, lbl in enumerate(labels)]
    s["subocean.json"] = style_doc(ID, PMTILES.name, "FAO fishing areas by sub-ocean group",
                                   fill("subocean", match("subocean_label", pairs), source=ID),
                                   ATTRIBUTION)
    s["monochrome.json"] = style_doc(ID, PMTILES.name, "FAO fishing areas, plain overlay",
                                     fill("mono", MONO, source=ID, opacity=0.35), ATTRIBUTION)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts and docs
# ---------------------------------------------------------------------------
def facts(sub: dict) -> dict:
    con = connect()
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    f: dict = {"sub": sub}
    f["n"] = rows(f"SELECT count(*) FROM '{p}'")[0][0]
    f["with_geom"] = rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), "
                          f"max(bbox.ymax) FROM '{p}'")[0])
    f["level_counts"] = dict(rows(f"SELECT area_level, count(*) FROM '{p}' GROUP BY 1 "
                                  "ORDER BY min(area_level_rank)"))
    f["level_status"] = rows(f"SELECT area_level, status, count(*) FROM '{p}' "
                             "GROUP BY 1,2 ORDER BY min(area_level_rank), 2")
    f["status_counts"] = dict(rows(f"SELECT status, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["ocean_counts"] = dict(rows(f"SELECT ocean, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["subocean_labels"] = dict(rows(f"SELECT subocean_label, count(*) FROM '{p}' "
                                     "GROUP BY 1 ORDER BY min(ocean), min(CAST(subocean AS INT))"))
    f["major"] = rows(f"SELECT fao_code, name_en, ocean FROM '{p}' WHERE area_level = 'MAJOR' "
                      "ORDER BY CAST(fao_code AS INT)")
    f["draft"] = rows(f"SELECT fao_code, area_level, name_en FROM '{p}' WHERE status = 'draft' "
                      "ORDER BY fao_code")
    f["leaf"] = rows(f"SELECT count(*) FROM '{p}' WHERE is_leaf")[0][0]
    f["area27"] = rows(f"SELECT count(*) FROM '{p}' WHERE area_code = '27'")[0][0]
    f["name_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE name_en IS NULL")[0][0]
    f["name_null_codes"] = [r[0] for r in rows(f"SELECT fao_code FROM '{p}' "
                                               "WHERE name_en IS NULL ORDER BY 1")]
    f["name_differs"] = rows(f"SELECT count(*) FROM '{p}' WHERE name IS NOT NULL "
                             "AND name IS DISTINCT FROM name_en")[0][0]
    f["fr_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE name_fr IS NULL")[0][0]
    f["es_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE name_es IS NULL")[0][0]
    f["vertices"] = rows(f"SELECT sum(vertex_count), max(vertex_count), "
                         f"round(avg(vertex_count)) FROM '{p}'")[0]
    f["big"] = rows(f"SELECT count(*) FROM '{p}' WHERE vertex_count > {MAX_VERTICES}")[0][0]
    f["invalid"] = rows(f"SELECT count(*) FROM '{p}' WHERE NOT ST_IsValid(geometry)")[0][0]
    f["parts"] = rows(f"SELECT count(*) FROM (SELECT UNNEST(ST_Dump(geometry)) FROM '{p}')")[0][0]
    f["spanning"] = rows(f"""SELECT count(*) FROM (
        SELECT UNNEST(ST_Dump(geometry)).geom AS part FROM '{p}')
        WHERE ST_XMax(part) - ST_XMin(part) > 180""")[0][0]
    f["dateline"] = [r[0] for r in rows(f"SELECT fao_code FROM '{p}' "
                                        "WHERE bbox.xmin <= -179.999 AND bbox.xmax >= 179.999 "
                                        "AND area_level = 'MAJOR' ORDER BY 1")]
    f["deepest"] = rows(f"""SELECT area_code, max(area_level_rank) r, count(*) n FROM '{p}'
                            GROUP BY 1 ORDER BY r DESC, n DESC LIMIT 4""")
    f["sizes"] = {PARQUET.name: PARQUET.stat().st_size, SUBDIV.name: SUBDIV.stat().st_size}
    # The join the collection exists for: one point, every level that contains it.
    f["probe"] = rows(f"""SELECT fao_code, area_level, name_en FROM '{p}'
        WHERE ST_Contains(geometry, ST_Point(3.5, 54.5)) ORDER BY area_level_rank""")
    return f


def levels_table(f) -> str:
    out = []
    for level, n in f["level_counts"].items():
        d = dict(((lv, st), c) for lv, st, c in f["level_status"])
        endorsed = d.get((level, "endorsed"), 0)
        draft = d.get((level, "draft"), 0)
        out.append(f"| `{level}` | {LEVEL_DESC[level]} | {n:,} | {endorsed:,} | {draft:,} |")
    return "\n".join(out)


def description(f) -> str:
    return (
        f"The grid every capture-fishery statistic is reported against: "
        f"[FAO](https://www.fao.org/fishery/en/area)'s "
        f"[Major Fishing Areas for Statistical Purposes]({RECORD}) as {f['n']:,} polygons, "
        f"marine areas only, in five nested levels from the {f['level_counts']['MAJOR']} "
        f"major areas down to {f['level_counts']['SUBUNIT']} sub-units. FAO's record calls "
        "the boundaries \"arbitrary areas, the boundaries of which were determined in "
        "consultation with international fishery agencies\", drawn so that they \"coincide "
        "with the areas of competence of other fishery commissions when existing\" "
        f"([GeoNetwork record]({RECORD})). Built from the `{LAYER}` layer on the "
        f"[FAO Fisheries GeoServer WFS]({WFS}), the variant FAO erases at the coastline and "
        "aligns to the UN Geospatial country boundaries. It supports labeling a vessel "
        "position with its FAO area code and name, and comparing a track against a "
        f"reported catch or effort figure. The levels overlap by design, so one position "
        f"matches up to five rows; the [agent guide](AGENTS.md) shows how to pick one. "
        "A companion "
        f"`{SUBDIV.name}` holds the same areas cut into parts of about {MAX_VERTICES} "
        "vertices for fast point-in-polygon joins. Inside Area 27, "
        f"[ICES statistical areas and rectangles]({ICES_README}) add the 0.5 by 1 degree "
        "statistical rectangle grid European catch returns use, which FAO does not publish, "
        f"and a non-overlapping partition of the same codes ({f['area27']:,} of these "
        "rows sit inside Area 27)."
    )


def readme_body(f, tiles) -> str:
    major = "\n".join(f"| {c} | {n or '(no name in the data)'} | {o} |" for c, n, o in f["major"])
    draft = "\n".join(f"| `{c}` | {lv} | {n or '(no name in the data)'} |" for c, lv, n in f["draft"])
    probe = ", ".join(f"`{c}` ({lv})" for c, lv, _ in f["probe"])
    sub = f["sub"]
    return f"""
{description(f)}

Release: FAO edition 2026.1.0 (published 2008-02-15, last revised 2026-02-02, per the
[GeoNetwork record]({RECORD})). Layer `{LAYER}`, described by FAO as "FAO statistical areas
(Marine) - Multipolygons / Erased by coastline (intermediate resolution - aligned with UN
countries & territories)".

## What a row is

One FAO statistical area at one level. FAO states the hierarchy as: "The internationally
accepted standard practice is to divide a statistical area into one of more statistical
subareas, then divide a subarea into one of more statistical divisions and finally divide a
division into one or more statistical sub-divisions" ([CWP Handbook]({CWP})). The data adds a
fifth level, `SUBUNIT`, which the handbook text does not mention.

| `area_level` | FAO's label | Rows | Endorsed | Draft |
|---|---|---:|---:|---:|
{levels_table(f)}

{f['leaf']:,} of the {f['n']:,} rows are leaves: no other row's code extends theirs.

## The levels overlap

A row at one level covers the same water as its parent, so a point matches one row per
level: a probe at 3.5 E, 54.5 N returns {probe}. Filtering to a specific `area_level`, or to
`is_leaf` for the finest area that contains the point, resolves the overlap. The
[agent guide](AGENTS.md) carries both recipes.

## The 19 marine major areas

| Code | `name_en` | `ocean` |
|---|---|---|
{major}

Only marine areas are here. FAO also publishes 8 major inland fishing areas (codes 01 to
08) as the separate layer `fifao:FAO_AREAS_INLAND`, which this collection does not mirror.

## Quirks

- **Draft boundaries.** {f['status_counts'].get('draft', 0)} rows carry `status = 'draft'`.
  FAO's feature catalogue defines the column as "Area status (endorsed by CWP, or draft)",
  so a draft row is a boundary FAO publishes but the Coordinating Working Party on Fishery
  Statistics has not endorsed. Statistics are not reported against them. They are:

| `fao_code` | Level | `name_en` |
|---|---|---|
{draft}

- **Missing names.** `name_en`, `name_fr`, `name_es` and `name` are all null on
  {f['name_null']:,} rows ({', '.join('`' + c + '`' for c in f['name_null_codes'])}). FAO ships
  the codes without names for these. `name` differs from `name_en` on {f['name_differs']:,}
  rows. `name_fr` is null on {f['fr_null']:,} rows and `name_es` on {f['es_null']:,}.
- **`subocean` has no published meaning.** FAO's feature catalogue defines the column only as
  "Subocean" and lists no values ([feature catalogue]({FEATURE_CATALOGUE})). The data holds
  the integers {', '.join(str(k) for k in sorted({int(l.split()[1]) for l in f['subocean_labels']}))}
  as text. The derived `subocean_label` column pairs each value with the major-area codes that
  carry it, so the grouping is visible; the reading is this catalog's, not FAO's.
- **No country column.** FAO's areas are statistical, not jurisdictional, so there is no
  sovereign and no `iso3` here. For "whose water is this" join to the maritime-zones group.
- **Boundaries are not legal.** FAO's own disclaimer: "The designations employed and the
  presentation of material in the map(s) are for illustration only and do not imply the
  expression of any opinion whatsoever on the part of FAO concerning the legal or
  constitutional status of any country, territory or sea area or concerning the delimitation
  of frontiers or boundaries."
- **Large polygons.** {f['vertices'][0]:,} vertices in total, up to {f['vertices'][1]:,} on one
  row, mean {f['vertices'][2]:,.0f}; {f['big']:,} rows hold more than {MAX_VERTICES}. That is
  why `{SUBDIV.name}` exists: {sub['rows']:,} parts, at most
  {sub['max_vertices']:,} vertices each, mean {sub['mean_vertices']:.1f}.
- **Antimeridian.** FAO already splits at 180 degrees: {f['parts']:,} polygon parts and
  {f['spanning']:,} of them span more than 180 degrees of longitude. The major areas whose
  extent touches both -180 and 180 are
  {', '.join('`' + c + '`' for c in f['dateline'])}. Longitudes are -180 to 180 throughout.
- **Validity.** {f['invalid']:,} rows fail `ST_IsValid` after the build runs `ST_MakeValid`.
- **Coastline.** This layer is erased at an intermediate-resolution coastline. A position
  very close to shore can fall outside every polygon. FAO publishes
  `fifao:FAO_AREAS_NOCOASTLINE` for readers who prefer to apply their own coastline.

## Fixing the data

FAO maintains the areas with the Coordinating Working Party on Fishery Statistics. The
handbook sets three conditions for a boundary change: "a) no country should object the
proposed change; b) no RFB should object the change" and "c) countries involved in the
proposed change should be able to provide to FAO revision of historical capture statistics
according to any new boundary". Raise a correction with FAO through the
[GeoNetwork record]({RECORD}), not against this mirror.

## Further reading

- [FAO GeoNetwork record for the layer]({RECORD}) (abstract, license, revision history)
- [FAO feature catalogue for the layer]({FEATURE_CATALOGUE}) (the column definitions this
  collection quotes)
- [CWP Handbook: main water areas]({CWP}) (the area list and the level hierarchy)
- [FAO Fisheries GeoServer WFS]({WFS}) (the live service this mirror reads)
- [ICES statistical areas and rectangles]({ICES_README}) in this catalog (a much finer grid
  inside Area 27)
- This catalog's [fishing-zones dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/fishing-zones.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    surl = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUBDIV.name}"
    sub = f["sub"]
    return f"""# Agent guide: FAO major fishing areas

Polygons, one per FAO statistical area per level ({f['n']:,} rows, {f['with_geom']:,} with
geometry, all of which reach the tiles). FAO edition 2026.1.0, layer `{LAYER}`. GeoParquet
2.0, WKB MultiPolygon geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0, with the [FAO Statistical Database Terms of Use]({DB_TERMS})
also in force.

Data: `{url}`
Subdivided, for joins: `{surl}` ({sub['rows']:,} parts, at most {sub['max_vertices']:,}
vertices each)

## Keys

| Column | Use |
|---|---|
| `fao_code` | FAO's own area code (`27`, `27.4`, `27.4.b`, `27.3.d.28.1`). Unique here. The join key to fisheries statistics, and to `area_full` in [ices-statistical-areas]({ICES_README}) for Area 27. |
| `fao_id` | FAO's `ID` column, which is `fao:` plus `fao_code`. Unique here. |
| `area_code` | Major-area code (`27`) on every row, whatever its level. Group on it. |
| `subarea_code`, `division_code`, `subdivision_code`, `subunit_code` | The ancestor code at each level, null below the row's own level. Use them instead of parsing `fao_code`. |
| `area_level`, `area_level_rank` | `MAJOR`, `SUBAREA`, `DIVISION`, `SUBDIVISION`, `SUBUNIT`, and 1 to 5 in that order. |
| `is_leaf` | Derived. True when no other row's code extends this one, so the finest area at this place. |

## Quirks a query will hit

- **The levels overlap.** A point matches up to one row per level
  ({f['n']:,} rows for {f['level_counts']['MAJOR']} major areas). Each query needs an
  explicit level: `WHERE area_level = 'MAJOR'`, `WHERE is_leaf`, or `max(area_level_rank)`.
- {f['status_counts'].get('draft', 0)} rows have `status = 'draft'` and are not endorsed by
  CWP. Add `AND status = 'endorsed'` when the result feeds a statistic.
- `name_en` is null on {f['name_null']:,} rows. Use `coalesce(name_en, fao_code)` for a label.
- `subocean` is an integer FAO does not define. `subocean_label` is this catalog's derived
  reading of it, not FAO's.
- Marine areas only. FAO's 8 inland areas are a different layer and are not here.
- The layer is erased at an intermediate-resolution coastline, so a position within a few
  hundred metres of shore can match nothing. Fall back to the nearest area by distance.
- Geometry is (longitude, latitude). DuckDB's `ST_Distance_Sphere` wants (latitude,
  longitude), so wrap in `ST_FlipCoordinates` for distances.

## Recipes (all run against this release)

Rows per level and status:

```sql
SELECT area_level, status, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL
ORDER BY min(area_level_rank), status;
```

Label sample vessel positions with their FAO major area, the main join this collection
supports. `WHERE area_level = 'MAJOR'` keeps it to one row per position:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),     -- southern North Sea
         (412345678, 122.5, 31.0),   -- East China Sea
         (431234567, 145.0, 40.0),   -- off Honshu
         (701234567, -58.0, -45.0),  -- Patagonian shelf
         (563123456, 103.8, 1.2)     -- Singapore Strait
)
SELECT v.mmsi, a.fao_code, a.name_en, a.ocean
FROM vessels v
JOIN read_parquet('{url}') a
  ON a.area_level = 'MAJOR'
 AND ST_Contains(a.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The finest area that contains each position, with its whole ancestry, from the subdivided
file. Use this shape over millions of positions: the parts are small, so the `bbox` column
prunes most of the file:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),
         (265123456, 18.5, 56.5),
         (235123456, -5.5, 50.0)
)
SELECT v.mmsi, p.fao_code, p.area_level, p.name_en,
       p.area_code, p.subarea_code, p.division_code
FROM vessels v
JOIN read_parquet('{surl}') p
  ON p.is_leaf
 AND v.lon BETWEEN p.bbox.xmin AND p.bbox.xmax
 AND v.lat BETWEEN p.bbox.ymin AND p.bbox.ymax
 AND ST_Contains(p.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, p.fao_code;
```

Every level that contains one position, coarsest first:

```sql
INSTALL spatial; LOAD spatial;
SELECT fao_code, area_level, area_level_desc, status, name_en
FROM read_parquet('{url}')
WHERE ST_Contains(geometry, ST_Point(3.5, 54.5))
ORDER BY area_level_rank;
```

What each undefined `subocean` value groups:

```sql
SELECT subocean, ocean, subocean_label,
       string_agg(DISTINCT area_code, ', ' ORDER BY area_code) AS major_areas,
       count(*) AS n
FROM read_parquet('{url}')
GROUP BY subocean, ocean, subocean_label
ORDER BY ocean, CAST(subocean AS INTEGER);
```

## How this file was built

`tools/collections/build_{ID}.py` downloads the WFS shapefile export of `{LAYER}`, reads it
with DuckDB spatial (GDAL open option `ENCODING={SHAPE_ENCODING}`, because the French and
Spanish name columns are not UTF-8), flips the coordinates (the `.prj` declares latitude
first and GDAL does not apply that axis order here), runs `ST_MakeValid`, decodes
`area_level_desc` and `status_desc` from FAO's [feature catalogue]({FEATURE_CATALOGUE}),
derives `subocean_label`, `is_leaf`, `area_level_rank` and `vertex_count`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The subdivided
companion is cut with `tools/collections/fisheries_subdivide.py`, which splits each polygon
along the longer side of its bounding box until a part holds at most {MAX_VERTICES} vertices
or 24 splits have run. One sliver part reaches that split limit with
{sub['max_vertices']:,} vertices; every other part is at or under {MAX_VERTICES}. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; the largest z0 tile is
{tiles['z0_bytes']:,} bytes and the largest tile at any zoom is
{tiles['max_tile_bytes']:,} bytes.
"""


# ---------------------------------------------------------------------------
def columns(f) -> list[dict]:
    levels = ", ".join(f"`{k}` ({LEVEL_DESC[k]}, {f['level_counts'].get(k, 0):,} rows)"
                       for k in LEVEL_RANK)
    status = ", ".join(f"`{k}` ({STATUS_DESC[k]}, {f['status_counts'].get(k, 0):,} rows)"
                       for k in STATUS_DESC)
    oceans = ", ".join(f"`{k}` ({v:,} rows)" for k, v in f["ocean_counts"].items())
    subocean_values = ", ".join(
        f"`{v}`" for v in sorted({int(l.split()[1]) for l in f["subocean_labels"]}))
    cat = f"[FAO's feature catalogue for the layer]({FEATURE_CATALOGUE})"
    return [
        {"name": "fao_id", "type": "string", "description":
         f"Source column `ID`, defined by {cat} as \"Area ID\". The literal `fao:` followed "
         f"by `fao_code`, for example `fao:27.4.b`. Unique across all {f['n']:,} rows. Use "
         "`fao_code` for joins to fisheries statistics; this column exists so a row can be "
         "traced back to the FAO service."},
        {"name": "fao_code", "type": "string", "description":
         f"Source column `F_CODE`, defined by {cat} as \"Area\". FAO's own area code: a "
         "two-digit major area, then one dot-separated component per level, for example "
         "`27`, `27.4`, `27.4.b`, `27.3.d.28.1`. Unique here, and the key fisheries catch "
         f"and effort statistics are reported against ([CWP Handbook]({CWP})). For major "
         "area 27 the code is identical to `area_full` in the "
         f"[ICES statistical areas]({ICES_README}) collection."},
        {"name": "area_level", "type": "string", "description":
         f"Source column `F_LEVEL`, defined by {cat} as \"Area level\". Which level of the "
         f"hierarchy the row sits at: {levels}. The levels nest and overlap, so one position "
         "matches up to five rows."},
        {"name": "area_level_desc", "type": "string", "description":
         f"Derived. FAO's own label for `area_level`, taken from the listed values in {cat}: "
         + ", ".join(f"`{k}` to \"{v}\"" for k, v in LEVEL_DESC.items()) + "."},
        {"name": "area_level_rank", "type": "int32", "description":
         "Derived. 1 for `MAJOR`, 2 `SUBAREA`, 3 `DIVISION`, 4 `SUBDIVISION`, 5 `SUBUNIT`, so "
         "the hierarchy sorts without a CASE expression. The tiles are ordered by it so that "
         "a finer polygon draws over the coarser one it sits inside."},
        {"name": "status", "type": "string", "description":
         f"Source column `F_STATUS`, defined by {cat} as \"Area status (endorsed by CWP, or "
         f"draft)\", with the listed values Draft and Endorsed. In the data: {status}. CWP is "
         "the Coordinating Working Party on Fishery Statistics. Statistics are not reported "
         "against a draft boundary, so filter it out when the result feeds a statistic."},
        {"name": "status_desc", "type": "string", "description":
         "Derived. FAO's listed label for `status`: "
         + ", ".join(f"`{k}` to \"{v}\"" for k, v in STATUS_DESC.items()) + "."},
        {"name": "name", "type": "string", "description":
         f"Source column `F_NAME`, defined by {cat} as \"Area name\". Equal to `name_en` on "
         f"{f['n'] - f['name_differs'] - f['name_null']:,} rows and different on "
         f"{f['name_differs']:,}; null on {f['name_null']:,}."},
        {"name": "name_en", "type": "string", "description":
         f"Source column `NAME_EN`, defined by {cat} as \"English name\". At major-area level "
         "it is FAO's published area name, for example \"Atlantic, Northeast\" for 27. Below "
         "that it is sometimes a sea or bank name (\"Gulf of Riga (Unit 27.3.d.28.1)\") and "
         f"sometimes the area name plus the code (\"Atlantic, Northwest / 21.1.A\"). Null on "
         f"{f['name_null']:,} rows, so use `coalesce(name_en, fao_code)` for a label."},
        {"name": "name_fr", "type": "string", "description":
         f"Source column `NAME_FR`, defined by {cat} as \"French name\". Null on "
         f"{f['fr_null']:,} rows. The source encoding is ISO-8859-1 and this build converts "
         "it to UTF-8."},
        {"name": "name_es", "type": "string", "description":
         f"Source column `NAME_ES`, defined by {cat} as \"Spanish name\". Null on "
         f"{f['es_null']:,} rows. The source encoding is ISO-8859-1 and this build converts "
         "it to UTF-8."},
        {"name": "ocean", "type": "string", "description":
         f"Source column `OCEAN`, defined by {cat} as \"Ocean\", whose listed values are "
         f"Arctic, Atlantic, Indian and Pacific. In the data: {oceans}. FAO's area names "
         "place Southern Ocean waters in the Atlantic, Indian and Pacific (areas 48, 58 and "
         "88), so there is no Southern or Antarctic value."},
        {"name": "subocean", "type": "string", "description":
         f"Source column `SUBOCEAN`. {cat} defines it only as \"Subocean\" and lists no "
         f"values, so the meaning is not published. Held as text; the values that occur "
         f"are {subocean_values}. Each major area carries exactly one value, and each value "
         "sits inside one `ocean`. `subocean_label` shows what each value groups; logic "
         "should not assume a meaning for this column."},
        {"name": "subocean_label", "type": "string", "description":
         "Derived by this catalog, not published by FAO. `ocean`, then the `subocean` value, "
         "then the major-area codes that carry it, for example `Atlantic 2 (areas 21, 27)`. "
         "It makes the undefined integer legible and drives one map style. The query that "
         "builds it is in [AGENTS.md](AGENTS.md)."},
        {"name": "area_code", "type": "string", "description":
         f"Source column `F_AREA`, defined by {cat} as \"Major area code\". The two-digit "
         "major area the row belongs to, filled on every row whatever its level, so this is "
         f"the column to group on. The {f['level_counts']['MAJOR']} values are the marine "
         "major areas listed in the [README](README.md)."},
        {"name": "subarea_code", "type": "string", "description":
         f"Source column `F_SUBAREA`, defined by {cat} as \"Subarea code\", for example "
         f"`27.4`. Null on the {f['level_counts']['MAJOR']} major-area rows, which have no "
         "subarea. Preferred over parsing `fao_code`."},
        {"name": "division_code", "type": "string", "description":
         f"Source column `F_DIVISION`, defined by {cat} as \"Division code\", for example "
         "`27.4.b`. Null on rows above division level."},
        {"name": "subdivision_code", "type": "string", "description":
         f"Source column `F_SUBDIVIS`, defined by {cat} as \"Sub-division code\", for example "
         "`27.3.d.28`. Null on rows above sub-division level."},
        {"name": "subunit_code", "type": "string", "description":
         f"Source column `F_SUBUNIT`, defined by {cat} as \"Subunit code\", for example "
         f"`27.3.d.28.1`. Filled on the {f['level_counts']['SUBUNIT']} sub-unit rows and null "
         "elsewhere. The CWP Handbook's hierarchy stops at sub-division and does not describe "
         "this level."},
        {"name": "is_leaf", "type": "boolean", "description":
         f"Derived. True on the {f['leaf']:,} rows no other row's `fao_code` extends, so the "
         "finest FAO area at that place. Join on it to get one row per position instead of "
         "one per level."},
        {"name": "vertex_count", "type": "int64", "description":
         f"Derived. `ST_NPoints` of the geometry, from {f['vertices'][1]:,} down to a few "
         f"dozen, mean {f['vertices'][2]:,.0f}. {f['big']:,} rows hold more than "
         f"{MAX_VERTICES} vertices, which is why the `{SUBDIV.name}` companion asset exists."},
        {"name": "geometry", "type": "geometry", "description":
         "Polygon or MultiPolygon (WKB, OGC:CRS84, longitude -180 to 180). Built from the "
         "shapefile coordinates with the axis order corrected (the `.prj` declares latitude "
         "first) and passed through `ST_MakeValid`. FAO already splits the Pacific and Arctic "
         "areas at the antimeridian, so no part spans the dateline. The polygons are erased "
         "at an intermediate-resolution coastline aligned to the UN Geospatial country "
         "boundaries, so they stop short of the shore."},
        {"name": "bbox", "type": "struct", "description":
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
         "degrees, written by `gpio sort hilbert --add-bbox`. Filter on it before calling "
         "`ST_Contains` to skip most row groups."},
    ]


SUBDIV_COL_NOTE = (
    "The same areas, cut along the longer side of each part's bounding box until a part holds "
    "at most {mv} vertices, so a point-in-polygon join reads few bytes per probe. "
    "{rows:,} rows, mean {mean:.1f} vertices and {max:,} at most (one sliver part stops at "
    "the recursion limit above {mv}). Columns: "
    "`fao_id`, `fao_code`, `area_level`, `area_level_rank`, `status`, `name_en`, `ocean`, "
    "`area_code`, `subarea_code`, `division_code`, `subdivision_code`, `subunit_code`, "
    "`is_leaf` (all as in the main file), `part_index` (0-based part number within the area) "
    "and `geometry` + `bbox`. Aggregate by `fao_code` to get back one row per area. The "
    "un-subdivided file stays the default asset."
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the source")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    if args.refresh:
        download(URL, SRC / ZIP_NAME, force=True)
    shp = extract()
    build_parquet(shp)
    sub = build_subdivided()
    f = facts(sub)
    tiles = (build_tiles(f) if not args.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 8, "z0_bytes": 0,
                   "max_tile_bytes": 0})
    write_styles(f)
    extra_assets = {
        "data-subdivided": {
            "href": f"./{SUBDIV.name}",
            "type": "application/vnd.apache.parquet",
            "title": "FAO major fishing areas, subdivided for point-in-polygon joins",
            "description": SUBDIV_COL_NOTE.format(mv=MAX_VERTICES, rows=sub["rows"],
                                                  mean=sub["mean_vertices"],
                                                  max=sub["max_vertices"]),
            "roles": ["data"],
            "file:size": SUBDIV.stat().st_size,
            "file:checksum": checksum(SUBDIV),
            "table:primary_geometry": "geometry",
            "table:row_count": sub["rows"],
        },
    }
    write_collection(
        collection_id=ID,
        title="FAO major fishing areas",
        description=description(f),
        keywords=["fisheries", "fishing areas", "FAO", "statistical areas", "CWP",
                  "catch statistics", "maritime", "polygons"],
        bbox=f["bbox"], temporal=("2008-02-15T00:00:00Z", None),
        row_count=f["n"], columns=columns(f), data_path=PARQUET,
        data_title="FAO major fishing areas, GeoParquet (polygons, all five levels)",
        pmtiles_path=PMTILES,
        pmtiles_title=f"FAO major fishing areas, PMTiles (layer: {ID})",
        styles=STYLES, extra_assets=extra_assets,
        extra_fields={"maritime:levels": list(LEVEL_RANK),
                      "maritime:subdivided_max_vertices": MAX_VERTICES},
    )
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
