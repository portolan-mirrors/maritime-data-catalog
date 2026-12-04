# AGENTS.md — Maritime security

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `maritime-security/imb-piracy-reports` | ICC IMB Piracy Reporting Centre incident reports | other | `link-only` | — | none (link-only) |
| `maritime-security/recaap-incidents` | ReCAAP ISC piracy and armed robbery incident reports | other | `link-only` | — | none (link-only) |
| `maritime-security/marinecadastre-danger-zones-restricted-areas` | Danger zones and restricted areas in US waters (33 CFR 334) | other | `open` | 422 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `maritime-security/imb-piracy-reports`, not `imb-piracy-reports`.
