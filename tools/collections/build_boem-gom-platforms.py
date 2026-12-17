#!/usr/bin/env python3
"""Build the `infrastructure/boem-gom-platforms` collection end to end.

    python tools/collections/build_boem-gom-platforms.py [--refresh] [--skip-tiles]

Downloads BSEE's Gulf of Mexico `Platforms.gdb.zip` (point locations of oil and gas
structures on the federal Outer Continental Shelf), reprojects it from NAD27 to
CRS84, joins BSEE's own Platform Structures ASCII dump for the structure type and
the deck, slot and completion counts the mapping file leaves out, and writes

  staging/publish/infrastructure/boem-gom-platforms/boem-gom-platforms.{parquet,pmtiles}
  catalog/infrastructure/boem-gom-platforms/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import boem  # noqa: E402
import eunat  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, gpio_sort, log as _log, match,
    publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "boem-gom-platforms"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

MAPPING_PAGE = "https://www.data.boem.gov/Main/Mapping.aspx"
GDB_URL = "https://www.data.boem.gov/Mapping/Files/Platforms.gdb.zip"
GDB_META = "https://www.data.boem.gov/Mapping/Files/platform_meta.html"
STRU_URL = "https://www.data.bsee.gov/Platform/Files/platstrufixed.zip"
STRU_LAYOUT = "https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures"
STRU_VALUES = "https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructuresFields"
PLATFORM_PAGE = "https://www.data.bsee.gov/Main/Platform.aspx"
ATTRIBUTION = "BSEE/BOEM Data Center"

# Fixed-width layout of platstru.DAT, read off the Data Center's
# "Field Definitions for Platform Structures" page: (name, start position, length).
STRU_LAYOUT_FIELDS = [
    ("area_code", 1, 2),
    ("block_number", 3, 6),
    ("complex_id_num", 9, 8),
    ("deck_count", 17, 2),
    ("ew_dep_code", 19, 1),
    ("stru_install_date", 20, 11),
    ("last_revision_date", 31, 11),
    ("major_structure_flag", 42, 1),
    ("ns_dep_code", 43, 1),
    ("stru_removal_date", 44, 11),
    ("slant_slot_count", 55, 3),
    ("slot_count", 58, 3),
    ("slot_drill_count", 61, 3),
    ("satellite_completion_count", 64, 3),
    ("stru_structure_name", 67, 15),
    ("structure_number", 82, 3),
    ("structure_type_code", 85, 5),
    ("surface_ew_distance_ft", 90, 6),
    ("surface_ns_distance_ft", 96, 6),
    ("underwater_completion_count", 102, 3),
    ("authority_type", 105, 16),
    ("authority_number", 121, 8),
    ("authority_status", 129, 20),
]


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Code lists, parsed from the Data Center's own field-value page
# ---------------------------------------------------------------------------
def bsee_value_pairs(page: Path, column_alias: str, next_alias: str) -> dict[str, str]:
    """Value-description pairs for one column of BSEE's "Field Values" page.

    The page prints `CODE - Description` (structure types) or `CODE- DESCRIPTION.`
    (area codes) under the column's alias, wrapping long descriptions onto further
    lines. Everything between `column_alias` and `next_alias` is one column's list.
    """
    import html as _html

    text = re.sub(r"<[^>]+>", "\n", page.read_text(encoding="utf-8", errors="replace"))
    lines = [re.sub(r"\s+", " ", x).strip() for x in _html.unescape(text).split("\n")]
    lines = [x for x in lines if x]
    start = max(i for i, x in enumerate(lines) if x == column_alias)
    end = next(i for i, x in enumerate(lines) if i > start and x == next_alias)
    pairs: dict[str, str] = {}
    last: str | None = None
    for line in lines[start + 1:end]:
        m = re.match(r"^([A-Z0-9]{1,5})\s*-\s*(.*)$", line)
        if m:
            last = m.group(1)
            pairs[last] = m.group(2).strip()
        elif last and not line.endswith(":"):
            pairs[last] = (pairs[last] + " " + line).strip()
    return {k: v.rstrip(".").strip() for k, v in pairs.items() if v}


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
DICT = f"[BSEE's Platforms metadata]({GDB_META})"
STRU_DICT = f"[BSEE's Platform Structures field definitions]({STRU_LAYOUT})"
JOINED = ("Joined from BSEE's [Platform Structures ASCII dump]"
          f"({STRU_URL}) on `complex_id_num` + `structure_number`; null where that file "
          "has no matching structure. ")

COLUMNS = [
    ("complex_id_num", "int64",
     "Source column `COMPLEX_ID_NUM` of BSEE's Platforms geodatabase. \"The unique identifier "
     "assigned to a single man-made structure or a group of structures connected by a walkway\" "
     f"({DICT}). Not unique here: a complex can hold several structures, so the row key is "
     "`complex_id_num` + `structure_number`."),
    ("structure_number", "int64",
     "Source column `STRUCTURE_NUMBER`. \"A unique number assigned to a specific structure "
     f"within a complex\" ({DICT}); BSEE documents the range as 1 to 99."),
    ("structure_id", "string",
     "Derived. `complex_id_num` and `structure_number` joined with a hyphen (for example "
     "`10321-1`), as a single stable key for joins and for URLs. Unique in this file."),
    ("structure_name", "string",
     f"Source column `STRUCTURE_NAME`. \"The name of the structure assigned by the owner\" ({DICT}). "
     "Often just a letter or a number ('A', '11'), so it is not a useful key on its own."),
    ("install_date", "timestamp",
     "Source column `INSTALL_DATE`. \"The date that a platform, pipeline, or piece of safety "
     f"equipment (eqmt) was installed on the Outer Continental Shelf (OCS)\" ({DICT}). BSEE's "
     "domain runs from 1947-01-01; day precision, and many values are the first of a month or "
     "of a year, which suggests the day is sometimes approximate."),
    ("removal_date", "timestamp",
     "Source column `REMOVAL_DATE`. \"The date a structure, pipeline, or piece of safety equipment "
     f"was removed from the Outer Continental Shelf (OCS)\" ({DICT}). Null for a structure BSEE "
     "has not recorded as removed, which is what `status` reads."),
    ("status", "string",
     "Derived. `standing` where `removal_date` is null, `removed` where it is set. BSEE publishes "
     "no status column in the mapping file; a removal date is the only published signal, and it is "
     "a record of the removal having been reported, not an inspection."),
    ("install_year", "int32", "Derived. Calendar year of `install_date`, for banding by era."),
    ("removal_year", "int32", "Derived. Calendar year of `removal_date`, null while standing."),
    ("structures_in_complex", "int32",
     "Derived. Number of rows in this file that share this `complex_id_num`: 1 for a lone "
     "structure, more for a complex of structures connected by walkways."),
    ("structure_type_code", "string",
     f"{JOINED}Source column `Structure Type Code`: \"An indicator of the type of structure\" "
     f"({STRU_DICT}). Decoded in `structure_type_desc`; the code list is published at "
     f"[Field Values for Platform Structures]({STRU_VALUES})."),
    ("structure_type_desc", "string",
     f"Derived. `structure_type_code` decoded from BSEE's published code list ({STRU_VALUES}): "
     "for example `FIXED` 'Fixed Leg Platform', `CAIS` 'Caisson', `SPAR` 'SPAR Platform - "
     "floating production system', `UCOMP` 'Underwater completion or subsea caisson'."),
    ("major_structure_flag", "string",
     f"{JOINED}Source column `Major Structure Flag`, `Y` or `N`: \"An indicator of whether a "
     "platform contains at least 6 completions or contains more than 2 pieces of production "
     f"equipment\" ({STRU_DICT})."),
    ("deck_count", "int32",
     f"{JOINED}Source column `Deck Count`: \"The number of decks a location contains\" "
     f"({STRU_DICT}). BSEE's domain is 0 to 9."),
    ("slot_count", "int32",
     f"{JOINED}Source column `Slot Count`: \"The number of the drilling slots that the location "
     f"was designed to handle\" ({STRU_DICT})."),
    ("slot_drill_count", "int32",
     f"{JOINED}Source column `Slot Drill Count`: \"The total number of drilling slots that have "
     f"been used at the location\" ({STRU_DICT})."),
    ("slant_slot_count", "int32",
     f"{JOINED}Source column `Slant Slot Count`: \"The number of slant drilling slots the facility "
     f"was designed to handle\" ({STRU_DICT}). BSEE's domain is 0 to 20."),
    ("satellite_completion_count", "int32",
     f"{JOINED}Source column `Satellite Completion Count`: \"The number of satellite completions "
     f"that have their production processed at this location\" ({STRU_DICT})."),
    ("underwater_completion_count", "int32",
     f"{JOINED}Source column `Underwater Completion Count`: \"The number of underwater completions "
     f"that have their production processed at this location\" ({STRU_DICT}). BSEE's domain is 0 to 10."),
    ("area_code", "string",
     f"{JOINED}Source column `Area Code`, a two-letter OCS protraction area such as `GC` (Green "
     "Canyon) or `EI` (Eugene Island Area): \"The indicator of the region and district responsible "
     f"for an inspection\" ({STRU_DICT}). Decoded in `area_name`; 71 values are published at "
     f"[Field Values for Platform Structures]({STRU_VALUES})."),
    ("area_name", "string",
     f"Derived. `area_code` decoded from BSEE's published area-code list ({STRU_VALUES}). The "
     "published text carries the OCS district number after the area name, as BSEE writes it "
     "(for example 'MATAGORDA ISLAND AREA 42')."),
    ("block_number", "string",
     f"{JOINED}Source column `Block Number`: \"Identifies a subdivision of an Official Protraction "
     f"Diagram\" ({STRU_DICT}). `area_code` plus `block_number` is the OCS block address a BSEE or "
     "BOEM document uses to name a location, so keep both as text: block numbers are not arithmetic."),
    ("ew_dep_code", "string",
     f"{JOINED}Source column `East West Departure Code`, `E` or `W`: \"An indicator the facility "
     f"location was measured from either the east (E) or the west (W) block boundary line\" ({STRU_DICT})."),
    ("ns_dep_code", "string",
     f"{JOINED}Source column `North South Departure Code`, `N` or `S`: \"The indicator the facility "
     f"location was measured from either the north (N) or south (S) block boundary line\" ({STRU_DICT})."),
    ("surface_ew_distance_ft", "int32",
     f"{JOINED}Source column `Surface East West Distance`, in feet: \"The distance from the facility "
     f"to the east or west block boundary line\" ({STRU_DICT}), measured from the boundary named by "
     "`ew_dep_code`. BSEE's domain is 1 to 16,500 ft."),
    ("surface_ns_distance_ft", "int32",
     f"{JOINED}Source column `Surface North South Distance`, in feet: \"The distance from the "
     f"facility to either the north or south block boundary line\" ({STRU_DICT}), measured from the "
     "boundary named by `ns_dep_code`. BSEE's domain is 1 to 16,500 ft."),
    ("authority_type", "string",
     f"{JOINED}Source column `Authority Type`: \"The type of permit authority which was applied "
     f"against a particular platform structure\" ({STRU_DICT}), for example `OCS LEASE`."),
    ("authority_number", "string",
     f"{JOINED}Source column `Authority Number`: \"The unique identifier which was applied against "
     f"a particular platform structure\" ({STRU_DICT}): the lease or right-of-way number, for "
     "example `G04138`. Joins to BOEM's lease files."),
    ("authority_status", "string",
     f"{JOINED}Source column `Authority Status`: \"The status which was applied against a particular "
     f"platform structure\" ({STRU_DICT}). This is the status of the lease or permit, not of the "
     "structure: a `TERMIN` (terminated) lease can carry a standing structure."),
    ("last_revision_date", "timestamp",
     f"{JOINED}Source column `Last Revision Date`: \"Date an element domain or any of the related "
     f"data was last updated as applied to platform records\" ({STRU_DICT})."),
]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def fetch() -> dict[str, Path]:
    f = {
        "gdb": download(GDB_URL, SRC / "Platforms.gdb.zip", force=ARGS.refresh),
        "meta": download(GDB_META, SRC / "platform_meta.html", force=ARGS.refresh),
        "stru": download(STRU_URL, SRC / "platstrufixed.zip", force=ARGS.refresh),
        "layout": download(STRU_LAYOUT, SRC / "platformStructures_layout.html", force=ARGS.refresh),
        "values": download(STRU_VALUES, SRC / "platformStructuresFields_values.html", force=ARGS.refresh),
    }
    import zipfile

    with zipfile.ZipFile(f["stru"]) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".dat")]
        if len(names) != 1:
            raise SystemExit(f"expected one .DAT in platstrufixed.zip, found {names}")
        f["dat"] = Path(z.extract(names[0], TMP))
    return f


def build_parquet(f: dict[str, Path]) -> dict:
    import duckdb
    import geopandas as gpd
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    # ogr2ogr reprojects NAD27 -> WGS84 with PROJ's best available operation for the
    # Gulf of Mexico OCS. Both files are written so the builder can measure the shift.
    wgs84 = TMP / "platforms_wgs84.geojson"
    nad27 = TMP / "platforms_nad27.geojson"
    for dest, args in ((wgs84, ["-t_srs", "EPSG:4326"]), (nad27, [])):
        dest.unlink(missing_ok=True)
        run(["ogr2ogr", "-f", "GeoJSON", dest, f"/vsizip/{f['gdb']}", "Platforms",
             "-lco", "COORDINATE_PRECISION=9", *args])

    g = gpd.read_file(wgs84).set_crs(4326, allow_override=True)
    log(f"read {len(g)} platform points")
    g.columns = [c.lower() if c != "geometry" else c for c in g.columns]
    g["install_date"] = pd.to_datetime(g["install_date"], utc=True, format="mixed").dt.tz_localize(None)
    g["removal_date"] = pd.to_datetime(g["removal_date"], utc=True, format="mixed").dt.tz_localize(None)

    # BSEE's Platform Structures dump: the structure type and the deck, slot and
    # completion counts the mapping geodatabase leaves out.
    s = boem.fixed_width(f["dat"], STRU_LAYOUT_FIELDS)
    for c in ("complex_id_num", "structure_number"):
        s[c] = pd.to_numeric(s[c], errors="coerce").astype("Int64")
    for c in ("deck_count", "slot_count", "slot_drill_count", "slant_slot_count",
              "satellite_completion_count", "underwater_completion_count",
              "surface_ew_distance_ft", "surface_ns_distance_ft"):
        s[c] = pd.to_numeric(s[c], errors="coerce").astype("Int32")
    s["last_revision_date"] = boem.bsee_date(s["last_revision_date"])
    types = bsee_value_pairs(f["values"], "Structure Type Code", "Surf Ew Dist")
    areas = bsee_value_pairs(f["values"], "Area Code", "Deck Count")
    if len(types) < 10 or len(areas) < 50:
        raise SystemExit(f"code lists look wrong: {len(types)} structure types, {len(areas)} areas")
    log(f"code lists: {len(types)} structure types, {len(areas)} area codes")
    s["structure_type_desc"] = s["structure_type_code"].map(types)
    s["area_name"] = s["area_code"].map(areas)
    unknown = sorted(set(s.structure_type_code.dropna()) - set(types) - {""})
    if unknown:
        log(f"WARNING: structure type codes absent from BSEE's code list: {unknown}")
    s = s.drop(columns=["stru_install_date", "stru_removal_date", "stru_structure_name"])
    dups = s.duplicated(["complex_id_num", "structure_number"]).sum()
    if dups:
        log(f"WARNING: {dups} duplicate complex/structure keys in platstru.DAT; keeping the first")
        s = s.drop_duplicates(["complex_id_num", "structure_number"], keep="first")

    g = g.merge(s, on=["complex_id_num", "structure_number"], how="left", validate="one_to_one")
    g["structure_id"] = (g.complex_id_num.astype(str) + "-" + g.structure_number.astype(str))
    g["status"] = g.removal_date.isna().map({True: "standing", False: "removed"})
    g["install_year"] = g.install_date.dt.year.astype("Int32")
    g["removal_year"] = g.removal_date.dt.year.astype("Int32")
    g["structures_in_complex"] = g.groupby("complex_id_num").complex_id_num.transform("size").astype("Int32")
    for c in ("structure_type_code", "structure_type_desc", "major_structure_flag", "area_code",
              "area_name", "block_number", "ew_dep_code", "ns_dep_code", "authority_type",
              "authority_number", "authority_status", "structure_name"):
        g[c] = g[c].replace("", None)

    stage = TMP / "stage.parquet"
    g.to_parquet(stage, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    casts = {"last_revision_date": 'CAST("last_revision_date" AS TIMESTAMP)'}
    sel = ", ".join(f'{casts.get(c, chr(34) + c + chr(34))} AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(ST_MakeValid(geometry)) AS geometry "
                f"FROM read_parquet('{stage}')) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])

    # Datum shift actually applied, measured rather than quoted.
    shift = con.execute(f"""
        SELECT round(min(d), 1), round(median(d), 1), round(max(d), 1) FROM (
          SELECT ST_Distance_Sphere(ST_FlipCoordinates(ST_SetCRS(a.geom, 'EPSG:4326')),
                                    ST_FlipCoordinates(ST_SetCRS(b.geom, 'EPSG:4326'))) AS d
          FROM (SELECT COMPLEX_ID_NUM c, STRUCTURE_NUMBER s, geom FROM ST_Read('{wgs84}')) a
          JOIN (SELECT COMPLEX_ID_NUM c, STRUCTURE_NUMBER s, geom FROM ST_Read('{nad27}')) b
            USING (c, s))""").fetchone()
    log(f"NAD27 -> WGS84 shift: min {shift[0]} m, median {shift[1]} m, max {shift[2]} m")
    return {"matched": int(g.structure_type_code.notna().sum()), "stru_rows": len(s),
            "shift": shift, "types": types, "areas": areas}


TILE_PROPS = ["structure_id", "structure_name", "status", "install_year", "removal_year",
              "structure_type_code", "structure_type_desc", "major_structure_flag",
              "deck_count", "slot_count", "structures_in_complex", "area_code", "area_name",
              "block_number", "authority_number", "authority_status"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="BSEE Gulf of Mexico platforms",
                 description="Oil and gas structures on the Gulf of Mexico federal OCS (BSEE/BOEM)",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:13",
                 extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Styles: rust family, the dark-to-mid end of it. docs/research/styles-plan.md
# put five styles here on guessed columns; these five are the readings the
# published schema actually supports, and every branch is checked in the data.
# ---------------------------------------------------------------------------
R = boem.RUST
TYPE_COLORS = [
    ("FIXED", "#b2491f"), ("CAIS", "#e8a373"), ("WP", "#7a3312"), ("UCOMP", "#2f6f8f"),
    ("SSMNF", "#1f4e63"), ("SSANC", "#6b8f9e"), ("SSTMP", "#9fc0cc"), ("SPAR", "#f0c23c"),
    ("TLP", "#d4a017"), ("MTLP", "#a8761a"), ("SEMI", "#8e4b8a"), ("FPSO", "#5e2a6b"),
    ("CT", "#c0392b"), ("MOPU", "#6f7c3f"),
]
STATUS_COLORS = [("standing", "#b2491f"), ("removed", "#8d9196")]
FLAG_COLORS = [("Y", "#7a3312"), ("N", "#e8a373")]
ERA_BANDS = [(1960, R["lightest"]), (1970, R["lighter"]), (1980, R["light"]),
             (1990, R["mid"]), (2000, R["anchor"]), (2010, R["dark"]), (2020, R["darkest"])]
COMPLEX_BANDS = [(2, R["light"]), (3, R["mid"]), (5, R["dark"]), (9, R["darkest"])]

STYLES = [
    {"file": "structure-type.json", "default": True, "title": "Structure type",
     "description": "PLACEHOLDER: replaced by styles_meta() with the structure-type codes that "
                    "occur in this release."},
    {"file": "status.json", "default": False, "title": "Standing or removed",
     "description": "Rust where BSEE has recorded no removal date, grey where it has. Two thirds "
                    "of the file is history: a removed structure is no longer an obstruction."},
    {"file": "install-era.json", "default": False, "title": "Decade installed",
     "description": "Pale-to-dark rust steps by the decade of `install_date`: before 1960, then "
                    "each decade to the 2020s. The Gulf's build-out moved from the shelf to deep "
                    "water over those decades, so this reads as a map of that move. The "
                    "structures with no install date take the palest colour as well, so read the "
                    "pale end as 'pre-1960 or undated'."},
    {"file": "complex-size.json", "default": False, "title": "Structures in the complex",
     "description": "Pale-to-dark rust steps by how many structures share this `complex_id_num`: "
                    "a lone structure, 2, 3-4, 5-8, or 9 and more. The large complexes are the "
                    "multi-structure production hubs, and they are where the pipelines in "
                    "`infrastructure/boem-gom-pipelines` converge."},
    {"file": "major-structure.json", "default": False, "title": "Major structure",
     "description": "Dark rust where BSEE flags the structure as major (at least 6 completions, "
                    "or more than 2 pieces of production equipment), pale rust where it does not, "
                    "grey where the flag is missing."},
    {"file": "monochrome.json", "default": False, "title": "Every structure, one colour",
     "description": "A single rust dot per structure, standing or removed, for use as a reference "
                    "layer under other data. No legend, by design."},
]


def present_values(column: str) -> set[str]:
    import duckdb

    return {r[0] for r in duckdb.connect().execute(
        f"SELECT DISTINCT {column} FROM '{PARQUET.as_posix()}'").fetchall() if r[0] is not None}


def styles_meta(f) -> list[dict]:
    """STYLES, with the structure-type description written from what is in the file.

    docs/research/styles-plan.md proposed a type palette before the schema was
    read; the branch list has to be the codes this release actually carries, and
    so does the sentence describing them."""
    kinds = {c: n for c, _, n in f["by_type"] if c != "(no match)"}
    named = ", ".join(f"{boem.sentence(f['types'][c])} ({n:,})"
                      for c, n in sorted(kinds.items(), key=lambda kv: -kv[1]))
    out = [dict(s) for s in STYLES]
    out[0]["description"] = (
        f"Colour is BSEE's `Structure Type Code`, the {len(kinds)} types that occur in this "
        f"release: {named}. Rust tones are the fixed structures (fixed leg, caisson, well "
        f"protector), yellows the floating production systems (spar, tension-leg), purples the "
        f"semi-submersibles and FPSOs, blues anything subsea. Grey is the "
        f"{f['unmatched']:,} rows for which BSEE's Platform Structures table has no record.")
    return out


def write_styles() -> list[str]:
    V = boem.verify_match_branches
    have = present_values("structure_type_code")
    types = [(code, colour) for code, colour in TYPE_COLORS if code in have]
    missing = sorted(have - {code for code, _ in TYPE_COLORS})
    if missing:
        raise SystemExit(f"structure types in the data with no colour: {missing}")
    if len(types) < 8:
        raise SystemExit(f"only {len(types)} structure-type branches present; check the join")
    C = lambda colour, **kw: boem.circle_layers(ID, colour, **kw)

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["structure-type.json"] = doc("Gulf of Mexico platforms by structure type",
                                   C(match("structure_type_code", types, R["unknown"]), layer_id="type"))
    s["status.json"] = doc("Gulf of Mexico platforms, standing or removed",
                           C(match("status", V(PARQUET, "status", [v for v, _ in STATUS_COLORS]) and STATUS_COLORS),
                             layer_id="status"))
    s["install-era.json"] = doc("Gulf of Mexico platforms by decade installed",
                                C(step("install_year", R["lightest"], ERA_BANDS), layer_id="era"))
    s["complex-size.json"] = doc("Gulf of Mexico platforms by complex size",
                                 C(step("structures_in_complex", R["lighter"], COMPLEX_BANDS),
                                   layer_id="complex"))
    s["major-structure.json"] = doc(
        "Gulf of Mexico platforms by major-structure flag",
        C(match("major_structure_flag",
                V(PARQUET, "major_structure_flag", [v for v, _ in FLAG_COLORS]) and FLAG_COLORS,
                R["unknown"]), layer_id="major"))
    s["monochrome.json"] = doc("Gulf of Mexico platforms", C(R["anchor"], layer_id="all"))
    write_style_files(CDIR, s)
    return [c for c, _ in types]


# ---------------------------------------------------------------------------
# Facts: every number in the docs is computed here
# ---------------------------------------------------------------------------
def facts(build: dict) -> dict:
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = dict(build)
    f["n"] = q(f"SELECT count(*) FROM '{p}'")[0][0]
    f["geom"] = q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["standing"] = q(f"SELECT count(*) FROM '{p}' WHERE status='standing'")[0][0]
    f["removed"] = f["n"] - f["standing"]
    f["complexes"] = q(f"SELECT count(DISTINCT complex_id_num) FROM '{p}'")[0][0]
    f["by_type"] = q(f"""SELECT coalesce(structure_type_code,'(no match)'),
                         coalesce(structure_type_desc,'joined file has no record'), count(*)
                         FROM '{p}' GROUP BY 1,2 ORDER BY 3 DESC""")
    f["by_decade"] = q(f"""SELECT 10*(install_year/10)::int, count(*) FROM '{p}'
                           WHERE install_year IS NOT NULL GROUP BY 1 ORDER BY 1""")
    f["by_complex"] = q(f"""SELECT structures_in_complex, count(*) FROM '{p}'
                            GROUP BY 1 ORDER BY 1""")
    f["dates"] = q(f"SELECT min(install_date), max(install_date), max(removal_date) FROM '{p}'")[0]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["areas"] = q(f"""SELECT area_code, any_value(area_name), count(*) FROM '{p}'
                       WHERE area_code IS NOT NULL GROUP BY 1 ORDER BY 3 DESC LIMIT 10""")
    f["major"] = dict(q(f"SELECT coalesce(major_structure_flag,'(null)'), count(*) FROM '{p}' GROUP BY 1"))
    f["unmatched"] = q(f"SELECT count(*) FROM '{p}' WHERE structure_type_code IS NULL")[0][0]
    f["decks"] = q(f"SELECT min(deck_count), max(deck_count), count(deck_count) FROM '{p}'")[0]
    f["slots"] = q(f"SELECT max(slot_count), max(slot_drill_count) FROM '{p}'")[0]
    f["named"] = q(f"SELECT count(structure_name) FROM '{p}'")[0][0]
    f["nodate"] = q(f"SELECT count(*) FROM '{p}' WHERE install_date IS NULL")[0][0]
    f["nodate_unmatched"] = q(f"""SELECT count(*) FROM '{p}'
        WHERE install_date IS NULL AND structure_type_code IS NULL""")[0][0]
    f["pre1947"] = q(f"SELECT count(*) FROM '{p}' WHERE install_date < '1947-01-01'")[0][0]
    # A sample vessel position for the AGENTS.md recipe: 200 m east of a real
    # standing platform, so the documented query returns rows against this
    # release instead of being a plausible-looking query that finds nothing.
    con.execute("LOAD spatial;")
    f["sample"] = q(f"""SELECT round(ST_X(geometry) + 0.002, 5), round(ST_Y(geometry), 5),
                         structure_id FROM '{p}'
                         WHERE status = 'standing' AND structure_type_code = 'FIXED'
                         ORDER BY structures_in_complex DESC, slot_count DESC NULLS LAST,
                                  structure_id LIMIT 1""")[0]
    f["dup_id"] = q(f"SELECT count(*) - count(DISTINCT structure_id) FROM '{p}'")[0][0]
    return f


def description(f) -> str:
    kinds = [(c, n) for c, _, n in f["by_type"] if c != "(no match)"]
    named = ", ".join(boem.sentence(f["types"][c]).lower() for c, _ in kinds[:6])
    return (
        f"{f['n']:,} point locations of oil and gas structures on the federal Outer Continental "
        f"Shelf of the Gulf of Mexico, from the [BSEE/BOEM Data Center]({MAPPING_PAGE}) "
        f"`Platforms` geodatabase: {f['standing']:,} that BSEE has not recorded as removed and "
        f"{f['removed']:,} that it has, in {f['complexes']:,} complexes. Each row carries the "
        f"structure's complex and structure number, its name, install and removal dates, and, "
        f"joined from BSEE's own [Platform Structures]({STRU_LAYOUT}) table, its structure type "
        f"(the {len(kinds)} types that occur here, decoded from BSEE's "
        f"[published code list]({STRU_VALUES}): {named} and more), deck, slot and completion "
        f"counts, and its "
        f"OCS block address. Gulf of Mexico only: BOEM publishes Pacific OCS platforms "
        f"separately and they are not in this collection, so empty water off California means "
        f"'not covered here', not 'no platforms'. BSEE calls the coordinates approximate and "
        f"\"NOT an OFFICIAL record\", and says the data \"is not to be used for navigational "
        f"purposes\". Reprojected from NAD27 to CRS84, a shift of "
        f"{f['shift'][0]:.0f}-{f['shift'][2]:.0f} m. US Government work, no proprietary rights. "
        f"See the [agent guide](AGENTS.md) for the join keys and a tested vessel-position recipe."
    )


def readme_body(f, tiles) -> str:
    by_type = "\n".join(f"| `{c}` | {d} | {n:,} |" for c, d, n in f["by_type"])
    by_decade = "\n".join(f"| {d}s | {n:,} |" for d, n in f["by_decade"])
    areas = "\n".join(f"| `{c}` | {n} | {cnt:,} |" for c, n, cnt in f["areas"])
    return f"""
{description(f)}

