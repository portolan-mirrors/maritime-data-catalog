#!/usr/bin/env python3
"""infrastructure/gem-offshore-wind-and-fields-link: GEM offshore trackers, served by the sibling.

Global Energy Monitor's trackers are already built and published, under CC BY
4.0, by the sibling global-energy-monitor-catalog. This collection copies no
data. Its assets point at the sibling's published files by absolute URL, and its
styles draw those files' PMTiles, filtered to offshore rows. portolan-spec
`specs/portolan/core.md:261` allows this: a catalog that describes data already
available upstream in a cloud-native format points its `data` asset at the
upstream data. See docs/research/traffic-infrastructure.md "Global Energy
Monitor trackers (cross-catalog)".

Sizes and checksums are copied from the sibling's collection.json files,
fetched 2026-12-07 (wind updated 2026-12-03T16:24:52Z, oil-gas-extraction
updated 2026-12-03T16:24:31Z). Refresh them here when the sibling republishes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "gem-offshore-wind-and-fields-link"
SIBLING = "https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog"
WIND = f"{SIBLING}/renewables-and-other-power/wind"
OILGAS = f"{SIBLING}/oil-and-gas/oil-gas-extraction"
ATTRIBUTION = "© Global Energy Monitor, CC BY 4.0"
PARQUET_TYPE = "application/vnd.apache.parquet"
PMTILES_TYPE = "application/vnd.pmtiles"

WIND_PQ = f"{WIND}/wind.parquet"
WIND_PM = f"{WIND}/wind.pmtiles"
FIELDS_PQ = f"{OILGAS}/oil-gas-extraction.parquet"
OUTLINES_PQ = f"{OILGAS}/oil-gas-extraction-outlines.parquet"
OILGAS_PM = f"{OILGAS}/oil-gas-extraction.pmtiles"

# (key, href, type, roles, title, size, checksum, pmtiles layers)
SERVED = "served by the sibling global-energy-monitor-catalog, not copied here"
ASSETS = [
    ("data", WIND_PQ, PARQUET_TYPE, ["data", "source"],
     f"Wind power phases, GeoParquet, all 33,248 rows ({SERVED})",
     2435699, "1220788f40b1bbbda72ed21b233a21a08dea7f94d336d518f1ab56616169f02cbd10", None),
    ("wind-pmtiles", WIND_PM, PMTILES_TYPE, ["visual", "source"],
     f"Wind power phases, PMTiles ({SERVED})",
     12705603, "12208e9c1fdf4840bec89064c437d1849847e28ddb1c744db6f0309f0eb14702eac0", ["wind"]),
    ("oil-gas-fields", FIELDS_PQ, PARQUET_TYPE, ["data", "source"],
     f"Oil and gas fields, GeoParquet, all 7,673 rows ({SERVED})",
     614761, "1220a5c84c0b755cf42eb3f7587f61ef96cd36dbd4b58c3f391959df4812a0baddf9", None),
    ("oil-gas-outlines", OUTLINES_PQ, PARQUET_TYPE, ["data", "source"],
     f"Oil and gas field outlines, GeoParquet, all 972 polygons ({SERVED})",
     2204406, "122047079997eb69a731a5004fdd02a0604d053b519c6a535c43e6b4378e445f2733", None),
    ("oil-gas-pmtiles", OILGAS_PM, PMTILES_TYPE, ["visual", "source"],
     f"Oil and gas fields and outlines, PMTiles ({SERVED})",
     5526221, "1220f79149c33ac526e0f03329174f2cf51f0d71b098ac13e2e0358b33fa454af9d9",
     ["oil-gas-extraction", "oil-gas-extraction-outlines"]),
]


def served_assets() -> dict:
    out = {}
    for key, href, typ, roles, title, size, checksum, layers in ASSETS:
        a = {"href": href, "type": typ, "title": title, "roles": roles,
             "file:size": size, "file:checksum": checksum}
        if layers:
            a["pmtiles:layers"] = layers
        out[key] = a
    return out


# --- Styles ---------------------------------------------------------------------
# Every style source is the sibling's PMTiles by absolute URL; the browser matches a
# style source to an asset by that URL. Each `match` branch below was checked against
# the offshore rows of the sibling files on 2026-12-07 (tests/test_styles.py repeats the
# check on every run). Filters use the `match` form so that test can read them.
WIND_SRC = {"type": "vector", "url": f"pmtiles://{WIND_PM}", "attribution": ATTRIBUTION}
OILGAS_SRC = {"type": "vector", "url": f"pmtiles://{OILGAS_PM}", "attribution": ATTRIBUTION}
OFFSHORE_WIND = ["match", ["get", "installation_type"],
                 ["Offshore hard mount", "Offshore mount unknown", "Offshore floating"], True, False]
OFFSHORE_FIELD = ["match", ["get", "onshore_offshore"], "offshore", True, False]

INSTALL = [("Offshore hard mount", "#1b6ca8"), ("Offshore floating", "#0b3c5d"),
           ("Offshore mount unknown", "#6fb1d9")]
WIND_STATUS = [("operating", "#1b7837"), ("construction", "#5aae61"), ("pre-construction", "#a6dba0"),
               ("announced", "#d9f0d3"), ("shelved", "#9970ab"),
               ("shelved - inferred 2 y", "#c2a5cf"), ("cancelled", "#b2182b"),
               ("cancelled - inferred 4 y", "#ef8a62"), ("retired", "#636363")]
FIELD_STATUS = [("operating", "#8c510a"), ("in-development", "#d8b365"), ("discovered", "#f6e8c3"),
                ("exploration", "#c7eae5"), ("mothballed", "#5ab4ac"), ("decommissioning", "#01665e"),
                ("abandoned", "#636363"), ("cancelled", "#b2182b")]
FUEL = [("oil and gas", "#9e7a4e"), ("oil", "#5b2a06"), ("gas", "#e0a526"),
        ("gas and condensate", "#2c7bb6")]
OUTLINE_FUEL = FUEL[:3]
AMBER = "#c9871f"
INK = "#3d1c00"


def radius(lo, hi):
    return ["interpolate", ["linear"], ["zoom"], 0, lo, 5, (lo + hi) / 2, 10, hi]


def wind_layer(layer_id, colour, flt=OFFSHORE_WIND):
    return {"id": layer_id, "type": "circle", "source": "wind", "source-layer": "wind", "filter": flt,
            "paint": {"circle-color": colour, "circle-radius": radius(2.0, 6.0), "circle-opacity": 0.9}}


def field_layer(layer_id, colour):
    return {"id": layer_id, "type": "circle", "source": "fields", "source-layer": "oil-gas-extraction",
            "filter": OFFSHORE_FIELD,
            "paint": {"circle-color": colour, "circle-radius": radius(1.6, 5.0), "circle-opacity": 0.85}}


def outline_layers(colour):
    return [
        {"id": "outline-fill", "type": "fill", "source": "fields",
         "source-layer": "oil-gas-extraction-outlines", "filter": OFFSHORE_FIELD,
         "paint": {"fill-color": colour, "fill-opacity": 0.5}},
        {"id": "outline-line", "type": "line", "source": "fields",
         "source-layer": "oil-gas-extraction-outlines", "filter": OFFSHORE_FIELD,
         "paint": {"line-color": INK, "line-width": ["interpolate", ["linear"], ["zoom"], 4, 0.4, 12, 1.4],
                   "line-opacity": 0.8}},
    ]


def doc(name, sources, layers):
    return {"version": 8, "name": name, "metadata": {"portolan:collection": mc.coll_path(CID)},
            "sources": sources, "layers": layers}


def write_styles() -> list[dict]:
    both = {"fields": OILGAS_SRC, "wind": WIND_SRC}
    s = {
        "offshore-wind-and-oil-gas.json": doc(
            "Offshore wind and oil/gas", both,
            [*outline_layers(AMBER), field_layer("fields", AMBER),
             wind_layer("wind", mc.match("installation_type", INSTALL))]),
        "wind-installation-type.json": doc(
            "Offshore wind by installation type", {"wind": WIND_SRC},
            [wind_layer("wind", mc.match("installation_type", INSTALL))]),
        "wind-status.json": doc(
            "Offshore wind by status", {"wind": WIND_SRC},
            [wind_layer("wind", mc.match("status", WIND_STATUS))]),
        "fields-status.json": doc(
            "Offshore oil and gas fields by status", {"fields": OILGAS_SRC},
            [field_layer("fields", mc.match("status", FIELD_STATUS))]),
        "fields-fuel-type.json": doc(
            "Offshore oil and gas fields and outlines by fuel type", {"fields": OILGAS_SRC},
            [{**outline_layers("#000")[0], "paint": {"fill-color": mc.match("fuel_type", OUTLINE_FUEL),
                                                     "fill-opacity": 0.5}},
             outline_layers("#000")[1],
             field_layer("fields", mc.match("fuel_type", FUEL))]),
    }
    mc.write_style_files(mc.catalog_dir(CID), s)
    return [
        {"file": "offshore-wind-and-oil-gas.json", "title": "Offshore wind and oil/gas", "default": True,
         "description": "Offshore wind phases by installation type, over offshore oil and gas fields "
                        "and their mapped outlines. Onshore rows are hidden."},
        {"file": "wind-installation-type.json", "title": "Offshore wind by installation type",
         "default": False,
         "description": "Offshore wind phases: hard mount, floating or mount unknown."},
        {"file": "wind-status.json", "title": "Offshore wind by status", "default": False,
         "description": "Offshore wind phases by GEM development status, from pre-construction to retired."},
        {"file": "fields-status.json", "title": "Offshore oil and gas fields by status", "default": False,
         "description": "Offshore fields by GEM status. Fields with no status draw in the fallback colour."},
        {"file": "fields-fuel-type.json", "title": "Offshore oil and gas fields and outlines by fuel type",
         "default": False,
         "description": "Offshore fields as points and mapped outlines as polygons, by fuel type."},
    ]


def main() -> int:
    styles = write_styles()
    mc.write_collection(
        collection_id=CID,
        title="Global Energy Monitor offshore wind and oil/gas fields (served by the sibling catalog)",
        description=(
            "Offshore wind phases and oil and gas fields from "
            "[Global Energy Monitor](https://globalenergymonitor.org/) (GEM), CC BY 4.0. "
            "**No data is copied here.** The sibling "
            "[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog) "
            "already publishes these files. The assets of this collection point at them by absolute "
            "URL, and the styles draw only their offshore rows.\n\n"
            "[renewables-and-other-power/wind](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind): "
            "Global Wind Power Tracker, February 2026 release, 33,248 phases. Filter "
            "`installation_type` to the three `Offshore` values for 2,077 offshore phases. "
            "[oil-and-gas/oil-gas-extraction](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction): "
            "Global Oil and Gas Extraction Tracker, March 2026 release, 7,673 fields (2,049 offshore) "
            "and 972 mapped outlines (486 offshore). Filter `onshore_offshore = 'offshore'`. "
            "Join vessel points to those files directly. See [AGENTS.md](AGENTS.md) for the recipes."
        ),
        keywords=["offshore wind", "oil and gas", "Global Energy Monitor",
                  "cross-catalog", "infrastructure"],
        bbox=[-180.0, -90.0, 180.0, 90.0],
        temporal=("2026-02-01T00:00:00Z", None),
        row_count=None,
        columns=[],
        data_path=None,
        data_title=None,
        pmtiles_path=None,
        pmtiles_title=None,
        styles=styles,
        extra_assets=served_assets(),
        # rashid PTL-VIZ-003: every PMTiles asset needs a rel:pmtiles link.
        extra_links=[{"rel": "pmtiles", "href": href, "type": PMTILES_TYPE, "title": title,
                      "pmtiles:layers": layers}
                     for _, href, typ, _, title, _, _, layers in ASSETS if typ == PMTILES_TYPE],
        primary_geometry=None,
    )
    body = """## What this is

