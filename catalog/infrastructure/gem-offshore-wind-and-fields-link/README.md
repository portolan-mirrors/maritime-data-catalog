# Global Energy Monitor offshore wind and oil/gas fields (see sibling catalog)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/gem-offshore-wind-and-fields-link/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

## What this is

A cross-catalog pointer, not a restriction case. [Global Energy
Monitor](https://globalenergymonitor.org/) (GEM) publishes global trackers
of power infrastructure and fossil-fuel extraction. The same maintainer
already mirrors them, under CC BY 4.0, in
the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog)
on Source Cooperative. Rebuilding or copying that work here would
duplicate it for no reader benefit, so this collection only links to it.

## What this record contains

Metadata and links only: this record and links to the two sibling
collections that actually carry offshore wind and oil/gas field data. No
GeoParquet, no PMTiles, no styles, no thumbnail of its own.

## Where the actual data lives

- [renewables-and-other-power/wind](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind):
  Global Wind Power Tracker, February 2026 release. 33,248 phases at
  27,010 project locations in 165 countries and areas, GeoParquet and
  PMTiles, CC BY 4.0. Confirmed live 2026-12-03. Its installation-type
  column distinguishes offshore from onshore projects; filter on that to
  isolate the maritime-relevant rows.
- [oil-and-gas/oil-gas-extraction](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction):
  Global Oil and Gas Extraction Tracker, March 2026 release. 7,673 fields
  in 95 countries and areas (6,481 operating, 455 discovered, 240
  mothballed), plus 972 mapped field outlines; an onshore-offshore style
  ships with the collection. Confirmed live 2026-12-03.

## Caveats

- This entry's `extent.temporal` start (February 2026) reflects the wind
  tracker's release; the oil/gas tracker's March 2026 release is the more
  recent of the two. Both trackers update periodically; check the sibling
  catalog's own `updated` field before relying on a specific count.
- Do not copy GEM data into `staging/publish/` or `catalog/` in *this*
  repository: it belongs in, and is already served from, the sibling
  catalog.

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [Global Energy Monitor](https://globalenergymonitor.org/).
Original source: [GEM trackers (mirrored by sibling catalog)](https://github.com/portolan-mirrors/global-energy-monitor-catalog).
Original files:

- [Sibling catalog: Global Wind Power Tracker collection page (confirmed live 2026-12-03)](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind)
- [Sibling catalog: Global Oil and Gas Extraction Tracker collection page (confirmed live 2026-12-03)](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction)

Mirrored release: **Feb 2026 / Mar 2026**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Do not copy. Link to sibling catalog collections renewables-and-other-power/wind and oil-and-gas/oil-gas-extraction (both CC-BY-4.0). Verified live 2026-12-03 at both source.coop collection pages below.

Attribution: *Global Energy Monitor (CC BY 4.0)*

Cite as: *Global Energy Monitor, Global Wind Power Tracker, February 2026 release (33,248 phases at 27,010 project locations in 165 countries and areas, per source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind); Global Oil and Gas Extraction Tracker, March 2026 release (7,673 fields in 95 countries and areas, 972 mapped field outlines, per .../oil-and-gas/oil-gas-extraction).*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
