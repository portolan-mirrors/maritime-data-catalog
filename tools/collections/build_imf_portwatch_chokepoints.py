#!/usr/bin/env python3
"""shipping-traffic/imf-portwatch-chokepoints: link-only metadata pointer.

IMF copyright and usage terms (imf.org/en/about/copyright-and-terms,
verified 2026-12-03) require permission to copy or download IMF content
systematically; the same terms govern the chokepoints item as the ports
item (both are IMF PortWatch products on the same site). No data is
mirrored here. See docs/research/traffic-infrastructure.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "imf-portwatch-chokepoints"


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="IMF PortWatch chokepoints",
        description=(
            "This collection is a metadata-only pointer to the "
            "[IMF PortWatch](https://portwatch.imf.org/) chokepoints "
            "database, built with the UN Global Platform; no data is "
            "mirrored here. The producer's "
            "[FeatureServer](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0) "
            "held exactly 28 chokepoint points (Panama Canal, Suez Canal, "
            "Strait of Hormuz, Strait of Malacca and others) when queried "
            "on 2026-12-03, with the same vessel-traffic schema as the ports "
            "item. The [IMF's copyright and usage "
            "terms](https://www.imf.org/en/about/copyright-and-terms), "
            "verified 2026-12-03, state: \"IMF written permission must be "
            "obtained for other uses, including: Copying or downloading IMF "
            "Content in any systematic way.\" This catalog therefore carries "
            "no geometry, no row count and no `table:columns`.\n\n"
            "No open, global, named-chokepoint dataset exists elsewhere in "
            "this registry: the catalog's US-only fairways and lanes layer "
            "and its worldwide traffic-density raster are both different "
            "kinds of data. See [AGENTS.md](AGENTS.md) for what this "
            "pointer does and does not provide."
        ),
        keywords=["chokepoints", "IMF PortWatch", "UN Global Platform",
                   "shipping lanes", "canal", "strait"],
        bbox=[-180.0, -90.0, 180.0, 90.0],
        temporal=("2026-12-03T00:00:00Z", None),
        row_count=None,
        columns=[],
        data_path=None,
        data_title=None,
        pmtiles_path=None,
        pmtiles_title=None,
        styles=[],
        primary_geometry=None,
    )
    body = """## What this is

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
"""
    mc.write_readme(CID, body)
    agents = """# AGENTS.md — shipping-traffic/imf-portwatch-chokepoints

## Overview

This collection carries no data. It documents the IMF PortWatch
chokepoints database and links to its public FeatureServer, because the
IMF's copyright terms require written permission for systematic copying or
downloading. There is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset in this catalog. The source is a public ArcGIS REST
endpoint that can be queried directly, under the IMF's terms:

```
https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0/query?where=1=1&outFields=*&f=geojson
```

Querying the producer's own endpoint directly is not the same as this
catalog redistributing a copy. Whether a particular reuse of the result
needs IMF permission is a separate question for the querier to resolve
with the IMF.

## Schema & field notes

None in this catalog. The source layer shares the ports item's schema:
`portid`/`portname` (here, the chokepoint's id/name), vessel counts by ship
type, and trade-share columns.

## Data quality & usage notes

Row count (28) was verified live via `returnCountOnly=true` on 2026-12-03;
re-verify before relying on it. There is no open substitute dataset in this
registry for named global chokepoints.

## Example queries

None: this catalog holds no data to query, and no open chokepoint layer
exists elsewhere in the registry to redirect to.

## Related collections

None open in this catalog for this specific question. See
`shipping-traffic/worldbank-shipping-traffic-density` for a traffic-density
raster (a different kind of answer) and `ports/imf-portwatch-ports` for the
companion link-only pointer to the ports side of the same producer.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
