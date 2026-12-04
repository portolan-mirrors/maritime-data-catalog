# Marine protected areas

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Where fishing, anchoring or transit is restricted for conservation: marine protected areas, Ramsar wetlands, UNESCO marine World Heritage sites and the regional inventories. The best-known global set, the [World Database on Protected Areas](https://www.protectedplanet.net/), forbids redistribution, so it is here as a `link-only` collection: the metadata and a link to the producer's own download, and a pointer to the open alternatives in this group. Read each collection's license line before you use it; this is the group where the terms vary most.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [Ramsar Sites Information Service](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/collection.json) | [Ramsar Sites Information Service (boundaries and centroids)](https://rsis.ramsar.org/ris-search/) | [Ramsar licence information (text not extracted)](https://www.ramsar.org/licence-information) | `link-only` | — | [README](ramsar-sites/README.md) · [agent guide](ramsar-sites/AGENTS.md) |
| [World Database on Protected Areas (WDPA) — marine subset](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/wdpa-marine/collection.json) | [World Database on Protected Areas (marine subset)](https://www.protectedplanet.net/en/legal) | [UNEP-WCMC and IUCN Protected Planet terms](https://www.protectedplanet.net/en/legal) | `link-only` | — | [README](wdpa-marine/README.md) · [agent guide](wdpa-marine/AGENTS.md) |
| [Marine protected areas in US waters (NOAA MPA Inventory)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/collection.json) | [NOAA Marine Protected Areas Inventory (IUCN MPAs, feature service)](https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/) | [US Government work, public domain](https://www.fisheries.noaa.gov/inport/item/69506) | `open` | 981 | [README](noaa-mpa-inventory/README.md) · [agent guide](noaa-mpa-inventory/AGENTS.md) |
| [Marine and coastal Natura 2000 sites (EEA, end 2024)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/collection.json) | [Natura 2000 (vector), end-2024 EEA release, marine and coastal subset via EMODnet Human Activities](https://emodnet.ec.europa.eu/geonetwork/emodnet/api/records/ac911c34-1692-4642-a031-87bcb5822158) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` | 4,418 | [README](eea-natura2000-marine/README.md) · [agent guide](eea-natura2000-marine/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/catalog.json) to see the styles and download the files. A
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
| [Ramsar Sites Information Service](ramsar-sites/README.md) | protected-areas | [Ramsar licence information (text not extracted)](https://www.ramsar.org/licence-information) | `link-only` |
| [World Database on Protected Areas (WDPA) — marine subset](wdpa-marine/README.md) | protected-areas | [UNEP-WCMC and IUCN Protected Planet terms](https://www.protectedplanet.net/en/legal) | `link-only` |
| [Marine protected areas in US waters (NOAA MPA Inventory)](noaa-mpa-inventory/README.md) | protected-areas | [US Government work, public domain](https://www.fisheries.noaa.gov/inport/item/69506) | `open` |
| [Marine and coastal Natura 2000 sites (EEA, end 2024)](eea-natura2000-marine/README.md) | protected-areas | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Ports, harbours and anchorages](../ports/README.md), 5 collections
- [Offshore infrastructure](../infrastructure/README.md), 10 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 5 collections
- [Derived: products built here](../derived/README.md), 6 collections

See the [catalog README](../README.md) for every collection and every license.
