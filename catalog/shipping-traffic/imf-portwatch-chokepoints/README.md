# IMF PortWatch chokepoints

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/imf-portwatch-chokepoints/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms).

## What this is

This collection points to chokepoint data without mirroring it.
[IMF PortWatch](https://portwatch.imf.org/), built with the UN Global
Platform, tracks vessel traffic through the world's major shipping
chokepoints (canals, straits and narrow passages such as the Panama Canal,
Suez Canal, Strait of Hormuz and Strait of Malacca). Its public
[FeatureServer](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0)
held exactly 28 chokepoint points when queried with `returnCountOnly` on
2026-12-03, sharing the ports item's schema (vessel counts by ship type,
trade shares).

## Why no data is mirrored

The [IMF's copyright and usage
terms](https://www.imf.org/en/about/copyright-and-terms), verified
2026-12-03, govern the whole IMF PortWatch item set: "IMF written
permission must be obtained for other uses, including: Copying or
downloading IMF Content in any systematic way", and "Re-using, publishing,
and disseminating a substantial amount beyond 'Fair Use,' whether for
commercial or noncommercial purposes" also needs permission. This catalog
carries no geometry, no row count and no `table:columns` for the same
reason given for
[ports/imf-portwatch-ports](../../ports/imf-portwatch-ports/README.md).

## Contents

Metadata and links only: this record and a link to the producer's public
FeatureServer, which anyone can query directly under the IMF's terms. No
GeoParquet, no PMTiles, no styles, no thumbnail.

## No open alternative

No other collection in this registry names global shipping chokepoints as
discrete features: `shipping-traffic/noaa-shipping-fairways-lanes` is US
waters only, and `shipping-traffic/worldbank-shipping-traffic-density` is a
traffic-density raster, not a set of named chokepoints. Neither is a real
substitute for "which chokepoint is this vessel near."

## Caveats

- 28 points is a small, hand-curated set; it is not exhaustive of every
  strait or narrow passage worldwide, only the ones IMF PortWatch tracks.
- Daily vessel-transit time series for these chokepoints is a separate
  PortWatch product, not covered by this pointer at all.

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [IMF PortWatch](https://portwatch.imf.org/).
Original source: [IMF PortWatch chokepoints](https://portwatch.imf.org/).
Original files:

- [Chokepoints FeatureServer (28 points, verified live by query 2026-12-03)](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0)

Mirrored release: **weekly**.

License: [IMF Copyright and Usage terms](https://www.imf.org/en/about/copyright-and-terms). Verified 2026-12-03 on https://www.imf.org/en/about/copyright-and-terms (the same terms page governs the whole IMF PortWatch item set, ports and chokepoints alike): "IMF written permission must be obtained for other uses, including: Copying or downloading IMF Content in any systematic way", and "Re-using, publishing, and disseminating a substantial amount beyond 'Fair Use,' whether for commercial or noncommercial purposes" also needs permission. The chokepoints FeatureServer's live count, queried 2026-12-03 with returnCountOnly, is exactly 28 features, matching the figure already on file. No open, global, named-chokepoint collection exists elsewhere in this registry to link as a `related` alternative: shipping-traffic/noaa-shipping-fairways-lanes is US-only and shipping-traffic/worldbank-shipping-traffic-density is a traffic-density raster, not named chokepoints, so neither is a real substitute. Note that in README rather than force a weak related link.

Attribution: *Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)*

Cite as: *IMF PortWatch, UN Global Platform.*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
