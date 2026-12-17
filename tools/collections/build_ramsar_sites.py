#!/usr/bin/env python3
"""Build the `protected-areas/ramsar-sites` collection end to end.

    python3 tools/collections/build_ramsar_sites.py [--refresh] [--skip-tiles]

The Ramsar Sites Information Service (RSIS) serves its boundaries and centroids from a
GeoServer WFS. The Ramsar licence page (read by the maintainer on 2026-12-07) puts RSIS data
under CC BY 4.0, so this collection is an open mirror. See the registry entry for the quoted
terms. Writes

  staging/publish/protected-areas/ramsar-sites/ramsar-sites.{parquet,pmtiles}
  staging/publish/protected-areas/ramsar-sites/ramsar-sites-subdivided.parquet
  staging/publish/protected-areas/ramsar-sites/ramsar-sites-centroids.parquet
  catalog/protected-areas/ramsar-sites/{collection.json,README.md,AGENTS.md,styles/*.json}

Steps: page the boundary WFS layer, dissolve the boundary features to one row per site, flag
each site against the Natural Earth 10m ocean polygon, measure, subdivide, tile, style.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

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

ID = "ramsar-sites"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
CENTROIDS = OUT / f"{ID}-centroids.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
SRC = mc.source_dir(ID)

WFS = "https://rsis.ramsar.org/geoserver/wfs"
BOUNDARIES = "ramsar_sdi:features_published"
CENTROID_LAYER = "ramsar_sdi:features_centroid_published"
BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
# The service cuts a page off mid-feature once it passes about 10 MB (verified 2026-12-09: a
# COUNT=250 page failed to parse), and one site, Lower Wisconsin Riverway, has 3,045 parts. 100
# features a page stays well under that.
BOUNDARY_PAGE = 100
OCEAN_URL = "https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_ocean.zip"
OCEAN_PAGE = "https://www.naturalearthdata.com/downloads/10m-physical-vectors/"
LICENCE = "https://www.ramsar.org/licence-information"
RSIS = "https://rsis.ramsar.org/ris-search/"
CONVENTION = "https://www.ramsar.org/"
# About 1 km at the equator. A site within this distance of the ocean polygon counts as coastal.
COAST_BUFFER_DEG = 0.01
ATTRIBUTION = ("Ramsar Convention Secretariat, Ramsar Sites Information Service (RSIS), "
               "CC BY 4.0.")


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
COLUMNS = [
    ("ramsar_id", "int32",
     f"Source column `ramsarid`. The Ramsar site number, the id the Convention uses for the "
     f"site in the [Ramsar Sites Information Service]({RSIS}) and in the Ramsar Sites List. "
     f"Unique over all rows (checked at build time) and the primary key of this collection."),
    ("name", "string",
     "Source column `officialname`. The site's official name as the RSIS records it, in the "
     "language and script the RSIS holds, whitespace trimmed. Not unique: use `ramsar_id` as "
     "the key."),
    ("iso3", "string",
     "Source column `iso3`. ISO 3166-1 alpha-3 code of the country the site is listed under, "
     "as the RSIS spells it. Joins to the other country columns in this catalog."),
    ("country", "string", "Source column `country_en`. The country's name in English."),
    ("source_area_ha", "double",
     "Source column `area_off`. The site's official area as the RSIS records it. The RSIS "
     "layer does not state a unit. The measured `area_km2` agrees with `source_area_ha / 100` "
     "for most sites (the median ratio is in the README), so the unit is read here as "
     "hectares. Kept beside the measured area so a reader can compare them."),
    ("boundary_features", "int32",
     "Derived. The number of RSIS boundary features dissolved into this row. A site that the "
     "RSIS publishes as several features has one row here: see the README, \"Dissolved to one "
     "row per site\"."),
    ("setting", "string",
     "Derived. `coastal or marine` where `is_coastal_marine` is true, otherwise `inland`. The "
     "same flag as a string, so a map style can colour it with a legend."),
    ("is_coastal_marine", "boolean",
     f"Derived. True where the site's boundary lies within about 1 km ({COAST_BUFFER_DEG} "
     f"degrees) of, or overlaps, the Natural Earth 10m ocean polygon "
     f"([source]({OCEAN_PAGE}), public domain). Computed by "
     f"`shapely.intersects(ocean, site.buffer({COAST_BUFFER_DEG}))`. Not the producer's flag: "
     f"the RSIS has none. Natural Earth's coastline is generalised for 1:10m maps, so a small "
     f"island, a narrow estuary or a lagoon may fall either side of the line. Read the "
     f"README, \"The coastal and marine flag\"."),
    ("marine_area_percent", "double",
     "Derived. The share of the site's area, 0 to 100, that lies on the Natural Earth 10m "
     "ocean polygon, from a geodesic area of the intersection divided by `area_km2`. Zero for "
     "a site that touches the coast without overlapping the ocean polygon, and for every "
     "inland site. An estimate bounded by the coastline's generalisation."),
    *pa.DERIVED_COLUMNS,
]

CENTROID_COLUMNS = [
    ("ramsar_id", "int32", "Source column `ramsarid`. The Ramsar site number. Unique."),
    ("name", "string", "Source column `officialname`."),
    ("iso3", "string", "Source column `iso3`."),
    ("country", "string", "Source column `country_en`."),
    ("source_area_ha", "double", "Source column `area_off`. See the main file."),
    ("has_boundary", "boolean",
     "Derived. True where the boundary layer holds at least one feature with geometry for this "
     "`ramsar_id`, so the site is also a row in the polygon file."),
]


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------
def wfs_pages(typename: str, sortby: str, count: int) -> list[Path]:
    hits_f = SRC / f"{typename.replace(':', '_')}_hits.xml"
    mc.download(f"{WFS}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={typename}"
                f"&RESULTTYPE=hits", hits_f, force=ARGS.refresh)
    import re
    hits = int(re.search(r'numberMatched="(\d+)"', hits_f.read_text()).group(1))
    files = []
    for i, start in enumerate(range(0, hits, count)):
        f = SRC / f"{typename.replace(':', '_')}_{i:03d}.json"
        if ARGS.refresh:
            f.unlink(missing_ok=True)
        for _ in range(4):
            if not f.exists():
                subprocess.run(
                    ["curl", "-sSfL", "-m", "300", "-A", BROWSER_UA, "-o", str(f),
                     f"{WFS}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={typename}"
                     f"&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&SORTBY={sortby}"
                     f"&COUNT={count}&STARTINDEX={start}"], check=False)
            try:
                json.loads(f.read_text())
                break
            except (ValueError, OSError):
                f.unlink(missing_ok=True)
        else:
            raise SystemExit(f"{ID}: page {i} of {typename} would not download as valid JSON")
        files.append(f)
    return files, hits


def read_features(files) -> list[dict]:
    out = []
    for f in files:
        out += json.loads(f.read_text())["features"]
    return out


def ocean():
    import geopandas as gpd
    import shapely
    z = mc.download(OCEAN_URL, SRC / "ne_10m_ocean.zip", force=ARGS.refresh)
    d = SRC / "ne_ocean"
    d.mkdir(exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if "/" in n or ".." in n:
                raise SystemExit(f"unexpected path in zip: {n}")
            zf.extract(n, d)
    geom = gpd.read_file(d / "ne_10m_ocean.shp").geometry.iloc[0]
    geom = shapely.make_valid(geom)
    shapely.prepare(geom)
    return geom


def polygonal(geom):
    import shapely
    from shapely.geometry import MultiPolygon
    polys = []
    for p in shapely.get_parts(geom):
        if p.geom_type == "Polygon" and not p.is_empty:
            polys.append(p)
        elif p.geom_type == "MultiPolygon":
            polys.extend(p.geoms)
    return MultiPolygon(polys)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build_parquet() -> dict:
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    import shapely
    from pyproj import Geod

    files, hits = wfs_pages(BOUNDARIES, "v_idris", BOUNDARY_PAGE)
    feats = read_features(files)
    if len(feats) != hits:
        raise SystemExit(f"{ID}: fetched {len(feats)} boundary features, service says {hits}")
    cfiles, chits = wfs_pages(CENTROID_LAYER, "v_idris", 1000)
    cfeats = read_features(cfiles)
    if len(cfeats) != chits:
        raise SystemExit(f"{ID}: fetched {len(cfeats)} centroids, service says {chits}")
    log(f"read {len(feats):,} boundary features and {len(cfeats):,} centroids")

    rows = []
    for ft in feats:
        p = ft["properties"]
        g = ft.get("geometry")
        rows.append({
            "ramsar_id": p["ramsarid"], "name": p["officialname"], "iso3": p["iso3"],
            "country": p["country_en"], "source_area_ha": p["area_off"],
            "geometry": None if g is None else shapely.from_geojson(json.dumps(g))})
    df = pd.DataFrame(rows)
    # One name, country and area per site (checked): the features differ only in geometry.
    attrs = df.groupby("ramsar_id").agg(
        name=("name", "first"), iso3=("iso3", "first"), country=("country", "first"),
        source_area_ha=("source_area_ha", "first"), boundary_features=("name", "size"),
        n_name=("name", "nunique"), n_iso=("iso3", "nunique"), n_area=("source_area_ha", "nunique"))
    if (attrs[["n_name", "n_iso", "n_area"]] > 1).any().any():
        raise SystemExit(f"{ID}: a site's features disagree on name, country or area")
    attrs = attrs.drop(columns=["n_name", "n_iso", "n_area"])
    null_geom = int(df.geometry.isna().sum())
    valid = df[df.geometry.notna()]
    geoms = {}
    for rid, grp in valid.groupby("ramsar_id"):
        parts = [shapely.make_valid(g) for g in grp.geometry]
        geoms[rid] = polygonal(shapely.union_all(parts))
    missing = sorted(set(attrs.index) - set(geoms))
    if missing:
        raise SystemExit(f"{ID}: sites with no geometry at all: {missing}")
    g = attrs.reset_index()
    g["geometry"] = [geoms[r] for r in g.ramsar_id]
    log(f"dissolved {len(df):,} features ({null_geom} with null geometry) to {len(g):,} sites")

    for c in ("name", "iso3", "country"):
        g[c] = g[c].map(lambda v: v.strip() if isinstance(v, str) else None)
    if g.ramsar_id.duplicated().any():
        raise SystemExit(f"{ID}: ramsar_id is not unique")
    g["ramsar_id"] = g.ramsar_id.astype("int32")
    g["boundary_features"] = g.boundary_features.astype("int32")
    g["source_area_ha"] = g.source_area_ha.astype("Float64")

    # Coastal and marine flag: Natural Earth 10m ocean polygon.
    oc = ocean()
    geod = Geod(ellps="WGS84")
    buf = np.array([x.buffer(COAST_BUFFER_DEG) for x in g.geometry])
    near = shapely.intersects(oc, buf)
    over = shapely.intersects(oc, np.array(list(g.geometry)))
    share = []
    for geom, hit in zip(g.geometry, over):
        if not hit:
            share.append(0.0)
            continue
        xmin, ymin, xmax, ymax = geom.bounds
        x = shapely.intersection(geom, shapely.clip_by_rect(oc, xmin, ymin, xmax, ymax))
        a_all = abs(geod.geometry_area_perimeter(geom)[0])
        share.append(round(min(100.0, 100 * abs(geod.geometry_area_perimeter(x)[0]) / a_all), 3)
                     if a_all else 0.0)
    g["is_coastal_marine"] = pd.array(near, dtype="boolean")
    g["setting"] = np.where(near, "coastal or marine", "inland")
    g["marine_area_percent"] = pd.array(share, dtype="Float64")
    log(f"coastal or marine: {int(near.sum())} of {len(g)} sites; "
        f"{int((np.array(share) > 0).sum())} overlap the ocean polygon")

    g, cut = pa.split_antimeridian(g)
    log(f"antimeridian: {cut} site(s) cut")
    bad = sum(1 for x in g.geometry if not x.is_valid)
    if bad:
        raise SystemExit(f"{ID}: {bad} invalid geometries")
    g = pa.add_derived(g)
    g = gpd.GeoDataFrame(g[[n for n, _, _ in COLUMNS] + ["geometry"]], geometry="geometry",
                         crs=4326)
    out = pa.write_parquet(ID, g, COLUMNS, PARQUET)
    out["cut"] = cut
    out["null_geom_features"] = null_geom
    out["features"] = len(df)
    eunat.check_columns(PARQUET, [n for n, _, _ in COLUMNS] + ["geometry", "bbox"])

    # Centroid companion: every site in the RSIS, including those without a boundary.
    import pyarrow as pyarrow
    import pyarrow.parquet as pq
    have = set(g.ramsar_id)
    crow = []
    for ft in cfeats:
        p = ft["properties"]
        crow.append((p["ramsarid"], (p["officialname"] or "").strip() or None, p["iso3"],
                     p["country_en"], p["area_off"], p["ramsarid"] in have,
                     shapely.from_geojson(json.dumps(ft["geometry"]))))
    crow.sort()
    if len({r[0] for r in crow}) != len(crow):
        raise SystemExit(f"{ID}: centroid ramsar_id is not unique")
    if not have <= {r[0] for r in crow}:
        raise SystemExit(f"{ID}: a polygon site has no centroid")
    data = {
        "ramsar_id": pyarrow.array([r[0] for r in crow], pyarrow.int32()),
        "name": [r[1] for r in crow], "iso3": [r[2] for r in crow],
        "country": [r[3] for r in crow],
        "source_area_ha": pyarrow.array([r[4] for r in crow], pyarrow.float64()),
        "has_boundary": [r[5] for r in crow],
        "geometry": [shapely.to_wkb(r[6], output_dimension=2) for r in crow]}
    tmp = mc.tmp_dir(ID) / "centroids-unsorted.parquet"
    pq.write_table(pyarrow.table(data), tmp, compression="zstd")
    out["gpio_centroids"] = mc.gpio_sort(tmp, CENTROIDS)
    tmp.unlink()
    out["centroids"] = len(crow)
    return out


SUBDIV_KEYS = ["ramsar_id", "name", "iso3", "country", "setting", "is_coastal_marine",
               "marine_area_percent", "area_km2"]
TILE_PROPS = ["ramsar_id", "name", "iso3", "country", "setting", "is_coastal_marine",
              "marine_area_percent", "source_area_ha", "area_km2"]


def build_tiles(f) -> dict:
    return pa.poly_tiles(
        ID, PARQUET, PMTILES, name="Ramsar Wetlands of International Importance",
        description=(f"{f['n']:,} Ramsar sites with a published boundary, from the Ramsar Sites "
                     f"Information Service"),
        attribution=ATTRIBUTION, include=TILE_PROPS)


# ---------------------------------------------------------------------------
# Styles: teal, the wetland end of the protected-areas family
# ---------------------------------------------------------------------------
# natura2000 is emerald and noaa-mpa forest green, so wetlands take blue-teal.
SETTING_COLORS = [("coastal or marine", "#0b7a8f"), ("inland", "#8fbf7a")]
COUNTRY_TOP = 10
MARINE_BANDS = [(1, "#d4edf1"), (10, "#9dd3de"), (50, "#4fb0c4"), (90, "#1b7f96"),
                (100, "#0b4f63")]
AREA_BANDS = [(1, "#eef7ec"), (10, "#c4e2b8"), (100, "#8fc98a"), (1000, "#4f9f6a"),
              (10000, "#1f6b49")]
COUNTRY_PALETTE = ["#0b4f63", "#1b7f96", "#4fb0c4", "#8fbf7a", "#4f9f6a", "#1f6b49",
                   "#7fb3a0", "#2c8c8c", "#a8d6c0", "#5d8f7b"]


def write_styles() -> None:
    import duckdb
    P = eunat.poly_layers
    top = [r[0] for r in duckdb.connect().execute(
        f"SELECT iso3 FROM '{PARQUET.as_posix()}' GROUP BY 1 ORDER BY count(*) DESC, 1 "
        f"LIMIT {COUNTRY_TOP}").fetchall()]
    country_pairs = list(zip(top, COUNTRY_PALETTE))

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    def branches(column, pairs):
        pa.verify_match_branches(PARQUET, column, [k for k, _ in pairs])
        return pairs

    s = {
        "coastal-or-inland.json": doc(
            "Ramsar sites, coastal or marine versus inland",
            P(ID, match("setting", branches("setting", SETTING_COLORS)),
              layer_id="setting", opacity=0.8)),
        "marine-share.json": doc(
            "Ramsar sites by how much of the site is on the ocean polygon",
            P(ID, step("marine_area_percent", "#f1ece0", MARINE_BANDS),
              layer_id="marine", opacity=0.8)),
        "country.json": doc(
            "Ramsar sites by country",
            P(ID, match("iso3", branches("iso3", country_pairs), fallback="#b3b9ab"),
              layer_id="country", opacity=0.8)),
        "area-size.json": doc(
            "Ramsar sites by area",
            P(ID, step("area_km2", "#f7fbf2", AREA_BANDS), layer_id="area", opacity=0.8)),
        "monochrome.json": doc(
            "Ramsar sites, single colour",
            P(ID, "#1b7f96", layer_id="all", opacity=0.7)),
    }
    write_style_files(CDIR, s)
    return top


STYLES_META = [
    {"file": "coastal-or-inland.json", "default": True,
     "title": "Coastal or marine versus inland",
     "description": "Teal for sites within about 1 km of the Natural Earth 10m ocean "
                    "polygon or overlapping it (`is_coastal_marine`), light green for inland "
                    "sites. Most sites are inland, so this is the style that shows which "
                    "ones matter to a vessel."},
    {"file": "marine-share.json", "default": False, "title": "Share of the site on the ocean",
     "description": "Stepped blue by `marine_area_percent`: 0 (inland, or touching the coast "
                    "without overlapping the ocean polygon), then 1-9%, 10-49%, 50-89%, 90-99% "
                    "and 100%. The darkest sites are open water."},
    {"file": "country.json", "default": False, "title": "Country",
     "description": "The ten countries with the most sites with a boundary take a colour each "
                    "and the rest share grey."},
    {"file": "area-size.json", "default": False, "title": "Area of the site",
     "description": "Stepped green by geodesic area in square kilometres: under 1, 1-10, "
                    "10-100, 100-1,000, 1,000-10,000 and over 10,000."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every site in one teal, as a plain overlay. No legend, by design."},
]


# ---------------------------------------------------------------------------
# Facts and docs
# ---------------------------------------------------------------------------
def facts(sub: dict, built: dict) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = pa.common_facts(PARQUET)
    f["sub"] = sub
    f["built"] = built
    f["centroids"] = q(f"SELECT count(*), count(*) FILTER (WHERE has_boundary) "
                       f"FROM '{CENTROIDS.as_posix()}'")[0]
    f["setting"] = q(f"""SELECT setting, count(*), round(sum(area_km2), 1),
                                round(median(area_km2), 2)
                         FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["marine"] = q(f"""SELECT count(*) FILTER (WHERE marine_area_percent > 0),
                               count(*) FILTER (WHERE marine_area_percent >= 50),
                               count(*) FILTER (WHERE marine_area_percent = 100),
                               count(*) FILTER (WHERE is_coastal_marine
                                                  AND marine_area_percent = 0)
                        FROM '{p}'""")[0]
    f["by_country"] = q(f"""SELECT iso3, any_value(country), count(*),
                                   count(*) FILTER (WHERE is_coastal_marine),
                                   round(sum(area_km2), 0)
                            FROM '{p}' GROUP BY 1 ORDER BY 3 DESC, 1 LIMIT 12""")
    f["coastal_countries"] = q(f"""SELECT iso3, any_value(country), count(*) FROM '{p}'
                                   WHERE is_coastal_marine GROUP BY 1 ORDER BY 3 DESC, 1
                                   LIMIT 10""")
    f["countries"] = q(f"SELECT count(DISTINCT iso3) FROM '{p}'")[0][0]
    f["merged"] = q(f"""SELECT count(*) FILTER (WHERE boundary_features > 1),
                               max(boundary_features),
                               arg_max(name, boundary_features)
                        FROM '{p}'""")[0]
    f["ratio"] = q(f"""SELECT round(median(area_km2 / (source_area_ha / 100)), 3),
                              count(*) FILTER (WHERE abs(area_km2 / (source_area_ha / 100) - 1)
                                                     <= 0.05),
                              count(*) FILTER (WHERE source_area_ha > 0),
                              count(*) FILTER (WHERE area_km2 > 2 * source_area_ha / 100),
                              count(*) FILTER (WHERE area_km2 < 0.5 * source_area_ha / 100)
                       FROM '{p}' WHERE source_area_ha > 0""")[0]
    f["biggest"] = q(f"""SELECT name, iso3, round(area_km2, 0), setting
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 6""")
    f["heavy"] = q(f"""SELECT count(*) FILTER (WHERE vertex_count > 10000),
                              count(*) FILTER (WHERE vertex_count > 100000)
                       FROM '{p}'""")[0]
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} [Ramsar Wetlands of International Importance]({CONVENTION}) with a "
        f"published boundary, from the Ramsar Convention Secretariat's "
        f"[Ramsar Sites Information Service]({RSIS}), across {f['countries']} countries. The "
        f"RSIS lists {f['centroids'][0]:,} sites, so {f['centroids'][0] - f['centroids'][1]:,} "
        f"have a centroid and no boundary: they are in the companion centroids file. Each row "
        f"carries the Ramsar site number (`ramsar_id`), the site's official name and country, "
        f"and two flags this catalog derives against the Natural Earth ocean polygon: "
        f"`is_coastal_marine` and `marine_area_percent`. The join this exists for is \"is this "
        f"vessel inside a Ramsar wetland\". Most sites are inland: {f['setting'][0][1]:,} of "
        f"{f['n']:,} are {f['setting'][0][0]}, so filter on `is_coastal_marine` before "
        f"treating a match as an at-sea event. A Ramsar listing is a recognition and carries "
        f"no vessel rules of its own. Geometry is CRS84, with a `{SUBDIV.name}` companion for "
        f"point-in-polygon joins. See the [agent guide](AGENTS.md) for recipes and quirks. "
        f"[RSIS]({RSIS}) · [licence]({t['license_url']})."
    )


