#!/usr/bin/env python3
"""Build the `infrastructure/emodnet-wind-farms` collection end to end.

    python tools/collections/build_emodnet-wind-farms.py [--refresh] [--skip-tiles]

Downloads the two EMODnet Human Activities wind-farm WFS layers (`emodnet:windfarms`,
points, and `emodnet:windfarmspoly`, polygons) into sources/emodnet-wind-farms/ and writes

  staging/publish/infrastructure/emodnet-wind-farms/emodnet-wind-farms.{parquet,pmtiles}
  catalog/infrastructure/emodnet-wind-farms/{collection.json,README.md,AGENTS.md,styles/*.json}

The two layers hold mostly different farms: EMODnet's own record says the dataset
"contains points and/or (where available) polygons", and only 5 name-and-country pairs
occur in both. So both layers go into one table, with `geom_kind` to tell them apart.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import emodnet_ha as eh  # noqa: E402
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402

ID = "emodnet-wind-farms"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
LAYERS = ["windfarms", "windfarmspoly"]
ATTRIBUTION = "EMODnet Human Activities, CETMAR (CC BY 4.0)"
RECORD = "https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/8201070b-4b0b-4d54-8910-abcea5dce57f"
DATASET = "EMODnet_HA_Energy_WindFarms_20260710"
# Attested: the record's own attribute list and status vocabulary.
REC = ("the EMODnet metadata record, which lists the attributes as "
       "\"Name, Nº of turbines, Status (Approved, Planned, Dismantled, Construction, "
       "Production, Test site), Type of installation, Country, Update year, Start year, "
       "Power (MW), Distance to coast (metres) and Area (square kilometres)\"")


def log(msg):
    mc.log(ID, msg)


COLUMNS = [
    ("windfarm_id", "string",
     "Derived. The WFS feature id, `windfarms.<n>` for a point row and `windfarmspoly.<n>` for a "
     f"polygon row. EMODnet publishes no id attribute of its own in either layer ([record]({RECORD})). "
     "Stable only within one annual release: EMODnet renumbers features when it rebuilds the layer, "
     "so join on `name` and `country` across releases."),
    ("source_layer", "string",
     "Derived. The WFS layer the row came from: `emodnet:windfarms` (the service calls it "
     f"\"Wind Farms (Points)\") or `emodnet:windfarmspoly` (\"Wind Farms (Polygons)\"). Both come from "
     f"the same dataset `{DATASET}`."),
    ("geom_kind", "string",
     "Derived. `point` or `polygon`, the geometry kind of the row. The same value as `source_layer`, "
     "in the words a query filter wants."),
    ("name", "string",
     f"Source column `name`. The wind farm's name, as the national source gave it to EMODnet. Listed as "
     f"\"Name\" in {REC}. Not unique: the polygon layer repeats a name where a farm is published as "
     "several phases or lease parcels."),
    ("country", "string",
     "Source column `country`. The country whose waters or lease area holds the farm, in English, as "
     "EMODnet spells it. Not an ISO code; use `country_iso3` to join."),
    ("country_iso3", "string",
     "Derived. ISO 3166-1 alpha-3 code for `country`, from the table in `tools/emodnet_ha.py`. Joins "
     "to the AIS flag state and to the other collections in this catalog."),
    ("status", "string",
     "Source column `status`. Lifecycle stage of the farm. The record's own vocabulary is Approved, "
     f"Planned, Dismantled, Construction, Production and Test site ({REC}). EMODnet does not define "
     "the boundary between Planned and Approved. Never null in this release."),
    ("type_inst", "string",
     "Source column `type_inst`, \"Type of installation\" in the record: `Grounded` (fixed foundation) "
     "or `Floating`. Null where the source did not state it. EMODnet publishes no fuller definition of "
     "the two values."),
    ("n_turbines", "int32",
     "Source column `n_turbines`, \"Nº of turbines\" in the record. The count of turbines in the farm. "
     "Sparse: most rows are null, so do not read a null as zero."),
    ("power_mw", "double",
     "Source column `power_mw`, \"Power (MW)\" in the record. Installed or planned capacity in "
     "megawatts. For a Planned farm this is the announced capacity, not built capacity."),
    ("start_year", "int32",
     "Source column `year`, \"Start year\" in the record. The year the farm started, or is expected to "
     "start, producing. Values later than this release's date are expectations, not facts. Sparse."),
    ("update_year", "int32",
     "Source column `updateyear`, \"Update year\" in the record. The year EMODnet last refreshed the "
     "row from its national source. Read it as the row's vintage, not the farm's."),
    ("dist_coast_m", "double",
     "Source column `dist_coast`, \"Distance to coast (metres)\" in the record. EMODnet computes it "
     "against the EEA coastline shapefile \"using the UTM WGS84 Zone projected coordinate system where "
     f"data fall in\" ([record]({RECORD})). Measured to the point, or to the polygon, as published."),
    ("area_sqkm", "double",
     "Source column `area_sqkm`, \"Area (square kilometres)\" in the record. Published for the polygon "
     "layer only, so it is null on every point row."),
    ("notes", "string",
     "Source column `notes`. Free text. In this release it carries only decommissioning years, in the "
     "form `Decommission: 2016`, on a few dismantled farms."),
    ("also_in_other_layer", "boolean",
     "Derived. True when the same `name` and `country` pair also occurs in the other WFS layer, so the "
     "farm is published both as a point and as a polygon. Use it to drop the duplicate reading."),
]
TILE_PROPS = ["windfarm_id", "geom_kind", "name", "country", "country_iso3", "status", "type_inst",
              "n_turbines", "power_mw", "start_year", "update_year", "dist_coast_m", "area_sqkm"]


def build_parquet() -> None:
    import duckdb
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    frames = [eh.read_layer(ID, lyr, force=ARGS.refresh) for lyr in LAYERS]
    for g in frames:
        # The point layer has no area or shape columns. Give them a float dtype so the
        # concat below does not have to guess one from an all-null object column.
        for col in ("area_sqkm", "shape_leng", "shape_area"):
            if col not in g.columns:
                g[col] = float("nan")
    pts, polys = frames
    g = pd.concat(frames, ignore_index=True)
    import geopandas as gpd
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326)
    log(f"read {len(pts)} point and {len(polys)} polygon features")

    g["windfarm_id"] = g["_fid"]
    g["source_layer"] = g["_layer"]
    g["geom_kind"] = g["_layer"].map({"emodnet:windfarms": "point", "emodnet:windfarmspoly": "polygon"})
    g["country_iso3"] = g["country"].map(eh.ISO3)
    missing = sorted(set(g.loc[g.country_iso3.isna(), "country"].dropna()))
    if missing:
        raise SystemExit(f"no ISO3 for {missing}: extend emodnet_ha.ISO3")
    g = g.rename(columns={"dist_coast": "dist_coast_m", "year": "start_year",
                          "updateyear": "update_year"})
    for col in ("n_turbines", "start_year", "update_year"):
        g[col] = pd.to_numeric(g[col], errors="coerce").astype("Int32")
    pt_keys = set(zip(pts["name"], pts["country"]))
    poly_keys = {k for k in zip(polys["name"], polys["country"]) if k[0] is not None}
    g["also_in_other_layer"] = [
        (n, c) in (poly_keys if kind == "point" else pt_keys)
        for n, c, kind in zip(g["name"], g["country"], g["geom_kind"])]

    stage = TMP / "stage.parquet"
    g[[c for c, _, _ in COLUMNS] + ["geometry"]].to_parquet(stage, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    sel = ", ".join(f'"{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""COPY (SELECT {sel}, ST_AsWKB(ST_MakeValid(geometry)) AS geometry
                          FROM read_parquet('{stage}'))
                    TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)""")
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    stage.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="EMODnet offshore wind farms",
        description="Offshore wind farms in European seas from EMODnet Human Activities (CETMAR): "
                    "points and polygons in one layer",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
        # A farm is far below one pixel at a world zoom, so the polygons collapse to points
        # there and the styles draw them with the circle layer from eunat.poly_layers.
        # --drop-rate 0 with a small thinning cell keeps the low zooms dense: measured on this
        # release, the default budget put 856 of 1,231 features in the z0 tile and these flags
        # put 1,151 there.
        extra=["--min-zoom", "0", "--collapse", "--polygon-visibility", "0",
               "--drop-rate", "0", "--point-thinning", "0.1"])
    t["z0_features"] = eh.zoom_features(ID, PMTILES, 0)
    t["zmax_features"] = eh.zoom_features(ID, PMTILES, t["zmax"], key="windfarm_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, z0 holds {t['z0_features']:,} features, "
        f"z{t['zmax']} holds {t['zmax_features']:,} of the rows")
    return t


