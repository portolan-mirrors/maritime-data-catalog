# IMF PortWatch ports database

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/imf-portwatch-ports/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms).

## What this is

This record documents [IMF PortWatch](https://portwatch.imf.org/)'s ports
database and links to it. IMF PortWatch, built with the UN Global
Platform, tracks port-level vessel traffic and trade statistics worldwide.
Its public
[FeatureServer](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0)
held exactly 2,071 port points when queried with `returnCountOnly` on
2026-12-03, with columns for port id, port name, country, ISO3, UN/LOCODE,
vessel counts by ship type, and the top trading industries and
import/export shares for each port.

## Why no data is mirrored

The [IMF's copyright and usage
terms](https://www.imf.org/en/about/copyright-and-terms), verified
2026-12-03, state: "IMF written permission must be obtained for other
uses, including: Copying or downloading IMF Content in any systematic
way." The same page adds that "Re-using, publishing, and disseminating a
substantial amount beyond 'Fair Use,' whether for commercial or
noncommercial purposes" also needs permission. Downloading and converting
2,071 rows to GeoParquet would be the kind of systematic copying the terms
require permission for, so this catalog carries no geometry, no row count
and no `table:columns`.

## What this record contains

Metadata and links only: this record and a link to the producer's public
FeatureServer, which anyone can query directly under the IMF's terms. It
carries no GeoParquet, no PMTiles, no styles and no thumbnail.

## Open alternative in this catalog

[ports/nga-world-port-index](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/nga-world-port-index/collection.json) carries the NGA
World Port Index, a public-domain global ports point layer (over 3,700
ports), buildable and joinable where this pointer is not.
[ports/un-locode](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/collection.json) resolves UN/LOCODE codes, which
PortWatch's own `LOCODE` column also carries, to a location, useful for
decoding an AIS Message 5 destination string.

## Caveats

- PortWatch's 2,071-port count is smaller than WPI's "over 3,700 ports";
  the two do not cover identical port sets.
- Emailing `copyright@imf.org` for permission was not attempted this
  session; if granted, re-classify this collection and build it properly.

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [IMF PortWatch](https://portwatch.imf.org/).
Original source: [IMF PortWatch ports database](https://portwatch.imf.org/).
Original files:

- [Ports FeatureServer (2,071 points, verified live by query 2026-12-03)](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0)

Mirrored release: **continuously updated**.

License: [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms). Verified 2026-12-03 on https://www.imf.org/en/about/copyright-and-terms: "IMF written permission must be obtained for other uses, including: Copying or downloading IMF Content in any systematic way", and separately "Re-using, publishing, and disseminating a substantial amount beyond 'Fair Use,' whether for commercial or noncommercial purposes" also needs permission. The FeatureServer's live count, queried 2026-12-03 with returnCountOnly, is exactly 2,071 features, matching the figure already on file.

Attribution: *Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)*

Cite as: *IMF PortWatch, UN Global Platform. portwatch.imf.org*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
