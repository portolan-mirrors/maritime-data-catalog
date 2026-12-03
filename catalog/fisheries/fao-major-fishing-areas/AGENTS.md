# Agent guide: FAO major fishing areas

Polygons, one per FAO statistical area per level (370 rows, 370 with
geometry, all of which reach the tiles). FAO edition 2026.1.0, layer `fifao:FAO_AREAS_ERASE`. GeoParquet
2.0, WKB MultiPolygon geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0, with the [FAO Statistical Database Terms of Use](https://www.fao.org/contact-us/terms/db-terms-of-use/en/)
also in force.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet`
Subdivided, for joins: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas-subdivided.parquet` (29,950 parts, at most 305
vertices each)

## Keys

| Column | Use |
|---|---|
| `fao_code` | FAO's own area code (`27`, `27.4`, `27.4.b`, `27.3.d.28.1`). Unique here. The join key to fisheries statistics, and to `area_full` in [ices-statistical-areas](../ices-statistical-areas/README.md) for Area 27. |
| `fao_id` | FAO's `ID` column, which is `fao:` plus `fao_code`. Unique here. |
| `area_code` | Major-area code (`27`) on every row, whatever its level. Group on it. |
| `subarea_code`, `division_code`, `subdivision_code`, `subunit_code` | The ancestor code at each level, null below the row's own level. Use them instead of parsing `fao_code`. |
| `area_level`, `area_level_rank` | `MAJOR`, `SUBAREA`, `DIVISION`, `SUBDIVISION`, `SUBUNIT`, and 1 to 5 in that order. |
| `is_leaf` | Derived. True when no other row's code extends this one, so the finest area at this place. |

## Quirks a query will hit

- **The levels overlap.** A point matches up to one row per level
  (370 rows for 19 major areas). Always state the level you
  want: `WHERE area_level = 'MAJOR'`, or `WHERE is_leaf`, or take `max(area_level_rank)`.
- 17 rows have `status = 'draft'` and are not endorsed by
  CWP. Add `AND status = 'endorsed'` when the result feeds a statistic.
- `name_en` is null on 5 rows. Use `coalesce(name_en, fao_code)` for a label.
- `subocean` is an integer FAO does not define. `subocean_label` is this catalog's derived
  reading of it, not FAO's.
- Marine areas only. FAO's 8 inland areas are a different layer and are not here.
- The layer is erased at an intermediate-resolution coastline, so a position within a few
  hundred metres of shore can match nothing. Fall back to the nearest area by distance.
- Geometry is (longitude, latitude). DuckDB's `ST_Distance_Sphere` wants (latitude,
  longitude), so wrap in `ST_FlipCoordinates` for distances.

## Recipes (all run against this release)

Rows per level and status:

```sql
SELECT area_level, status, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet')
GROUP BY ALL
ORDER BY min(area_level_rank), status;
```

Label sample vessel positions with their FAO major area. This is the join the collection
exists for. `WHERE area_level = 'MAJOR'` keeps it to one row per position:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),     -- southern North Sea
         (412345678, 122.5, 31.0),   -- East China Sea
         (431234567, 145.0, 40.0),   -- off Honshu
         (701234567, -58.0, -45.0),  -- Patagonian shelf
         (563123456, 103.8, 1.2)     -- Singapore Strait
)
SELECT v.mmsi, a.fao_code, a.name_en, a.ocean
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet') a
  ON a.area_level = 'MAJOR'
 AND ST_Contains(a.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The finest area that contains each position, with its whole ancestry, from the subdivided
file. Use this shape over millions of positions: the parts are small, so the `bbox` column
prunes most of the file:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),
         (265123456, 18.5, 56.5),
         (235123456, -5.5, 50.0)
)
SELECT v.mmsi, p.fao_code, p.area_level, p.name_en,
       p.area_code, p.subarea_code, p.division_code
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas-subdivided.parquet') p
  ON p.is_leaf
 AND v.lon BETWEEN p.bbox.xmin AND p.bbox.xmax
 AND v.lat BETWEEN p.bbox.ymin AND p.bbox.ymax
 AND ST_Contains(p.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, p.fao_code;
```

Every level that contains one position, coarsest first:

```sql
INSTALL spatial; LOAD spatial;
SELECT fao_code, area_level, area_level_desc, status, name_en
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet')
WHERE ST_Contains(geometry, ST_Point(3.5, 54.5))
ORDER BY area_level_rank;
```

What each undefined `subocean` value groups:

```sql
SELECT subocean, ocean, subocean_label,
       string_agg(DISTINCT area_code, ', ' ORDER BY area_code) AS major_areas,
       count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet')
GROUP BY subocean, ocean, subocean_label
ORDER BY ocean, CAST(subocean AS INTEGER);
```

## How this file was built

`tools/collections/build_fao-major-fishing-areas.py` downloads the WFS shapefile export of `fifao:FAO_AREAS_ERASE`, reads it
with DuckDB spatial (GDAL open option `ENCODING=ISO-8859-1`, because the French and
Spanish name columns are not UTF-8), flips the coordinates (the `.prj` declares latitude
first and GDAL does not apply that axis order here), runs `ST_MakeValid`, decodes
`area_level_desc` and `status_desc` from FAO's [feature catalogue](https://www.fao.org/fishery/geonetwork/srv/eng/csw?service=CSW&request=GetRecordById&version=2.0.2&outputSchema=http://www.isotc211.org/2005/gfc&elementSetName=full&id=ac02a460-da52-11dc-9d70-0017f293bd28_dsd),
derives `subocean_label`, `is_leaf`, `area_level_rank` and `vertex_count`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The subdivided
companion is cut with `tools/collections/fisheries_subdivide.py`, which splits each polygon
along the longer side of its bounding box until a part holds at most 256 vertices
or 24 splits have run. One sliver part reaches that split limit with
305 vertices; every other part is at or under 256. Tiles:

```
tylertoo tiles fao-major-fishing-areas.parquet fao-major-fishing-areas.pmtiles --layer-name fao-major-fishing-areas --max-zoom 8 --name "FAO major fishing areas" --description "FAO Major Fishing Areas for Statistical Purposes: 370 polygons across five nested levels, marine areas only" --attribution "(c) FAO" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --feature-order area_level_rank:asc --include-property fao_id --include-property fao_code --include-property area_level --include-property area_level_desc --include-property area_level_rank --include-property status --include-property status_desc --include-property name_en --include-property ocean --include-property subocean --include-property subocean_label --include-property area_code --include-property subarea_code --include-property division_code --include-property is_leaf
```

Tiles cover z0-z8; the largest z0 tile is
36,900 bytes and the largest tile at any zoom is
36,900 bytes.
