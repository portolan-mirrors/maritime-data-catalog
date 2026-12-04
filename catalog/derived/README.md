# Cross-theme aggregates

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/catalog.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

Collections computed from inputs in several of this catalog's themes, where no single theme fits: `sensitive-areas`, one polygon table of zones a vessel position can be screened against (protected areas, platform safety zones, cable corridors, restricted areas, from seven collections); `mmsi-mid-flag-states`, the MMSI Maritime Identification Digits to flag-state lookup; and the planned `maritime-zones-lookup`, one flat subdivided polygon table over the zone collections. Aggregates computed from one theme's inputs live in that theme: see `coast-bathymetry/depth-bands`, `coast-bathymetry/distance-fields`, `ports/port-approaches` and `infrastructure/offshore-structures`. Each collection here lists every input with its license and carries the most restrictive license class of its inputs; non-commercial inputs are excluded from `maritime-zones-lookup`. The design notes are in [docs/research/derived-collections.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md).

## Collections

| Collection | Source | License | Class | Rows | Docs |
|---|---|---|---|---:|---|
| [MMSI Maritime Identification Digits to flag state](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/collection.json) | [ITU Table of Maritime Identification Digits (GLAD allocation database)](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx) | [ITU copyright notice: "ITU holds copyright in the information available on this Web site, unless otherwise stated"](https://www.itu.int/en/Pages/copyright.aspx) | `open` | 294 | [README](mmsi-mid-flag-states/README.md) · [agent guide](mmsi-mid-flag-states/AGENTS.md) |
| [Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/collection.json) | [Sensitive areas: MPAs, cable and pipeline corridors, safety zones (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog) | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` | 20,712 | [README](sensitive-areas/README.md) · [agent guide](sensitive-areas/AGENTS.md) |

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/catalog.json) to see the styles and download the files. A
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
| [MMSI Maritime Identification Digits to flag state](mmsi-mid-flag-states/README.md) | derived | [ITU copyright notice: "ITU holds copyright in the information available on this Web site, unless otherwise stated"](https://www.itu.int/en/Pages/copyright.aspx) | `open` |
| [Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived)](sensitive-areas/README.md) | derived | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |

## The other groups

- [Maritime zones](../maritime-zones/README.md), 10 collections
- [Marine protected areas](../protected-areas/README.md), 4 collections
- [Ports, harbours and anchorages](../ports/README.md), 6 collections
- [Offshore infrastructure](../infrastructure/README.md), 11 collections
- [Shipping traffic](../shipping-traffic/README.md), 3 collections
- [Maritime security](../maritime-security/README.md), 3 collections
- [Fishing areas](../fisheries/README.md), 2 collections
- [Coast and bathymetry](../coast-bathymetry/README.md), 7 collections

See the [catalog README](../README.md) for every collection and every license.
