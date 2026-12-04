# Agent guide: Exclusive Economic Zones (Marine Regions v12)

285 MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-eez/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-eez.parquet` | 103.3 MB | 285 |
| `marineregions-eez-subdivided.parquet` | 110.9 MB | 112,924 |
| `marineregions-eez.pmtiles` | 27.4 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-eez.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:eez`.


## Keys

| Column | Use |
|---|---|
| `mrgid` | The zone's Marine Regions identifier. Unique, never null, resolvable at `https://marineregions.org/mrgid/<mrgid>`. The key to join on. |
| `mrgid_eez` | Equal to `mrgid` on 285 of 285 rows in this layer; it is the column the 12 NM, 24 NM, internal-waters and archipelagic-waters collections use to point *at* this one. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of the territory and of the sovereign state. `iso3` is null on 34 rows. |
| `mrgid_ter1`, `mrgid_sov1` | Gazetteer ids of the territory and the sovereign, for joining to other Marine Regions products. |

## Quirks a query will hit

- A position can match several rows. 35
  overlapping claims and 21 joint regimes
  overlap their neighbours; `claimant_count > 1` on 56 rows.
- These polygons include the inner zones. “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” The precedence
  internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas should be applied across the sibling collections, not this one alone.
- The subdivided companion is the one for point-in-polygon joins. The full file has
  10,187,894 vertices; `marineregions-eez-subdivided.parquet` has 112,924 pieces of at most
  256 vertices with the same keys, so a bbox filter
  actually prunes. The companion repeats a zone's keys once per piece, so `DISTINCT` or
  `GROUP BY` on the key is needed after a join.
- `sovereign_group` is for legends only. It collapses 157 sovereigns
  into 9 plus `Other`. Analysis should use `sovereign1` or `sovereign_iso3`.
- `area_km2` is VLIZ's figure, not measured here, and differs from an equal-area
  measurement by 0.008% on the median row and 0.16% at the 90th percentile, with a worst row at 35.9%. An independent measurement can be computed where
  this matters.
- Zones are split at ±180°, so `ST_XMin`/`ST_XMax` of a row such as Russia span the
  world; filtering on parts rather than on the row bbox matters in that case.

## Recipes (every one run against this build)

Label a vessel position with the zone it is in, the usual join:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.05, 51.45),      -- off Zeebrugge
    (636092932, 55.10, 25.00),     -- Strait of Hormuz approaches
    (431000000, 141.50, 41.00),    -- off northern Honshu
    (503000000, 151.20, -34.00))   -- off Sydney
SELECT v.mmsi, z.geoname, z.pol_type, z.sovereign1, z.sovereign_iso3, z.mrgid
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez-subdivided.parquet') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Positions inside a contested area, where more than one state claims the water:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (412000000, 115.0, 12.0))
SELECT v.mmsi, count(*) AS claims,
       string_agg(DISTINCT z.sovereign1, ', ') AS claimed_by
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez-subdivided.parquet') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
GROUP BY 1;
```

The zones of one sovereign state, largest first:

```sql
SELECT geoname, mrgid, pol_type, iso_ter1, area_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez.parquet')
WHERE sovereign_iso3 = 'FRA'
ORDER BY area_km2 DESC;
```

How much of the world's EEZ area is contested:

```sql
SELECT pol_type, count(*) AS zones, sum(area_km2) AS km2,
       round(100.0 * sum(area_km2) / (SELECT sum(area_km2) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez.parquet')), 1) AS pct
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez.parquet')
GROUP BY 1 ORDER BY km2 DESC;
```

Check the subdivided companion against the full file, which is how the build verifies it:

```sql
SELECT (SELECT count(DISTINCT mrgid) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez-subdivided.parquet')) AS zones_in_companion,
       (SELECT count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez.parquet')) AS rows_in_full,
       (SELECT max(vertex_count) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/marineregions-eez-subdivided.parquet')) AS max_piece_vertices;
```

## How this file was built

`tools/collections/build_marineregions-eez.py` fetches the WFS layer
`MarineRegions:eez` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`; `OGR_GEOJSON_MAX_OBJ_SIZE=0`, because the Russian EEZ feature is
over GDAL's default per-feature size limit), repairs geometry with `ST_MakeValid` and
keeps the polygonal parts, derives `zone_kind`, `iso3`, `sovereign_iso3`,
`territory_class`, `sovereign_group`, `claimant_count` and `vertex_count`, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer, because GDAL 3.10 cannot write the Parquet-native geometry type. The
companion is `ST_Subdivide(geometry, 256)` dumped to one
row per piece. Tiles:

```
tylertoo tiles marineregions-eez.parquet marineregions-eez.pmtiles --layer-name marineregions-eez --max-zoom 8 --name "Exclusive Economic Zones (200 NM), Marine Regions v12" --description "EEZ polygons of the world, version 12, from the VLIZ Maritime Boundaries Geodatabase" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property mrgid --include-property geoname --include-property zone_kind --include-property pol_type --include-property territory1 --include-property iso_ter1 --include-property iso3 --include-property sovereign1 --include-property iso_sov1 --include-property sovereign_iso3 --include-property sovereign_group --include-property territory_class --include-property claimant_count --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 40,282 B, z0 35,389 B.
