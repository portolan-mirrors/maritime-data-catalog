# Agent guide: Territorial seas, 12 NM (Marine Regions v4)

230 MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-territorial-sea-12nm/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-territorial-sea-12nm.parquet` | 50.4 MB | 230 |
| `marineregions-territorial-sea-12nm-subdivided.parquet` | 53.4 MB | 40,368 |
| `marineregions-territorial-sea-12nm.pmtiles` | 9.1 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-territorial-sea-12nm.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:eez_12nm`.


## Keys

| Column | Use |
|---|---|
| `mrgid` | The belt's Marine Regions identifier. Unique, never null, resolvable at `https://marineregions.org/mrgid/<mrgid>`. |
| `mrgid_eez` | MRGID of the EEZ polygon containing this belt; join to `marineregions-eez.mrgid`. Populated on 230 of 230 rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on 18 rows. |

## Quirks a query will hit

- **This polygon is also inside the EEZ polygon.** “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” Resolve with the
  precedence internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas across the sibling collections.
- **Use the subdivided companion for point-in-polygon joins.** The full file holds
  4,437,963 vertices and up to 1,238,622 in one row;
  `marineregions-territorial-sea-12nm-subdivided.parquet` holds 40,368 pieces of at most
  256 vertices carrying the same keys. The companion
  repeats a belt's keys once per piece, so `DISTINCT` or `GROUP BY` after joining.
- **`pol_type` is constant** (`12NM`). Do not build a filter on it.
- **`sovereign_group` is for legends only** — 9 sovereigns plus `Other`.
  Analyse on `sovereign1` or `sovereign_iso3`.
- **No overlapping claims in this layer**, unlike the EEZ layer, so one position normally
  yields one row. Adjacent belts do share boundary lines, so a position exactly on a
  boundary can match two.

## Recipes (every one run against this build)

Is this vessel inside somebody's territorial sea, and whose?

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.15, 51.38),     -- Belgian territorial sea, off Zeebrugge
    (636092932, 56.30, 26.45),    -- Strait of Hormuz
    (431000000, 139.75, 35.30),   -- Tokyo Bay approaches
    (232000000, -1.20, 50.70))    -- the Solent
SELECT v.mmsi, t.geoname, t.sovereign1, t.sovereign_iso3, t.territory_class, t.mrgid
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/marineregions-territorial-sea-12nm-subdivided.parquet') t
  ON ST_Intersects(t.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Territorial sea plus the EEZ it belongs to, in one pass, by key rather than by geometry:

```sql
SELECT t.geoname AS territorial_sea, t.area_km2 AS ts_km2, t.mrgid_eez
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/marineregions-territorial-sea-12nm.parquet') t
WHERE t.sovereign_iso3 = 'NOR'
ORDER BY t.area_km2 DESC;
```

Which states hold the most territorial sea through dependencies rather than directly:

```sql
SELECT sovereign1, territory_class, count(*) AS belts, sum(area_km2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/marineregions-territorial-sea-12nm.parquet')
GROUP BY 1, 2
HAVING territory_class = 'dependency or territory'
ORDER BY km2 DESC LIMIT 10;
```

The heaviest outlines, which is the case for the companion file:

```sql
SELECT geoname, sovereign1, area_km2, vertex_count,
       round(vertex_count / nullif(area_km2, 0), 2) AS vertices_per_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/marineregions-territorial-sea-12nm.parquet')
ORDER BY vertex_count DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_marineregions-territorial-sea-12nm.py` fetches the WFS layer
`MarineRegions:eez_12nm` as GeoJSON (`outputFormat=application/json`,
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
tylertoo tiles marineregions-territorial-sea-12nm.parquet marineregions-territorial-sea-12nm.pmtiles --layer-name marineregions-territorial-sea-12nm --max-zoom 8 --name "Territorial Seas (12 NM), Marine Regions v4" --description "Territorial sea polygons of the world, version 4, from the VLIZ Maritime Boundaries Geodatabase" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property mrgid --include-property geoname --include-property zone_kind --include-property pol_type --include-property territory1 --include-property iso_ter1 --include-property iso3 --include-property sovereign1 --include-property iso_sov1 --include-property sovereign_iso3 --include-property sovereign_group --include-property territory_class --include-property mrgid_eez --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 24,710 B, z0 24,710 B.
