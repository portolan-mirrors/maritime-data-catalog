# Agent guide: US danger zones and restricted areas (33 CFR 334)

Polygons, one per designated area (422 rows, 422 with geometry, all tiled).
GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84 (transformed from the source's EPSG:4269), a `bbox`
covering column, Hilbert-sorted, zstd. US Government work, public domain; for planning, **not for
navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet`

## Keys

| Column | Use |
|---|---|
| `boundary_identifier` | CFR paragraph (`334.10(a)`), chart note (`See RNC 11490 (Note B)`) or FAA designator (`R-6604A`). 355 distinct values over 422 rows: the nearest thing to a key, not unique. |
| `cfr_section` | Derived section (`334.10`), null on the 22 non-CFR rows. Groups the areas of one regulation. |
| `state` | Two-letter postal abbreviation, for joining to US state data. |
| `contact` | The controlling office. Join on it to group a command's areas. |

The GeoPackage's `OBJECTID` is a row number in that file and is not republished.

## Quirks a query will hit

- **This is not a live activity picture.** A danger zone can be active intermittently and the
  layer says nothing about when. Treat a hit as "there is a reason to look", not "the range is hot".
- 22 rows have no CFR citation (chart notes and airspace designators), so
  `cfr_section` and `cfr_section_current` are null there. Use `IS FALSE`, not `= false`, when you
  filter on the currency flag, or three-valued logic will drop those rows silently.
- `agency_of_use` can name several agencies in one comma-separated string; `agency_primary` is the
  first of them.
- `effective_date` is the date of the *source edition*, not of the designation. Every row has one,
  and the values cluster on CFR annual-edition dates (2004 to 2022,
  8 distinct years).
- `boundary_description` is up to 2,688 characters and contains typographic quotes from the CFR.
- 0 rows carried a `boundary_source_url` that did not resolve when this
  release was built; the `gpo.gov/fdsys` links are rotting generally. Use `boundary_identifier`
  against [eCFR part 334](https://www.ecfr.gov/current/title-33/chapter-II/part-334) instead.
- One polygon ('Brickyard Creek and tributaries and the Broad River at Beaufort') is a degenerate
  four-vertex shape of 1e-06 km², so `area_km2` is not usable as a filter for "real" areas without
  a floor. It is kept because the rule is to keep every source row.
- Areas overlap each other and overlap anchorages and fairways; expect several rows per position.
- No polygon crosses the antimeridian, although the extent spans it.
- **DuckDB coordinate-order trap.** `ST_Contains` and `ST_Intersects` take this file's
  (longitude, latitude) geometry as published, but `ST_Area_Spheroid`, `ST_Distance_Sphere` and
  `ST_DWithin_Spheroid` read coordinates as (latitude, longitude) and need `ST_FlipCoordinates`,
  or points built in (lat, lon) order. `area_km2` and `perimeter_km` already account for it.

## Recipes (run against this release)

The join this collection exists for: is this vessel inside a danger zone or restricted area, whose
is it, and who controls entry?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -75.9900, 36.8500),   -- off Virginia Beach, VA
         (338111222, -117.2500, 32.6600),  -- San Diego approaches, CA
         (367999888, -81.3000, 30.3900)    -- off Jacksonville, FL
)
SELECT a.mmsi, d.boundary_name, d.boundary_type, d.agency_primary, d.contact,
       d.boundary_identifier, round(d.area_km2, 1) AS km2
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet') d
  ON ST_Contains(d.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi, d.area_km2;
```

Live-fire style areas by agency and total water reserved:

```sql
SELECT agency_primary, count(*) AS areas, round(sum(area_km2), 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet')
WHERE boundary_type IN ('Danger Zone', 'Danger Area', 'Missile Testing Area',
                        'Torpedo Testing Area', 'Test Area')
GROUP BY 1 ORDER BY 3 DESC;
```

The regulation's own words for one area, which is what you cite rather than the polygon:

```sql
SELECT boundary_identifier, boundary_type, boundary_type_definition,
       substr(boundary_description, 1, 240) AS description_start, instance_code
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet')
WHERE boundary_identifier = '334.10(a)';
```

Areas whose outline was traced from a chart note rather than from the CFR, which are the ones to
treat with most caution:

```sql
SELECT boundary_name, state, boundary_type, boundary_identifier, round(area_km2, 2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet')
WHERE boundary_source = 'Raster Navigational Charts'
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `maritime-security/emodnet-military-and-munitions-areas`: the European companion.
- `maritime-security/osm-restricted-areas`: global but patchy.
- `ports/marinecadastre-anchorage-areas`: naval anchorages often sit inside these areas.
- `shipping-traffic/noaa-shipping-fairways-lanes`: fairways are routed around them.
- `derived/risk-areas`: the planned collection that will union the risk layers.

## How this file was built

`tools/collections/build_marinecadastre-danger-zones-restricted-areas.py`:

1. Downloads `DangerZoneRestrictedArea.zip` with `marcommon.download` and extracts the single GeoPackage
   (`tools/collections/marinecadastre.py: fetch_gpkg`).
2. Reads layer `DangerZoneRestrictedArea` in DuckDB, transforms EPSG:4269 to OGC:CRS84, runs `ST_MakeValid`, and
   computes the geodesic size and centroid columns.
3. Fetches the [eCFR structure for title 33](https://www.ecfr.gov/api/versioner/v1/structure/2026-01-01/title-33.json) for `cfr_section_current`, and attaches
   the verbatim 33 CFR 334.2 definitions as `boundary_type_definition`.
4. HEADs each distinct `boundary_source_url` to measure link rot for the README.
5. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ℹ️  Spatial ordering not judged: this file has 1 row group. gpio checks spatial order from row-group statistics only from 8 row groups; a conformance validator such as rashid judges smaller files by their rows | Row groups: 1 | A typical query reads 100% of the bytes (efficiency undefined, area sum 1.00) | Spec Validation: | ✓ 40 checks passed*

Tiles (`--collapse` keeps the small coastal ranges visible at low zoom as points, which the
styles' circle layer draws):

```
(skipped)
```