# --- Styles ------------------------------------------------------------------
# Rust family (`infrastructure`, anchor #b2491f per docs/research/styles-plan.md). This
# collection takes the warm, orange-leaning end of the family; emodnet-oil-gas-installations
# takes the dark brown-red end, and the two cable collections take the middle.
STATUS_COLORS = [("Planned", "#e8b98f"), ("Approved", "#dd9459"), ("Construction", "#cf6b23"),
                 ("Production", "#a33a0f"), ("Test site", "#6e2a0f"), ("Dismantled", "#7d7168")]
POWER_BANDS = [(50, "#e8b98f"), (200, "#dd9459"), (500, "#cf6b23"), (1000, "#a33a0f"),
               (2000, "#6e2a0f")]
TYPE_COLORS = [("Grounded", "#a33a0f"), ("Floating", "#dd9459")]
COUNTRY_RAMP = ["#6e2a0f", "#a33a0f", "#d4541c", "#ee8b3e", "#f3bb8a", "#8c5a2b", "#b8902f",
                "#5c4033"]
MONO = "#b2491f"

STYLES = [
    {"file": "status.json", "default": True, "title": "Lifecycle status",
     "description": "Colour by EMODnet's `status`: pale sand Planned, light rust Approved, mid rust "
                    "Construction, deep rust Production, darkest rust Test site, grey-brown "
                    "Dismantled. Polygons are filled and points are drawn as dots in the same "
                    "colours, so both WFS layers read together."},
    {"file": "capacity.json", "default": False, "title": "Capacity (MW)",
     "description": "Light-to-dark rust steps by `power_mw`: under 50 MW, 50 to 199, 200 to 499, "
                    "500 to 999, 1,000 to 1,999, and 2,000 MW or more. Rows with no published "
                    "capacity fall to pale grey."},
    {"file": "country.json", "default": False, "title": "Country",
     "description": "Colour by `country`, for the eight countries with the most rows; every other "
                    "country is grouped as a single grey 'other' branch. A per-country legend of all "
                    "countries present would be too long to read."},
    {"file": "installation-type.json", "default": False, "title": "Foundation type",
     "description": "Colour by `type_inst`: deep rust Grounded (fixed foundation), light rust "
                    "Floating. Most rows have no published value and fall to pale grey."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One rust colour for every farm, polygons and points alike. Use it as a backdrop "
                    "under a vessel-track layer. It carries no legend, because the colour is constant."},
]