A view of [Global Energy Monitor](https://globalenergymonitor.org/) (GEM)
offshore wind and oil and gas data. The same maintainer already publishes
GEM's trackers, under CC BY 4.0, in the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog).
This collection copies none of it. Its assets are the sibling's published
files, by absolute URL, and its styles show only the offshore rows.

## Provenance

The data is already available upstream in a cloud-native format. For that
case portolan-spec `specs/portolan/core.md:261` says: "A catalog that provides
metadata for data that is already available upstream in a cloud-native format
does not need a `source` asset; its `data` asset points directly to the
upstream data." So the `data` assets here (GeoParquet) and the `visual` assets
(PMTiles) point at the sibling catalog, and each also carries the `source` role
to show that the bytes live upstream. The sibling serves them with
`access-control-allow-origin: *`. `file:size` and `file:checksum` are copied
from the sibling's own `collection.json` files (fetched 2026-12-07). They
go stale if the sibling republishes: re-run the builder to refresh them.

## What the files hold

- **Wind** (`data`, `wind-pmtiles`): Global Wind Power Tracker, February 2026
  release. 33,248 phase points. The three `installation_type` values that start
  with `Offshore` mark 2,077 offshore phases (hard mount 917, mount unknown
  724, floating 436). `Onshore` has 30,868 and `Unknown` 303.
- **Fields** (`oil-gas-fields`): Global Oil and Gas Extraction Tracker, March
  2026 release. 7,673 fields: 2,049 offshore, 5,181 onshore, 443 unknown
  (column `onshore_offshore`). 618 fields have no point geometry.
- **Outlines** (`oil-gas-outlines`): 972 mapped field polygons, 486 of them
  offshore. Most fields have no mapped outline.
- **Tiles** (`oil-gas-pmtiles`): layers `oil-gas-extraction` (points) and
  `oil-gas-extraction-outlines` (polygons).

## Caveats

- The styles hide onshore and unknown rows. Rows with `Unknown` installation
  type or `unknown` onshore/offshore class are not drawn, though some may be
  offshore.
- The temporal start (February 2026) is the wind release. The oil and gas
  release (March 2026) is newer. Both trackers update: check the sibling
  catalog before you rely on a count here.
- Do not copy GEM data into `staging/publish/` or `catalog/` in this
  repository. It belongs in, and is served from, the sibling catalog.
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md: infrastructure/gem-offshore-wind-and-fields-link

## Overview

This collection holds **no data** of its own. Its assets are absolute URLs of
files that the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog)
publishes, CC BY 4.0. It exists so a reader of this catalog finds offshore
wind and offshore oil and gas next to the other infrastructure, and can map
them with the styles here. There is no `staging/publish/` copy.

