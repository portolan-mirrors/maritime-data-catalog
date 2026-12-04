# GEBCO 2025 global bathymetry and elevation grid (15 arc-second)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [GEBCO Grid terms of use (public domain)](https://www.gebco.net/data-products/gridded-bathymetry-data).

## What one pixel is

One cell of a 15 arc-second grid (0.004167 degrees, about 450 m at
the equator and narrowing with latitude), holding **elevation in whole metres,
positive up**. Negative is depth below mean sea level; positive is the height of
land, or of the ice surface over Greenland and Antarctica. The grid is
pixel-centre registered and complete. GEBCO's tiles declare a nodata value of
-32,767 and the COG keeps it, but no cell holds it: the minimum
elevation in the grid is -10,930 m, so every one of the
3.73 billion cells carries a real elevation.

This is the **ice-surface elevation** variant of GEBCO_2025. GEBCO also
publishes a sub-ice topography and bathymetry grid, which this catalog does not
mirror; if you need bedrock under the ice sheets, take it from
[GEBCO directly](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid).

## Coverage, computed from the COG

| Property | Value |
|---|---|
| Grid | 86,400 x 43,200 cells at 0.004167 degrees (15 arc-seconds) |
| Cells | 3,732,480,000 |
| CRS | EPSG:4326, longitudes -180 to 180 |
| Extent | -180, -90 to 180, 90 |
| Pixel type | Int16, metres, positive up |
| Nodata | -32,767 (declared by GEBCO's tiles, used by no cell) |
| Value range | -10,930 m to 8,627 m |
| Mean / standard deviation | -1,899.1 m / 2,653.6 m |
| Internal tiles | 512 x 512 |
| Overview levels | 7 (43,200, 21,600, 10,800, 5,400, 2,700, 1,350, 675 px wide) |
| COG size | 3.27 GB, mosaicked from 8 source tiles (7.47 GB of GeoTIFF) |

Every row of that table was read back out of the published COG with
`gdalinfo -json -stats`; none of it is typed by hand.

## Quirks, in the order you will hit them

1. **It is a model, not a chart, and never for navigation.** GEBCO's own
   disclaimer: the grid is supplied as is and must not be used for navigation
   or any purpose relating to safety at sea. Around a quarter of the ocean
   floor has been measured at modern resolution; the rest is interpolated or
   satellite-predicted. The companion
   [TID grid](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)
   records the data type behind every cell, and is the only honest way to tell
   measurement from prediction. This catalog does not mirror it yet.
2. **15 arc-seconds is coarse where it matters most.** A cell is roughly 450 m
   across at the equator, so harbour basins, dredged channels, breakwaters and
   individual shoals are below the grid. A depth read inside a port is a
   neighbourhood average, not the depth at the berth.
3. **Positive values are not all land.** Over Greenland and Antarctica they are
   the ice surface, which can be thousands of metres above the sea floor
   beneath. See the variant note above.
4. **Mean sea level is assumed, not computed.** GEBCO states the vertical datum
   can be assumed to be mean sea level and the horizontal datum WGS84; the grid
   carries no tidal or geoid correction, so a nominal 3 m depth is not a
   charted datum depth.
5. **Zero is a value, not an absence.** Coastlines in the grid are wherever the
   elevation crosses zero, which will not match the OSM coastline or any
   national shoreline. Use
   [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json)
   for the land-or-water test and this grid for depth.
6. **Downloads moved hosts.** GEBCO's files are now in the
   [CEDA archive](https://data.ceda.ac.uk/bodc/gebco/global/gebco_2025); the
   older `bodc.ac.uk/data/open_download/...` paths return 404. The source asset
   links below point at CEDA.

## Where to fix the data upstream

Nothing is corrected here. Soundings and compilation errors belong to
[GEBCO and Seabed 2030](https://www.gebco.net/about-us/contact-us); national
hydrographic offices contribute the surveys, and the
[IHO Data Centre for Digital Bathymetry](https://www.ncei.noaa.gov/products/iho-data-center-digital-bathymetry)
is where new soundings are lodged.

## Further reading

- [GEBCO_2025 Grid product page](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)
  (grid definition, variants, terms)
- [GEBCO gridded bathymetry downloads](https://www.gebco.net/data-products/gridded-bathymetry-data)
  and the [user-defined area download app](https://download.gebco.net/)
- [Release note, 6 August 2025](https://www.gebco.net/news/release-gebco2025-grid)
- [Seabed 2030](https://seabed2030.org/), the project behind the compilation
- [Cloud-Optimized GeoTIFF](https://cogeo.org/) and the
  [STAC raster extension](https://github.com/stac-extensions/raster)
- In this catalog: [distance to the nearest coastline](../nasa-dist2coast/collection.json),
  and the planned `derived/depth-bands`, which will polygonize this grid into
  legend-bearing vector depth classes.

## Files

| Asset | File | Size |
|---|---|---|
| COG | [`gebco-2025-elevation.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif) | 3.27 GB |

Pixel grid, CRS and per-band data type, nodata and statistics: `proj:` and
`raster:bands` on the data asset in [collection.json](collection.json). The
[agent guide](AGENTS.md) has the sampling recipes and the quirks.

## Map styles

| Style | What it shows |
|---|---|
| Hypsometric depth and land height (default) | Default. The classic depth map: eight cyan steps from the deepest trenches (below -6000 m) through -4000, -2000, -1000, -200, -50 and -20 m to the palest band for 0 to -20 m, with land in five neutral tans and near-whites above 0, 200, 1000, 2500 and 4000 m. Shallow water reads pale, so port approaches and banks stand out against the open ocean. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the breaks are listed here instead. |
| Ocean depth only, land transparent | The same eight cyan depth steps, with every cell at or above 0 m left fully transparent. This is the style to put over a basemap: the land comes from the basemap and the ocean from GEBCO, so coastlines stay legible and vessel points drawn on top are not lost against a tan continent. No legend renders for a raster layer. |
| Shallow water risk: under 20 m | A hard cut at 20 m: everything shallower than 20 m in amber, the 20 to 200 m shelf in mid cyan, everything deeper in one dark cyan, land transparent. Amber is the grounding-and-anchoring band, where a deep-draught vessel has no business and an anchored one probably does. Read it as a flag, not a chart: the grid is 15 arc-seconds (about 450 m at the equator) and interpolated from mixed-quality soundings, so it will miss individual shoals and wrecks. Never use it for navigation. No legend renders for a raster layer. |
| Seafloor hillshade (terrain shape) | Greyscale hillshade computed from the elevation band by the tiler, with no colour ramp at all. Reading shape rather than value makes mid-ocean ridges, fracture zones, seamounts, trenches and the shelf break obvious, and it also makes the seams of the compilation obvious: smooth featureless patches are interpolated bathymetry where no survey exists, and the sharp-edged corridors are multibeam survey tracks. That contrast is the most honest view of how much of the ocean floor has actually been measured. No legend renders for a raster layer. |
| Land and ice-surface elevation only | Only the positive side of the grid, in five steps above 0, 200, 1000, 2500 and 4000 m, with all water transparent. GEBCO is a terrain model of the whole planet, not only the sea floor, and this grid is the ice-surface variant, so Greenland and Antarctica show the top of the ice sheet rather than the rock beneath it. Use this style to confirm that a position reported on land really is on land, and how high up. No legend renders for a raster layer. |

## Source and license

Producer: [GEBCO Bathymetric Compilation Group](https://www.gebco.net/), [Nippon Foundation-GEBCO Seabed 2030 Project](https://seabed2030.org/).
Original source: [GEBCO_2025 Grid (15 arc-second, elevation and bathymetry)](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid).
Original files:

- [GEBCO_2025 ice-surface elevation, eight 90-by-90-degree GeoTIFF tiles bundled as one zip (verified live 2026-12-03)](https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/ice_surface_elevation/geotiff/gebco_2025_geotiff.zip)
- [The same eight tiles as loose files, which is what this collection downloads: the zip stream from this host dies mid-transfer, the loose tiles support HTTP range requests and resume](https://data.ceda.ac.uk/bodc/gebco/global/gebco_2025/ice_surface_elevation/geotiff)
- [GEBCO_2025 ice-surface elevation as one global netCDF (7.5 GB per GEBCO's product page)](https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/ice_surface_elevation/netcdf/GEBCO_2025.nc)
- [GEBCO_2025 Type Identifier (TID) grid: what kind of data lies behind each cell. Not mirrored here; the only way to tell measured from predicted bathymetry](https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/type_identifier_grid/geotiff/gebco_2025_tid_geotiff.zip)
- [GEBCO Grid documentation (grid definition, compilation method)](https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/GEBCO_Grid_documentation.pdf)
- [GEBCO Grid terms of use, as shipped beside the data](https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/GEBCO_Grid_terms_of_use.pdf)
- [GEBCO download app, for a user-defined area (netCDF, GeoTIFF, Esri ASCII)](https://download.gebco.net/)

Mirrored release: **GEBCO_2025 (release note dated 2025-08-06; CEDA archive files dated 2025-08-04)**.

License: [GEBCO Grid terms of use (public domain)](https://www.gebco.net/data-products/gridded-bathymetry-data). RECONCILED 2026-12-03 on gebco.net itself, which is controlling: "The GEBCO Grid is placed in the public domain and may be used free of charge. Use of the GEBCO Grid indicates that the user accepts the conditions of use and disclaimer information." The fuller terms let users copy, publish, distribute, adapt and commercially exploit the grid, and ask that the source be acknowledged, that no official status or GEBCO/IHO/IOC endorsement be implied, and that the grid not be misrepresented. Disclaimer: supplied as is, and not to be used for navigation or any purpose relating to safety at sea. The "GEBCO Data Licence, free to use with attribution" wording seen in a Source Cooperative search summary is not GEBCO's own and does not appear on gebco.net; the attribution request is a request, not a licence condition. Terms page: https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use, and GEBCO_Grid_terms_of_use.pdf ships beside the data in the CEDA archive.

Attribution: *GEBCO Compilation Group (2025), GEBCO 2025 Grid*

Cite as: *GEBCO Compilation Group (2025) GEBCO 2025 Grid (doi:10.5285/37c52e96-24ea-67ce-e063-7086abc05f29)*

Changes from the source: GEBCO's eight published 90-by-90-degree GeoTIFF tiles were mosaicked with gdalbuildvrt and written as one global Cloud-Optimized GeoTIFF with rio-cogeo (DEFLATE, PREDICTOR=2, BIGTIFF, 512-pixel internal tiles, average-resampled overviews). Pixel values, grid and CRS are unchanged. This is the ice-surface elevation variant; GEBCO's separate sub-ice topography grid and Type Identifier (TID) grid are not mirrored here.
The producer does not endorse this mirror.
