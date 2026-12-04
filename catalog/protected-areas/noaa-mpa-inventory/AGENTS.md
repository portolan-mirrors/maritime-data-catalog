# Agent guide: US marine protected areas (NOAA MPA Inventory)

Polygons, one per inventory site (981 rows, 981 with geometry, all tiled).
GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
US Government work, public domain; **not for navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet`
Subdivided companion (66,968 parts, at most 256 vertices each): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory-subdivided.parquet`

## Keys

| Column | Use |
|---|---|
| `site_id` | NOAA's site identifier (`AK25`, `NPS10`). Unique over all 981 rows: the primary key. |
| `wdpa_id` | WDPA identifier where the site is registered there; null on 364 rows. Joins to `protected-areas/wdpa-marine` without mirroring WDPA data. |
| `protectedseas_id` | ProtectedSeas Navigator identifier; null on 6 rows, equal to `site_id` on all but 77. |
| `state` | USPS state or territory code, for joining to US state data. |
| `sovereign_iso3` | Always `USA`, for joining to AIS flag state and to this catalog's other collections. |

## Which file to read

Use the subdivided companion for point-in-polygon work. 48 sites carry more than
10,000 vertices and the heaviest 1,441,335, so a probe against the default file reads
whole Pacific-monument rings; the companion's parts hold at most 256 vertices and its
row groups are 2,048 rows, so a bbox filter skips almost all of it. Use the default file when you
want one row per site, the full attribute set, or the exact boundary.

## Quirks a query will hit

- **80 sites have no marine area** (`marine_area_percent = 0`): coastal-interface
  sites whose polygons are largely dry land. Filter on `marine_area_percent > 0` before calling a
  match "a vessel in an MPA".
- **Sites overlap.** A no-take zone inside a sanctuary is its own row. A position can return
  several rows; order by the strictness of `protection_level` rather than taking the first.
- **`protection_level` is the site's, not the water's.** Take `fishing_restrictions` for the
  fishing question, and read `Restrictions Unknown` (70 sites) as
  "not recorded".
- `anchoring_restrictions` and `vessel_restrictions` are null on 513 and
  533 sites: the source writes a single space there, and null means unrecorded.
- `established_year` and `wdpa_id` are null where the source writes `0`
  (60 and 364 rows).
- 17 sites are `Seasonal` and 13 `Conditional`, with no dates
  published for either.
- Producer typos survive in `marine_setting` (`MIxed`), `conservation_focus`
  (`Cultural Herittge`) and `protection_focus` (`Focal`).
- Null geometry: none. Invalid geometry: none after `shapely.make_valid`.
- **Antimeridian:** 4 polygon(s) spanned more than 180 degrees of longitude in the
  service's output and were cut at ±180 by this builder, so a naive bbox filter over the Pacific
  works. The extent still spans the antimeridian, because Wake Island and Guam sit east of it and
  Hawaii west.
- **DuckDB measure trap.** `ST_Contains`, `ST_Intersects` and the other planar predicates take
  this file's geometry as published, (longitude, latitude). The spheroid measures
  (`ST_Area_Spheroid`, `ST_Perimeter_Spheroid`) read their coordinates as (latitude, longitude)
  and return `nan` wherever |longitude| > 90, which is most of this collection. `area_km2` and
  `perimeter_km` here were computed with `pyproj.Geod` instead and are correct; the trap is for
  your own measurements.

## Recipes (run against this release)