## Assets

| Key | File | Holds |
|---|---|---|
| `data` | `{WIND_PQ}` | 33,248 wind phase points |
| `wind-pmtiles` | `{WIND_PM}` | layer `wind` |
| `oil-gas-fields` | `{FIELDS_PQ}` | 7,673 fields; 618 with no geometry |
| `oil-gas-outlines` | `{OUTLINES_PQ}` | 972 polygons |
| `oil-gas-pmtiles` | `{OILGAS_PM}` | layers `oil-gas-extraction`, `oil-gas-extraction-outlines` |

## Join keys and filters

- Wind: `gem_phase_id` (one row per phase), `gem_location_id` (one per
  project location). Offshore: `installation_type` in `Offshore hard mount`,
  `Offshore mount unknown`, `Offshore floating`.
- Fields: `unit_id`. Offshore: `onshore_offshore = 'offshore'`. Outlines repeat
  `unit_id` and `onshore_offshore`.
- Read the sibling collections' own AGENTS.md for column meanings.

## Example queries

Offshore wind phases within 0.5 degrees of a vessel point. DuckDB's
`ST_Distance_Sphere` reads (latitude, longitude), so both points are flipped.
Vessel 1 sits on the Cabo Frio turbine, so its first row is 0 m:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (1, -41.6597, -23.3454), (2, -41.5, -23.3))
SELECT v.mmsi, w.project_name, w.phase_name, w.installation_type, w.status,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Point(v.lon, v.lat)),
                           ST_FlipCoordinates(w.geometry))) AS metres
