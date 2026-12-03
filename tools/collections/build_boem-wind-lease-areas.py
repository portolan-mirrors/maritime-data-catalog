#!/usr/bin/env python3
"""Build the `infrastructure/boem-wind-lease-areas` collection end to end.

    python tools/collections/build_boem-wind-lease-areas.py [--refresh] [--skip-tiles]

Pulls BOEM's Offshore Wind Lease Outlines feature service (one polygon per
offshore wind lease on the US Outer Continental Shelf, with its lessee, lease
type, lease date and state) and writes

  staging/publish/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.{parquet,pmtiles}
  staging/publish/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas-subdivided.parquet
  catalog/infrastructure/boem-wind-lease-areas/{collection.json,README.md,AGENTS.md,styles/*.json}

Only the lease outlines are built. BOEM also publishes wind planning areas and
wind energy areas, which are proposals rather than leases, and since the
January 2025 withdrawal of unleased OCS areas from wind leasing they no longer
say anything about where leasing will happen next. A lease, by contrast, is a
property interest that exists whatever the leasing schedule does, and it is what
a vessel position can be inside.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import boem  # noqa: E402
import eunat  # noqa: E402
import fisheries_subdivide as subdivide  # noqa: E402
import marcommon as mc  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, gpio_sort, log as _log, match,
    publish_dir, source_dir, step, style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "boem-wind-lease-areas"
SUB_ID = f"{ID}-subdivided"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUB_PARQUET = OUT / f"{SUB_ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

GIS_PAGE = "https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data"
SHAPEFILE_PAGE = "https://www.boem.gov/renewable-energy/boem-renewable-energy-shapefiles"
SERVICE = ("https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/"
           "Wind_Lease_Boundaries__BOEM_/FeatureServer")
LAYER = f"{SERVICE}/8"
LEASES_SERVICE = ("https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/"
                  "Wind_Leases__BOEM_/FeatureServer")
ITEM_PAGE = "https://www.arcgis.com/home/item.html?id=709831444a234968966667d84bcc0357"
ITEM_JSON = "https://www.arcgis.com/sharing/rest/content/items/709831444a234968966667d84bcc0357?f=json"
LICENSE_LABEL = "https://www.usa.gov/publicdomain/label/1.0/"
WITHDRAWAL_RULE = ("https://www.federalregister.gov/documents/2025/08/05/2025-14805/"
                   "rescission-of-renewable-energy-leasing-schedule")
ATTRIBUTION = "Bureau of Ocean Energy Management (BOEM), Office of Renewable Energy Programs (OREP)"
PAGE_SIZE = 1000

# USPS codes for the state labels BOEM uses, so a legend has fewer than 16 entries
# and the misspellings and abbreviations in `state` collapse onto one value each.
# The left-hand side is BOEM's published text, whitespace-stripped.
STATE_CODES = {
    "CA": "CA",
    "Delaware": "DE",
    "Delaware/Maryland": "DE-MD",
    "Louisanna/Texas": "LA-TX",
    "Maine": "ME",
    "Maryland": "MD",
    "Massachusetts": "MA",
    "Massachussets": "MA",
    "New Jersey": "NJ",
    "New York": "NY",
    "NY/NJ": "NY-NJ",
    "North Carolina": "NC",
    "Rhode Island": "RI",
    "Rhode Island / Massachusetts": "RI-MA",
    "Virginia": "VA",
}


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
ALIASES = f"[the layer's own field aliases]({LAYER}?f=json)"
SVC = f"[BOEM's Offshore Wind Lease Outlines service]({SERVICE})"

COLUMNS = [
    ("lease_number", "string",
     "Source column `LEASE_NUMBER`, BOEM's lease identifier such as `OCS-A 0486`. **Not unique**: "
     "a lease and its export-cable easement are separate rows with the same number. Use "
     "`lease_area_id` as the row key, and this column to join to BOEM's lease documents and to "
     f"its [Wind Leases block-level service]({LEASES_SERVICE})."),
    ("lease_area_id", "string",
     "Derived. `lease_number`, the lease type, and an ordinal where one lease has more than one "
     "polygon of the same type (largest area first), for example `OCS-A 0498-easement-2`. Unique "
     "in this file. It is stable for as long as a lease keeps the same polygons; BOEM publishes no "
     "per-polygon identifier of its own."),
    ("lease_type", "string",
     f"Source column `LEASE_TYPE`, alias 'Lease Type' ({ALIASES}). `Commercial`, `Research` or "
     "`Easement`. An easement row is the export-cable corridor that serves a lease: BOEM's service "
     "description says \"Easement sections are not dissolved into the lease but are considered "
     f"part of the lease agreement\" ({SVC}), so a cable corridor is a long thin polygon alongside "
     "the block-shaped lease."),
    ("resource", "string",
     f"Source column `RESOURCE`, alias 'Resource' ({ALIASES}). `Wind` throughout this service; "
     "BOEM publishes marine hydrokinetic leases through a separate layer."),
    ("company", "string",
     f"Source column `COMPANY`, alias 'Company' ({ALIASES}) - the lessee. A label rather than a "
     "key: BOEM writes the legal entity, which changes with project ownership, and one project can "
     "appear under a parent and a subsidiary name. Some values carry a trailing line break in the "
     "source; it is stripped here."),
    ("lease_date", "string",
     f"Source column `LEASE_DATE`, alias 'Date of Lease Issue' ({ALIASES}). Published as text in "
     "US `MM/DD/YYYY` order, sometimes with a leading space; reproduced as published, with "
     "surrounding whitespace stripped. Use `lease_date_iso` for comparisons."),
    ("lease_date_iso", "date",
     "Derived. `lease_date` parsed as `MM/DD/YYYY`. Null where BOEM publishes no date or a value "
     "that does not parse; the count is in the README."),
    ("lease_year", "int32", "Derived. Calendar year of `lease_date_iso`."),
    ("lease_term", "string",
     f"Source column `LEASE_TERM`, alias 'Length of Lease' ({ALIASES}), as text: '25 Years', "
     "'33 Years', ' 39 years'. Reproduced as published, whitespace-stripped."),
    ("lease_term_years", "int32",
     "Derived. The integer in `lease_term`. Null where BOEM publishes none."),
    ("project_easement", "string",
     f"Source column `PROJECT_EASEMENT`, alias 'Project Easement' ({ALIASES}). A date where the "
     "easement has been granted, `TBD` where it has not; `TDB` also occurs, which is BOEM's typo "
     "for the same thing. Reproduced as published: this catalog does not correct the producer's "
     "values, only documents them."),
    ("acres", "int64",
     f"Source column `ACRES`, alias 'Acres' ({ALIASES}) - BOEM's own area figure for the lease "
     "area. Null for some rows, mostly easements. Compare with `area_km2`, which is computed from "
     "the geometry: where the two disagree the lease has been modified since the acreage was "
     "recorded."),
    ("area_km2", "double",
     "Derived. Geodesic area of the polygon in square kilometres, computed with pyproj's "
     "`Geod(ellps='WGS84')`. Never null, so it is the safe column to band or sort on."),
    ("state", "string",
     f"Source column `STATE`, alias 'State' ({ALIASES}) - the state the lease is off, as BOEM "
     "writes it, whitespace-stripped. BOEM's values are inconsistent: full names, two-letter "
     "codes (`CA`, `NY/NJ`), and the misspellings `Massachussets` and `Louisanna/Texas`. They are "
     "reproduced as published; `state_code` is the normalised version."),
    ("state_code", "string",
     "Derived. `state` mapped to USPS two-letter codes, with a hyphen where a lease is off two "
     "states (`RI-MA`, `NY-NJ`, `DE-MD`, `LA-TX`). The mapping is in [AGENTS.md](AGENTS.md). It "
     "exists because BOEM's own `state` column has more spellings than states, which makes an "
     "unreadable legend."),
    ("sovereign_iso3", "string",
     "Derived. `USA` for every row: these are leases on the United States Outer Continental Shelf. "
     "Present so this collection joins to the rest of the catalog and to an AIS flag state on the "
     "same column name."),
    ("protraction_number", "string",
     f"Source column `PROTRACTION_NUMBER`, alias 'Protraction Number' ({ALIASES}), for example "
     "`NK19-07`. The identifier of the Official Protraction Diagram, BOEM's chart of OCS lease "
     "blocks, that the lease sits on."),
    ("protraction_name", "string",
     f"Source column `PROTRACTION_NAME`, alias 'Name of Protraction Diagram' ({ALIASES}), for "
     "example `Providence`."),
    ("project_name_1", "string",
     f"Source column `PROJECT_NAME_1`, alias 'Name of First Planned Project' ({ALIASES}). The "
     "project name the public knows a lease by (`Vineyard Wind 1`, `Revolution Wind`), where a "
     "project has been named. A lease can hold more than one project."),
    ("project_name_2", "string",
     f"Source column `PROJECT_NAME_2`, alias 'Name of Second Planned Project' ({ALIASES})."),
    ("project_name_3", "string",
     f"Source column `PROJECT_NAME_3`, alias 'Name of Third Planned Project' ({ALIASES})."),
    ("lease_document_1", "string",
     f"Source column `LEASE_DOCUMENT1`, alias 'Lease Document1 Link' ({ALIASES}) - a URL on "
     "boem.gov for the lease or right-of-way grant PDF."),
    ("lease_document_2", "string",
     f"Source column `LEASE_DOCUMENT2`, alias 'Lease Document2 Link' ({ALIASES}) - a second URL, "
     "usually the project's BOEM page."),
    ("fast41_url", "string",
     f"Source column `FAST41`, alias 'Link to FAST41 Project Page' ({ALIASES}) - the project's "
     "entry on the [Federal Permitting Dashboard](https://www.permits.performance.gov/), where a "
     "project is covered by Title 41 of the FAST Act. BOEM also writes the literal text "
     "`n/a - constructed` here; it is reproduced as published rather than turned into a null."),
    ("objectid", "int64",
     f"Source column `OBJECTID` ({ALIASES}) - the feature service's internal row number. Kept so a "
     "row can be traced back to the live service, but **not** a stable identifier: ArcGIS "
     "renumbers it when a layer is republished. Use `lease_area_id`."),
]

SUB_COLUMNS = [
    ("lease_area_id", "string", "The parent row's `lease_area_id`. Repeated once per part."),
    ("part_index", "int32",
     "Derived. 0-based index of this part within its parent polygon. `lease_area_id` plus "
     "`part_index` is unique."),
    ("lease_number", "string", "The parent row's `lease_number`."),
    ("lease_type", "string", "The parent row's `lease_type`."),
    ("company", "string", "The parent row's `company`."),
    ("state_code", "string", "The parent row's `state_code`."),
    ("lease_year", "int32", "The parent row's `lease_year`."),
    ("area_km2", "double",
     "The **parent** lease's geodesic area in square kilometres, not the part's. Aggregating it "
     "over parts would multiply it; group by `lease_area_id` first."),
]


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------
def fetch() -> dict:
    """Page the feature service to GeoJSON in EPSG:4326, and keep its metadata."""
    files = {
        "service": download(f"{SERVICE}?f=json", SRC / "service.json", force=ARGS.refresh),
        "layer": download(f"{LAYER}?f=json", SRC / "layer8.json", force=ARGS.refresh),
        "item": download(ITEM_JSON, SRC / "agol_item.json", force=ARGS.refresh),
    }
    count_file = download(f"{LAYER}/query?where={quote('1=1')}&returnCountOnly=true&f=json",
                          SRC / "count.json", force=True)
    total = json.loads(count_file.read_text())["count"]
    pages, offset = [], 0
    while True:
        url = (f"{LAYER}/query?where={quote('1=1')}&outFields=*&outSR=4326&f=geojson"
               f"&resultOffset={offset}&resultRecordCount={PAGE_SIZE}")
        page = download(url, SRC / f"leases_{offset:05d}.geojson", force=ARGS.refresh)
        data = json.loads(page.read_text())
        got = len(data.get("features", []))
        pages.append(page)
        offset += got
        if got == 0 or offset >= total:
            break
    log(f"service reports {total} features; fetched {offset} in {len(pages)} page(s)")
    if offset != total:
        raise SystemExit(f"fetched {offset} features but the service counts {total}")
    files["pages"] = pages
    files["count"] = total
    return files


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build_parquet(f: dict) -> dict:
    import duckdb
    import geopandas as gpd
    import pandas as pd
    from pyproj import Geod
    from shapely import to_wkb

    OUT.mkdir(parents=True, exist_ok=True)
    frames = [gpd.read_file(p) for p in f["pages"]]
    g = pd.concat(frames, ignore_index=True)
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326)
    log(f"read {len(g)} lease polygons")
    g = g.rename(columns={c: c.lower() for c in g.columns if c != "geometry"})
    g = g.rename(columns={"lease_document1": "lease_document_1",
                          "lease_document2": "lease_document_2",
                          "fast41": "fast41_url"})
    g = g.drop(columns=[c for c in ("lease_number_company", "shape__area", "shape__length")
                        if c in g.columns])

    text = ["lease_number", "lease_type", "resource", "company", "lease_date", "lease_term",
            "project_easement", "state", "protraction_number", "protraction_name",
            "project_name_1", "project_name_2", "project_name_3", "lease_document_1",
            "lease_document_2", "fast41_url"]
    for c in text:
        g[c] = g[c].map(lambda v: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else None)
        g[c] = g[c].replace("", None)

    g["lease_date_iso"] = pd.to_datetime(g.lease_date, format="%m/%d/%Y", errors="coerce")
    g["lease_year"] = g.lease_date_iso.dt.year.astype("Int32")
    g["lease_term_years"] = (g.lease_term.str.extract(r"(\d+)")[0]
                             .astype("Float64").astype("Int32"))
    unmapped = sorted({s for s in g.state.dropna() if s not in STATE_CODES})
    if unmapped:
        raise SystemExit(f"state labels with no USPS mapping: {unmapped}")
    g["state_code"] = g.state.map(STATE_CODES)
    g["sovereign_iso3"] = "USA"
    geod = Geod(ellps="WGS84")
    g["area_km2"] = [round(abs(geod.geometry_area_perimeter(x)[0]) / 1e6, 4) for x in g.geometry]
    g["acres"] = pd.to_numeric(g.acres, errors="coerce").astype("Int64")

    # A deterministic row key: BOEM publishes none, and OBJECTID is renumbered on
    # republish. Largest polygon of a (lease, type) pair first, so the main lease
    # area keeps the unsuffixed id when a second polygon appears later.
    g = g.sort_values(["lease_number", "lease_type", "area_km2"],
                      ascending=[True, True, False]).reset_index(drop=True)
    ids = []
    seen: dict[tuple[str, str], int] = {}
    for rec in g.itertuples(index=False):
        key = (rec.lease_number, rec.lease_type)
        seen[key] = seen.get(key, 0) + 1
        slug = re.sub(r"[^a-z0-9]+", "-", (rec.lease_type or "unknown").lower()).strip("-")
        ids.append(f"{rec.lease_number}-{slug}" + (f"-{seen[key]}" if seen[key] > 1 else ""))
    g["lease_area_id"] = ids
    if g.lease_area_id.duplicated().any():
        raise SystemExit("lease_area_id is not unique")

    stage = TMP / "stage.parquet"
    g.to_parquet(stage, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    sel = ", ".join(f'"{c}" AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(ST_MakeValid(geometry)) AS geometry "
                f"FROM read_parquet('{stage}')) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])

    # The subdivided companion. One easement polygon in this release is a digitised
    # export-cable corridor with far more vertices than the rest of the file put
    # together, so a point-in-polygon probe reads it whole unless it is cut up.
    keys = [c for c, _, _ in SUB_COLUMNS if c != "part_index"]
    rows = con.execute(f"""SELECT {', '.join('"' + c + '"' for c in keys if c != 'part_index')},
                           ST_AsWKB(geometry) FROM '{PARQUET.as_posix()}'""").fetchall()
    parts = subdivide.subdivide_rows([tuple(r) for r in rows], wkb_index=len(keys))
    log(f"subdivided {len(rows)} polygons into {len(parts):,} parts "
        f"(<= {subdivide.MAX_VERTICES} vertices each)")
    import pyarrow as pa

    order = [c for c, _, _ in SUB_COLUMNS if c != "part_index"] + ["part_index", "geometry"]
    table = pa.table({name: [r[i] for r in parts] for i, name in enumerate(order)})
    sub_unsorted = TMP / "sub_unsorted.parquet"
    import pyarrow.parquet as pq

    pq.write_table(table, sub_unsorted, compression="zstd")
    log("gpio check (subdivided): " + gpio_sort(sub_unsorted, SUB_PARQUET))
    sub_unsorted.unlink()
    eunat.check_columns(SUB_PARQUET, [c for c, _, _ in SUB_COLUMNS])

    item = json.loads(f["item"].read_text())
    service = json.loads(f["service"].read_text())
    return {
        "n_sub": len(parts),
        "item_modified": pd.to_datetime(item["modified"], unit="ms").date().isoformat(),
        "license_info": item.get("licenseInfo"),
        # The service description opens with the anchor text of a link to BOEM's
        # metadata page; strip it so the quote starts at BOEM's own sentence.
        "service_description": re.sub(
            r"^Metadata\s+", "", re.sub(
                r"\s+", " ", re.sub(r"<[^>]+>", " ", service.get("description") or "")).strip()),
        "verts": con.execute(
            f"SELECT sum(ST_NPoints(geometry)), max(ST_NPoints(geometry)) FROM '{PARQUET.as_posix()}'"
        ).fetchone(),
    }


TILE_PROPS = ["lease_area_id", "lease_number", "lease_type", "company", "state", "state_code",
              "lease_date", "lease_year", "lease_term", "acres", "area_km2", "project_name_1",
              "protraction_name", "fast41_url"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="BOEM offshore wind lease outlines",
                 description="Offshore wind leases, research leases and export-cable easements on "
                             "the US Outer Continental Shelf (BOEM)",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
                 extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Styles: rust family, the light-to-mid end, so the wind leases read as the same
# theme as the platforms and pipelines without being mistaken for them.
# ---------------------------------------------------------------------------
R = boem.RUST
TYPE_COLORS = [("Commercial", "#b2491f"), ("Easement", "#2f6f8f"), ("Research", "#c9a227")]
AREA_BANDS = [(50, R["lightest"]), (150, R["lighter"]), (300, R["mid"]),
              (500, R["dark"]), (700, R["darkest"])]
ERA_BANDS = [(2015, R["lighter"]), (2019, R["mid"]), (2022, R["dark"]), (2024, R["darkest"])]
STATE_PALETTE = ["#b2491f", "#e8a373", "#7a3312", "#c9a227", "#2f6f8f", "#3f8f7a", "#8e4b8a",
                 "#5a2208", "#d88a5a", "#9a3f17", "#6f7c3f", "#1f4e63", "#a8761a", "#5e2a6b"]

STYLES = [
    {"file": "lease-type.json", "default": True, "title": "Lease type",
     "description": "Rust for commercial leases, blue for the export-cable easements that serve "
                    "them, yellow for the research lease. The easements are the long thin "
                    "polygons running shoreward; BOEM keeps them as separate rows that share the "
                    "lease number."},
    {"file": "lessee.json", "default": False, "title": "Lessee",
     "description": "PLACEHOLDER: replaced by styles_meta() with the lessees in this release."},
    {"file": "state.json", "default": False, "title": "State the lease is off",
     "description": "PLACEHOLDER: replaced by styles_meta() with the states in this release."},
    {"file": "area.json", "default": False, "title": "Lease area",
     "description": "Pale-to-dark rust steps by geodesic area: under 50 km2, 50-149, 150-299, "
                    "300-499, 500-699, and 700 km2 and over. Computed from the geometry rather "
                    "than read from BOEM's `ACRES`, which is null on several rows."},
    {"file": "lease-era.json", "default": False, "title": "When the lease was issued",
     "description": "Pale-to-dark rust steps by the year of issue: before 2015, 2015-2018, "
                    "2019-2021, 2022-2023, and 2024 onward. Rows with no published lease date "
                    "take the palest colour."},
    {"file": "monochrome.json", "default": False, "title": "Every lease area, one colour",
     "description": "A single rust fill for every lease and easement, for use as a reference "
                    "layer under vessel tracks. No legend, by design."},
]


def present_values(column: str) -> list[str]:
    import duckdb

    return [r[0] for r in duckdb.connect().execute(
        f"SELECT {column} FROM '{PARQUET.as_posix()}' WHERE {column} IS NOT NULL "
        f"GROUP BY 1 ORDER BY count(*) DESC, 1").fetchall()]


def style_branches() -> dict:
    """The branch lists the data supports: companies capped, states all present."""
    companies = present_values("company")[:10]
    states = present_values("state_code")
    return {
        "companies": list(zip(companies, STATE_PALETTE[:len(companies)])),
        "states": list(zip(states, (STATE_PALETTE * 3)[:len(states)])),
    }


def write_styles() -> dict:
    V = boem.verify_match_branches
    b = style_branches()
    types = [(c, col) for c, col in TYPE_COLORS if c in present_values("lease_type")]
    V(PARQUET, "lease_type", [c for c, _ in types])
    V(PARQUET, "company", [c for c, _ in b["companies"]])
    V(PARQUET, "state_code", [c for c, _ in b["states"]])
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["lease-type.json"] = doc("BOEM offshore wind leases by lease type",
                               P(ID, match("lease_type", types, R["unknown"]), layer_id="type"))
    s["lessee.json"] = doc("BOEM offshore wind leases by lessee",
                           P(ID, match("company", b["companies"], R["unknown"]), layer_id="lessee"))
    s["state.json"] = doc("BOEM offshore wind leases by state",
                          P(ID, match("state_code", b["states"], R["unknown"]), layer_id="state"))
    s["area.json"] = doc("BOEM offshore wind leases by area",
                         P(ID, step("area_km2", R["lightest"], AREA_BANDS), layer_id="area"))
    s["lease-era.json"] = doc("BOEM offshore wind leases by year of issue",
                              P(ID, step("lease_year", R["lightest"], ERA_BANDS), layer_id="era"))
    s["monochrome.json"] = doc("BOEM offshore wind leases",
                               P(ID, R["anchor"], layer_id="all"))
    write_style_files(CDIR, s)
    return b


def styles_meta(f) -> list[dict]:
    out = [dict(s) for s in STYLES]
    companies = ", ".join(c for c, _ in f["branches"]["companies"])
    out[1]["description"] = (
        f"Colour by lessee, for the {len(f['branches']['companies'])} companies holding the most "
        f"rows in this release: {companies}. The other {f['n_companies'] - len(f['branches']['companies'])} "
        f"lessees share the grey fallback. `company` is the legal entity on the lease, so a "
        f"project can change colour when it changes owner.")
    out[2]["description"] = (
        f"Colour by the state a lease lies off, normalised to USPS codes: "
        f"{', '.join(c for c, _ in f['branches']['states'])}. Hyphenated codes are leases BOEM "
        f"records against two states. BOEM's own `state` column has "
        f"{f['n_state_labels']} spellings for these {len(f['branches']['states'])} codes, "
        f"including two misspellings, which is why the style uses the normalised column.")
    return out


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
    f["leases"] = q(f"SELECT count(DISTINCT lease_number) FROM '{p}'")[0][0]
    f["by_type"] = q(f"""SELECT lease_type, count(*), round(sum(area_km2)) FROM '{p}'
                         GROUP BY 1 ORDER BY 2 DESC""")
    f["by_state"] = q(f"""SELECT state_code, count(*), round(sum(area_km2)),
                          string_agg(DISTINCT state, ' / ') FROM '{p}'
                          GROUP BY 1 ORDER BY 3 DESC""")
    f["by_year"] = q(f"""SELECT lease_year, count(*) FROM '{p}' WHERE lease_year IS NOT NULL
                         GROUP BY 1 ORDER BY 1""")
    f["n_companies"] = q(f"SELECT count(DISTINCT company) FROM '{p}'")[0][0]
    f["n_state_labels"] = q(f"SELECT count(DISTINCT state) FROM '{p}'")[0][0]
    f["top_companies"] = q(f"""SELECT company, count(*), round(sum(area_km2)) FROM '{p}'
                               WHERE company IS NOT NULL GROUP BY 1 ORDER BY 3 DESC LIMIT 8""")
    f["km2"] = q(f"""SELECT round(sum(area_km2)), round(min(area_km2), 1), round(max(area_km2)),
                     round(median(area_km2)) FROM '{p}'""")[0]
    f["acres_null"] = q(f"SELECT count(*) FROM '{p}' WHERE acres IS NULL")[0][0]
    f["date_null"] = q(f"SELECT count(*) FROM '{p}' WHERE lease_date_iso IS NULL")[0][0]
    f["term_null"] = q(f"SELECT count(*) FROM '{p}' WHERE lease_term_years IS NULL")[0][0]
    f["dates"] = q(f"SELECT min(lease_date_iso), max(lease_date_iso) FROM '{p}'")[0]
    f["projects"] = q(f"SELECT count(project_name_1) FROM '{p}'")[0][0]
    f["fast41"] = q(f"SELECT count(*) FROM '{p}' WHERE fast41_url LIKE 'http%'")[0][0]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["pacific"] = q(f"SELECT count(*) FROM '{p}' WHERE bbox.xmax < -110")[0][0]
    f["gulf"] = q(f"SELECT count(*) FROM '{p}' WHERE state_code = 'LA-TX'")[0][0]
    f["acres_vs"] = q(f"""SELECT lease_area_id, acres, round(area_km2),
                          round(acres * 0.00404686) FROM '{p}'
                          WHERE acres IS NOT NULL
                          ORDER BY abs(area_km2 - acres * 0.00404686) DESC LIMIT 5""")
    f["sub_max"] = q(f"SELECT max(ST_NPoints(geometry)) FROM '{SUB_PARQUET.as_posix()}'")[0][0]
    # Sample positions for the AGENTS.md recipe: inside the two largest
    # commercial leases, so the documented query returns rows against this
    # release rather than looking plausible and matching nothing.
    f["samples"] = q(f"""SELECT round(ST_X(ST_Centroid(geometry)), 4),
                          round(ST_Y(ST_Centroid(geometry)), 4), lease_area_id FROM '{p}'
                          WHERE lease_type = 'Commercial'
                            AND ST_Within(ST_Centroid(geometry), geometry)
                          ORDER BY area_km2 DESC, lease_area_id LIMIT 2""")
    return f


def description(f) -> str:
    return (
        f"{f['n']:,} polygons covering the active offshore wind leases on the United States Outer "
        f"Continental Shelf, as [BOEM's Offshore Wind Lease Outlines]({ITEM_PAGE}) feature "
        f"service publishes them: {f['leases']:,} lease numbers held by {f['n_companies']:,} lessees, "
        f"{f['km2'][0]:,.0f} km2 in all, from {f['dates'][0]:%Y-%m-%d} to {f['dates'][1]:%Y-%m-%d}. "
        f"A row is a commercial lease, a research lease, or the export-cable easement that serves "
        f"one: BOEM dissolves a lease's blocks into one outline but keeps the easement separate, "
        f"so a lease number can appear more than once. Attributes are the lessee, the lease date "
        f"and term, the state, the protraction diagram, the planned project names, and links to "
        f"the lease document and the project's Federal Permitting Dashboard page. Coverage is the "
        f"Atlantic, the Pacific ({f['pacific']} lease areas off California) and the Gulf of "
        f"Mexico ({f['gulf']}, which BOEM labels `Louisanna/Texas`). **Lease outlines only.** BOEM also publishes wind planning areas "
        f"and wind energy areas; those are proposals, and since the January 2025 withdrawal of "
        f"unleased OCS areas from wind leasing (recited in BOEM's "
        f"[rescission of its leasing schedule]({WITHDRAWAL_RULE})) they no longer indicate where "
        f"leasing will happen next. A companion `-subdivided` GeoParquet cuts the polygons into "
        f"parts of at most {subdivide.MAX_VERTICES} vertices for fast point-in-polygon joins. "
        f"US Government work, [public domain]({LICENSE_LABEL}). Not for navigation. See the "
        f"[agent guide](AGENTS.md) for the join keys and a tested vessel-position recipe."
    )


def readme_body(f, tiles) -> str:
    by_type = "\n".join(f"| {t} | {n:,} | {km:,.0f} |" for t, n, km in f["by_type"])
    by_state = "\n".join(f"| `{c}` | {lbl} | {n:,} | {km:,.0f} |"
                         for c, n, km, lbl in f["by_state"])
    by_year = "\n".join(f"| {y} | {n:,} |" for y, n in f["by_year"])
    comps = "\n".join(f"| {c} | {n:,} | {km:,.0f} |" for c, n, km in f["top_companies"])
    acres = "\n".join(f"| `{i}` | {a:,} | {km:,.0f} | {conv:,.0f} |"
                      for i, a, km, conv in f["acres_vs"])
    return f"""
{description(f)}

