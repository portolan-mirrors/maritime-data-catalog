#!/usr/bin/env python3
"""Build the `protected-areas/noaa-mpa-inventory` collection end to end.

    python tools/collections/build_noaa-mpa-inventory.py [--refresh] [--skip-tiles]

Pages NOAA's MPA Inventory feature service to GeoJSON in EPSG:4326, cross-checks the row
count against the zipped file geodatabase the MPA Inventory page offers, and writes

  staging/publish/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.{parquet,pmtiles}
  staging/publish/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory-subdivided.parquet
  catalog/protected-areas/noaa-mpa-inventory/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402
import protectedareas as pa  # noqa: E402
from fisheries_subdivide import MAX_VERTICES  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, entry, log as _log, match, publish_dir, step,
    style_doc, write_style_files,
)

ID = "noaa-mpa-inventory"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
SRC = mc.source_dir(ID)

SERVICE = ("https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/"
           "NOAA_MPA_Inventory_2023/FeatureServer")
LAYER = f"{SERVICE}/0"
ITEM = "eb2b36aecb004f14ac29cf0260624291"
ITEM_PAGE = f"https://www.arcgis.com/home/item.html?id={ITEM}"
ITEM_JSON = f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}?f=json"
DOWNLOAD_ITEM = "https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e"
INVENTORY = "https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/"
INPORT = "https://www.fisheries.noaa.gov/inport/item/69506"
METADATA_PDF = ("https://marineprotectedareas.noaa.gov/pdf/helpful-resources/inventory/"
                "mpa_inventory_2014_metadata.pdf")
IUCN_CATEGORIES = ("https://iucn.org/resources/publication/"
                   "guidelines-applying-protected-area-management-categories")
ATTRIBUTION = ("NOAA Marine Protected Areas Center in joint effort with the US Department of the "
               "Interior, NOAA, National Ocean Service, Office of National Marine Sanctuaries")
# 100 polygons a page: the largest single boundary in the layer carries over a million
# vertices, and a 2,000-record page times out before the service finishes writing it.
PAGE_SIZE = 100
# Six decimal places of longitude is about 11 cm at the equator, far below the producer's
# own positional accuracy, and it halves the GeoJSON the service has to serialise.
GEOMETRY_PRECISION = 6

FIELD_DOC = "field descriptions published on the feature service's own layer metadata"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
def fld(name: str) -> str:
    return (f"Source column `{name}`, with surrounding whitespace trimmed and a blank "
            f"value read as null.")


COLUMNS = [
    ("site_id", "string",
     f"{fld('Site_ID')} NOAA's own site identifier, for example `AK25` or `NPS10`: a state or "
     f"agency prefix and a number. Unique across the release (verified at build time) and the "
     f"key to join on. The service's `FID` is a row number in the service and is not published "
     f"here. Field list: [{FIELD_DOC}]({LAYER}?f=json)."),
    ("site_name", "string",
     f"{fld('Site_Name')} The site's name as the managing agency writes it, for example "
     f"'Papahanaumokuakea Marine National Monument'. Unique in this release, but a name is not a "
     f"stable key: use `site_id`."),
    ("designation", "string",
     f"{fld('Design')} The legal designation the site holds, for example 'National Wildlife "
     f"Refuge', 'State Marine Reserve' or 'Aquatic Preserve'. 109 distinct values in this "
     f"release, because every state names its own instruments; the counts are in the README. "
     f"NOAA publishes no closed code list for it."),
    ("gov_level", "string",
     f"{fld('Gov_Level')} Which level of government manages the site: `Federal`, `State`, "
     f"`Territorial`, `Local` or `Partnership` (co-managed). This is the first filter most "
     f"readers want, because a federal site and a state site are created under different law."),
    ("state", "string",
     f"{fld('State')} The two-letter USPS abbreviation of the state or territory the site lies "
     f"in (`FL`, `CA`, `PR`, `GU`, `AS`, `MP`, `VI`, ...). A site in federal waters off a state "
     f"still carries that state's code. Counts per code are in the README."),
    ("sovereign_iso3", "string",
     "Derived. Always `USA`: the inventory covers United States federal, state, territorial, "
     "local and tribal sites only. Present so this collection joins to the AIS flag state and "
     "to the catalog's other collections on one column name, per the catalog's "
     "[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md) "
     "\"Built for the join\"."),
    ("managing_agency", "string",
     f"{fld('Mgmt_Agen')} The agency that manages the site, spelled out. 94 distinct values; "
     f"co-managed sites carry several agencies in one string separated by '; ', so a match on "
     f"`LIKE` rather than `=` returns every site an agency touches."),
    ("management_plan", "string",
     f"{fld('Mgmt_Plan')} What kind of management plan governs the site: `Site-Specific "
     f"Management Plan`, `MPA Programmatic Management Plan`, `No Management Plan`, one of the "
     f"three `Non-MPA Programmatic ... Management Plan` values, or `Community Agreement`. This "
     f"is one of the classification attributes the MPA Center defines; see the "
     f"[inventory page]({INVENTORY}) and the "
     f"[2014 metadata document]({METADATA_PDF})."),
    ("protection_level", "string",
     f"{fld('Prot_Lvl')} The MPA Center's level-of-protection class, and the single most useful "
     f"column here. Six values occur in this release, strictest first: `No Access` (entry "
     f"prohibited), `No Impact` (entry allowed, no extraction or alteration at all), `No Take` "
     f"(no extraction of resources), `Zoned w/No Take Areas` (a multiple-use site containing "
     f"no-take zones), `Zoned Multiple Use` (zoned, none of the zones no-take) and `Uniform "
     f"Multiple Use` (one set of rules across the site, extraction allowed). The service's own "
     f"description of the field is \"Level of protection afforded at the marine protected area "
     f"site\" ([{FIELD_DOC}]({LAYER}?f=json)); the class definitions are in the "
     f"[2014 metadata document]({METADATA_PDF}). Counts are in the README. The level belongs to "
     f"the site, not the water: a `Uniform Multiple Use` site can still forbid fishing under "
     f"another instrument, and `fishing_restrictions` is the column that says so."),
    ("protection_focus", "string",
     f"{fld('Prot_Focus')} Whether the site protects a whole `Ecosystem` or a `Focal Resource` "
     f"(a named species or habitat). Two rows read `Focal` rather than `Focal Resource`; that "
     f"is the producer's own inconsistency and is passed through unchanged."),
    ("primary_conservation_focus", "string",
     f"{fld('Pri_Con_Fo')} The site's main conservation purpose, `Natural Heritage` or "
     f"`Cultural Heritage`. Nearly every site is the former; the counts are in the README."),
    ("conservation_focus", "string",
     f"{fld('Cons_Focus')} The full set of conservation purposes, as a joined string over "
     f"`Natural Heritage`, `Cultural Heritage` and `Sustainable Production`, for example "
     f"'Natural Heritage and Sustainable Production'. Three rows read 'Cultural Herittge', the "
     f"producer's typo, kept as published so the mirror stays faithful."),
    ("fishing_restrictions", "string",
     f"{fld('Fish_Rstr')} What the site does to fishing, over commercial and recreational "
     f"fishing separately: eleven values occur, from `No Site Restrictions` through "
     f"`Commercial Fishing Restricted` and `Commercial and Recreational Fishing Restricted` to "
     f"`Commercial and Recreational Fishing Prohibited`, plus `Restrictions Unknown`. For a "
     f"fishing-vessel behaviour question this is the column to read, not `protection_level`. "
     f"`Restrictions Unknown` means the inventory has not recorded the answer, not that the "
     f"site is unrestricted."),
    ("anchoring_restrictions", "string",
     f"{fld('Anchor')} `Unrestricted`, `Restricted` or `Prohibited`, and null on the sites "
     f"where the inventory records nothing (a single space in the source, over half the rows). "
     f"A null is an unrecorded value, not permission to anchor."),
    ("vessel_restrictions", "string",
     f"{fld('Vessel')} `Unrestricted`, `Restricted` or `Prohibited` for vessel operation, null "
     f"where unrecorded, on the same footing as `anchoring_restrictions`. The nearest thing in "
     f"this collection to a 'can a ship be here at all' flag, and it is unrecorded more often "
     f"than not."),
    ("permanence", "string",
     f"{fld('Permanence')} `Permanent` or `Conditional`: whether the designation is open-ended "
     f"or depends on a condition being met."),
    ("constancy", "string",
     f"{fld('Constancy')} `Year-round` or `Seasonal`. A seasonal site's rules do not apply on "
     f"every date, and this collection carries no dates for the season, so a vessel inside a "
     f"`Seasonal` site is not necessarily inside a restriction. Counts in the README."),
    ("established_year", "int32",
     f"{fld('Estab_Yr')} The calendar year the site was established. The source writes `0` "
     f"where the year is unknown, which this collection reads as null; the count of nulls is in "
     f"the README. The range in this release is reported there too."),
    ("iucn_category", "string",
     f"{fld('IUCNcat')} The [IUCN protected-area management category]({IUCN_CATEGORIES}) "
     f"assigned to the site. Four occur here: `Ia` (strict nature reserve), `IV` "
     f"(habitat/species management area), `V` (protected landscape/seascape) and `VI` "
     f"(protected area with sustainable use of natural resources). No site in this release "
     f"carries `Ib`, `II` or `III`."),
    ("is_iucn_mpa", "boolean",
     f"{fld('IUCN_MPA')} True where the site meets the IUCN definition of a protected area. "
     f"True on every row in this release: the published inventory is the IUCN-MPA subset, "
     f"as the producer's own download item states ("
     f"\"NOTE that this data layer represents IUCN MPAs only\", [item page]({DOWNLOAD_ITEM})). "
     f"The column is kept so the constant is visible rather than implied, and so a later "
     f"release that includes non-IUCN sites does not change the schema."),
    ("inventory_category", "string",
     f"{fld('Category')} The inventory's own category for the record. Constant `IUCN MPA` "
     f"across this release, for the reason given under `is_iucn_mpa`."),
    ("marine_setting", "string",
     f"{fld('Marine')} Whether the site is wholly `Marine`, `Mixed` (marine and terrestrial) or "
     f"`Interface` (a shoreline strip). Seven rows read `MIxed`, the producer's own casing "
     f"error, kept as published. Pair it with `marine_area_percent`, which is the numeric "
     f"version of the same idea and has no such problem."),
    ("source_area_km2", "double",
     f"{fld('AreaKm')} The producer's own total area of the site in square kilometres, marine "
     f"and terrestrial together. Kept beside the derived `area_km2` so a reader can compare the "
     f"two; they differ where the producer measured a different boundary version. The README "
     f"reports how far apart they run."),
    ("source_marine_area_km2", "double",
     f"{fld('AreaMar')} The producer's marine part of `source_area_km2`, in square kilometres. "
     f"`0` where the site has no marine area at all."),
    ("marine_area_percent", "int32",
     f"{fld('MarPercent')} The share of the site that is marine, 0 to 100, as the producer "
     f"calculates it. `0` on the sites the inventory includes for their coastal interface "
     f"rather than for marine area (the count is in the README). Filtering on this isolates "
     f"genuinely marine sites."),
    ("source_no_take_area_km2", "double",
     f"{fld('AreaNT')} The producer's no-take area inside the site, in square kilometres, where "
     f"extraction is prohibited. `0` on the sites with no no-take zone. This is the only column "
     f"that quantifies partial protection inside a zoned site; the geometry of the zone itself "
     f"is not published."),
    ("wdpa_id", "int64",
     f"{fld('WDPA_Cd')} The site's identifier in the "
     f"[World Database on Protected Areas](https://www.protectedplanet.net/en/thematic-areas/wdpa)"
     f", which the inventory records where the site is registered there. The source writes `0` "
     f"for 'no WDPA record', which this collection reads as null. This column lines the "
     f"collection up with WDPA (https://www.protectedplanet.net/) without redistributing any WDPA data."),
    ("protectedseas_id", "string",
     f"{fld('ProSeasID')} The site's identifier in the "
     f"[ProtectedSeas Navigator](https://navigatormap.org/) database, where the inventory "
     f"records one. In this release it equals `site_id` on almost every row; the exceptions and "
     f"the null count are in the README. This column lines the collection up with "
     f"`protected-areas/protectedseas-navigator` when that collection is built."),
    ("info_url", "string",
     f"{fld('URL')} The managing agency's own page for the site, as the inventory records it. "
     f"Not checked for liveness by this builder, and several sites share one URL (an agency "
     f"index page). The null count is in the README."),
    *pa.DERIVED_COLUMNS,
]

RENAME = {
    "Site_ID": "site_id", "Site_Name": "site_name", "Design": "designation",
    "Gov_Level": "gov_level", "State": "state", "Mgmt_Agen": "managing_agency",
    "Mgmt_Plan": "management_plan", "Prot_Lvl": "protection_level",
    "Prot_Focus": "protection_focus", "Pri_Con_Fo": "primary_conservation_focus",
    "Cons_Focus": "conservation_focus", "Fish_Rstr": "fishing_restrictions",
    "Anchor": "anchoring_restrictions", "Vessel": "vessel_restrictions",
    "Permanence": "permanence", "Constancy": "constancy", "Estab_Yr": "established_year",
    "IUCNcat": "iucn_category", "IUCN_MPA": "is_iucn_mpa", "Category": "inventory_category",
    "Marine": "marine_setting", "AreaKm": "source_area_km2",
    "AreaMar": "source_marine_area_km2", "MarPercent": "marine_area_percent",
    "AreaNT": "source_no_take_area_km2", "WDPA_Cd": "wdpa_id", "ProSeasID": "protectedseas_id",
    "URL": "info_url",
}
# Dropped on purpose, and why. FID is the service's row number and is not stable across a
# republish. Longitude/Latitude, VxCount, SHAPE_Leng and the two Shape__ columns are the
# producer's own measures of a geometry this collection republishes, so they are replaced by
# `point_lon`/`point_lat`, `vertex_count`, `perimeter_km` and `area_km2`, all computed here
# from the published geometry and documented as derived.
DROPPED = ["FID", "Longitude", "Latitude", "VxCount", "SHAPE_Leng", "Shape__Area",
           "Shape__Length"]

TEXT = [c for c in RENAME.values()
        if c not in ("established_year", "is_iucn_mpa", "source_area_km2",
                     "source_marine_area_km2", "marine_area_percent",
                     "source_no_take_area_km2", "wdpa_id")]


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------
def fetch() -> dict:
    """Page the feature service to GeoJSON in EPSG:4326, keeping its metadata beside it."""
    files = {
        "service": mc.download(f"{SERVICE}?f=json", SRC / "service.json", force=ARGS.refresh),
        "layer": mc.download(f"{LAYER}?f=json", SRC / "layer0.json", force=ARGS.refresh),
        "item": mc.download(ITEM_JSON, SRC / "agol_item.json", force=ARGS.refresh),
    }
    count = json.loads(mc.download(
        f"{LAYER}/query?where={quote('1=1')}&returnCountOnly=true&f=json",
        SRC / "count.json", force=True).read_text())["count"]
    pages, offset = [], 0
    while True:
        # orderByFields is not optional: ArcGIS leaves resultOffset paging undefined without a
        # stable sort, so pages could repeat or skip rows.
        url = (f"{LAYER}/query?where={quote('1=1')}&outFields=*&outSR=4326&f=geojson"
               f"&geometryPrecision={GEOMETRY_PRECISION}&orderByFields=FID"
               f"&resultOffset={offset}&resultRecordCount={PAGE_SIZE}")
        page = mc.download(url, SRC / "pages" / f"mpa_{offset:05d}.geojson",
                           force=ARGS.refresh, timeout=900)
        got = len(json.loads(page.read_text()).get("features", []))
        pages.append(page)
        offset += got
        if got == 0 or offset >= count:
            break
    log(f"service counts {count} sites; fetched {offset} in {len(pages)} page(s)")
    if offset != count:
        raise SystemExit(f"fetched {offset} features but the service counts {count}")
    files["pages"] = pages
    files["count"] = count
    return files


def gdb_count(force: bool = False) -> int | None:
    """Rows in the zipped file geodatabase the MPA Inventory page offers, for the vintage note.

    The page's zip is the 2023 release; the feature service is the newer one. Comparing the two
    counts is the only public evidence of how far apart they are, so the README states it.
    """
    import zipfile

    t = entry(ID)
    url = next((a["href"] for a in t["source_assets"] if a["key"] == "source-fgdb-2023"), None)
    if not url:
        return None
    try:
        zpath = mc.download(url, SRC / "NOAA_MPAI_2023.zip", force=force, timeout=900)
    except SystemExit:
        log("WARNING: the 2023 file geodatabase did not download; skipping the count comparison")
        return None
    out = zpath.with_suffix(".d")
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(out)
    gdb = next(p for p in out.rglob("*.gdb") if p.is_dir())
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    n = con.execute(f"SELECT count(*) FROM ST_Read('{gdb.as_posix()}', "
                    f"layer = 'NOAA_MPA_Inventory')").fetchone()[0]
    log(f"the 2023 file geodatabase on the MPA Inventory page holds {n} rows")
    return n


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build_parquet(f: dict) -> dict:
    import os

    import geopandas as gpd
    import pandas as pd

    # One page (the Pacific monuments, over a million vertices in a single feature) exceeds
    # GDAL's default 200 MB GeoJSON object-size guard. Lift it rather than page smaller, since
    # PAGE_SIZE is already tuned against the service's own timeout.
    os.environ["OGR_GEOJSON_MAX_OBJ_SIZE"] = "0"
    frames = [gpd.read_file(p) for p in f["pages"]]
    g = pd.concat(frames, ignore_index=True)
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326)
    log(f"read {len(g)} site polygons from {len(frames)} page(s)")
    unexpected = [c for c in g.columns
                  if c != "geometry" and c not in RENAME and c not in DROPPED]
    if unexpected:
        raise SystemExit(f"{ID}: the service returned undocumented columns {unexpected}")
    g = g.drop(columns=[c for c in DROPPED if c in g.columns])
    g = g.rename(columns=RENAME)

    for c in TEXT:
        g[c] = g[c].map(lambda v: v.strip() if isinstance(v, str) else None)
        g[c] = g[c].replace("", None)
    # The source writes 0 for "unknown year" and 0 for "no WDPA record".
    g["established_year"] = (pd.to_numeric(g.established_year, errors="coerce")
                             .replace(0, pd.NA).astype("Int32"))
    g["wdpa_id"] = pd.to_numeric(g.wdpa_id, errors="coerce").replace(0, pd.NA).astype("Int64")
    g["marine_area_percent"] = pd.to_numeric(g.marine_area_percent,
                                             errors="coerce").astype("Int32")
    for c in ("source_area_km2", "source_marine_area_km2", "source_no_take_area_km2"):
        g[c] = pd.to_numeric(g[c], errors="coerce").astype("Float64")
    g["is_iucn_mpa"] = g.is_iucn_mpa.map({1: True, 0: False}).astype("boolean")
    g["sovereign_iso3"] = "USA"

    if g.site_id.duplicated().any():
        dups = sorted(g.site_id[g.site_id.duplicated()].unique())
        raise SystemExit(f"{ID}: site_id is not unique: {dups[:10]}")

    import shapely
    g["geometry"] = [None if x is None else shapely.make_valid(x) for x in g.geometry]
    g, cut = pa.split_antimeridian(g)
    log(f"antimeridian: {cut} polygon(s) spanned more than 180 degrees and were cut")
    # Check per polygon part, not per row: a correctly-split MultiPolygon with one part near
    # +180 and another near -180 (Pacific Remote Islands, Papahanaumokuakea, the Aleutians in
    # Alaska Maritime NWR) still has a wide *row* bbox in the -180..180 frame even though every
    # individual ring is narrow. The guard this collection actually needs is that no single ring
    # still wraps the globe, which is a per-part check.
    def max_part_width(geom):
        # get_parts rather than .geoms: robust to any geometry type, not just Multi*.
        return max((p.bounds[2] - p.bounds[0] for p in shapely.get_parts(geom)), default=0)

    still = sum(1 for x in g.geometry if x is not None and not x.is_empty
                and max_part_width(x) > 180)
    if still:
        raise SystemExit(f"{ID}: {still} polygons still have a part spanning more than 180 "
                         f"degrees")
    bad = sum(1 for x in g.geometry if x is not None and not x.is_valid)
    if bad:
        raise SystemExit(f"{ID}: {bad} invalid geometries after make_valid")

    g = pa.add_derived(g)
    g = g[[n for n, _, _ in COLUMNS] + ["geometry"]]
    out = pa.write_parquet(ID, g, COLUMNS, PARQUET)
    out["cut"] = cut
    eunat.check_columns(PARQUET, [n for n, _, _ in COLUMNS] + ["geometry", "bbox"])
    return out


SUBDIV_KEYS = ["site_id", "site_name", "designation", "gov_level", "state", "sovereign_iso3",
               "managing_agency", "protection_level", "fishing_restrictions", "iucn_category",
               "marine_setting", "marine_area_percent", "established_year", "area_km2"]

TILE_PROPS = ["site_id", "site_name", "designation", "gov_level", "state", "managing_agency",
              "protection_level", "fishing_restrictions", "iucn_category", "marine_setting",
              "marine_area_percent", "established_year", "area_km2"]


def build_tiles(f) -> dict:
    return pa.poly_tiles(
        ID, PARQUET, PMTILES,
        name="US marine protected areas (NOAA MPA Inventory)",
        description=(f"{f['n']} marine protected area polygons in United States federal, state, "
                     f"territorial, local and tribal jurisdiction, with level of protection and "
                     f"fishing restrictions"),
        attribution=ATTRIBUTION, include=TILE_PROPS)


# ---------------------------------------------------------------------------
# Styles: the dark forest end of the protected-areas green family
# ---------------------------------------------------------------------------
# Ordered strictest first, so the ramp reads as "how much is allowed here".
LEVEL_COLORS = [("No Access", "#08301d"), ("No Impact", "#0d4a2e"), ("No Take", "#1f7a4d"),
                ("Zoned w/No Take Areas", "#3f9d6c"), ("Zoned Multiple Use", "#74c49a"),
                ("Uniform Multiple Use", "#b5e3c9")]
FISH_COLORS = [
    ("Commercial and Recreational Fishing Prohibited", "#08301d"),
    ("Commercial Fishing Prohibited and Recreational Fishing Restricted", "#15603a"),
    ("Commercial Fishing Prohibited", "#1f7a4d"),
    ("Commercial and Recreational Fishing Restricted", "#4ea87a"),
    ("Commercial Fishing Restricted", "#7fc9a2"),
    ("Recreational Fishing Restricted", "#a9dcc1"),
    ("No Site Restrictions", "#e4f3ea"),
    ("Restrictions Unknown", "#9aa3a0"),
]
AGENCY_COLORS = [
    ("U.S. Fish and Wildlife Service", "#0d4a2e"),
    ("California Department of Fish and Wildlife", "#1f7a4d"),
    ("Florida Department of Environmental Protection", "#4ea87a"),
    ("National Park Service", "#2e6f3f"),
    ("North Carolina Department of Environment and Natural Resources", "#7fc9a2"),
    ("Florida Fish and Wildlife Conservation Commission", "#a9dcc1"),
    ("Puerto Rico Department of Natural and Environmental Resources", "#5a8f36"),
    ("Oregon Department of Fish and Wildlife", "#8fd9b0"),
    ("NOAA National Marine Sanctuary Program", "#124d63"),
]
DESIGNATION_COLORS = [
    ("National Wildlife Refuge", "#0d4a2e"),
    ("State Park", "#4ea87a"),
    ("State Marine Conservation Area", "#1f7a4d"),
    ("Wildlife Management Area", "#7fc9a2"),
    ("State Marine Reserve", "#08301d"),
    ("Aquatic Preserve", "#a9dcc1"),
    ("Natural Reserve", "#2e6f3f"),
    ("National Estuarine Research Reserve", "#124d63"),
    ("Natural Area Preserve", "#8fd9b0"),
]
AREA_BANDS = [(1, "#d9f0e2"), (10, "#8fd9b0"), (100, "#4ea87a"), (1000, "#1f7a4d"),
              (10000, "#0d4a2e")]


def write_styles() -> None:
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    def branches(column, pairs):
        pa.verify_match_branches(PARQUET, column, [k for k, _ in pairs])
        return pairs

    s = {
        "protection-level.json": doc(
            "US marine protected areas by NOAA level of protection",
            P(ID, match("protection_level", branches("protection_level", LEVEL_COLORS)),
              layer_id="level", opacity=0.8)),
        "fishing-restrictions.json": doc(
            "US marine protected areas by fishing restriction",
            P(ID, match("fishing_restrictions", branches("fishing_restrictions", FISH_COLORS),
                        fallback="#c3b8a8"), layer_id="fishing", opacity=0.8)),
        "managing-agency.json": doc(
            "US marine protected areas by managing agency",
            P(ID, match("managing_agency", branches("managing_agency", AGENCY_COLORS),
                        fallback="#b9b2a4"), layer_id="agency", opacity=0.8)),
        "designation.json": doc(
            "US marine protected areas by legal designation",
            P(ID, match("designation", branches("designation", DESIGNATION_COLORS),
                        fallback="#b9b2a4"), layer_id="designation", opacity=0.8)),
        "area-size.json": doc(
            "US marine protected areas by area",
            P(ID, step("area_km2", "#eef8f2", AREA_BANDS), layer_id="area", opacity=0.8)),
        "monochrome.json": doc(
            "US marine protected areas, single colour",
            P(ID, pa.GREEN_ANCHOR, layer_id="all", opacity=0.7)),
    }
    write_style_files(CDIR, s)


STYLES_META = [
    {"file": "protection-level.json", "default": True, "title": "NOAA level of protection",
     "description": "Colour by `protection_level`, darkest where least is allowed: near-black "
                    "green for No Access, through No Impact and No Take, to pale green for "
                    "Uniform Multiple Use. The headline reading of the inventory, and the one "
                    "legend worth memorising."},
    {"file": "fishing-restrictions.json", "default": False, "title": "Fishing restrictions",
     "description": "Colour by `fishing_restrictions` over the eight populated values: dark "
                    "green where both commercial and recreational fishing are prohibited, pale "
                    "green where the site restricts nothing, grey where the inventory has not "
                    "recorded the answer. Grey is 'unknown', not 'unrestricted'."},
    {"file": "managing-agency.json", "default": False, "title": "Managing agency",
     "description": "The nine agencies that manage the most sites each take a swatch; the other "
                    "85 agencies in the data share the grey 'other' colour, so the legend stays "
                    "readable. A co-managed site lists several agencies in one string and falls "
                    "to grey."},
    {"file": "designation.json", "default": False, "title": "Legal designation",
     "description": "The nine most common values of `designation` (National Wildlife Refuge, "
                    "State Park, State Marine Conservation Area and so on) each take a swatch, "
                    "and the remaining 100 designations share grey. Shows how much of the "
                    "inventory is one federal refuge system plus California's and Florida's "
                    "state networks."},
    {"file": "area-size.json", "default": False, "title": "Area of the site",
     "description": "Stepped green by geodesic area in square kilometres: under 1, 1-10, "
                    "10-100, 100-1,000, 1,000-10,000 and over 10,000. Separates a one-reef "
                    "state reserve from the Pacific monuments, which hold almost all the area."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every site in one forest green: a plain overlay to put under a vessel track "
                    "or a traffic-density raster. No legend, by design."},
]


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------
def facts(sub: dict, gdb_rows: int | None) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = pa.common_facts(PARQUET)
    f["sub"] = sub
    f["gdb_rows"] = gdb_rows
    f["by_level"] = q(f"""SELECT protection_level, count(*), round(sum(area_km2), 1),
                                 round(median(area_km2), 3)
                          FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_gov"] = q(f"""SELECT gov_level, count(*), round(sum(area_km2), 1)
                        FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_fish"] = q(f"""SELECT fishing_restrictions, count(*), round(sum(area_km2), 1)
                         FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["unknown_fish"] = q(f"""SELECT count(*) FROM '{p}'
                              WHERE fishing_restrictions = 'Restrictions Unknown'""")[0][0]
    f["by_iucn"] = q(f"""SELECT iucn_category, count(*), round(sum(area_km2), 1)
                         FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_setting"] = q(f"""SELECT marine_setting, count(*),
                                   count(*) FILTER (WHERE marine_area_percent = 0)
                            FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_state"] = q(f"""SELECT state, count(*), round(sum(area_km2), 1)
                          FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
    f["by_design"] = q(f"""SELECT designation, count(*) FROM '{p}'
                           GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
    f["by_agency"] = q(f"""SELECT managing_agency, count(*) FROM '{p}'
                           GROUP BY 1 ORDER BY 2 DESC LIMIT 10""")
    f["biggest"] = q(f"""SELECT site_name, state, protection_level, round(area_km2, 1),
                                vertex_count
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 8""")
    f["counts"] = q(f"""SELECT count(DISTINCT designation), count(DISTINCT managing_agency),
                               count(DISTINCT state), count(DISTINCT iucn_category)
                        FROM '{p}'""")[0]
    f["nulls"] = q(f"""SELECT count(*) FILTER (WHERE established_year IS NULL),
                              count(*) FILTER (WHERE wdpa_id IS NULL),
                              count(*) FILTER (WHERE protectedseas_id IS NULL),
                              count(*) FILTER (WHERE info_url IS NULL),
                              count(*) FILTER (WHERE anchoring_restrictions IS NULL),
                              count(*) FILTER (WHERE vessel_restrictions IS NULL)
                       FROM '{p}'""")[0]
    f["years"] = q(f"""SELECT min(established_year), max(established_year),
                              count(established_year) FROM '{p}'""")[0]
    f["marine"] = q(f"""SELECT count(*) FILTER (WHERE marine_area_percent = 0),
                               count(*) FILTER (WHERE marine_area_percent = 100),
                               round(sum(source_marine_area_km2), 1),
                               round(sum(source_no_take_area_km2), 1),
                               count(*) FILTER (WHERE source_no_take_area_km2 > 0)
                        FROM '{p}'""")[0]
    f["seasonal"] = q(f"""SELECT count(*) FILTER (WHERE constancy = 'Seasonal'),
                                 count(*) FILTER (WHERE permanence = 'Conditional')
                          FROM '{p}'""")[0]
    f["area_gap"] = q(f"""SELECT round(max(abs(area_km2 - source_area_km2)), 1),
                                 count(*) FILTER (WHERE abs(area_km2 - source_area_km2)
                                                        > 0.05 * source_area_km2)
                          FROM '{p}' WHERE source_area_km2 > 0""")[0]
    f["ps_mismatch"] = q(f"""SELECT count(*) FROM '{p}'
                             WHERE protectedseas_id IS NOT NULL
                               AND protectedseas_id <> site_id""")[0][0]
    f["heavy"] = q(f"""SELECT count(*) FILTER (WHERE vertex_count > 10000),
                              count(*) FILTER (WHERE vertex_count > 100000)
                       FROM '{p}'""")[0]
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} marine protected area polygons in United States waters, from the "
        f"[NOAA Marine Protected Areas Inventory]({INVENTORY}), the MPA Center's catalogue of "
        f"federal, state, territorial, local and tribal place-based conservation sites that meet "
        f"the IUCN definition of a protected area. Each row carries NOAA's own classification: "
        f"the level of protection (`protection_level`, from `No Access` to `Uniform Multiple "
        f"Use`), what the site does to commercial and recreational fishing "
        f"(`fishing_restrictions`), the managing agency, the legal designation, the "
        f"[IUCN category]({IUCN_CATEGORIES}), and how much of the site is marine. The join this "
        f"exists for is \"is this vessel inside a US marine protected area, and what is allowed "
        f"there\": a fishing vessel working inside a `No Take` site is a different event from "
        f"the same track inside a `Uniform Multiple Use` one. Covers US jurisdiction only "
        f"({f['counts'][2]} state and territory codes, {f['counts'][0]} distinct designations); "
        f"{f['marine'][0]} sites have no marine area at all and are in the inventory for "
        f"their coastal interface, so filtering on `marine_area_percent` is needed before "
        f"treating a row as ocean. Geometry is CRS84, cut at the antimeridian, with a "
        f"`{SUBDIV.name}` companion for point-in-polygon joins. "
        f"**Public domain, and not to be used for navigation.** See the "
        f"[agent guide](AGENTS.md) for the join recipes and the quirks. "
        f"[MPA Inventory page]({INVENTORY}) · [InPort metadata record]({INPORT}) · "
        f"[feature service]({ITEM_PAGE}) · [use constraints]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    gdb = (f"The zipped file geodatabase the inventory page still links, the 2023 release, holds "
           f"{f['gdb_rows']:,} rows against this release's {f['n']:,}"
           if f["gdb_rows"] else
           "The zipped 2023 file geodatabase on the inventory page could not be counted on this "
           "build, so no comparison is reported")
    return f"""
{description(f)}

## What a row is

One row per inventory site: one designated marine protected area, with one boundary and one set
of classification attributes. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the
tiles. The sites cover {f['area'][3]:,.1f} km² in total, from {f['area'][0]} km² to
{f['area'][2]:,.1f} km² (median {f['area'][1]} km²), and {f['marine'][2]:,.1f} km² of that is
marine by the producer's own `source_marine_area_km2`. {f['marine'][4]} sites record a no-take
area, {f['marine'][3]:,.1f} km² between them. {f['parts'][1]:,} rows are multi-part polygons, the
largest with {f['parts'][0]} parts.

The whole layer is {f['verts'][3]:,} vertices. {f['heavy'][0]:,} sites carry more than 10,000 and
{f['heavy'][1]:,} more than 100,000; the heaviest single boundary has {f['verts'][0]:,}. That is
why this collection publishes the `{SUBDIV.name}` companion described under Files below: it
cuts the same polygons into {f['sub']['rows']:,} parts of at most {MAX_VERTICES} vertices, so a
point-in-polygon join reads kilobytes instead of megabytes.

NOAA's own description of the inventory: "The NOAA MPA Inventory is a comprehensive catalog that
provides detailed information for existing marine protected areas in the United States. The
inventory provides geospatial boundary information (in polygon format) and classification
attributes that seek to define the conservation objectives, protection level, governance and
related management criteria for all sites in the database." ([download item]({DOWNLOAD_ITEM}))

## What is in the data

The level-of-protection class, which is the column most readers come for:

{pa.table(f['by_level'], ('`protection_level`', 'Sites', 'Total km²', 'Median km²'))}

What each site does to fishing. Read `Restrictions Unknown` as "not recorded", not as
"unrestricted":

{pa.table(f['by_fish'], ('`fishing_restrictions`', 'Sites', 'Total km²'))}

Who manages the sites, and under what law:

{pa.table(f['by_gov'], ('`gov_level`', 'Sites', 'Total km²'))}

{pa.table(f['by_agency'], ('`managing_agency`', 'Sites'))}

{pa.table(f['by_design'], ('`designation`', 'Sites'))}

[IUCN management category]({IUCN_CATEGORIES}), of which four of the seven occur here:

{pa.table(f['by_iucn'], ('`iucn_category`', 'Sites', 'Total km²'))}

How marine the sites are. `marine_setting` is the producer's word for it and
`marine_area_percent` the producer's number:

{pa.table(f['by_setting'], ('`marine_setting`', 'Sites', 'of which 0% marine'))}

Where they are, by the `state` code:

{pa.table(f['by_state'], ('`state`', 'Sites', 'Total km²'))}

The largest sites, which hold almost all of the area and almost all of the vertices:

{pa.table(f['biggest'], ('`site_name`', 'State', 'Protection level', 'km²', 'Vertices'))}

## Quirks and caveats

- Not all of it is ocean. {f['marine'][0]} sites have `marine_area_percent = 0` and
  {f['marine'][1]} are 100% marine. A point-in-polygon join against the whole collection will
  match inland lakes and dry refuge land, so filtering comes first.
- Seasonal and conditional sites. {f['seasonal'][0]} sites are `Seasonal` rather than
  `Year-round` and {f['seasonal'][1]} are `Conditional` rather than `Permanent`. This collection
  carries no dates for the season or the condition, so a vessel inside one of those sites is not
  necessarily inside a restriction.
- Restrictions are often unrecorded. `anchoring_restrictions` is null on
  {f['nulls'][4]} sites and `vessel_restrictions` on {f['nulls'][5]}: the source writes a single
  space, which this collection reads as null. Null means the inventory does not say, not that the
  activity is allowed.
- The producer's area and the derived area differ. `source_area_km2` is NOAA's own figure and
  `area_km2` is measured here from the published boundary. They disagree by up to
  {f['area_gap'][0]:,} km², and {f['area_gap'][1]} sites differ by more than 5%. `area_km2` is the
  figure that matches this file's geometry; `source_area_km2` is NOAA's published figure.
- Producer typos are kept. `marine_setting` reads `MIxed` on seven rows, `conservation_focus`
  reads `Cultural Herittge` on three, and `protection_focus` reads `Focal` rather than
  `Focal Resource` on two. They are passed through as published; a style that matches on those
  columns has to cover both spellings.
- Cross-database identifiers are partial. `wdpa_id` is null on {f['nulls'][1]} sites
  (the source writes 0) and `protectedseas_id` on {f['nulls'][2]}.
  `protectedseas_id` differs from `site_id` on {f['ps_mismatch']} rows.
- `established_year` is null on {f['nulls'][0]} sites (the source writes 0); the recorded years
  run {f['years'][0]} to {f['years'][1]} across {f['years'][2]:,} sites. `info_url` is null on
  {f['nulls'][3]}.
- Overlaps. Sites overlap: a no-take zone can sit inside a larger multiple-use sanctuary and
  both are separate rows. More than one row per vessel position is expected, and the strictest
  `protection_level` should be taken rather than the first.

## Vintage: which release this is

This collection is built from the MPA Center's feature service
([AGOL item]({ITEM_PAGE}), titled "NOAA Marine Protected Areas Inventory 2024"), not from the
2023 zip the inventory page offers, because the service is the newer of the two.
{gdb}. The producer's own download item is published as `NOAA_MPA_Inventory2025.zip`
({DOWNLOAD_ITEM}) and describes the data as "updated 2024", so the vintage of a given site is
best read from the agency's own page in `info_url`. The inventory page gives the cadence as
annual; the [InPort record]({INPORT}) gives it as "As Needed".

`is_iucn_mpa` is true and `inventory_category` is `IUCN MPA` on every row, because the published
layer is the IUCN-MPA subset of the inventory: "NOTE that this data layer represents IUCN MPAs
only" ([download item]({DOWNLOAD_ITEM})). Sites the MPA Center tracks that do not meet the IUCN
definition are not here.

## Accuracy and fitness

The producer's use constraint, verbatim from the [InPort record]({INPORT}): "These data are in
the Public domain. The data are not to be used for navigation." The download item adds: "The MPA
Center shall not be held liable for improper or incorrect use of the data described and/or
contained in this database. These data and related graphics are not legal documents and are not
intended to be used as such. The information contained in these data is dynamic and may change
over time. The data are not better than the original sources from which they were derived."
([item page]({DOWNLOAD_ITEM}))

Boundaries come from each managing agency and so vary in accuracy from a surveyed legal
description to a sketch. The controlling document is always the regulation that creates the
site, not this file. Coordinates were requested from the service at six decimal places (about
11 cm) and are published unchanged apart from the antimeridian cut and `make_valid`.

## Where to fix the data

Errors in a boundary or a classification belong with the producer, not this mirror: the NOAA
Marine Protected Areas Center, [mpainventory@noaa.gov](mailto:mpainventory@noaa.gov), via the
[MPA Inventory page]({INVENTORY}). Errors in the underlying designation belong with the managing
agency named in `managing_agency`.

## Further reading

- [NOAA MPA Inventory]({INVENTORY}): the programme page, with the classification scheme
- [InPort metadata record 69506]({INPORT}): NOAA's own abstract, constraints and lineage
- [MPA Inventory metadata document (PDF)]({METADATA_PDF}): the attribute definitions
- [IUCN protected area categories]({IUCN_CATEGORIES})
- [Feature service item]({ITEM_PAGE}) and [download item]({DOWNLOAD_ITEM})
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/protected-areas.md),
  section "NOAA MPA Inventory (US)"
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    sub = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUBDIV.name}"
    return f"""# Agent guide: US marine protected areas (NOAA MPA Inventory)

Polygons, one per inventory site ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled).
GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
US Government work, public domain; **not for navigation**.

Data: `{url}`
Subdivided companion ({f['sub']['rows']:,} parts, at most {MAX_VERTICES} vertices each): `{sub}`

## Keys

| Column | Use |
|---|---|
| `site_id` | NOAA's site identifier (`AK25`, `NPS10`). Unique over all {f['n']:,} rows: the primary key. |
| `wdpa_id` | WDPA identifier where the site is registered there; null on {f['nulls'][1]:,} rows. Joins to WDPA (https://www.protectedplanet.net/), which this catalog does not mirror (see issue #1). |
| `protectedseas_id` | ProtectedSeas Navigator identifier; null on {f['nulls'][2]:,} rows, equal to `site_id` on all but {f['ps_mismatch']}. |
| `state` | USPS state or territory code, for joining to US state data. |
| `sovereign_iso3` | Always `USA`, for joining to AIS flag state and to this catalog's other collections. |

## Which file to read

The subdivided companion is the one to use for point-in-polygon work. {f['heavy'][0]:,} sites
carry more than 10,000 vertices and the heaviest {f['verts'][0]:,}, so a probe against the
default file reads whole Pacific-monument rings; the companion's parts hold at most
{MAX_VERTICES} vertices and its row groups are 2,048 rows, so a bbox filter skips almost all of
it. The default file is the one to use for one row per site, the full attribute set, or the
exact boundary.

## Quirks a query will hit

- {f['marine'][0]} sites have no marine area (`marine_area_percent = 0`): coastal-interface
  sites whose polygons are largely dry land. Filtering on `marine_area_percent > 0` is needed
  before calling a match "a vessel in an MPA".
- Sites overlap. A no-take zone inside a sanctuary is its own row. A position can return
  several rows; ordering by the strictness of `protection_level` is more reliable than taking
  the first.
- `protection_level` belongs to the site, not the water. `fishing_restrictions` is the column
  for the fishing question, and `Restrictions Unknown` ({f['unknown_fish']} sites) reads as
  "not recorded".
- `anchoring_restrictions` and `vessel_restrictions` are null on {f['nulls'][4]:,} and
  {f['nulls'][5]:,} sites: the source writes a single space there, and null means unrecorded.
- `established_year` and `wdpa_id` are null where the source writes `0`
  ({f['nulls'][0]:,} and {f['nulls'][1]:,} rows).
- {f['seasonal'][0]} sites are `Seasonal` and {f['seasonal'][1]} `Conditional`, with no dates
  published for either.
- Producer typos survive in `marine_setting` (`MIxed`), `conservation_focus`
  (`Cultural Herittge`) and `protection_focus` (`Focal`).
- Null geometry: none. Invalid geometry: none after `shapely.make_valid`.
- Antimeridian: {f['cut']} polygon(s) spanned more than 180 degrees of longitude in the
  service's output and were cut at ±180 by this builder, so a naive bbox filter over the Pacific
  works. The extent still spans the antimeridian, because Wake Island and Guam sit east of it and
  Hawaii west.
- DuckDB measure trap: `ST_Contains`, `ST_Intersects` and the other planar predicates take
  this file's geometry as published, (longitude, latitude). The spheroid measures
  (`ST_Area_Spheroid`, `ST_Perimeter_Spheroid`) read their coordinates as (latitude, longitude)
  and return `nan` wherever |longitude| > 90, which is most of this collection. `area_km2` and
  `perimeter_km` here were computed with `pyproj.Geod` instead and are correct; the trap applies
  to any direct spheroid measurement over this data.

## Recipes (run against this release)

The join this collection exists for: label each vessel position with the protected area it sits
in and what is allowed there. Read the subdivided companion and de-duplicate on `site_id`.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -166.0, 23.7),    -- Papahanaumokuakea, NW Hawaiian Islands
         (338111222, -120.47, 34.02),  -- Channel Islands, California
         (367999888, -81.42, 24.55)    -- Florida Keys
)
SELECT a.mmsi, p.site_id, any_value(p.site_name) AS site_name,
       any_value(p.protection_level) AS protection_level,
       any_value(p.fishing_restrictions) AS fishing_restrictions
FROM ais a
JOIN read_parquet('{sub}') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
GROUP BY a.mmsi, p.site_id
ORDER BY a.mmsi;
```

The same join against the un-subdivided file, which is the one to use for the whole attribute
row of one position:

```sql
LOAD spatial;
SELECT site_id, site_name, designation, gov_level, managing_agency, protection_level,
       fishing_restrictions, iucn_category, marine_area_percent, round(area_km2, 1) AS km2
FROM read_parquet('{url}')
WHERE ST_Contains(geometry, ST_Point(-120.47, 34.02));
```

Where is fishing actually prohibited, and how much ocean does that cover? Marine sites only:

```sql
SELECT fishing_restrictions, count(*) AS sites,
       round(sum(source_marine_area_km2), 1) AS marine_km2
FROM read_parquet('{url}')
WHERE marine_area_percent > 0
GROUP BY 1 ORDER BY marine_km2 DESC;
```

The strictest site at a position, when several overlap:

```sql
LOAD spatial;
WITH rank(protection_level, strictness) AS (
  VALUES ('No Access', 1), ('No Impact', 2), ('No Take', 3),
         ('Zoned w/No Take Areas', 4), ('Zoned Multiple Use', 5), ('Uniform Multiple Use', 6)
)
SELECT p.site_id, p.site_name, p.protection_level
FROM read_parquet('{url}') p JOIN rank r USING (protection_level)
WHERE ST_Contains(p.geometry, ST_Point(-81.42, 24.55))
ORDER BY r.strictness LIMIT 1;
```

Sites that line up with the World Database on Protected Areas, for a reader who holds WDPA under
its own licence:

```sql
SELECT site_id, site_name, wdpa_id, protection_level
FROM read_parquet('{url}')
WHERE wdpa_id IS NOT NULL
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- [Protected Planet](https://www.protectedplanet.net/): the global MPA database. Its terms forbid
  mirroring, so this catalog does not carry it (issue #1). `wdpa_id` here is the join key.
- `protected-areas/protectedseas-navigator`: the global open MPA layer with protection-level and
  fishing-regulation attributes, pending the producer's confirmation. `protectedseas_id` is the
  join key.
- `protected-areas/eea-natura2000-marine`: the European equivalent, marine Natura 2000 sites.
- `maritime-zones/marineregions-eez` and `maritime-zones/marineregions-territorial-sea-12nm`:
  which jurisdiction the site sits in.
- `ports/marinecadastre-anchorage-areas` and
  `maritime-security/marinecadastre-danger-zones-restricted-areas`: the other US regulatory
  polygon layers, where a vessel stop means something different.

## How this file was built

`tools/collections/build_noaa-mpa-inventory.py`:

1. Pages `{LAYER}` with `where=1=1&outFields=*&outSR=4326&f=geojson`,
   `geometryPrecision={GEOMETRY_PRECISION}` and `orderByFields=FID`, {PAGE_SIZE} features a page,
   and fails unless the number fetched equals the service's own `returnCountOnly` answer
   ({f['n']:,}).
2. Trims whitespace, reads a blank string and the source's `0` sentinels as null, renames to
   snake_case, and adds `sovereign_iso3`.
3. `shapely.make_valid`, then cuts any ring spanning more than 180 degrees of longitude at ±180
   ({f['cut']} row(s) in this release).
4. Measures `area_km2` and `perimeter_km` with `pyproj.Geod` on the WGS 84 ellipsoid, and takes a
   representative point for `point_lon`/`point_lat`.
5. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*
6. Cuts the companion with `tools/collections/fisheries_subdivide.py`
   ({f['sub']['parents']:,} polygons to {f['sub']['rows']:,} parts, mean
   {f['sub']['mean_vertices']} vertices, largest {f['sub']['max_vertices']}).

Tiles (`--collapse` keeps the small state reserves visible at low zoom as points, which the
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
    fetched = fetch()
    built = build_parquet(fetched)
    sub = pa.write_subdivided(ID, PARQUET, SUBDIV, SUBDIV_KEYS)
    rows = gdb_count(force=ARGS.refresh)
    f = facts(sub, rows)
    f["cut"] = built["cut"]
    tiles = dict(built)
    tiles.update(build_tiles(f) if not ARGS.skip_tiles or not PMTILES.exists()
                 else {"command": "(skipped)"})
    write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry",
              "description": pa.GEOMETRY_COLUMN_CRS84}, pa.BBOX_COLUMN]
    pa.finish(
        ID, title="Marine protected areas in US waters (NOAA MPA Inventory)",
        description=description(f),
        keywords=["marine protected areas", "MPA", "conservation", "no-take", "IUCN",
                  "United States", "NOAA", "fishing restrictions", "polygons"],
        columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET,
        pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
        temporal=(f"{f['years'][0]}-01-01T00:00:00Z", None), row_count=f["n"],
        data_title="US marine protected areas, GeoParquet (polygons)",
        pmtiles_title=f"US marine protected areas, PMTiles (layer: {ID})",
        extra_assets={"data-subdivided": pa.subdivided_asset(
            SUBDIV, "US marine protected areas, subdivided for point-in-polygon joins", sub)},
        extra_fields={"maritime:subdivided_max_vertices": MAX_VERTICES,
                      "maritime:geometry_precision_decimals": GEOMETRY_PRECISION})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
