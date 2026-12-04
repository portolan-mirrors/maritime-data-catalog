# Agent guide: multi-band distance COG (derived)

Collection id `coast-bathymetry/distance-fields`. One global multi-band COG, 18,000 x 9,000
pixels at 0.02 degree, Int16, single nodata value `-9999` shared by every band. No table, no
join key, no geometry: sample it at a coordinate, with `bidx` (1-based) to pick a band.
`license_class` `open`, computed from the inputs; attribute "Derived by the Portolan maritime-data-catalog from NASA OBPG, GEBCO, BOEM, EMODnet, NOAA and VLIZ Marine Regions sources; see the inputs table in the collection README.".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif`

## Band order is the contract

1. `dist_to_shore_km`
2. `dist_to_structure_km`
3. `dist_to_charted_cable_km`
4. `dist_to_eez_boundary_km`
5. `depth_m`
6. `has_structure_coverage`

Bands 7 and 8 (`dist_to_port_km`, `dist_to_large_port_km`) do not exist in this release;
see README.md "Omissions". When they are built, they are appended after band 6, never inserted
earlier. Code that addresses a band by number, rather than by `descriptions()` or
`set_band_description`, is safe against that future change only if it never assumes band 6 is
the last band.

## The one thing to get right: units

Bands 1-4 are decikilometres: `raw_value / 10 = kilometres`. `rasterio`'s `src.scales` and
`src.offsets` carry this per band (`0.1` on bands 1-4, `1.0` on bands 5-6, which GDAL
omits as the default and so reads back as `None`/1.0); `gdallocationinfo` and most other readers
return the raw integer and do not apply the scale. Band 5 (`depth_m`) is already metres,
[GEBCO](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)'s own sign
(positive up). Band 6 (`has_structure_coverage`) is 0 or 1.

## Sampling it: Python and rasterio

```python
import rasterio

URL = "https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif"
points = [  # lon, lat
    (-88.492, 28.1909), # Gulf of Mexico, off Thunder Horse (dense BOEM platform cluster)
    (1.55, 53.92), # UK North Sea, Hornsea wind farm area (EMODnet cables and turbines)
    (-1.5, 50.5), # English Channel (dense EEZ boundary lines, UK/France)
    (-30.0, 20.0), # mid-Atlantic, far from any structure or cable
    (2.35, 48.86), # Paris: inland, so dist_to_shore_km and depth_m are both negative-side reads
]
with rasterio.open(URL) as src:
    scales = src.scales  # (0.1, 0.1, 0.1, 0.1, 1.0, 1.0)
    for (lon, lat), values in zip(points, src.sample(points)):
        shore, struct, cable, eezb, depth, cov = values
        def km(raw, s):
            return None if raw == -9999 else round(raw * s, 1)
        print(lon, lat, "shore_km", km(shore, scales[0]), "struct_km", km(struct, scales[1]),
              "cable_km", km(cable, scales[2]), "eez_km", km(eezb, scales[3]),
              "depth_m", (None if depth == -9999 else depth), "coverage", cov)
```

Run against the published COG at build time, this printed:

```
      lon      lat   shore_km  struct_km  cable_km   eez_km  depth_m cov  description
 -88.4920  28.1909      109.0        1.2      54.8    262.6    -1849   1  Gulf of Mexico, off Thunder Horse (dense BOEM platform cluster)
   1.5500  53.9200       97.7        1.3      66.5     91.8      -35   1  UK North Sea, Hornsea wind farm area (EMODnet cables and turbines)
  -1.5000  50.5000       15.5       19.9      19.5     17.3      -39   1  English Channel (dense EEZ boundary lines, UK/France)
 -30.0000  20.0000      585.7     nodata    nodata    205.8    -4540   0  mid-Atlantic, far from any structure or cable
   2.3500  48.8600     -149.8      160.3     135.8    186.3       48   1  Paris: inland, so dist_to_shore_km and depth_m are both negative-side reads
