# Agent guide: distance to the nearest coastline (NASA OBPG)

Collection id `coast-bathymetry/nasa-dist2coast`. One global single-band COG. No table, no
join key, no geometry: the collection is sampled at a coordinate.

## The one thing to get right

The band holds signed kilometres: positive at sea, negative on land, zero on
the coastline. Land-locked water counts as land. The band has no nodata
value, so every cell is data; see README quirk 2 for why the source's
`_FillValue = 0` was dropped.

Resolution is 0.01 degrees (36,000 x 18,000 cells) and the
values are whole kilometres with a stated uncertainty of up to 1 km. Treat
anything under about 2 km as "on or very near the coast", not as a measurement.

## Grid facts (from `gdalinfo -json -stats` on the published COG)

| Property | Value |
|---|---|
| CRS | EPSG:4326 (CRS84), -180 to 180 |
| Pixel size | 0.01 degrees |
| Pixel type | Int16 |
| Nodata | none |
| Range | -2,513 to 2,695 km |
| Overviews | 6 levels |
| File size | 74.2 MB |

## Sampling it: Python and rasterio

Reads only the bytes covering the requested points, over HTTP range requests,
so it is cheap against the public URL. Against the local build, swap the URL
for `staging/publish/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif`.

```python
import rasterio

URL = "https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif"
points = [  # lon, lat
    (4.0, 51.95), # North Sea, off Rotterdam
    (-30.0, 20.0), # mid-Atlantic
    (2.35, 48.86), # Paris: inland, so negative
    (179.95, -16.8), # just west of the antimeridian, Fiji
]
with rasterio.open(URL) as src:          # or rasterio.open("staging/publish/.../nasa-dist2coast-km.tif")
    for (lon, lat), (dist,) in zip(points, src.sample(points)):
        side = "at sea" if dist > 0 else "on land" if dist < 0 else "on the coastline"
        print(f"{lon:>8.3f} {lat:>7.3f}  {dist:>6d} km  {side}")
```

Run against the published COG at build time, this printed:

```
   4.000  51.950       2 km  at sea
 -30.000  20.000     587 km  at sea
   2.350  48.860    -149 km  on land
 179.950 -16.800       3 km  at sea
```

## Sampling it: GDAL on the command line

```bash
echo "4.0 51.95" | gdallocationinfo -valonly -geoloc \
  "/vsicurl/https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif"
```

## Joining a table of vessel positions

DuckDB cannot sample a GeoTIFF, so do the raster read in rasterio and bring the
result back as a column. This is the pattern the derived collections use.

```python
import duckdb, rasterio

con = duckdb.connect()
con.sql("INSTALL spatial; LOAD spatial;")
rows = con.sql("""
    SELECT * FROM (VALUES
        ('vessel-a', 4.00, 51.95),
        ('vessel-b', -30.00, 20.00),
        ('vessel-c', 2.35, 48.86)
    ) AS t(mmsi, lon, lat)
""").fetchall()

with rasterio.open("https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif") as src:
    dists = [d for (d,) in src.sample([(r[1], r[2]) for r in rows])]

for (mmsi, lon, lat), d in zip(rows, dists):
    print(mmsi, lon, lat, int(d), "km", "offshore" if d > 0 else "INLAND: suspect position")
```

`tests/test_raster_samples.py` runs every Python fence on this page against
the local COG and fails the gates if one stops running or prints nothing, so
these recipes reflect real, tested output.

## What not to do with it

- Do not use it as a jurisdiction test. 12, 24 and 200 nautical mile limits run
  from legal baselines, not from the nearest land, and are claimed rather than
  computed. Use the `maritime-zones` collections.
- Do not use it for navigation or safety at sea. The producer's own
  [use limitation](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html)
  says the data "is not intended for legal use, since it may contain
  inaccuracies".
- Do not interpolate it for sub-kilometre answers. The values are integers and
  were already bilinearly upsampled from a 0.04-degree computation.

## Related collections

- [coast-bathymetry/gebco-2025-grid](../gebco-2025-grid/collection.json): depth
  at the same position, the other half of the "where is this vessel" answer.
- [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json):
  the authoritative land-or-water test; this grid's sign is a cheap proxy for
  it, at 0.01 degree resolution.
- `coast-bathymetry/distance-fields` will carry this band alongside distance to port,
  computed from the NGA World Port Index.

## Provenance

- Downloaded from PacIOOS ERDDAP griddap as netCDF, in
  18 row chunks of 1000 rows,
  2 requests at a time:
  `https://pae-paha.pacioos.hawaii.edu/erddap/griddap/dist2coast_1deg.nc?dist%5B0:999%5D%5B0:35999%5D` and so on up to row 17999. The host
  serves about 85 kB/s per request and supports no byte ranges, so a single
  whole-grid request takes over four hours and loses everything if it drops.
  Each chunk is opened and checked for its row count before it is trusted, and
  the converter refuses to write a chunk whose first latitude is not where the
  previous chunk ended.
- Read with `scipy.io.netcdf_file` and written to a tiled GeoTIFF with
  rasterio, then `rio cogeo create` with DEFLATE, 512-pixel tiles and
  average-resampled overviews. The netCDF is not read through GDAL: a conda
  GDAL install ships the netCDF driver as a separate `libgdal-netcdf` plugin,
  and without it `gdalinfo` cannot open the file at all. No nodata value is
  written (README quirk 2), and the coordinate variables are read as cell edges
  rather than centres, which is what makes the grid cover exactly -180..180 and
  -90..90; the builder's `netcdf_to_geotiff` docstring sets out why.
- Builder: `tools/collections/build_nasa-dist2coast.py`. Pixel values
  are unchanged from the source.
