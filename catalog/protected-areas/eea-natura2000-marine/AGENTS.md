# Agent guide: marine and coastal Natura 2000 sites

Polygons, one per Natura 2000 site in the marine and coastal subset (4,418 rows, all with
geometry, all tiled). GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84, a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0; attribute both the EEA and EMODnet (see the README).

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet`
Subdivided companion (215,177 parts, at most 256 vertices each): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine-subdivided.parquet`

## Keys

| Column | Use |
|---|---|
| `site_code` | The Natura 2000 site code (`SE0430147`). Unique over all 4,418 rows: the primary key, and the key the EEA's Standard Data Forms, the Natura 2000 viewer and every national dataset use. |
| `country_code` / `iso3` | ISO 3166-1 alpha-2 and alpha-3 of the Member State. 22 states; no `GBR`. |
| `site_type` | `A` SPA, `B` SCI/SAC, `C` both. `site_type_desc` and `directive` are the same fact in words. |

## Which file to read

Use the subdivided companion for point-in-polygon work: 371 sites carry more than
10,000 vertices and the heaviest 1,945,166, because these boundaries follow a coastline.
The companion's parts hold at most 256 vertices in 2,048-row row groups, so a bbox
filter skips almost all of the file. Use the default file for one row per site, the full
attribute set, or the exact boundary.

## Quirks a query will hit

- 1,617 of 4,418 sites have `marine_area_percent = 0`. They are included in
  the layer because they touch or lie within 1 km of the coastline. Filtering with
  `WHERE marine_area_percent > 0` excludes them.
- `is_marine_or_coastal` is true on every row. It is the producer's selection flag, so it
  discriminates nothing here and should not be read as an "is marine" flag.
- Nothing here says what is allowed. Natura 2000 conservation measures are national and are
  not in this dataset, so a match does not imply a fishing or transit restriction.
- Sites overlap: an SPA and an SCI covering the same water are two rows, and a `C` site is a
  third pattern again, so a query typically returns several rows per position.
- Coastal sites include their land. A position on a beach can match.
- `release_date` is per site, 1998-04-30 to 2024-02-01, and null on
  173 rows. It records when that specific site's record last changed; the
  dataset as a whole has no single vintage.
- `source_area_ha` is the Member State's reported area and disagrees with the measured
  `area_km2` by up to 223.6 km² on 12 sites.
- `site_name` is in the national language and script (Greek, Swedish, Croatian ...). Matching
  across datasets should use `site_code`.
- Null geometry: none. No polygon crosses the antimeridian.
- DuckDB measure trap: the planar predicates (`ST_Contains`, `ST_Intersects`) take this
  file's geometry as published, (longitude, latitude). The spheroid measures
  (`ST_Area_Spheroid`, `ST_Perimeter_Spheroid`) read coordinates as (latitude, longitude) and
  need `ST_FlipCoordinates`. `area_km2` and `perimeter_km` in this file were computed with
  `pyproj.Geod` and are already correct; the trap applies to any additional measurement computed
  directly from the geometry.

## Recipes (run against this release)

The join this collection exists for: which marine Natura 2000 site is this vessel in? Read the
subdivided companion, keep only sites with sea in them, and de-duplicate on `site_code`.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (265111222, 12.760182, 56.229512),  -- Kattegat, inside Jonstorp-Vegeåns mynning (SE)
         (247333444, 12.672729, 44.807015),  -- northern Adriatic, Delta del Po (IT3270025)
         (224555666, -1.90, 43.38)           -- Bay of Biscay, off the Basque coast
)
SELECT a.mmsi, p.site_code, any_value(p.site_name) AS site_name,
       any_value(p.site_type_desc) AS site_type, any_value(p.country_code) AS ms,
       any_value(p.marine_area_percent) AS pct_marine
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine-subdivided.parquet') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
WHERE p.marine_area_percent > 0
GROUP BY a.mmsi, p.site_code
ORDER BY a.mmsi, p.site_code;
```

The same question against the un-subdivided file, for the full attribute row:

```sql
LOAD spatial;
SELECT site_code, site_name, country, site_type_desc, directive, marine_area_percent,
       release_date, date_sac, round(area_km2, 2) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet')