def country_pairs(f) -> list[tuple[str, str]]:
    """The eight commonest countries, each with its own colour."""
    return list(zip([c for c, _ in f["by_country"][:8]], COUNTRY_RAMP))


def write_styles(f) -> None:
    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    P = eunat.poly_layers
    s = {}
    s["status.json"] = doc("EMODnet wind farms by status", P(
        ID, mc.match("status", STATUS_COLORS), layer_id="status", opacity=0.85))
    s["capacity.json"] = doc("EMODnet wind farms by capacity", P(
        ID, mc.step("power_mw", "#f2d3bb", POWER_BANDS), layer_id="capacity", opacity=0.85))
    pairs = country_pairs(f)
    s["country.json"] = doc("EMODnet wind farms by country", P(
        ID, mc.match("country", pairs, fallback="#a8a29b"), layer_id="country", opacity=0.85))
    s["installation-type.json"] = doc("EMODnet wind farms by foundation type", P(
        ID, mc.match("type_inst", TYPE_COLORS, fallback="#bdb6af"), layer_id="type", opacity=0.85))
    s["monochrome.json"] = doc("EMODnet wind farms", P(
        ID, MONO, layer_id="farms", opacity=0.75))
    mc.write_style_files(CDIR, s)
    # Every match branch must occur in the data.
    present = {k for k, _ in f["by_status"]} | {k for k, _ in f["by_country"]} | \
              {k for k, _ in f["by_type"]}
    for branch in [k for k, _ in STATUS_COLORS] + [k for k, _ in pairs] + \
                  [k for k, _ in TYPE_COLORS]:
        if branch not in present:
            raise SystemExit(f"style branch {branch!r} does not occur in the data")


