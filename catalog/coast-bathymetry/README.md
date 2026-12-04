# Coast and bathymetry

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Coastlines, depth and distance from shore: water and land polygons from [OpenStreetMap coastline data](https://osmdata.openstreetmap.de/), the [GEBCO 2025](https://www.gebco.net/) global bathymetric grid and the undersea feature names, NASA's distance-to-coast grid, polygonized depth bands, and a multi-band raster of distances to shore, structures, cables and EEZ boundaries. Distance to shore and depth are the two covariates most vessel analyses attach to a position, and the land and water polygons separate a position on land (a bad fix, or a vessel in dry dock) from a position at sea. The OpenStreetMap-derived coastline products are share-alike (ODbL); the grids are open.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [OpenStreetMap water polygons (oceans and seas)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/collection.json) | [OpenStreetMap water polygons (split, EPSG:4326)](https://osmdata.openstreetmap.de/data/water-polygons.html) | [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` | 53,328 | [README](osm-water-polygons/README.md) · [agent guide](osm-water-polygons/AGENTS.md) |
| [OpenStreetMap land polygons (continents and islands)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/collection.json) | [OpenStreetMap land polygons (split, EPSG:4326)](https://osmdata.openstreetmap.de/data/land-polygons.html) | [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` | 877,326 | [README](osm-land-polygons/README.md) · [agent guide](osm-land-polygons/AGENTS.md) |
| [Distance to the nearest coastline (NASA OBPG, 0.01 degree)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/collection.json) | [NASA OBPG distance to coast, 0.01 degree (dist2coast_1deg)](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html) | [PacIOOS use limitation: free use and redistribution, not for legal use](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html) | `open` | — | [README](nasa-dist2coast/README.md) · [agent guide](nasa-dist2coast/AGENTS.md) |
| [GEBCO 2025 global bathymetry and elevation grid (15 arc-second)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/collection.json) | [GEBCO_2025 Grid (15 arc-second, elevation and bathymetry)](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid) | [GEBCO Grid terms of use (public domain)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` | — | [README](gebco-2025-grid/README.md) · [agent guide](gebco-2025-grid/AGENTS.md) |
| [GEBCO undersea feature names (SCUFN gazetteer)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/collection.json) | [IHO-IOC GEBCO Gazetteer of Undersea Feature Names (SCUFN)](https://www.gebco.net/data-products/undersea-feature-names) | [No formal license; citation required (same caveat as gebco-2025-grid)](https://www.gebco.net/data-products/undersea-feature-names) | `open` | 2,645 | [README](gebco-undersea-feature-names/README.md) · [agent guide](gebco-undersea-feature-names/AGENTS.md) |
| [Depth bands: polygonized isobaths from GEBCO](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/collection.json) | [Polygonized isobath bands (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Inherited from the GEBCO grid terms (public domain per gebco.net; see the input's unresolved terms)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` | 148,477 | [README](depth-bands/README.md) · [agent guide](depth-bands/AGENTS.md) |
| [Distance fields: multi-band distance and depth raster](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/collection.json) | [Multi-band distance COG (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` | — | [README](distance-fields/README.md) · [agent guide](distance-fields/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/catalog.json) to see the styles and download the files. A
`link-only` collection has no files: see the Licenses section below.

## Licenses

There is no single license. A collection's own terms govern its use, and combining
collections combines their obligations. Every collection states its license in `license`,
in its README, in a `rel: license` link, and as one of these four keywords:

| Keyword | What it means |
|---|---|
| `license:open` | Public domain, CC0 or CC BY. Use it for anything, with attribution where the producer asks for it. |
| `license:share-alike` | ODbL or CC BY-SA. Attribution, and a derived database must be released under the same terms. |
| `license:noncommercial` | Any non-commercial term. Not usable in a commercial product. |
| `license:link-only` | The producer's terms forbid redistribution, so no data is mirrored here. The collection holds the metadata and links to the producer's own download. |

A `link-only` collection carries no data at all: it holds the metadata, a link to the
producer's own download page, and a link to the open alternative in this catalog.

| Collection | Group | License | Class |
|---|---|---|---|
| [OpenStreetMap water polygons (oceans and seas)](osm-water-polygons/README.md) | coast-bathymetry | [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` |
| [OpenStreetMap land polygons (continents and islands)](osm-land-polygons/README.md) | coast-bathymetry | [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` |
| [Distance to the nearest coastline (NASA OBPG, 0.01 degree)](nasa-dist2coast/README.md) | coast-bathymetry | [PacIOOS use limitation: free use and redistribution, not for legal use](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html) | `open` |
| [GEBCO 2025 global bathymetry and elevation grid (15 arc-second)](gebco-2025-grid/README.md) | coast-bathymetry | [GEBCO Grid terms of use (public domain)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` |
| [GEBCO undersea feature names (SCUFN gazetteer)](gebco-undersea-feature-names/README.md) | coast-bathymetry | [No formal license; citation required (same caveat as gebco-2025-grid)](https://www.gebco.net/data-products/undersea-feature-names) | `open` |
| [Depth bands: polygonized isobaths from GEBCO](depth-bands/README.md) | coast-bathymetry | [Inherited from the GEBCO grid terms (public domain per gebco.net; see the input's unresolved terms)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` |
| [Distance fields: multi-band distance and depth raster](distance-fields/README.md) | coast-bathymetry | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 4 collections
- [Ports, harbours and anchorages](../ports/README.md), 6 collections
- [Offshore infrastructure](../infrastructure/README.md), 11 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Cross-theme aggregates](../derived/README.md), 2 collections

See the [catalog README](../README.md) for every collection and every license.
