# Agent guide: OpenStreetMap water polygons

53,328 MultiPolygon rows, all with geometry: the water side of the OSM coastline,
cut into 1-degree pieces. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type), WKB in
OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. ODbL: credit
© OpenStreetMap contributors, and a database you derive from this one is ODbL too.

| File | Size | Rows |
|---|---:|---:|
| [`osm-water-polygons.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet) | 660.5 MB | 53,328 |
| [`osm-water-polygons-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet) | 825.5 MB | 874,383 |
| `osm-water-polygons.pmtiles` | 64.3 MB | — |

## Keys

| Column | Use |
|---|---|
| `polygon_id` | This catalog's row number, 1 to 53,328. Unique, never null, **stable within this release only** — the source has no identifier. Group a join result on it. |
| `chunk_x`, `chunk_y` | Source `x`, `y`: the integer lon/lat corner of the 1-degree cell the piece was clipped to. The pair is not unique (up to 28 rows share a cell). Use it to fetch one cell cheaply. |
| nothing else | There is no name, no sea id, no country, and no ISO code. Join to [marineregions-iho-sea-areas](../../maritime-zones/marineregions-iho-sea-areas/README.md) or the [EEZ](../../maritime-zones/marineregions-eez/README.md) collections to get those. |

## Quirks a query will hit

- **Duplicates near cell edges.** Neighbouring pieces overlap by a median
  2.4″ (0.074 km at the equator), so one position can match
  several rows: 200 of 200 points tested on a cell edge matched
  more than one (up to 3). Every recipe below aggregates per vessel rather
  than per matching row.
- **Use `osm-water-polygons-subdivided.parquet` for point-in-polygon.** The full file holds
  79,826,025 vertices and up to 761,719 in one row; the companion
  holds 874,383 parts of at most 256 vertices with the same
  keys, so the bbox statistics actually prune. Expect the same row to appear once per part
  only if your point sits in several parts, which cannot happen inside one piece.
- **"Not in water" is not "on land".** Lakes, reservoirs and rivers are out of scope
  (“This dataset only contains bodies of water bordered by ways tagged natural=coastline, it does not contain lakes, reservoirs, etc. tagged with natural=water etc.”). The complement of this collection is
  [osm-land-polygons](../osm-land-polygons/README.md), which is the land side of the same
  rings — and a point can be in neither, on an inland lake.
- **`area_km2` is a piece's area**, not a sea's, and it is derived here, not published.
- **Geometry is already split at +/-180.** 53,328 parts, 0
  straddling. Do not re-split it, and do not use the `_0_360` variant of anything else
  with it.
- **No temporal columns.** The release is the whole file's: see
  `maritime:source_release` in collection.json.

## The coastline, as a line layer

The registry entry for this collection folded in the former `osm-coastlines` collection,
because the coastline *is* the boundary of these polygons and the producer cuts both from
the same rings. `ST_Boundary` gives it, per piece:

```sql
INSTALL spatial; LOAD spatial;
SELECT polygon_id, ST_NPoints(ST_Boundary(geometry)) AS coastline_vertices
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet')
WHERE chunk_x = 4 AND chunk_y = 51          -- the Dutch and Belgian coast
ORDER BY coastline_vertices DESC
LIMIT 5;
```

Two warnings. A piece's boundary includes the three or four straight cell edges the
producer cut it on, which are not coast; drop them by intersecting with the cell interior
if you need a clean line. And for "how far is this vessel from the coast", do not measure
against this: use the pre-computed raster in
[nasa-dist2coast](../nasa-dist2coast/README.md), which is what that collection is for.

## Recipes (every one run against this build)

Flag vessel positions as at sea or not — the collection's whole job:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.05, 51.45),      -- off Zeebrugge, at sea
    (636092932, 55.10, 25.00),     -- Strait of Hormuz, at sea
    (111000001, 4.90, 52.37),      -- Amsterdam, inside the city: not sea
    (111000002, -87.60, 43.00))    -- Lake Michigan: not in this collection either
