# Global Energy Monitor offshore wind and oil/gas fields (served by the sibling catalog)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/gem-offshore-wind-and-fields-link/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

## What this is

A view of [Global Energy Monitor](https://globalenergymonitor.org/) (GEM)
offshore wind and oil and gas data. The same maintainer already publishes
GEM's trackers, under CC BY 4.0, in the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog).
This collection copies none of it. Its assets are the sibling's published
files, by absolute URL, and its styles show only the offshore rows.

## Provenance

The data is already available upstream in a cloud-native format. For that
case portolan-spec `specs/portolan/core.md:261` says: "A catalog that provides
metadata for data that is already available upstream in a cloud-native format
does not need a `source` asset; its `data` asset points directly to the
upstream data." So the `data` assets here (GeoParquet) and the `visual` assets
(PMTiles) point at the sibling catalog, and each also carries the `source` role
to show that the bytes live upstream. The sibling serves them with
`access-control-allow-origin: *`. `file:size` and `file:checksum` are copied
from the sibling's own `collection.json` files (fetched 2026-12-07). They
go stale if the sibling republishes: re-run the builder to refresh them.

## What the files hold

- **Wind** (`data`, `wind-pmtiles`): Global Wind Power Tracker, February 2026
  release. 33,248 phase points. The three `installation_type` values that start
  with `Offshore` mark 2,077 offshore phases (hard mount 917, mount unknown
  724, floating 436). `Onshore` has 30,868 and `Unknown` 303.
- **Fields** (`oil-gas-fields`): Global Oil and Gas Extraction Tracker, March
  2026 release. 7,673 fields: 2,049 offshore, 5,181 onshore, 443 unknown
  (column `onshore_offshore`). 618 fields have no point geometry.
- **Outlines** (`oil-gas-outlines`): 972 mapped field polygons, 486 of them
  offshore. Most fields have no mapped outline.
- **Tiles** (`oil-gas-pmtiles`): layers `oil-gas-extraction` (points) and
  `oil-gas-extraction-outlines` (polygons).

## Caveats

- The styles hide onshore and unknown rows. Rows with `Unknown` installation
  type or `unknown` onshore/offshore class are not drawn, though some may be
  offshore.
- The temporal start (February 2026) is the wind release. The oil and gas
  release (March 2026) is newer. Both trackers update: check the sibling
  catalog before you rely on a count here.
- Do not copy GEM data into `staging/publish/` or `catalog/` in this
  repository. It belongs in, and is served from, the sibling catalog.

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`wind.parquet`](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.parquet) | 2.4 MB |
| PMTiles | [`wind.pmtiles`](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.pmtiles) | 12.7 MB |
| GeoParquet | [`oil-gas-extraction.parquet`](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction.parquet) | 0.6 MB |
| GeoParquet | [`oil-gas-extraction-outlines.parquet`](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction-outlines.parquet) | 2.2 MB |
| PMTiles | [`oil-gas-extraction.pmtiles`](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction.pmtiles) | 5.5 MB |

Pixel grid, CRS and per-band data type, nodata and statistics: `proj:` and
`raster:bands` on the data asset in [collection.json](collection.json). The
[agent guide](AGENTS.md) has the sampling recipes and the quirks.

## Map styles

| Style | What it shows |
|---|---|
| Offshore wind and oil/gas (default) | Offshore wind phases by installation type, over offshore oil and gas fields and their mapped outlines. Onshore rows are hidden. |
| Offshore wind by installation type | Offshore wind phases: hard mount, floating or mount unknown. |
| Offshore wind by status | Offshore wind phases by GEM development status, from pre-construction to retired. |
| Offshore oil and gas fields by status | Offshore fields by GEM status. Fields with no status draw in the fallback colour. |
| Offshore oil and gas fields and outlines by fuel type | Offshore fields as points and mapped outlines as polygons, by fuel type. |

## Source and license

Producer: [Global Energy Monitor](https://globalenergymonitor.org/).
Original source: [GEM trackers (mirrored by sibling catalog)](https://github.com/portolan-mirrors/global-energy-monitor-catalog).

Mirrored release: **Feb 2026 / Mar 2026**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). CC BY 4.0 permits redistribution, so this is not a link-only case. No data is copied: the assets point at the sibling catalog's published files (portolan-spec core.md:261). Verified live 2026-12-07.

Attribution: *Global Energy Monitor (CC BY 4.0)*

Cite as: *Global Energy Monitor, Global Wind Power Tracker, February 2026 release (33,248 phases at 27,010 project locations in 165 countries and areas, per source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind); Global Oil and Gas Extraction Tracker, March 2026 release (7,673 fields in 95 countries and areas, 972 mapped field outlines, per .../oil-and-gas/oil-gas-extraction).*

No changes: no data is copied. The assets are the sibling catalog's files by absolute URL; the styles filter them to offshore rows.
The producer does not endorse this mirror.