FROM vessels v
JOIN read_parquet('{WIND_PQ}') w
  ON w.installation_type LIKE 'Offshore%'
 AND w.bbox.xmin BETWEEN v.lon - 0.5 AND v.lon + 0.5
 AND w.bbox.ymin BETWEEN v.lat - 0.5 AND v.lat + 0.5
ORDER BY metres
LIMIT 10;
```

Is a vessel point inside a mapped offshore field outline (vessel 1 is inside an Argentine field outline, vessel 2 is in no outline):

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (1, -68.09118, -52.64738), (2, 2.0, 56.5))
SELECT v.mmsi, o.unit_id, o.unit_name, o.fuel_type, o.status
FROM vessels v
JOIN read_parquet('{OUTLINES_PQ}') o
  ON o.onshore_offshore = 'offshore'
 AND ST_Contains(o.geometry, ST_Point(v.lon, v.lat));
```

## Data quality and usage notes

Treat this as a standing cross-reference. The sibling's counts and release
dates move when GEM publishes. `file:size` and `file:checksum` in
`collection.json` are the values fetched on 2026-12-07.

## Related collections

- `renewables-and-other-power/wind` and `oil-and-gas/oil-gas-extraction` in
  the sibling catalog: the same files, with all rows and their own styles.
- `infrastructure/offshore-structures` in this catalog: platforms from other
  sources.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote sibling-served assets, 5 styles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