# --- Facts -------------------------------------------------------------------
def facts() -> dict:
    import duckdb

    con = duckdb.connect()
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = {"n": q(f"SELECT count(*) FROM '{p}'")[0][0],
         "geom": q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]}
    f["by_kind"] = q(f"SELECT geom_kind, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_status"] = q(f"SELECT status, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_country"] = q(f"SELECT country, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["by_type"] = q(f"SELECT coalesce(type_inst,'(null)'), count(*) FROM '{p}' "
                     "GROUP BY 1 ORDER BY 2 DESC")
    f["dup"] = q(f"SELECT count(*) FROM '{p}' WHERE also_in_other_layer")[0][0]
    f["fill"] = q(f"""SELECT count(name), count(n_turbines), count(power_mw), count(start_year),
                             count(type_inst), count(area_sqkm), count(notes)
                      FROM '{p}'""")[0]
    f["power"] = q(f"SELECT round(min(power_mw),3), round(max(power_mw),1), "
                   f"round(median(power_mw),1), round(sum(power_mw),0) FROM '{p}'")[0]
    f["power_prod"] = q(f"SELECT round(sum(power_mw),0), count(*) FROM '{p}' "
                        "WHERE status='Production'")[0]
    f["area"] = q(f"SELECT round(min(area_sqkm),2), round(max(area_sqkm),2), "
                  f"round(median(area_sqkm),2), round(sum(area_sqkm),0) FROM '{p}' "
                  "WHERE area_sqkm IS NOT NULL")[0]
    f["dist"] = q(f"SELECT round(min(dist_coast_m)), round(max(dist_coast_m)/1000,1), "
                  f"round(median(dist_coast_m)/1000,1) FROM '{p}'")[0]
    f["update_year"] = q(f"SELECT update_year, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1")
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    f["largest"] = q(f"""SELECT name, country, status, power_mw, round(area_sqkm,1)
                         FROM '{p}' WHERE power_mw IS NOT NULL
                         ORDER BY power_mw DESC, name LIMIT 8""")
    return f


def description(f) -> str:
    return (
        f"{f['n']:,} offshore wind farms in European seas, from the [EMODnet Human Activities]"
        f"({eh.PORTAL}) wind-farm dataset `{DATASET}` built by CETMAR. "
        f"{dict(f['by_kind'])['polygon']:,} rows are lease-area or site polygons and "
        f"{dict(f['by_kind'])['point']:,} are single points, because EMODnet publishes "
        "\"points and/or (where available) polygons\" and most farms appear in only one of its two "
        f"WFS layers. Every row carries `status`, `country` and, where the national source gave it, "
        f"capacity in MW, turbine count, foundation type and distance to coast. Coverage is European "
        f"only: {len(f['by_country'])} countries, from the Canary Islands north to the Gulf of "
        f"Bothnia and east to the Gulf of Finland. "
        f"Use it to answer whether a vessel position sits inside or near a wind farm. See the "
        f"[dataset record]({RECORD}) for the producer's own description and the "
        f"[agent guide](AGENTS.md) for join keys, caveats and tested queries. "
        f"License: [Creative Commons CC-BY 4.0]({eh.LICENSE_URL}).")


