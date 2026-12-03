# Agent guide: US shipping fairways, lanes and zones (NOAA)

Polygons, one per charted zone (332 rows, 332 with geometry, all tiled).
GeoParquet 2.0, WKB Polygon in OGC:CRS84 (the source shapefile is already WGS 84; no
reprojection), a `bbox` covering column, Hilbert-sorted, zstd. US Government work, public domain;
for planning, **not for navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet`

## Keys

| Column | Use |
|---|---|
| none | **The source has no identifier column at all.** There is no stable key; `OBJL`, `THEMELAYER`, `INFORM` and `OBJNAM` are the only source columns. |
| `theme_layer` | The classification to group and filter on (8 values, all populated). |
| `objl_acronym` | The S-57 class token (`TSSLPT`, `RESARE`, …) for cross-referencing an ENC. |

If you need a key, hash `theme_layer || coalesce(object_name,'') || coalesce(information,'') ||
ST_AsText(geometry)`; it will not survive a source re-release.

## Quirks a query will hit

- **No ids, no dates.** Nothing identifies or dates an individual polygon.
- The rule is in `information`, which is null on 153 rows, and
  `object_name` is null on 302.
- `objl` is stored as text in the shapefile; it is parsed to an integer here.
- One S-57 class covers several theme layers (`RESARE` covers areas to be avoided, right-whale
  speed restrictions and particularly sensitive sea areas), so group on `theme_layer`.
- Zones overlap each other by design — a lane sits inside a precautionary area — so a vessel
  position commonly matches several rows. Sum of `area_km2` is not a map area.
- The file is a 2020 snapshot of a layer InPort says is maintained weekly. Recent IMO routeing
  measures will be missing.
- Right-whale speed restrictions are **seasonal** and this file says nothing about when they
  apply; a hit is not a violation.
- The extent touches both ±180° but no polygon crosses the antimeridian.
- **DuckDB coordinate-order trap.** `ST_Contains` and `ST_Intersects` take this file's
  (longitude, latitude) geometry as published, but `ST_Area_Spheroid`, `ST_Distance_Sphere` and
  `ST_DWithin_Spheroid` read coordinates as (latitude, longitude) and need `ST_FlipCoordinates`,
  or points built in (lat, lon) order. `area_km2` and `perimeter_km` already account for it.

## Recipes (run against this release)

The join this collection exists for: which traffic zones is this vessel in, and what do they ask
of it?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, sog_knots, lon, lat) AS (
  VALUES (366123456, 12.0, -122.7272, 37.4839),  -- San Francisco TSS, western approach lane
         (338111222, 14.5, -122.6950, 37.4801),  -- the separation zone beside it
         (367999888, 9.0, -89.6088, 29.2406)     -- Mississippi River fairway, Gulf of Mexico
)
SELECT a.mmsi, a.sog_knots, z.theme_layer, z.restriction_class, z.objl_acronym,
       coalesce(z.object_name, '(unnamed)') AS name,
       substr(coalesce(z.information, ''), 1, 70) AS chart_note
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet') z
  ON ST_Intersects(z.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi, z.area_km2;
```

Vessels over 10 knots inside a right-whale speed-restriction zone — the check the zones exist
for, remembering that the restriction is seasonal and this file carries no dates:

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, sog_knots, lon, lat) AS (
  VALUES (366123456, 14.2, -81.0000, 30.7000),
         (338111222, 8.0, -81.0000, 30.7000)
)
SELECT a.mmsi, a.sog_knots, z.theme_layer, substr(z.information, 1, 80) AS chart_note
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet') z
  ON ST_Intersects(z.geometry, ST_Point(a.lon, a.lat))
WHERE z.theme_layer = 'Speed Restrictions/Right Whales' AND a.sog_knots > 10;
```

The traffic structure of one approach, largest zone first:

```sql
INSTALL spatial; LOAD spatial;
SELECT theme_layer, restriction_class, objl_acronym, round(area_km2, 2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet')
WHERE ST_Intersects(geometry,
                    ST_MakeEnvelope(-123.0, 37.3, -122.2, 38.0))
ORDER BY area_km2 DESC LIMIT 10;
```

Everything whose chart note cites an IMO instrument:

```sql
SELECT theme_layer, coalesce(object_name, '(unnamed)') AS name,
       substr(information, 1, 90) AS chart_note, round(area_km2, 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet')
WHERE cites_imo
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `shipping-traffic/osm-traffic-separation`: the global, patchier companion.
- `shipping-traffic/worldbank-shipping-traffic-density`: where ships actually went, as a raster.
- `ports/marinecadastre-anchorage-areas`: fairway anchorages sit alongside these fairways.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: fairways are routed around
  military areas.
- `derived/traffic-corridors`: the planned synthesis of the traffic layers.

## How this file was built

`tools/collections/build_noaa-shipping-fairways-lanes.py`:

1. Downloads `shippinglanes.zip` with `marcommon.download` and extracts the shapefile
   (`tools/collections/marinecadastre.py: fetch_zip`).
2. Reads layer `shippinglanes` in DuckDB, runs `ST_MakeValid` (no reprojection: the `.prj` is WGS 84),
   decodes `OBJL` from the S-57 object catalogue, groups the theme layers into
   `restriction_class`, and computes the geodesic size and centroid columns.
3. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ℹ️  Spatial ordering not judged: this file has 1 row group. gpio checks spatial order from row-group statistics only from 8 row groups; a conformance validator such as rashid judges smaller files by their rows | Row groups: 1 | A typical query reads 100% of the bytes (efficiency undefined, area sum 1.00) | Spec Validation: | ✓ 40 checks passed*

Tiles (no `--collapse`: these zones are tens to hundreds of kilometres across and draw as real
shapes at low zoom):

```
(skipped)
```
