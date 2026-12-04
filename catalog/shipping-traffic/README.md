# Shipping traffic

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Where ships actually go, and where they are told to go: traffic density rasters, designated fairways and shipping lanes, traffic separation schemes, and the chokepoints the world's trade passes through. Use the density rasters as a prior on a sparse AIS feed, and the fairways and separation schemes to tell a vessel following the rules from one that is not.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [Shipping fairways, lanes and zones in US waters (NOAA)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/collection.json) | [NOAA Shipping Fairways, Lanes, and Zones for US waters](https://www.fisheries.noaa.gov/inport/item/39986) | [US Government work; use constraint: coastal and ocean use planning, not for navigation](https://www.fisheries.noaa.gov/inport/item/39986) | `open` | 332 | [README](noaa-shipping-fairways-lanes/README.md) · [agent guide](noaa-shipping-fairways-lanes/AGENTS.md) |
| [Global shipping traffic density, AIS positions 2015 to February 2021](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/collection.json) | [World Bank Global Shipping Traffic Density](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` | — | [README](worldbank-shipping-traffic-density/README.md) · [agent guide](worldbank-shipping-traffic-density/AGENTS.md) |
| [IMF PortWatch chokepoints](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/imf-portwatch-chokepoints/collection.json) | [IMF PortWatch chokepoints](https://portwatch.imf.org/) | [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms) | `link-only` | — | [README](imf-portwatch-chokepoints/README.md) · [agent guide](imf-portwatch-chokepoints/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/catalog.json) to see the styles and download the files. A
`link-only` collection has no files: see the Licenses section below.

## Licenses

There is no single license. Check a collection's own license before you use it, and
before you combine it with another. Every collection states its license in `license`,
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
| [Shipping fairways, lanes and zones in US waters (NOAA)](noaa-shipping-fairways-lanes/README.md) | shipping-traffic | [US Government work; use constraint: coastal and ocean use planning, not for navigation](https://www.fisheries.noaa.gov/inport/item/39986) | `open` |
| [Global shipping traffic density, AIS positions 2015 to February 2021](worldbank-shipping-traffic-density/README.md) | shipping-traffic | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [IMF PortWatch chokepoints](imf-portwatch-chokepoints/README.md) | shipping-traffic | [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms) | `link-only` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 2 collections
- [Ports, harbours and anchorages](../ports/README.md), 5 collections
- [Offshore infrastructure](../infrastructure/README.md), 10 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 5 collections
- [Derived: products built here](../derived/README.md), 3 collections

See the [catalog README](../README.md) for every collection and every license.
