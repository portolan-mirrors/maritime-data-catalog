# Agent guide: offshore structures

82,610 rows, one per offshore structure, normalized from four collections in this catalog and
deduplicated across them at 150 m. 82,138 rows are distinct structures
(`duplicate_of IS NULL`) and 472 are flagged duplicates that are kept, not dropped.
GeoParquet 2.0, point geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
`license_class` `open`, computed from the inputs; attribute
"Derived by the Portolan maritime-data-catalog from BOEM/BSEE, EMODnet Human Activities and NOAA sources; see the inputs table in the collection README.".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet`
Wind-farm outlines (companion, 600 polygons): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures-wind-farm-polygons.parquet`

Start every query with `WHERE duplicate_of IS NULL` unless you are comparing the sources.

## Keys

| Column | Use |
|---|---|
| `structure_id` | Unique across the table: `<source prefix>:<producer id>`. The join key. |
| `source_collection` + `source_id` | Trace a row back to the input that published it, and to the columns this table drops. |
| `duplicate_of` | Null on a kept row; otherwise the `structure_id` of the higher-priority row this one duplicates. Chains are resolved, so it always names a kept row. |
| `structure_kind` | `obstruction`, `wreck`, `platform`, `oil_gas_installation`, `wind_farm`. One vocabulary over four schemas. |
| `status_class` | Normalized lifecycle; `status` keeps the producer's own word. |
| `country_iso3` | ISO 3166-1 alpha-3, for joins to the AIS flag state and the rest of the catalog. |
| `coverage_region` | Which input's footprint the row is in, so a null result can be read correctly. |

## Quirks a query will hit

- Coverage is US + European seas + Gulf of Mexico. No row exists anywhere else, even though
  offshore structures exist there too. `coverage_region` is on every row so a "no structure
  nearby" answer can be qualified. Never report global totals from this table.
- `water_depth_m` is only populated for EMODnet oil and gas rows (1,088 of
  82,610). BSEE publishes none per structure; NOAA's sounding is the depth *over* the
  obstruction, a different quantity, and is left in its own collection.
- `install_year` is null on every NOAA row and sparse elsewhere (8,659 of 82,610).
- `operator` is EMODnet oil and gas only (1,527 rows).
- `status` is null on every NOAA row; `status_class` is `charted_hazard` there.
- A `wind_farm` row is a farm, not a turbine, and its point is `ST_PointOnSurface` of the outline
  where EMODnet published a polygon. Join the companion file for the outline.
- `structure_kind` has no `wind_turbine` rows: no open input publishes turbine-level geometry.

## The dedup, in one query

The rule is: candidate pairs only across a priority boundary (BOEM 1 > EMODnet
2 > NOAA 3), a 0.01 degree cell prefilter and a
200 m `ST_DWithin` in EPSG:6933, then the exact test `ST_Distance_Sphere <= 150`.
What it found in this build:

| Duplicate from | Kept from | Rows |
|---|---:|---:|
| noaa-wrecks-obstructions | boem-gom-platforms | 472 |

Read the flagged pairs back, with the distance recomputed:

```sql
INSTALL spatial; LOAD spatial;
SELECT d.structure_id, d.structure_kind, d.source_collection AS from_source,
       k.structure_id AS kept, k.structure_kind AS kept_kind, k.name AS kept_name,
       round(ST_Distance_Sphere(ST_FlipCoordinates(d.geometry), ST_FlipCoordinates(k.geometry)), 1) AS metres_apart
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet') d
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet') k ON k.structure_id = d.duplicate_of
ORDER BY metres_apart
LIMIT 10;
```

## Recipes (tested against this release)

