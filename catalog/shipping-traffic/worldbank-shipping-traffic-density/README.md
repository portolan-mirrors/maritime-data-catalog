# Global shipping traffic density, AIS positions 2015 to February 2021

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

## The caveat first: this series ends in February 2021

The underlying AIS runs from **January 2015 to February 2021**. Nothing after
that is in these grids. The Red Sea diversions around the Cape of Good Hope,
the Panama Canal drought restrictions and every other change since are absent,
and so are any new lanes, new ports and new offshore fields. Use it as a
historical baseline for where traffic used to be, and use
`shipping-traffic/emodnet-vessel-density` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/traffic-infrastructure.json))
for recent traffic in European waters.

## What one pixel is

A **count of AIS position reports**: the total number of positions transmitted
from that 0.005-degree cell (about 500 by 500 m at the equator) over the whole
six-year window, by the vessels in that grouping. The producer's own
description: the positions "may have been transmitted by both moving and
stationary ships within each grid cell, therefore the density is analogous to
the general intensity of shipping activity".

Three consequences worth stating plainly:

- It is **not a rate**. Nothing was divided by time or by area. Two cells with
  the same value may represent six years of steady transits or one month of a
  parked fleet.
- **Stationary ships count.** An anchorage where ships wait for a berth, still
  transmitting every few minutes, accumulates more positions than a lane that
  ships pass through at 14 knots. The brightest cells in this data are often
  places where ships stop, not places where they travel.
- Reporting rate differs by vessel and by state. A Class A transponder reports
  far more often than a Class B one, so a leisure fleet and a cargo fleet
  cannot be compared cell for cell.

## The six layers, computed from the COGs

| Asset | Vessels | Max positions in a cell | Mean | COG size |
|---|---|---|---|---|
| `data` | all vessel types combined | 65,468,393 | 268,009.1 | 923 MB |
| `commercial` | commercial ships | 62,652,999 | 266,388.4 | 842 MB |
| `fishing` | fishing vessels | 1,009,771 | 208.3 | 109 MB |
| `passenger` | passenger ships | 112,280 | 0.0 | 32 MB |
| `oil-and-gas` | oil and gas structures and units | 1,359,913 | 229.2 | 39 MB |
| `leisure` | leisure vessels | 2,996,838 | 1,183.1 | 68 MB |

The vessel groupings are the World Bank's, chosen "to suit the needs of the WBG
Offshore Wind Development Program", which is why **"oil and gas" means
platforms, rigs and FPSOs**, not tankers: tankers are in `commercial`. The
exact AIS ship types in each grouping, in the producer's own words, are listed
in the [agent guide](AGENTS.md).

## Grid, computed from the COGs

| Property | Value |
|---|---|
| Grid | 71,999 x 33,998 cells at 0.005 degrees |
| CRS | EPSG:4326, longitudes -180 to 180 |
| Extent | -179.9953, -84.9874 to 179.9997, 85.0026 |
| Pixel type | Int32, count of AIS positions |
| Nodata | 2,147,483,647 |
| Value range | 0 to 65,468,393 (all-vessels grid) |
| Internal tiles | 512 x 512 |
| Overview levels | 7 (36,000, 18,000, 9,000, 4,500, 2,250, 1,125, 563 px wide) |

Every number in this README was read back out of the published COGs with
`gdalinfo -json -stats`; none of it is typed by hand.

## Quirks, in the order you will hit them

1. **The series stops in February 2021.** See the top of this page. It is the
   single most important fact about this collection.
2. **The magnitudes do not reconcile with a literal count of AIS messages, and
   this catalog could not resolve why.** The producer's wording is quoted above
   and is reproduced faithfully, but the arithmetic is worth seeing before you
   quote a number from these grids. The all-vessels grid has
   2,447,822,002 cells and a mean of 268,009, which implies
   about 6.56e+14 positions in total; and its
   busiest single 0.005-degree cell holds 65,468,393, which over the
   6.2 years of the window is one position every
   3.0 seconds, continuously, from that one 500 m square.
   Neither figure is impossible to explain - the IMF method interpolates vessel
   routes between received positions, so one position can contribute to many
   cells - but the producer does not document a scaling, and no scale factor or
   unit is recorded anywhere in the GeoTIFFs. **Treat the values as a relative
   index of shipping intensity, which is how the producer's own sentence reads
   ("analogous to the general intensity of shipping activity"), and not as a
   message tally.** Ratios between cells and between layers are the useful part.
