# AGENTS.md — protected-areas/wdpa-marine

## Overview

This collection carries **no data**. It documents the World Database on
Protected Areas (WDPA) marine subset and links to the producer, because
[Protected Planet's terms](https://www.protectedplanet.net/en/legal) forbid
redistribution. There is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

You cannot query this collection with DuckDB or any other tool: there is no
`data` asset. To use WDPA, request it directly from
[Protected Planet](https://www.protectedplanet.net/en/thematic-areas/wdpa)
under UNEP-WCMC's own terms.

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

A derived "inside an MPA" flag built from a WDPA download is a Derivative
Work under UNEP-WCMC's terms and needs their written permission — do not
build one from a personal WDPA download and publish it from this catalog.

## Example queries

None: there is nothing to query. For a working join recipe against an open
MPA layer, see
[protected-areas/protectedseas-navigator/AGENTS.md](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/protectedseas-navigator/collection.json)
once that collection is built.

## Related collections

- [protected-areas/protectedseas-navigator](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/protectedseas-navigator/collection.json) —
  open (CC BY 4.0, pending confirmation) MPA polygons with protection level
  and fishing regulation; the catalog's actual joinable MPA layer.
- [MPAtlas](https://www.marine-conservation.org/mpatlas/) — a second
  non-commercial, non-redistributable MPA database, named for its
  protection-level assessments.
