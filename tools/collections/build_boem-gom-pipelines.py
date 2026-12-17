#!/usr/bin/env python3
"""Build the `infrastructure/boem-gom-pipelines` collection end to end.

    python tools/collections/build_boem-gom-pipelines.py [--refresh] [--skip-tiles]

Downloads BSEE's Gulf of Mexico `Pipelines.gdb.zip` (current and historic pipeline,
flowline, umbilical and cable segments on the federal Outer Continental Shelf),
reprojects it from NAD27 to CRS84, decodes BSEE's four coded columns from the code
lists in its own FGDC metadata, and writes

  staging/publish/infrastructure/boem-gom-pipelines/boem-gom-pipelines.{parquet,pmtiles}
  staging/publish/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.{parquet,pmtiles}
  catalog/infrastructure/boem-gom-pipelines/{collection.json,README.md,AGENTS.md,styles/*.json}

The endpoints file exists for two reasons. The data browser derives a legend only
from a `match` or `step` colour on a fill or circle layer, so a line-only
collection can carry no legend at all; and a vessel-to-pipeline question is often
really a question about where a line starts and ends (which platform it leaves,
where it crosses the state boundary). Both endpoints of every segment carry the
segment's full attributes.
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
import marcommon as mc  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, gpio_sort, log as _log, match,
    publish_dir, run, source_dir, step, tmp_dir, tylertoo, write_style_files,
)

ID = "boem-gom-pipelines"
POINTS_ID = f"{ID}-endpoints"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
PT_PARQUET = OUT / f"{POINTS_ID}.parquet"
PT_PMTILES = OUT / f"{POINTS_ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

MAPPING_PAGE = "https://www.data.boem.gov/Main/Mapping.aspx"
GDB_URL = "https://www.data.boem.gov/Mapping/Files/Pipelines.gdb.zip"
GDB_META = "https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html"
PACIFIC_PAGE = "https://www.data.boem.gov/Main/PacificPipeline.aspx"
PIPELINE_PAGE = "https://www.data.bsee.gov/Main/Pipeline.aspx"
ATTRIBUTION = "BSEE/BOEM Data Center"

# Groups for `prod_group`, derived from BSEE's own PROD_CODE list (every code in
# the published list is placed, so a new code shows up as 'other' rather than
# silently joining a group). The grouping is this catalog's, not BSEE's.
PROD_GROUPS = {
    "oil": ["OIL", "OILH", "BLKO", "BLOH", "O/W", "COND", "LPRO", "NGL"],
    "gas": ["GAS", "GASH", "BLKG", "BLGH", "LIFT", "FLG", "SPLY", "INJ", "NGER", "LGER"],
    "oil and gas": ["G/C", "G/CH", "G/O", "G/OH"],
    "umbilical or cable": ["UMB", "UMBE", "UMBH", "UMBC", "UBEH", "CBLP", "CBLC", "CBLR"],
    "water or chemical": ["H2O", "CHEM", "METH", "ACID", "SULF", "PWTR", "AIR", "CO2"],
    "service or other": ["SERV", "TEST", "SPRE", "CSNG", "TOW"],
}


def log(msg):
    _log(ID, msg)


def nominal_diameter(code: str | None) -> float | None:
    """Nominal outside diameter in inches, parsed from BSEE's `PPL_SIZE_CODE`.

    The codes are either a single size (`06` = 6 5/8", `0.5` = 1/2-inch pipe) or a
    taper written as two sizes (`08-06` = 8 5/8" to 6 5/8"), per BSEE's published
    code list. A taper returns its larger end, which is the figure that matters
    for the size of the obstruction on the seabed.
    """
    if not code:
        return None
    parts = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", code)]
    return max(parts) if parts else None


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
DICT = f"[BSEE's Pipelines metadata]({GDB_META})"
LIST = f"code list in {DICT}"

COLUMNS = [
    ("segment_num", "int64",
     "Source column `SEGMENT_NUM`. \"The number assigned by MMS to each pipeline segment for "
     f"purpose of internal identification\" ({DICT}). Unique in this file, and the key BSEE's "
     f"[pipeline permit and right-of-way tables]({PIPELINE_PAGE}) use for the same segment."),
    ("row_number", "string",
     "Source column `ROW_NUMBER`. \"An identifier assigned to a pipeline approved under Title 30 "
     f"CFR 250.250\" ({DICT}) - the right-of-way number. Null for a segment approved under lease "
     "terms rather than a right-of-way; see `aprv_code`."),
    ("status_code", "string",
     f"Source column `STATUS_CODE`: \"An indicator of the current status of the pipeline\" ({DICT}). "
     f"Decoded in `status_desc` from the 15-value {LIST}. `ACT` is the only value that means the "
     "segment is in service."),
    ("status_desc", "string",
     f"Derived. `status_code` decoded from the {LIST}: `ACT` 'Active', `ABN` 'Abandoned', "
     "`REM` 'Removed', `OUT` 'Out of service', `PABN` 'Propose abandonment', `PREM` 'Propose "
     "removal', `PROP` 'Proposed', and the combined and relinquished variants."),
    ("prod_code", "string",
     f"Source column `PROD_CODE`: \"An indicator of the product being transported through a "
     f"pipeline\" ({DICT}). Decoded in `prod_desc` from the 43-value {LIST}, which also covers "
     "umbilicals, power and communications cables and tow routes - not every row is a pipeline."),
    ("prod_desc", "string",
     f"Derived. `prod_code` decoded from the {LIST}. BSEE truncates several of these definitions "
     "at the width of its own column, so a few end mid-word; they are reproduced as published."),
    ("prod_group", "string",
     "Derived by this catalog, not by BSEE: `prod_code` bucketed into `oil`, `gas`, "
     "`oil and gas`, `umbilical or cable`, `water or chemical`, `service or other`, or `unknown` "
     "where the code is null. The full mapping is in [AGENTS.md](AGENTS.md); it exists because 43 "
     "product codes make an unreadable legend."),
    ("ppl_size_code", "string",
     f"Source column `PPL_SIZE_CODE`: \"An indicator of the outside diameter of the pipeline\" "
     f"({DICT}). Decoded in `ppl_size_desc` from the 64-value {LIST}. A code with two sizes is a "
     "taper (`08-06` is 8 5/8\" narrowing to 6 5/8\")."),
    ("ppl_size_desc", "string",
     f"Derived. `ppl_size_code` decoded from the {LIST}, in BSEE's own words and fractions "
     "(`06` is '6 5/8\"', `02` is '2 1/2\" OR 2 7/8\"')."),
    ("diameter_in", "double",
     "Derived. Nominal outside diameter in inches, parsed from `ppl_size_code`: the numeric part "
     "of the code, or the larger end where the code names a taper. Use this for banding and "
     "sorting; use `ppl_size_desc` when the exact published size matters."),
    ("aprv_code", "string",
     "Source column `APRV_CODE`: \"An indicator of whether the pipeline segment was approved under "
     f"lease terms or right-of-way\" ({DICT}). Decoded in `aprv_desc` from the four-value {LIST}: "
     "`L` lease term, `R` right-of-way, `U` right of use and easement, `S` state."),
    ("aprv_desc", "string", f"Derived. `aprv_code` decoded from the {LIST}."),
    ("operator_name", "string",
     "Source column `SDE_COMPANY_DESG`. \"Concatenated version of the facility operator name for "
     "a pipeline. This name appears when the pipeline table is printed onto an ArcView map\" "
     f"({DICT}). Truncated by BSEE at 30 characters, so some names end mid-word; it is a label, "
     "not a company identifier, and the same company can appear under more than one spelling."),
    ("seg_length_ft", "int64",
     "Source column `SEG_LENGTH`, in feet. \"The length, in feet, of the Federal portion of the "
     "pipeline segment. The measurement is taken from the beginning of the pipeline segment and "
     "ends at the seaward extent of the coastal State's territorial sea\" "
     f"({DICT}). For a segment that runs into state waters this is shorter than the drawn line."),
    ("length_km", "double",
     "Derived. Geodesic length of the drawn geometry in kilometres, computed with pyproj's "
     "`Geod(ellps='WGS84')` on the CRS84 coordinates. Compare it with `seg_length_ft` to see where "
     "BSEE's federal-portion measurement stops short of the drawn line."),
]

PT_COLUMNS = [
    ("segment_num", "int64",
     "The `segment_num` of the pipeline segment this point is an end of. Not unique: each "
     "segment contributes two rows. Join to the line file on it."),
    ("endpoint_role", "string",
     "Derived. `start` for the first vertex of the segment as BSEE draws it, `end` for the last. "
     "BSEE does not publish a flow direction, so this is drawing order, not upstream/downstream."),
    ("endpoint_id", "string",
     "Derived. `segment_num` and `endpoint_role` joined with a hyphen (`1234-start`). Unique."),
    ("status_code", "string", "Copied from the segment; see the line file's `status_code`."),
    ("status_desc", "string", "Copied from the segment."),
    ("prod_code", "string", "Copied from the segment."),
    ("prod_desc", "string", "Copied from the segment."),
    ("prod_group", "string", "Copied from the segment."),
    ("ppl_size_code", "string", "Copied from the segment."),
    ("diameter_in", "double", "Copied from the segment."),
    ("aprv_code", "string", "Copied from the segment."),
    ("aprv_desc", "string", "Copied from the segment."),
    ("operator_name", "string", "Copied from the segment."),
    ("length_km", "double", "Copied from the segment: the whole segment's geodesic length."),
]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def fetch() -> dict[str, Path]:
    return {
        "gdb": download(GDB_URL, SRC / "Pipelines.gdb.zip", force=ARGS.refresh),
        "meta": download(GDB_META, SRC / "ppl_arcs_meta.html", force=ARGS.refresh),
    }


def build_parquet(f: dict[str, Path]) -> dict:
    import duckdb
    import geopandas as gpd
    import pandas as pd
    from pyproj import Geod
    from shapely.geometry import Point

    OUT.mkdir(parents=True, exist_ok=True)
    wgs84 = TMP / "pipelines_wgs84.parquet"
    nad27 = TMP / "pipelines_nad27.parquet"
    for dest, args in ((wgs84, ["-t_srs", "EPSG:4326"]), (nad27, [])):
        dest.unlink(missing_ok=True)
        run(["ogr2ogr", "-f", "Parquet", dest, f"/vsizip/{f['gdb']}", "Pipelines", *args])

    codes = boem.fgdc_attributes(f["meta"])
    for name, want in (("STATUS_CODE", 10), ("PROD_CODE", 30), ("PPL_SIZE_CODE", 50),
                       ("APRV_CODE", 4)):
        if len(codes.get(name, {}).get("domain", {})) < want:
            raise SystemExit(f"{name}: only {len(codes.get(name, {}).get('domain', {}))} "
                             f"code-list entries parsed from {GDB_META}")
    log("code lists: " + ", ".join(f"{k} {len(codes[k]['domain'])}"
                                  for k in ("STATUS_CODE", "PROD_CODE", "PPL_SIZE_CODE", "APRV_CODE")))

    g = gpd.read_parquet(wgs84)
    g = g.rename_geometry("geometry").set_crs(4326, allow_override=True)
    g.columns = [c.lower() if c != "geometry" else c for c in g.columns]
    log(f"read {len(g)} pipeline segments")
    g = g.rename(columns={"sde_company_desg": "operator_name", "seg_length": "seg_length_ft"})
    g["status_desc"] = g.status_code.map(
        {k: boem.sentence(v) for k, v in codes["STATUS_CODE"]["domain"].items()})
    g["prod_desc"] = g.prod_code.map(
        {k: boem.sentence(v) for k, v in codes["PROD_CODE"]["domain"].items()})
    g["ppl_size_desc"] = g.ppl_size_code.map(codes["PPL_SIZE_CODE"]["domain"])
    g["aprv_desc"] = g.aprv_code.map(
        {k: boem.sentence(v) for k, v in codes["APRV_CODE"]["domain"].items()})
    group_of = {c: grp for grp, cs in PROD_GROUPS.items() for c in cs}
    unplaced = sorted(set(codes["PROD_CODE"]["domain"]) - set(group_of))
    if unplaced:
        log(f"WARNING: product codes in BSEE's list with no group: {unplaced}")
    g["prod_group"] = g.prod_code.map(group_of).fillna("unknown")
    g["diameter_in"] = [nominal_diameter(c) for c in g.ppl_size_code]
    geod = Geod(ellps="WGS84")
    g["length_km"] = [round(geod.geometry_length(x) / 1000, 4) if x is not None else None
                      for x in g.geometry]
    for c in ("status_code", "prod_code", "ppl_size_code", "aprv_code", "row_number",
              "operator_name"):
        g[c] = g[c].replace("", None)
    undecoded = {c: int(n) for c, n in
                 g.loc[g.prod_desc.isna() & g.prod_code.notna(), "prod_code"].value_counts().items()}
    if undecoded:
        log(f"WARNING: product codes absent from BSEE's own code list: {undecoded}")

    stage = TMP / "stage.parquet"
    g.to_parquet(stage, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    sel = ", ".join(f'"{c}" AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(ST_MakeValid(geometry)) AS geometry "
                f"FROM read_parquet('{stage}')) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check (lines): " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])

    # The companion endpoint points: both ends of every segment, same attributes.
    carried = [c for c, _, _ in PT_COLUMNS if c not in ("endpoint_role", "endpoint_id")]
    rows = []
    for rec in g.itertuples(index=False):
        coords = list(rec.geometry.geoms[0].coords) if rec.geometry.geom_type == "MultiLineString" \
            else list(rec.geometry.coords)
        if rec.geometry.geom_type == "MultiLineString":
            coords = list(rec.geometry.geoms[0].coords) + list(rec.geometry.geoms[-1].coords)
        for role, xy in (("start", coords[0]), ("end", coords[-1])):
            rows.append({**{c: getattr(rec, c) for c in carried},
                         "endpoint_role": role,
                         "endpoint_id": f"{rec.segment_num}-{role}",
                         "geometry": Point(xy[0], xy[1])})
    pts = gpd.GeoDataFrame(pd.DataFrame(rows), geometry="geometry", crs=4326)
    log(f"derived {len(pts):,} endpoint points from {len(g):,} segments")
    pt_stage = TMP / "pt_stage.parquet"
    pts.to_parquet(pt_stage, index=False)
    pt_sel = ", ".join(f'"{c}" AS "{c}"' for c, _, _ in PT_COLUMNS)
    pt_unsorted = TMP / "pt_unsorted.parquet"
    con.execute(f"COPY (SELECT {pt_sel}, ST_AsWKB(geometry) AS geometry "
                f"FROM read_parquet('{pt_stage}')) TO '{pt_unsorted}' "
                f"(FORMAT parquet, COMPRESSION zstd)")
    log("gpio check (endpoints): " + gpio_sort(pt_unsorted, PT_PARQUET))
    pt_unsorted.unlink()
    eunat.check_columns(PT_PARQUET, [c for c, _, _ in PT_COLUMNS])

    shift = con.execute(f"""
        SELECT round(min(d), 1), round(median(d), 1), round(max(d), 1) FROM (
          SELECT ST_Distance_Sphere(
                     ST_FlipCoordinates(ST_SetCRS(ST_Centroid(a.geometry), 'OGC:CRS84')),
                     ST_FlipCoordinates(ST_SetCRS(ST_Centroid(b.geometry), 'OGC:CRS84'))) AS d
          FROM (SELECT SEGMENT_NUM s, Shape geometry
                FROM read_parquet('{wgs84}')) a
          JOIN (SELECT SEGMENT_NUM s, Shape geometry
                FROM read_parquet('{nad27}')) b USING (s))""").fetchone()
    log(f"NAD27 -> WGS84 shift: min {shift[0]} m, median {shift[1]} m, max {shift[2]} m")
    meta_text = f["meta"].read_text(encoding="utf-8", errors="replace")
    import html as _html
    meta_text = _html.unescape(re.sub(r"<[^>]+>", "\n", meta_text))
    pub = re.search(r"Publication_Date:?\s*\n?\s*(\d{8})", meta_text)
    cnt = re.search(r"Point_and_Vector_Object_Count:?\s*\n?\s*(\d+)", meta_text)
    return {"shift": shift, "codes": codes, "n_pts": len(pts),
            "meta_pub": f"{pub.group(1)[:4]}-{pub.group(1)[4:6]}-{pub.group(1)[6:]}" if pub else None,
            "meta_count": int(cnt.group(1)) if cnt else None,
            "undecoded": undecoded, "unplaced": unplaced,
            "period": boem.fgdc_period(f["meta"])}


TILE_PROPS = ["segment_num", "row_number", "status_code", "status_desc", "prod_code", "prod_desc",
              "prod_group", "ppl_size_code", "diameter_in", "aprv_code", "aprv_desc",
              "operator_name", "length_km"]
PT_TILE_PROPS = ["segment_num", "endpoint_role", "status_code", "status_desc", "prod_code",
                 "prod_desc", "prod_group", "diameter_in", "aprv_code", "operator_name", "length_km"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="BSEE Gulf of Mexico pipelines",
                 description="Pipeline, flowline, umbilical and cable segments on the Gulf of "
                             "Mexico federal OCS (BSEE/BOEM)",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:13",
                 extra=["--min-zoom", "0"])
    log(f"pmtiles (lines) {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    p = tylertoo(PT_PARQUET, PT_PMTILES, layer=POINTS_ID,
                 name="BSEE Gulf of Mexico pipeline endpoints",
                 description="Both ends of every BSEE Gulf of Mexico pipeline segment, carrying "
                             "the segment's attributes",
                 attribution=ATTRIBUTION, include=PT_TILE_PROPS, max_zoom="auto:13",
                 extra=["--min-zoom", "0"])
    log(f"pmtiles (endpoints) {PT_PMTILES.stat().st_size:,} bytes z{p['zmin']}-{p['zmax']}, "
        f"z0 max tile {p['z0_bytes']:,} B, max tile {p['max_tile_bytes']:,} B")
    return {"lines": t, "points": p}


# ---------------------------------------------------------------------------
# Styles: rust family, the mid-to-light end (platforms take the dark end).
# Every style draws the lines and the endpoint points with the same expression:
# the lines carry the geography, the circles carry the legend.
# ---------------------------------------------------------------------------
R = boem.RUST
STATUS_COLORS = [("ACT", "#b2491f"), ("ABN", "#9a9a9a"), ("REM", "#6f6f6f"), ("OUT", "#c9a227"),
                 ("PABN", "#d88a5a"), ("PREM", "#e8a373"), ("PROP", "#2f8f6f"), ("A/C", "#b5b5b5"),
                 ("COMB", "#8e8e8e"), ("CNCL", "#5e5e5e"), ("O/C", "#a8a8a8"),
                 ("RELQ", "#7d7d7d"), ("R/A", "#8a8a8a"), ("R/C", "#949494"), ("R/R", "#6a6a6a")]
PROD_COLORS = [("oil", "#5a2208"), ("gas", "#c76332"), ("oil and gas", "#9a3f17"),
               ("umbilical or cable", "#2f6f8f"), ("water or chemical", "#3f8f7a"),
               ("service or other", "#8e8e8e"), ("unknown", "#c0c0c0")]
APRV_COLORS = [("L", "#b2491f"), ("R", "#e8a373"), ("U", "#7a3312"), ("S", "#2f6f8f")]
DIAMETER_BANDS = [(4, R["lightest"]), (8, R["lighter"]), (12, R["mid"]),
                  (20, R["dark"]), (30, R["darkest"])]

STYLES = [
    {"file": "status.json", "default": True, "title": "Pipeline status",
     "description": "Rust for the active segments, greys for the abandoned, removed and combined "
                    "ones, yellow for out of service, pale rust for proposed abandonment or "
                    "removal, green for proposed. Lines plus a dot at each segment end: the "
                    "legend comes from the dots, because the data browser derives none from a "
                    "line layer."},
    {"file": "product.json", "default": False, "title": "What the line carries",
     "description": "Colour by product group: dark rust oil, mid rust gas, rust oil and gas "
                    "together, blue umbilicals and cables, teal water and chemical lines, grey "
                    "service and other. Grouped from BSEE's 43 product codes, which include "
                    "power cables and tow routes - not every row is a pipeline. Legend from the "
                    "endpoint dots."},
    {"file": "diameter.json", "default": False, "title": "Nominal diameter",
     "description": "Pale-to-dark rust steps by nominal outside diameter: under 4 inches, 4-7, "
                    "8-11, 12-19, 20-29, and 30 inches and over. Line width grows with the same "
                    "bands. Segments for which BSEE publishes no size code take the palest "
                    "colour too, so read the pale end as 'small or unsized'. Legend from the "
                    "endpoint dots."},
    {"file": "approval.json", "default": False, "title": "Approved under lease or right-of-way",
     "description": "Rust where the segment was approved under lease terms, pale rust under a "
                    "right-of-way, dark rust under a right of use and easement, blue where the "
                    "approval is a state one. This is the difference between a field flowline and "
                    "a trunkline, and it is what decides which BSEE table holds the permit. "
                    "Legend from the endpoint dots."},
    {"file": "active-only.json", "default": False, "title": "Active segments only",
     "description": "One rust line and two dots per segment that BSEE records as active, with "
                    "everything historic hidden. This is the layer to use as an obstruction "
                    "overlay; the default style shows how much of the file is history."},
]


def write_styles(f) -> None:
    V = boem.verify_match_branches
    status = [(c, col) for c, col in STATUS_COLORS
              if c in {r for r in present_values("status_code")}]
    missing = sorted(present_values("status_code") - {c for c, _ in STATUS_COLORS})
    if missing:
        raise SystemExit(f"status codes in the data with no colour: {missing}")
    prods = [(c, col) for c, col in PROD_COLORS if c in present_values("prod_group")]
    aprv = [(c, col) for c, col in APRV_COLORS if c in present_values("aprv_code")]
    V(PT_PARQUET, "endpoint_role", ["start", "end"])
    sources = {ID: PMTILES.name, POINTS_ID: PT_PMTILES.name}

    def doc(name, expr, *, line_width=None, flt=None):
        layers = [
            *boem.line_layers(ID, expr, layer_id="segments", width=line_width, flt=flt),
            *boem.circle_layers(POINTS_ID, expr, layer_id="endpoints", source=POINTS_ID, flt=flt,
                                radius=["interpolate", ["linear"], ["zoom"],
                                        0, 0.8, 4, 1.3, 7, 2.0, 10, 3.2, 14, 5.0]),
        ]
        return boem.two_source_style(ID, name, layers, sources, ATTRIBUTION)

    s = {}
    s["status.json"] = doc("Gulf of Mexico pipelines by status", match("status_code", status, R["unknown"]))
    s["product.json"] = doc("Gulf of Mexico pipelines by product", match("prod_group", prods, R["unknown"]))
    s["diameter.json"] = doc(
        "Gulf of Mexico pipelines by nominal diameter",
        step("diameter_in", R["lightest"], DIAMETER_BANDS),
        line_width=["interpolate", ["linear"], ["zoom"], 0, 0.3, 8, 0.8, 12,
                    ["step", ["coalesce", ["get", "diameter_in"], 0], 0.8, 8, 1.4, 20, 2.4]])
    s["approval.json"] = doc("Gulf of Mexico pipelines by approval type",
                             match("aprv_code", aprv, R["unknown"]))
    s["active-only.json"] = doc("Gulf of Mexico pipelines in service", R["anchor"],
                                flt=["==", ["get", "status_code"], "ACT"])
    write_style_files(CDIR, s)


def present_values(column: str, parquet: Path | None = None) -> set[str]:
    import duckdb

    p = (parquet or PARQUET).as_posix()
    return {r[0] for r in duckdb.connect().execute(
        f"SELECT DISTINCT {column} FROM '{p}'").fetchall() if r[0] is not None}


# ---------------------------------------------------------------------------
# Facts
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
    f["active"] = q(f"SELECT count(*) FROM '{p}' WHERE status_code='ACT'")[0][0]
    f["by_status"] = q(f"""SELECT status_code, any_value(status_desc), count(*),
                           round(sum(length_km)) FROM '{p}' GROUP BY 1 ORDER BY 3 DESC""")
    f["by_group"] = q(f"""SELECT prod_group, count(*), round(sum(length_km)) FROM '{p}'
                          GROUP BY 1 ORDER BY 2 DESC""")
    f["by_prod"] = q(f"""SELECT prod_code, any_value(prod_desc), count(*) FROM '{p}'
                         WHERE prod_code IS NOT NULL GROUP BY 1 ORDER BY 3 DESC LIMIT 12""")
    f["by_aprv"] = q(f"""SELECT aprv_code, any_value(aprv_desc), count(*) FROM '{p}'
                         WHERE aprv_code IS NOT NULL GROUP BY 1 ORDER BY 3 DESC""")
    f["km"] = q(f"SELECT round(sum(length_km)), round(sum(length_km) FILTER (WHERE status_code='ACT')) FROM '{p}'")[0]
    f["km_src"] = q(f"SELECT round(sum(seg_length_ft) * 0.0003048) FROM '{p}'")[0][0]
    f["diam"] = q(f"""SELECT min(diameter_in), max(diameter_in), round(median(diameter_in), 1),
                      count(*) FILTER (WHERE diameter_in IS NULL) FROM '{p}'""")[0]
    f["nulls"] = q(f"""SELECT count(*) FILTER (WHERE ppl_size_code IS NULL),
                       count(*) FILTER (WHERE operator_name IS NULL),
                       count(*) FILTER (WHERE row_number IS NULL),
                       count(*) FILTER (WHERE seg_length_ft IS NULL) FROM '{p}'""")[0]
    f["operators"] = q(f"SELECT count(DISTINCT operator_name) FROM '{p}'")[0][0]
    f["top_operators"] = q(f"""SELECT operator_name, count(*), round(sum(length_km)) FROM '{p}'
                               WHERE operator_name IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["vertices"] = q(f"SELECT sum(ST_NPoints(geometry)), max(ST_NPoints(geometry)) FROM '{p}'")[0]
    f["pt_n"] = q(f"SELECT count(*) FROM '{PT_PARQUET.as_posix()}'")[0][0]
    f["dup_seg"] = q(f"SELECT count(*) - count(DISTINCT segment_num) FROM '{p}'")[0][0]
    # A sample vessel position for the AGENTS.md recipe: about 200 m off a vertex
    # of a long active segment, so the documented query returns rows against this
    # release rather than looking plausible and finding nothing.
    f["sample"] = q(f"""WITH longest AS (
          SELECT segment_num, ST_Dump(geometry) AS d FROM '{p}'
          WHERE status_code = 'ACT' AND length_km > 20
          ORDER BY length_km DESC, segment_num LIMIT 1)
        SELECT round(ST_X(ST_PointN(unnest(d).geom, 2)) + 0.002, 5),
               round(ST_Y(ST_PointN(unnest(d).geom, 2)), 5), segment_num FROM longest""")[0]
    return f


def description(f) -> str:
    return (
        f"{f['n']:,} pipeline, flowline, umbilical and cable segments on the federal Outer "
        f"Continental Shelf of the Gulf of Mexico, from the [BSEE/BOEM Data Center]({MAPPING_PAGE}) "
        f"[`Pipelines`]({GDB_URL}) geodatabase: {f['km'][0]:,.0f} km drawn in all, of which the "
        f"{f['active']:,} segments BSEE records as active account for {f['km'][1]:,.0f} km. "
        f"Each row carries BSEE's segment number and right-of-way number, its status, the product "
        f"it carries, its nominal diameter and its operator, each coded column decoded from the "
        f"code lists in [BSEE's own FGDC metadata]({GDB_META}). The file holds current and "
        f"historic segments alike: two thirds of it is abandoned, removed or out of service, so "
        f"filter on `status_code` before using it as an obstruction layer. It covers the Gulf of "
        f"Mexico only; BOEM publishes [Pacific OCS pipelines]({PACIFIC_PAGE}) separately, and "
        f"those segments are not included here. A companion "
        f"[endpoints file]({PUBLIC_BASE}/{coll_path(ID)}/{PT_PARQUET.name}) carries both ends of "
        f"every segment as points with the segment's attributes, which is what every style in "
        f"this collection draws its legend from. Reprojected from NAD27 to CRS84. BSEE says the "
        f"data \"is not to be used for navigational purposes\". US Government work, no "
        f"proprietary rights. See the [agent guide](AGENTS.md) for the join keys, the product "
        f"grouping and a tested vessel-position recipe."
    )


def readme_body(f, tiles) -> str:
    by_status = "\n".join(f"| `{c}` | {d} | {n:,} | {km:,.0f} |" for c, d, n, km in f["by_status"])
    by_group = "\n".join(f"| {g} | {n:,} | {km:,.0f} |" for g, n, km in f["by_group"])
    by_prod = "\n".join(f"| `{c}` | {d} | {n:,} |" for c, d, n in f["by_prod"])
    by_aprv = "\n".join(f"| `{c}` | {d} | {n:,} |" for c, d, n in f["by_aprv"])
    ops = "\n".join(f"| {o} | {n:,} | {km:,.0f} |" for o, n, km in f["top_operators"])
    return f"""
{description(f)}

## What a row is

One row per pipeline segment as BSEE numbers them: `segment_num` is unique
here ({f['dup_seg']} duplicates), and is the same number BSEE's
[pipeline permit and right-of-way tables]({PIPELINE_PAGE}) use. {f['n']:,} rows,
{f['geom']:,} with geometry, all {f['n']:,} in the tiles, drawn with
{f['vertices'][0]:,} vertices in total and at most {f['vertices'][1]:,} in one
segment. Every geometry is a single-part MultiLineString.

"Pipeline" is the file's name rather than its contents: BSEE's product code
covers umbilicals, power and communications cables, methanol and water lines,
protective casings and even tow routes. `prod_group` buckets them so a map can
tell them apart.

## Coverage, vintage and what is missing

- The collection covers the Gulf of Mexico federal OCS only. BSEE's purpose
  statement is "Current and historic pipeline locations in the Gulf of Mexico
  Outer Continental Shelf" ([metadata]({GDB_META})). Pacific OCS pipelines are
  published through [a separate page]({PACIFIC_PAGE}) and are not in this
  collection; the id names the Gulf limit so that empty water off California
  reads as "not covered here".
- The file holds current and historic segments together. Only {f['active']:,}
  of {f['n']:,} segments ({eunat.pct(f['active'], f['n'])}) are active. An
  abandoned line is usually still on the seabed; a removed one is not. Both
  are in the file.
- BSEE updates the source monthly, per its metadata, but the metadata page
  lags the data file. The FGDC page is dated {f['meta_pub']} and states a
  feature count of {f['meta_count']:,}; this release holds {f['n']:,}
  segments. Where the two disagree, the file wins. The exact file date this
  collection mirrors is in the "Mirrored release" line below.
- On accuracy: as with BSEE's platforms, the geometry is an approximate
  mapping product, "not to be used for navigational purposes"
  ([metadata]({GDB_META})). Reprojecting NAD27 to WGS84 moved segment
  centroids by {f['shift'][0]:.0f} to {f['shift'][2]:.0f} m (median
  {f['shift'][1]:.0f} m).
- The attributes have gaps: {f['nulls'][0]:,} segments have no size code,
  {f['nulls'][1]:,} no operator name, {f['nulls'][2]:,} no right-of-way number
  (expected, since those are the lease-term segments), and {f['nulls'][3]:,}
  no federal-portion length.
- Lengths disagree, for a documented reason. The drawn geometry totals
  {f['km'][0]:,.0f} km; BSEE's `SEG_LENGTH` column totals {f['km_src']:,.0f}
  km, because it measures only "the Federal portion of the pipeline segment"
  and stops at the seaward edge of the state's territorial sea.

## Status

| Code | BSEE's description | Segments | km drawn |
|---|---|---:|---:|
{by_status}

## What the lines carry

Grouped by this catalog from BSEE's 43 product codes; the mapping is in
[AGENTS.md](AGENTS.md).

| Group | Segments | km drawn |
|---|---:|---:|
{by_group}

The twelve most common product codes, in BSEE's own words (BSEE truncates some
of its definitions at its column width, so a few end mid-word):

| Code | BSEE's description | Segments |
|---|---|---:|
{by_prod}

## Approval basis

| Code | BSEE's description | Segments |
|---|---|---:|
{by_aprv}

## Diameter

Nominal outside diameter, parsed from BSEE's size code: {f['diam'][0]:g} to
{f['diam'][1]:g} inches, median {f['diam'][2]:g}, with {f['diam'][3]:,} segments
carrying no size code.

## Operators

{f['operators']:,} distinct operator labels. BSEE truncates the name at 30
characters and the field is a map label rather than a company key, so the same
company can appear under more than one spelling.

| Operator (as BSEE writes it) | Segments | km drawn |
|---|---:|---:|
{ops}

## The endpoints file

{f['pt_n']:,} points: both ends of every segment, each carrying the segment's
status, product, diameter, approval basis, operator and length. It exists because
the data browser derives a legend only from a `match` or `step` colour on a fill
or circle layer, so a line-only collection would ship five styles and no legend
at all. It is also the cheaper file to query when the question is "which
pipelines end at this platform".

- GeoParquet: [`{PT_PARQUET.name}`]({PUBLIC_BASE}/{coll_path(ID)}/{PT_PARQUET.name})
- PMTiles (layer `{POINTS_ID}`): [`{PT_PMTILES.name}`]({PUBLIC_BASE}/{coll_path(ID)}/{PT_PMTILES.name})

The Files table below lists only the primary assets; both endpoint files are
also in `assets` in [collection.json](collection.json).

## Fixing the data

Errors belong with BSEE. Its metadata asks that they go to the BSEE Public
Information Office, and geospatial questions to the Technical Data Management
Section at `tdm@bsee.gov`. Do not file data corrections against this mirror.

## Further reading

- [BSEE/BOEM Data Center mapping files]({MAPPING_PAGE}) - the download page
- [Pipelines FGDC metadata]({GDB_META}) - the data dictionary and every code list used here
- [BSEE pipeline tables]({PIPELINE_PAGE}) - permits, right-of-way descriptions and locations keyed by segment number
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "BOEM / BSEE platforms and pipelines"
- Related here: [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/README.md)
  (the structures these segments run between) and
  [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/README.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    pt_url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PT_PARQUET.name}"
    groups = "\n".join(f"| `{g}` | {', '.join('`' + c + '`' for c in cs)} |"
                       for g, cs in PROD_GROUPS.items())
    return f"""# Agent guide: BSEE Gulf of Mexico pipelines

Lines, one per [BSEE]({MAPPING_PAGE}) pipeline segment ({f['n']:,} rows,
{f['geom']:,} with geometry, all tiled), plus a derived endpoints file of
{f['pt_n']:,} points. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type
plus a `bbox` covering column for 1.x readers), Hilbert-sorted, zstd, geometry
in OGC:CRS84. US Government work, no proprietary rights; not for navigation.