def readme_body(f, tiles, top) -> str:
    b = f["built"]
    return f"""
{description(f)}

## What a row is

One row per Ramsar site that has a boundary in the RSIS: one `ramsar_id`, one dissolved
boundary. {f['n']:,} rows, {f['geom']:,} with geometry, all in the tiles. They cover
{f['area'][3]:,.1f} km² in total, from {f['area'][0]} km² to {f['area'][2]:,.1f} km² (median
{f['area'][1]} km²). {f['parts'][1]:,} rows are multi-part polygons, the largest with
{f['parts'][0]:,} parts. The whole layer is {f['verts'][3]:,} vertices and
{f['heavy'][0]:,} sites carry more than 10,000, so use the `{SUBDIV.name}` companion for
point-in-polygon work. It cuts the same polygons into {f['sub']['rows']:,} parts of at most
{MAX_VERTICES} vertices.

## Dissolved to one row per site

The RSIS boundary layer (`{BOUNDARIES}`) has {b['features']:,} features for {f['n']:,}
sites. A site can be many features: {f['merged'][0]:,} sites here are made of more than one,
and {f['merged'][2]} has {f['merged'][1]:,}. The features of one site share a name, country
and area (checked at build time) and differ only in geometry.

**This collection dissolves them to one row per site.** The reason is the join. A vessel
position in a site should return one `ramsar_id` and one row, and a count of rows should count
sites. The cost is that the original feature boundaries are not kept, and `boundary_features`
records how many were merged. The source layer stays available through the WFS link in
`collection.json`. {b['null_geom_features']} features have null geometry in the source and
contribute nothing.

## Sites with no boundary

The RSIS centroid layer (`{CENTROID_LAYER}`) holds {f['centroids'][0]:,} points, one per site,
matching the {f['centroids'][0]:,} sites the RSIS search page reports. Only
{f['centroids'][1]:,} of them have a boundary. `{CENTROIDS.name}` carries all
{f['centroids'][0]:,} points with `has_boundary`, so a reader can find the
{f['centroids'][0] - f['centroids'][1]:,} sites the polygon file cannot show. A point join
against the centroids tells you a vessel is near a site, not inside it.

## The coastal and marine flag

Most Ramsar sites are inland wetlands, and the RSIS has no marine flag. This catalog derives
one, so a reader can keep every site and still ask the marine question. The method is
reproducible from `tools/collections/build_ramsar_sites.py`:

1. Take the [Natural Earth 10m ocean polygon]({OCEAN_PAGE}) (public domain).
2. `is_coastal_marine` is true when the site's dissolved boundary, buffered by
   {COAST_BUFFER_DEG} degrees (about 1 km), intersects the ocean polygon.
3. `marine_area_percent` is the geodesic area of the site's intersection with the ocean
   polygon, divided by the site's geodesic area.

Counts are in the table below. {f['marine'][0]:,} sites overlap the ocean polygon, {f['marine'][1]:,} do so for at least half their area and
{f['marine'][2]:,} lie wholly on it. {f['marine'][3]:,} flagged sites touch the coast
without overlapping the polygon.

{pa.table(f['setting'], ('`setting`', 'Sites', 'Total km²', 'Median km²'))}

Natural Earth's coastline is generalised for maps at 1:10 million. A small island, a narrow
estuary, a lagoon or a tidal flat can fall either side of it, so the flag is a screen and not
a survey. A site the flag marks inland can still border tidal water. A coastal site's polygon
includes its land.

Flagged sites by country (top ten):

{pa.table(f['coastal_countries'], ('`iso3`', 'Country', 'Coastal sites'))}

## What is in the data

By country, the twelve with most sites with a boundary:

{pa.table(f['by_country'], ('`iso3`', 'Country', 'Sites', 'Coastal or marine', 'Total km²'))}

The largest sites:

{pa.table(f['biggest'], ('`name`', '`iso3`', 'km²', '`setting`'))}

## Quirks and caveats

- The official area and the measured area differ. `source_area_ha / 100` is the RSIS's
  figure in km² (the unit is read as hectares, since the median ratio of `area_km2` to it is
  {f['ratio'][0]}). {f['ratio'][1]:,} of {f['ratio'][2]:,} sites agree within 5%.
  {f['ratio'][3]:,} sites measure more than twice the official area and {f['ratio'][4]:,}
  less than half. Reported areas are often from an earlier or a coarser boundary.
- A Ramsar listing is a recognition under the Convention on Wetlands. It is not a rule: this
  dataset says nothing about what a vessel may do inside a site.
- Sites overlap other protected areas. Many coastal Ramsar sites are also in a Natura 2000
  site or an MPA, so a position can match several collections.
- `name` is as the RSIS holds it, in its language and script, and is not unique.
- The producer's `v_idris` column is not published. It is constant per site, equals no other
  documented id, and the layer does not define it. Use `ramsar_id`.
- Null geometry: none in this file. No site spans more than 180 degrees of longitude
  ({b['cut']} cut).
- RIS photographs are CC BY-NC 4.0 and are not mirrored, nor is any other RIS content beyond
  the boundary and centroid layers.

## Where to fix the data

A wrong boundary or attribute belongs with the Ramsar Secretariat: itadmin@ramsar.org. The
Secretariat also asks to receive a link to, or a copy of, any product that uses its content
as a source. The Secretariat does not endorse this mirror.

## Further reading

- [Ramsar Sites Information Service]({RSIS})
- [Ramsar licence information]({LICENCE})
- [Natural Earth ocean polygon]({OCEAN_PAGE}): the layer the flag is computed against
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/other-candidates.md),
  section "Ramsar Sites Information Service"
"""


