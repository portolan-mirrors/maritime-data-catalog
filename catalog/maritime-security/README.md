# Maritime security

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Piracy and armed-robbery incident reports, military danger and restricted zones, and the areas the shipping industry designates as high risk. The public-domain [NGA Anti-Shipping Activity Messages](https://msi.nga.mil/Piracy) are the only open global incident set with coordinates; the IMB and ReCAAP reporting centres publish reports but forbid redistribution of the underlying data, so their collections are `link-only`. Industry risk-area boundaries are published as prose and chart coordinates rather than as data files, so any polygon version is a digitization; a collection that carries one documents the digitization in its README.

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [ICC IMB Piracy Reporting Centre incident reports](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/imb-piracy-reports/collection.json) | [ICC IMB Piracy Reporting Centre](https://icc-ccs.org/imb-piracy-reporting-centre-2/) | [ICC Commercial Crime Services Terms & Conditions](https://icc-ccs.org/terms-conditions/) | `link-only` | — | [README](imb-piracy-reports/README.md) · [agent guide](imb-piracy-reports/AGENTS.md) |
| [ReCAAP ISC piracy and armed robbery incident reports](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/recaap-incidents/collection.json) | [ReCAAP ISC incident reports](https://www.recaap.org/reports) | [All rights reserved](https://www.recaap.org/terms) | `link-only` | — | [README](recaap-incidents/README.md) · [agent guide](recaap-incidents/AGENTS.md) |
| [Danger zones and restricted areas in US waters (33 CFR 334)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/collection.json) | [Danger Zones and Restricted Areas, MarineCadastre.gov](https://www.fisheries.noaa.gov/inport/item/48876) | [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` | 422 | [README](marinecadastre-danger-zones-restricted-areas/README.md) · [agent guide](marinecadastre-danger-zones-restricted-areas/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/catalog.json) to see the styles and download the files. A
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
| [ICC IMB Piracy Reporting Centre incident reports](imb-piracy-reports/README.md) | maritime-security | [ICC Commercial Crime Services Terms & Conditions](https://icc-ccs.org/terms-conditions/) | `link-only` |
| [ReCAAP ISC piracy and armed robbery incident reports](recaap-incidents/README.md) | maritime-security | [All rights reserved](https://www.recaap.org/terms) | `link-only` |
| [Danger zones and restricted areas in US waters (33 CFR 334)](marinecadastre-danger-zones-restricted-areas/README.md) | maritime-security | [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 4 collections
- [Ports, harbours and anchorages](../ports/README.md), 6 collections
- [Offshore infrastructure](../infrastructure/README.md), 11 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 7 collections
- [Cross-theme aggregates](../derived/README.md), 2 collections

See the [catalog README](../README.md) for every collection and every license.
