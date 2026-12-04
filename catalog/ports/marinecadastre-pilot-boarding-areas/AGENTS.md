# Agent guide: US pilot boarding areas (MarineCadastre)

Polygons, one per boarding area (168 rows, 168 with geometry, all tiled).
GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84 (transformed from the source's EPSG:4269), a `bbox`
covering column, Hilbert-sorted, zstd. US Government work, public domain; for planning, **not for
navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet`

## Keys

| Column | Use |
|---|---|
| `station_name` | The pilot station. 159 distinct values over 168 rows, so not unique; 7 names repeat. |
| `station_name` + `description` | Unique in this release, and the pair to join or group on. |

The source publishes no id column at all, and the GeoPackage's `OBJECTID` is a row number in that
file, so it is deliberately not republished. A stable key across releases can be built by
hashing `station_name || description`.

## Quirks a query will hit

- No dates. Nothing in the layer says when a boarding area was established or revised.
- `description` is the authority and the polygon is a digitisation of it; 2 values
  contain a literal newline.
- `offset_distance_nm` and `offset_bearing_deg` are parsed out of that text by this catalog and are
  null where the text does not give them (54 and
  114 rows respectively).
- The extent spans the antimeridian (Attu Island to Guam) but no polygon crosses it.
- Boarding areas can overlap an anchorage or a fairway, so a vessel position can match more than
  one collection at once; this is expected, not an error.
- DuckDB coordinate-order trap: the planar predicates (`ST_Contains`, `ST_Intersects`) take
  this file's (longitude, latitude) geometry as published, but DuckDB spatial's spheroid and sphere
  measures (`ST_Area_Spheroid`, `ST_Distance_Sphere`, `ST_DWithin_Spheroid`) read coordinates as
  (latitude, longitude) and need `ST_FlipCoordinates` on both arguments. `area_km2` and
  `perimeter_km` in this file already account for it.

## Recipes (run against this release)

The join this collection exists for: is this slow-moving vessel sitting in a pilot boarding area?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, sog_knots, lon, lat) AS (
  VALUES (366123456, 0.4, -73.8075, 40.4464),   -- New York pilot boarding area
         (538001234, 1.1, -118.1835, 33.6974),  -- Long Beach, CA
         (311000123, 0.2, -123.4000, 48.1567)   -- Port Angeles, WA
)
SELECT a.mmsi, a.sog_knots, p.station_name, p.description_kind,
       replace(p.description, chr(10), ' ') AS description
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet') p
  ON ST_Intersects(p.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi;
```

Which boarding areas are nearest to a position, measured to the polygon centroid in metres.
`ST_Distance_Spheroid` takes points only, and reads them as (latitude, longitude), so this uses
the published `point_lat` / `point_lon` centroid columns in that order:

```sql
INSTALL spatial; LOAD spatial;
SELECT station_name, description_kind,
       round(ST_Distance_Spheroid(ST_Point(point_lat, point_lon),
                                  ST_Point(40.50, -74.05))) AS metres_to_centroid
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet')
ORDER BY metres_to_centroid LIMIT 5;
```

Stations with more than one boarding area, which is why `station_name` is not a key:

```sql
SELECT station_name, count(*) AS areas, round(sum(area_km2), 2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet')
GROUP BY 1 HAVING count(*) > 1
ORDER BY 2 DESC, 1;
```

Boarding areas whose description gives a distance and a true bearing, which are the ones that can
be checked against a chart:

```sql
SELECT station_name, offset_distance_nm, offset_bearing_deg,
       replace(description, chr(10), ' ') AS description
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet')
WHERE description_kind = 'distance and bearing'
ORDER BY offset_distance_nm DESC LIMIT 10;
```

## Related collections in this catalog

- `ports/marinecadastre-anchorage-areas`: where the ship waits before or after boarding.
- `ports/nga-world-port-index`: the port the pilot station serves.
- `shipping-traffic/noaa-shipping-fairways-lanes`: boarding areas usually sit at the seaward end
  of a fairway or inside a precautionary area.
- [`ports/port-approaches`](../port-approaches/README.md): the partition of port waters built from these areas and the OSM harbours.

## How this file was built

`tools/collections/build_marinecadastre-pilot-boarding-areas.py`:

1. Downloads `PilotBoardingArea.zip` with `marcommon.download` and extracts the single GeoPackage
   (`tools/collections/marinecadastre.py: fetch_gpkg`).
2. Reads layer `PilotBoardingArea` in DuckDB, transforms EPSG:4269 to OGC:CRS84, runs `ST_MakeValid`,
   computes the geodesic size columns, and parses `description` with the regular expressions
   `^ *([0-9]+(\.[0-9]+)?) *nm`, `([0-9]{1,3}) *° *true` and `[0-9]+°[0-9]+'`.
3. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ℹ️  Spatial ordering not judged: this file has 1 row group. gpio checks spatial order from row-group statistics only from 8 row groups; a conformance validator such as rashid judges smaller files by their rows | Row groups: 1 | A typical query reads 100% of the bytes (efficiency undefined, area sum 1.00) | Spec Validation: | ✓ 40 checks passed*

Tiles (`--collapse` keeps these small polygons visible at low zoom as points, which the styles'
circle layer draws):

```
(skipped)
```