3. **Latitude stops at about 85 degrees.** The grid runs from
   85.0026 degrees north to 84.9874 degrees south and
   no further. There is no Arctic Ocean above that line and no Antarctic coast
   below it: outside the grid is not the same as no traffic.
4. **Nodata is 2,147,483,647**, the maximum of a signed 32-bit integer, and it
   is not the same as zero. A cell can legitimately hold 0, meaning "in the
   grid, no positions reported". Code that treats nodata as a number will
   produce enormous nonsense totals.
5. **The producer's grid overhangs the antimeridian** by about 0.015 degrees at
   each end, so its own corner coordinates fall outside the valid longitude
   range. The COGs published here are cropped to the largest whole-pixel window
   inside -180 to 180, dropping 4 columns in the west and
   3 in the east, a sliver about 0.02 degrees wide on each side
   of the antimeridian. No pixel was resampled and no value changed; if you
   need that sliver, take it from the World Bank download, whose native extent
   is -180.015311 to 180.014689 degrees of longitude at
   72,006 x 33,998 cells.
6. **Satellite and terrestrial AIS are mixed and not separated.** Coverage far
   from shore depends on satellite reception during the window, so a faint
   mid-ocean lane is a reception artefact as much as a traffic measurement.
7. **Vessels that do not transmit AIS are invisible**, including most small
   fishing craft, naval vessels, and anyone who switched a transponder off. Do
   not read this as a census of activity at sea; read it as a census of
   *reported* activity.
8. **The dynamic range is extreme** (0 to 65,468,393 in one
   cell). Any linear colour ramp over it shows one bright dot and nothing else,
   which is why every style here steps by decade.

## Where to fix the data upstream

This catalog only reformats. The dataset is published by the
[World Bank Data Catalog](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density)
(data@worldbank.org) from the IMF's World Seaborne Trade Monitoring System.
There has been no new version since v5 of 3 May 2021.

## Further reading

- [World Bank dataset page](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density)
  (the layer list, the grid definition and the value meaning quoted above)
