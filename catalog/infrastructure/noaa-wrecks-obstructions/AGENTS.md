# Agent guide: NOAA charted wrecks and obstructions (ENC Direct)

Points, one per charted wreck or obstruction per ENC usage band (72,445 rows,
72,445 with geometry, all tiled). GeoParquet 2.0, WKB point in OGC:CRS84, a `bbox`
covering column, Hilbert-sorted, zstd. US Government work, public domain; **not for navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet`

## Keys

| Column | Use |
|---|---|
| `enc_feature_id` | `<usage_band>-<feature_type>-<objectid>`. Unique in this file; the only safe key. |
| `objectid` | The service's `OBJECTID`. Unique only within one band and feature type. |
| `enc_cell` | The ENC cell (`DSNM`), e.g. `US5A1KFV.000`. Join to other ENC-derived data. |

There is no producer-wide stable wreck id: ENC objects are chart features, not database records.
Do not treat `objectid` as persistent across releases.

## Quirks a query will hit

- **One physical wreck can be several rows.** Usage bands are scale ranges, so the same feature is
  charted in more than one band. 60,757 distinct rounded positions carry the
  72,445 rows; 7,101 of them appear in more than one band. Deduplicate before
  counting wrecks (recipe below).
- `cat_wreck` and `cat_obstruction` arrive truncated by the service (30 and 25 characters).
  Use `cat_wreck_desc` / `cat_obstruction_desc`.
- `quality_of_sounding` and `technique_of_sounding` are comma-separated **numeric** S-57 codes;
  `*_desc` carries the decoded, `; `-joined meanings.
- No positional-quality column: the S-57 `QUAPOS` attribute is not exposed by these layers.
- `source_date` is an S-57 date string (`YYYYMMDD` or `YYYYMM`), not a date. Use `source_year`.
- Obstruction-only columns (`condition`, `nature_of_surface`, `nature_of_construction`,
  `nature_qualifying_terms`, `product`) are null on wreck rows, and `cat_wreck*` is null on
  obstruction rows.

## Recipes (run against this release)

Vessel points near a charted wreck or obstruction — the hazard flag this collection exists for.
A point layer needs a buffer, so this one takes everything within 2 km. Note the argument order:
`ST_DWithin_Spheroid` and `ST_Distance_Sphere` read coordinates as **(latitude, longitude)**, so
the AIS point is built `ST_Point(lat, lon)` and the published geometry is flipped.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -75.7600, 37.0100),   -- off Chincoteague, VA
         (311000123, -118.1900, 33.7150),  -- Long Beach outer harbour
         (538001234, -157.9950, 21.3550)   -- Pearl Harbor entrance
)
SELECT a.mmsi,
       w.enc_feature_id, w.feature_type, w.cat_wreck_desc, w.water_level_desc,
       w.value_of_sounding_m,
       round(ST_Distance_Sphere(ST_Point(a.lat, a.lon),
                                ST_FlipCoordinates(w.geometry))) AS metres
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet') w
  ON ST_DWithin_Spheroid(ST_Point(a.lat, a.lon), ST_FlipCoordinates(w.geometry), 2000)
ORDER BY a.mmsi, metres
LIMIT 10;
```

One row per physical feature: keep the largest-scale (highest-numbered) band at each position.

```sql
INSTALL spatial; LOAD spatial;
SELECT enc_feature_id, usage_band, feature_type, water_level_desc, value_of_sounding_m
FROM (
  SELECT *, row_number() OVER (
    PARTITION BY round(ST_X(geometry), 5), round(ST_Y(geometry), 5), feature_type
    ORDER BY usage_band_number DESC) AS rn
  FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet')
) WHERE rn = 1
LIMIT 5;
```

Dangerous wrecks that are awash or submerged, worst first:

```sql
SELECT enc_feature_id, object_name, cat_wreck_desc, water_level_desc, value_of_sounding_m,
       quality_of_sounding_desc
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet')
WHERE feature_type = 'wreck'
  AND cat_wreck_desc = 'dangerous wreck'
  AND water_level_desc IN ('awash', 'always under water/submerged')
ORDER BY value_of_sounding_m NULLS LAST
LIMIT 10;
```

Counts by usage band and feature type, which is the table in the README:

```sql
SELECT usage_band, usage_band_number,
       count(*) FILTER (WHERE feature_type = 'wreck') AS wrecks,
       count(*) FILTER (WHERE feature_type = 'obstruction') AS obstructions,
       count(*) AS rows
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet')
GROUP BY 1, 2 ORDER BY 2;
```

## Related collections in this catalog

- `infrastructure/osm-offshore-platforms` and `infrastructure/boem-gom-platforms`: fixed
  structures, the other reason a track diverts.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: US military danger zones.
- `ports/marinecadastre-anchorage-areas`: anchorage grounds, where wrecks matter most.
- `derived/offshore-structures`: the planned union of the structure layers.

## How this file was built

`tools/collections/build_noaa-wrecks-obstructions.py`:

1. For each of the six usage bands, reads the feature count of the band's `Obstruction_point` and
   `Wreck_point` layer from `https://encdirect.noaa.gov/arcgis/rest/services/encdirect/<service>/MapServer/<layer>/query?returnCountOnly=true`, then
   pages the layer in 1,000-feature GeoJSON requests (`outSR=4326`, ordered by `OBJECTID`)
   with `marcommon.download` into `sources/noaa-wrecks-obstructions/`.
2. Unions the pages in DuckDB, decodes the S-57 coded attributes from the code lists transcribed
   in the builder (cross-checked against GDAL's copy of S-57 Appendix A at build time:
   *MISMATCH VERDAT: ids [30]*), and runs `ST_MakeValid`.
3. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.

Tiles:

```
tylertoo tiles noaa-wrecks-obstructions.parquet noaa-wrecks-obstructions.pmtiles --layer-name noaa-wrecks-obstructions --max-zoom auto:14 --name "NOAA charted wrecks and obstructions" --description "Charted wreck and obstruction points from NOAA ENC Direct to GIS, all six S-57 usage bands" --attribution "NOAA Office of Coast Survey, ENC Direct to GIS (US Government work, public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --point-thinning 1 --min-zoom 0 --include-property enc_feature_id --include-property feature_type --include-property usage_band --include-property usage_band_number --include-property objl_desc --include-property object_name --include-property cat_wreck_desc --include-property cat_obstruction_desc --include-property water_level_desc --include-property value_of_sounding_m --include-property quality_of_sounding_desc --include-property source_year --include-property source_kind
```
