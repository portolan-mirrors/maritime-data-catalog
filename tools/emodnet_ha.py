"""Helpers shared by the four EMODnet Human Activities builders.

EMODnet Human Activities publishes one GeoServer WFS at
https://ows.emodnet-humanactivities.eu/wfs with 159 layers (GetCapabilities read
2026-12-03). Four collections in this catalog come from it:

- infrastructure/emodnet-wind-farms            (emodnet:windfarms, emodnet:windfarmspoly)
- infrastructure/emodnet-oil-gas-installations (emodnet:platforms)
- infrastructure/emodnet-telecom-cables        (6 national telecom-cable layers)
- infrastructure/emodnet-power-cables          (3 national power-cable layers)

What is shared: the endpoint, the layer titles the service publishes, the
country-name to ISO 3166-1 alpha-3 table, a geodesic length, the cable
companion-point builder, and the common builder tail. Everything source-specific
stays in the builder.

Paging: every layer used here returns under 2,000 features, so `fetch` asks for
one page and fails when the service reports more matches than it returned.
`eunat.wfs_pages` stays available for a layer that needs real paging, but it
sorts by `cleabs`, which this service does not publish.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402

WFS = "https://ows.emodnet-humanactivities.eu/wfs"
PORTAL = "https://emodnet.ec.europa.eu/en/human-activities"
CAPABILITIES = f"{WFS}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities"
LICENSE_TEXT = "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

# `Title` of each layer, copied from the service's own GetCapabilities document.
LAYER_TITLES = {
    "windfarms": "Wind Farms (Points)",
    "windfarmspoly": "Wind Farms (Polygons)",
    "platforms": "Offshore Installations",
    "bshcontiscables": "Telecommunication Cables - DE BSH-CONTIS",
    "cicacables": "Telecommunication Cables - ES CICA",
    "shomcables": "Telecommunication Cables - FR SHOM",
    "sigcables": "Telecommunication Cables - FR SIGCables",
    "maltacables": "Telecommunication Cables - MT IOI-MOC",
    "ukfibrecables": "Telecommunication Cables - UK OGA",
    "pcablesbshcontis": "Power Cables - DE BSH-CONTIS",
    "pcablesshom": "Power Cables - FR SHOM",
    "pcablesnve": "Power Cables - NO NVE",
}

# Country names as EMODnet spells them, mapped to ISO 3166-1 alpha-3. 'Lybia' is
# the source's own spelling of Libya and is kept so the join stays reproducible.
ISO3 = {
    "Belgium": "BEL", "Bulgaria": "BGR", "Croatia": "HRV", "Denmark": "DNK",
    "Estonia": "EST", "Finland": "FIN", "France": "FRA", "Germany": "DEU",
    "Greece": "GRC", "Ireland": "IRL", "Italy": "ITA", "Latvia": "LVA",
    "Lithuania": "LTU", "Lybia": "LBY", "Libya": "LBY", "Malta": "MLT",
    "Netherlands": "NLD", "Norway": "NOR", "Poland": "POL", "Portugal": "PRT",
    "Romania": "ROU", "Russia": "RUS", "Spain": "ESP", "Sweden": "SWE",
    "Ukraine": "UKR", "United Kingdom": "GBR",
}


# --- Cable status ------------------------------------------------------------
# The cable layers keep each national provider's own status vocabulary. Three providers
# publish self-describing strings, which this table groups; two publish bare integer codes
# with no code list in the EMODnet output, which stay undecoded and get their own class.
STATUS_CLASS = {
    "inUse": "in use",
    "ACTIVE": "in use",
    "OutOfUse": "not in use",
    "ABANDONED": "not in use",
    "Planned": "planned",
    "Approved": "approved",
    "UnderConstruction": "under construction",
    "PRECOMMISSION": "not yet commissioned",
    "Unknown": "unknown",
}
CODED = "coded, not documented"
UNSTATED = "not stated"
# Rust family (`infrastructure`), one colour per status class. Shared by both cable
# collections so a reader comparing telecom and power cables reads the same legend.
STATUS_COLORS = {
    "in use": "#a33a0f",
    "not in use": "#7d7168",
    "planned": "#e8b98f",
    "approved": "#dd9459",
    "under construction": "#cf6b23",
    "not yet commissioned": "#b8902f",
    "unknown": "#bdb6af",
    CODED: "#5c4033",
    UNSTATED: "#d4cdc6",
}


def status_class(raw) -> str:
    """Group a provider's own status string into one class. An integer code stays undecoded."""
    import pandas as pd

    if raw is None or (not isinstance(raw, str) and pd.isna(raw)):
        return UNSTATED
    raw = str(raw).strip()
    if not raw:
        return UNSTATED
    if raw in STATUS_CLASS:
        return STATUS_CLASS[raw]
    return CODED


