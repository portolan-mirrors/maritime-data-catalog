# Offshore wind farms in European seas (EMODnet Human Activities)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

1,231 offshore wind farms in European seas, from the [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities) wind-farm dataset `EMODnet_HA_Energy_WindFarms_20260710` built by CETMAR. 600 rows are lease-area or site polygons and 631 are single points, because EMODnet publishes "points and/or (where available) polygons" and most farms appear in only one of its two WFS layers. Every row carries `status`, `country` and, where the national source gave it, capacity in MW, turbine count, foundation type and distance to coast. Coverage is European only: 20 countries, from the Canary Islands north to the Gulf of Bothnia and east to the Gulf of Finland. The table answers whether a vessel position sits inside or near a wind farm. The [dataset record](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/8201070b-4b0b-4d54-8910-abcea5dce57f) carries the producer's own description, and the [agent guide](AGENTS.md) carries join keys, caveats and tested queries. License: [Creative Commons CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## What a row is

One row per wind farm feature in one of EMODnet's two WFS layers:

- `emodnet:windfarms`, which the service titles "Wind Farms (Points)": 631 rows,
  `geom_kind` = `point`.
- `emodnet:windfarmspoly`, "Wind Farms (Polygons)": 600 rows,
  `geom_kind` = `polygon`.

Both layers come from the same dataset, `EMODnet_HA_Energy_WindFarms_20260710`. They are not two views of the same farms.
Only 10 of the 1,231 rows share a `name` and `country` pair with a row from the other
layer, and those rows carry `also_in_other_layer` = true. Filter on that column when a farm counted
twice would be wrong. A polygon is a lease area or site boundary, not the footprint of the turbines.

All 1,231 rows carry geometry. 1,230 of them reach the finest tile
zoom, z12; the rest are polygons too small for the tile grid to hold at any zoom. The
smallest is about 3 square metres.

## Coverage and completeness

20 countries appear:

| `country` | Rows |
|---|---:|
| United Kingdom | 248 |
| Italy | 120 |
| Spain | 118 |
| Germany | 114 |
| Sweden | 114 |
| Denmark | 97 |
| Ireland | 88 |
| Netherlands | 72 |
| France | 55 |
| Finland | 52 |
| Estonia | 42 |
| Poland | 33 |
| Belgium | 21 |
| Greece | 19 |
| Portugal | 12 |
| Lithuania | 11 |
| Latvia | 10 |
| Romania | 3 |
| Malta | 1 |
| Norway | 1 |

The record names the countries EMODnet set out to cover: Belgium, Denmark, Estonia, Finland,
France, Germany, Greece, Ireland, Italy, Latvia, Lithuania, Netherlands, Norway, Poland, Portugal,
Spain, Sweden and United Kingdom. Rows for Malta and Romania are also present. There is no coverage
outside Europe, so the edge of this layer is the edge of the dataset, not empty sea. Global Energy
Monitor's Global Wind Power Tracker, one of the sources EMODnet itself aggregates, covers offshore
wind outside Europe.

Attribute fill rates, counted in this release: `name` 1,210, `n_turbines` 310,
`power_mw` 1,032, `start_year` 331, `type_inst` 471,
`area_sqkm` 600 (polygon rows only), `notes` 9, out of 1,231 rows. A null
means the national source did not state a value; it is not a zero.

## Status, capacity and size

| `status` | Rows | Share |
|---|---:|---:|
| Planned | 901 | 73.2% |
| Production | 199 | 16.2% |
| Approved | 71 | 5.8% |
| Dismantled | 31 | 2.5% |
| Construction | 26 | 2.1% |
| Test site | 3 | 0.2% |

Most rows are Planned, so the layer is a pipeline of projects as much as a map of built
infrastructure. Capacity runs from 0.021 to 20,000.0 MW
(median 500.0), and the rows with a published capacity sum to
796,558 MW. The 199 rows with `status` = Production sum to
48,509 MW. Polygon areas run from 0.00 to 10,079.28
km2 (median 100.39), 145,590 km2 in total. Distance to coast runs from
0 m to 260.5 km (median 21.9 km).

The eight largest rows by published capacity:

| Name | Country | Status | `power_mw` | km2 |
|---|---:|---:|---:|---:|
| Zoekgebied 6/7 | Netherlands | Planned | 20000.0 | 4636.5 |
| VindØ Energy Island Offshore wind farm 2 | Denmark | Planned | 7000.0 | None |
| Gävle East | Sweden | Planned | 5500.0 | None |
| Sylen | Sweden | Planned | 5000.0 | 525.3 |
| Gävle Öst Havsvindpark | Sweden | Planned | 4860.0 | 399.8 |
| Berwick Bank Wind Farm | United Kingdom | Planned | 4100.0 | 654.9 |
| Baltic Central Offshore | Sweden | Planned | 4000.0 | None |
| Eystrasalt | Sweden | Planned | 4000.0 | 949.4 |

