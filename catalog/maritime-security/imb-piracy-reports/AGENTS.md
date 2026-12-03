# AGENTS.md — maritime-security/imb-piracy-reports

## Overview

This collection carries **no data**. It documents the ICC IMB Piracy
Reporting Centre and links to its live map and reports, because ICC
Commercial Crime Services' terms reserve reproduction rights and grant no
public license over the content. There is no GeoParquet, no PMTiles and no
join key here.

## Accessing the data

You cannot query this collection with DuckDB or any other tool: there is no
`data` asset. To see current incidents, open the
[live piracy map](https://icc-ccs.org/map/) directly, or request a report
from the [Piracy Reporting Centre](https://icc-ccs.org/imb-piracy-reporting-centre-2/).

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

Do not scrape or bulk-download the live map: ICC CCS's terms reserve
reproduction rights, and no bulk-reuse grant was found on the site.

## Example queries

None: there is nothing to query. For a working join recipe against an open
piracy/incident point layer, see
[maritime-security/nga-asam/AGENTS.md](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/nga-asam/collection.json) once that
collection is built.

## Related collections

- [maritime-security/nga-asam](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/nga-asam/collection.json) — public-domain NGA
  Anti-Shipping Activity Messages; the catalog's actual joinable piracy and
  maritime-crime point layer.
- [maritime-security/recaap-incidents](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/recaap-incidents/collection.json) — the
  regional (Asia) counterpart to this global pointer, also link-only.
