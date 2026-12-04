# Distance to the nearest coastline (NASA OBPG, 0.01 degree)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [PacIOOS use limitation: free use and redistribution, not for legal use](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html).

## What one pixel is

One cell of a 0.01-degree grid (36,000 columns by 18,000 rows,
648 million cells, Int16 pixels), holding the distance in
whole kilometres from that cell to the nearest coastline. The value is
signed: positive at sea, negative on land, zero on the coastline itself.
Land-locked bodies of water count as land, so a vessel reported on the Caspian
Sea reads as a negative distance.

Computed by [NASA](https://oceancolor.gsfc.nasa.gov/)'s Ocean Biology Processing Group with
[Generic Mapping Tools](https://www.generic-mapping-tools.org/) from GMT's
intermediate-resolution coastline, itself derived from the
[GSHHS shoreline database](https://www.soest.hawaii.edu/pwessel/gshhg/).

## Coverage, computed from the COG

| Property | Value |
|---|---|
| Grid | 36,000 x 18,000 cells at 0.01 degrees |
| CRS | EPSG:4326, longitudes -180 to 180 |
| Extent | -180, -90 to 180, 90 |
| Pixel type | Int16, kilometres |
| Nodata | none (see below) |
| Value range | -2,513 to 2,695 km |
| Mean | 190.55 km |
| Internal tiles | 512 x 512 |
| Overview levels | 6 (18,000, 9,000, 4,500, 2,250, 1,125, 563 px wide) |
| COG size | 74.2 MB (source netCDF 1,298.8 MB) |

Every row of that table was read back out of the published COG with
`gdalinfo -json -stats`; none of it is typed by hand.

## Quirks, in the order they come up

1. The values are integers in kilometres. Nothing finer than 1 km can be
   read out of this grid, and the producer states an uncertainty of up to
   1 km on top of that, because distances were computed at 0.04 degrees and
   bilinearly interpolated to 0.01 degrees. Do not use it to decide whether a
   vessel is inside a 12-nautical-mile limit; use the maritime-zones
   collections for that, and this grid for the coarse "how far out" question.
2. There is no nodata value, on purpose. The source netCDF declares
   `_FillValue = 0` on the `dist` variable, but the grid is complete and 0 km
   is a real value meaning "on the coastline". Honouring that fill value would
   blank a ring of cells all the way around every coast, so the COG carries no
   nodata and every cell is data.
3. Negative means land, not missing. Code that treats the band as an
   unsigned distance will read the whole land surface as very large distances.
4. The coastline is GMT's intermediate resolution, from 2012. Harbour
   walls, reclaimed land, new causeways and small islands mapped since then are
   not in it. A berth inside a reclaimed basin can read as a small negative
   number.
5. The dataset id says `1deg` and the grid is 0.01 degree. That mismatch is
   in the producer's own metadata; the grid really is 0.01 degree.
6. Ice shelves follow the GSHHS convention, so the Antarctic coastline is
   the grounding-line-era shoreline in GSHHS, not the current ice front.

## Where to fix the data upstream

This catalog only reformats. Corrections to the coastline belong in
[GSHHS](https://www.soest.hawaii.edu/pwessel/gshhg/); questions about the
distance grid go to the
[NASA OB.DAAC](https://www.earthdata.nasa.gov/centers/ob-daac), and questions
about the mirror served here to
[PacIOOS](https://www.pacioos.hawaii.edu/) (info@pacioos.org).

## Further reading

- [PacIOOS ERDDAP dataset page](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html)
  (the download this collection converts)
- [PacIOOS ISO metadata record](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html)
  (abstract, lineage, use limitation)
- [NASA Earthdata data use and citation guidance](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-policy)
- [Cloud-Optimized GeoTIFF](https://cogeo.org/) and the
  [STAC raster extension](https://github.com/stac-extensions/raster)
- In this catalog: [GEBCO 2025 grid](../gebco-2025-grid/collection.json) for
  depth, [OSM water polygons](../osm-water-polygons/collection.json) for the
  land-or-water test, and `coast-bathymetry/distance-fields`, which will stack this band
  with distance to port.

## Files

| Asset | File | Size |
|---|---|---|
| COG | [`nasa-dist2coast-km.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif) | 74.2 MB |

Pixel grid, CRS and per-band data type, nodata and statistics: `proj:` and
`raster:bands` on the data asset in [collection.json](collection.json). The
[agent guide](AGENTS.md) has the sampling recipes and the quirks.

## Map styles

| Style | What it shows |
|---|---|
| Distance to coast, ocean side (default) | Default. Eight cyan steps over the ocean side of the grid, from palest (0-1 km from shore) through 1-5, 5-12, 12-24 (the territorial-sea scale), 24-50, 50-120 and 120-370 km to the darkest band beyond 370 km, which is roughly the 200-nautical-mile exclusive-economic-zone limit. The land side (negative values) is left transparent so a basemap shows through. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer. |
| Signed distance: land and sea | The whole signed grid: warm tans inland (negative kilometres, deepening inland through -12, -50, -200 and -500 km) against the same cyan ocean steps. Use it to read the sign convention off the map and to see that land-locked water bodies are treated as land. No legend renders for a raster layer; the breaks are listed here instead. |
| Coastal band, 0 to 24 km | Only the first 24 km of sea, in four steps (0-2, 2-6, 6-12, 12-24 km), everything else transparent. 24 km is the outer edge of the contiguous zone and 22.2 km is the 12-nautical-mile territorial-sea limit, so this is the band where a vessel position is most likely to be inside a coastal state's jurisdiction. Pair it with the maritime-zones collections for the legal answer; this style only shows geometric distance. No legend renders for a raster layer. |
| Beyond the 200 nautical mile limit | A single threshold: everything farther than 370 km from the nearest coast painted one magenta, everything else transparent. 370 km is about 200 nautical miles, so the painted area approximates waters that cannot be within any state's exclusive economic zone measured from a mainland coast. It is a geometric approximation only: real EEZ limits run from baselines and islands, and are claimed, not computed. Magenta distinguishes this reading, about traffic and jurisdiction, from the depth-cyan family used elsewhere. No legend renders for a raster layer. |
| Land side only: distance inland | The negative half of the grid alone, in five tan steps (0 to -12, -12 to -50, -50 to -200, -200 to -500 and beyond -500 km), with all sea transparent. Useful as a sanity check when a position is reported on land: the darker the tan, the deeper inland the reported position is, which signals a bad AIS position; a vessel actually in port would not read this far inland. No legend renders for a raster layer. |

## Source and license

Producer: [NASA Ocean Biology Processing Group](https://oceancolor.gsfc.nasa.gov/), [PacIOOS (University of Hawaii)](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html).
Original source: [NASA OBPG distance to coast, 0.01 degree (dist2coast_1deg)](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html).
Original files:

- [PacIOOS ERDDAP griddap: the whole grid as netCDF (verified live 2026-12-03; the download this collection converts)](https://pae-paha.pacioos.hawaii.edu/erddap/griddap/dist2coast_1deg.nc?dist%5B(90.0):1:(-89.99)%5D%5B(-180.0):1:(179.99)%5D)
- [ERDDAP dataset page: variable list and global attributes](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html)
- [PacIOOS ISO metadata record: abstract, lineage, use limitation and suggested citation](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html)

Mirrored release: **NASA OBPG grid created 2012-03-19 (PacIOOS date_created and date_issued); nominal time coverage 2009-06-01; PacIOOS metadata last modified 2026-06-24**.

License: [PacIOOS use limitation: free use and redistribution, not for legal use](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html). VERIFIED 2026-12-03 on the PacIOOS ISO metadata record and in the ERDDAP `license` global attribute, which carry the same sentence: "The data may be used and redistributed for free but is not intended for legal use, since it may contain inaccuracies. Neither the data Contributor, University of Hawaii, PacIOOS, NOAA, State of Hawaii nor the United States Government, nor any of their employees or contractors, makes any warranty, express or implied, including warranties of merchantability and fitness for a particular purpose, or assumes any legal liability for the accuracy, completeness, or usefulness, of this information." OPEN QUESTION, recorded rather than resolved: NASA OBPG states no terms of its own for this grid. Its documentation page https://oceancolor.gsfc.nasa.gov/docs/distfromcoast/ now 301-redirects to the Earthdata OB.DAAC landing page, and the general NASA Earthdata policy (https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-policy) says "Unless the content is marked with a use restriction or license, data provided from a NASA-led mission are licensed as Creative Commons Zero (CC0)" while carving out non-NASA data. Classed `open` on the PacIOOS redistribution permission plus that policy; the collection README and AGENTS.md state the gap. Revisit if NASA republishes the page with explicit terms.

Attribution: *NASA Ocean Biology Processing Group (OBPG) and R.P. Stumpf; distributed by PacIOOS, part of the U.S. Integrated Ocean Observing System*

Cite as: *NASA Ocean Biology Processing Group (OBPG) and R.P. Stumpf. 2012. Distance to Nearest Coastline: 0.01-Degree Grid. Distributed by the Pacific Islands Ocean Observing System (PacIOOS). http://pacioos.org/metadata/dist2coast_1deg.html. Accessed 2026-12-03.*

Changes from the source: the PacIOOS ERDDAP netCDF was read with scipy, written to a tiled GeoTIFF with rasterio and converted to one global Cloud-Optimized GeoTIFF with rio-cogeo (DEFLATE, 512-pixel internal tiles, average-resampled overviews). Pixel values are unchanged. Two deliberate metadata decisions: the source declares _FillValue = 0 on the `dist` variable, but the grid is complete and 0 km means "on the coastline", so the COG carries no nodata value; and the netCDF coordinate variables are read as cell edges rather than centres, which is what makes 18000 x 36000 cells of 0.01 degrees cover exactly -90..90 and -180..180 (read as centres, the grid would reach 90.005 degrees north, which cannot be).
The producer does not endorse this mirror.
