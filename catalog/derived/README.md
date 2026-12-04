# Derived: products built here

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Products this catalog computes from the others: the flat `maritime-zones-lookup` table that answers 'which zone is this position in' in one join, the multi-band distance raster, polygonized depth bands and shipping corridors, a port-approach partition that tells at-berth from at-anchor from inbound, one deduplicated table of offshore structures, the sensitive and risk-area layers, an H3 context grid, and the MMSI flag-state lookup. Each collection lists every input and its license, and carries the most restrictive class of its inputs. Non-commercial inputs are kept out of `maritime-zones-lookup` on purpose, so the featured layer stays usable by anyone. The design for the whole group is in [docs/research/derived-collections.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md).

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [MMSI Maritime Identification Digits to flag state](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/collection.json) | [ITU Table of Maritime Identification Digits (GLAD allocation database)](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx) | [ITU copyright notice: "ITU holds copyright in the information available on this Web site, unless otherwise stated"](https://www.itu.int/en/Pages/copyright.aspx) | `open` | 294 | [README](mmsi-mid-flag-states/README.md) · [agent guide](mmsi-mid-flag-states/AGENTS.md) |
| [Offshore structures, deduplicated across sources (derived)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/offshore-structures/collection.json) | [Offshore structures, deduplicated across sources (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` | 82,610 | [README](offshore-structures/README.md) · [agent guide](offshore-structures/AGENTS.md) |
| [Polygonized isobath bands from GEBCO (derived)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/depth-bands/collection.json) | [Polygonized isobath bands (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Inherited from the GEBCO grid terms (public domain per gebco.net; see the input's unresolved terms)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` | 148,477 | [README](depth-bands/README.md) · [agent guide](depth-bands/AGENTS.md) |
| [Multi-band distance and depth COG (derived)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/distance-fields/collection.json) | [Multi-band distance COG (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` | — | [README](distance-fields/README.md) · [agent guide](distance-fields/AGENTS.md) |
| [Port approaches: berth, anchorage and fairway partition (derived, no WPI yet)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/collection.json) | [Port approach partition: berth, anchorage, approach, fairway (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Open Data Commons Open Database License 1.0 (share-alike, inherited from the OSM input)](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` | 29,793 | [README](port-approaches/README.md) · [agent guide](port-approaches/AGENTS.md) |
| [Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/collection.json) | [Sensitive areas: MPAs, cable and pipeline corridors, safety zones (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` | 20,712 | [README](sensitive-areas/README.md) · [agent guide](sensitive-areas/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/catalog.json) to see the styles and download the files. A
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
| [MMSI Maritime Identification Digits to flag state](mmsi-mid-flag-states/README.md) | derived | [ITU copyright notice: "ITU holds copyright in the information available on this Web site, unless otherwise stated"](https://www.itu.int/en/Pages/copyright.aspx) | `open` |
| [Offshore structures, deduplicated across sources (derived)](offshore-structures/README.md) | derived | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Polygonized isobath bands from GEBCO (derived)](depth-bands/README.md) | derived | [Inherited from the GEBCO grid terms (public domain per gebco.net; see the input's unresolved terms)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` |
| [Multi-band distance and depth COG (derived)](distance-fields/README.md) | derived | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [Port approaches: berth, anchorage and fairway partition (derived, no WPI yet)](port-approaches/README.md) | derived | [Open Data Commons Open Database License 1.0 (share-alike, inherited from the OSM input)](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` |
| [Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived)](sensitive-areas/README.md) | derived | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 4 collections
- [Ports, harbours and anchorages](../ports/README.md), 5 collections
- [Offshore infrastructure](../infrastructure/README.md), 10 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 5 collections

See the [catalog README](../README.md) for every collection and every license.