WHERE ST_Contains(geometry, ST_Point(12.760182, 56.229512))
ORDER BY area_km2;
```

How much marine protected area each Member State reports, from the producer's own percentage:

```sql
SELECT country_code, iso3, count(*) AS sites,
       round(sum(area_km2 * marine_area_percent / 100), 1) AS marine_km2_est
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet')
WHERE marine_area_percent > 0
GROUP BY 1, 2 ORDER BY marine_km2_est DESC LIMIT 12;
```

Sites recognised as of Community importance but not yet designated a Special Area of
Conservation, the gap where conservation measures may not be in place yet:

```sql
SELECT country_code, count(*) AS sites, round(sum(area_km2), 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet')
WHERE date_sci IS NOT NULL AND date_sac IS NULL AND marine_area_percent > 0
GROUP BY 1 ORDER BY sites DESC LIMIT 10;
```

Wholly marine sites, largest first, the offshore part of the network:

```sql
SELECT site_code, site_name, country_code, site_type_desc, round(area_km2, 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet')
WHERE marine_area_percent = 100
ORDER BY km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `protected-areas/noaa-mpa-inventory`: the US equivalent, and unlike this one it carries
  protection level and fishing restrictions per site.
- [Protected Planet](https://www.protectedplanet.net/): the global protected-area database. Its
  terms forbid mirroring, so the catalog does not carry it (issue #1). Natura 2000 sites appear there too, keyed differently.
- `protected-areas/protectedseas-navigator`: the global open MPA layer with regulation
  attributes, pending the producer's confirmation.
- `infrastructure/emodnet-wind-farms` and `infrastructure/emodnet-oil-gas-installations`: from
  the same EMODnet Human Activities service, and the usual reason to ask whether a site is
  protected.
- `maritime-zones/marineregions-eez`: whose waters the site sits in.

## How this file was built

`tools/collections/build_eea-natura2000-marine.py`:

1. Fetches `emodnet:natura2000areas` from the EMODnet Human Activities WFS as GeoJSON in EPSG:4326
   through `tools/emodnet_ha.py`, which fails unless the service's `numberMatched` equals the
   features returned (4,418), and saves the service capabilities and the
   [metadata record](https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/ac911c34-1692-4642-a031-87bcb5822158) beside it.
2. Trims whitespace, renames to snake_case, maps `MS` to `iso3` and `DIRECTIVE` to `directive`
   from tables in the builder, and fails on any value not in them.
3. `shapely.make_valid`, then checks no ring spans more than 180 degrees of longitude
   (0 cut in this release).
4. Measures `area_km2` and `perimeter_km` with `pyproj.Geod` on the WGS 84 ellipsoid and takes a
   representative point for `point_lon`/`point_lat`.
5. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ℹ️  Spatial ordering not judged: this file has 1 row group. gpio checks spatial order from row-group statistics only from 8 row groups; a conformance validator such as rashid judges smaller files by their rows | Row groups: 1 | A typical query reads 100% of the bytes (efficiency undefined, area sum 1.00) | Spec Validation: | ✓ 40 checks passed | ⚠ WARNING: eea-natura2000-marine.parquet - Row group size is suboptimal. Recommended size is 64-256 MB | ⚠ WARNING: eea-natura2000-marine.parquet - Row count per group is outside recommended range (10,000-200,000)*
6. Cuts the companion with `tools/collections/fisheries_subdivide.py`
   (4,418 polygons to 215,177 parts, mean
   112.0 vertices, largest 297).

Tiles (`--collapse` keeps the small islet sites visible at low zoom as points, which the styles'
circle layer draws):

```
(skipped)
```