The join this collection exists for: label each vessel position with the protected area it sits
in and what is allowed there. Read the subdivided companion and de-duplicate on `site_id`.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -166.0, 23.7),    -- Papahanaumokuakea, NW Hawaiian Islands
         (338111222, -120.47, 34.02),  -- Channel Islands, California
         (367999888, -81.42, 24.55)    -- Florida Keys
)
SELECT a.mmsi, p.site_id, any_value(p.site_name) AS site_name,
       any_value(p.protection_level) AS protection_level,
       any_value(p.fishing_restrictions) AS fishing_restrictions
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory-subdivided.parquet') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
GROUP BY a.mmsi, p.site_id
ORDER BY a.mmsi;
```

The same join against the un-subdivided file, which is the one to use when you want the whole
attribute row for one position:

```sql
LOAD spatial;
SELECT site_id, site_name, designation, gov_level, managing_agency, protection_level,
       fishing_restrictions, iucn_category, marine_area_percent, round(area_km2, 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet')
WHERE ST_Contains(geometry, ST_Point(-120.47, 34.02));
```

Where is fishing actually prohibited, and how much ocean does that cover? Marine sites only:

```sql
SELECT fishing_restrictions, count(*) AS sites,
       round(sum(source_marine_area_km2), 1) AS marine_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet')
WHERE marine_area_percent > 0
GROUP BY 1 ORDER BY marine_km2 DESC;
```

The strictest site at a position, when several overlap:

```sql
LOAD spatial;
WITH rank(protection_level, strictness) AS (
  VALUES ('No Access', 1), ('No Impact', 2), ('No Take', 3),
         ('Zoned w/No Take Areas', 4), ('Zoned Multiple Use', 5), ('Uniform Multiple Use', 6)
)
SELECT p.site_id, p.site_name, p.protection_level
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet') p JOIN rank r USING (protection_level)
WHERE ST_Contains(p.geometry, ST_Point(-81.42, 24.55))
ORDER BY r.strictness LIMIT 1;
```

Sites that line up with the World Database on Protected Areas, for a reader who holds WDPA under
its own licence:

```sql
SELECT site_id, site_name, wdpa_id, protection_level
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet')
WHERE wdpa_id IS NOT NULL
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `protected-areas/wdpa-marine`: the global MPA database, metadata only — its terms forbid
  mirroring. `wdpa_id` here is the join key.
- `protected-areas/protectedseas-navigator`: the global open MPA layer with protection-level and
  fishing-regulation attributes, pending the producer's confirmation. `protectedseas_id` is the
  join key.
- `protected-areas/eea-natura2000-marine`: the European equivalent, marine Natura 2000 sites.
- `maritime-zones/marineregions-eez` and `maritime-zones/marineregions-territorial-sea-12nm`:
  which jurisdiction the site sits in.
- `ports/marinecadastre-anchorage-areas` and
  `maritime-security/marinecadastre-danger-zones-restricted-areas`: the other US regulatory
  polygon layers, where a vessel stop means something different.

## How this file was built

`tools/collections/build_noaa-mpa-inventory.py`:

1. Pages `https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/NOAA_MPA_Inventory_2023/FeatureServer/0` with `where=1=1&outFields=*&outSR=4326&f=geojson`,
   `geometryPrecision=6` and `orderByFields=FID`, 100 features a page,
   and fails unless the number fetched equals the service's own `returnCountOnly` answer
   (981).
2. Trims whitespace, reads a blank string and the source's `0` sentinels as null, renames to
   snake_case, and adds `sovereign_iso3`.
3. `shapely.make_valid`, then cuts any ring spanning more than 180 degrees of longitude at ±180
   (4 row(s) in this release).
4. Measures `area_km2` and `perimeter_km` with `pyproj.Geod` on the WGS 84 ellipsoid, and takes a
   representative point for `point_lon`/`point_lat`.
5. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *Spatial Order Analysis: | ℹ️  Spatial ordering not judged: this file has 1 row group. gpio checks spatial order from row-group statistics only from 8 row groups; a conformance validator such as rashid judges smaller files by their rows | Row groups: 1 | A typical query reads 100% of the bytes (efficiency undefined, area sum 1.00) | Spec Validation: | ✓ 40 checks passed*
6. Cuts the companion with `tools/collections/fisheries_subdivide.py`
   (981 polygons to 66,968 parts, mean
   74.3 vertices, largest 256).

Tiles (`--collapse` keeps the small state reserves visible at low zoom as points, which the
styles' circle layer draws):

```
tylertoo tiles noaa-mpa-inventory.parquet noaa-mpa-inventory.pmtiles --layer-name noaa-mpa-inventory --max-zoom 10 --name "US marine protected areas (NOAA MPA Inventory)" --description "981 marine protected area polygons in United States federal, state, territorial, local and tribal jurisdiction, with level of protection and fishing restrictions" --attribution "NOAA Marine Protected Areas Center in joint effort with the US Department of the Interior, NOAA, National Ocean Service, Office of National Marine Sanctuaries" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --collapse --polygon-visibility 0 --include-property site_id --include-property site_name --include-property designation --include-property gov_level --include-property state --include-property managing_agency --include-property protection_level --include-property fishing_restrictions --include-property iucn_category --include-property marine_setting --include-property marine_area_percent --include-property established_year --include-property area_km2
```
