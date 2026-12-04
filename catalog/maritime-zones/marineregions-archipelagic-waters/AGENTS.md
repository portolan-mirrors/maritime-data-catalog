# Agent guide: Archipelagic waters (Marine Regions v4)

23 MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute [VLIZ](https://www.marineregions.org/).

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-archipelagic-waters/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-archipelagic-waters.parquet` | 24.4 MB | 23 |
| `marineregions-archipelagic-waters-subdivided.parquet` | 25.5 MB | 22,951 |
| `marineregions-archipelagic-waters.pmtiles` | 2.7 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-archipelagic-waters/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-archipelagic-waters.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:eez_archipelagic_waters`.


## Keys

| Column | Use |
|---|---|
| `mrgid` | The polygon's Marine Regions identifier. Unique, never null, resolvable at `https://marineregions.org/mrgid/<mrgid>`. |
| `mrgid_eez` | MRGID of the containing EEZ; join to `marineregions-eez.mrgid`. Populated on 23 of 23 rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on 1 rows. |

## Quirks a query will hit

- **23 rows, 2,483,103 vertices.** The row count tempts a naive
  spatial join; don't. `marineregions-archipelagic-waters-subdivided.parquet` holds 22,951 pieces of at most
  256 vertices with the same keys, repeated per piece;
  `DISTINCT` or `GROUP BY` the key after joining.
- **A match here is also a match in the territorial sea and EEZ polygons**, and possibly
  in internal waters. “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” Use the precedence internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas.
- **`pol_type` is constant** (`Archipelagic waters`): do not filter on it.
- **`sovereign_group` is for legends only** (9 states plus `Other`); analyse
  on `sovereign1` or `sovereign_iso3`.
- Fiji's and Kiribati's polygons are split at ±180°, so a row's own bbox spans the world.
  Filter on parts, not on the row bbox, if that matters.

## Recipes (every one run against this build)

Is this vessel inside archipelagic waters, and whose?

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (525000000, 117.00, -3.50),    -- Makassar Strait, Indonesia
    (548000000, 122.50, 11.50),    -- Visayan Sea, Philippines
    (520000000, 178.20, -17.60),   -- inside the Fijian baseline
    (311000000, -77.50, 24.40))    -- Bahamas
SELECT v.mmsi, a.geoname, a.sovereign1, a.sovereign_iso3, a.mrgid
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-archipelagic-waters/marineregions-archipelagic-waters-subdivided.parquet') a
  ON ST_Intersects(a.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The whole collection, which is short enough to read:

```sql
SELECT geoname, sovereign1, sovereign_iso3, area_km2, vertex_count, mrgid
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-archipelagic-waters/marineregions-archipelagic-waters.parquet')
ORDER BY area_km2 DESC;
```

How concentrated the area is:

```sql
SELECT sovereign1, sum(area_km2) AS km2,
       round(100.0 * sum(area_km2) / (SELECT sum(area_km2) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-archipelagic-waters/marineregions-archipelagic-waters.parquet')), 1) AS pct
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-archipelagic-waters/marineregions-archipelagic-waters.parquet')
GROUP BY 1 ORDER BY km2 DESC LIMIT 8;
```

The archipelagic baselines that bound these polygons, from the boundary collection:

```sql
SELECT line_name, line_type, round(length_km, 1) AS length_km, sovereign1
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries.parquet')
WHERE line_type = 'Archipelagic baseline'
ORDER BY length_km DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_marineregions-archipelagic-waters.py` fetches the WFS layer
`MarineRegions:eez_archipelagic_waters` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`, `OGR_GEOJSON_MAX_OBJ_SIZE=0`), repairs geometry with `ST_MakeValid`
and keeps the polygonal parts, derives `zone_kind`, `iso3`, `sovereign_iso3`,
`territory_class`, `sovereign_group` and `vertex_count`, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer (GDAL 3.10 cannot write the Parquet-native geometry type). The
companion is `ST_Subdivide(geometry, 256)` dumped to one
row per piece. Tiles:

```
tylertoo tiles marineregions-archipelagic-waters.parquet marineregions-archipelagic-waters.pmtiles --layer-name marineregions-archipelagic-waters --max-zoom 8 --name "Archipelagic Waters, Marine Regions v4" --description "Archipelagic-waters polygons, version 4, from the VLIZ Maritime Boundaries Geodatabase" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property mrgid --include-property geoname --include-property zone_kind --include-property pol_type --include-property territory1 --include-property iso_ter1 --include-property iso3 --include-property sovereign1 --include-property iso_sov1 --include-property sovereign_iso3 --include-property sovereign_group --include-property territory_class --include-property mrgid_eez --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 36,011 B, z0 3,566 B.
