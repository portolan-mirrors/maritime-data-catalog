# Agent guide: OpenStreetMap land polygons

877,326 MultiPolygon rows, all with geometry: the land side of the OSM coastline, cut
into 1-degree pieces. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type), WKB in
OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. ODbL: credit
© OpenStreetMap contributors, and a database you derive from this one is ODbL too.

| File | Size | Rows |
|---|---:|---:|
| [`osm-land-polygons.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet) | 704.4 MB | 877,326 |
| [`osm-land-polygons-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet) | 883.2 MB | 1,379,413 |
| `osm-land-polygons.pmtiles` | 80.8 MB | — |

## Keys

| Column | Use |
|---|---|
| `polygon_id` | This catalog's row number, 1 to 877,326. Unique, never null, **stable within this release only**. |
| `chunk_x`, `chunk_y` | Source `x`, `y`: the integer lon/lat corner of the 1-degree cell. Not unique (up to 17,434 rows per cell). The cheap way to read one cell. |
| nothing else | No name, no country, no ISO code. For those, join to a boundary collection. |

## Quirks a query will hit

- **This is the complement of [osm-water-polygons](../osm-water-polygons/README.md)**, from
  the same rings. Do not compute an at-sea flag from both and expect them to partition the
  world: inland water is in neither, and the overlapping cell margins put a sliver in both.
- **Duplicates near cell edges**: neighbouring pieces overlap by a median
  2.8″ (0.088 km at the equator). 200 of
  200 points tested on a cell edge matched more than one row (up to
  3). Aggregate per vessel, not per matching row.
- **Use `osm-land-polygons-subdivided.parquet` for point-in-polygon.** The full file holds 79,765,165
  vertices and up to 161,314 in one row; the companion holds
  1,379,413 parts of at most 256 vertices with the same keys.
- **877,326 rows, median area 0.0014 km².** Most rows are islets;
  weight by `area_km2` if you are summarising.
- **Already split at +/-180** (877,326 parts, 0 straddling).
- **No temporal columns.** The release is the whole file's: `maritime:source_release` in
  collection.json.

## Recipes (every one run against this build)

Is a position on land? The inverse of the water test, and the reason this file exists:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (111000001, 4.90, 52.37),      -- central Amsterdam: on land
    (205521000, 3.05, 51.45),      -- off Zeebrugge: not on land
    (636092932, 55.10, 25.00))     -- Strait of Hormuz: not on land
SELECT v.mmsi,
       count(l.polygon_id) > 0 AS on_land,
       count(l.polygon_id)     AS matching_pieces
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet') l
  ON ST_Intersects(l.geometry, ST_Point(v.lon, v.lat))
GROUP BY v.mmsi
ORDER BY v.mmsi;
```

The honest three-way answer, land / sea / neither, which needs both collections and is the
reason the catalog publishes this one at all:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (111000001, 4.90, 52.37),      -- Amsterdam: land
    (205521000, 3.05, 51.45),      -- off Zeebrugge: sea
    (111000002, -87.60, 43.00))    -- Lake Michigan: neither
SELECT v.mmsi,
       EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet') l
               WHERE ST_Intersects(l.geometry, ST_Point(v.lon, v.lat))) AS on_land,
       EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet') w
               WHERE ST_Intersects(w.geometry, ST_Point(v.lon, v.lat))) AS at_sea
FROM vessels v
ORDER BY v.mmsi;
```

One cell, cheaply, through the bbox column:

```sql
SELECT polygon_id, chunk_x, chunk_y, round(area_km2, 3) AS area_km2, vertex_count
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet')
WHERE bbox.xmin < 4.5 AND bbox.xmax > 3.5
  AND bbox.ymin < 52.5 AND bbox.ymax > 51.5
ORDER BY area_km2 DESC
LIMIT 10;
```

The coastline as a line layer, per piece (its cell edges are in there too, and are not
coast — see the water collection's agent guide for the caveat):

```sql
INSTALL spatial; LOAD spatial;
SELECT polygon_id, ST_NPoints(ST_Boundary(geometry)) AS boundary_vertices
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet')
WHERE chunk_x = 4 AND chunk_y = 51
ORDER BY boundary_vertices DESC
LIMIT 5;
```

Check the companion against the full file, which is how the build verifies it:

```sql
SELECT (SELECT count(DISTINCT polygon_id) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet')) AS pieces_in_companion,
       (SELECT count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet'))                   AS rows_in_full,
       (SELECT max(vertex_count) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet'))          AS max_part_vertices;
```

## Related collections

- [osm-water-polygons](../osm-water-polygons/README.md) — the sea side of the same rings.
- [nasa-dist2coast](../nasa-dist2coast/README.md) — distance to the nearest coastline.
- [gebco-2025-grid](../gebco-2025-grid/README.md) — depth, and elevation on land.

## How this file was built

`tools/collections/build_osm-land-polygons.py` (with `tools/collections/osm_polygons.py` and
`tools/osmcommon.py`) downloads [`land-polygons-split-4326.zip`](https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip),
unpacks `land_polygons.shp`, and reads it with DuckDB's `ST_Read`. Geometry goes through
`ST_MakeValid` and `ST_CollectionExtract(..., 3)` (0 of
877,326 source rows were not valid), then

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

is the last writer, because GDAL 3.10 cannot write the Parquet-native `GEOMETRY` logical
type. `area_km2` is measured on `+proj=cea +lat_ts=30 +datum=WGS84 +units=m`. The companion is
`ST_Subdivide(geometry, 256)` dumped to one row per piece. Tiles:

```
tylertoo tiles osm-land-polygons.parquet osm-land-polygons.pmtiles --layer-name osm-land-polygons --max-zoom 8 --name "OpenStreetMap land polygons (continents and islands)" --description "Continents and islands as polygons, from OSM coastline ways assembled by OSMCoastline and cut into 1-degree chunks" --attribution "© OpenStreetMap contributors (ODbL), polygons by osmdata.openstreetmap.de" --spill-dir <tmp dir> --memory-limit 4000MB -f --min-zoom 0 --include-property polygon_id --include-property chunk_x --include-property chunk_y --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 405,928 B, z0 405,928 B.


The tiles stop at z8, for the same reason as the water collection: the full coastline at z14 would be a tens-of-gigabytes archive that nothing in this collection's job needs, since the land/water test runs against the GeoParquet. z8 is about 600 m per pixel. The producer publishes a simplified variant for z0-z9 only; for finer tiles, re-tile a bbox of the Parquet with the command below and a larger `--max-zoom`.
