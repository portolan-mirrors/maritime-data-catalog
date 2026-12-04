# Agent guide: High seas (Marine Regions v2)

This collection holds one row, a MultiPolygon of 21 parts and
503,180 vertices. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type), WKB
in OGC:CRS84, a `bbox` covering column, zstd. CC BY 4.0: attribute
[VLIZ](https://www.marineregions.org/).

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-high-seas/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-high-seas.parquet` | 6.5 MB | 1 |
| `marineregions-high-seas-subdivided.parquet` | 6.7 MB | 4,436 |
| `marineregions-high-seas.pmtiles` | 2.6 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-high-seas/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-high-seas.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:high_seas`.


## Keys

| Column | Use |
|---|---|
| `mrgid` | 63203, the only value. Resolvable at `https://marineregions.org/mrgid/63203`. |
| `zone_kind` | Constant `high_seas`, the vocabulary `derived/maritime-zones-lookup` uses. |

There is nothing else to key on: this collection carries no country, no sovereign and no
ISO code, because the high seas have none.

## Quirks a query will hit

- This collection holds one row of 503,180 vertices. `read_parquet` plus
  `ST_Intersects` against this file reads the entire geometry for every probe. Use
  `marineregions-high-seas-subdivided.parquet` (4,436 pieces of at most
  256 vertices) or, better, the anti-join below.
- The row's bbox is the world, so a bbox filter prunes nothing here.
- This polygon is the complement of version 11 EEZs, while
  `marineregions-eez` is version 12 ([methodology](https://marineregions.org/eezmethodology.php)). Near an outer
  limit the two can disagree by a sliver. Prefer the anti-join when the answer must be
  consistent with the EEZ collection.
- The high seas are not contiguous: 21 parts, including enclaves fully
  surrounded by EEZ. Do not assume a single outer ring.
- No categorical column exists, so no `match` or `step` style and no legend. The
  three shipped styles differ only in opacity and stroke, and say so.

## Recipes (every one run against this build)

The cheap, version-consistent test: a position is on the high seas when it matches no
EEZ. This is the recommended form.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (636092932, -30.00, 20.00),    -- mid-Atlantic
    (205521000, 3.05, 51.45),      -- Belgian EEZ, so not high seas
    (273000000, 149.49, 53.21),    -- the Peanut Hole, an enclave in the Sea of Okhotsk
    (257000000, 2.00, 68.00))      -- the Banana Hole, an enclave in the Norwegian Sea
SELECT v.mmsi, v.lon, v.lat,
       count(z.mrgid) = 0 AS on_high_seas,
       coalesce(string_agg(DISTINCT z.sovereign1, ', '), '(none)') AS eez_of
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez-subdivided.parquet') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
GROUP BY 1, 2, 3 ORDER BY 1;
```

The direct join, against the subdivided companion:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (636092932, -30.00, 20.00))
SELECT v.mmsi, h.name, h.zone_kind, h.mrgid
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-high-seas/marineregions-high-seas-subdivided.parquet') h
  ON ST_Intersects(h.geometry, ST_Point(v.lon, v.lat));
```

The whole collection, which is one row:

```sql
SELECT mrgid, name, zone_kind, area_km2, part_count, vertex_count
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-high-seas/marineregions-high-seas.parquet');
```

The enclaves, smallest first, are the parts of the high seas worth knowing about:

```sql
INSTALL spatial; LOAD spatial;
SELECT round(ST_XMin(g), 2) AS xmin, round(ST_XMax(g), 2) AS xmax,
       round(ST_YMin(g), 2) AS ymin, round(ST_YMax(g), 2) AS ymax,
       ST_NPoints(g) AS vertices,
       round(ST_Area(ST_Transform(g, 'OGC:CRS84',
             '+proj=cea +lat_ts=30 +datum=WGS84 +units=m')) / 1e6) AS km2
FROM (SELECT UNNEST(ST_Dump(geometry)).geom AS g FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-high-seas/marineregions-high-seas.parquet'))
ORDER BY km2 LIMIT 12;
```

## How this file was built

`tools/collections/build_marineregions-high-seas.py` fetches the WFS layer
`MarineRegions:high_seas` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`), repairs the invalid source geometry with `ST_MakeValid` and keeps
the polygonal parts, derives `zone_kind`, `part_count` and `vertex_count`, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer (GDAL 3.10 cannot write the Parquet-native geometry type). The
companion is `ST_Subdivide(geometry, 256)` dumped to one
row per piece. Tiles:

```
tylertoo tiles marineregions-high-seas.parquet marineregions-high-seas.pmtiles --layer-name marineregions-high-seas --max-zoom 8 --name "High Seas, Marine Regions v2" --description "The high seas: the single global polygon of water outside every EEZ, version 2 of the VLIZ Maritime Boundaries Geodatabase" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property mrgid --include-property name --include-property zone_kind --include-property area_km2 --include-property part_count --include-property vertex_count
```

Tile stats: z0-8, largest tile 3,434 B, z0 3,434 B.