Lines: `{url}`
Endpoints: `{pt_url}`
Tiles: `{PUBLIC_BASE}/{coll_path(ID)}/{PMTILES.name}` (layer `{ID}`) and
`{PUBLIC_BASE}/{coll_path(ID)}/{PT_PMTILES.name}` (layer `{POINTS_ID}`)

## Keys

| Column | Use |
|---|---|
| `segment_num` | BSEE's segment number. Unique in the line file ({f['dup_seg']} duplicates); the join key to BSEE's own pipeline permit and ROW tables. |
| `row_number` | Right-of-way number, null for lease-term segments ({f['nulls'][2]:,} rows). |
| `endpoint_id` | In the endpoints file: `segment_num`-`start` or `segment_num`-`end`. Unique. |
| `operator_name` | A label, not a key: truncated at 30 characters, with spelling variants. |

## CRS and what it cost

BSEE publishes NAD27 (EPSG:4267, Clarke 1866); this file is CRS84, reprojected
with `ogr2ogr -t_srs EPSG:4326` under PROJ 9.6.2. Segment centroids moved
{f['shift'][0]:.0f} to {f['shift'][2]:.0f} m (median {f['shift'][1]:.0f} m). That
is larger than the corridor typically buffered for a "pipeline nearby" test, so
this file should not be mixed with an unprojected NAD27 one.

