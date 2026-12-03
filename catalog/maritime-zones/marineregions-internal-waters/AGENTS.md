# Agent guide: Internal waters (Marine Regions v4)

113 MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-internal-waters/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-internal-waters.parquet` | 49.9 MB | 113 |
| `marineregions-internal-waters-subdivided.parquet` | 53.9 MB | 55,789 |
| `marineregions-internal-waters.pmtiles` | 15.7 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-internal-waters/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-internal-waters.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:eez_internal_waters`.


## Keys

| Column | Use |
|---|---|
| `mrgid` | The polygon's Marine Regions identifier. Unique, never null, resolvable at `https://marineregions.org/mrgid/<mrgid>`. |
| `mrgid_eez` | MRGID of the containing EEZ; join to `marineregions-eez.mrgid`. Populated on 113 of 113 rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on 6 rows. |

## Quirks a query will hit

- **Coverage is partial and that is meaningful.** 85 sovereign states
  only. A position that matches nothing here is not necessarily outside anyone's internal
  waters; it is outside the straight-baseline enclosures VLIZ holds.
- **This is the innermost zone: a match here also matches the territorial sea and the
  EEZ polygon.** “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” Use the precedence internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas and take the
  innermost.
- **Use the subdivided companion for point-in-polygon joins.** 4,934,855
  vertices in the full file, up to 978,506 in one row; `marineregions-internal-waters-subdivided.parquet` holds
  55,789 pieces of at most 256 vertices
  with the same keys, repeated per piece — `DISTINCT` or `GROUP BY` after joining.
- **`area_km2` is 0 on 1 of 113 rows** (rounding, not
  emptiness). Use
  `ST_Area` on an equal-area projection if you need a real number.
- **`pol_type` is constant** (`Internal waters`): do not filter on it.
- **One sovereign, several rows**, keyed on territory: France (13), United Kingdom (5), Norway (4), Denmark (3), Kiribati (3), Portugal (3), Ecuador (2), Australia (2), Spain (2).

## Recipes (every one run against this build)

Is this vessel in somebody's internal waters, where innocent passage does not apply?

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (316000000, -95.00, 73.50),   -- Canadian Arctic archipelago
    (257000000, 5.60, 61.90),     -- a Norwegian fjord mouth
    (273000000, 37.00, 44.60),    -- Sea of Azov approaches
    (525000000, 112.00, -5.60))   -- Java Sea
SELECT v.mmsi, w.geoname, w.sovereign1, w.sovereign_iso3, w.area_km2, w.mrgid
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-internal-waters/marineregions-internal-waters-subdivided.parquet') w
  ON ST_Intersects(w.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The largest straight-baseline enclosures, with a measured area beside VLIZ's:

```sql
INSTALL spatial; LOAD spatial;
SELECT geoname, sovereign1, area_km2 AS vliz_km2,
       round(ST_Area(ST_Transform(geometry, 'OGC:CRS84',
             '+proj=cea +lat_ts=30 +datum=WGS84 +units=m')) / 1e6) AS measured_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-internal-waters/marineregions-internal-waters.parquet')
ORDER BY area_km2 DESC LIMIT 10;
```

Which states hold internal waters, and how much:

```sql
SELECT sovereign1, sovereign_iso3, count(*) AS polygons, sum(area_km2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-internal-waters/marineregions-internal-waters.parquet')
GROUP BY 1, 2 ORDER BY km2 DESC LIMIT 12;
```

Rows whose published area rounds to zero, the caveat above:

```sql
SELECT geoname, sovereign1, area_km2, vertex_count
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-internal-waters/marineregions-internal-waters.parquet')
WHERE area_km2 = 0
ORDER BY vertex_count DESC;
```

## How this file was built

`tools/collections/build_marineregions-internal-waters.py` fetches the WFS layer
`MarineRegions:eez_internal_waters` as GeoJSON (`outputFormat=application/json`,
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
tylertoo tiles marineregions-internal-waters.parquet marineregions-internal-waters.pmtiles --layer-name marineregions-internal-waters --max-zoom 8 --name "Internal Waters, Marine Regions v4" --description "Internal-waters polygons of the world, version 4, from the VLIZ Maritime Boundaries Geodatabase" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property mrgid --include-property geoname --include-property zone_kind --include-property pol_type --include-property territory1 --include-property iso_ter1 --include-property iso3 --include-property sovereign1 --include-property iso_sov1 --include-property sovereign_iso3 --include-property sovereign_group --include-property territory_class --include-property mrgid_eez --include-property area_km2 --include-property vertex_count
```

Tile stats: z0-8, largest tile 40,352 B, z0 15,375 B.
