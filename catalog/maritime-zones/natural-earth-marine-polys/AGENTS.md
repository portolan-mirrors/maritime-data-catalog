# Agent guide: Natural Earth marine polygons

One row per named marine area (306 rows, all with geometry, all reaching the tiles). Natural Earth
5.1.0, 1:10m physical vectors. GeoParquet, WKB Polygon/MultiPolygon geometry in OGC:CRS84 (longitude,
latitude; the shapefile is EPSG:4326 so no reprojection), run through `ST_MakeValid`, a `bbox` covering
column, Hilbert-sorted, zstd. Public domain.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet`
Subdivided companion (point-in-polygon joins): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys-subdivided.parquet`

## Keys

| Column | Use |
|---|---|
| `ne_id` | Natural Earth's stable id. Unique in the plain file; **repeated** in the subdivided file (group by it to reassemble one feature). |
| `wikidataid` | Wikidata QID (271 of 306 rows). |
| `featurecla` | ocean/sea/gulf/bay/... category; see README for the full list. |

## Quirks a query will hit

- `scalerank`, `min_label`, `max_label` are undocumented by the producer; do not build logic on a stated
  meaning, only on the observed behaviour in the README.
- `name` is null on 11 rows; fall back to `label`, then `namealt` (README "Naming columns").
- The Arctic Ocean and Southern Ocean rows are single rings that touch both -180 and 180 longitude by
  design (they encircle a pole); a naive bbox filter across the antimeridian will miss or double-count them
  unless it treats `bbox.xmin = -180 AND bbox.xmax = 180` as "spans everything in longitude", not as a bug.
- This layer is 1:10m generalised: do not use it as a legal sea-boundary source.

## Recipes (all tested against this release)

Which named sea area is a point in (point-in-polygon; use the subdivided file so a bad index does not force
a full scan):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, featurecla
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys-subdivided.parquet')
WHERE ST_Intersects(geometry, ST_Point(140.0, 35.0))
LIMIT 1;
```

Count of rows by feature class:

```sql
SELECT featurecla, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet')
GROUP BY 1 ORDER BY n DESC;
```

Named seas with no stated name at all (fallback check):

```sql
SELECT ne_id, featurecla, name, label, namealt
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet')
WHERE name IS NULL AND label IS NULL AND namealt IS NULL;
```

Rows whose geometry was split in the subdivided file (`ne_id` repeats):

```sql
SELECT ne_id, name, count(*) AS parts
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys-subdivided.parquet')
GROUP BY 1, 2
HAVING count(*) > 1
ORDER BY parts DESC;
```

## How this file was built

`tools/collections/build_natural-earth-marine-polys.py` downloads `https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_geography_marine_polys.zip`, reads the shapefile with DuckDB
spatial, runs `ST_MakeValid`, then `gpio sort hilbert --add-bbox --compression zstd`. The subdivided
companion splits every polygon over 1,000 vertices with a recursive quadrant split (shapely,
256 vertices per part target) before the same `gpio sort`. Tiles:

```
tylertoo tiles natural-earth-marine-polys.parquet natural-earth-marine-polys.pmtiles --layer-name natural-earth-marine-polys --max-zoom 8 --name "Natural Earth marine polygons" --description "Natural Earth 1:10m named seas, gulfs, bays, straits and oceans" --attribution "Made with Natural Earth (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --include-property ne_id --include-property featurecla --include-property name --include-property namealt --include-property label --include-property scalerank --include-property wikidataid
```

Tiles cover z0-z8; the largest z0 tile is 20,913 bytes.
