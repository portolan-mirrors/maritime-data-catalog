# Fishing areas

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

The reporting and management grids fisheries data is published against: FAO major fishing areas, the competence areas of the regional fishery bodies, and the CCAMLR statistical areas for the Southern Ocean. Every fisheries statistic is reported by one of these areas, so this is the group that lets a vessel track be compared with a catch or effort figure.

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
| [FAO major fishing areas](fao-major-fishing-areas/README.md) | fisheries | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode) | `open` |
| [ICES statistical areas and rectangles](ices-statistical-areas/README.md) | fisheries | [ICES Data Policy (not an SPDX licence)](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 2 collections
- [Ports, harbours and anchorages](../ports/README.md), 5 collections
- [Offshore infrastructure](../infrastructure/README.md), 10 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 5 collections
- [Derived: products built here](../derived/README.md), 3 collections

See the [catalog README](../README.md) for every collection and every license.