def readme_body(f, tiles) -> str:
    kinds = dict(f["by_kind"])
    status_tbl = eunat.md_table([(s, n, eunat.pct(n, f["n"])) for s, n in f["by_status"]],
                                ("`status`", "Rows", "Share"))
    country_tbl = eunat.md_table([(c, n) for c, n in f["by_country"]], ("`country`", "Rows"))
    largest = eunat.md_table(f["largest"], ("Name", "Country", "Status", "`power_mw`", "km2"))
    fill = f["fill"]
    return f"""
{description(f)}

## What a row is

One row per wind farm feature in one of EMODnet's two WFS layers:

- `emodnet:windfarms`, which the service titles "Wind Farms (Points)": {kinds['point']:,} rows,
  `geom_kind` = `point`.
- `emodnet:windfarmspoly`, "Wind Farms (Polygons)": {kinds['polygon']:,} rows,
  `geom_kind` = `polygon`.

Both layers come from the same dataset, `{DATASET}`. They are not two views of the same farms.
Only {f['dup']:,} of the {f['n']:,} rows share a `name` and `country` pair with a row from the other
layer, and those rows carry `also_in_other_layer` = true. Filter on that column when a farm counted
twice would be wrong. A polygon is a lease area or site boundary, not the footprint of the turbines.

All {f['geom']:,} rows carry geometry. {tiles['zmax_features']:,} of them reach the finest tile
zoom, z{tiles['zmax']}; the rest are polygons too small for the tile grid to hold at any zoom. The
smallest is about 3 square metres.

## Coverage and completeness

{len(f['by_country'])} countries appear:

{country_tbl}

The record names the countries EMODnet set out to cover: Belgium, Denmark, Estonia, Finland,
France, Germany, Greece, Ireland, Italy, Latvia, Lithuania, Netherlands, Norway, Poland, Portugal,
Spain, Sweden and United Kingdom. Rows for Malta and Romania are also present. There is no coverage
outside Europe, so the edge of this layer is the edge of the dataset, not empty sea. For global
offshore wind, use Global Energy Monitor's Global Wind Power Tracker, which is one of the sources
EMODnet itself aggregates.

Attribute fill rates, counted in this release: `name` {fill[0]:,}, `n_turbines` {fill[1]:,},
`power_mw` {fill[2]:,}, `start_year` {fill[3]:,}, `type_inst` {fill[4]:,},
`area_sqkm` {fill[5]:,} (polygon rows only), `notes` {fill[6]:,}, out of {f['n']:,} rows. Treat a
null as "the national source did not state it", never as a zero.

## Status, capacity and size

{status_tbl}

Most rows are Planned, so the layer is a pipeline of projects as much as a map of built
infrastructure. Capacity runs from {f['power'][0]:,.3f} to {f['power'][1]:,.1f} MW
(median {f['power'][2]:,.1f}), and the rows with a published capacity sum to
{f['power'][3]:,.0f} MW. The {f['power_prod'][1]:,} rows with `status` = Production sum to
{f['power_prod'][0]:,.0f} MW. Polygon areas run from {f['area'][0]:,.2f} to {f['area'][1]:,.2f}
km2 (median {f['area'][2]:,.2f}), {f['area'][3]:,.0f} km2 in total. Distance to coast runs from
{f['dist'][0]:,.0f} m to {f['dist'][1]:,.1f} km (median {f['dist'][2]:,.1f} km).

The eight largest rows by published capacity:

{largest}

## Quirks and unfit uses

- **Planned capacity is an announcement.** A Planned row's `power_mw` and `start_year` are a
  project's stated intention. Do not sum them as installed capacity.
- **A polygon is not a turbine footprint.** Do not read "inside the polygon" as "among the
  turbines", and do not use these polygons as a navigational safety zone. For that, read the
  national notices to mariners.
- **Vintage varies by row.** `update_year` says when EMODnet last refreshed each row:
  {', '.join(f'{k}: {v:,}' for k, v in f['update_year'] if k is not None)}, with
  {dict(f['update_year']).get(None, 0):,} rows giving no value.
- **No stable id.** EMODnet publishes no identifier attribute, so `windfarm_id` is the WFS feature
  id of this release. Join across releases on `name` and `country`.
- `notes` holds only decommissioning years in this release.
- Two source columns were dropped: `shape_leng` and `shape_area`, which hold a perimeter and an
  area in square degrees. `area_sqkm` is the producer's own area in square kilometres.

## Fixing the data

EMODnet harmonizes data its national sources own. Its record says "Validation and quality assurance
remain up to primary data sources, while harmonization is carried out by CETMAR". Report an error
through the [EMODnet Human Activities portal]({eh.PORTAL}), not against this mirror.

## Further reading

- [EMODnet dataset record for wind farms]({RECORD}) (the producer's metadata, attribute list and license)
- [EMODnet Human Activities portal]({eh.PORTAL})
- [WFS GetCapabilities]({eh.CAPABILITIES}) and the download this build uses:
  [`emodnet:windfarmspoly` as GeoJSON]({eh.layer_url('windfarmspoly')})
- [Creative Commons CC BY 4.0]({eh.LICENSE_URL})
- This catalog's research dossier:
  [docs/research/traffic-infrastructure.md]({mc.REPO}/blob/main/docs/research/traffic-infrastructure.md),
  section "EMODnet Human Activities"
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    kinds = dict(f["by_kind"])
    return f"""# Agent guide: EMODnet offshore wind farms

{f['n']:,} rows, one per wind-farm feature: {kinds['polygon']:,} polygons and {kinds['point']:,}
points in one table. GeoParquet 2.0, WKB geometry in OGC:CRS84, `bbox` covering column,
Hilbert-sorted, zstd. All {f['geom']:,} rows carry geometry. CC BY 4.0, so attribute
"{ATTRIBUTION}".

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `windfarm_id` | Unique in this release. The WFS feature id, which EMODnet renumbers on rebuild. |
| `name` + `country` | The join key that survives a release. `name` alone is not unique. |
| `country_iso3` | ISO 3166-1 alpha-3, for joins to the AIS flag state and the other collections here. |
| `geom_kind` | `point` or `polygon`. Filter before a point-in-polygon join. |

