# Agent guide: GEBCO undersea feature names

One row per named seafloor feature in the
[IHO-IOC GEBCO Gazetteer of Undersea Feature Names](https://www.gebco.net/data-products/undersea-feature-names) (SCUFN)
(2,645 rows, retrieved from the [Undersea Features FeatureServer](https://services2.arcgis.com/C8EMgrsFcRFL6LrL/ArcGIS/rest/services/Undersea_Features/FeatureServer) layer 0 on the
date in this file's `updated` field). GeoParquet, WKB MultiPoint geometry in OGC:CRS84 (the service
reports EPSG:4326, longitude/latitude; no reprojection), run through `ST_MakeValid`, a `bbox` covering
column, Hilbert-sorted, zstd. Citation required, no formal license stated (see README).

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet`

## Keys

| Column | Use |
|---|---|
| `feature_id` | The FeatureServer's own id; unique in this snapshot, this collection's key. |
| `name` | SCUFN's ratified name; not unique (187 repeat(s)). |
| `feature_class` | Derived, normalised `type`; use for a readable legend, not for exact producer vocabulary (see README). |

## Quirks a query will hit

- Geometry is MultiPoint, not Point: 83 of 2,645 rows carry more than one vertex.
  `ST_Centroid(geometry)` collapses a row to a single point for a nearest-feature join; for the 1-point rows
  this is the point itself.
- This is a point gazetteer, not a coverage raster: a "nearest named feature" answer can legitimately be
  tens or hundreds of kilometres away in open ocean with no named feature nearby. Always report the
  distance, never just the name.
- `type` is free text (59 values); `feature_class` is this catalog's own normalisation, not an
  official decode (see README "Feature type").

## Recipes (all tested against this release)

Nearest named undersea feature to a point, with distance in kilometres (DuckDB spatial's
`ST_Distance_Sphere` takes (latitude, longitude), the opposite of the stored (longitude, latitude) order,
so the geometry is flipped and collapsed to its centroid first):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, type, feature_class,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Centroid(geometry)), ST_Point(35.0, 140.0)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet')
ORDER BY km
LIMIT 5;
```

Count of named features by class:

```sql
SELECT feature_class, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet')
GROUP BY 1 ORDER BY n DESC
LIMIT 10;
```

Features mapped with more than one point (chains):

```sql
SELECT name, type, point_count
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet')
WHERE is_multi_point
ORDER BY point_count DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_gebco-undersea-feature-names.py` pages the FeatureServer's `/0/query` endpoint
(2,000 features per page, `resultOffset`/`resultRecordCount`) to GeoJSON, reads every page with DuckDB
spatial `ST_Read`, normalises `type` into `feature_class`, derives `point_count` and `is_multi_point` from
`ST_NPoints`, runs `ST_MakeValid`, then `gpio sort hilbert --add-bbox --compression zstd`. Tiles:

```
(skipped)
```

Tiles cover z0-z10; the largest z0 tile is 0 bytes.
