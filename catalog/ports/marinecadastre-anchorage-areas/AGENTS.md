# Agent guide: US anchorage areas (MarineCadastre, 33 CFR 110)

Polygons, one per paragraph of 33 CFR part 110 that designates an area of water
(679 rows, 679 with geometry, all tiled). GeoParquet 2.0, WKB MultiPolygon in
OGC:CRS84 (transformed from the source's EPSG:4269), a `bbox` covering column, Hilbert-sorted,
zstd. US Government work, public domain; for planning, **not for navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet`

## Keys

| Column | Use |
|---|---|
| `code_federal_regulations` | The CFR paragraph, e.g. `110.4(b)(1)`. 655 distinct values over 679 rows: the closest thing to a primary key, but not unique. |
| `cfr_section` | Derived section, e.g. `110.4`. Groups the polygons of one regulation (162 distinct). |
| `anchorage_name` + `location` | Human-readable pair; `anchorage_name` alone repeats across harbours. |

There is no producer-assigned stable id. The GeoPackage's `OBJECTID` is a row number in that file
and is deliberately not published here.

## Quirks a query will hit

- Vintage: the data is the CFR of 2022-11-17 with no planned maintenance.
  `cfr_section_current` records whether each cited section still exists in the live eCFR
  (0 rows fail that check in this release); it cannot detect a boundary amended in
  place.
- Not every row is a part 110 anchorage. `cfr_part` is `166`, `165` or `150` on 30 rows
  (fairway anchorages, regulated navigation areas, a deepwater port). Filter on `cfr_part = '110'`
  to restrict to anchorages designated under the anchorage regulations.
- `anchorage_type` is the producer's own word, with no published code list. Nine of the fifteen
  values have fewer than twenty rows.
- `location` carries the state as a free-text suffix (`'Penobscot Bay, ME'`), not as a column.
- Null geometry: none. Invalid geometry: none after `ST_MakeValid`.
- No polygon crosses the antimeridian, although the extent spans it (Guam and Alaska are separate
  polygons on either side), so a naive bbox filter over the Pacific still works.
- Anchorages overlap: a point can fall in a special anchorage area and an anchorage ground at
  once. Expect more than one row per vessel position.
- DuckDB coordinate-order trap: `ST_Contains`, `ST_Intersects` and the rest of the planar
  predicates take this file's geometry as published, (longitude, latitude). DuckDB spatial's
  spheroid and sphere measures (`ST_Area_Spheroid`, `ST_Perimeter_Spheroid`,
  `ST_Distance_Sphere`, `ST_DWithin_Spheroid`), however, read their coordinates as
  (latitude, longitude), so they need `ST_FlipCoordinates` on both arguments or they silently
  return the wrong number (and `nan` where |longitude| > 90). Checked against DuckDB spatial
  1.5.6: London to Paris is 343.5 km flipped and 403.6 km unflipped. `area_km2` and
  `perimeter_km` in this file are already correct; the trap applies only to measurements computed
  directly with these functions.

## Recipes (run against this release)

The join this collection exists for: label each vessel position with the anchorage it sits in.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -69.0527, 44.2123),   -- Anchorage A, Penobscot Bay, ME
         (338111222, -94.7548, 29.3496),   -- Bolivar Roads Channel Anchorage B, Galveston, TX
         (367999888, -94.6221, 29.1906)    -- Galveston Entrance fairway anchorage
)
SELECT a.mmsi, p.anchorage_name, p.location, p.anchorage_type,
       p.code_federal_regulations, p.cfr_subpart, round(p.area_km2, 2) AS km2
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi, p.area_km2;
```

Anchorages whose regulation has since been removed from title 33 of the CFR. In this release the
answer is none, so the query below returns no rows:

<!-- empty-ok -->
```sql
SELECT cfr_section, count(*) AS polygons, any_value(location) AS example_location
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet')
WHERE NOT cfr_section_current
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
```

Designated anchorage area per state, from the free-text `location` suffix:

```sql
SELECT regexp_extract(location, ',\s*([A-Z]{2})$', 1) AS state,
       count(*) AS polygons, round(sum(area_km2), 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet')
WHERE regexp_matches(location, ',\s*[A-Z]{2}$')
GROUP BY 1 ORDER BY 3 DESC LIMIT 10;
```

Explosives and naval anchorages, which are the ones an unexpected vessel stop inside should raise
a question about:

```sql
SELECT anchorage_name, location, anchorage_type, code_federal_regulations, round(area_km2, 2) km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet')
WHERE anchorage_type IN ('explosives', 'naval')
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `ports/marinecadastre-pilot-boarding-areas`: where the pilot boards, from the same producer.
- `ports/nga-world-port-index` and `ports/osm-harbours`: the port the anchorage serves.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: the other US regulatory
  polygon layer; a stop inside one of those means something different.
- `shipping-traffic/noaa-shipping-fairways-lanes`: fairway anchorages (`anchorage_type = 'fairway'`)
  sit beside the fairways in that collection.

## How this file was built

`tools/collections/build_marinecadastre-anchorage-areas.py`:

1. Downloads `Anchorage.zip` from MarineCadastre's download path with `marcommon.download` and extracts
   the single GeoPackage (`tools/collections/marinecadastre.py: fetch_gpkg`).
2. Reads layer `Anchorage` in DuckDB, transforms EPSG:4269 to OGC:CRS84, runs `ST_MakeValid`, and
   computes the geodesic area, perimeter and centroid columns.
3. Fetches the [eCFR structure for title 33](https://www.ecfr.gov/api/versioner/v1/structure/2026-01-01/title-33.json) and sets `cfr_section_current` from it
   (4,693 sections in part 110 at build time).
4. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ℹ️  Spatial ordering not judged: this file has 1 row group. gpio checks spatial order from row-group statistics only from 8 row groups; a conformance validator such as rashid judges smaller files by their rows | Row groups: 1 | A typical query reads 100% of the bytes (efficiency undefined, area sum 1.00) | Spec Validation: | ✓ 40 checks passed*

Tiles (`--collapse` keeps these small polygons visible at low zoom as points, which the styles'
circle layer draws):

```
(skipped)
```