def agents_md(f, tiles, top) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    sub = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUBDIV.name}"
    cen = f"{PUBLIC_BASE}/{coll_path(ID)}/{CENTROIDS.name}"
    return f"""# Agent guide: Ramsar sites

Polygons, one per Ramsar site with a boundary ({f['n']:,} rows). GeoParquet 2.0, WKB
MultiPolygon in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. CC BY 4.0: credit
the Ramsar Convention Secretariat's RSIS, and the Secretariat asks for a link to any product
that uses it (itadmin@ramsar.org).

Data: `{url}`
Subdivided companion ({f['sub']['rows']:,} parts, at most {MAX_VERTICES} vertices): `{sub}`
Centroids, all {f['centroids'][0]:,} sites (points): `{cen}`

## Keys

| Column | Use |
|---|---|
| `ramsar_id` | Ramsar site number. Unique: the primary key, and the id the Convention uses. Same in all three files. |
| `name`, `iso3`, `country` | As the RSIS records them. `name` is not unique. |
| `is_coastal_marine` | Derived flag: within about 1 km of the Natural Earth 10m ocean polygon. |
| `marine_area_percent` | Derived share of the site on that ocean polygon, 0 to 100. |

## Choice made: one row per site

The RSIS boundary layer has {f['built']['features']:,} features for {f['n']:,} sites. This file dissolves them to
one row per `ramsar_id` and `boundary_features` counts the pieces. A join returns one row per
site. The original features are not kept.

## Which file to read

Use the subdivided companion for point-in-polygon work: {f['heavy'][0]:,} sites carry more than
10,000 vertices. A point can match several parts of one site, so group on `ramsar_id`. Use the
default file for one row per site or the exact boundary. Use the centroids for the
{f['centroids'][0] - f['centroids'][1]:,} sites that have no boundary.

## Quirks a query will hit

- Most sites are inland. Filter `WHERE is_coastal_marine` before reading a match as an
  at-sea event. The flag is a screen against a 1:10m coastline, so it errs near small islands
  and lagoons.
- {f['centroids'][0] - f['centroids'][1]:,} of {f['centroids'][0]:,} sites have no polygon.
  A vessel can be inside one of them and match nothing here.
- A coastal site's polygon includes its land. A position on a beach can match.
- A Ramsar listing implies no fishing or transit rule.
- `source_area_ha` is the official area (read as hectares) and often disagrees with the
  measured `area_km2`.
- DuckDB spatial trap: planar predicates (`ST_Contains`, `ST_Intersects`) take this file's
  geometry as published, (longitude, latitude). `ST_Distance_Sphere` and the spheroid measures
  read (latitude, longitude), so wrap geometries in `ST_FlipCoordinates(...)` first.

## Recipes (run against this release)

Which coastal Ramsar site is this vessel in?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES {SAMPLE_VALUES}
)
SELECT a.mmsi, p.ramsar_id, any_value(p.name) AS site, any_value(p.country) AS country,
       any_value(p.setting) AS setting, any_value(p.marine_area_percent) AS pct_marine
FROM ais a
JOIN read_parquet('{sub}') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
WHERE p.is_coastal_marine
GROUP BY a.mmsi, p.ramsar_id
ORDER BY a.mmsi, p.ramsar_id;
```

The same question against the default file, for the full row:

```sql
LOAD spatial;
SELECT ramsar_id, name, country, setting, boundary_features, round(area_km2, 1) AS km2
FROM read_parquet('{url}')
WHERE ST_Contains(geometry, ST_Point({SAMPLE_PTS[0][0]}, {SAMPLE_PTS[0][1]}))
ORDER BY area_km2;
```

Distance from a vessel to the nearest site centroid, for the sites with no polygon:

```sql
LOAD spatial;
SELECT ramsar_id, name, iso3,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry),
                                ST_FlipCoordinates(ST_Point({SAMPLE_PTS[0][0]}, {SAMPLE_PTS[0][1]}))) / 1000, 1) AS km
FROM read_parquet('{cen}')
WHERE NOT has_boundary
ORDER BY km LIMIT 5;
```

Coastal sites per country:

```sql
SELECT iso3, any_value(country) AS country, count(*) AS coastal_sites,
       round(sum(area_km2), 0) AS km2
FROM read_parquet('{url}')
WHERE is_coastal_marine
GROUP BY 1 ORDER BY coastal_sites DESC LIMIT 10;
```

## Related collections in this catalog

- `protected-areas/eea-natura2000-marine`: Natura 2000 marine and coastal sites (Europe).
  Many European Ramsar sites sit inside one.
- `protected-areas/noaa-mpa-inventory`: US MPAs, with protection level and fishing rules.
- `protected-areas/protectedseas-navigator`: global MPAs with regulation attributes.
- `maritime-zones/marineregions-eez`: whose waters the site sits in.

## How this file was built

`tools/collections/build_ramsar_sites.py`:

1. Pages `{BOUNDARIES}` and `{CENTROID_LAYER}` from the RSIS WFS 2.0.0
   (`outputFormat=application/json`, `SRSNAME=EPSG:4326`, a browser User-Agent), {BOUNDARY_PAGE}
   boundary features a page, and fails unless the count equals the service's `numberMatched`.
2. Dissolves the features of each `ramsarid` with `shapely.union_all` after `make_valid`,
   keeps polygonal parts, and checks a site's features agree on name, country and area.
3. Flags each site against the Natural Earth 10m ocean polygon as the README describes.
4. Checks no ring spans more than 180 degrees of longitude ({f['built']['cut']} cut).
5. Measures `area_km2` and `perimeter_km` with `pyproj.Geod`, takes a representative point.
6. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*
7. Cuts the companion with `tools/collections/fisheries_subdivide.py`
   ({f['sub']['parents']:,} polygons to {f['sub']['rows']:,} parts).

Tiles (`--collapse` keeps small sites visible at low zoom as points):

```
{tiles['command']}
```
"""


