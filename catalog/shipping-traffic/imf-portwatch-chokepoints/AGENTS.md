# AGENTS.md — shipping-traffic/imf-portwatch-chokepoints

## Overview

This collection carries no data. It documents the IMF PortWatch
chokepoints database and links to its public FeatureServer, because the
IMF's copyright terms require written permission for systematic copying or
downloading. There is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset in this catalog. The source is a public ArcGIS REST
endpoint that can be queried directly, under the IMF's terms:

```
https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0/query?where=1=1&outFields=*&f=geojson
```

Querying the producer's own endpoint directly is not the same as this
catalog redistributing a copy. Whether a particular reuse of the result
needs IMF permission is a separate question for the querier to resolve
with the IMF.

## Schema & field notes

None in this catalog. The source layer shares the ports item's schema:
`portid`/`portname` (here, the chokepoint's id/name), vessel counts by ship
type, and trade-share columns.

## Data quality & usage notes

Row count (28) was verified live via `returnCountOnly=true` on 2026-12-03;
re-verify before relying on it. There is no open substitute dataset in this
registry for named global chokepoints.

## Example queries

None: this catalog holds no data to query, and no open chokepoint layer
exists elsewhere in the registry to redirect to.

## Related collections

None open in this catalog for this specific question. See
`shipping-traffic/worldbank-shipping-traffic-density` for a traffic-density
raster (a different kind of answer) and `ports/imf-portwatch-ports` for the
companion link-only pointer to the ports side of the same producer.