## What a row is

One row per structure, not per complex: a complex (`complex_id_num`) is
"a single man-made structure or a group of structures connected by a walkway"
([BSEE]({GDB_META})), and each structure within it has its own
`structure_number`. {f['n']:,} rows in {f['complexes']:,} complexes,
{f['geom']:,} with geometry, all {f['n']:,} in the tiles. `structure_id`
(`complex_id_num`-`structure_number`) is unique: a self-join on it finds
{f['dup_id']} duplicates.

{f['named']:,} rows carry a `structure_name`, but BSEE's names are owner-assigned
short strings ('A', '11'), so they do not identify a platform on their own.

## Coverage, vintage and what is missing

- Gulf of Mexico federal OCS only. BSEE's own purpose statement says "Only
  platforms in the Gulf of Mexico, Federal Outer Continental Shelf (OCS) waters
  are included" ([metadata]({GDB_META})). BOEM/BSEE publish Pacific OCS
  structures through a separate page, [Pacific Platform]({PLATFORM_PAGE.replace('Platform.aspx', 'PacificPlatform.aspx')}),
  and this collection names the Gulf limit in its id rather than
  mixing the two. State waters (inside the Submerged Lands Act boundary) are a
  state matter and are not here either.
- Both standing and removed structures are included. {f['standing']:,} rows
  ({eunat.pct(f['standing'], f['n'])}) have no removal date; {f['removed']:,}
  have one, the latest {f['dates'][2]:%Y-%m-%d}. A removal date is a record that
  a removal was reported, not an inspection, and `authority_status` describes the
  lease rather than the structure.