## Quirks a query will hit

- The table holds two WFS layers. `geom_kind` = `polygon` rows answer "is the vessel inside";
  `geom_kind` = `point` rows only answer "how far from the published centre".
- {f['dup']:,} rows are the same farm as a row in the other layer. They carry
  `also_in_other_layer` = true.
- Most rows are `status` = Planned. Filter on status before you report built infrastructure.
- `n_turbines`, `power_mw`, `start_year` and `type_inst` are sparse. A null means "not stated".
- `area_sqkm` is null on every point row.
- Europe only. A vessel outside European seas never matches, which is a coverage limit, not a fact
  about the sea.

## Recipes (tested against this release)

Which wind farm is a vessel position inside? Point-in-polygon against the polygon rows:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (244123456, 2.95, 51.65),   -- Borssele zone, Dutch North Sea
         (235123456, 1.55, 53.92),   -- Hornsea Project 2, UK North Sea
         (538001234, -25.0, 45.0)    -- mid Atlantic, outside the farms
)
SELECT v.mmsi, w.name, w.country_iso3, w.status, w.power_mw
FROM vessels v
LEFT JOIN read_parquet('{url}') w
  ON w.geom_kind = 'polygon'
 AND ST_Contains(w.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, w.name;
```

Nearest wind farms to a position, points and polygons together. `ST_Distance_Sphere` takes two
points, and DuckDB's spatial extension has no `ST_ClosestPoint`, so this measures to a point on
the farm. The number is therefore a distance to the farm, not to its nearest edge:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(2.95, 51.65) AS g)
SELECT w.name, w.country_iso3, w.status, w.geom_kind,
       round(ST_Distance_Sphere(ST_PointOnSurface(w.geometry), pos.g)) AS metres
FROM read_parquet('{url}') w, pos
WHERE ST_DWithin(w.geometry, pos.g, 0.3)   -- degrees: a cheap pre-filter
ORDER BY metres
LIMIT 5;
```

Built capacity by country, with the planned pipeline beside it:

```sql
SELECT country_iso3,
       round(sum(power_mw) FILTER (WHERE status = 'Production')) AS production_mw,
       round(sum(power_mw) FILTER (WHERE status = 'Planned')) AS planned_mw,
       count(*) AS rows
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY production_mw DESC NULLS LAST LIMIT 10;
```

Drop the farms published in both layers, keeping the polygon:

```sql
SELECT count(*) FROM read_parquet('{url}')
WHERE NOT (also_in_other_layer AND geom_kind = 'point');
```

## How this file was built

`tools/collections/build_emodnet-wind-farms.py` downloads both layers from the EMODnet Human
Activities WFS as GeoJSON in EPSG:4326, checks `numberMatched` against `numberReturned`,
concatenates them, adds `country_iso3`, `geom_kind` and `also_in_other_layer`, runs
`ST_MakeValid`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 2.0
--compression zstd`. No geometry in either layer crosses the antimeridian and every longitude is
already inside -180..180, so no splitting was needed. Tiles:

```
{tiles['command']}
```

`--collapse --polygon-visibility 0` makes tylertoo carry a sub-pixel polygon as a point at coarse
zooms, which the circle layer in every style draws. `--drop-rate 0 --point-thinning 0.1` keeps the
coarse zooms dense: the z0 tile holds {tiles['z0_features']:,} of the {f['n']:,} rows,
including all {dict(f['by_kind'])['polygon']:,} polygons. The rest are features that land on the
same z0 tile coordinate as another row.
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    build_parquet()
    tiles = (build_tiles() if not ARGS.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 12, "z0_features": 0,
                   "zmax_features": 0})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Point or MultiPolygon (WKB, OGC:CRS84), as the WFS served it in EPSG:4326, "
                        "passed through `ST_MakeValid`. `geom_kind` says which."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."},
    ]
    eh.finish(
        ID, title="Offshore wind farms in European seas (EMODnet Human Activities)",
        description=description(f),
        keywords=["offshore wind", "wind farms", "renewable energy", "offshore infrastructure",
                  "EMODnet", "Europe", "CETMAR", "marine spatial planning"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=("2014-06-01T00:00:00Z", "2026-07-10T00:00:00Z"), row_count=f["n"],
        data_title="EMODnet offshore wind farms, GeoParquet (points and polygons)",
        pmtiles_title=f"EMODnet offshore wind farms, PMTiles (layer: {ID})",
        extra_fields={"maritime:source_dataset": DATASET})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
