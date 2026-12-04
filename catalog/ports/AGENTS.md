# AGENTS.md — Ports, harbours and anchorages

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `ports/port-approaches` | Port approaches: berth, anchorage and fairway partition | ODbL-1.0 | `share-alike` | 29,793 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/port-approaches.parquet` |
| `ports/marinecadastre-anchorage-areas` | Anchorage areas in US waters (MarineCadastre, 33 CFR 110) | other | `open` | 679 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet` |
| `ports/osm-harbours` | OpenStreetMap harbours, ports, anchorages and marinas | ODbL-1.0 | `share-alike` | 49,558 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet` |
| `ports/imf-portwatch-ports` | IMF PortWatch ports database | other | `link-only` | — | none (link-only) |
| `ports/un-locode` | UN/LOCODE locations | other | `share-alike` | 116,095 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet` |
| `ports/marinecadastre-pilot-boarding-areas` | Pilot boarding areas in US waters (MarineCadastre) | other | `open` | 168 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `ports/port-approaches`, not `port-approaches`.
