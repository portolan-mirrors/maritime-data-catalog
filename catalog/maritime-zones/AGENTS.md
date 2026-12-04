# AGENTS.md — Maritime zones

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `maritime-zones/natural-earth-marine-polys` | Natural Earth marine polygons (1:10m) | other | `open` | 306 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet` |
| `maritime-zones/marineregions-eez` | Exclusive Economic Zones (200 NM), Marine Regions v12 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-territorial-sea-12nm` | Territorial Seas (12 NM), Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-contiguous-zone-24nm` | Contiguous Zones (24 NM), Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-internal-waters` | Internal Waters, Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-archipelagic-waters` | Archipelagic Waters, Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-high-seas` | High Seas, Marine Regions v2 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-eez-boundaries` | Maritime Boundaries (EEZ boundary lines), Marine Regions v12 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-iho-sea-areas` | IHO Sea Areas (Marine Regions) | CC-BY-NC-SA-4.0 | `link-only` | — | none (link-only) |
| `maritime-zones/sar-regions` | Search and Rescue Regions (AMSA/IMO) | other | `link-only` | — | none (link-only) |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `maritime-zones/natural-earth-marine-polys`, not `natural-earth-marine-polys`.
