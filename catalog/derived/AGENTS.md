# AGENTS.md — Cross-theme aggregates

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `derived/mmsi-mid-flag-states` | MMSI Maritime Identification Digits to flag state | other | `open` | 294 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet` |
| `derived/sensitive-areas` | Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived) | CC-BY-4.0 | `open` | 20,712 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `derived/mmsi-mid-flag-states`, not `mmsi-mid-flag-states`.
