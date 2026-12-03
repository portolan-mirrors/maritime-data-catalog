#!/usr/bin/env python3
"""Build `maritime-security/marinecadastre-danger-zones-restricted-areas` end to end.

    python tools/collections/build_marinecadastre-danger-zones-restricted-areas.py [--refresh] [--skip-tiles]

Downloads MarineCadastre.gov's DangerZoneRestrictedArea.zip (one GeoPackage, NAD83) into
sources/marinecadastre/, decodes the 33 CFR 334 citations, checks each cited section and each
cited source URL at build time, and writes

  staging/publish/maritime-security/marinecadastre-danger-zones-restricted-areas/*.{parquet,pmtiles}
  catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import json
import subprocess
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

ID = "marinecadastre-danger-zones-restricted-areas"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
ZIP = "DangerZoneRestrictedArea.zip"
LAYER = "DangerZoneRestrictedArea"
GEOM = "Shape"
ATTRIBUTION = ("U.S. Army Corps of Engineers (33 CFR 334); NOAA Office for Coastal Management, "
               "MarineCadastre.gov")
INPORT = "https://www.fisheries.noaa.gov/inport/item/48876"
CFR334 = "https://www.ecfr.gov/current/title-33/chapter-II/part-334"
CFR334_2 = "https://www.ecfr.gov/current/title-33/section-334.2"
ECFR_API = "https://www.ecfr.gov/api/versioner/v1/structure/2026-01-01/title-33.json"

# 33 CFR 334.2, quoted in full from the eCFR (read 2026-12-03). The layer's two main
# boundaryType values are the two terms this section defines.
CFR_DEFINITIONS = {
    "Danger Zone": ("A defined water area (or areas) used for target practice, bombing, rocket "
                    "firing or other especially hazardous operations, normally for the armed "
                    "forces. The danger zones may be closed to the public on a full-time or "
                    "intermittent basis, as stated in the regulations."),
    "Restricted Area": ("A defined water area for the purpose of prohibiting or limiting public "
                        "access to the area. Restricted areas generally provide security for "
                        "Government property and/or protection to the public from the risks of "
                        "damage or injury arising from the Government's use of that area."),
}


def log(msg):
    _log(ID, msg)


COLUMNS = [
    ("boundary_name", "string",
     f"Source column `boundaryName`. The name of the area as the regulation or the chart note "
     f"gives it, for example 'Gulf of Maine off Seal Island - naval aircraft operating area'. "
     f"Populated on every row; not unique. Field list: [InPort entity "
     f"DangerZonesAndRestrictedAreas]({INPORT})."),
    ("boundary_type", "string",
     f"Source column `boundaryType`. What kind of area this is: `Restricted Area`, `Danger Zone`, "
     f"`Danger Area`, `Prohibited Area`, `Restricted Airspace`, `Torpedo Testing Area`, "
     f"`Test Area`, `Naval Operations Area` or `Missile Testing Area`. The first two are defined "
     f"in law at [33 CFR 334.2]({CFR334_2}); the rest are MarineCadastre's own words for features "
     f"it took from chart notes. Counts per value are in the README."),
    ("boundary_type_definition", "string",
     f"Derived. For the two values 33 CFR 334.2 defines, the definition verbatim from "
     f"[that section]({CFR334_2}); null for the other seven values, which the regulation does not "
     f"define. This is a decode of a coded column in the sense AGENTS.md asks for: the code list "
     f"is the CFR."),
    ("state", "string",
     "Source column `state`. Two-letter US state or territory postal abbreviation the area lies "
     "off, for example `VA`. 29 distinct values. Null where the area is not attributed to one "
     "state; see the README."),
    ("boundary_identifier", "string",
     f"Source column `boundaryIdentifier`. The citation of the regulation that creates the area, "
     f"for example `334.10(a)`, or — for the areas digitised from chart notes rather than from "
     f"regulation — a chart reference such as `See RNC 11490 (Note B)` or an FAA airspace "
     f"designator such as `R-6604A`. Populated on every row and the nearest thing to a key. Read "
     f"the regulation at [eCFR part 334]({CFR334})."),
    ("cfr_part", "string",
     "Derived. The CFR part from `boundary_identifier`, as text, or null when the identifier is "
     "not a CFR citation. Almost always `334`; one row cites part `167` (offshore traffic "
     "separation schemes)."),
    ("cfr_section", "string",
     "Derived. The section part of a CFR citation with the paragraph letters stripped, for "
     "example `334.10` from `334.10(a)`. Null for the chart-note and airspace identifiers. One "
     "section can designate several areas, so this groups them."),
    ("cfr_section_current", "boolean",
     f"Derived. True when `cfr_section` still exists anywhere in title 33 of the CFR as the live "
     f"eCFR publishes it, checked at build time against the [eCFR structure API]({ECFR_API}); "
     f"null where the row has no CFR citation. The shipped data is from 2022 and the layer has no "
     f"planned maintenance, so this is the one automatic currency check available. True means the "
     f"section number survives, not that its text or its boundary is unchanged."),
    ("instance_code", "string",
     "Source column `instanceCode`. The Federal Register history of the regulation, in the CFR's "
     "own citation style, for example '24 FR 7379, Sept. 12, 1959. Redesignated at 50 FR 42696, "
     "Oct. 22, 1985'. Free text, as published. This is the paper trail: the last date in it is "
     "when the regulation was last touched, which can be far more recent than the area itself."),
    ("agency_of_use", "string",
     "Source column `agencyOfUse`. The agency the area is reserved for, as published, for example "
     "'U.S. Navy' or 'U.S. Army, U.S. Air Force'. Several agencies are comma-separated in one "
     "string. Null on some rows. 14 distinct values; counts in the README."),
    ("agency_primary", "string",
     "Derived. The first agency named in `agency_of_use`, so a single-valued column exists to "
     "group and style by. 'U.S. Army, U.S. Air Force' becomes 'U.S. Army'. Null where "
     "`agency_of_use` is null."),
    ("effective_date", "timestamp",
     "Source column `effectiveDate`. The date of the edition of the source the boundary was taken "
     "from, as published — not the date the area was established. Populated on every row; the "
     "values cluster on CFR annual-edition dates such as 2013-07-01."),
    ("effective_year", "int32",
     "Derived. Calendar year of `effective_date`, as an integer."),
    ("boundary_description", "string",
     "Source column `boundaryDescription`. The regulation's own metes-and-bounds description of "
     "the area, for example 'A circular area with a radius of 1.5 nautical miles...'. This is the "
     "authoritative definition and the polygon is a digitisation of it. Populated on every row "
     "and up to 2,688 characters long; some values carry typographic quotation marks straight "
     "from the CFR text."),
    ("boundary_source", "string",
     "Source column `boundarySource`. Where the boundary was digitised from: "
     "`U.S. Code of Federal Regulations`, `Raster Navigational Charts`, `Federal Register` or "
     "`National Geodetic Survey`. The CFR rows are the authoritative ones; the RNC rows are "
     "traced from a chart note and are weaker evidence."),
    ("boundary_source_url", "string",
     "Source column `boundarySourceURL`. The link the producer recorded for that source. Eleven "
     "distinct values, most of them `gpo.gov/fdsys` PDF links that have since broken: see the "
     "link-rot count in the README, which is measured at build time."),
    ("contact", "string",
     "Source column `contact`. The office that controls access to the area, as the regulation "
     "names it, for example 'Commandant, First Naval District'. 179 distinct values. This is who "
     "a mariner asks about entry, and it is the most operationally useful column in the layer."),
    ("native_datum", "string",
     "Source column `nativeDatum`. The datum or projection the coordinates were originally given "
     "in before MarineCadastre put them in NAD83: `NAD83` on most rows, but also `NAD27`, "
     "`WGS84`, `Guam 1963` and several UTM zones. A row digitised from NAD27 coordinates can be "
     "tens to hundreds of metres off its true NAD83 position if the shift was not applied; the "
     "producer does not say whether it was. Counts in the README."),
    *mcad.DERIVED_COLUMNS,
]

SELECT = {
    "boundary_name": 'nullif(trim("boundaryName"), \'\')',
    "boundary_type": 'nullif(trim("boundaryType"), \'\')',
    "state": 'nullif(trim("state"), \'\')',
    "boundary_identifier": 'nullif(trim("boundaryIdentifier"), \'\')',
    "cfr_part": "nullif(regexp_extract(trim(\"boundaryIdentifier\"), '^([0-9]+)\\.[0-9]', 1), '')",
    "cfr_section": ("nullif(regexp_extract(trim(\"boundaryIdentifier\"), "
                    "'^([0-9]+\\.[0-9]+[a-z]?)', 1), '')"),
    "instance_code": 'nullif(trim("instanceCode"), \'\')',
    "agency_of_use": 'nullif(trim("agencyOfUse"), \'\')',
    "agency_primary": "nullif(trim(str_split(trim(\"agencyOfUse\"), ',')[1]), '')",
    "effective_date": 'CAST("effectiveDate" AS TIMESTAMP)',
    "effective_year": 'CAST(year("effectiveDate") AS INTEGER)',
    "boundary_description": 'nullif(trim("boundaryDescription"), \'\')',
    "boundary_source": 'nullif(trim("boundarySource"), \'\')',
    "boundary_source_url": 'nullif(trim("boundarySourceURL"), \'\')',
    "contact": 'nullif(trim("contact"), \'\')',
    "native_datum": 'nullif(trim("nativeDatum"), \'\')',
}


def cfr_sections(force: bool = False) -> tuple[set[str], int]:
    """(every section identifier in 33 CFR, number of sections in part 334), from the live eCFR."""
    p = mc.download(ECFR_API, mc.source_dir(ID) / "ecfr-title-33-structure.json", force=force)
    d = json.loads(p.read_text())
    everything: set[str] = set()
    in_334: set[str] = set()

    def walk(node, part=None):
        if node.get("type") == "part":
            part = node.get("identifier")
        if node.get("type") == "section":
            everything.add(node["identifier"])
            if part == "334":
                in_334.add(node["identifier"])
        for c in node.get("children") or []:
            walk(c, part)

    walk(d)
    return everything, len(in_334)


def url_status(url: str) -> int:
    """HTTP status of a HEAD request that follows redirects; 0 when the request itself failed."""
    p = subprocess.run(["curl", "-sIL", "--max-time", "30", "-o", "/dev/null",
                        "-w", "%{http_code}", url], capture_output=True, text=True)
    try:
        return int(p.stdout.strip() or 0)
    except ValueError:
        return 0


def build_parquet() -> dict:
    gpkg = mcad.fetch_gpkg(ID, ZIP, force=ARGS.refresh)
    live, in_334 = cfr_sections(force=ARGS.refresh)
    log(f"eCFR 2026-01-01 edition of 33 CFR: {len(live):,} sections, {in_334} of them in part 334")
    select = dict(SELECT)
    sec = SELECT["cfr_section"]
    lst = ", ".join("'" + s.replace("'", "''") + "'" for s in sorted(live))
    select["cfr_section_current"] = (f"CASE WHEN ({sec}) IS NULL THEN NULL "
                                     f"ELSE ({sec}) IN ({lst}) END")
    whens = " ".join(f"WHEN '{k}' THEN '{v.replace(chr(39), chr(39) * 2)}'"
                     for k, v in CFR_DEFINITIONS.items())
    select["boundary_type_definition"] = (
        f"CASE trim(\"boundaryType\") {whens} ELSE NULL END")
    out = mcad.build_parquet(ID, gpkg, layer=LAYER, geom_col=GEOM, select=select,
                             columns=COLUMNS, parquet=PARQUET)
    out["live_sections"] = len(live)
    out["part_334_sections"] = in_334
    return out


TILE_PROPS = ["boundary_name", "boundary_type", "state", "boundary_identifier", "cfr_section",
              "cfr_section_current", "agency_of_use", "agency_primary", "effective_year",
              "boundary_source", "contact", "native_datum", "area_km2"]


def build_tiles() -> dict:
    return mcad.poly_tiles(
        ID, PARQUET, PMTILES, name="US danger zones and restricted areas (33 CFR 334)",
        description="Military danger zones and restricted areas in US waters, from "
                    "MarineCadastre.gov",
        attribution=ATTRIBUTION, include=TILE_PROPS)


# --- Styles: crimson family (the `maritime-security` group anchor is #c21f2e) --------------
TYPE_COLORS = [("Danger Zone", "#c21f2e"), ("Restricted Area", "#7a0f17"),
               ("Danger Area", "#e4572e"), ("Prohibited Area", "#8c1a4b"),
               ("Restricted Airspace", "#b06a8a"), ("Missile Testing Area", "#f28b8f"),
               ("Torpedo Testing Area", "#d94f5c"), ("Test Area", "#a63a3a"),
               ("Naval Operations Area", "#5e1620")]
AGENCY_COLORS = [("U.S. Navy", "#7a0f17"), ("U.S. Air Force", "#c21f2e"),
                 ("U.S. Marine Corps", "#e4572e"), ("U.S. Army", "#8c1a4b"),
                 ("U.S. Coast Guard", "#2f6f9f"), ("NASA", "#6b4fa0")]
SOURCE_COLORS = [("U.S. Code of Federal Regulations", "#7a0f17"),
                 ("Raster Navigational Charts", "#e4572e"),
                 ("Federal Register", "#c21f2e"),
                 ("National Geodetic Survey", "#9a8fa8")]
AREA_BANDS = [(1, "#fde0e2"), (10, "#f28b8f"), (100, "#d94f5c"), (1000, "#c21f2e"),
              (5000, "#7a0f17")]


def write_styles(f) -> None:
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    for label, colors, rows in (("boundary_type", TYPE_COLORS, f["by_type"]),
                                ("agency_primary", AGENCY_COLORS, f["by_agency"]),
                                ("boundary_source", SOURCE_COLORS, f["by_source"])):
        present = {r[0] for r in rows}
        missing = [k for k, _ in colors if k not in present]
        if missing:
            raise SystemExit(f"{ID}: {label} style match branches absent from the data: {missing}")
    s = {
        "boundary-type.json": doc(
            "US danger zones and restricted areas by type",
            P(ID, match("boundary_type", TYPE_COLORS, fallback="#9e9e9e"), layer_id="type",
              opacity=0.8)),
        "agency.json": doc(
            "US danger zones and restricted areas by the agency they are reserved for",
            [*P(ID, match("agency_primary", AGENCY_COLORS, fallback="#9a8fa8"),
                layer_id="agency", opacity=0.8, flt=["has", "agency_primary"]),
             *P(ID, "#9e9e9e", layer_id="no-agency", opacity=0.65,
                flt=["!", ["has", "agency_primary"]])]),
        "area-size.json": doc(
            "US danger zones and restricted areas by area",
            P(ID, step("area_km2", "#fff2f3", AREA_BANDS), layer_id="area", opacity=0.8)),
        "boundary-source.json": doc(
            "US danger zones and restricted areas by what the boundary was digitised from",
            P(ID, match("boundary_source", SOURCE_COLORS, fallback="#9e9e9e"), layer_id="source",
              opacity=0.8)),
        "monochrome.json": doc(
            "US danger zones and restricted areas, single colour",
            P(ID, "#c21f2e", layer_id="all", opacity=0.7)),
    }
    write_style_files(CDIR, s)


STYLES_META = [
    {"file": "boundary-type.json", "default": True, "title": "Type of area",
     "description": "Colour by `boundary_type`: crimson danger zones (target practice, bombing, "
                    "rocket firing), dark crimson restricted areas (access prohibited or "
                    "limited), and the seven smaller chart-note types in distinct reds and "
                    "purples. The two main types are the ones 33 CFR 334.2 defines."},
    {"file": "agency.json", "default": False, "title": "Agency the area is reserved for",
     "description": "Colour by the first agency in `agency_of_use`: Navy, Air Force, Marine "
                    "Corps, Army, Coast Guard (blue, because it is not a combat range) and NASA. "
                    "Areas with no agency recorded are grey. Answers 'whose range is this'."},
    {"file": "area-size.json", "default": False, "title": "Area of the zone",
     "description": "Stepped crimson by area in square kilometres: under 1, 1-10, 10-100, "
                    "100-1,000, 1,000-5,000 and over 5,000. A few offshore operating areas are "
                    "thousands of square kilometres and dominate the total; most are small."},
    {"file": "boundary-source.json", "default": False, "title": "What the boundary came from",
     "description": "Dark crimson where the boundary was digitised from the Code of Federal "
                    "Regulations, orange where it was traced from a raster navigational chart "
                    "note, crimson from the Federal Register, grey from a National Geodetic "
                    "Survey source. A map of how much to trust each outline."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every polygon in one crimson tone: a plain overlay to put under a track or "
                    "another layer. No legend, by design."},
]


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = mcad.common_facts(PARQUET)
    f["by_type"] = q(f"""SELECT boundary_type, count(*), round(sum(area_km2), 1),
                                round(median(area_km2), 2) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_agency"] = q(f"""SELECT coalesce(agency_primary, '(null)'), count(*),
                                  round(sum(area_km2), 1) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_source"] = q(f"""SELECT boundary_source, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_state"] = q(f"""SELECT coalesce(state, '(null)'), count(*), round(sum(area_km2), 1)
                          FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
    f["by_datum"] = q(f"""SELECT coalesce(native_datum, '(null)'), count(*) FROM '{p}'
                          GROUP BY 1 ORDER BY 2 DESC""")
    f["cfr"] = q(f"""SELECT count(*) FILTER (WHERE cfr_section IS NOT NULL),
                            count(DISTINCT cfr_section), count(DISTINCT boundary_identifier),
                            count(*) FILTER (WHERE cfr_section_current IS FALSE)
                     FROM '{p}'""")[0]
    f["gone"] = q(f"""SELECT cfr_section, count(*) FROM '{p}' WHERE cfr_section_current IS FALSE
                      GROUP BY 1 ORDER BY 1 LIMIT 20""")
    f["noncfr"] = q(f"""SELECT boundary_identifier, boundary_type, state FROM '{p}'
                        WHERE cfr_section IS NULL ORDER BY 1 LIMIT 6""")
    f["noncfr_n"] = q(f"SELECT count(*) FROM '{p}' WHERE cfr_section IS NULL")[0][0]
    f["years"] = q(f"""SELECT min(effective_year), max(effective_year),
                              count(DISTINCT effective_year) FROM '{p}'""")[0]
    f["dates"] = q(f"SELECT min(effective_date), max(effective_date) FROM '{p}'")[0]
    f["contacts"] = q(f"SELECT count(DISTINCT contact) FROM '{p}'")[0][0]
    f["biggest"] = q(f"""SELECT substr(boundary_name, 1, 46), state, boundary_type,
                                coalesce(agency_primary, ''), round(area_km2, 1)
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 8""")
    f["urls"] = q(f"""SELECT boundary_source_url, count(*) FROM '{p}'
                      WHERE boundary_source_url IS NOT NULL GROUP BY 1 ORDER BY 2 DESC""")
    statuses = {u: url_status(u) for u, _ in f["urls"]}
    f["url_status"] = statuses
    f["url_dead_rows"] = sum(n for u, n in f["urls"] if statuses[u] >= 400 or statuses[u] == 0)
    f["url_dead_urls"] = sum(1 for u in statuses.values() if u >= 400 or u == 0)
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} military danger zones and restricted areas in United States waters, "
        f"designated by the US Army Corps of Engineers under "
        f"[33 CFR part 334]({CFR334}) and published by NOAA Office for Coastal Management on "
        f"[MarineCadastre.gov]({mcad.MC_DATA}). [33 CFR 334.2]({CFR334_2}) defines the two main "
        f"types: a danger zone is \"A defined water area (or areas) used for target practice, "
        f"bombing, rocket firing or other especially hazardous operations, normally for the armed "
        f"forces\", and a restricted area is \"A defined water area for the purpose of "
        f"prohibiting or limiting public access to the area\". Each row carries the regulation, "
        f"the agency the water is reserved for, the office that controls entry, the metes-and-"
        f"bounds text, and what the outline was digitised from. For AIS work this is the best "
        f"\"why is this vessel behaving oddly\" layer in US waters: a track that detours around "
        f"nothing, or a vessel loitering where no port or anchorage explains it, is often beside "
        f"a live range. **US waters only** — the companions are "
        f"`maritime-security/emodnet-military-and-munitions-areas` for Europe and "
        f"`maritime-security/osm-restricted-areas` globally. The shipped file is from 2022 and "
        f"the layer has no planned maintenance, so read the vintage note in the README before "
        f"relying on it. Geometry is CRS84, transformed from the source's NAD83. **For coastal "
        f"and ocean planning, not for navigation.** [InPort metadata record]({INPORT}) · "
        f"[MarineCadastre data registry]({mcad.MC_DATA}) · [eCFR part 334]({CFR334}) · "
        f"[license and disclaimer]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    t = entry(ID)
    url_rows = [(u[:72] + ("…" if len(u) > 72 else ""), n, f["url_status"][u])
                for u, n in f["urls"]]
    return f"""
{description(f)}

## What a row is

One row per designated area. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the
tiles, covering {f['area'][3]:,.1f} km² in total, from {f['area'][0]} km² to
{f['area'][2]:,.1f} km² (median {f['area'][1]} km²). {f['parts'][1]:,} rows are multi-part.
The layer is {f['verts'][3]:,} vertices in total, the largest polygon {f['verts'][0]:,}, and
{f['verts'][2]} rows exceed 2,000 vertices, so a point-in-polygon join over millions of vessel
positions needs no `*-subdivided` companion and none is published.

NOAA's abstract notes that the data come "as outlined by the Code of Federal Regulations (CFR) and
the Raster Navigational Charts (RNC)", and that "Other features in this dataset include: Danger
Area, Missile Testing Area, Naval Operations Area, Prohibited Area, Restricted Airspace, Test
Area, and Torpedo Testing Area" ([InPort record 48876]({INPORT})).

## What is in the data

By type. Only the first two are defined in the regulation; `boundary_type_definition` carries
those definitions verbatim and is null for the rest:

{mcad.table(f['by_type'], ('`boundary_type`', 'Polygons', 'Total km²', 'Median km²'))}

By the agency the water is reserved for (`agency_primary`, the first agency named):

{mcad.table(f['by_agency'], ('`agency_primary`', 'Polygons', 'Total km²'))}

By state or territory, the twelve with the most areas:

{mcad.table(f['by_state'], ('`state`', 'Polygons', 'Total km²'))}

The largest areas, which are the offshore operating areas rather than the coastal ranges:

{mcad.table(f['biggest'], ('`boundary_name`', 'State', 'Type', 'Agency', 'km²'))}

`contact` names {f['contacts']:,} distinct controlling offices — the office a mariner asks for
permission to enter, and the single most operationally useful column here.

## How much to trust an outline

{mcad.table(f['by_source'], ('`boundary_source`', 'Polygons'))}

The Code of Federal Regulations rows are digitisations of a legal metes-and-bounds description,
which `boundary_description` reproduces. The Raster Navigational Chart rows were traced from a
chart note instead, and their `boundary_identifier` is a chart reference rather than a citation.

Original datum, before MarineCadastre put everything in NAD83:

{mcad.table(f['by_datum'], ('`native_datum`', 'Polygons'))}

The producer does not say whether the NAD27 and Guam 1963 rows had a datum shift applied. An
unapplied NAD27 shift is tens to hundreds of metres in the conterminous US, which matters at the
edge of a live firing range.

## Citations, and the vintage caveat

{f['cfr'][0]:,} rows carry a CFR citation ({f['cfr'][2]:,} distinct identifiers over
{f['cfr'][1]:,} distinct sections). The other {f['noncfr_n']:,} identify the area by chart note or
FAA airspace designator instead, for example:

{mcad.table(f['noncfr'], ('`boundary_identifier`', '`boundary_type`', 'State'))}

The zip was last modified **2022-10-27** (checked 2026-12-03) and the
[InPort record]({INPORT}) states the time frame as 2022-07-01. This builder checks each cited
section against the live [eCFR structure for title 33]({ECFR_API}) (the 2026-01-01 edition:
{tiles.get('live_sections', 0):,} sections in title 33, {tiles.get('part_334_sections', 0)} of
them in part 334):

- {("**" + format(f['cfr'][3], ',') + " rows cite a section that no longer exists** in title 33: "
    + ', '.join(f'`{s}`' for s, _ in f['gone']) + "."
   ) if f['cfr'][3] else
   "**Every section cited in the data still exists** in the 2026-01-01 edition of title 33, so "
   "`cfr_section_current` is true wherever a citation is present."}
- The check cannot see a boundary that was amended in place, and four years of Federal Register
  notices are invisible to it. For current law, read [eCFR part 334]({CFR334}).

**Link rot in the producer's own source links.** `boundary_source_url` has
{len(f['urls'])} distinct values. Checked at build time with a redirect-following HEAD request,
{f['url_dead_urls']} of them failed, which affects {f['url_dead_rows']:,} rows
({mcad.pct(f['url_dead_rows'], f['n'])}). Every `gpo.gov/fdsys` path now redirects to
govinfo.gov, and govinfo answers some of those PDFs with a 502 — not always the same ones, so
treat the status column below as a sample from one build rather than a fixed verdict, and expect
more of these links to rot than any single run shows. The authoritative, stable substitute for
all of them is [eCFR part 334]({CFR334}):

{mcad.table(url_rows, ('`boundary_source_url`', 'Rows', 'HTTP'))}

## Accuracy and fitness

MarineCadastre's use constraint is "For coastal and ocean planning" ([InPort record]({INPORT})).
**Do not navigate with it and do not treat it as a live picture of what is active.** A danger zone
is often closed only intermittently — 33 CFR 334.2 says they "may be closed to the public on a
full-time or intermittent basis, as stated in the regulations" — and nothing in this layer says
when. The authority for entry is the office in `contact` and the regulation in
`boundary_identifier`; the broadcast authority for what is active today is the Local Notice to
Mariners.

## Where to fix the data

Errors in the polygons belong with NOAA Office for Coastal Management,
[coastal.info@noaa.gov](mailto:coastal.info@noaa.gov), through
[MarineCadastre.gov]({mcad.MC_DATA}). Errors in the regulation belong with the US Army Corps of
Engineers district, or the office named in `contact`.

## Further reading

- [33 CFR part 334, Danger Zone and Restricted Area Regulations]({CFR334}), and the definitions at
  [334.2]({CFR334_2})
- [InPort metadata record 48876]({INPORT})
- [MarineCadastre.gov data registry]({mcad.MC_DATA}) and [disclaimer]({mcad.DISCLAIMER})
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 6, which proposed this collection, and the
  [maritime-security dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/maritime-security.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: US danger zones and restricted areas (33 CFR 334)

Polygons, one per designated area ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled).
GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84 (transformed from the source's EPSG:4269), a `bbox`
covering column, Hilbert-sorted, zstd. US Government work, public domain; for planning, **not for
navigation**.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `boundary_identifier` | CFR paragraph (`334.10(a)`), chart note (`See RNC 11490 (Note B)`) or FAA designator (`R-6604A`). {f['cfr'][2]:,} distinct values over {f['n']:,} rows: the nearest thing to a key, not unique. |
| `cfr_section` | Derived section (`334.10`), null on the {f['noncfr_n']:,} non-CFR rows. Groups the areas of one regulation. |
| `state` | Two-letter postal abbreviation, for joining to US state data. |
| `contact` | The controlling office. Join on it to group a command's areas. |

The GeoPackage's `OBJECTID` is a row number in that file and is not republished.

## Quirks a query will hit

- **This is not a live activity picture.** A danger zone can be active intermittently and the
  layer says nothing about when. Treat a hit as "there is a reason to look", not "the range is hot".
- {f['noncfr_n']:,} rows have no CFR citation (chart notes and airspace designators), so
  `cfr_section` and `cfr_section_current` are null there. Use `IS FALSE`, not `= false`, when you
  filter on the currency flag, or three-valued logic will drop those rows silently.
- `agency_of_use` can name several agencies in one comma-separated string; `agency_primary` is the
  first of them.
- `effective_date` is the date of the *source edition*, not of the designation. Every row has one,
  and the values cluster on CFR annual-edition dates ({f['years'][0]} to {f['years'][1]},
  {f['years'][2]} distinct years).
- `boundary_description` is up to 2,688 characters and contains typographic quotes from the CFR.
- {f['url_dead_rows']:,} rows carried a `boundary_source_url` that did not resolve when this
  release was built; the `gpo.gov/fdsys` links are rotting generally. Use `boundary_identifier`
  against [eCFR part 334]({CFR334}) instead.
- One polygon ('Brickyard Creek and tributaries and the Broad River at Beaufort') is a degenerate
  four-vertex shape of 1e-06 km², so `area_km2` is not usable as a filter for "real" areas without
  a floor. It is kept because the rule is to keep every source row.
- Areas overlap each other and overlap anchorages and fairways; expect several rows per position.
- No polygon crosses the antimeridian, although the extent spans it.
- **DuckDB coordinate-order trap.** `ST_Contains` and `ST_Intersects` take this file's
  (longitude, latitude) geometry as published, but `ST_Area_Spheroid`, `ST_Distance_Sphere` and
  `ST_DWithin_Spheroid` read coordinates as (latitude, longitude) and need `ST_FlipCoordinates`,
  or points built in (lat, lon) order. `area_km2` and `perimeter_km` already account for it.

## Recipes (run against this release)

The join this collection exists for: is this vessel inside a danger zone or restricted area, whose
is it, and who controls entry?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -75.9900, 36.8500),   -- off Virginia Beach, VA
         (338111222, -117.2500, 32.6600),  -- San Diego approaches, CA
         (367999888, -81.3000, 30.3900)    -- off Jacksonville, FL
)
SELECT a.mmsi, d.boundary_name, d.boundary_type, d.agency_primary, d.contact,
       d.boundary_identifier, round(d.area_km2, 1) AS km2
FROM ais a
JOIN read_parquet('{url}') d
  ON ST_Contains(d.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi, d.area_km2;
```

Live-fire style areas by agency and total water reserved:

```sql
SELECT agency_primary, count(*) AS areas, round(sum(area_km2), 1) AS km2
FROM read_parquet('{url}')
WHERE boundary_type IN ('Danger Zone', 'Danger Area', 'Missile Testing Area',
                        'Torpedo Testing Area', 'Test Area')
GROUP BY 1 ORDER BY 3 DESC;
```

The regulation's own words for one area, which is what you cite rather than the polygon:

```sql
SELECT boundary_identifier, boundary_type, boundary_type_definition,
       substr(boundary_description, 1, 240) AS description_start, instance_code
FROM read_parquet('{url}')
WHERE boundary_identifier = '334.10(a)';
```

Areas whose outline was traced from a chart note rather than from the CFR, which are the ones to
treat with most caution:

```sql
SELECT boundary_name, state, boundary_type, boundary_identifier, round(area_km2, 2) AS km2
FROM read_parquet('{url}')
WHERE boundary_source = 'Raster Navigational Charts'
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `maritime-security/emodnet-military-and-munitions-areas`: the European companion.
- `maritime-security/osm-restricted-areas`: global but patchy.
- `ports/marinecadastre-anchorage-areas`: naval anchorages often sit inside these areas.
- `shipping-traffic/noaa-shipping-fairways-lanes`: fairways are routed around them.
- `derived/risk-areas`: the planned collection that will union the risk layers.

## How this file was built

`tools/collections/build_marinecadastre-danger-zones-restricted-areas.py`:

1. Downloads `{ZIP}` with `marcommon.download` and extracts the single GeoPackage
   (`tools/collections/marinecadastre.py: fetch_gpkg`).
2. Reads layer `{LAYER}` in DuckDB, transforms EPSG:4269 to OGC:CRS84, runs `ST_MakeValid`, and
   computes the geodesic size and centroid columns.
3. Fetches the [eCFR structure for title 33]({ECFR_API}) for `cfr_section_current`, and attaches
   the verbatim 33 CFR 334.2 definitions as `boundary_type_definition`.
4. HEADs each distinct `boundary_source_url` to measure link rot for the README.
5. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*

Tiles (`--collapse` keeps the small coastal ranges visible at low zoom as points, which the
styles' circle layer draws):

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
    tiles = dict(build_parquet())
    tiles.update(build_tiles() if not ARGS.skip_tiles else {"command": "(skipped)"})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [mcad.GEOMETRY_COLUMN, mcad.BBOX_COLUMN]
    mcad.finish(
        ID, title="Danger zones and restricted areas in US waters (33 CFR 334)",
        description=description(f),
        keywords=["danger zones", "restricted areas", "military areas", "firing ranges",
                  "33 CFR 334", "US Army Corps of Engineers", "MarineCadastre",
                  "United States", "polygons"],
        columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET,
        pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
        temporal=(f"{f['dates'][0]:%Y-%m-%d}T00:00:00Z", f"{f['dates'][1]:%Y-%m-%d}T00:00:00Z"),
        row_count=f["n"],
        data_title="US danger zones and restricted areas, GeoParquet (polygons)",
        pmtiles_title=f"US danger zones and restricted areas, PMTiles (layer: {ID})",
        extra_fields={"maritime:cfr_part": "33 CFR 334"})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
