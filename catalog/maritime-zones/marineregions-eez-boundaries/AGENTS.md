# Agent guide: Maritime boundaries (Marine Regions v12)

2,349 MultiLineString rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.

## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/maritime-zones/marineregions-eez-boundaries/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
| `marineregions-eez-boundaries.parquet` | 11.2 MB | 2,349 |
| `marineregions-eez-boundaries-subdivided.parquet` | 11.6 MB | 13,363 |
| `marineregions-eez-boundaries.pmtiles` | 5.7 MB | — |

Consequence for an agent: the `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_marineregions-eez-boundaries.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page](https://www.marineregions.org/downloads.php) or the WFS layer `MarineRegions:eez_boundaries`.


## Keys

| Column | Use |
|---|---|
| `line_id` | VLIZ's identifier of the line. Unique, never null. Not an MRGID: it does not resolve in the gazetteer. |
| `mrgid_eez1`, `mrgid_eez2` | MRGIDs of the EEZ polygons either side of the line; join to `marineregions-eez.mrgid`. `mrgid_eez2` is null on the one-sided lines. |
| `mrgid_ter1`, `mrgid_sov1`, `mrgid_ter2`, `mrgid_sov2` | Gazetteer ids of the territories and sovereigns, resolvable at `https://marineregions.org/mrgid/<mrgid>`. |
| `iso3`, `sovereign_iso3`, `iso3_2`, `sovereign_iso3_2` | Derived here, looked up from the EEZ layer by MRGID, because this layer publishes no ISO codes. Filled on 2,254 / 2,327 / 824 / 850 of 2,349 rows. |
| `mrgid_jreg` | MRGID of the joint-regime area, on 22 rows. |

## Quirks a query will hit

- `doc_date` = 1899-12-31 is a placeholder on 2 rows, not a date. Use
  `doc_year`, which is null there, or filter `doc_date > DATE '1900-01-01'`.
- A line can be VLIZ's construction rather than a state's claim. `origin` in
  (`Median`, `Buffer`) and `line_type` = `Connection line` are drawn by VLIZ to close the
  polygons. `origin` should be checked before describing a line as a boundary someone
  agreed to.
- One-sided lines: 1,463 rows have no `territory2` and
  1,468 no `eez2`, because a baseline or an outer limit has one party.
- `is_unsettled` is derived from the four `Unsettled*` `line_type` values. It is
  VLIZ's editorial judgement, not a legal finding.
- Distance queries need care. `ST_Distance` on CRS84 returns degrees.
  `ST_Distance_Spheroid` in DuckDB takes two points, not a point and a line, and
  returns NaN on some of these lines. Ranking is done with `ST_Distance`, then the
  winner is converted with `ST_ClosestPoint` and `ST_Distance_Sphere`, as the recipe
  below does.
- The subdivided companion is the one for nearest-line work: the full file holds
  880,969 vertices and up to 50,662 in one row, so a 200 NM limit
  is read whole on every probe. `marineregions-eez-boundaries-subdivided.parquet` holds 13,363 pieces of at
  most 256 vertices and repeats a line's keys per piece,
  so `DISTINCT` or the minimum per `line_id` is needed.
- No style here produces a legend (line geometry). See the style descriptions.

## Recipes (every one run against this build)

How far is each vessel from the nearest maritime boundary, and what kind of boundary is
it? This is the collection's main use.

The nearest piece is found with `ST_Distance` in degrees, then the answer is converted to
metres through `ST_ClosestPoint` and `ST_Distance_Sphere`. Two DuckDB details force that
shape: `ST_Distance_Spheroid` takes two points, not a point and a line, and it returns
NaN on some of these geometries, while `ST_Distance_Sphere` is defined for all of them
(at the cost of a spherical rather than ellipsoidal earth, about 0.2% on a short
distance). The `&&` bounding-box filter plus the subdivided companion is what makes it
fast.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 2.80, 51.60),      -- southern North Sea
    (636092932, 56.60, 26.20),     -- Strait of Hormuz
    (273000000, 142.80, 46.20))    -- off Sakhalin