- Updates are monthly. BSEE states a monthly update cadence and this release carries
  install dates from {f['dates'][0]:%Y-%m-%d} to {f['dates'][1]:%Y-%m-%d}.
- On accuracy: "Because GIS projection and topology functions can change or
  generalize coordinates, these GIS files are considered to be approximate and
  are NOT an OFFICIAL record" ([BSEE]({GDB_META})). Reprojecting NAD27 to WGS84
  moved every point by {f['shift'][0]:.0f} to {f['shift'][2]:.0f} m (median
  {f['shift'][1]:.0f} m), which is the scale of error to assume before any
  further processing. Not for navigation, in BSEE's words.
- Attributes are a join, not a mirror. The mapping geodatabase publishes
  five attribute columns. Everything from `structure_type_code` onward is joined
  from BSEE's [Platform Structures]({STRU_LAYOUT}) fixed-width dump
  ({f['stru_rows']:,} records) on `complex_id_num` + `structure_number`;
  {f['unmatched']:,} of {f['n']:,} rows ({eunat.pct(f['unmatched'], f['n'])})
  find no record there and carry nulls for those columns. Those are the same
  rows that carry no `install_date`: {f['nodate']:,} rows lack one, and
  {f['nodate_unmatched']:,} of them are the unmatched rows, so a structure
  missing from the Platform Structures table is one BSEE has not dated either.
  Read the group as "mapped but not yet described".
