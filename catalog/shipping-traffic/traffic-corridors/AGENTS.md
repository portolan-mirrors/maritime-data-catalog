# Agent guide: shipping corridors (derived)

859,429 rows, one per corridor part, built here from
[`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md). GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox` covering column,
Hilbert-sorted, zstd. `license_class` `open`, computed from the input; attribute
"Derived by the Portolan maritime-data-catalog from the World Bank / IMF Global Shipping Traffic Density rasters (Cerdeiro et al., 2020).".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors.parquet`
Subdivided companion (join-friendly parts, ~256 vertices each, 2,691,704 rows):
`https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors-subdivided.parquet`

This is a historical baseline from 2015-2021, not a legal route, and not current traffic. Read
"Historical baseline, not current traffic" and "Corridors are emergent traffic, not legal
routes" in README.md before using this collection in anything that implies regulatory or
navigational authority.

## Keys

| Column | Use |
|---|---|
| `corridor_id` | Derived, stable only within this build: `<vessel_class>:<density_band>:<sequence>`. |
| `vessel_class` | One of `all`, `commercial`, `fishing`, `oil_gas`, `passenger`, `leisure`. Which of the six World Bank density layers this corridor came from. |
| `density_band` | One of `high`, `very_high`, `core`: p90, p99 and p99.9 of that vessel class's own density, over water cells. |
| `pct_threshold` | `'90'`, `'99'` or `'99.9'`: which percentile defines this row's `density_band`. |
| `min_density` / `max_density` | The band's own threshold bounds for this vessel class (not a per-polygon statistic): see README.md's threshold table. |
| `area_km2` | Derived, measured in EPSG:6933. |
| `source_layer` | Always `shipping-traffic/worldbank-shipping-traffic-density`: the one input. |

## Thresholds this build computed (raw density units; README.md has the full table with water-cell counts and observed max)

| `vessel_class` | p90 | p99 | p99.9 |
|---|---:|---:|---:|
| all | 1 | 18,291,949 | 33,976,605 |
| commercial | 1 | 18,281,843 | 33,914,076 |
| fishing | 0 | 1 | 11 |
| oil_gas | 0 | 0 | 0 |
| passenger | 0 | 0 | 3 |
| leisure | 0 | 0 | 670,470 |

## Quirks a query will hit

- A historical baseline, 2015-2021 only. No post-2021 Red Sea diversion or Panama Canal
  drought rerouting exists anywhere in this collection.
- Not a legal traffic separation scheme. `ST_Intersects` against this table answers "was
  there a lot of recorded AIS density here, 2015-2021", never "is a vessel required to be here".
- Each `vessel_class` has its own thresholds. Do not compare `min_density` across classes as
  though they shared a scale; `fishing`'s p90 is three to four orders of magnitude below `all`'s.
- Density is a relative index, not a count. See [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md).
- Moving and stationary vessels are mixed. A busy anchorage can register as a `core` corridor
  the same way a strait does.
- A corridor can be large and complex. Use `traffic-corridors-subdivided.parquet` for a point-in-polygon join over
  millions of AIS positions; the main table is for everything else.
- Coverage stops at about 85 N / 85 S.

## Recipes (tested against this release)

Is a vessel position on a known shipping corridor, or off-route, and in which band:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (236123456,   1.26, 51.05),  -- Dover Strait
         (538001234, -30.00, 20.00)   -- mid-Atlantic, away from any lane
)
SELECT v.mmsi, v.lon, v.lat, c.vessel_class, c.density_band, c.corridor_id
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors.parquet') c
  ON c.vessel_class = 'all' AND ST_Intersects(c.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Is a vessel broadcasting a cargo-like AIS ship type sitting inside a `fishing` corridor: a
simple fishing-gear or dark-fleet screen.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ais_ship_type, lon, lat) AS (
  VALUES (111222333, 'CONTAINER SHIP', 5.00, 60.50),  -- a cargo type reporting inside a fishing ground
         (111222334, 'FISHING VESSEL',  5.00, 60.50)
)
SELECT v.mmsi, v.ais_ship_type, v.lon, v.lat, f.density_band, f.corridor_id,
       (v.ais_ship_type NOT IN ('FISHING VESSEL', 'TRAWLER')) AS cargo_type_in_fishing_ground
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors.parquet') f
  ON f.vessel_class = 'fishing' AND ST_Intersects(f.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

How much `core` corridor area does each vessel class carry, using the subdivided companion so the
join does not read one enormous multipart geometry:

```sql
INSTALL spatial; LOAD spatial;
SELECT vessel_class, round(sum_distinct_area, 1) AS core_km2 FROM (
  SELECT vessel_class, sum(area_km2) FILTER (WHERE part_index = 0) AS sum_distinct_area
  FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors-subdivided.parquet')
  WHERE density_band = 'core'
  GROUP BY vessel_class, corridor_id
) GROUP BY vessel_class ORDER BY 2 DESC;
```

## Related collections

- [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/AGENTS.md): the sole input, including the sampling recipes this
  collection's thresholds were computed from.
- `shipping-traffic/noaa-shipping-fairways-lanes` and `shipping-traffic/osm-traffic-separation`:
  the charted, legally authoritative alternative, where this collection is only an emergent read
  of recorded traffic.
- `ports/port-approaches`: subtracting known port and anchorage areas from this
  collection's corridors is the fix for "moving and stationary vessels are mixed".

## How this file was built

`tools/collections/build_traffic-corridors.py` runs the six-step pipeline in the module
docstring: verifies the six World Bank layers already share one grid, warps GEBCO onto it for a
water mask, computes each vessel class's own p90/p99/p99.9 thresholds over water cells with an
exact `gdal.Band.GetHistogram` pass in log space, classifies and sieves
(`gdal_sieve.py -st 16`), polygonizes per 6000x6000 pixel tile, then DuckDB
validates, simplifies, filters, unions by `(vessel_class, density_band)`, explodes and writes
GeoParquet 2.0 with `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.
The license class is computed by `tools/derived_common.py` from the input and checked against
the registry entry. Tiles:

```
tylertoo tiles tiles-input.parquet traffic-corridors.pmtiles --layer-name traffic-corridors --max-zoom 10 --name "Shipping corridors" --description "Vectorized global shipping corridors from the World Bank / IMF shipping traffic density rasters, by vessel class and density band - not a legal traffic separation scheme" --attribution "Derived by the Portolan maritime-data-catalog from the World Bank / IMF Global Shipping Traffic Density rasters (Cerdeiro et al., 2020)." --spill-dir <tmp dir> --memory-limit 1500MB -f --include-property corridor_id --include-property vessel_class --include-property density_band --include-property pct_threshold --include-property min_density --include-property max_density --include-property area_km2
```

Largest tile 511,949 bytes, z0 tile 240,533 bytes, zooms
z0-z10. z0 holds 11,542 of the 859,429 rows,
z2 100,904, z4 546,537, and z10 carries
284,163 distinct `corridor_id` values.