BOEM describes the layer itself as: "{f['service_description']}"

## What a row is

One polygon per **lease area**: {f['n']:,} rows covering {f['leases']:,} lease
numbers, {f['geom']:,} with geometry, all {f['n']:,} in the tiles. `lease_number`
is **not** unique, because a lease and its export-cable easement are separate
rows with the same number; `lease_area_id` is this catalog's unique row key, and
it is derived, because BOEM publishes no per-polygon identifier and `OBJECTID` is
renumbered whenever the layer is republished.

{f['projects']:,} rows name a planned project, and {f['fast41']:,} link to a
[Federal Permitting Dashboard](https://www.permits.performance.gov/) page.

## Coverage, vintage and what is missing

- **Leases, not plans.** This collection carries lease outlines only. BOEM's
  [Renewable Energy GIS Data page]({GIS_PAGE}) also offers wind planning areas,
  wind energy areas and marine hydrokinetic planning areas. Those are proposals;
  a January 2025 withdrawal of unleased OCS areas from wind leasing, recited in
  BOEM's own [rescission of the renewable energy leasing schedule]({WITHDRAWAL_RULE})
  (published 2025-08-05, effective 2025-09-04), means they no longer indicate
  where leasing will happen next. A lease is a property interest that stands
  whatever the leasing schedule does.
- **Federal waters only.** BOEM's service description for the companion layer is
  explicit: "State leases are managed by individual state leasing authorities",
  so a state-water wind lease is not here.
- **Provisional leases are included.** BOEM: "Leases are considered provisional
  after auction and prior to signatures from BOEM and the Lessee."
- **Vintage.** The ArcGIS Online item was last modified
  {f['item_modified']}; the newest lease date in this release is
  {f['dates'][1]:%Y-%m-%d}. BOEM states no update cadence for the service. The
  shapefile and geodatabase downloads on the
  [GIS data page]({GIS_PAGE}) and the
  [shapefiles page]({SHAPEFILE_PAGE}) lag the service, which is why this
  collection is built from the service.
- **Attribute gaps.** {f['acres_null']:,} rows have no `acres`,
  {f['date_null']:,} no parsable lease date, {f['term_null']:,} no lease term.
  `area_km2` is computed from the geometry and is never null.
- **BOEM's own values are untidy, and are reproduced as published.** The `state`
  column has {f['n_state_labels']} spellings for {len(f['by_state'])} states,
  including the misspellings `Massachussets` and `Louisanna/Texas`;
  `project_easement` carries both `TBD` and the typo `TDB`. This catalog adds
  normalised `state_code` rather than editing the producer's text.

## Lease types

| Type | Rows | km2 |
|---|---:|---:|
{by_type}

## Where the leases are

| Code | BOEM's own label(s) | Rows | km2 |
|---|---|---:|---:|
{by_state}

## When they were issued

| Year | Lease areas |
|---|---:|
{by_year}

## Largest lessees by area

| Lessee (as BOEM writes it) | Rows | km2 |
|---|---:|---:|
{comps}

## BOEM's acreage against the geometry

Where the two disagree most. `acres` is BOEM's recorded figure; the third column
is the geodesic area of the polygon, the fourth is `acres` converted to km2.

| `lease_area_id` | `acres` | km2 from geometry | km2 from `acres` |
|---|---:|---:|---:|
{acres}

## Areas range widely

{f['km2'][1]:g} to {f['km2'][2]:,.0f} km2, median {f['km2'][3]:,.0f}. The
smallest rows are easement corridors and the largest are multi-block commercial
leases.

## The subdivided companion

The polygons carry {f['verts'][0]:,} vertices between them, and
{f['verts'][1]:,} of those are in a single export-cable easement - a digitised
corridor rather than a block outline. A point-in-polygon probe against the main
file therefore reads that whole geometry. `{SUB_PARQUET.name}` holds the same
areas cut into {f['n_sub']:,} parts of at most {f['sub_max']:,} vertices with the
key columns repeated, so an AIS join reads kilobytes instead. Group by
`lease_area_id` to get back to one row per lease area.

## Fixing the data

Lease attributes and boundaries belong to BOEM's Office of Renewable Energy
Programs; corrections go to BOEM through the
[Renewable Energy GIS Data page]({GIS_PAGE}), not to this mirror.

## Further reading

- [BOEM Renewable Energy GIS Data]({GIS_PAGE}) - the publisher's data page
- [Offshore Wind Lease Outlines]({ITEM_PAGE}) - the ArcGIS Online item, with BOEM's license statement
- [The feature service]({SERVICE}) and [its layer schema]({LAYER}?f=json) - what this collection was built from
- [Offshore Wind Leases (block level)]({LEASES_SERVICE}) - BOEM's undissolved blocks and sub-blocks, joinable on `lease_number`
- [BOEM renewable energy shapefiles]({SHAPEFILE_PAGE}) - the file downloads, which lag the service
- [Rescission of Renewable Energy Leasing Schedule]({WITHDRAWAL_RULE}) - the rule that recites the January 2025 withdrawal
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 5, which proposed this collection
- Related here: [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/README.md)
  and [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/README.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUB_PARQUET.name}"
    states = "\n".join(f"| `{k}` | `{v}` |" for k, v in sorted(STATE_CODES.items()))
    return f"""# Agent guide: BOEM offshore wind lease areas

Polygons, one per lease area ({f['n']:,} rows, {f['geom']:,} with geometry, all
tiled), plus a subdivided companion of {f['n_sub']:,} parts. GeoParquet 2.0
(Parquet-native `GEOMETRY` logical type plus a `bbox` covering column for 1.x
readers), Hilbert-sorted, zstd, geometry in OGC:CRS84. US Government work,
[public domain]({LICENSE_LABEL}).

Data: `{url}`
Subdivided: `{sub_url}`
Tiles: `{PUBLIC_BASE}/{coll_path(ID)}/{PMTILES.name}` (layer `{ID}`)

## Keys

| Column | Use |
|---|---|
| `lease_area_id` | Unique row key, derived here (`lease_number` + lease type + an ordinal). |
| `lease_number` | BOEM's lease number. **Not unique**: {f['n']:,} rows carry {f['leases']:,} numbers, because easements share the lease's number. Join to BOEM's lease documents and to its block-level [Wind Leases service]({LEASES_SERVICE}) on it. |
| `protraction_number` | Official Protraction Diagram, for joining to BOEM lease-block data. |
| `objectid` | The live service's row number. Traceability only: ArcGIS renumbers it on republish. |
| `sovereign_iso3` | `USA` throughout, so this collection joins to the rest of the catalog on the same column name. |

## Which file to use

Use the main file for attributes and for drawing. Use `{SUB_PARQUET.name}` for a
point-in-polygon join over many positions: the main file holds
{f['verts'][0]:,} vertices, {f['verts'][1]:,} of them in one export-cable
easement, so a probe against it reads that whole geometry. The subdivided parts
hold at most {f['sub_max']:,} vertices each. Group by `lease_area_id` afterwards;
`area_km2` in the subdivided file is the **parent's** area, so summing it over
parts multiplies it.

## Quirks a query will hit

- **`lease_number` is not a row key.** A lease and its easement share it.
- **Easements are not leases.** `lease_type = 'Easement'` rows are export-cable
  corridors: long thin polygons running shoreward. Filter them out for a
  "how much sea is leased" answer, keep them for "is this vessel over a cable
  corridor".
- **BOEM's text columns are untidy and are reproduced as published**: two
  misspelled state labels, `TDB` for `TBD` in `project_easement`, the literal
  `n/a - constructed` in `fast41_url`, trailing line breaks in `company`
  (stripped here). Use `state_code` when you need to group by state.
- **`acres` is null on {f['acres_null']:,} rows** and disagrees with the geometry
  on others; `area_km2` is derived from the geometry and is always present.
- **No status column.** BOEM publishes no "constructed / under construction /
  planned" flag here. `fast41_url` sometimes carries `n/a - constructed`, which
  is the only hint in the data, and the proposed and installed turbine, cable and
  substation layers on the [GIS data page]({GIS_PAGE}) are where build status
  actually lives.
- **Planning areas are not here**, deliberately; see the README.

## State normalisation

`state_code` is derived from BOEM's `state` with this mapping. Anything BOEM adds
later fails the build rather than being guessed into a code.

| BOEM's `state` | `state_code` |
|---|---|
{states}

## Recipes (tested against this release)

Which lease area a vessel position is inside, using the subdivided file. The
first two positions are inside `{f['samples'][0][2]}` and
`{f['samples'][1][2]}`; the third is mid-Atlantic and returns a null lease,
which is what the `LEFT JOIN` is there to show.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ts, lon, lat) AS (VALUES
  (367000003, TIMESTAMP '2026-06-01 09:00:00', {f['samples'][0][0]}, {f['samples'][0][1]}),
  (367000004, TIMESTAMP '2026-06-01 09:30:00', {f['samples'][1][0]}, {f['samples'][1][1]}),
  (367000005, TIMESTAMP '2026-06-01 10:00:00', -40.00, 30.00)
)
SELECT v.mmsi, l.lease_area_id, l.lease_number, l.lease_type, l.company, l.state_code
FROM vessels v
LEFT JOIN read_parquet('{sub_url}') l
  ON ST_Within(ST_Point(v.lon, v.lat), l.geometry)
ORDER BY v.mmsi;
```

Leased sea area by state, easements excluded:

```sql
SELECT state_code, count(*) AS lease_areas, round(sum(area_km2)) AS km2
FROM read_parquet('{url}')
WHERE lease_type <> 'Easement'
GROUP BY 1 ORDER BY km2 DESC;
```

Named projects with their lease and permitting-dashboard link:

```sql
SELECT lease_number, company, project_name_1, lease_date_iso, fast41_url
FROM read_parquet('{url}')
WHERE project_name_1 IS NOT NULL AND fast41_url LIKE 'http%'
ORDER BY lease_date_iso DESC LIMIT 10;
```

Export-cable easements, longest first, which is where survey and cable-lay
traffic concentrates:

```sql
SELECT lease_area_id, company, state_code, round(area_km2, 1) AS km2
FROM read_parquet('{url}')
WHERE lease_type = 'Easement'
ORDER BY km2 DESC LIMIT 5;
```

## Related collections

- [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/AGENTS.md) and
  [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/AGENTS.md) - the
  oil and gas side of BOEM/BSEE's OCS, Gulf of Mexico only.
- The pipelines collection's `prod_code` list includes `CBLR`, "renewable energy
  power cable", which is where Gulf wind export cables will appear as these
  leases are built out.

## How this file was built

`tools/collections/build_boem-wind-lease-areas.py`:

1. reads the feature count from
   [`{LAYER}/query`]({LAYER}/query?where=1%3D1&returnCountOnly=true&f=json), then
   pages `outFields=*&outSR=4326&f=geojson` at {PAGE_SIZE} features a page and
   fails if the total does not match;
2. keeps the service, layer and ArcGIS Online item JSON as the provenance record
   (the item's `licenseInfo` is the public-domain label this collection cites);
3. normalises whitespace in BOEM's text columns, parses `lease_date` and
   `lease_term`, maps `state` to `state_code`, computes the geodesic `area_km2`
   with `pyproj.Geod(ellps='WGS84')` and builds `lease_area_id`;
4. runs `ST_MakeValid`, then
   `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`;
5. subdivides with `tools/collections/fisheries_subdivide.py` (shapely; DuckDB
   spatial has no `ST_Subdivide`) and sorts the companion the same way.

Tiles:

```
{tiles['command']}
```

Largest tile {tiles['max_tile_bytes']:,} bytes; z0 {tiles['z0_bytes']:,} bytes.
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
        "command": "(skipped)", "zmin": 0, "zmax": 12, "z0_bytes": 0, "max_tile_bytes": 0}
    fx = facts(build)
    fx["branches"] = write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Polygon or MultiPolygon, as BOEM's feature service delivers it with "
                        "`outSR=4326`, passed through `ST_MakeValid`. Stored as the "
                        "Parquet-native GEOMETRY logical type (GeoParquet 2.0). BOEM serves the "
                        "layer in Web Mercator (EPSG:3857) by default; this collection asked for "
                        "geographic coordinates."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, "
                        "ymax), so a 1.x reader can prune row groups on a spatial filter."},
    ]
    sub_cols = [{"name": n, "type": t, "description": d} for n, t, d in SUB_COLUMNS]
    sub_cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Derived. One part of the parent polygon, at most "
                        f"{subdivide.MAX_VERTICES} vertices, in OGC:CRS84. The parts of a parent "
                        "cover it exactly and do not overlap."},
        {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet covering column."},
    ]
    sub_key, sub_asset = mc.data_asset(
        SUB_PARQUET, "Wind lease areas, subdivided GeoParquet (polygons)",
        row_count=fx["n_sub"], key="subdivided",
        description="The same lease areas cut into parts of at most "
                    f"{subdivide.MAX_VERTICES} vertices, with the key columns repeated and a "
                    "`part_index`, so a point-in-polygon join over millions of vessel positions "
                    "reads few bytes per probe. Group by `lease_area_id` to return to one row "
                    "per lease area. Columns: "
                    + ", ".join(f"`{c['name']}`" for c in sub_cols) + ".")
    boem.finish(
        ID, title="Offshore wind lease areas, US Outer Continental Shelf (BOEM)",
        description=description(fx),
        keywords=["offshore wind", "wind leases", "renewable energy", "infrastructure",
                  "Outer Continental Shelf", "BOEM", "United States", "polygons"],
        columns=cols, styles_meta=styles_meta(fx), readme=readme_body(fx, tiles),
        agents=agents_md(fx, tiles), parquet=PARQUET, pmtiles=PMTILES, bbox=fx["bbox"],
        temporal=(f"{fx['dates'][0]:%Y-%m-%d}T00:00:00Z", None), row_count=fx["n"],
        data_title="Wind lease areas, GeoParquet (polygons)",
        pmtiles_title=f"Wind lease areas, PMTiles (layer: {ID})",
        extra_assets={sub_key: sub_asset},
        extra_fields={"maritime:coverage": "United States Outer Continental Shelf",
                      "maritime:subdivided_asset": SUB_PARQUET.name})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
