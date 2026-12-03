# AGENTS.md — maritime-security/recaap-incidents

## Overview

This collection carries **no data**. It documents ReCAAP ISC's incident
reports and links to its reports page, because ReCAAP ISC's terms reserve
rights and grant no public license over report content. There is no
GeoParquet, no PMTiles and no join key here.

## Accessing the data

You cannot query this collection with DuckDB or any other tool: there is no
`data` asset. To see current incidents, open ReCAAP ISC's
[reports page](https://www.recaap.org/reports) directly and read the PDF
for the period you need.

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

Reports are PDF text, not a queryable dataset, and cover Asia only. Do not
digitize and redistribute report content without ReCAAP ISC's permission.

## Example queries

None: there is nothing to query. For a working join recipe against an open
piracy/incident point layer, see
[maritime-security/nga-asam/AGENTS.md](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/nga-asam/collection.json) once that
collection is built.

## Related collections

- [maritime-security/nga-asam](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/nga-asam/collection.json) — public-domain NGA
  Anti-Shipping Activity Messages; the catalog's actual joinable piracy and
  maritime-crime point layer.
- [maritime-security/imb-piracy-reports](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/imb-piracy-reports/collection.json) — the
  global counterpart to this regional pointer, also link-only.
