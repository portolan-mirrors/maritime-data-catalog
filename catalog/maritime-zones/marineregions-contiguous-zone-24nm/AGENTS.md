# Agent guide: Contiguous zones, 24 NM (Marine Regions v4)

220 MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-contiguous-zone-24nm/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-contiguous-zone-24nm.parquet` | 48.2 MB | 220 |
| `marineregions-contiguous-zone-24nm-subdivided.parquet` | 50.1 MB | 27,253 |
| `marineregions-contiguous-zone-24nm.pmtiles` | 6.7 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-contiguous-zone-24nm/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-contiguous-zone-24nm.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:eez_24nm`.


## Keys

| Column | Use |
|---|---|
| `mrgid` | The zone's Marine Regions identifier. Unique, never null, resolvable at `https://marineregions.org/mrgid/<mrgid>`. |
| `mrgid_eez` | MRGID of the containing EEZ; join to `marineregions-eez.mrgid`. Populated on 220 of 220 rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on 14 rows. |

## Quirks a query will hit

- **These polygons are rings: the 12 NM zone is cut out.** A position inside 12 NM does
  not match. 212 of 220 rows are measurably non-convex. For "within
  24 NM of the coast" you must union this collection with
  `marineregions-territorial-sea-12nm`.
- **It also nests inside the EEZ polygon.** “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” Resolve with the
  precedence internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas.
- **Use the subdivided companion for point-in-polygon joins.** The full file holds
  3,895,741 vertices, up to 1,336,097 in one row; `marineregions-contiguous-zone-24nm-subdivided.parquet` holds
  27,253 pieces of at most 256 vertices
  with the same keys, repeated per piece — `DISTINCT` or `GROUP BY` after joining.
- **`pol_type` is constant** (`24NM`): do not filter on it.
- **`sovereign_group` is for legends only** (9 sovereigns plus `Other`).

## Recipes (every one run against this build)

Which vessels are in a contiguous zone, where customs and immigration law reaches:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 2.40, 51.60),     -- off the Belgian/Dutch coast
    (636092932, 57.60, 25.60),    -- Gulf of Oman approaches
    (240000000, 23.90, 35.10),    -- south of Crete
    (367000000, -75.20, 35.10))   -- off Cape Hatteras
SELECT v.mmsi, z.geoname, z.sovereign1, z.sovereign_iso3, z.mrgid
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-contiguous-zone-24nm/marineregions-contiguous-zone-24nm-subdivided.parquet') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

"Within 24 NM of the coast" done properly, as the union of the two inner zones:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (205521000, 3.15, 51.38)),
     inner_zones AS (
       SELECT geometry, geoname, sovereign_iso3, 'territorial_sea' AS kind
       FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/marineregions-territorial-sea-12nm-subdivided.parquet')
       UNION ALL
       SELECT geometry, geoname, sovereign_iso3, 'contiguous_zone' AS kind
       FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-contiguous-zone-24nm/marineregions-contiguous-zone-24nm-subdivided.parquet'))
SELECT v.mmsi, z.kind, z.geoname, z.sovereign_iso3
FROM vessels v JOIN inner_zones z ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat));
```

States with a contiguous zone, by total area:

```sql
SELECT sovereign1, count(*) AS zones, sum(area_km2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-contiguous-zone-24nm/marineregions-contiguous-zone-24nm.parquet')
GROUP BY 1 ORDER BY km2 DESC LIMIT 10;
```

How ring-shaped the polygons are, which is the derived check behind the caveat above:

```sql
INSTALL spatial; LOAD spatial;
SELECT geoname, area_km2,
       round(ST_Area(geometry) / nullif(ST_Area(ST_ConvexHull(geometry)), 0), 3) AS fill_ratio
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-contiguous-zone-24nm/marineregions-contiguous-zone-24nm.parquet')
ORDER BY fill_ratio LIMIT 10;
```

## How this file was built

`tools/collections/build_marineregions-contiguous-zone-24nm.py` fetches the WFS layer
`MarineRegions:eez_24nm` as GeoJSON (`outputFormat=application/json`,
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
tylertoo tiles marineregions-contiguous-zone-24nm.parquet marineregions-contiguous-zone-24nm.pmtiles --layer-name marineregions-contiguous-zone-24nm --max-zoom 8 --name "Contiguous Zones (24 NM), Marine Regions v4" --description "Contiguous-zone polygons of the world, version 4, from the VLIZ Maritime Boundaries Geodatabase; drawn as rings from 12 to 24 NM" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property mrgid --include-property geoname --include-property zone_kind --include-property pol_type --include-property territory1 --include-property iso_ter1 --include-property iso3 --include-property sovereign1 --include-property iso_sov1 --include-property sovereign_iso3 --include-property sovereign_group --include-property territory_class --include-property mrgid_eez --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 24,756 B, z0 24,756 B.