- [Cerdeiro, Komaromi, Liu and Saeed (2020), *World Seaborne Trade in Real Time*](https://www.imf.org/en/Publications/WP/Issues/2020/05/14/World-Seaborne-Trade-in-Real-Time-A-Proof-of-Concept-for-Building-AIS-based-Nowcasts-from-49393)
  (the method behind the layers)
- [World Bank public licenses](https://datacatalog.worldbank.org/public-licenses?fragment=cc)
  (the licence statement quoted below)
- [Cloud-Optimized GeoTIFF](https://cogeo.org/) and the
  [STAC raster extension](https://github.com/stac-extensions/raster)
- In this catalog:
  `shipping-traffic/emodnet-vessel-density` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/traffic-infrastructure.json))
  for recent European traffic, and the planned `derived/traffic-corridors`,
  which will polygonize these grids into legend-bearing vector lanes and will
  inherit the February 2021 cut-off.

## Files

| Asset | File | Size |
|---|---|---|
| COG | [`worldbank-ship-density-all.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-all.tif) | 923.5 MB |
| COG | [`worldbank-ship-density-commercial.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-commercial.tif) | 841.9 MB |
| COG | [`worldbank-ship-density-fishing.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-fishing.tif) | 109.3 MB |
| COG | [`worldbank-ship-density-passenger.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-passenger.tif) | 31.7 MB |
| COG | [`worldbank-ship-density-oil-and-gas.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-oil-and-gas.tif) | 38.8 MB |
| COG | [`worldbank-ship-density-leisure.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-leisure.tif) | 68.2 MB |

Pixel grid, CRS and per-band data type, nodata and statistics: `proj:` and
`raster:bands` on the data asset in [collection.json](collection.json). The
[agent guide](AGENTS.md) has the sampling recipes and the quirks.

## Map styles

| Style | What it shows |
|---|---|
| AIS position density: all vessel types combined (default) | Default. AIS position counts for all vessel types combined, one magenta step per decade of counts (1-10, 10-100, 100-1,000, 1,000-10,000, 10,000-100,000, 100,000-1,000,000, 1,000,000-10,000,000, 10,000,000-100,000,000), pale at the low end and near-black at the top. Cells with no reported positions are transparent, so the shape of the traffic is the shape of the data. This grid tops out at 65,468,393 positions in a single 0.005-degree cell. Vessel types in this grouping, in the producer's words: all ship types combined. Remember the basis: January 2015 to February 2021, so this is where these ships used to go. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |
| AIS position density: commercial ships | AIS position counts for commercial ships, one magenta step per decade of counts (1-10, 10-100, 100-1,000, 1,000-10,000, 10,000-100,000, 100,000-1,000,000, 1,000,000-10,000,000, 10,000,000-100,000,000), pale at the low end and near-black at the top. Cells with no reported positions are transparent, so the shape of the traffic is the shape of the data. This grid tops out at 62,652,999 positions in a single 0.005-degree cell. Vessel types in this grouping, in the producer's words: 43 AIS ship types, from bulk carriers, container ships and every kind of tanker to tugs, dredgers and survey vessels; the full list is in the [agent guide](AGENTS.md). Remember the basis: January 2015 to February 2021, so this is where these ships used to go. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |
| AIS position density: fishing vessels | AIS position counts for fishing vessels, one magenta step per decade of counts (1-10, 10-100, 100-1,000, 1,000-10,000, 10,000-100,000, 100,000-1,000,000, 1,000,000-10,000,000), pale at the low end and near-black at the top. Cells with no reported positions are transparent, so the shape of the traffic is the shape of the data. This grid tops out at 1,009,771 positions in a single 0.005-degree cell. Vessel types in this grouping, in the producer's words: FISHING VESSEL, TRAWLER. Remember the basis: January 2015 to February 2021, so this is where these ships used to go. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |
| AIS position density: passenger ships | AIS position counts for passenger ships, one magenta step per decade of counts (1-10, 10-100, 100-1,000, 1,000-10,000, 10,000-100,000, 100,000-1,000,000), pale at the low end and near-black at the top. Cells with no reported positions are transparent, so the shape of the traffic is the shape of the data. This grid tops out at 112,280 positions in a single 0.005-degree cell. Vessel types in this grouping, in the producer's words: PASSENGER SHIP, RO-RO/PASSENGER SHIP. Remember the basis: January 2015 to February 2021, so this is where these ships used to go. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |
| AIS position density: oil and gas structures and units | AIS position counts for oil and gas structures and units, one magenta step per decade of counts (1-10, 10-100, 100-1,000, 1,000-10,000, 10,000-100,000, 100,000-1,000,000, 1,000,000-10,000,000), pale at the low end and near-black at the top. Cells with no reported positions are transparent, so the shape of the traffic is the shape of the data. This grid tops out at 1,359,913 positions in a single 0.005-degree cell. Vessel types in this grouping, in the producer's words: PLATFORM, FLOATING STORAGE/PRODUCTION, DRILLING JACK UP, DRILLING RIG, WELL STIMULATION VESSEL, so structures and drilling units rather than tankers. Remember the basis: January 2015 to February 2021, so this is where these ships used to go. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |
| AIS position density: leisure vessels | AIS position counts for leisure vessels, one magenta step per decade of counts (1-10, 10-100, 100-1,000, 1,000-10,000, 10,000-100,000, 100,000-1,000,000, 1,000,000-10,000,000), pale at the low end and near-black at the top. Cells with no reported positions are transparent, so the shape of the traffic is the shape of the data. This grid tops out at 2,996,838 positions in a single 0.005-degree cell. Vessel types in this grouping, in the producer's words: YACHT, SAILING VESSEL. Remember the basis: January 2015 to February 2021, so this is where these ships used to go. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |
| Any AIS traffic at all (binary) | One threshold, one colour: every cell that reported at least one AIS position between January 2015 and February 2021 is painted the group's magenta, and every empty cell is transparent. Strips out the dynamic range entirely, which makes it the style for the opposite question: not where the traffic is heaviest but where no ship was ever seen. Read the empty areas with care, because they also include waters outside terrestrial AIS reception and above 85 degrees of latitude. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression, and this is a raster layer, so the classes are listed here instead. |

## Source and license

Producer: [World Bank](https://datacatalog.worldbank.org/), [International Monetary Fund](https://www.imf.org/en/Publications/WP/Issues/2020/05/14/World-Seaborne-Trade-in-Real-Time-A-Proof-of-Concept-for-Building-AIS-based-Nowcasts-from-49393).
Original source: [World Bank Global Shipping Traffic Density](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density).
Original files:

- [Global ship density, all vessel types combined (510 MB zip; the download this collection converts)](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045406/shipdensity_global.zip)
- [Ship density, commercial ships (458 MB zip; note the trailing underscore in the producer's file name)](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045405/shipdensity_commercial_.zip)
- [Ship density, fishing vessels (97 MB zip)](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045403/ShipDensity_Fishing.zip)
- [Ship density, passenger ships (21.8 MB zip)](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045404/ShipDensity_Passenger.zip)
- [Ship density, oil and gas: platforms, rigs and FPSOs, not tankers (20.5 MB zip)](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045402/ShipDensity_OilGas.zip)
- [Ship density, leisure vessels (28.1 MB zip)](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045401/ShipDensity_Leisure.zip)
- [Producer's breakdown of the AIS ship types in each of the six groupings](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0045407/readme_ddh.txt)
- [Producer's readme: the six layers, the grid, and the meaning of a pixel](https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/DR0084213/readme.txt)
- [Third-party Zenodo re-upload of the same files (not the producer)](https://zenodo.org/records/16894236)

Mirrored release: **v5, files dated 2021-05-03 (dataset metadata last updated 2023-01-18)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). VERIFIED 2026-12-03 on the World Bank dataset page itself (the dossier recorded it 404 to curl; it serves server-rendered HTML and reads fine): "This dataset is licensed under Creative Commons Attribution 4.0", classified Public, "Users inside and outside the Bank can access this dataset", the licence link pointing at the World Bank's own list at https://datacatalog.worldbank.org/public-licenses?fragment=cc. The page asks for no specific citation string, so attribution rests on CC BY 4.0 plus the provenance sentence it does give: the data "was obtained through a partnership with IMF" and "The data analysis was supported by the World Bank's ESMAP and PROBLUE programs." Zenodo record 16894236 carries the same files under cc-by-4.0 but is a third-party re-upload, not the producer; the World Bank Data Catalog is the upstream used here.

Attribution: *World Bank, Global Shipping Traffic Density (CC BY 4.0); derived from the IMF's World Seaborne Trade Monitoring System (Cerdeiro, Komaromi, Liu and Saeed, 2020)*

Cite as: *World Bank. Global Shipping Traffic Density, version 5. https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density. Derived from Cerdeiro, D.A., Komaromi, A., Liu, Y. and Saeed, M. (2020), World Seaborne Trade in Real Time, IMF Working Paper. Accessed 2026-12-03.*

Changes from the source: each of the six published GeoTIFFs was cropped with gdal_translate -srcwin to the largest whole-pixel window inside -180 to 180 longitude (the producer's grid overhangs the antimeridian by about 0.015 degrees at each end, which would put its own corner coordinates outside the valid longitude range) and written as a Cloud-Optimized GeoTIFF with rio-cogeo (DEFLATE, PREDICTOR=2, BIGTIFF, 512-pixel internal tiles, average-resampled overviews). Nothing was resampled and no pixel value changed. The .ovr pyramid and .aux.xml statistics shipped in each archive were discarded and rebuilt.
The producer does not endorse this mirror.