```

## Sampling it: GDAL on the command line

`gdallocationinfo` returns the raw Int16 values, one per band, in band order; divide bands 1-4 by
10 yourself.

```bash
echo "-88.4920 28.1909" | gdallocationinfo -valonly -geoloc "/vsicurl/https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif"
```

## Joining a table of vessel positions

DuckDB cannot sample a GeoTIFF, so do the raster read in rasterio and bring the result back as
columns - the same pattern [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/AGENTS.md) documents.

```python
import duckdb, rasterio

con = duckdb.connect()
rows = con.sql("""
    SELECT * FROM (VALUES
        ('vessel-a', -88.4920, 28.1909),
        ('vessel-b', 1.5500, 53.9200),
        ('vessel-c', -30.0000, 20.0000)
    ) AS t(mmsi, lon, lat)
""").fetchall()

with rasterio.open("https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif") as src:
    scales = src.scales
    samples = list(src.sample([(r[1], r[2]) for r in rows]))

for (mmsi, lon, lat), vals in zip(rows, samples):
    shore_km = None if vals[0] == -9999 else vals[0] * scales[0]
    print(mmsi, lon, lat, "shore_km", shore_km, "coverage", vals[5])
```

## Quirks a query will hit

- Bands 1-4 are decikilometres; band 5 is metres; band 6 is 0/1. Mixing them up by forgetting the
  scale factor is the single most likely bug a consumer of this COG will write.
- `dist_to_structure_km` and `dist_to_charted_cable_km` are NODATA outside
  `has_structure_coverage = 1`, even inside the raw proximity computation's range. Check band 6
  before trusting either.
- `dist_to_shore_km` and `depth_m` are signed; land is negative distance and positive elevation.
- `dist_to_eez_boundary_km` is global and never gated by `has_structure_coverage`.
- Nodata is `-9999` on every band, including `has_structure_coverage`, even though that band's
  only real values are 0 and 1 (there is no pixel on Earth outside its own rasterization grid, so
  in practice no pixel of this band is ever NODATA).

## Related collections

- [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/AGENTS.md), [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/AGENTS.md),
  [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/AGENTS.md), [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/AGENTS.md),
  [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/AGENTS.md), [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/AGENTS.md) and
  [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/AGENTS.md) - the seven inputs. Each keeps columns and context this COG
  drops to a single number.
- [`coast-bathymetry/depth-bands`](../depth-bands/README.md) carries a polygon version of band 5's information for
  readers who want an `ST_Intersects` instead of a raster sample.

## How this file was built

`tools/collections/build_distance-fields.py`:

1. `dist_to_shore_km` and `depth_m`: `gdalwarp -r average` straight from the published NASA and
   GEBCO COGs to this collection's 0.02 degree grid - resampled, never recomputed.
2. `dist_to_structure_km`, `dist_to_charted_cable_km`, `dist_to_eez_boundary_km`: the target
   features are exported to GeoJSON with DuckDB spatial, rasterized onto the 0.02 degree grid
   with `gdal_rasterize`, reprojected to EPSG:6933 at 2 km with `gdalwarp -r near` (an equal-area
   CRS - proximity in degrees is wrong at latitude), run through `gdal_proximity.py -distunits GEO
   -maxdist 3276700` (metres; the exact Int16 decikilometre ceiling, so a farther pixel is
   NODATA rather than an overflowed wraparound), then warped back to this grid with
   `gdalwarp -r bilinear`.
3. `has_structure_coverage`: computed in `combine()` directly from the raw (not yet NODATA-masked)
   `dist_to_structure_km` and `dist_to_charted_cable_km` proximity arrays - 1 wherever either is
   within 300 km, 0 otherwise. An earlier version built this band from
   a convex hull per source region in DuckDB spatial instead; one erroneous NOAA row in
   [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md), charted far outside its stated coverage, stretched that
   hull across most of the globe and it failed to reproject (`combine`'s own comment on `cov`
   has the full story). Thresholding the already-computed proximity rasters has no such failure
   mode.
4. All six arrays are combined in one Int16 GeoTIFF with `rasterio` (band descriptions and the
   decikilometre `scale` tag set per band), then converted to a COG with `rio cogeo create`
   (DEFLATE, 512-pixel tiles, average-resampled overviews).

The license class is computed by `tools/derived_common.py` from the seven inputs and checked
against the registry entry, so a wrong class fails the build.