def cable_style(cid: str, name: str, points_pmtiles: str, colour, attribution: str, *,
                line_colour=None, radius=None, opacity: float = 0.9) -> dict:
    """A style that draws the cable lines and the companion endpoint points together.

    The Portolan browser builds a legend only from a `fill` or `circle` layer, so a
    line-only collection can never carry one. Each cable style therefore adds the
    collection's endpoint points on a second vector source, coloured by the same
    expression. The legend comes from those circles; the lines carry the geometry.
    """
    pts = f"{cid}-endpoints"
    return {
        "version": 8,
        "name": name,
        "metadata": {"portolan:collection": mc.coll_path(cid)},
        "sources": {
            cid: {"type": "vector", "url": f"pmtiles://../{cid}.pmtiles",
                  "attribution": attribution},
            pts: {"type": "vector", "url": f"pmtiles://../{points_pmtiles}",
                  "attribution": attribution},
        },
        "layers": [
            {"id": "cables", "type": "line", "source": cid, "source-layer": cid,
             "paint": {"line-color": line_colour or colour,
                       "line-width": ["interpolate", ["linear"], ["zoom"],
                                      0, 0.6, 5, 1.0, 9, 1.8, 13, 2.8],
                       "line-opacity": opacity}},
            {"id": "endpoints", "type": "circle", "source": pts, "source-layer": pts,
             "paint": {"circle-color": colour,
                       "circle-radius": radius or ["interpolate", ["linear"], ["zoom"],
                                                   0, 1.4, 4, 2.2, 8, 3.2, 12, 4.8],
                       "circle-opacity": opacity}},
        ],
    }


def layer_url(layer: str, count: int = 20000) -> str:
    """The GetFeature request this catalog sends for one layer."""
    return (f"{WFS}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:{layer}"
            f"&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT={count}")


def fetch(cid: str, layer: str, *, force: bool = False) -> Path:
    """Download one WFS layer as GeoJSON into sources/<cache>/<layer>.geojson."""
    dest = mc.source_dir(cid) / f"{layer}.geojson"
    mc.download(layer_url(layer), dest, force=force)
    d = json.loads(dest.read_text())
    matched, returned = d.get("numberMatched"), d.get("numberReturned")
    if matched != returned or returned != len(d["features"]):
        raise SystemExit(f"{layer}: numberMatched={matched} numberReturned={returned} "
                         f"features={len(d['features'])}: add paging")
    mc.log(cid, f"{layer}: {len(d['features'])} features, {dest.stat().st_size:,} bytes")
    return dest


