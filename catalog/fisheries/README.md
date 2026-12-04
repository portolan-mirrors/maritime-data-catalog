# Fishing areas

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

The reporting and management areas that fisheries statistics are published against: the [FAO major fishing areas](https://www.fao.org/fishery/en/area/search), the [ICES statistical areas](https://gis.ices.dk/geonetwork/srv/eng/catalog.search#/metadata/c784a0a3-752f-4b50-b02f-f225f6c815eb) for the Northeast Atlantic, and the competence areas of the regional fishery bodies. Catch and effort figures are reported per area, so joining a vessel position to an area code is what links a track to published fisheries statistics.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [FAO major fishing areas](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/collection.json) | [FAO Major Fishing Areas for Statistical Purposes (FAO_AREAS_ERASE)](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode) | `open` | 370 | [README](fao-major-fishing-areas/README.md) · [agent guide](fao-major-fishing-areas/AGENTS.md) |
| [ICES statistical areas and rectangles](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/collection.json) | [ICES Statistical Areas (and statistical rectangles mapped to them)](https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb) | [ICES Data Policy (not an SPDX licence)](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) | `open` | 66 | [README](ices-statistical-areas/README.md) · [agent guide](ices-statistical-areas/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/catalog.json) to see the styles and download the files. A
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
| [FAO major fishing areas](fao-major-fishing-areas/README.md) | fisheries | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode) | `open` |
| [ICES statistical areas and rectangles](ices-statistical-areas/README.md) | fisheries | [ICES Data Policy (not an SPDX licence)](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 4 collections
- [Ports, harbours and anchorages](../ports/README.md), 6 collections
- [Offshore infrastructure](../infrastructure/README.md), 11 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 7 collections
- [Cross-theme aggregates](../derived/README.md), 2 collections

See the [catalog README](../README.md) for every collection and every license.
