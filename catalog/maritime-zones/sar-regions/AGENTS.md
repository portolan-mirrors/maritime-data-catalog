# AGENTS.md — maritime-zones/sar-regions

## Overview

This collection carries **no data**. It documents an AMSA/IMO ArcGIS
Feature Service of search and rescue (SAR) regions and links to it,
because no license text could be found for the underlying polygons. There
is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

You cannot query this collection with DuckDB or any other tool: there is no
`data` asset in this catalog. The source is a public ArcGIS REST endpoint
you can query yourself:

```
https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer/2/query?where=1=1&outFields=*&f=geojson
```

Querying the producer's own endpoint directly is not the same as this
catalog redistributing a copy; whether *your* reuse of the result is
permitted is between you and AMSA/IMO.

## Schema & field notes

None in this catalog. The source layer carries one attribute field,
`Name`, plus `OBJECTID` and `GlobalID`.

## Data quality & usage notes

The layer's reported extent (-180 to 180 lon, -89.99 to 3.49 lat) shows it
holds only Southern Hemisphere RCC regions: do not treat 7 features as a
complete world partition of SAR regions.

## Example queries

None: this catalog holds no data to query. There is no open alternative
collection for SAR regions in this registry.

## Related collections

None open in this catalog for this question; see HANDOFF.md for the
registry's own note that no substitute exists.