def read_layer(cid: str, layer: str, *, force: bool = False):
    """One WFS layer as a GeoDataFrame in EPSG:4326, with the WFS feature id kept."""
    import os

    import geopandas as gpd

    path = fetch(cid, layer, force=force)
    raw = json.loads(path.read_text())
    # A coastline-following polygon (the Natura 2000 marine layer carries some) can exceed
    # GDAL's default 200 MB single-feature guard well before the whole file does.
    os.environ["OGR_GEOJSON_MAX_OBJ_SIZE"] = "0"
    g = gpd.read_file(path)
    g = g.set_crs(4326, allow_override=True)
    g["_fid"] = [f.get("id") for f in raw["features"]]
    g["_layer"] = f"emodnet:{layer}"
    return g


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def geodesic_km(geom) -> float | None:
    """Length of a line on the WGS 84 ellipsoid, in kilometres."""
    from pyproj import Geod

    if geom is None or geom.is_empty:
        return None
    return round(Geod(ellps="WGS84").geometry_length(geom) / 1000.0, 3)


def vertex_count(geom) -> int:
    import shapely

    return 0 if geom is None else int(shapely.get_num_coordinates(geom))


def part_count(geom) -> int:
    import shapely

    return 0 if geom is None else int(shapely.get_num_geometries(geom))


def zoom_features(cid: str, pmtiles: Path, zoom: int, key: str = "*") -> int:
    """How many features one zoom level of a PMTiles archive holds.

    Decodes the level back to GeoParquet with `tylertoo decode` and counts. The low zooms
    must show the shape of the data, so every builder here reports the z0 count in its
    agent guide instead of trusting the tiling flags. Pass `key` to count distinct ids at
    the finest zoom, where one feature can repeat across tiles.
    """
    import duckdb

    out = mc.tmp_dir(cid) / f"{pmtiles.stem}-z{zoom}.parquet"
    mc.run([mc.BIN / "tylertoo", "decode", "--zoom", str(zoom), pmtiles, out, "-f", "-q"])
    expr = "count(*)" if key == "*" else f"count(DISTINCT {key})"
    n = duckdb.connect().execute(f"SELECT {expr} FROM '{out.as_posix()}'").fetchone()[0]
    out.unlink()
    return int(n)


def route_endpoints(gdf, keep: list[str]):
    """Two rows per cable: the first and the last vertex of its published route.

    The companion point layer the styles plan asks for. A line layer carries no
    legend in the Portolan browser, so each cable collection also tiles these
    points and its styles colour them with the same `match` expression.

    These are route ends, not producer-published landing points: a national
    extract often stops at the edge of its own survey area rather than at the
    shore. `endpoint_role` says which end of the published route a row is.
    """
    import geopandas as gpd
    import pandas as pd
    import shapely

    rows = []
    for rec in gdf.itertuples(index=False):
        geom = rec.geometry
        if geom is None or geom.is_empty:
            continue
        parts = list(shapely.get_parts(geom))
        first = shapely.get_point(parts[0], 0)
        last = shapely.get_point(parts[-1], -1)
        base = {k: getattr(rec, k) for k in keep}
        rows.append({**base, "endpoint_role": "route start", "geometry": first})
        rows.append({**base, "endpoint_role": "route end", "geometry": last})
    return gpd.GeoDataFrame(pd.DataFrame(rows), geometry="geometry", crs=4326)


# ---------------------------------------------------------------------------
# The common builder tail, without a thumbnail
# ---------------------------------------------------------------------------
def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, extra_assets: dict | None = None,
           extra_links: list[dict] | None = None, extra_fields: dict | None = None) -> None:
    """`eunat.finish` without the thumbnail pass. Thumbnails are a later step."""
    cdir = mc.catalog_dir(cid)
    mc.write_collection(collection_id=cid, title=title, description=description, keywords=keywords,
                        bbox=bbox, temporal=temporal, row_count=row_count, columns=columns,
                        data_path=parquet, data_title=data_title, pmtiles_path=pmtiles,
                        pmtiles_title=pmtiles_title, styles=styles_meta, extra_assets=extra_assets,
                        extra_links=extra_links, extra_fields=extra_fields)
    mc.write_readme(cid, readme)
    (cdir / "AGENTS.md").write_text(agents)
    mc.log(cid, f"done: {mc.browser_url(mc.coll_path(cid) + '/collection.json')}")