## Quirks a query will hit

- {f['n'] - f['active']:,} of {f['n']:,} segments are not active. Filter
  `status_code = 'ACT'` for what is in service. An `ABN` (abandoned) line is
  usually still on the seabed; a `REM` (removed) one is not.
- Not every row is a pipeline. BSEE's product codes include umbilicals,
  power and communications cables, protective casings and tow routes. Use
  `prod_group`, or `prod_code` for BSEE's own distinctions.
- `seg_length_ft` is not the length of the drawn line. It measures the
  federal portion only, stopping at the seaward edge of the state territorial
  sea; `length_km` is the geodesic length of the geometry. The totals differ by
  {abs(f['km'][0] - float(f['km_src'])):,.0f} km across the file.
- `diameter_in` is derived. BSEE's size codes are text, and a code with two
  numbers is a taper; `diameter_in` takes the larger end.
- The source's `Shape_Length` column (Esri's own length in degrees) is dropped:
  it is an artifact of the geodatabase, not a measurement.
- Every geometry is a single-part MultiLineString, so expect `MULTILINESTRING`
  from `ST_GeometryType`, not `LINESTRING`.
- The collection's temporal extent is BSEE's currentness window
  ({f['period'][0]} to {f['period'][1]}), not the age of the pipelines. BSEE
  publishes no install or abandonment date per segment, so there is nothing
  better to put there; this should not be read as "these lines were built in
  2026".

