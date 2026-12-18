# Offshore infrastructure

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Fixed offshore structures: oil and gas platforms, wind farms, submarine telecom and power cables and their landing points, pipelines, cable protection areas, and charted wrecks and obstructions, plus one table that merges and deduplicates the structure layers across sources. Proximity to a fixed structure distinguishes service traffic and hazards from open-water activity. Coverage follows the authoritative regional sources: [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities) for European seas, [BOEM](https://www.data.boem.gov/) for the US Gulf of Mexico, and [NOAA](https://www.nauticalcharts.noaa.gov/) for US waters. The global cable map (TeleGeography) is non-commercial and not mirrored here.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [NOAA submarine cables (US waters)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/collection.json) | [NOAA OCM Submarine Cables (MarineCadastre)](https://www.fisheries.noaa.gov/inport/item/66190) | [US Government work, public domain (17 U.S.C. 105)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` | 2,816 | [README](noaa-submarine-cables-us/README.md) · [agent guide](noaa-submarine-cables-us/AGENTS.md) |
| [Subsea telecommunication cables in European waters (EMODnet Human Activities)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/collection.json) | [EMODnet Human Activities, Cables, Telecommunication, Actual Routes](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de) | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` | 756 | [README](emodnet-telecom-cables/README.md) · [agent guide](emodnet-telecom-cables/AGENTS.md) |
| [Subsea power cables in European waters (EMODnet Human Activities)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/collection.json) | [EMODnet Human Activities, Cables, Power, Actual Routes](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc) | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` | 1,149 | [README](emodnet-power-cables/README.md) · [agent guide](emodnet-power-cables/AGENTS.md) |
| [Offshore structures, deduplicated across sources](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/collection.json) | [Offshore structures, deduplicated across sources (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` | 82,610 | [README](offshore-structures/README.md) · [agent guide](offshore-structures/AGENTS.md) |
| [Charted wrecks and obstructions in US waters (NOAA ENC Direct)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/collection.json) | [NOAA ENC Direct to GIS, charted wrecks and obstructions](https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html) | [CC0 1.0 Universal Public Domain Dedication, per NOAA Office of Coast Survey data licensing](https://nauticalcharts.noaa.gov/data/data-licensing.html) | `open` | 72,445 | [README](noaa-wrecks-obstructions/README.md) · [agent guide](noaa-wrecks-obstructions/AGENTS.md) |
| [Oil and gas platforms, Gulf of Mexico OCS (BSEE/BOEM)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/collection.json) | [BOEM/BSEE Gulf of Mexico platforms](https://www.data.boem.gov/Main/Mapping.aspx) | [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/platform_meta.html) | `open` | 7,317 | [README](boem-gom-platforms/README.md) · [agent guide](boem-gom-platforms/AGENTS.md) |
| [Offshore pipelines, Gulf of Mexico OCS (BSEE/BOEM)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/collection.json) | [BOEM/BSEE Gulf of Mexico pipelines](https://www.data.boem.gov/Main/Mapping.aspx) | [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html) | `open` | 15,592 | [README](boem-gom-pipelines/README.md) · [agent guide](boem-gom-pipelines/AGENTS.md) |
| [Offshore wind farms in European seas (EMODnet Human Activities)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/collection.json) | [EMODnet Human Activities, Energy, Wind Farms](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/8201070b-4b0b-4d54-8910-abcea5dce57f) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` | 1,231 | [README](emodnet-wind-farms/README.md) · [agent guide](emodnet-wind-farms/AGENTS.md) |
| [Offshore oil and gas installations in European seas (EMODnet Human Activities)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/collection.json) | [EMODnet Human Activities, Oil and Gas, Offshore Installations](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ddbe3597-4e3f-4e74-8d31-947c4efef2e9) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` | 1,617 | [README](emodnet-oil-gas-installations/README.md) · [agent guide](emodnet-oil-gas-installations/AGENTS.md) |
| [Global Energy Monitor offshore wind and oil/gas fields (served by the sibling catalog)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/gem-offshore-wind-and-fields-link/collection.json) | [GEM trackers (mirrored by sibling catalog)](https://github.com/portolan-mirrors/global-energy-monitor-catalog) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` | — | [README](gem-offshore-wind-and-fields-link/README.md) · [agent guide](gem-offshore-wind-and-fields-link/AGENTS.md) |
| [Offshore wind lease areas, US Outer Continental Shelf (BOEM)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/collection.json) | [BOEM Renewable Energy: wind lease outlines and active wind leases](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data) | [U.S. Government Work (public domain)](https://www.usa.gov/publicdomain/label/1.0/) | `open` | 52 | [README](boem-wind-lease-areas/README.md) · [agent guide](boem-wind-lease-areas/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/catalog.json) to see the styles and download the files. A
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
| [NOAA submarine cables (US waters)](noaa-submarine-cables-us/README.md) | infrastructure | [US Government work, public domain (17 U.S.C. 105)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |
| [Subsea telecommunication cables in European waters (EMODnet Human Activities)](emodnet-telecom-cables/README.md) | infrastructure | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Subsea power cables in European waters (EMODnet Human Activities)](emodnet-power-cables/README.md) | infrastructure | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Offshore structures, deduplicated across sources](offshore-structures/README.md) | infrastructure | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Charted wrecks and obstructions in US waters (NOAA ENC Direct)](noaa-wrecks-obstructions/README.md) | infrastructure | [CC0 1.0 Universal Public Domain Dedication, per NOAA Office of Coast Survey data licensing](https://nauticalcharts.noaa.gov/data/data-licensing.html) | `open` |
| [Oil and gas platforms, Gulf of Mexico OCS (BSEE/BOEM)](boem-gom-platforms/README.md) | infrastructure | [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/platform_meta.html) | `open` |
| [Offshore pipelines, Gulf of Mexico OCS (BSEE/BOEM)](boem-gom-pipelines/README.md) | infrastructure | [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html) | `open` |
| [Offshore wind farms in European seas (EMODnet Human Activities)](emodnet-wind-farms/README.md) | infrastructure | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Offshore oil and gas installations in European seas (EMODnet Human Activities)](emodnet-oil-gas-installations/README.md) | infrastructure | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Global Energy Monitor offshore wind and oil/gas fields (served by the sibling catalog)](gem-offshore-wind-and-fields-link/README.md) | infrastructure | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Offshore wind lease areas, US Outer Continental Shelf (BOEM)](boem-wind-lease-areas/README.md) | infrastructure | [U.S. Government Work (public domain)](https://www.usa.gov/publicdomain/label/1.0/) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 9 collections
- [Marine protected areas](../protected-areas/README.md), 3 collections
- [Ports, harbours and anchorages](../ports/README.md), 5 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 1 collection
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 7 collections
- [Cross-theme aggregates](../derived/README.md), 2 collections

See the [catalog README](../README.md) for every collection and every license.
