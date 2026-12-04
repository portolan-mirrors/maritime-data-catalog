# AGENTS.md — protected-areas/ramsar-sites

## Overview

This collection carries **no data**. It documents the Ramsar Sites
Information Service and links to it, because the licence page could not be
read this session (it is Cloudflare-gated against automated fetch) and the
RSIS site itself returned a server error on re-check. There is no
GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset. The licence should be read directly in a browser at
[ramsar.org/licence-information](https://www.ramsar.org/licence-information)
before anything is downloaded from
[rsis.ramsar.org](https://rsis.ramsar.org/ris-search/).

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

The licence should not be assumed to permit redistribution: it has not
been read by a human this session. It needs verification before a mirror
is built.

## Example queries

None: there is nothing to query. For a working join recipe against an open
protected-area polygon layer, see
[protected-areas/protectedseas-navigator/AGENTS.md](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/protectedseas-navigator/collection.json)
once that collection is built.

## Related collections

- [protected-areas/protectedseas-navigator](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/protectedseas-navigator/collection.json):
  open MPA polygons that overlap many coastal Ramsar sites.
- [protected-areas/osm-protected-areas](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/osm-protected-areas/collection.json):
  OpenStreetMap-tagged protected areas, including some Ramsar sites.