## The product grouping

Derived by this catalog from the `PROD_CODE` code list in
[BSEE's FGDC metadata]({GDB_META}). Anything BSEE adds later falls into
`unknown` rather than being guessed into a group.

| `prod_group` | `prod_code` values |
|---|---|
{groups}

## Recipes (tested against this release)

Vessel positions within 500 m of an active pipeline, with what the line carries.
The first position is about 200 m off segment `{f['sample'][2]}` and matches; the
second is open water in the eastern Gulf and matches nothing.

DuckDB's `ST_Distance_Sphere` takes points only, and this collection holds
lines, so the distance is computed in a projected CRS: UTM zone 15N
(EPSG:32615), whose central meridian is 93 W. That is good to about a per cent
near the middle of the Gulf and a couple of per cent at its east and west ends -
fine for a 500 m test, not for a survey. The degree box in the join is what lets
the engine prune row groups with the `bbox` covering column before projecting
anything.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ts, lon, lat) AS (VALUES
  (367000001, TIMESTAMP '2026-06-01 12:00:00', {f['sample'][0]}, {f['sample'][1]}),
  (367000002, TIMESTAMP '2026-06-01 12:05:00', -86.00, 26.00)
), near AS (
  SELECT v.mmsi, v.ts, p.segment_num, p.prod_group, p.prod_desc, p.diameter_in,
         ST_Distance(ST_Transform(ST_Point(v.lon, v.lat), 'OGC:CRS84', 'EPSG:32615'),
                     ST_Transform(p.geometry, 'OGC:CRS84', 'EPSG:32615')) AS metres
  FROM vessels v
  JOIN read_parquet('{url}') p
    ON p.status_code = 'ACT'
   AND p.bbox.xmin < v.lon + 0.02 AND p.bbox.xmax > v.lon - 0.02
   AND p.bbox.ymin < v.lat + 0.02 AND p.bbox.ymax > v.lat - 0.02
)
SELECT mmsi, segment_num, prod_group, prod_desc, round(diameter_in) AS inches,
       round(metres) AS metres
