# AGENTS.md — Marine protected areas

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `protected-areas/ramsar-sites` | Ramsar Sites Information Service | other | `link-only` | — | none (link-only) |
| `protected-areas/wdpa-marine` | World Database on Protected Areas (WDPA) — marine subset | other | `link-only` | — | none (link-only) |
| `protected-areas/noaa-mpa-inventory` | Marine protected areas in US waters (NOAA MPA Inventory) | LicenseRef-US-Gov-Public-Domain | `open` | 981 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet` |
| `protected-areas/eea-natura2000-marine` | Marine and coastal Natura 2000 sites (EEA, end 2024) | CC-BY-4.0 | `open` | 4,418 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `protected-areas/ramsar-sites`, not `ramsar-sites`.
