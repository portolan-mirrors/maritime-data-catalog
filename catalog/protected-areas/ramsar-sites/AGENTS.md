# Agent guide: Ramsar sites

Polygons, one per Ramsar site with a boundary (1,658 rows). GeoParquet 2.0, WKB
MultiPolygon in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. CC BY 4.0: credit
the Ramsar Convention Secretariat's RSIS, and the Secretariat asks for a link to any product
that uses it (itadmin@ramsar.org).

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites.parquet`
Subdivided companion (68,905 parts, at most 256 vertices): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites-subdivided.parquet`
Centroids, all 2,536 sites (points): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites-centroids.parquet`

## Keys

| Column | Use |
|---|---|
| `ramsar_id` | Ramsar site number. Unique: the primary key, and the id the Convention uses. Same in all three files. |
| `name`, `iso3`, `country` | As the RSIS records them. `name` is not unique. |
| `is_coastal_marine` | Derived flag: within about 1 km of the Natural Earth 10m ocean polygon. |
| `marine_area_percent` | Derived share of the site on that ocean polygon, 0 to 100. |

## Choice made: one row per site

The RSIS boundary layer has 7,468 features for 1,658 sites. This file dissolves them to
one row per `ramsar_id` and `boundary_features` counts the pieces. A join returns one row per
site. The original features are not kept.

## Which file to read

Use the subdivided companion for point-in-polygon work: 117 sites carry more than
10,000 vertices. A point can match several parts of one site, so group on `ramsar_id`. Use the
default file for one row per site or the exact boundary. Use the centroids for the
878 sites that have no boundary.

## Quirks a query will hit

- Most sites are inland. Filter `WHERE is_coastal_marine` before reading a match as an
  at-sea event. The flag is a screen against a 1:10m coastline, so it errs near small islands
  and lagoons.
- 878 of 2,536 sites have no polygon.
  A vessel can be inside one of them and match nothing here.
- A coastal site's polygon includes its land. A position on a beach can match.
- A Ramsar listing implies no fishing or transit rule.
- `source_area_ha` is the official area (read as hectares) and often disagrees with the
  measured `area_km2`.
- DuckDB spatial trap: planar predicates (`ST_Contains`, `ST_Intersects`) take this file's
  geometry as published, (longitude, latitude). `ST_Distance_Sphere` and the spheroid measures
  read (latitude, longitude), so wrap geometries in `ST_FlipCoordinates(...)` first.

## Recipes (run against this release)

Which coastal Ramsar site is this vessel in?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (265000000, 53.688, 36.8465),  -- inside Miankaleh Peninsula, Gorgan Bay and Lapoo-Zaghmarz Ab-bandan
         (265000001, 49.941, 37.4481),  -- inside Bujagh National Park
         (224555666, -30.0, 45.0)  -- open Atlantic, no site
)
SELECT a.mmsi, p.ramsar_id, any_value(p.name) AS site, any_value(p.country) AS country,
       any_value(p.setting) AS setting, any_value(p.marine_area_percent) AS pct_marine
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites-subdivided.parquet') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
WHERE p.is_coastal_marine
GROUP BY a.mmsi, p.ramsar_id
ORDER BY a.mmsi, p.ramsar_id;
```

The same question against the default file, for the full row:

```sql
LOAD spatial;
SELECT ramsar_id, name, country, setting, boundary_features, round(area_km2, 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites.parquet')
WHERE ST_Contains(geometry, ST_Point(53.688, 36.8465))
ORDER BY area_km2;
```

Distance from a vessel to the nearest site centroid, for the sites with no polygon:

```sql
LOAD spatial;
SELECT ramsar_id, name, iso3,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry),
                                ST_FlipCoordinates(ST_Point(53.688, 36.8465))) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites-centroids.parquet')
WHERE NOT has_boundary
ORDER BY km LIMIT 5;
```

Coastal sites per country:

```sql
SELECT iso3, any_value(country) AS country, count(*) AS coastal_sites,
       round(sum(area_km2), 0) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites.parquet')
WHERE is_coastal_marine
GROUP BY 1 ORDER BY coastal_sites DESC LIMIT 10;
```

## Related collections in this catalog

- `protected-areas/eea-natura2000-marine`: Natura 2000 marine and coastal sites (Europe).
  Many European Ramsar sites sit inside one.
- `protected-areas/noaa-mpa-inventory`: US MPAs, with protection level and fishing rules.
- `protected-areas/protectedseas-navigator`: global MPAs with regulation attributes.
- `maritime-zones/marineregions-eez`: whose waters the site sits in.

## How this file was built

`tools/collections/build_ramsar_sites.py`:

1. Pages `ramsar_sdi:features_published` and `ramsar_sdi:features_centroid_published` from the RSIS WFS 2.0.0
   (`outputFormat=application/json`, `SRSNAME=EPSG:4326`, a browser User-Agent), 100
   boundary features a page, and fails unless the count equals the service's `numberMatched`.
2. Dissolves the features of each `ramsarid` with `shapely.union_all` after `make_valid`,
   keeps polygonal parts, and checks a site's features agree on name, country and area.
3. Flags each site against the Natural Earth 10m ocean polygon as the README describes.
4. Checks no ring spans more than 180 degrees of longitude (0 cut).
5. Measures `area_km2` and `perimeter_km` with `pyproj.Geod`, takes a representative point.
6. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ✓ Data appears to be spatially ordered | Spec Validation: | ✓ 40 checks passed | ⚠ WARNING: ramsar-sites.parquet - Row count per group is very low. Target 10,000-200,000 rows per group*
7. Cuts the companion with `tools/collections/fisheries_subdivide.py`
   (1,658 polygons to 68,905 parts).

Tiles (`--collapse` keeps small sites visible at low zoom as points):

```
(skipped)
```
