# Agent guide: ICES statistical areas and rectangles

Three polygon files. Areas: 66 rows, 66 with geometry, one per finest
ICES area, non-overlapping. Subdivided areas: 16,744 parts of at most
256 vertices. Rectangles: 11,074 rows, a 0.5 by 1 degree lattice.
All GeoParquet 2.0, WKB geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd.

Areas: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet`
Areas subdivided, for joins: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas-subdivided.parquet`
Rectangles: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-rectangles.parquet`
Tiles: `ices-statistical-areas.pmtiles` (layer `ices-statistical-areas`) and `ices-statistical-rectangles.pmtiles` (layer `ices-statistical-rectangles`).

License: ICES Data Policy. The policy page states "All public data are under the Creative
Commons (CC BY 4.0) licence" ([policy](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx)); the classification here is provisional
until accessions@ices.dk confirms it. Cite "ICES Spatial Facility, ICES, Copenhagen." and do
not imply ICES endorses the result.

## Keys

| Column | File | Use |
|---|---|---|
| `area_full` | areas, rectangles | The FAO-style code, `27.4.b`. Unique in the areas file. The join key to [fao-major-fishing-areas](../fao-major-fishing-areas/README.md)'s `fao_code`, and the rectangles file carries it for the rectangle's dominant area. |
| `area_27` | areas, rectangles | The same code without the leading `27.`, which is how ICES advice spells it (`4.b`). Null on a rectangle that meets no ICES area. |
| `subarea` | areas, rectangles | First code component after 27 (`4`). The level most ICES advice groups by. |
| `fao_subarea_code` | areas, rectangles | Derived. `27.` plus `subarea`, so it joins to FAO's `subarea_code`. |
| `ices_name` | rectangles | The four-character rectangle code, `37F3`. Unique. The key European logbooks and catch returns use. |
| `area_level`, `area_level_rank` | areas | `DIVISION`, `SUBDIVISION` or `UNIT`, and 3, 4 or 5. Derived from which code components the row fills. |

## Quirks a query will hit

- The areas do **not** overlap and have no parent rows, so a point matches exactly one area.
  No level filter is needed, unlike the FAO layer.
- 4,818 of 11,074 rectangles have `area_27 IS NULL`:
  land, the Mediterranean, or water outside Area 27. Filter them out for a fisheries join.
- 377 rectangles touch more than one area. `area_27` is only the largest
  share; read `areas_list`, `overlap_pct_list` and `max_overlap_pct` before trusting it.
- `overlap_pct_list` and `areas_list` are comma-and-space separated text, in matching order.
  Split both and zip them.
- The source areas shapefile is EPSG:3857, not the EPSG:4326 the record claims. This file
  is already reprojected, so no further transform is needed.
- `objectid`, `objectid_1` and `rect_id` are ArcGIS row numbers. Do not key on them.
- Geometry is (longitude, latitude). DuckDB's `ST_Distance_Sphere` wants (latitude,
  longitude), so wrap in `ST_FlipCoordinates` for distances.

## Recipes (all run against this release)

Areas per level and subarea:

```sql
SELECT subarea, area_level, count(*) AS n, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet')
GROUP BY subarea, area_level
ORDER BY CAST(subarea AS INTEGER), area_level;
```

Label sample vessel positions with their ICES area and their statistical rectangle. This is
the join the collection exists for:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),     -- southern North Sea
         (265123456, 18.5, 56.5),    -- Baltic, east of Gotland
         (235123456, -5.5, 50.0),    -- western Channel
         (257123456, 15.0, 69.5),    -- Norwegian Sea
         (251123456, -24.5, 64.0)    -- Icelandic waters
)
SELECT v.mmsi, a.area_full, a.area_27, a.area_level, r.ices_name
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet') a
  ON ST_Contains(a.geometry, ST_Point(v.lon, v.lat))
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-rectangles.parquet') r
  ON ST_Contains(r.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The same join over many positions, from the subdivided file, with the `bbox` filter that
makes it cheap:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (227123456, 3.5, 54.5),
         (265123456, 18.5, 56.5),
         (235123456, -5.5, 50.0)
)
SELECT v.mmsi, p.area_full, p.area_level, round(p.area_km2) AS area_km2
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas-subdivided.parquet') p
  ON v.lon BETWEEN p.bbox.xmin AND p.bbox.xmax
 AND v.lat BETWEEN p.bbox.ymin AND p.bbox.ymax
 AND ST_Contains(p.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

ICES area joined to FAO's own row for the same code, which is how an ICES-keyed catch figure
reaches an FAO-keyed one:

```sql
SELECT i.area_full, i.area_level, a.name_en AS fao_name_en, a.status
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet') i
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet') a
  ON a.fao_code = i.area_full