SELECT mmsi, line_name, line_type,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_ClosestPoint(geometry, pt)),
                                ST_FlipCoordinates(pt)) / 1000.0, 2)
           AS km_to_boundary
FROM (
  SELECT v.mmsi, b.line_name, b.line_type, b.geometry, ST_Point(v.lon, v.lat) AS pt,
         row_number() OVER (PARTITION BY v.mmsi
             ORDER BY ST_Distance(b.geometry, ST_Point(v.lon, v.lat))) AS rn
  FROM vessels v JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries-subdivided.parquet') b
    ON b.geometry && ST_Expand(ST_Point(v.lon, v.lat), 3.0)
) WHERE rn = 1 ORDER BY mmsi;
```

Every contested boundary in the world, longest first:

```sql
SELECT line_name, line_type, territory1, territory2, round(length_km, 1) AS km, doc_year
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries.parquet')
WHERE is_unsettled
ORDER BY length_km DESC LIMIT 15;
```

What kinds of line exist, with VLIZ's own definition attached:

```sql
SELECT line_type, line_class, count(*) AS lines, round(sum(length_km)) AS km,
       any_value(line_type_desc) AS vliz_definition
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries.parquet')
GROUP BY 1, 2 ORDER BY lines DESC;
```

The boundaries of one state, with the treaty behind each:

```sql
SELECT line_name, line_type, origin, doc_year, round(length_km, 1) AS km, source1, url1
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries.parquet')
WHERE sovereign_iso3 = 'NOR' OR sovereign_iso3_2 = 'NOR'
ORDER BY length_km DESC LIMIT 15;
```

How much of the world's delimitation VLIZ computed rather than held:

```sql
SELECT origin, count(*) AS lines, round(sum(length_km)) AS km,
       round(100.0 * sum(length_km) /
             (SELECT sum(length_km) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries.parquet')), 1) AS pct_of_length
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/marineregions-eez-boundaries.parquet')
GROUP BY 1 ORDER BY km DESC;
```

## How this file was built

`tools/collections/build_marineregions-eez-boundaries.py` fetches the WFS layer
`MarineRegions:eez_boundaries` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`), repairs geometry with `ST_MakeValid` and keeps the linear parts,
decodes `line_type` into `line_type_desc` from VLIZ's published
[line types table](https://marineregions.org/eezlinetype.php), derives `line_class`, `is_unsettled`, `doc_year` and
`vertex_count`, looks the four ISO columns up from the EEZ layer by MRGID, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer (GDAL 3.10 cannot write the Parquet-native geometry type). The
companion is `ST_Subdivide(geometry, 256)` dumped to one
row per piece. Tiles:

```
tylertoo tiles marineregions-eez-boundaries.parquet marineregions-eez-boundaries.pmtiles --layer-name marineregions-eez-boundaries --max-zoom 8 --name "Maritime Boundaries, Marine Regions v12" --description "Maritime boundary polylines of the world, version 12: baselines, outer limits, treaty and court lines, median lines and unsettled boundaries, from the VLIZ Maritime Boundaries Geodatabase" --attribution "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/" --spill-dir <tmp dir> --memory-limit 3000MB -f --min-zoom 0 --include-property line_id --include-property line_name --include-property line_type --include-property line_class --include-property origin --include-property is_unsettled --include-property territory1 --include-property sovereign1 --include-property iso3 --include-property sovereign_iso3 --include-property territory2 --include-property sovereign2 --include-property iso3_2 --include-property sovereign_iso3_2 --include-property eez1 --include-property eez2 --include-property joint_reg --include-property length_km --include-property doc_year
```

Tile stats: z0-8, largest tile 44,713 B, z0 44,713 B.