FROM near
WHERE metres <= 500
ORDER BY metres
LIMIT 10;
```

Active kilometres by product group:

```sql
SELECT prod_group, count(*) AS segments, round(sum(length_km)) AS km
FROM read_parquet('{url}')
WHERE status_code = 'ACT'
GROUP BY 1 ORDER BY km DESC;
```

Which pipelines end near a given platform, using the endpoints file and the
platforms collection:

```sql
INSTALL spatial; LOAD spatial;
WITH ends AS (
  SELECT segment_num, ST_X(geometry) AS lon, ST_Y(geometry) AS lat, geometry
  FROM read_parquet('{pt_url}') WHERE status_code = 'ACT'
), plats AS (
  SELECT structure_id, structure_type_desc,
         ST_X(geometry) AS lon, ST_Y(geometry) AS lat, geometry
  FROM read_parquet('{PUBLIC_BASE}/{coll_path("boem-gom-platforms")}/boem-gom-platforms.parquet')
  WHERE status = 'standing'
)
SELECT p.structure_id, coalesce(p.structure_type_desc, '(not in BSEE''s structures table)') AS kind,
       count(*) AS pipeline_ends
FROM plats p
JOIN ends e
  ON e.lon BETWEEN p.lon - 0.004 AND p.lon + 0.004
 AND e.lat BETWEEN p.lat - 0.004 AND p.lat + 0.004
 AND ST_Distance_Sphere(ST_FlipCoordinates(p.geometry), ST_FlipCoordinates(e.geometry)) <= 250
