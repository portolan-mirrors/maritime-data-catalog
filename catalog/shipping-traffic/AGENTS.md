# AGENTS.md — Shipping traffic

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `shipping-traffic/traffic-corridors` | Traffic corridors: vectorized global shipping routes | CC-BY-4.0 | `open` | 859,429 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors.parquet` |
| `shipping-traffic/noaa-shipping-fairways-lanes` | Shipping fairways, lanes and zones in US waters (NOAA) | other | `open` | 332 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet` |
| `shipping-traffic/worldbank-shipping-traffic-density` | Global shipping traffic density, AIS positions 2015 to February 2021 | CC-BY-4.0 | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-all.tif` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `shipping-traffic/traffic-corridors`, not `traffic-corridors`.
