# AGENTS.md: ports/imf-portwatch-ports

## Overview

This collection carries no data. It documents the IMF PortWatch ports
database and links to its public FeatureServer, because the IMF's
copyright terms require written permission for systematic copying or
downloading. There is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection has no `data` asset, so DuckDB and other query tools have
nothing to read here. The source is a public ArcGIS REST endpoint that can
be queried directly, under the IMF's terms:

```
https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0/query?where=1=1&outFields=*&f=geojson
```

Querying the producer's endpoint directly differs from this catalog
redistributing a copy. Whether a particular reuse of the results needs IMF
permission is a question for the IMF, not something this documentation
settles.

## Schema & field notes

None in this catalog. The source layer's own columns include `portid`,
`portname`, `country`, `ISO3`, `LOCODE`, vessel counts by ship type, and
`industry_top1`-`industry_top3` with import/export shares (per the
dossier; not independently re-verified field-by-field this session).

## Data quality & usage notes

Row count (2,071) was verified live via `returnCountOnly=true` on
2026-12-03; re-verify before relying on it, since PortWatch updates
continuously per its own release cadence.

## Example queries

None: this catalog holds no data to query. For a working join recipe
against an open global ports point layer, see
[ports/nga-world-port-index/AGENTS.md](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/nga-world-port-index/collection.json) once
that collection is built.

## Related collections

- [ports/nga-world-port-index](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/nga-world-port-index/collection.json): public-domain
  NGA World Port Index, the catalog's actual joinable global ports point
  layer.
- [ports/un-locode](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/collection.json): UN/LOCODE codes, for resolving an
  AIS Message 5 destination string to a location.
