# AGENTS.md — Derived: products built here

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `derived/mmsi-mid-flag-states` | MMSI Maritime Identification Digits to flag state | other | `open` | 294 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet` |
| `derived/offshore-structures` | Offshore structures, deduplicated across sources (derived) | CC-BY-4.0 | `open` | 82,610 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/offshore-structures/offshore-structures.parquet` |
| `derived/depth-bands` | Polygonized isobath bands from GEBCO (derived) | other | `open` | 148,477 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/depth-bands/depth-bands.parquet` |
| `derived/distance-fields` | Multi-band distance and depth COG (derived) | CC-BY-4.0 | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/distance-fields/distance-fields.tif` |
| `derived/port-approaches` | Port approaches: berth, anchorage and fairway partition (derived, no WPI yet) | ODbL-1.0 | `share-alike` | 29,793 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/port-approaches.parquet` |
| `derived/sensitive-areas` | Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived) | CC-BY-4.0 | `open` | 20,712 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `derived/mmsi-mid-flag-states`, not `mmsi-mid-flag-states`.