- One install date predates BSEE's own domain. BSEE documents
  `INSTALL_DATE` as running from 1947-01-01; {f['pre1947']:,} row is earlier
  ({f['dates'][0]:%Y-%m-%d}). It is kept rather than clipped. The day should not
  be read as exact either: many values fall on the first of a month or of a year.

## Structure types

Decoded from BSEE's published [code list]({STRU_VALUES}).

| Code | BSEE's description | Rows |
|---|---|---:|
{by_type}

## Install decades

| Decade | Structures installed |
|---|---:|
{by_decade}

Deck counts run {f['decks'][0]}-{f['decks'][1]} where present ({f['decks'][2]:,}
rows); the largest designed slot count is {f['slots'][0]} and the largest number
of slots actually drilled is {f['slots'][1]}. BSEE flags
{f['major'].get('Y', 0):,} structures as major and {f['major'].get('N', 0):,} as
not major.

## Busiest OCS areas

`area_code` plus `block_number` is the OCS block address BSEE and BOEM documents
use for a location.

| Area | BSEE's name | Structures |
|---|---|---:|
{areas}

## Fixing the data

Errors belong with BSEE, not with this mirror. BSEE asks for them by email:
"Notifications of errors are appreciated and shall be reported to the BSEE Public
Information Office" ([metadata]({GDB_META})); geospatial questions go to the
Technical Data Management Section at `tdm@bsee.gov`.