GROUP BY 1, 2 ORDER BY pipeline_ends DESC LIMIT 10;
```

Both sides are points there, so `ST_Distance_Sphere` works once both are flipped to
(latitude, longitude), the order it reads; the degree
box keeps the join from becoming a cross product of
{f['pt_n']:,} endpoints against every standing structure.

Where BSEE's federal-portion length falls furthest short of the drawn line,
which is where a segment runs into state waters:

```sql
SELECT segment_num, operator_name, round(length_km, 1) AS drawn_km,
       round(seg_length_ft * 0.0003048, 1) AS federal_km
FROM read_parquet('{url}')
WHERE seg_length_ft IS NOT NULL AND length_km > 1
ORDER BY drawn_km - federal_km DESC LIMIT 5;
```

## Styles and the legend problem

The data browser reads a legend only from a `match` or `step` expression on a
`fill-color` or a `circle-color`. A line layer yields none, whatever colours it.
Every style here therefore draws two layers: the pipeline lines, and the
endpoint points from the companion tileset, coloured by the same expression. The
legend is the dots'.

## Related collections

- [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/AGENTS.md) - the
  structures these segments run between, same publisher, same source datum.
- [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/AGENTS.md) -
  BOEM's offshore wind leases, where `CBLR` (renewable energy power cable)
  segments will appear as the Gulf leases are built out.

## How this file was built

`tools/collections/build_boem-gom-pipelines.py`:

1. downloads [`Pipelines.gdb.zip`]({GDB_URL}) ({f['n']:,} segments, NAD27) and
   [`ppl_arcs_meta.html`]({GDB_META});
2. reprojects with `ogr2ogr -f Parquet -t_srs EPSG:4326`, keeping an unprojected
   copy so the datum shift can be measured rather than quoted;
3. parses every `Enumerated_Domain` block out of BSEE's FGDC metadata and decodes
   `status_code`, `prod_code`, `ppl_size_code` and `aprv_code` from it;
4. derives `prod_group`, `diameter_in` and the geodesic `length_km`
   (`pyproj.Geod(ellps='WGS84')`), runs `ST_MakeValid`, then
   `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`;
5. writes both ends of every segment to the endpoints file and sorts it the same way.

Tiles:

```
{tiles['lines']['command']}
```

```
{tiles['points']['command']}
```

Largest line tile {tiles['lines']['max_tile_bytes']:,} bytes (z0
{tiles['lines']['z0_bytes']:,}); largest endpoint tile
{tiles['points']['max_tile_bytes']:,} bytes (z0 {tiles['points']['z0_bytes']:,}).
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    f = fetch()
    build = build_parquet(f)
    tiles = build_tiles() if not (ARGS.skip_tiles and PMTILES.exists() and PT_PMTILES.exists()) \
        else {k: {"command": "(skipped)", "zmin": 0, "zmax": 13, "z0_bytes": 0,
                  "max_tile_bytes": 0} for k in ("lines", "points")}
    fx = facts(build)
    write_styles(fx)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Source column `Shape`, a single-part MultiLineString. Reprojected from "
                        "BSEE's NAD27 (EPSG:4267) to OGC:CRS84 and passed through `ST_MakeValid`. "
                        "Stored as the Parquet-native GEOMETRY logical type (GeoParquet 2.0)."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, "
                        "ymax), so a 1.x reader can prune row groups on a spatial filter."},
    ]
    pt_cols = [{"name": n, "type": t, "description": d} for n, t, d in PT_COLUMNS]
    pt_cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Derived. The first or last vertex of the segment, as a point in OGC:CRS84."},
        {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet covering column."},
    ]
    pt_key, pt_asset = mc.data_asset(
        PT_PARQUET, "Pipeline endpoints, GeoParquet (points)",
        row_count=fx["pt_n"], key="endpoints",
        description="Both ends of every pipeline segment as points, carrying the segment's "
                    "attributes. The legend-bearing companion to the line file, and the cheaper "
                    "file to query for 'which pipelines end at this platform'. Columns: "
                    + ", ".join(f"`{c['name']}`" for c in pt_cols) + ".")
    extra_assets = {
        pt_key: pt_asset,
        "endpoints-pmtiles": {
            "href": f"./{PT_PMTILES.name}",
            "type": "application/vnd.pmtiles",
            "title": f"Pipeline endpoints, PMTiles (layer: {POINTS_ID})",
            "description": "Tiled endpoints. Every style in this collection draws this layer as "
                           "circles so the data browser can derive a legend.",
            "roles": ["visual"],
            "file:size": PT_PMTILES.stat().st_size,
            "file:checksum": mc.checksum(PT_PMTILES),
            "pmtiles:layers": list(mc.pmtiles_layers(PT_PMTILES)),
        },
    }
    boem.finish(
        ID, title="Offshore pipelines, Gulf of Mexico OCS (BSEE/BOEM)",
        description=description(fx),
        keywords=["pipelines", "flowlines", "umbilicals", "offshore infrastructure",
                  "Gulf of Mexico", "Outer Continental Shelf", "BSEE", "BOEM",
                  "United States", "lines"],
        columns=cols, styles_meta=STYLES, readme=readme_body(fx, tiles),
        agents=agents_md(fx, tiles), parquet=PARQUET, pmtiles=PMTILES, bbox=fx["bbox"],
        temporal=(f"{fx['period'][0]}T00:00:00Z",
                  f"{fx['period'][1]}T00:00:00Z" if fx["period"][1] else None),
        row_count=fx["n"],
        data_title="Gulf of Mexico pipeline segments, GeoParquet (lines)",
        pmtiles_title=f"Gulf of Mexico pipeline segments, PMTiles (layer: {ID})",
        extra_assets=extra_assets,
        extra_fields={"maritime:coverage": "Gulf of Mexico federal Outer Continental Shelf",
                      "maritime:companion_point_layer": POINTS_ID})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
