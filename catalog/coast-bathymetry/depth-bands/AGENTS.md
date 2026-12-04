# Agent guide: depth bands (derived)

148,477 rows, one per generalized isobath band polygon, built here from
coast-bathymetry/gebco-2025-grid. GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox`
covering column, Hilbert-sorted, zstd. `license_class` `open`, computed from the input;
attribute "Derived by the Portolan maritime-data-catalog from the GEBCO 2025 Grid (GEBCO Compilation Group, 2025).".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.parquet`
Subdivided companion (join-friendly parts, ~256 vertices each, 226,104 rows): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands-subdivided.parquet`

**This is not a navigational product.** Band edges are generalized to roughly a kilometre
(900 m averaging, ~200 m simplification) from
[GEBCO](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)'s own
interpolated model.
Use it for draft-feasibility screening and spoof detection, never for passage planning.

## Keys

| Column | Use |
|---|---|
| `band_id` | Derived, stable only within this build: a row's surrogate key. |
| `band_code` | One of `0_10`, `10_20`, `20_50`, `50_200`, `200_1000`, `1000_4000`, `deep`. The join target for "which band is this point in". |
| `band_min_m` / `band_max_m` | Elevation bounds of the band, metres, positive up (so both are <= 0 here). `deep`'s `band_min_m` is the averaged grid's own observed minimum, not a fixed edge. |
| `shoal` | Derived: `band_max_m > -20`, i.e. `band_code` in (`0_10`, `10_20`). The grounding/anchoring flag. |
| `area_km2` | Derived, measured in EPSG:6933. |

| `band_code` | `band_min_m` | `band_max_m` |
|---|---:|---:|
| `0_10` | -10 | 0 |
| `10_20` | -20 | -10 |
| `20_50` | -50 | -20 |
| `50_200` | -200 | -50 |
| `200_1000` | -1000 | -200 |
| `1000_4000` | -4000 | -1000 |
| `deep` | -10916 | -4000 |

## Quirks a query will hit

- **No row for land or ice.** Every cell with elevation >= 0 m in the averaged grid is excluded
  from the polygonize step entirely; a point that returns nothing here is on land (or the point
  is wrong), not "unsurveyed water".
- **Band edges are ~900 m / ~200 m generalized**, from `gdalwarp -r average` and
  `ST_SimplifyPreserveTopology`. Do not read a boundary here as a sounding or a charted isobath.
- **Single polygon per row.** The raster's multi-part regions are exploded with `ST_Dump` before
  the area filter, so `ST_GeometryType(geometry)` is always `POLYGON`, never `MULTIPOLYGON`.
- **A real-world contiguous feature (an ocean basin's `deep` band) is split across many rows**,
  both because the tiled polygonize cuts at 30 degree seams and because large polygons
  are the exact case the `depth-bands-subdivided.parquet` companion exists for. `GROUP BY band_code` before
  reading "how many deep-ocean regions exist" from `count(*)`.

## Recipes (tested against this release)

Which depth band is a vessel position in, and is it shoal water:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -88.4920, 28.1909),  -- Gulf of Mexico shelf
         (999000111,  142.2000, 11.3500),  -- Mariana Trench: deep
         (538001234,    2.3500, 51.9000)   -- Dover Strait: very shallow
)
SELECT v.mmsi, v.lon, v.lat, d.band_code, d.band_min_m, d.band_max_m, d.shoal
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.parquet') d
  ON ST_Intersects(d.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Draft-feasibility screen: can a vessel of a given draft safely be where it says it is? A vessel
whose draft does not fit comfortably inside its reported band's minimum depth is either in a
band too shallow for it (a spoofed or erroneous position) or is a shallow-draft vessel for which
the band is irrelevant:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, draft_m, lon, lat) AS (
  VALUES (211234567, 14.5,  -88.4920, 28.1909),  -- a laden tanker-depth draft
         (211234568, 14.5,    2.3500, 51.9000)   -- same draft, Dover Strait: suspect
)
SELECT v.mmsi, v.draft_m, d.band_code, d.band_min_m, d.band_max_m,
       CASE WHEN -d.band_min_m < v.draft_m THEN 'band too shallow for reported draft: check position'
            ELSE 'band depth is consistent with the reported draft' END AS screen
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.parquet') d
  ON ST_Intersects(d.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Count distinct shoal-water area within 50 km of a point, using the subdivided companion so the
join does not read one enormous multipart geometry:

```sql
INSTALL spatial; LOAD spatial;
WITH pt AS (SELECT ST_Point(2.35, 51.90) AS g, ST_Transform(ST_Point(2.35, 51.90), 'OGC:CRS84', 'EPSG:6933') AS g6933)
SELECT round(sum(ST_Area(ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933'))) / 1e6, 1) AS shoal_km2_within_50km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands-subdivided.parquet') s, pt
WHERE s.shoal
  AND ST_DWithin(ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933'), pt.g6933, 50000);
```

## Related collections

- [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/AGENTS.md): the sole input and the place to sample an exact elevation
  rather than a band.
- [`coast-bathymetry/distance-fields`](../distance-fields/README.md) carries a `depth_m` band at a coarser 0.02 degree
  resolution; use this collection instead when a legend-bearing polygon, rather than a raster
  sample, is what the join needs.

## How this file was built

`tools/collections/build_depth-bands.py` runs the five-step pipeline in the module docstring:
`gdalwarp -r average` to 1/120 degree, `gdal_calc.py` to classify, `gdal_sieve.py -st
8`, a per-30-degree-tile `gdal_polygonize.py` (72 tiles,
72 with at least one feature, 4s), then DuckDB to
validate, simplify, explode, filter and write GeoParquet 2.0 with `gpio sort hilbert
--add-bbox --geoparquet-version 2.0 --compression zstd`. The license class is computed by
`tools/derived_common.py` from the input and checked against the registry entry. Tiles:

```
tylertoo tiles depth-bands.parquet depth-bands.pmtiles --layer-name depth-bands --max-zoom 10 --name "Depth bands (derived)" --description "Polygonized isobath bands from GEBCO_2025, generalized to ~900 m and simplified to a ~200 m tolerance - not for navigation" --attribution "Derived by the Portolan maritime-data-catalog from the GEBCO 2025 Grid (GEBCO Compilation Group, 2025)." --spill-dir <tmp dir> --memory-limit 1500MB -f --include-property band_id --include-property band_code --include-property band_min_m --include-property band_max_m --include-property shoal --include-property area_km2
```

Largest tile 335,867 bytes, z0 tile 335,867 bytes, zooms
z0-z10, max zoom capped at 10 because a band boundary generalized to
~1 km has nothing more to show past that. z0 holds 11,225 of the
148,477 rows, z2 65,590, z4 160,072, and
z10 carries 148,284 distinct `band_id` values.