The headline join: the nearest structure within 1 km of a vessel position. `ST_Distance_Sphere`
takes points only, which is all this table holds. It reads (latitude, longitude), so both
points are flipped. The `ST_DWithin` on EPSG:6933 is the cheap
prefilter before the exact test:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -88.4920, 28.1909),  -- off Thunder Horse, Mississippi Canyon
         (235123456,   1.5500, 53.9200),  -- Hornsea Project 2, UK North Sea
         (257123456,   7.0900, 67.0670),  -- off Aasta Hansteen, Norwegian Sea
         (538001234, -25.0000, 45.0000)   -- mid Atlantic: nothing within 1 km
),
pos AS (
  SELECT mmsi, ST_Point(lon, lat) AS g,
         ST_Transform(ST_Point(lon, lat), 'OGC:CRS84', 'EPSG:6933', always_xy := true) AS g6933
  FROM vessels
),
near AS (
  SELECT p.mmsi, s.structure_id, s.structure_kind, s.name, s.status_class,
         s.source_collection, s.coverage_region,
         ST_Distance_Sphere(ST_FlipCoordinates(s.geometry), ST_FlipCoordinates(p.g)) AS metres,
         row_number() OVER (PARTITION BY p.mmsi
                            ORDER BY ST_Distance_Sphere(ST_FlipCoordinates(s.geometry),
                                                        ST_FlipCoordinates(p.g))) AS rn
  FROM pos p
  JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet') s
    ON s.duplicate_of IS NULL
   AND ST_DWithin(ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933', always_xy := true), p.g6933, 1200)
  WHERE ST_Distance_Sphere(ST_FlipCoordinates(s.geometry), ST_FlipCoordinates(p.g)) <= 1000
)
SELECT v.mmsi, n.structure_id, n.structure_kind, n.name, n.status_class,
       round(n.metres) AS metres, n.source_collection
FROM vessels v
LEFT JOIN near n ON n.mmsi = v.mmsi AND n.rn = 1
ORDER BY v.mmsi;
```

The `ST_DWithin` radius is wider than the 1 km test because EPSG:6933 is equal-area, not
equidistant: it is a prefilter, and the `ST_Distance_Sphere` line is the answer.

Is a vessel inside a wind farm outline? That is the companion file's job:

```sql
INSTALL spatial; LOAD spatial;
SELECT w.structure_id, w.name, w.country_iso3, w.status, w.status_class
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures-wind-farm-polygons.parquet') w
WHERE ST_Contains(w.geometry, ST_Point(2.95, 51.65));   -- Borssele, Dutch North Sea
```

How many standing structures are there per kind and region, duplicates excluded?

```sql
SELECT coverage_region, structure_kind, count(*) AS structures
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet')
WHERE duplicate_of IS NULL AND status_class IN ('operational', 'under_construction')
GROUP BY 1, 2 ORDER BY 3 DESC;
```

Trace a row back to everything its producer published about it:

```sql
SELECT s.structure_id, s.name, b.*
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet') s
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet') b
  ON b.structure_id = s.source_id
WHERE s.source_collection = 'infrastructure/boem-gom-platforms'
LIMIT 5;
```

## Related collections

- [`infrastructure/boem-gom-platforms`](../../infrastructure/boem-gom-platforms/AGENTS.md), [`infrastructure/emodnet-oil-gas-installations`](../../infrastructure/emodnet-oil-gas-installations/AGENTS.md),
  [`infrastructure/emodnet-wind-farms`](../../infrastructure/emodnet-wind-farms/AGENTS.md) and [`infrastructure/noaa-wrecks-obstructions`](../../infrastructure/noaa-wrecks-obstructions/AGENTS.md) - the four inputs.
  Each keeps columns this table drops.
- [`coast-bathymetry/distance-fields`](../../coast-bathymetry/distance-fields/README.md) and [`derived/sensitive-areas`](../../derived/sensitive-areas/README.md) read this collection
  rather than the four inputs, per the design note.

## How this file was built

`tools/collections/build_offshore-structures.py` reads the four inputs' published GeoParquet from
`staging/publish/`, normalizes them onto one schema in DuckDB (including the `status_class`
mapping, which is a dict in the builder and a table in the README), runs the dedup described
above, asserts that no resolved `duplicate_of` points at another duplicate, and writes GeoParquet
2.0 with `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The license
class is computed by `tools/derived_common.py` from the inputs and checked against the registry
entry, so a wrong class fails the build. Every row is already a point inside -180..180, so no
antimeridian splitting was needed. Tiles:

```
tylertoo tiles offshore-structures.parquet offshore-structures.pmtiles --layer-name offshore-structures --max-zoom 12 --name "Offshore structures (derived)" --description "Fixed offshore structures - platforms, oil and gas installations, wind farms, wrecks and obstructions - from four source collections, deduplicated at 150 m" --attribution "Derived by the Portolan maritime-data-catalog from BOEM/BSEE, EMODnet Human Activities and NOAA sources; see the inputs table in the collection README." --spill-dir <tmp dir> --memory-limit 1500MB -f --point-thinning 1 --min-zoom 0 --drop-rate 0 --include-property structure_id --include-property structure_kind --include-property name --include-property operator --include-property status --include-property status_class --include-property install_year --include-property water_depth_m --include-property country_iso3 --include-property source_collection --include-property source_id --include-property duplicate_of --include-property coverage_region
```

Largest tile 178,655 bytes, z0 tile 63,196 bytes, zooms
z0-z12. The coarse zooms are kept dense on purpose, because the shape
of this layer *is* its clusters: z0 holds 2,880 of the 82,610 rows, z2
10,617, z4 25,805, and z12 carries
82,610 distinct `structure_id` values. What drops out at a coarse zoom is
points that land on the same tile coordinate as another, not a thinning of the clusters.
