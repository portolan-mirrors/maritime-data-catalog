#!/usr/bin/env python3
"""Build the `ports/marinecadastre-anchorage-areas` collection end to end.

    python tools/collections/build_marinecadastre-anchorage-areas.py [--refresh] [--skip-tiles]

Downloads MarineCadastre.gov's Anchorage.zip (one GeoPackage, NAD83) into
sources/marinecadastre/, decodes the 33 CFR 110 citation each polygon carries, checks every
cited section against the live eCFR, and writes

  staging/publish/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.{parquet,pmtiles}
  catalog/ports/marinecadastre-anchorage-areas/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402
import marinecadastre as mcad  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, entry, log as _log, match, publish_dir, step,
    style_doc, write_style_files,
)

ID = "marinecadastre-anchorage-areas"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
ZIP = "Anchorage.zip"
LAYER = "Anchorage"
GEOM = "spatial"
ATTRIBUTION = ("U.S. Coast Guard; NOAA Office for Coastal Management, MarineCadastre.gov, "
               "Anchorage Areas (33 CFR 110)")
INPORT = "https://www.fisheries.noaa.gov/inport/item/48849"
CFR110 = "https://www.ecfr.gov/current/title-33/chapter-I/subchapter-D/part-110"
ECFR_API = "https://www.ecfr.gov/api/versioner/v1/structure/2026-01-01/title-33.json"


def log(msg):
    _log(ID, msg)


# 33 CFR 110's own division, read from the eCFR structure for title 33 on 2026-12-03:
# Subpart A "Special Anchorage Areas" runs 110.4 to 110.129c, Subpart B "Anchorage Grounds"
# runs 110.130 to 110.255, and 110.1, 110.1a and 110.3 sit outside both subparts.
# (first, last) section number after the "110." prefix.
SUBPART_A = (4, 129)
SUBPART_B = (130, 255)

COLUMNS = [
    ("anchorage_name", "string",
     f"Source column `anchorageName`. The name the regulation gives the area, for example "
     f"'Rockland Harbor' or 'Anchorage A'. Not unique: 'Anchorage A' and 'Special anchorage area "
     f"A' recur in different harbours, so pair it with `location` or use `code_federal_regulations` "
     f"as the key. Populated on every row. Field list: [InPort entity AnchorageAreas]({INPORT})."),
    ("location", "string",
     f"Source column `location`. The water body and state the area is in, as MarineCadastre writes "
     f"it, for example 'Penobscot Bay, ME'. This is the only place the state appears, and the "
     f"format is free text rather than a code. See the [InPort record]({INPORT})."),
    ("anchorage_type", "string",
     "Source column `anchorageType`. MarineCadastre's one-word classification of the anchorage, "
     "already in words rather than a code: `special`, `unrestricted`, `general`, `explosives`, "
     "`fairway`, `naval`, `commercial`, `temporary`, `restricted`, `small craft`, `quarantine`, "
     "`emergency`, `safety zone`, `dead ship` or `security zone`. The producer publishes no code "
     "list or definition for these values, so they are passed through unchanged; what legally "
     "applies is the regulation in `code_federal_regulations`. Counts per value are in the README."),
    ("code_federal_regulations", "string",
     f"Source column `codeFederalRegulations`. The citation of the paragraph of 33 CFR part 110 "
     f"that designates this area, for example `110.4(b)(1)`. This is the authoritative identifier "
     f"of the designation and the nearest thing the layer has to a stable key. Read the regulation "
     f"itself at [eCFR part 110]({CFR110})."),
    ("cfr_section", "string",
     "Derived. The section part of `code_federal_regulations` with the paragraph letters stripped, "
     "for example `110.4` from `110.4(b)(1)`. One section usually designates several areas, so "
     "this groups the polygons that share one regulation."),
    ("cfr_part", "string",
     "Derived. The part number from `code_federal_regulations`, as text. Almost always `110`, but "
     "30 polygons cite another part of 33 CFR instead: `166` (shipping safety fairways and "
     "fairway anchorages), `165` (regulated navigation areas and limited access areas) and `150` "
     "(deepwater ports). Filter on this before treating a row as a part 110 anchorage. Counts are "
     "in the README."),
    ("cfr_subpart", "string",
     "Derived. Which subpart of 33 CFR 110 the section falls in, from the section number, and "
     "null when `cfr_part` is not 110: "
     "`A (special anchorage areas)` for sections 110.4 to 110.129c, `B (anchorage grounds)` for "
     "110.130 to 110.255, and `outside subparts` for 110.1, 110.1a and 110.3. The two subparts "
     "mean different things in law: 33 CFR 110.1(a) states that in a subpart A special anchorage "
     "area 'Vessels of less than 20 meters in length ... are not required to sound signals' and "
     "'are not required to exhibit anchor lights or shapes', while 110.1(b) establishes the "
     "subpart B anchorage grounds under 33 U.S.C. 471. The subpart ranges were read from the "
     f"[eCFR structure for title 33]({ECFR_API}) at build time."),
    ("cfr_section_current", "boolean",
     "Derived. True when `cfr_section` still exists anywhere in title 33 of the CFR as the live "
     "eCFR publishes it, checked at build time against the eCFR structure API. The check covers "
     "the whole title, including parts other than 110, because of the rows described under "
     "`cfr_part`. The shipped data was generated "
     "from the CFR of 2022-11-17 and MarineCadastre's maintenance frequency for this layer is "
     "'None Planned', so a false value marks a designation that has since been removed or "
     "renumbered, and a true value does not prove the text is unchanged."),
    ("effective_date", "timestamp",
     "Source column `effectiveDate`. The date the designation took effect, as published. Null on "
     "some rows (count in the README). The earliest value, 1967-12-12, is the date of the Federal "
     "Register notice that published part 110 itself (CGFR 67-46, 32 FR 17728, Dec. 12, 1967, "
     f"cited in [33 CFR 110.1]({CFR110}#p-110.1))."),
    ("effective_year", "int32",
     "Derived. Calendar year of `effective_date`, as an integer, or null when that is null."),
    *mcad.DERIVED_COLUMNS,
]

SELECT = {
    "anchorage_name": 'nullif(trim("anchorageName"), \'\')',
    "location": 'nullif(trim("location"), \'\')',
    "anchorage_type": 'nullif(trim("anchorageType"), \'\')',
    "code_federal_regulations": 'nullif(trim("codeFederalRegulations"), \'\')',
    "cfr_section": "regexp_extract(trim(\"codeFederalRegulations\"), '^([0-9]+\\.[0-9]+[a-z]?)', 1)",
    "effective_date": 'CAST("effectiveDate" AS TIMESTAMP)',
    "effective_year": 'CAST(year("effectiveDate") AS INTEGER)',
}


# --- eCFR cross-check --------------------------------------------------------------------
def cfr_sections(force: bool = False) -> tuple[set[str], int]:
    """(every section identifier in 33 CFR, number of sections in part 110), from the live eCFR.

    The whole title is needed, not just part 110: 30 of the polygons cite parts 150, 165 and 166
    instead (deepwater ports, regulated navigation areas, shipping safety fairways).
    """
    p = mc.download(ECFR_API, mc.source_dir(ID) / "ecfr-title-33-structure.json", force=force)
    d = json.loads(p.read_text())
    everything: set[str] = set()
    in_110: set[str] = set()

    def walk(node, part=None):
        if node.get("type") == "part":
            part = node.get("identifier")
        if node.get("type") == "section":
            everything.add(node["identifier"])
            if part == "110":
                in_110.add(node["identifier"])
        for c in node.get("children") or []:
            walk(c, part)

    walk(d)
    return everything, len(in_110)


def subpart_sql() -> str:
    a0, a1 = SUBPART_A
    b0, b1 = SUBPART_B
    num = "TRY_CAST(regexp_extract(cfr_section, '^[0-9]+\\.([0-9]+)', 1) AS INTEGER)"
    return (f"CASE WHEN cfr_section IS NULL OR cfr_section = '' THEN NULL "
            f"WHEN regexp_extract(cfr_section, '^([0-9]+)\\.', 1) <> '110' THEN NULL "
            f"WHEN {num} BETWEEN {a0} AND {a1} THEN 'A (special anchorage areas)' "
            f"WHEN {num} BETWEEN {b0} AND {b1} THEN 'B (anchorage grounds)' "
            f"ELSE 'outside subparts' END")


def build_parquet() -> dict:
    import duckdb

    gpkg = mcad.fetch_gpkg(ID, ZIP, force=ARGS.refresh)
    live, in_110 = cfr_sections(force=ARGS.refresh)
    log(f"eCFR 2026-01-01 edition of 33 CFR: {len(live):,} sections, {in_110} of them in part 110")
    select = dict(SELECT)
    # Three more derived columns need the section expression, so build them from it textually.
    sec = SELECT["cfr_section"]
    select["cfr_part"] = f"nullif(regexp_extract(({sec}), '^([0-9]+)\\.', 1), '')"
    select["cfr_subpart"] = subpart_sql().replace("cfr_section", f"({sec})")
    lst = ", ".join("'" + s.replace("'", "''") + "'" for s in sorted(live))
    select["cfr_section_current"] = f"({sec}) IN ({lst})"
    out = mcad.build_parquet(ID, gpkg, layer=LAYER, geom_col=GEOM, select=select,
                             columns=COLUMNS, parquet=PARQUET)
    out["live_sections"] = len(live)
    out["part_110_sections"] = in_110
    return out


TILE_PROPS = ["anchorage_name", "location", "anchorage_type", "code_federal_regulations",
              "cfr_part", "cfr_section", "cfr_subpart", "cfr_section_current", "effective_year",
              "area_km2"]


def build_tiles() -> dict:
    return mcad.poly_tiles(
        ID, PARQUET, PMTILES,
        name="US anchorage areas (33 CFR 110)",
        description="Designated anchorage areas and anchorage grounds in US waters, from "
                    "MarineCadastre.gov",
        attribution=ATTRIBUTION, include=TILE_PROPS)


# --- Styles: amber / gold family (the `ports` group) ------------------------------------
# Eight of the fifteen anchorageType values have fewer than twenty rows, so the legend is capped
# at the seven that carry the data and everything else falls through to the "other" colour.
TYPE_COLORS = [("special", "#7a4e0a"), ("unrestricted", "#c98a1d"), ("general", "#e8b43f"),
               ("explosives", "#a33b0a"), ("fairway", "#8c6f2a"), ("naval", "#5d4a86"),
               ("commercial", "#d2691e"), ("temporary", "#b8956b"), ("restricted", "#6b3410"),
               ("small craft", "#f0d9a0")]
AREA_BANDS = [(0.1, "#ffe9b8"), (0.5, "#ffd27a"), (2, "#e8b43f"), (10, "#c98a1d"),
              (50, "#7a4e0a")]
DECADE_BANDS = [(1970, "#7a4e0a"), (1990, "#c98a1d"), (2005, "#e8b43f"), (2015, "#ffd27a")]


def write_styles(f) -> None:
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    present = [r[0] for r in f["by_type"] if r[0] != "(null)"]
    colors = [(k, c) for k, c in TYPE_COLORS if k in present]
    missing = [k for k, _ in TYPE_COLORS if k not in present]
    if missing:
        raise SystemExit(f"{ID}: style match branches absent from the data: {missing}")
    s = {
        "anchorage-type.json": doc(
            "US anchorage areas by MarineCadastre anchorage type",
            P(ID, match("anchorage_type", colors, fallback="#b9b2a4"), layer_id="type",
              opacity=0.85)),
        "area-size.json": doc(
            "US anchorage areas by area",
            P(ID, step("area_km2", "#fff7e0", AREA_BANDS), layer_id="area", opacity=0.85)),
        "cfr-subpart.json": doc(
            "US anchorage areas by subpart of 33 CFR 110",
            P(ID, match("cfr_subpart", [("A (special anchorage areas)", "#c98a1d"),
                                        ("B (anchorage grounds)", "#5d4a86")],
                        fallback="#9e9e9e"), layer_id="subpart", opacity=0.85)),
        "effective-era.json": doc(
            "US anchorage areas by the era the designation took effect",
            [*P(ID, step("effective_year", "#7a4e0a", DECADE_BANDS), layer_id="era", opacity=0.85,
                flt=["has", "effective_year"]),
             *P(ID, "#9e9e9e", layer_id="no-date", opacity=0.7,
                flt=["!", ["has", "effective_year"]])]),
        "monochrome.json": doc(
            "US anchorage areas, single colour",
            P(ID, "#c98a1d", layer_id="all", opacity=0.75)),
    }
    write_style_files(CDIR, s)


STYLES_META = [
    {"file": "anchorage-type.json", "default": True, "title": "MarineCadastre anchorage type",
     "description": "Colour by the source `anchorageType`: dark amber special anchorage areas, "
                    "amber unrestricted, light amber general, red explosives, olive fairway, "
                    "violet naval, orange commercial. The eight types with fewer than twenty "
                    "polygons share the grey 'other' swatch, so the legend stays readable."},
    {"file": "area-size.json", "default": False, "title": "Area of the anchorage",
     "description": "Stepped amber by area in square kilometres: under 0.1, 0.1-0.5, 0.5-2, 2-10, "
                    "10-50 and over 50. Separates a single-berth special anchorage from an "
                    "offshore anchorage ground."},
    {"file": "cfr-subpart.json", "default": False, "title": "Subpart of 33 CFR 110",
     "description": "Amber for subpart A special anchorage areas, where vessels under 20 m need "
                    "no anchor light or sound signal, violet for subpart B anchorage grounds. "
                    "The legal distinction the type field does not make."},
    {"file": "effective-era.json", "default": False, "title": "Era the designation took effect",
     "description": "Stepped amber by the year in `effective_date`: before 1970, 1970-1989, "
                    "1990-2004, 2005-2014 and 2015 or later. Rows with no effective date take the "
                    "darkest step, so read it with the null count in the README."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every polygon in one amber tone: a plain overlay to put under a track or a "
                    "density raster. No legend, by design."},
]


# --- Facts ------------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = mcad.common_facts(PARQUET)
    f["by_type"] = q(f"""SELECT coalesce(anchorage_type, '(null)'), count(*),
                                round(sum(area_km2), 1), round(median(area_km2), 3)
                         FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_subpart"] = q(f"""SELECT coalesce(cfr_subpart, '(null, not a part 110 citation)'),
                                   count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_part"] = q(f"""SELECT coalesce(cfr_part, '(null)'), count(*),
                                count(*) FILTER (WHERE NOT cfr_section_current)
                         FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["nulls"] = q(f"""SELECT count(*) FILTER (WHERE code_federal_regulations IS NULL),
                              count(*) FILTER (WHERE effective_date IS NULL),
                              count(*) FILTER (WHERE anchorage_type IS NULL) FROM '{p}'""")[0]
    f["cfr"] = q(f"""SELECT count(DISTINCT cfr_section), count(DISTINCT code_federal_regulations),
                            count(*) FILTER (WHERE NOT cfr_section_current),
                            count(DISTINCT cfr_section) FILTER (WHERE NOT cfr_section_current)
                     FROM '{p}'""")[0]
    f["gone"] = q(f"""SELECT cfr_section, count(*) FROM '{p}' WHERE NOT cfr_section_current
                      GROUP BY 1 ORDER BY 1 LIMIT 15""")
    f["years"] = q(f"""SELECT min(effective_year), max(effective_year), count(effective_year)
                       FROM '{p}'""")[0]
    f["dates"] = q(f"SELECT min(effective_date), max(effective_date) FROM '{p}'")[0]
    f["states"] = q(f"""SELECT regexp_extract(location, ',\\s*([A-Z]{{2}})$', 1) st, count(*)
                        FROM '{p}' WHERE regexp_matches(location, ',\\s*[A-Z]{{2}}$')
                        GROUP BY 1 ORDER BY 2 DESC LIMIT 10""")
    f["biggest"] = q(f"""SELECT anchorage_name, location, anchorage_type, round(area_km2, 1)
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 8""")
    f["locations"] = q(f"SELECT count(DISTINCT location) FROM '{p}'")[0][0]
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} designated anchorage polygons in United States waters, as the "
        f"[US Coast Guard](https://www.uscg.mil/) designates them in [33 CFR part 110]({CFR110}) "
        f"and NOAA Office for Coastal Management "
        f"publishes them on [MarineCadastre.gov]({mcad.MC_DATA}). Each row carries the "
        f"regulation that creates it (`code_federal_regulations`, e.g. `110.4(b)(1)`), the "
        f"producer's one-word `anchorage_type`, the water body and state, and the date the "
        f"designation took effect. The join this exists for is \"is this vessel sitting in a "
        f"designated anchorage, and which one\": an AIS track that stops for hours inside one of "
        f"these polygons is anchored legally, and the same stop outside one is worth a second look. "
        f"Covers US waters only ({f['locations']:,} named locations from Maine to Guam); some "
        f"inland lakes are excluded, and MarineCadastre's maintenance frequency for the layer is "
        f"'None Planned', so read the vintage note in the "
        f"[README](README.md) before using it as current law. Geometry is CRS84, transformed from "
        f"the source's NAD83. **For coastal and ocean planning, not for navigation.** "
        f"[MarineCadastre data registry]({mcad.MC_DATA}) · [InPort metadata record]({INPORT}) · "
        f"[33 CFR 110 on eCFR]({CFR110}) · [license and disclaimer]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    t = entry(ID)
    return f"""
{description(f)}

## What a row is

One row per anchorage polygon: one paragraph of 33 CFR part 110 designating one area of water.
{f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the tiles. The total designated area is
{f['area'][3]:,.1f} km², from {f['area'][0]} km² (a single berth) to {f['area'][2]:,.1f} km²
(median {f['area'][1]} km²). {f['parts'][1]:,} rows are multi-part polygons, the largest with
{f['parts'][0]} parts. The whole layer is {f['verts'][3]:,} vertices; the most complex single
polygon has {f['verts'][0]:,} and only {f['verts'][2]} rows exceed 2,000, so a point-in-polygon
join over millions of vessel positions needs no `*-subdivided` companion file and none is
published.

NOAA's abstract for the layer reads: "Anchorages are well-defined navigable waters where a vessel
may safely drop anchor. The size, shape, and conditions for use of these areas can vary widely.
Generally, anchorages are not used for an indefinite duration, nor are they routinely used for
maintenance, repair, overhaul, bunkering, or sea trials." ([InPort record 48849]({INPORT}))

## What is in the data

By the producer's `anchorage_type`:

{mcad.table(f['by_type'], ('`anchorage_type`', 'Polygons', 'Total km²', 'Median km²'))}

The producer publishes no definition for these words. The subpart of 33 CFR 110 the citation
falls in does carry a legal definition, and this collection derives it:

{mcad.table(f['by_subpart'], ('`cfr_subpart`', 'Polygons'))}

Not every polygon in this "anchorage" layer is designated under part 110. The citations break
down by CFR part as follows: part 166 is shipping safety fairways and fairway anchorages, 165 is
regulated navigation areas, and 150 is deepwater ports:

{mcad.table(f['by_part'], ('`cfr_part`', 'Polygons', 'Sections gone from title 33'))}

[33 CFR 110.1(a)]({CFR110}) says of subpart A: "The areas described in subpart A of this part are
designated as special anchorage areas for the purposes of rule 30 (33 CFR 83.30) and rule 35
(33 CFR 83.35) of the Inland Navigation Rules... Vessels of less than 20 meters in length; and
barges, canal boats, scows, or other nondescript craft, are not required to sound signals required
by rule 35... Vessels of less than 20 meters are not required to exhibit anchor lights or shapes
required by rule 30." Subpart B anchorage grounds are "established, and the rules and regulations
in relation thereto adopted, pursuant to the authority contained in section 7 of the act of
March 4, 1915" (110.1(b)).

The ten locations with the most polygons, and the largest anchorages:

{mcad.table(f['states'], ('State suffix of `location`', 'Polygons'))}

{mcad.table(f['biggest'], ('`anchorage_name`', '`location`', 'Type', 'km²'))}

## Vintage

The shipped GeoPackage was generated from the Code of Federal Regulations of 2022-11-17 and
published 2023-10; the zip has not changed since (Last-Modified 2023-10-26, checked 2026-12-03),
and the [InPort record]({INPORT}) gives the maintenance frequency as "None Planned". Four years
have passed since that edition, and nothing in the file itself says whether the regulation changed
in that time. This builder checks every cited section against the live
[eCFR structure for title 33]({ECFR_API}) (the 2026-01-01 edition, which lists
{tiles.get('live_sections', 0):,} sections in title 33, {tiles.get('part_110_sections', 0)} of
them in part 110) and records the answer in `cfr_section_current`:

- {f['cfr'][1]:,} distinct paragraph citations across {f['cfr'][0]:,} distinct sections.
- {(format(f['cfr'][2], ',') + " rows (" + mcad.pct(f['cfr'][2], f['n'])
    + ") cite a section that no longer exists anywhere in title 33, spread over "
    + format(f['cfr'][3], ',') + " sections: "
    + ', '.join(f'`{s}`' for s, _ in f['gone']) + "."
   ) if f['cfr'][2] else
   "Every section cited in the data still exists in the 2026-01-01 edition of title 33, so "
   "`cfr_section_current` is true on all " + format(f['n'], ',') + " rows."}
- `cfr_section_current` being true means the section *number* still exists, not that its text or
  its boundary is unchanged, and this check cannot see a boundary that was amended in place. For
  current law, read [eCFR part 110]({CFR110}).

Other gaps: `code_federal_regulations` is null on {f['nulls'][0]} rows, `anchorage_type` on
{f['nulls'][2]}, and `effective_date` on {f['nulls'][1]}. Effective dates run
{f['dates'][0]:%Y-%m-%d} to {f['dates'][1]:%Y-%m-%d} on the {f['years'][2]:,} rows that have one.

## Accuracy and fitness

MarineCadastre's use constraint for the layer is "For coastal and ocean planning" and its access
constraint is "None" ([InPort record]({INPORT})). The geometry was built from the CFR text plus
electronic and raster navigational charts. Do not navigate with it: the polygon is a
digitisation of a legal description, and the controlling document is the regulation, not this file.
Positions are published in NAD83 and converted here to CRS84, a shift of about a metre.

## Where to fix the data

Errors in the polygons or the citations belong with the producer, not this mirror: NOAA Office for
Coastal Management, [coastal.info@noaa.gov](mailto:coastal.info@noaa.gov), via
[MarineCadastre.gov]({mcad.MC_DATA}). Errors in the regulation itself belong with the US Coast
Guard district named in the regulation.

## Further reading

- [33 CFR part 110, Anchorage Regulations, on eCFR]({CFR110})
- [InPort metadata record 48849]({INPORT}) for NOAA's own abstract, constraints and lineage
- [MarineCadastre.gov data registry]({mcad.MC_DATA})
- [MarineCadastre disclaimer]({mcad.DISCLAIMER})
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md),
  section "US MarineCadastre anchorage areas"
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: US anchorage areas (MarineCadastre, 33 CFR 110)

Polygons, one per paragraph of 33 CFR part 110 that designates an area of water
({f['n']:,} rows, {f['geom']:,} with geometry, all tiled). GeoParquet 2.0, WKB MultiPolygon in
OGC:CRS84 (transformed from the source's EPSG:4269), a `bbox` covering column, Hilbert-sorted,
zstd. US Government work, public domain; for planning, **not for navigation**.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `code_federal_regulations` | The CFR paragraph, e.g. `110.4(b)(1)`. {f['cfr'][1]:,} distinct values over {f['n']:,} rows: the closest thing to a primary key, but not unique. |
| `cfr_section` | Derived section, e.g. `110.4`. Groups the polygons of one regulation ({f['cfr'][0]:,} distinct). |
| `anchorage_name` + `location` | Human-readable pair; `anchorage_name` alone repeats across harbours. |

There is no producer-assigned stable id. The GeoPackage's `OBJECTID` is a row number in that file
and is deliberately not published here.

## Quirks a query will hit

- Vintage: the data is the CFR of 2022-11-17 with no planned maintenance.
  `cfr_section_current` records whether each cited section still exists in the live eCFR
  ({f['cfr'][2]:,} rows fail that check in this release); it cannot detect a boundary amended in
  place.
- Not every row is a part 110 anchorage. `cfr_part` is `166`, `165` or `150` on 30 rows
  (fairway anchorages, regulated navigation areas, a deepwater port). Filter on `cfr_part = '110'`
  to restrict to anchorages designated under the anchorage regulations.
- `anchorage_type` is the producer's own word, with no published code list. Nine of the fifteen
  values have fewer than twenty rows.
- `location` carries the state as a free-text suffix (`'Penobscot Bay, ME'`), not as a column.
- Null geometry: none. Invalid geometry: none after `ST_MakeValid`.
- No polygon crosses the antimeridian, although the extent spans it (Guam and Alaska are separate
  polygons on either side), so a naive bbox filter over the Pacific still works.
- Anchorages overlap: a point can fall in a special anchorage area and an anchorage ground at
  once. Expect more than one row per vessel position.
- DuckDB coordinate-order trap: `ST_Contains`, `ST_Intersects` and the rest of the planar
  predicates take this file's geometry as published, (longitude, latitude). DuckDB spatial's
  spheroid and sphere measures (`ST_Area_Spheroid`, `ST_Perimeter_Spheroid`,
  `ST_Distance_Sphere`, `ST_DWithin_Spheroid`), however, read their coordinates as
  (latitude, longitude), so they need `ST_FlipCoordinates` on both arguments or they silently
  return the wrong number (and `nan` where |longitude| > 90). Checked against DuckDB spatial
  1.5.6: London to Paris is 343.5 km flipped and 403.6 km unflipped. `area_km2` and
  `perimeter_km` in this file are already correct; the trap applies only to measurements computed
  directly with these functions.

## Recipes (run against this release)

The join this collection exists for: label each vessel position with the anchorage it sits in.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -69.0527, 44.2123),   -- Anchorage A, Penobscot Bay, ME
         (338111222, -94.7548, 29.3496),   -- Bolivar Roads Channel Anchorage B, Galveston, TX
         (367999888, -94.6221, 29.1906)    -- Galveston Entrance fairway anchorage
)
SELECT a.mmsi, p.anchorage_name, p.location, p.anchorage_type,
       p.code_federal_regulations, p.cfr_subpart, round(p.area_km2, 2) AS km2
FROM ais a
JOIN read_parquet('{url}') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi, p.area_km2;
```

Anchorages whose regulation has since been removed from title 33 of the CFR. In this release the
answer is none, so the query below returns no rows:

<!-- empty-ok -->
```sql
SELECT cfr_section, count(*) AS polygons, any_value(location) AS example_location
FROM read_parquet('{url}')
WHERE NOT cfr_section_current
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
```

Designated anchorage area per state, from the free-text `location` suffix:

```sql
SELECT regexp_extract(location, ',\\s*([A-Z]{{2}})$', 1) AS state,
       count(*) AS polygons, round(sum(area_km2), 1) AS km2
FROM read_parquet('{url}')
WHERE regexp_matches(location, ',\\s*[A-Z]{{2}}$')
GROUP BY 1 ORDER BY 3 DESC LIMIT 10;
```

Explosives and naval anchorages, which are the ones an unexpected vessel stop inside should raise
a question about:

```sql
SELECT anchorage_name, location, anchorage_type, code_federal_regulations, round(area_km2, 2) km2
FROM read_parquet('{url}')
WHERE anchorage_type IN ('explosives', 'naval')
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `ports/marinecadastre-pilot-boarding-areas`: where the pilot boards, from the same producer.
- `ports/nga-world-port-index` and `ports/osm-harbours`: the port the anchorage serves.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: the other US regulatory
  polygon layer; a stop inside one of those means something different.
- `shipping-traffic/noaa-shipping-fairways-lanes`: fairway anchorages (`anchorage_type = 'fairway'`)
  sit beside the fairways in that collection.

## How this file was built

`tools/collections/build_marinecadastre-anchorage-areas.py`:

1. Downloads `{ZIP}` from MarineCadastre's download path with `marcommon.download` and extracts
   the single GeoPackage (`tools/collections/marinecadastre.py: fetch_gpkg`).
2. Reads layer `{LAYER}` in DuckDB, transforms EPSG:4269 to OGC:CRS84, runs `ST_MakeValid`, and
   computes the geodesic area, perimeter and centroid columns.
3. Fetches the [eCFR structure for title 33]({ECFR_API}) and sets `cfr_section_current` from it
   ({tiles.get('live_sections', 0):,} sections in part 110 at build time).
4. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*

Tiles (`--collapse` keeps these small polygons visible at low zoom as points, which the styles'
circle layer draws):

```
{tiles['command']}
```
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    built = build_parquet()
    tiles = dict(built)
    tiles.update(build_tiles() if not ARGS.skip_tiles else {"command": "(skipped)"})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [mcad.GEOMETRY_COLUMN, mcad.BBOX_COLUMN]
    mcad.finish(
        ID, title="Anchorage areas in US waters (MarineCadastre, 33 CFR 110)",
        description=description(f),
        keywords=["anchorages", "anchorage grounds", "special anchorage areas", "33 CFR 110",
                  "US Coast Guard", "MarineCadastre", "United States", "polygons"],
        columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET,
        pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
        temporal=(f"{f['dates'][0]:%Y-%m-%d}T00:00:00Z", None), row_count=f["n"],
        data_title="US anchorage areas, GeoParquet (polygons)",
        pmtiles_title=f"US anchorage areas, PMTiles (layer: {ID})",
        extra_fields={"maritime:cfr_part": "33 CFR 110",
                      "maritime:cfr_edition": "2022-11-17"})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