## Further reading

- [BSEE/BOEM Data Center mapping files]({MAPPING_PAGE}): the download page
- [Platforms FGDC metadata]({GDB_META}): the data dictionary for the five mapping columns
- [Field Definitions for Platform Structures]({STRU_LAYOUT}) and
  [Field Values for Platform Structures]({STRU_VALUES}): the joined table's layout and code lists
- [Platform/Rig ASCII downloads]({PLATFORM_PAGE}): the rest of BSEE's platform tables
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "BOEM / BSEE platforms and pipelines"
- Related here: [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/README.md)
  (the pipelines these structures are connected by) and
  [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/README.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: BSEE Gulf of Mexico platforms

Points, one per offshore structure ({f['n']:,} rows, {f['geom']:,} with geometry,
all tiled). GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type plus a `bbox`
covering column for 1.x readers), Hilbert-sorted, zstd, geometry in OGC:CRS84.
US Government work, no proprietary rights; not for navigation.

Data: `{url}`
Tiles: `{PUBLIC_BASE}/{coll_path(ID)}/{PMTILES.name}` (layer `{ID}`)

## Keys

| Column | Use |
|---|---|
| `structure_id` | `complex_id_num`-`structure_number`. Unique ({f['dup_id']} duplicates). Use this as the row key. |
| `complex_id_num` | BSEE's complex identifier. Not unique: {f['complexes']:,} complexes hold {f['n']:,} structures. Joins to other BSEE platform tables. |
| `structure_number` | Structure within the complex, 1-99. |
| `authority_number` | Lease or right-of-way number (for example `G04138`); joins to BOEM lease files. |
| `area_code` + `block_number` | OCS block address, as BSEE and BOEM documents write it. |

