# AGENTS.md — Offshore infrastructure

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `infrastructure/noaa-submarine-cables-us` | NOAA submarine cables (US waters) | other | `open` | 2,816 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet` |
| `infrastructure/emodnet-telecom-cables` | Subsea telecommunication cables in European waters (EMODnet Human Activities) | CC-BY-4.0 | `open` | 756 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet` |
| `infrastructure/emodnet-power-cables` | Subsea power cables in European waters (EMODnet Human Activities) | CC-BY-4.0 | `open` | 1,149 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet` |
| `infrastructure/offshore-structures` | Offshore structures, deduplicated across sources | CC-BY-4.0 | `open` | 82,610 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet` |
| `infrastructure/noaa-wrecks-obstructions` | Charted wrecks and obstructions in US waters (NOAA ENC Direct) | CC0-1.0 | `open` | 72,445 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet` |
| `infrastructure/boem-gom-platforms` | Oil and gas platforms, Gulf of Mexico OCS (BSEE/BOEM) | other | `open` | 7,317 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet` |
| `infrastructure/boem-gom-pipelines` | Offshore pipelines, Gulf of Mexico OCS (BSEE/BOEM) | other | `open` | 15,592 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet` |
| `infrastructure/emodnet-wind-farms` | Offshore wind farms in European seas (EMODnet Human Activities) | CC-BY-4.0 | `open` | 1,231 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet` |
| `infrastructure/emodnet-oil-gas-installations` | Offshore oil and gas installations in European seas (EMODnet Human Activities) | CC-BY-4.0 | `open` | 1,617 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet` |
| `infrastructure/gem-offshore-wind-and-fields-link` | Global Energy Monitor offshore wind and oil/gas fields (served by the sibling catalog) | CC-BY-4.0 | `open` | — | `https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.parquet` |
| `infrastructure/boem-wind-lease-areas` | Offshore wind lease areas, US Outer Continental Shelf (BOEM) | other | `open` | 52 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `infrastructure/noaa-submarine-cables-us`, not `noaa-submarine-cables-us`.
