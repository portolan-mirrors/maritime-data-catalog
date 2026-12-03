# Agent guide: NOAA submarine cables (US)

One row per charted submarine cable corridor polygon in US waters (2,816 rows, all with geometry, all
reaching the tiles). NOAA Office for Coastal Management, data through 2024-09-30. GeoParquet, WKB
MultiPolygon geometry in OGC:CRS84 (reprojected from the source NAD83/EPSG:4269 with `ST_Transform`, run
through `ST_MakeValid`), a `bbox` covering column, Hilbert-sorted, zstd. Public domain (US Government work).

**Geometry correction**: this product is polygon, not line as docs/research/cables.md and the prior registry
entry stated; see README "Correction to this product's documented geometry type".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet`
Subdivided companion (point-in-polygon joins): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us-subdivided.parquet`

## Keys

| Column | Use |
|---|---|
| `objectid` | The GeoPackage's own FID. Unique in the plain file; **repeated** in the subdivided file (group by it to reassemble one corridor). |
| `region` | Always populated; 7 values, see README. |
| `status`, `owner`, `cable_system`, `short_name` | Sparse; most rows are null (see README "What a row is"). |

## Quirks a query will hit

- Most rows have no `short_name`, `cable_system` or `owner`: filter on `has_identity` before assuming a row
  is identifiable by name.
- `status` is null on 2,411 of 2,816 rows; treat null as "not reported", not "inactive".
- A polygon here is a charted *corridor*, not the cable's exact route; do not treat `ST_Intersects` against
  this layer as proof a vessel crossed the cable itself, only the charted area around it.
- One row (`short_name = 'JUS'`) crosses the antimeridian as a multi-part MultiPolygon; a naive bbox filter
  across ±180 needs to handle it like any other antimeridian-spanning feature.

## Recipes (all tested against this release)

Is a point inside a charted cable corridor (point-in-polygon; use the subdivided file so a bad index does
not force a full scan of the largest corridors):

```sql
INSTALL spatial; LOAD spatial;
SELECT objectid, coalesce(short_name, cable_system, 'unnamed corridor') AS label, region, status
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us-subdivided.parquet')
WHERE ST_Intersects(geometry, ST_Point(-79.70397575549998, 26.709839559000045))
LIMIT 5;
```

Count of corridors by region and status:

```sql
SELECT region, coalesce(status, 'not stated') AS status, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet')
GROUP BY 1, 2 ORDER BY 1, n DESC;
```

Named cable systems only (identity check):

```sql
SELECT short_name, cable_system, owner, region
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet')
WHERE has_identity
ORDER BY cable_system
LIMIT 20;
```

Rows whose geometry was split in the subdivided file (`objectid` repeats):

```sql
SELECT objectid, coalesce(short_name, cable_system) AS label, count(*) AS parts
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us-subdivided.parquet')
GROUP BY 1, 2
HAVING count(*) > 1
ORDER BY parts DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_noaa-submarine-cables-us.py` downloads `https://marinecadastre.gov/downloads/data/mc/SubmarineCable.zip`, reads the GeoPackage with DuckDB
spatial, reprojects with `ST_Transform(spatial, 'EPSG:4269', 'EPSG:4326')`, runs `ST_MakeValid`, then
`gpio sort hilbert --add-bbox --compression zstd`. The subdivided companion splits every polygon over
1,000 vertices with a recursive quadrant split (shapely, 256 vertices
per part target) before the same `gpio sort`. Tiles:

```
tylertoo tiles noaa-submarine-cables-us.parquet noaa-submarine-cables-us.pmtiles --layer-name noaa-submarine-cables-us --max-zoom 10 --name "NOAA submarine cables (US)" --description "NOAA Office for Coastal Management charted submarine cable corridors in US waters" --attribution "NOAA Office for Coastal Management (OCM), Submarine Cables, MarineCadastre.gov" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --include-property objectid --include-property short_name --include-property cable_system --include-property owner --include-property status --include-property region --include-property has_identity
```

Tiles cover z0-z10; the largest z0 tile is 1,036 bytes.