ORDER BY i.area_full
LIMIT 15;
```

Rectangles that straddle several areas, worst first. Use it to judge how much error a
rectangle-to-area roll-up introduces:

```sql
SELECT ices_name, area_count, areas_list, overlap_pct_list, max_overlap_pct_rounded
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-rectangles.parquet')
WHERE area_count > 1
ORDER BY max_overlap_pct_rounded, ices_name
LIMIT 15;
```

Decode a rectangle code back to its corner, and check it against ICES's stated rule that
row 01 starts at 36°00'N in 30' steps and column A0 starts at 44°00'W in 1° steps:

```sql
SELECT ices_name, rect_row, rect_column, south, west,
       36.0 + (CAST(rect_row AS INTEGER) - 1) * 0.5 AS south_from_code
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-rectangles.parquet')
WHERE ices_name IN ('37F3', '40F5', '45G0', '01A0')
ORDER BY ices_name;
```

## How these files were built

`tools/collections/build_ices-statistical-areas.py` downloads `ICES_areas.zip` and
`ICES_StatRec_mapto_ICES_Areas.zip`, reads both shapefiles with DuckDB spatial, reprojects
the areas from EPSG:3857 to CRS84 with `ST_Transform(..., always_xy := true)`, runs
`ST_MakeValid` on both, derives `area_level`, `area_level_rank`, `fao_subarea_code`,
`vertex_count` for the areas and `area_full`, `subarea`, `area_count`, `rect_row`,
`rect_column` for the rectangles, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The subdivided
companion is cut with `tools/collections/fisheries_subdivide.py`, which splits each polygon
along the longer side of its bounding box until every part holds at most 256
vertices. Tiles:

```
tylertoo tiles ices-statistical-areas.parquet ices-statistical-areas.pmtiles --layer-name ices-statistical-areas --max-zoom 9 --name "ICES statistical areas" --description "ICES statistical areas: 66 division, subdivision and unit polygons inside FAO major fishing area 27" --attribution "ICES Spatial Facility, ICES, Copenhagen." --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --feature-order area_level_rank:asc --include-property area_full --include-property area_27 --include-property subarea --include-property division --include-property subdivision --include-property unit --include-property area_level --include-property area_level_rank --include-property fao_subarea_code --include-property area_km2
```

```
tylertoo tiles ices-statistical-rectangles.parquet ices-statistical-rectangles.pmtiles --layer-name ices-statistical-rectangles --max-zoom 9 --name "ICES statistical rectangles" --description "ICES statistical rectangles: 11074 cells of 0.5 degrees latitude by 1 degree longitude, each mapped to its ICES areas" --attribution "ICES Spatial Facility, ICES, Copenhagen." --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --include-property ices_name --include-property rect_row --include-property rect_column --include-property area_27 --include-property area_full --include-property subarea --include-property area_count --include-property max_overlap_pct_rounded --include-property area_km2
```

Area tiles cover z0-z9, largest z0 tile
5,408 bytes, largest tile 35,596 bytes.
Rectangle tiles cover z0-z9, largest z0 tile
121,999 bytes, largest tile
121,999 bytes.
