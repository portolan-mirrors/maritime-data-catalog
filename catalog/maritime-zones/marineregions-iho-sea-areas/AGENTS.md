# AGENTS.md — maritime-zones/marineregions-iho-sea-areas

## Overview

This collection carries **no data**. It documents IHO Sea Areas v3 (Marine
Regions / VLIZ) and links to the producer, because the product's own
non-commercial licence term and VLIZ's standing request not to rehost its
products both argue against mirroring it. There is no GeoParquet, no
PMTiles and no join key here.

## Accessing the data

You cannot query this collection with DuckDB or any other tool: there is no
`data` asset. Download the product directly from
[marineregions.org/downloads.php](https://www.marineregions.org/downloads.php)
and read its licence terms in the download form before using it.

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

Do not feed a personal download of this product into any derived
collection in this catalog, especially `derived/maritime-zones-lookup`,
which is designed to exclude it.

## Example queries

None: there is nothing to query. For a working join recipe against an open
sea-name layer, see
[maritime-zones/natural-earth-marine-polys/AGENTS.md](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/collection.json)
once that collection is built.

## Related collections

- [maritime-zones/marineregions-eez-iho](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-iho/collection.json) —
  EEZ boundaries intersected with IHO sea names (license class pending its
  own check - see HANDOFF.md).
- [maritime-zones/natural-earth-marine-polys](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/collection.json) —
  fully open (public domain) sea-name polygons.
