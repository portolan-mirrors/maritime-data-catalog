# Agent guide: sensitive areas

20,712 rows, one per sensitive area, normalized from seven collections in this catalog.
GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
`license_class` `open`, computed from the inputs; attribute
"Derived by the Portolan maritime-data-catalog from ProtectedSeas, NOAA, EEA, BOEM and EMODnet sources; see the inputs table in the collection README.".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet`
Subdivided companion (join-friendly parts, ~256 vertices each, 309,449 rows): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas-subdivided.parquet`

**Coverage is US + European seas + Gulf of Mexico (platforms only). Not global** - see README
"Coverage: not global, and silence is not absence" before reporting an absence as safety.

## Keys

| Column | Use |
|---|---|
| `sensitive_id` | Unique: `<source prefix>:<producer id>`, with `#e`/`#w` on the five rows split at the antimeridian. The join key. |
| `sensitivity_kind` | `platform_safety_zone`, `mpa`, `cable_corridor`, `wind_farm`, `restricted_area`. `pipeline_corridor` is in the vocabulary but has NO ROW this build (reserved; see README). |
| `source_collection` + `source_id` | Trace a row back to the input that published it. |
| `buffer_m` | Non-null only where this catalog computed a buffer (platform/most wind-farm zones, EMODnet cables); null on a producer's own polygon. |
| `coverage_region` | `us`, `eu`, or `gom`. `global` is reserved (would need `protected-areas/protectedseas-navigator`, not built). |

## Quirks a query will hit

- **No priority-difference partition**: overlapping rows (e.g. a cable corridor crossing an
  MPA) are both kept. Do not assume one `ST_Intersects` hit per position.
- `protection_level` is populated only for `mpa` rows (NOAA's own scale) and `restricted_area`
  rows (`boundary_type`); null everywhere else. It is NOT one cross-walked vocabulary across
  sources - see README.
- `authority` is sparse outside `mpa`/`restricted_area` (8,649 of 20,712 rows).
- A `wind_farm` row with `buffer_m IS NOT NULL` (631 rows) is a 500 m
  buffer around a point, almost certainly SMALLER than the farm's true extent. A `wind_farm`
  row with `buffer_m IS NULL` (600 rows) carries the farm's own outline.
- `coverage_region` `gom` has no `mpa` rows (US Gulf of Mexico MPAs are `coverage_region` `us`
  via protected-areas/noaa-mpa-inventory; `gom` is only infrastructure/offshore-structures platform zones).

## Recipes (tested against this release)

Is a vessel position inside any sensitive area, and which kinds (overlaps included)?

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -88.4920, 28.1909),  -- off Thunder Horse, Mississippi Canyon (platform zone)
         (235123456,   1.5500, 53.9200),  -- Hornsea Project 2, UK North Sea (wind farm)
         (538001234, -25.0000, 45.0000)   -- mid Atlantic: nothing here
)
SELECT v.mmsi, s.sensitive_id, s.sensitivity_kind, s.name, s.buffer_m, s.authority
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas-subdivided.parquet') s
  ON ST_Intersects(s.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, s.sensitivity_kind;
```

How much area does each sensitivity kind cover, and how many distinct areas (overlaps
included, so this is not a non-overlapping total)?

```sql
SELECT sensitivity_kind, round(sum(area_km2), 1) AS total_area_km2, count(*) AS areas
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet')
GROUP BY 1 ORDER BY 2 DESC;
```

Which cable corridors are within 1 km of a vessel position, buffered or not?

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(2.95, 51.65) AS g)  -- Dutch North Sea
SELECT s.sensitive_id, s.name, s.buffer_m, s.authority,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Centroid(s.geometry)),
                                ST_FlipCoordinates(pos.g))) AS centroid_metres
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet') s, pos
WHERE s.sensitivity_kind = 'cable_corridor'
  AND ST_DWithin(
        ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933', always_xy := true),
        ST_Transform(pos.g, 'OGC:CRS84', 'EPSG:6933', always_xy := true), 50000)
ORDER BY centroid_metres
LIMIT 5;
```

Trace a row back to everything its producer published about it:

```sql
SELECT s.sensitive_id, s.name, m.*
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet') s
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet') m
  ON m.site_id = s.source_id
WHERE s.source_collection = 'protected-areas/noaa-mpa-inventory'
LIMIT 5;
```

## Related collections

- [`protected-areas/noaa-mpa-inventory`](../../protected-areas/noaa-mpa-inventory/AGENTS.md), [`protected-areas/eea-natura2000-marine`](../../protected-areas/eea-natura2000-marine/AGENTS.md),
  [`maritime-security/marinecadastre-danger-zones-restricted-areas`](../../maritime-security/marinecadastre-danger-zones-restricted-areas/AGENTS.md), [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/AGENTS.md),
  [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/AGENTS.md), [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/AGENTS.md) and
  [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/AGENTS.md) - the seven inputs. Each keeps columns this table
  drops.
- `derived/maritime-zones-lookup` and `derived/risk-areas` (not yet built) answer adjacent
  "where is this vessel" questions this collection does not: EEZ/territorial-sea membership
  and war-risk/piracy listed areas, respectively.

## How this file was built

`tools/collections/build_sensitive-areas.py` reads the seven inputs' published GeoParquet from
`staging/publish/`, normalizes them onto one schema in DuckDB, buffers the inputs that need a
safety margin (`ST_Transform` to EPSG:6933 with `always_xy := true`, `ST_Buffer`, transform
back - never a bare `'EPSG:4326'` label), splits only the rows that actually cross the
antimeridian (module docstring, point 3 - never a blanket per-feature `ST_Dump`, which would
turn an archipelago-scale MPA into thousands of rows), and writes GeoParquet 2.0 with
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The license class
is computed by `tools/derived_common.py` from the inputs and checked against the registry
entry. Tiles:

```
(skipped)
```

z0-z12, largest tile 0 bytes, z0 tile
0 bytes.