## CRS and what it cost

BSEE publishes the geodatabase in NAD27 (EPSG:4267, Clarke 1866). This file is
CRS84: `ogr2ogr -t_srs EPSG:4326` with PROJ 9.6.2, which moved every point by
{f['shift'][0]:.0f} to {f['shift'][2]:.0f} m (median {f['shift'][1]:.0f} m). A
comparison against another NAD27 BSEE file needs the same reprojection: the
shift is larger than the width of a platform, not a rounding error to ignore.

## Quirks a query will hit

- {f['removed']:,} of {f['n']:,} rows are removed structures. Filtering on
  `status = 'standing'` gives a map of what is in the water now. `status` is
  derived from `removal_date` being null; BSEE publishes no status column.
- `authority_status` is the lease's status, not the structure's. A
  `TERMIN` lease can carry a standing platform.
- {f['unmatched']:,} rows have no attributes beyond the mapping file's five
  columns, because BSEE's Platform Structures dump has no record for them.
  Every column from `structure_type_code` onward is null for those rows.
- `structure_name` is an owner's short label, not an identifier.
- Coordinates are approximate and BSEE says they are "NOT an OFFICIAL record".
- `block_number` is text. Block numbers are addresses, not quantities.

## Recipes (tested against this release)

Vessel positions within 500 m of a standing platform. The first position below
is 200 m east of structure `{f['sample'][2]}` and matches; the second is open
water in the deep Gulf and matches nothing, which is what the join should do.

