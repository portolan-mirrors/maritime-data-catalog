# Ports, harbours and anchorages

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Port and harbour points and polygons, designated anchorage areas, pilot boarding areas, the UN/LOCODE place-code table, and a berth/anchorage/fairway partition of port waters. A port call in an AIS track is a position inside one of these areas, which is why the group carries polygons and not only points. The public-domain [NGA World Port Index](https://msi.nga.mil/Publications/WPI) is the global reference; [OpenStreetMap](https://www.openstreetmap.org/copyright) contributes harbour geometry under the share-alike ODbL, [MarineCadastre](https://marinecadastre.gov/) contributes the US regulatory areas, and the Global Fishing Watch anchorages carry non-commercial terms.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [Port approaches: berth, anchorage and fairway partition](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/collection.json) | [Port approach partition: berth, anchorage, approach, fairway (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Open Data Commons Open Database License 1.0 (share-alike, inherited from the OSM input)](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` | 29,793 | [README](port-approaches/README.md) · [agent guide](port-approaches/AGENTS.md) |
| [Anchorage areas in US waters (MarineCadastre, 33 CFR 110)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/collection.json) | [Anchorage Areas (33 CFR 110), MarineCadastre.gov](https://www.fisheries.noaa.gov/inport/item/48849) | [US Government work; use constraint "For coastal and ocean planning."; access constraints none](https://www.marinecadastre.gov/about/disclaimer.html) | `open` | 679 | [README](marinecadastre-anchorage-areas/README.md) · [agent guide](marinecadastre-anchorage-areas/AGENTS.md) |
| [OpenStreetMap harbours, ports, anchorages and marinas](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/collection.json) | [OpenStreetMap harbours, ports, anchorages and marinas (industrial=port, harbour=yes, landuse=harbour, seamark:type=harbour|harbour_basin|anchorage, leisure=marina)](https://www.openstreetmap.org/) | [Open Data Commons Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` | 49,558 | [README](osm-harbours/README.md) · [agent guide](osm-harbours/AGENTS.md) |
| [IMF PortWatch ports database](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/imf-portwatch-ports/collection.json) | [IMF PortWatch ports database](https://portwatch.imf.org/) | [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms) | `link-only` | — | [README](imf-portwatch-ports/README.md) · [agent guide](imf-portwatch-ports/AGENTS.md) |
| [UN/LOCODE locations](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/collection.json) | [UN/LOCODE (UNECE), via the coordinates-improved mirror cristan/improved-un-locodes](https://unlocode.unece.org/publications) | [Mixed: UN/LOCODE CC BY 4.0, Nominatim/OSM ODbL, Wikidata CC0 (the mirror's own statement)](https://github.com/cristan/improved-un-locodes) | `share-alike` | 116,095 | [README](un-locode/README.md) · [agent guide](un-locode/AGENTS.md) |
| [Pilot boarding areas in US waters (MarineCadastre)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/collection.json) | [Pilot Boarding Areas, MarineCadastre.gov](https://catalog.data.gov/dataset/pilot-boarding-areas) | [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` | 168 | [README](marinecadastre-pilot-boarding-areas/README.md) · [agent guide](marinecadastre-pilot-boarding-areas/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/catalog.json) to see the styles and download the files. A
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
| [Port approaches: berth, anchorage and fairway partition](port-approaches/README.md) | ports | [Open Data Commons Open Database License 1.0 (share-alike, inherited from the OSM input)](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` |
| [Anchorage areas in US waters (MarineCadastre, 33 CFR 110)](marinecadastre-anchorage-areas/README.md) | ports | [US Government work; use constraint "For coastal and ocean planning."; access constraints none](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |
| [OpenStreetMap harbours, ports, anchorages and marinas](osm-harbours/README.md) | ports | [Open Data Commons Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` |
| [IMF PortWatch ports database](imf-portwatch-ports/README.md) | ports | [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms) | `link-only` |
| [UN/LOCODE locations](un-locode/README.md) | ports | [Mixed: UN/LOCODE CC BY 4.0, Nominatim/OSM ODbL, Wikidata CC0 (the mirror's own statement)](https://github.com/cristan/improved-un-locodes) | `share-alike` |
| [Pilot boarding areas in US waters (MarineCadastre)](marinecadastre-pilot-boarding-areas/README.md) | ports | [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 4 collections
- [Offshore infrastructure](../infrastructure/README.md), 11 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 7 collections
- [Cross-theme aggregates](../derived/README.md), 2 collections

See the [catalog README](../README.md) for every collection and every license.
