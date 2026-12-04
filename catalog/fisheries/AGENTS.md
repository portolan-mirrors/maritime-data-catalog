# AGENTS.md — Fishing areas

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `fisheries/fao-major-fishing-areas` | FAO major fishing areas | CC-BY-4.0 | `open` | 370 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet` |
| `fisheries/ices-statistical-areas` | ICES statistical areas and rectangles | other | `open` | 66 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `fisheries/fao-major-fishing-areas`, not `fao-major-fishing-areas`.