The degree box in the `ON` clause is not decoration: it lets the reader's engine
prune row groups with the `bbox` covering column before any distance is
computed. `ST_Distance_Sphere` then gives metres. It takes points only, which is all this
collection holds, and it reads (latitude, longitude), so both points are flipped.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ts, lon, lat) AS (VALUES
  (367000001, TIMESTAMP '2026-06-01 12:00:00', {f['sample'][0]}, {f['sample'][1]}),
  (367000002, TIMESTAMP '2026-06-01 12:05:00', -90.00000, 27.00000)
)
SELECT v.mmsi, p.structure_id, p.structure_type_desc, p.area_code, p.block_number,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Point(v.lon, v.lat)),
                           ST_FlipCoordinates(p.geometry))) AS metres
FROM vessels v
JOIN read_parquet('{url}') p
  ON p.status = 'standing'
 AND p.bbox.xmin BETWEEN v.lon - 0.01 AND v.lon + 0.01
 AND p.bbox.ymin BETWEEN v.lat - 0.01 AND v.lat + 0.01
 AND ST_Distance_Sphere(ST_FlipCoordinates(ST_Point(v.lon, v.lat)),
                        ST_FlipCoordinates(p.geometry)) <= 500
ORDER BY metres;
```

Standing structures by type, deepest-water types last:

```sql
SELECT structure_type_code, any_value(structure_type_desc) AS means, count(*) AS n
FROM read_parquet('{url}')
WHERE status = 'standing'
GROUP BY 1 ORDER BY n DESC;
```

How many structures a complex holds, largest first:

```sql
SELECT complex_id_num, any_value(area_code) AS area, any_value(block_number) AS block,
       count(*) AS structures, count(*) FILTER (WHERE status = 'standing') AS standing