SAMPLE_PTS: list[tuple[float, float]] = []
SAMPLE_VALUES = ""


def pick_samples() -> None:
    """Three vessel points: two inside coastal sites (representative points) and one at sea."""
    global SAMPLE_PTS, SAMPLE_VALUES
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    rows = con.execute(f"""
        SELECT name, round(point_lon, 4), round(point_lat, 4) FROM '{PARQUET.as_posix()}'
        WHERE is_coastal_marine AND marine_area_percent BETWEEN 20 AND 80
          AND area_km2 BETWEEN 20 AND 2000 AND part_count = 1
        ORDER BY ramsar_id LIMIT 40""").fetchall()
    chosen = []
    for name, lon, lat in rows:
        ok = con.execute(f"""SELECT count(*) FROM '{PARQUET.as_posix()}'
                             WHERE is_coastal_marine
                               AND ST_Contains(geometry, ST_Point({lon}, {lat}))""").fetchone()[0]
        if ok == 1:
            chosen.append((name, lon, lat))
        if len(chosen) == 2:
            break
    if len(chosen) < 2:
        raise SystemExit(f"{ID}: could not pick sample points")
    SAMPLE_PTS = [(c[1], c[2]) for c in chosen]
    esc = lambda s: s.replace("'", "''").replace("\n", " ")
    SAMPLE_VALUES = "\n         ".join(
        f"({265000000 + i}, {c[1]}, {c[2]}),  -- inside {esc(c[0])}" for i, c in enumerate(chosen)
    ) + "\n         (224555666, -30.0, 45.0)  -- open Atlantic, no site"


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    built = build_parquet()
    sub = pa.write_subdivided(ID, PARQUET, SUBDIV, SUBDIV_KEYS)
    f = facts(sub, built)
    pick_samples()
    tiles = dict(built)
    tiles.update(build_tiles(f) if not ARGS.skip_tiles or not PMTILES.exists()
                 else {"command": "(skipped)"})
    top = write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry",
              "description": pa.GEOMETRY_COLUMN_CRS84}, pa.BBOX_COLUMN]
    ccols = [{"name": n, "type": t, "description": d} for n, t, d in CENTROID_COLUMNS]
    ccols += [{"name": "geometry", "type": "geometry",
               "description": "Derived. Point (WKB) in OGC:CRS84, the RSIS centroid as published."},
              pa.BBOX_COLUMN]
    ckey, cass = mc.data_asset(
        CENTROIDS, "Ramsar site centroids, GeoParquet (points, all sites)",
        row_count=f["centroids"][0], key="data-centroids",
        description=(f"One point for each of the {f['centroids'][0]:,} sites in the RSIS, from "
                     f"`{CENTROID_LAYER}`, including the "
                     f"{f['centroids'][0] - f['centroids'][1]:,} sites with no boundary. "
                     f"`has_boundary` says whether the site is in the polygon file."))
    cass["table:columns"] = ccols

    def finish():
        pa.finish(
            ID, title="Ramsar Wetlands of International Importance (RSIS)",
            description=description(f),
            keywords=["Ramsar", "wetlands", "Wetlands of International Importance",
                      "protected areas", "Convention on Wetlands", "polygons"],
            columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles, top),
            agents=agents_md(f, tiles, top), parquet=PARQUET,
            pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
            temporal=("2026-12-09T00:00:00Z", None), row_count=f["n"],
            data_title="Ramsar sites, GeoParquet (polygons, one row per site)",
            pmtiles_title=f"Ramsar sites, PMTiles (layer: {ID})",
            extra_assets={
                "data-subdivided": pa.subdivided_asset(
                    SUBDIV, "Ramsar sites, subdivided for point-in-polygon joins", sub),
                ckey: cass},
            extra_fields={"maritime:subdivided_max_vertices": MAX_VERTICES})

    finish()
    if not (CDIR / "thumbnail.png").exists() or ARGS.refresh:
        eunat.thumbnail(ID, "-170,-58,190,78", marker=3.0)
        finish()
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
