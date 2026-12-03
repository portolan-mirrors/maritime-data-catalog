#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-eez-boundaries` collection end to end.

    python3 tools/collections/build_marineregions-eez-boundaries.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:eez_boundaries` (Maritime
Boundaries, version 12, 2023 — the polyline half of the EEZ download) into
sources/marine-regions/eez_boundaries.json and writes the GeoParquet, its subdivided
companion and PMTiles into staging/publish/, plus the collection metadata, README, agent
guide and styles into catalog/.

**The staged files are not published** (HELD_ASSETS in tools/mrcommon.py;
docs/HANDOFF.md open decision 1).

This is the lines, not the polygons: baselines, 200 NM outer limits, treaty lines, court
rulings, median lines VLIZ calculated, and the unsettled lines where a boundary is
contested. `line_type` is decoded into `line_type_desc` from VLIZ's own line-type table,
and ISO codes are filled in from the EEZ layer, which this layer lacks.

Geometry is lines, so the data browser derives no legend from any style here; every style
description says so.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402
import mrcommon as mr  # noqa: E402
from marcommon import match, step, style_doc, write_style_files  # noqa: E402

ID = "marineregions-eez-boundaries"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = mr.PALETTE[ID]
ATTRIBUTION = mr.ATTRIBUTION
RELATED = ["marineregions-eez", "marineregions-territorial-sea-12nm",
           "marineregions-contiguous-zone-24nm", "marineregions-internal-waters",
           "marineregions-archipelagic-waters", "marineregions-high-seas"]
# Said in full on the default style, and in one clause on the rest: a reader meets the
# full explanation once, and an agent reading any single asset still learns the fact.
NO_LEGEND = ("This collection is lines, and the data browser derives a legend only from a "
             "`match` or `step` colour on a fill or circle layer, so **no legend appears for "
             "this style**; the colours are documented here instead.")
NO_LEGEND_SHORT = "A line layer, so no legend appears; the colours are documented here."

# Every branch below was verified against the built file first:
#   SELECT line_type, count(*) ... -> all 15 of VLIZ's documented types occur
#   SELECT origin, count(*) ...    -> Database 1519, Link 373, Median 265, Buffer 119, External 73
#   length_km bands                -> 821 / 481 / 436 / 460 / 151 rows
TYPE_COLORS = [
    ("Straight baseline", "#2a2168"), ("Archipelagic baseline", "#3f3193"),
    ("Normal baseline (official)", "#5b4bb5"),
    ("200 NM", "#128a7a"), ("12 NM", "#1fb39d"),
    ("Treaty", "#1f7a4d"), ("Court ruling", "#3aa36b"), ("Joint regime", "#c98a1d"),
    ("Unilateral claim (undisputed)", "#8a9b2d"),
    ("Median line", "#7b78c9"),
    ("Unsettled (maritime)", "#c21f2e"), ("Unsettled (land)", "#8f1420"),
    ("Unsettled median line (maritime)", "#e06a52"),
    ("Unsettled median line (land)", "#b24436"),
    ("Connection line", "#9a9aa8"),
]
CLASS_COLORS = [("baseline", "#3f3193"), ("outer limit", "#128a7a"),
                ("agreed boundary", "#1f7a4d"), ("calculated boundary", "#7b78c9"),
                ("unsettled", "#c21f2e"), ("connection", "#9a9aa8")]
ORIGIN_COLORS = [("Database", "#2a2168"), ("Link", "#5b4bb5"), ("Median", "#8e80cf"),
                 ("Buffer", "#128a7a"), ("External", "#c98a1d")]
LENGTH_BANDS = [(10, "#5b4bb5"), (50, "#7b78c9"), (200, "#a79be0"), (1_000, "#d7cff2")]

STYLES = [
    {"file": "line-type.json", "default": True, "title": "Type of line (LINE_TYPE)",
     "description": "VLIZ's own 15-value `LINE_TYPE`, grouped by colour family: indigo for the "
                    "three kinds of baseline, teal for the 12 and 200 NM outer limits, green for "
                    "treaty and court-ruling boundaries, amber for joint regimes and unilateral "
                    "claims, violet for median lines VLIZ calculated, red for the four unsettled "
                    "types, grey for connection lines. The red lines are the contested ones and "
                    "the point of the style. " + NO_LEGEND},
    {"file": "line-class.json", "default": False, "title": "What kind of line it is (grouped)",
     "description": "The same 15 types collapsed into six classes this catalog derives: baseline, "
                    "outer limit, agreed boundary, calculated boundary, unsettled, connection. "
                    "Read it as a provenance map: how much of the world's maritime delimitation is "
                    "agreed, how much VLIZ computed, and how much is in dispute. " + NO_LEGEND_SHORT},
    {"file": "origin.json", "default": False, "title": "How the line was produced (ORIGIN)",
     "description": "VLIZ's `ORIGIN`: Database for a line held in the Marine Regions database, "
                    "Link for one linked from a source document, Median for a line VLIZ "
                    "calculated as a median, Buffer for one generated by buffering a baseline, "
                    "External for one taken from an outside dataset. A quality-control read: "
                    "buffered and calculated lines are VLIZ's own construction, not a state's "
                    "claim. " + NO_LEGEND_SHORT},
    {"file": "length.json", "default": False, "title": "Line length (km)",
     "description": "Five dark-to-light bands on VLIZ's `LENGTH_KM`: under 10 km, 10-49, 50-199, "
                    "200-999, and 1 000 km and over. Most rows are short baseline segments; the "
                    "long ones are 200 NM outer limits. " + NO_LEGEND_SHORT},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every line in one indigo, thin at low zoom and heavier close in, for use as "
                    "a boundary graticule under another collection. " + NO_LEGEND_SHORT},
]

TILE_PROPS = ["line_id", "line_name", "line_type", "line_class", "origin", "is_unsettled",
              "territory1", "sovereign1", "iso3", "sovereign_iso3", "territory2", "sovereign2",
              "iso3_2", "sovereign_iso3_2", "eez1", "eez2", "joint_reg", "length_km", "doc_year"]


def columns(f) -> list[dict]:
    types = ", ".join(f"`{k}` {v:,}" for k, v in f["line_types"])
    return [
        {"name": n, "type": t, "description": d} for n, t, d in [
            ("line_id", "int32",
             "Source column `LINE_ID`, VLIZ's identifier of the line. Unique and never null in "
             f"this file ({f['rows']:,} rows, {f['rows'] - f['dup_line_id']:,} distinct values). "
             "It is not an MRGID and does not resolve in the Marine Regions gazetteer: the "
             "gazetteer keys the areas, not the lines."),
            ("line_name", "string",
             "Source column `LINE_NAME`, VLIZ's name for the line, never null here. Two forms "
             "occur: “A - B” for a boundary between two parties, and “X 200 NM” or "
             "“X Archipelagic Baseline” for a limit or baseline of one. Example: "
             f"“{f['name_example']}”."),
            ("line_type", "string",
             f"Source column `LINE_TYPE`. VLIZ documents all 15 values on its "
             f"[line types page]({mr.DICT_LINE}), and all 15 occur in this file: {types}."),
            ("line_type_desc", "string",
             "Derived by this catalog: `line_type` decoded through VLIZ's published "
             f"[line types table]({mr.DICT_LINE}), verbatim. For example `Median line` becomes "
             "“A line, known as the median line, is calculated as the boundary when boundaries "
             "are not defined by a treaty or agreement between coastal states…”. Never null, "
             "because every value in `line_type` is in VLIZ's table."),
            ("line_class", "string",
             "Derived by this catalog, **not** VLIZ's: the 15 `line_type` values grouped into "
             f"six — {', '.join(f'`{k}` {v:,}' for k, v in f['line_classes'])}. Baselines are "
             "where a state measures from, outer limits are the 12 and 200 NM lines, agreed "
             "boundaries come from a treaty, a court or a joint-regime agreement, calculated "
             "boundaries are VLIZ's median lines, unsettled covers the four `Unsettled*` types, "
             "and connection lines bridge gaps. Use it to filter; cite `line_type` when you "
             "report."),
            ("is_unsettled", "boolean",
             "Derived by this catalog: true for the four `Unsettled*` line types, which VLIZ uses "
             "where a boundary “is being contested by its neighbour/contradictory to claims made "
             "by its neighbours/unresolved in any other way”, or as the boundary between an "
             f"overlapping claim and the high seas. True on {f['unsettled']:,} of {f['rows']:,} "
             "rows."),
            ("territory1", "string",
             "Source column `TERRITORY1`: the territory on one side of the line. Never null here. "
             "For a baseline or an outer limit both sides name the same party."),
            ("sovereign1", "string",
             "Source column `SOVEREIGN1`: the state with jurisdiction over `territory1`."),
            ("mrgid_ter1", "int32",
             f"Source column `MRGID_TER1`, the gazetteer id of `territory1`, resolvable at "
             f"`{mr.GAZETTEER}<mrgid>`."),
            ("mrgid_sov1", "int32", "Source column `MRGID_SOV1`, the gazetteer id of `sovereign1`."),
            ("iso3", "string",
             "Derived by this catalog. This layer publishes no ISO codes, unlike the polygon "
             "layers, so `iso3` is looked up from the EEZ layer's own `ISO_TER1` by matching "
             f"`MRGID_TER1`. Filled on {f['iso3_n']:,} of {f['rows']:,} rows; null where the "
             "territory is not an EEZ territory in the v12 layer or has no ISO 3166-1 alpha-3 "
             "code. The lookup table is built in this builder from "
             "`sources/marine-regions/eez.json`."),
            ("sovereign_iso3", "string",
             "Derived by this catalog, the same way, from the EEZ layer's `ISO_SOV1` by matching "
             f"`MRGID_SOV1`. Filled on {f['sov_iso3_n']:,} of {f['rows']:,} rows."),
            ("territory2", "string",
             "Source column `TERRITORY2`: the territory on the other side of the line. Null on "
             f"{f['territory2_null']:,} rows, which are the baselines and outer limits — a line "
             "with only one side."),
            ("sovereign2", "string", "Source column `SOVEREIGN2`: the state on the other side."),
            ("mrgid_ter2", "int32", "Source column `MRGID_TER2`, the gazetteer id of `territory2`."),
            ("mrgid_sov2", "int32", "Source column `MRGID_SOV2`, the gazetteer id of `sovereign2`."),
            ("iso3_2", "string",
             "Derived by this catalog: the ISO 3166-1 alpha-3 of `territory2`, looked up the same "
             f"way as `iso3`. Filled on {f['iso3_2_n']:,} rows."),
            ("sovereign_iso3_2", "string",
             "Derived by this catalog: the ISO 3166-1 alpha-3 of `sovereign2`. Filled on "
             f"{f['sov_iso3_2_n']:,} rows."),
            ("mrgid_eez1", "int32",
             "Source column `MRGID_EEZ1`: the MRGID of the EEZ polygon on one side of the line. "
             "Join it to `maritime-zones/marineregions-eez.mrgid`."),
            ("eez1", "string", "Source column `EEZ1`: the name of that EEZ. Never null here."),
            ("mrgid_eez2", "int32",
             "Source column `MRGID_EEZ2`: the MRGID of the EEZ on the other side, where there is "
             "one."),
            ("eez2", "string",
             f"Source column `EEZ2`. Null on {f['eez2_null']:,} rows, again the one-sided lines."),
            ("origin", "string",
             "Source column `ORIGIN`, undocumented in VLIZ's attribute table. Values in this "
             f"file: {', '.join(f'`{k}` {v:,}' for k, v in f['origins'])}. Read with the "
             f"[methodology page]({mr.METHODOLOGY}): `Median` and `Buffer` lines are VLIZ's own "
             "construction (Thiessen-polygon median lines, and 12/24/200 NM buffers of a "
             "baseline), `Database` and `Link` lines come from VLIZ's treaty and baseline "
             "holdings, and `External` lines are taken from another dataset. Not a precision "
             "measure, but the closest thing to one in this layer."),
            ("doc_date", "date",
             "Source column `DOC_DATE`: the date of the document the line comes from, a treaty, a "
             f"baseline declaration or a court judgment. Range in this file {f['date_min']} to "
             f"{f['date_max']}. **{mr.rows_carry(f['sentinel'])} 1899-12-31**, which is a "
             "placeholder for “no date”, not a real date; filter it out before computing "
             "anything from this column."),
            ("doc_year", "int32",
             "Derived by this catalog: the year of `doc_date`, null where `doc_date` is the "
             "1899-12-31 placeholder, so a time filter or a style can use it without special "
             f"cases. Range {f['year_min']}–{f['year_max']}."),
            ("source1", "string",
             "Source column `SOURCE1`: the document or dataset the line came from, in VLIZ's own "
             "words — usually a treaty title or a baseline declaration, for example "
             f"“{f['source1_example']}”. Never null here."),
            ("url1", "string", "Source column `URL1`: a link to that document, where VLIZ has one."),
            ("source2", "string",
             f"Source column `SOURCE2`: a second source for the same line. Null on "
             f"{f['source2_null']:,} rows."),
            ("url2", "string", "Source column `URL2`: a link to the second source."),
            ("source3", "string",
             f"Source column `SOURCE3`: a third source. Null on {f['source3_null']:,} rows."),
            ("url3", "string", "Source column `URL3`: a link to the third source."),
            ("mrgid_jreg", "int32",
             "Source column `MRGID_JREG`: the MRGID of the joint-regime area the line delimits, "
             f"where it delimits one. Filled on {f['jreg_n']:,} rows."),
            ("joint_reg", "string",
             f"Source column `JOINT_REG`: the name of that joint regime. Filled on "
             f"{f['joint_reg_n']:,} rows, {f['joint_reg_distinct']:,} distinct names — areas two "
             "or more states agreed to administer together rather than divide."),
            ("length_km", "double",
             "Source column `LENGTH_KM`, the length VLIZ publishes, in kilometres: "
             f"{f['len_min']:,} to {f['len_max']:,.1f}, median {f['len_median']:,.1f}, "
             f"{f['len_sum']:,.0f} in total. Not described in VLIZ's attribute table, and the "
             "projection VLIZ measured on is not stated. The figure is "
             f"{f['len_agreement']}, so measure your own length if it matters. Rows with "
             "`length_km` = 0 exist: they are very short connection segments."),
            ("vertex_count", "int32",
             "Derived by this catalog: `ST_NPoints` of the repaired geometry. "
             f"{f['vertex_sum']:,} vertices in all, up to {f['vertex_max']:,} in one row."),
            ("geometry", "geometry",
             "The boundary line, WKB MultiLineString in OGC:CRS84, as VLIZ served it in "
             f"EPSG:4326 from the WFS layer `{mr.layer(ID)['typename']}`. Repaired with "
             f"`ST_MakeValid` ({f['invalid_n']} of {f['source_rows']:,} source rows needed it) and "
             "reduced to its linear parts. Longitudes are in -180..180 and no part straddles the "
             f"antimeridian ({f['straddling']} found at build time), though "
             f"{f['wide_rows']:,} rows have parts on both sides of it."),
            ("bbox", "struct",
             "Derived. The GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax), "
             "written by [gpio](https://github.com/developmentseed/geoparquet-io)."),
        ]
    ]


def build_parquet() -> dict:
    c = mr.con()
    src = mr.fetch(ID, force=ARGS.refresh)
    # This layer carries no ISO codes. The EEZ layer does, keyed on the same MRGIDs, so the
    # codes are looked up from it rather than invented. Documented as derived.
    eez = mr.fetch("marineregions-eez", force=False)
    OUT.mkdir(parents=True, exist_ok=True)
    c.execute(f"""CREATE OR REPLACE TABLE iso AS
        SELECT mrgid_ter1 AS mrgid, any_value(iso_ter1) AS iso3 FROM ST_Read('{eez.as_posix()}')
        WHERE iso_ter1 IS NOT NULL GROUP BY 1""")
    c.execute(f"""CREATE OR REPLACE TABLE iso_sov AS
        SELECT mrgid_sov1 AS mrgid, any_value(iso_sov1) AS iso3 FROM ST_Read('{eez.as_posix()}')
        WHERE iso_sov1 IS NOT NULL GROUP BY 1""")
    sql = f"""
        SELECT b.line_id::INTEGER AS line_id, b.line_name, b.line_type,
               {mr.sql_case('b.line_type', mr.LINE_TYPES)} AS line_type_desc,
               {mr.sql_case('b.line_type', mr.LINE_CLASSES)} AS line_class,
               (b.line_type LIKE 'Unsettled%') AS is_unsettled,
               b.territory1, b.sovereign1,
               b.mrgid_ter1::INTEGER AS mrgid_ter1, b.mrgid_sov1::INTEGER AS mrgid_sov1,
               t1.iso3 AS iso3, s1.iso3 AS sovereign_iso3,
               b.territory2, b.sovereign2,
               b.mrgid_ter2::INTEGER AS mrgid_ter2, b.mrgid_sov2::INTEGER AS mrgid_sov2,
               t2.iso3 AS iso3_2, s2.iso3 AS sovereign_iso3_2,
               b.mrgid_eez1::INTEGER AS mrgid_eez1, b.eez1,
               b.mrgid_eez2::INTEGER AS mrgid_eez2, b.eez2,
               b.origin, b.doc_date,
               CASE WHEN b.doc_date > DATE '1900-01-01'
                    THEN year(b.doc_date)::INTEGER END AS doc_year,
               b.source1, b.url1, b.source2, b.url2, b.source3, b.url3,
               b.mrgid_jreg::INTEGER AS mrgid_jreg, b.joint_reg,
               b.length_km::DOUBLE AS length_km,
               ST_NPoints({mr.clean_lines('b.geom')})::INTEGER AS vertex_count,
               ST_AsWKB({mr.clean_lines('b.geom')}) AS geometry
        FROM ST_Read('{src.as_posix()}') b
        LEFT JOIN iso t1 ON t1.mrgid = b.mrgid_ter1
        LEFT JOIN iso_sov s1 ON s1.mrgid = b.mrgid_sov1
        LEFT JOIN iso t2 ON t2.mrgid = b.mrgid_ter2
        LEFT JOIN iso_sov s2 ON s2.mrgid = b.mrgid_sov2
        ORDER BY b.line_id"""
    mr.write_geoparquet(c, sql, PARQUET, cid=ID, tmp=TMP)
    dl = mr.dateline_check(c, PARQUET)
    mc.log(ID, f"antimeridian: {dl['parts']:,} parts, {dl['straddling']} straddling")
    if dl["straddling"]:
        raise SystemExit(f"{ID}: {dl['straddling']} line part(s) straddle the antimeridian")
    # Long 200 NM limits reach 50k vertices, so the companion earns its place here too.
    sub = mr.subdivide(c, PARQUET, SUBDIV, cid=ID, tmp=TMP,
                       key_cols=["line_id", "line_name", "line_type", "line_class", "is_unsettled",
                                 "territory1", "sovereign1", "iso3", "sovereign_iso3", "length_km"])
    eunat.check_columns(PARQUET, [c0["name"] for c0 in columns(_PLACEHOLDER)
                                  if c0["name"] not in ("geometry", "bbox")])
    return {"dateline": dl, "sub": sub, "geojson": src}


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID, name="Maritime Boundaries, Marine Regions v12",
                    description="Maritime boundary polylines of the world, version 12: baselines, "
                                "outer limits, treaty and court lines, median lines and unsettled "
                                "boundaries, from the VLIZ Maritime Boundaries Geodatabase",
                    attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="8",
                    extra=["--min-zoom", "0"], memory="3000MB")
    mc.log(ID, f"pmtiles {PMTILES.stat().st_size:,} bytes {mr.tile_note(t)}")
    return t


def line_layers(colour, *, layer_id, width=None):
    return [{"id": layer_id, "type": "line", "source": ID, "source-layer": ID,
             "layout": {"line-cap": "round", "line-join": "round"},
             "paint": {"line-color": colour,
                       "line-width": width or ["interpolate", ["linear"], ["zoom"],
                                               0, 0.5, 4, 0.9, 8, 1.6, 12, 2.6]}}]


def write_styles() -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    s = {
        "line-type.json": doc("Maritime boundaries by line type",
                              line_layers(match("line_type", TYPE_COLORS), layer_id="line-type")),
        "line-class.json": doc("Maritime boundaries by kind of line",
                               line_layers(match("line_class", CLASS_COLORS),
                                           layer_id="line-class")),
        "origin.json": doc("Maritime boundaries by origin",
                           line_layers(match("origin", ORIGIN_COLORS), layer_id="origin")),
        "length.json": doc("Maritime boundaries by length",
                           line_layers(step("length_km", DARK, LENGTH_BANDS), layer_id="length")),
        "monochrome.json": doc("Maritime boundaries, plain overlay",
                               line_layers(ANCHOR, layer_id="plain",
                                           width=["interpolate", ["linear"], ["zoom"],
                                                  0, 0.4, 6, 0.8, 12, 1.6])),
    }
    write_style_files(CDIR, s)
    mc.log(ID, f"{len(s)} styles (line geometry: none of them produces a legend)")


def facts(built) -> dict:
    c = mr.con()
    p = PARQUET.as_posix()
    q = lambda sql: c.execute(sql).fetchall()  # noqa: E731
    one = lambda sql: q(sql)[0]  # noqa: E731
    f = {"sub": built["sub"], "straddling": built["dateline"]["straddling"],
         "parts": built["dateline"]["parts"]}
    f["rows"], f["with_geom"], f["dup_line_id"] = one(
        f"SELECT count(*), count(geometry), count(*) - count(DISTINCT line_id) "
        f"FROM read_parquet('{p}')")
    f["line_types"] = q(f"SELECT line_type, count(*) FROM read_parquet('{p}') "
                        "GROUP BY 1 ORDER BY 2 DESC")
    f["line_classes"] = q(f"SELECT line_class, count(*) FROM read_parquet('{p}') "
                          "GROUP BY 1 ORDER BY 2 DESC")
    f["origins"] = q(f"SELECT origin, count(*) FROM read_parquet('{p}') GROUP BY 1 ORDER BY 2 DESC")
    (f["unsettled"], f["territory2_null"], f["eez2_null"], f["source2_null"], f["source3_null"],
     f["iso3_n"], f["sov_iso3_n"], f["iso3_2_n"], f["sov_iso3_2_n"], f["jreg_n"],
     f["joint_reg_n"], f["joint_reg_distinct"], f["url1_null"]) = one(f"""
        SELECT count(*) FILTER (WHERE is_unsettled),
               count(*) FILTER (WHERE territory2 IS NULL),
               count(*) FILTER (WHERE eez2 IS NULL),
               count(*) FILTER (WHERE source2 IS NULL),
               count(*) FILTER (WHERE source3 IS NULL),
               count(iso3), count(sovereign_iso3), count(iso3_2), count(sovereign_iso3_2),
               count(mrgid_jreg), count(joint_reg), count(DISTINCT joint_reg),
               count(*) FILTER (WHERE url1 IS NULL)
        FROM read_parquet('{p}')""")
    (f["len_min"], f["len_max"], f["len_median"], f["len_sum"], f["vertex_sum"], f["vertex_max"],
     f["date_min"], f["date_max"], f["sentinel"], f["year_min"], f["year_max"]) = one(f"""
        SELECT min(length_km), max(length_km), median(length_km), sum(length_km),
               sum(vertex_count), max(vertex_count), min(doc_date), max(doc_date),
               count(*) FILTER (WHERE doc_date = DATE '1899-12-31'),
               min(doc_year), max(doc_year)
        FROM read_parquet('{p}')""")
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                         f"FROM read_parquet('{p}')"))
    f["wide_rows"] = one(f"SELECT count(*) FROM read_parquet('{p}') "
                         "WHERE bbox.xmax - bbox.xmin > 350")[0]
    f["name_example"] = one(f"SELECT line_name FROM read_parquet('{p}') "
                            "ORDER BY length_km DESC LIMIT 1")[0]
    f["source1_example"] = one(f"SELECT source1 FROM read_parquet('{p}') "
                               "WHERE line_type = 'Treaty' ORDER BY length_km DESC LIMIT 1")[0]
    f["longest"] = q(f"SELECT line_name, line_type, origin, round(length_km, 1), vertex_count "
                     f"FROM read_parquet('{p}') ORDER BY length_km DESC LIMIT 10")
    f["unsettled_rows"] = q(f"""SELECT line_name, line_type, territory1, territory2,
                                       round(length_km, 1)
                                FROM read_parquet('{p}') WHERE is_unsettled
                                ORDER BY length_km DESC LIMIT 12""")
    f["joint_regimes"] = q(f"SELECT joint_reg, count(*), round(sum(length_km), 1) "
                           f"FROM read_parquet('{p}') WHERE joint_reg IS NOT NULL "
                           "GROUP BY 1 ORDER BY 3 DESC LIMIT 12")
    f["years"] = q(f"""SELECT CASE WHEN doc_year < 1960 THEN 'before 1960'
                                   WHEN doc_year < 1980 THEN '1960-1979'
                                   WHEN doc_year < 2000 THEN '1980-1999'
                                   ELSE '2000 and later' END, count(*)
                       FROM read_parquet('{p}') WHERE doc_year IS NOT NULL
                       GROUP BY 1 ORDER BY 1""")
    f["invalid_n"] = one(f"""SELECT count(*) FROM ST_Read('{built["geojson"].as_posix()}')
        WHERE NOT ST_IsValid(geom)""")[0]
    f["source_rows"] = one(f"SELECT count(*) FROM ST_Read('{built['geojson'].as_posix()}')")[0]
    f["hits"] = mr.hits(mr.layer(ID)["typename"])
    # An independent geodesic check of LENGTH_KM was attempted and does not work on this
    # layer: DuckDB's ST_Length_Spheroid returns NaN on many of these lines (long
    # segments and lines reaching high latitudes), and disagrees widely with VLIZ on the
    # rest. Rather than publish a number the build cannot stand behind, the facts record
    # how far the check got, and the documentation says the column is unverified here.
    tot, finite, med = one(f"""
        WITH parts AS (SELECT line_id, length_km,
                              UNNEST(ST_Dump(geometry)).geom AS g
                       FROM read_parquet('{p}') WHERE length_km > 0),
             per AS (SELECT line_id, any_value(length_km) AS lk,
                            sum(ST_Length_Spheroid(g)) / 1000.0 AS m
                     FROM parts GROUP BY 1)
        SELECT count(*), count(*) FILTER (WHERE m = m),
               round(median(abs(m - lk) / lk) * 100, 1) FROM per""")
    f["len_check"] = {"rows": tot, "finite": finite, "median_pct": med}
    f["len_agreement"] = (
        f"not independently verified: DuckDB's `ST_Length_Spheroid` returns NaN on "
        f"{tot - finite:,} of the {tot:,} rows with a non-zero length, and differs from "
        f"VLIZ by a median {med}% on the rest, which is a tool limitation rather than a "
        "measurement")
    return f


# `columns()` needs the facts, but `check_columns` needs the names before the facts are
# computed. The names do not depend on the numbers, so a zeroed dict serves for the check.
class _Zero(dict):
    def __missing__(self, key):
        return 0


_PLACEHOLDER = _Zero(line_types=[], line_classes=[], origins=[], name_example="",
                     source1_example="", date_min="", date_max="", len_agreement="")


def description(f) -> str:
    return (
        f"{mr.held_sentence()}\n\n"
        f"The {f['rows']:,} maritime boundary lines of the world: the polyline half of version 12 "
        f"of the [Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries Geodatabase, published by "
        "the [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). Where the "
        "[EEZ collection](../marineregions-eez/README.md) gives the areas, this gives the edges, "
        f"and it says **what kind of edge each one is**: {f['line_types'][0][0].lower()}s, 200 NM "
        "outer limits, treaty lines, court rulings, joint-regime lines, median lines VLIZ "
        f"calculated where no treaty exists, and {f['unsettled']:,} lines VLIZ marks unsettled "
        f"because the boundary is contested. VLIZ documents all {len(f['line_types'])} values of "
        f"`LINE_TYPE` on its [line types page]({mr.DICT_LINE}), and this collection carries that "
        "table verbatim in `line_type_desc`.\n\n"
        "Two things make it worth joining to a vessel position. **Distance to a boundary**: how "
        "close is this ship to the edge of the zone it is in, which is a different and often more "
        "useful question than which zone it is in. **Which edges are disputed**: filter "
        f"`is_unsettled` and you have the world's contested maritime boundaries as geometry, "
        f"{f['unsettled']:,} rows covering {sum(r[4] for r in f['unsettled_rows']):,.0f} km of "
        "line in the twelve longest alone.\n\n"
        "Caveats worth knowing before use. The geometry is lines, so no map style here produces a "
        f"legend in the data browser. `DOC_DATE` carries a 1899-12-31 placeholder on "
        f"{f['sentinel']:,} rows, so `doc_year` is derived with those nulled. `ORIGIN` separates "
        "lines VLIZ holds from lines VLIZ computed, which is the closest thing to a precision "
        "flag in the data. And the layer publishes no ISO codes, so `iso3` and `sovereign_iso3` "
        "are looked up here from the EEZ layer by MRGID. Join keys, caveats and tested DuckDB "
        f"recipes are in the [agent guide](AGENTS.md). {mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    types = "\n".join(f"| `{k}` | {v:,} | {mr.LINE_TYPES[k]} |" for k, v in f["line_types"])
    classes = eunat.md_table([(f"`{k}`", v) for k, v in f["line_classes"]],
                             ("`line_class` (derived)", "Rows"))
    origins = eunat.md_table([(f"`{k}`", v) for k, v in f["origins"]], ("`origin`", "Rows"))
    longest = "\n".join(f"| {a} | {b} | {c} | {d:,.1f} | {e:,} |" for a, b, c, d, e in f["longest"])
    unsettled = "\n".join(f"| {a} | {b} | {c or ''} | {d or ''} | {e:,.1f} |"
                          for a, b, c, d, e in f["unsettled_rows"])
    joint = "\n".join(f"| {a} | {b:,} | {c:,.1f} |" for a, b, c in f["joint_regimes"])
    years = eunat.md_table([(k, v) for k, v in f["years"]], ("`doc_year`", "Rows"))
    return f"""
{mr.held_block(ID)}

## What a row is

One maritime boundary line segment, as VLIZ holds it. {f['rows']:,} rows, all
{f['with_geom']:,} with geometry, all tiled; `line_id` is unique and never null. The WFS
reported `numberMatched` = {f['hits']:,} for layer `{mr.layer(ID)['typename']}` and
{f['source_rows']:,} features were read, so nothing was dropped.

These lines are not a separate product on the Marine Regions downloads page: VLIZ ships
them inside the EEZ download, described as "two shapefiles: polylines that represent the
maritime boundaries of the world's countries, the other one is a polygon layer
representing the Exclusive Economic Zone of countries". The sources page lists the pair
under one DOI, [10.14284/632](https://doi.org/10.14284/632), as "Exclusive Economic Zones
(200NM), version 12 (including the boundary polylines)".

VLIZ's description of the lines:

> {mr.layer(ID)['definition']}

## The fifteen line types, in VLIZ's words

All fifteen documented types occur in this file. `line_type_desc` carries this table
verbatim, so the meaning travels with the data:

| `line_type` | Rows | VLIZ's definition ([line types page]({mr.DICT_LINE})) |
|---|---:|---|
{types}

Grouped into the six classes this catalog derives, for filtering:

{classes}

### The unsettled lines

{f['unsettled']:,} rows are one of the four `Unsettled*` types. This is the most useful
thing in the collection that no other open global dataset carries: a geometry of the
world's contested maritime boundaries, with VLIZ's reason for calling each one contested.
The longest:

| `line_name` | `line_type` | `territory1` | `territory2` | km |
|---|---|---|---|---:|
{unsettled}

Note VLIZ's own position: it "expresses no opinion about the legal state neither of any
country, territory or area nor concerning its delimitation, frontier or borders", and the
data "has no legal value whatsoever". Treat `is_unsettled` as VLIZ's editorial judgement
about its own sources, not as a legal finding.

### Joint regimes

{f['joint_reg_n']:,} rows delimit a joint regime — an area two or more states agreed to
administer together instead of dividing — across {f['joint_reg_distinct']:,} named
regimes:

| `joint_reg` | Lines | km |
|---|---:|---:|
{joint}

## Provenance, and how much of it is VLIZ's own construction

{origins}

The [methodology page]({mr.METHODOLOGY}) is what makes `origin` readable. `Median` lines
are VLIZ's: "the boundary between nations was calculated by Marine Regions and defined as
the Median Line … achieved by drawing Thiessen polygons rooted on points along both the
straight and normal baselines". `Buffer` lines are the 12, 24 and 200 NM limits generated
from a baseline. `Connection line` rows — a `line_type`, not an origin — exist because
"there is an unavoidable mismatch between the median lines calculated by Marine Regions
and those published by or retrieved from points from third parties", and polygons cannot
be closed without them. So a line here can be a treaty, or it can be a line VLIZ drew to
make the polygons close. `origin` and `line_type` together tell you which.

Every row carries `source1` and, on {f['rows'] - f['url1_null']:,} rows, a `url1` to the
document.

By document date, with the {f['sentinel']:,} placeholder rows excluded:

{years}

## Longest lines

| `line_name` | `line_type` | `origin` | km | Vertices |
|---|---|---|---:|---:|
{longest}

## Quirks

- **Lines, so no legend.** The data browser derives a legend only from a `match` or
  `step` colour on a fill or circle layer. All five styles here are line styles and none
  produces one; each description says so. A companion point layer of boundary midpoints
  was considered and left out: it would carry a legend but invent geometry that is not
  VLIZ's.
- **`doc_date` has a 1899-12-31 placeholder** on {f['sentinel']:,} rows. Use `doc_year`,
  which is null there.
- **`length_km` is VLIZ's figure, and this catalog could not check it.** It is
  {f['len_agreement']}. Unlike the area figures in the polygon collections, which were
  verified against an equal-area measurement, this one is taken on trust.
- **No ISO codes in the source.** `iso3`, `sovereign_iso3`, `iso3_2` and
  `sovereign_iso3_2` are derived by looking the MRGIDs up in the EEZ layer, and are
  filled on {f['iso3_n']:,}, {f['sov_iso3_n']:,}, {f['iso3_2_n']:,} and
  {f['sov_iso3_2_n']:,} rows of {f['rows']:,}.
- **One-sided lines.** {f['territory2_null']:,} rows have no `territory2`: a baseline or
  an outer limit has only one party.
- **{f['invalid_n']} of {f['source_rows']:,} source rows are not valid geometry.**
  `ST_MakeValid` repaired each and only the linear parts were kept.
- **Geometry is split at the antimeridian already** — {f['parts']:,} line parts, of which
  {f['straddling']} straddle it, though {f['wide_rows']:,} rows have parts on both sides.
- **These are boundaries, not navigational aids.** VLIZ: {mr.TERMS_WORDS}

{mr.fix_upstream()}

## Further reading

{mr.further_reading(ID, line_types=True)}
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    files = [(PARQUET.name, PARQUET.stat().st_size, f["rows"]),
             (SUBDIV.name, SUBDIV.stat().st_size, f["sub"]["pieces"]),
             (PMTILES.name, PMTILES.stat().st_size, None)]
    return f"""# Agent guide: Maritime boundaries (Marine Regions v12)

{f['rows']:,} MultiLineString rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `line_id` | VLIZ's identifier of the line. Unique, never null. Not an MRGID: it does not resolve in the gazetteer. |
| `mrgid_eez1`, `mrgid_eez2` | MRGIDs of the EEZ polygons either side of the line; join to `marineregions-eez.mrgid`. `mrgid_eez2` is null on the one-sided lines. |
| `mrgid_ter1`, `mrgid_sov1`, `mrgid_ter2`, `mrgid_sov2` | Gazetteer ids of the territories and sovereigns, resolvable at `{mr.GAZETTEER}<mrgid>`. |
| `iso3`, `sovereign_iso3`, `iso3_2`, `sovereign_iso3_2` | **Derived here**, looked up from the EEZ layer by MRGID, because this layer publishes no ISO codes. Filled on {f['iso3_n']:,} / {f['sov_iso3_n']:,} / {f['iso3_2_n']:,} / {f['sov_iso3_2_n']:,} of {f['rows']:,} rows. |
| `mrgid_jreg` | MRGID of the joint-regime area, on {f['jreg_n']:,} rows. |

## Quirks a query will hit

- **`doc_date` = 1899-12-31 is a placeholder** on {f['sentinel']:,} rows, not a date. Use
  `doc_year`, which is null there, or filter `doc_date > DATE '1900-01-01'`.
- **A line can be VLIZ's construction rather than a state's claim.** `origin` in
  (`Median`, `Buffer`) and `line_type` = `Connection line` are drawn by VLIZ to close the
  polygons. Check `origin` before describing a line as a boundary someone agreed to.
- **One-sided lines:** {f['territory2_null']:,} rows have no `territory2` and
  {f['eez2_null']:,} no `eez2`, because a baseline or an outer limit has one party.
- **`is_unsettled` is derived** from the four `Unsettled*` `line_type` values. It is
  VLIZ's editorial judgement, not a legal finding.
- **Distance queries need care.** `ST_Distance` on CRS84 returns degrees.
  `ST_Distance_Spheroid` in DuckDB takes two **points**, not a point and a line, and
  returns NaN on some of these lines. Rank with `ST_Distance`, then convert the winner
  with `ST_ClosestPoint` and `ST_Distance_Sphere`, as the recipe below does.
- **Use the subdivided companion for nearest-line work**: the full file holds
  {f['vertex_sum']:,} vertices and up to {f['vertex_max']:,} in one row, so a 200 NM limit
  is read whole on every probe. `{SUBDIV.name}` holds {f['sub']['pieces']:,} pieces of at
  most {f['sub']['max_vertices_requested']} vertices and repeats a line's keys per piece —
  `DISTINCT` or take the minimum per `line_id`.
- **No style here produces a legend** (line geometry). See the style descriptions.

## Recipes (every one run against this build)

How far is each vessel from the nearest maritime boundary, and what kind of boundary is
it? This is the collection's main use.

The nearest piece is found with `ST_Distance` in degrees, then the answer is converted to
metres through `ST_ClosestPoint` and `ST_Distance_Sphere`. Two DuckDB details force that
shape: `ST_Distance_Spheroid` takes two **points**, not a point and a line, and it returns
NaN on some of these geometries, while `ST_Distance_Sphere` is defined for all of them
(at the cost of a spherical rather than ellipsoidal earth, about 0.2% on a short
distance). The `&&` bounding-box filter plus the subdivided companion is what makes it
fast.

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 2.80, 51.60),      -- southern North Sea
    (636092932, 56.60, 26.20),     -- Strait of Hormuz
    (273000000, 142.80, 46.20))    -- off Sakhalin
SELECT mmsi, line_name, line_type,
       round(ST_Distance_Sphere(ST_ClosestPoint(geometry, pt), pt) / 1000.0, 2)
           AS km_to_boundary
FROM (
  SELECT v.mmsi, b.line_name, b.line_type, b.geometry, ST_Point(v.lon, v.lat) AS pt,
         row_number() OVER (PARTITION BY v.mmsi
             ORDER BY ST_Distance(b.geometry, ST_Point(v.lon, v.lat))) AS rn
  FROM vessels v JOIN read_parquet('{sub_url}') b
    ON b.geometry && ST_Expand(ST_Point(v.lon, v.lat), 3.0)
) WHERE rn = 1 ORDER BY mmsi;
```