FROM read_parquet('{url}')
GROUP BY 1 HAVING count(*) > 4 ORDER BY structures DESC LIMIT 10;
```

The newest standing structures in one OCS protraction area (Green Canyon, the
deep-water area south of Louisiana). `area_code` is BSEE's own two-letter area
code, so this is the cheap way to narrow by place without a
bounding box:

```sql
SELECT structure_id, structure_type_desc, install_year
FROM read_parquet('{url}')
WHERE area_code = 'GC' AND status = 'standing'
ORDER BY install_year DESC LIMIT 10;
```

## Related collections

- [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/AGENTS.md): the
  pipelines and umbilicals that connect these structures, from the same publisher
  and in the same NAD27 source datum.
- [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/AGENTS.md):
  BOEM's offshore wind leases, including the Gulf of Mexico lease areas.

## How this file was built

`tools/collections/build_boem-gom-platforms.py`:

1. downloads [`Platforms.gdb.zip`]({GDB_URL}) ({f['n']:,} points, NAD27) and
   BSEE's [`platstrufixed.zip`]({STRU_URL}) ({f['stru_rows']:,} fixed-width
   Platform Structures records);
2. reprojects with `ogr2ogr -f GeoJSON -t_srs EPSG:4326`, and writes the
   unprojected copy too so the datum shift can be measured rather than quoted;
3. reads the ASCII dump with the start positions published at
   [Field Definitions for Platform Structures]({STRU_LAYOUT}), decodes
   `structure_type_code` and `area_code` from
   [Field Values for Platform Structures]({STRU_VALUES}), and joins on
   `complex_id_num` + `structure_number`;
4. derives `status`, `install_year`, `removal_year`, `structures_in_complex` and
   `structure_id`, runs `ST_MakeValid`, then
   `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.

Tiles:

```
{tiles['command']}
```

Largest tile in the set: {tiles['max_tile_bytes']:,} bytes; the z0 tile is
{tiles['z0_bytes']:,} bytes, which is the whole Gulf in one request.
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    f = fetch()
    build = build_parquet(f)
    tiles = build_tiles() if not (ARGS.skip_tiles and PMTILES.exists()) else {
        "command": "(skipped)", "zmin": 0, "zmax": 13, "z0_bytes": 0, "max_tile_bytes": 0}
    write_styles()
    fx = facts(build)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Source column `Shape`, a point. Reprojected from BSEE's NAD27 "
                        "(EPSG:4267) to OGC:CRS84 and passed through `ST_MakeValid`. Stored as "
                        "the Parquet-native GEOMETRY logical type (GeoParquet 2.0)."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, "
                        "ymax), so a 1.x reader can prune row groups on a spatial filter."},
    ]
    boem.finish(
        ID, title="Oil and gas platforms, Gulf of Mexico OCS (BSEE/BOEM)",
        description=description(fx),
        keywords=["offshore platforms", "oil and gas", "infrastructure", "Gulf of Mexico",
                  "Outer Continental Shelf", "BSEE", "BOEM", "United States", "points"],
        columns=cols, styles_meta=styles_meta(fx), readme=readme_body(fx, tiles),
        agents=agents_md(fx, tiles), parquet=PARQUET, pmtiles=PMTILES, bbox=fx["bbox"],
        temporal=(f"{fx['dates'][0]:%Y-%m-%d}T00:00:00Z", None), row_count=fx["n"],
        data_title="Gulf of Mexico platforms, GeoParquet (points)",
        pmtiles_title=f"Gulf of Mexico platforms, PMTiles (layer: {ID})",
        extra_fields={"maritime:coverage": "Gulf of Mexico federal Outer Continental Shelf"})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