SELECT v.mmsi,
       count(w.polygon_id) > 0 AS at_sea,
       count(w.polygon_id)     AS matching_pieces
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet') w
  ON ST_Intersects(w.geometry, ST_Point(v.lon, v.lat))
GROUP BY v.mmsi
ORDER BY v.mmsi;
```

`matching_pieces` is 2 or more where a position sits in the overlap between neighbouring
cells; that is the duplicate quirk above, and `count(...) > 0` is immune to it.

One cell, cheaply, using the bbox column so the reader skips the rest of the file:

```sql
SELECT polygon_id, chunk_x, chunk_y, round(area_km2, 1) AS area_km2, vertex_count
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet')
WHERE bbox.xmin < 3.5 AND bbox.xmax > 2.5
  AND bbox.ymin < 51.5 AND bbox.ymax > 50.5
ORDER BY area_km2 DESC;
```

How much of the file is small pieces (the style's quintile bands, recomputed):

```sql
SELECT quantile_cont(area_km2, [0.2, 0.4, 0.6, 0.8]) AS size_band_edges_km2,
       count(*) AS rows,
       round(sum(area_km2)) AS total_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet');
```

Check the companion against the full file, which is how the build verifies it:

```sql
SELECT (SELECT count(DISTINCT polygon_id) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet')) AS pieces_in_companion,
       (SELECT count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet'))                   AS rows_in_full,
       (SELECT max(vertex_count) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet'))          AS max_part_vertices;
```

## Related collections

- [osm-land-polygons](../osm-land-polygons/README.md) — the land side of the same rings,
  same release, same licence. One of the two plus a negated test answers land/water; you
  rarely need both.
- [nasa-dist2coast](../nasa-dist2coast/README.md) — distance to the nearest coastline as a
  raster, for "how far offshore".
- [gebco-2025-grid](../gebco-2025-grid/README.md) — depth at a position.
- [maritime-zones/marineregions-iho-sea-areas](../../maritime-zones/marineregions-iho-sea-areas/README.md)
  — if what you wanted was the *name* of the sea.

## How this file was built

`tools/collections/build_osm-water-polygons.py` (with `tools/collections/osm_polygons.py` and
`tools/osmcommon.py`) downloads [`water-polygons-split-4326.zip`](https://osmdata.openstreetmap.de/download/water-polygons-split-4326.zip),
unpacks `water_polygons.shp`, and reads it with DuckDB's `ST_Read`. Geometry goes through
`ST_MakeValid` and `ST_CollectionExtract(..., 3)` (0 of
53,328 source rows were not valid), then

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

is the last writer, because GDAL 3.10 cannot write the Parquet-native `GEOMETRY` logical
type. `area_km2` is measured on `+proj=cea +lat_ts=30 +datum=WGS84 +units=m`. The companion is
`ST_Subdivide(geometry, 256)` dumped to one row per piece. Tiles:

```
tylertoo tiles osm-water-polygons.parquet osm-water-polygons.pmtiles --layer-name osm-water-polygons --max-zoom 8 --name "OpenStreetMap water polygons (oceans and seas)" --description "Oceans and seas as polygons, from OSM coastline ways assembled by OSMCoastline and cut into 1-degree chunks" --attribution "© OpenStreetMap contributors (ODbL), polygons by osmdata.openstreetmap.de" --spill-dir <tmp dir> --memory-limit 4000MB -f --min-zoom 0 --include-property polygon_id --include-property chunk_x --include-property chunk_y --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 430,392 B, z0 430,392 B.


The tiles stop at z8. This is a 1.5-million-vertex-per-degree coastline: at z14 the archive would be tens of gigabytes and the tiler hours, and nothing in the collection's job needs it, because the join is done against the GeoParquet rather than against tiles. z8 is about 600 m per pixel, enough to see which side of a coast a track is on at harbour scale; the producer's own simplified product is published for z0-z9 only. For finer work read the Parquet, or tile a bbox of it yourself with the command below and a larger `--max-zoom`.