Every contested boundary in the world, longest first:

```sql
SELECT line_name, line_type, territory1, territory2, round(length_km, 1) AS km, doc_year
FROM read_parquet('{url}')
WHERE is_unsettled
ORDER BY length_km DESC LIMIT 15;
```

What kinds of line exist, with VLIZ's own definition attached:

```sql
SELECT line_type, line_class, count(*) AS lines, round(sum(length_km)) AS km,
       any_value(line_type_desc) AS vliz_definition
FROM read_parquet('{url}')
GROUP BY 1, 2 ORDER BY lines DESC;
```

The boundaries of one state, with the treaty behind each:

```sql
SELECT line_name, line_type, origin, doc_year, round(length_km, 1) AS km, source1, url1
FROM read_parquet('{url}')
WHERE sovereign_iso3 = 'NOR' OR sovereign_iso3_2 = 'NOR'
ORDER BY length_km DESC LIMIT 15;
```

How much of the world's delimitation VLIZ computed rather than held:

```sql
SELECT origin, count(*) AS lines, round(sum(length_km)) AS km,
       round(100.0 * sum(length_km) /
             (SELECT sum(length_km) FROM read_parquet('{url}')), 1) AS pct_of_length
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY km DESC;
```

## How this file was built

`tools/collections/build_marineregions-eez-boundaries.py` fetches the WFS layer
`{mr.layer(ID)['typename']}` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`), repairs geometry with `ST_MakeValid` and keeps the linear parts,
decodes `line_type` into `line_type_desc` from VLIZ's published
[line types table]({mr.DICT_LINE}), derives `line_class`, `is_unsettled`, `doc_year` and
`vertex_count`, looks the four ISO columns up from the EEZ layer by MRGID, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer (GDAL 3.10 cannot write the Parquet-native geometry type). The
companion is `ST_Subdivide(geometry, {f['sub']['max_vertices_requested']})` dumped to one
row per piece. Tiles:

```
{tiles['command']}
```

Tile stats: {mr.tile_note(tiles)}.
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the WFS layer")
    ARGS = ap.parse_args()
    built = build_parquet()
    tiles = build_tiles()
    f = facts(built)
    write_styles()
    mr.finish(
        ID, title="Maritime Boundaries (EEZ boundary lines), Marine Regions v12",
        description=description(f),
        keywords=["maritime zones", "maritime boundaries", "baselines", "median lines", "treaties",
                  "disputed boundaries", "joint regimes", "UNCLOS", "law of the sea",
                  "Marine Regions", "VLIZ", "lines", "global"],
        columns=columns(f), styles_meta=STYLES, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), bbox=f["bbox"],
        temporal=(f"{f['year_min']}-01-01T00:00:00Z", "2023-10-25T00:00:00Z"),
        row_count=f["rows"], parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "Maritime boundaries, subdivided for nearest-line queries",
                   f"The same lines cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, keys repeated per piece.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "eez_boundary",
                      "maritime:subdivided_pieces": f["sub"]["pieces"],
                      "maritime:geometry_note": (
                          "Line geometry: no map style in this collection produces a legend in "
                          "the data browser.")})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
