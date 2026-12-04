# Agent guide: GEBCO 2025 global bathymetry and elevation grid

Collection id `coast-bathymetry/gebco-2025-grid`. One global single-band COG. No table, no
join key, no geometry: the collection is sampled at a coordinate.

## The one thing to get right

The band holds elevation in metres, positive up. Water is negative. Negate the
value to express depth as a positive number. A positive value means land or
ice surface, which for a vessel position means the position is wrong, the
vessel is in a basin too small for the grid, or it is on a lake.

The grid is 15 arc-seconds (0.004167 degrees), so a sample is an
area average over roughly 450 x 450 m at the equator. Do not treat it as a
sounding, and never use it for navigation.

## Grid facts (from `gdalinfo -json -stats` on the published COG)

| Property | Value |
|---|---|
| CRS | EPSG:4326 (CRS84), -180 to 180 |
| Size | 86,400 x 43,200 (3,732,480,000 cells) |
| Pixel size | 0.004167 degrees (15 arc-seconds) |
| Pixel type | Int16, metres, positive up |
| Nodata | -32,767, declared but unused; the grid is complete |
| Range | -10,930 to 8,627 m |
| Internal tiles | 512 x 512 |
| Overviews | 7 levels |
| File size | 3.27 GB |

## Sampling it: Python and rasterio

`src.sample` fetches only the internal tiles covering the points, over HTTP
range requests, so this costs a few hundred kilobytes against the public URL
rather than 3.3 GB. Against the local build, swap the URL for
`staging/publish/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif`.

```python
import rasterio

URL = "https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif"
points = [  # lon, lat
    (4.0, 51.95),  # North Sea off Rotterdam: shallow shelf
    (142.2, 11.35),  # Challenger Deep, Mariana Trench
    (-30.0, 20.0),  # mid-Atlantic, abyssal plain
    (2.35, 48.86),  # Paris: land, so positive
    (179.95, -16.8),  # just west of the antimeridian, Fiji
]
with rasterio.open(URL) as src:
    for (lon, lat), (z,) in zip(points, src.sample(points)):
        state = f"{abs(int(z)):,} m deep" if z < 0 else f"{int(z):,} m above sea level"
        print(f"{lon:>8.3f} {lat:>7.3f} {int(z):>7d}  {state}")
```

Run against the published COG at build time, this printed:

```
   4.000  51.950       -4  4 m deep                 North Sea off Rotterdam: shallow shelf
 142.200  11.350   -10664  10,664 m deep            Challenger Deep, Mariana Trench
 -30.000  20.000    -4500  4,500 m deep             mid-Atlantic, abyssal plain
   2.350  48.860       46  46 m above sea level     Paris: land, so positive
 179.950 -16.800      -50  50 m deep                just west of the antimeridian, Fiji
```

## Sampling it: GDAL on the command line

```bash
echo "142.2 11.35" | gdallocationinfo -valonly -geoloc \
  "/vsicurl/https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif"
```

## Classifying a vessel position by depth

The bands below are the ones the planned `coast-bathymetry/depth-bands` collection will
polygonize, so using them here keeps the two consistent.

```python
import rasterio

BANDS = [(0, "on land or ice"), (-20, "under 20 m: anchoring and grounding risk"),
         (-200, "20-200 m: continental shelf"), (-2000, "200-2000 m: slope"),
         (-12000, "deeper than 2000 m: open ocean")]

def depth_band(z):
    if z >= 0:
        return BANDS[0][1]
    for edge, label in BANDS[1:]:
        if z > edge:
            return label
    return BANDS[-1][1]

with rasterio.open("https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif") as src:
    for (lon, lat), (z,) in zip([(4.0, 51.95), (142.2, 11.35)],
                                src.sample([(4.0, 51.95), (142.2, 11.35)])):
        print(lon, lat, int(z), depth_band(int(z)))
```

## Joining a table of vessel positions

DuckDB cannot sample a GeoTIFF. Read the positions with DuckDB, sample with
rasterio, and carry the depth back as a column.

```python
import duckdb, rasterio

con = duckdb.connect()
rows = con.sql("""
    SELECT * FROM (VALUES
        ('vessel-a', 4.00, 51.95),
        ('vessel-b', 142.20, 11.35),
        ('vessel-c', 2.35, 48.86)
    ) AS t(mmsi, lon, lat)
""").fetchall()

with rasterio.open("https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif") as src:
    depths = [int(z) for (z,) in src.sample([(r[1], r[2]) for r in rows])]

for (mmsi, lon, lat), z in zip(rows, depths):
    print(mmsi, lon, lat, z, "m", "ON LAND: suspect position" if z >= 0 else "")
```

`tests/test_raster_samples.py` runs every Python fence on this page against
the local COG and fails the gates if one stops running or prints nothing, so
these recipes reflect real, tested output.

## What not to do with it

- Never for navigation, passage planning or any safety-at-sea purpose. GEBCO
  issues that instruction itself.
- Do not read it as a charted depth: no tidal or datum reduction is applied.
- Do not infer "no data" from a smooth area. Smoothness means interpolated. No
  cell is nodata, so nothing in this grid marks a gap in measurement; the TID
  grid is the only way to tell measurement from prediction.
- Do not use positive values as a land mask near the ice sheets; see the
  ice-surface variant note in the README.

## Related collections

- [coast-bathymetry/nasa-dist2coast](../nasa-dist2coast/collection.json):
  distance from shore, the other cheap raster sample for a vessel position.
- [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json):
  the land-or-water test this grid should not be used for.
- [`coast-bathymetry/depth-bands`](../depth-bands/README.md) polygonizes this grid into vector depth
  classes, which, unlike a raster, can carry a legend in the data browser.

## Provenance

- Downloaded from the CEDA archive: the 8 loose 90-by-90-degree
  GeoTIFF tiles of the ice-surface elevation variant, under
  `https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/ice_surface_elevation/geotiff/`.
  [GEBCO](https://www.gebco.net/) also offers them bundled as `https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/ice_surface_elevation/geotiff/gebco_2025_geotiff.zip`; the builder fetches the loose
  tiles because that zip stream repeatedly died mid-transfer from this host,
  while the tiles answer with `accept-ranges` and resume.
- `gdalbuildvrt` over the tiles, then `rio cogeo create` with DEFLATE,
  PREDICTOR=2, BIGTIFF=YES, 512-pixel internal tiles and average-resampled
  overviews. 86,400 x 43,200 int16 is 7.5 GB uncompressed, past the
  classic TIFF 4 GB limit, hence BIGTIFF.
- DOI `10.5285/37c52e96-24ea-67ce-e063-7086abc05f29`. Builder:
  `tools/collections/build_gebco-2025-grid.py`. Pixel values are
  unchanged from GEBCO's published tiles.
