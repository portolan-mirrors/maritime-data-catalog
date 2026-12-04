# AGENTS.md — Coast and bathymetry

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/catalog.json`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `coast-bathymetry/osm-water-polygons` | OpenStreetMap water polygons (oceans and seas) | ODbL-1.0 | `share-alike` | 53,328 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet` |
| `coast-bathymetry/osm-land-polygons` | OpenStreetMap land polygons (continents and islands) | ODbL-1.0 | `share-alike` | 877,326 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet` |
| `coast-bathymetry/nasa-dist2coast` | Distance to the nearest coastline (NASA OBPG, 0.01 degree) | other | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif` |
| `coast-bathymetry/gebco-2025-grid` | GEBCO 2025 global bathymetry and elevation grid (15 arc-second) | other | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif` |
| `coast-bathymetry/gebco-undersea-feature-names` | GEBCO undersea feature names (SCUFN gazetteer) | other | `open` | 2,645 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet` |
| `coast-bathymetry/depth-bands` | Depth bands: polygonized isobaths from GEBCO | other | `open` | 148,477 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.parquet` |
| `coast-bathymetry/distance-fields` | Distance fields: multi-band distance and depth raster | CC-BY-4.0 | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `coast-bathymetry/osm-water-polygons`, not `osm-water-polygons`.