## Quirks and unfit uses

- Planned capacity is an announcement. A Planned row's `power_mw` and `start_year` are a
  project's stated intention, not installed capacity, and should not be summed as such.
- A polygon is not a turbine footprint. "Inside the polygon" is not the same as "among the
  turbines", and these polygons are not a navigational safety zone; the national notices to
  mariners cover that.
- Vintage varies by row. `update_year` says when EMODnet last refreshed each row:
  2011: 1, 2016: 4, 2019: 5, 2020: 13, 2021: 2, 2024: 288, 2025: 127, 2026: 593, with
  198 rows giving no value.
- No stable id. EMODnet publishes no identifier attribute, so `windfarm_id` is the WFS feature
  id of this release. A join across releases should use `name` and `country` instead.
- `notes` holds only decommissioning years in this release.
- Two source columns were dropped: `shape_leng` and `shape_area`, which hold a perimeter and an
  area in square degrees. `area_sqkm` is the producer's own area in square kilometres.

## Fixing the data

EMODnet harmonizes data its national sources own. Its record says "Validation and quality assurance
remain up to primary data sources, while harmonization is carried out by CETMAR". Report an error
through the [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities), not against this mirror.

## Further reading

- [EMODnet dataset record for wind farms](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/8201070b-4b0b-4d54-8910-abcea5dce57f) (the producer's metadata, attribute list and license)
- [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities)
- [WFS GetCapabilities](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities) and the download this build uses:
  [`emodnet:windfarmspoly` as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:windfarmspoly&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [Creative Commons CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- This catalog's research dossier:
  [docs/research/traffic-infrastructure.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "EMODnet Human Activities"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`emodnet-wind-farms.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet) | 0.9 MB |
| PMTiles | [`emodnet-wind-farms.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.pmtiles) | 4.8 MB |

Row count: 1,231 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Lifecycle status (default) | Colour by EMODnet's `status`: pale sand Planned, light rust Approved, mid rust Construction, deep rust Production, darkest rust Test site, grey-brown Dismantled. Polygons are filled and points are drawn as dots in the same colours, so both WFS layers read together. |
| Capacity (MW) | Light-to-dark rust steps by `power_mw`: under 50 MW, 50 to 199, 200 to 499, 500 to 999, 1,000 to 1,999, and 2,000 MW or more. Rows with no published capacity fall to pale grey. |
| Country | Colour by `country`, for the eight countries with the most rows; every other country is grouped as a single grey 'other' branch. A per-country legend of all countries present would be too long to read. |
| Foundation type | Colour by `type_inst`: deep rust Grounded (fixed foundation), light rust Floating. Most rows have no published value and fall to pale grey. |
| Plain overlay | One rust colour for every farm, polygons and points alike. Use it as a backdrop under a vessel-track layer. It carries no legend, because the colour is constant. |

## Source and license

Producer: [CETMAR / EMODnet](https://emodnet.ec.europa.eu/en/human-activities).
Original source: [EMODnet Human Activities, Energy, Wind Farms](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/8201070b-4b0b-4d54-8910-abcea5dce57f).
Original files:

- [WFS layer emodnet:windfarms, "Wind Farms (Points)", as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:windfarms&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [WFS layer emodnet:windfarmspoly, "Wind Farms (Polygons)", as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:windfarmspoly&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [EMODnet's own shapefile download (EMODnet_HA_Energy_WindFarms_20260710.zip)](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/8201070b-4b0b-4d54-8910-abcea5dce57f/attachments/EMODnet_HA_Energy_WindFarms_20260710.zip)
- [EMODnet Human Activities WFS GetCapabilities (layer titles and abstracts)](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities)

Mirrored release: **2026-07-10 revision, dataset EMODnet_HA_Energy_WindFarms_20260710 (annual)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Verified 2026-12-03 on the record itself: gmd:otherConstraints reads "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/" and "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is CETMAR." Access constraint otherRestrictions, no limitation on public access.

Attribution: *EMODnet Human Activities, CETMAR (CC BY 4.0)*

Cite as: *EMODnet Human Activities, Energy, Wind Farms (EMODnet_HA_Energy_WindFarms_20260710), CETMAR.*

Changes from the source: the two WFS layers (points and polygons) are joined into one GeoParquet 2.0 table with a `geom_kind` column, geometry passes through ST_MakeValid, column names are snake_case, `country_iso3` and `also_in_other_layer` are added, and the ESRI columns `shape_leng` and `shape_area` (perimeter and area in degrees) are dropped. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
