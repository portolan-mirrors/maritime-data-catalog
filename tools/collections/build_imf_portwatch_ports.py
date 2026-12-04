#!/usr/bin/env python3
"""ports/imf-portwatch-ports: link-only metadata pointer.

IMF copyright and usage terms (imf.org/en/about/copyright-and-terms,
verified 2026-12-03) require permission to copy or download IMF content
systematically, so no data is mirrored here. See
docs/research/ports-anchorages.md "IMF PortWatch ports and chokepoints".
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "imf-portwatch-ports"


def rel(cid: str) -> str:
    return mc.browser_url(f"{mc.coll_path(cid)}/collection.json")


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="IMF PortWatch ports database",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to the [IMF PortWatch](https://portwatch.imf.org/) ports "
            "database, built with the UN Global Platform. The producer's "
            "[FeatureServer](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0) "
            "held exactly 2,071 port points when queried on 2026-12-03, with "
            "columns including port id, port name, country, ISO3, UN/LOCODE, "
            "vessel counts by ship type, and top trading industries and "
            "import/export shares. The [IMF's copyright and usage "
            "terms](https://www.imf.org/en/about/copyright-and-terms), "
            "verified 2026-12-03, state: \"IMF written permission must be "
            "obtained for other uses, including: Copying or downloading IMF "
            "Content in any systematic way\", and that re-using, publishing "
            "or disseminating a substantial amount beyond Fair Use needs "
            "permission \"whether for commercial or noncommercial "
            "purposes.\" This catalog therefore carries no geometry, no row "
            "count and no `table:columns`.\n\n"
            "For the catalog's own open, public-domain global ports point "
            f"layer, see [ports/nga-world-port-index]({rel('nga-world-port-index')}) "
            "(NGA World Port Index, over 3,700 ports). For resolving an AIS "
            "Message 5 destination string to a location, see "
            f"[ports/un-locode]({rel('un-locode')}). See [AGENTS.md](AGENTS.md) "
            "for what a reader can and cannot do with this pointer."
        ),
        keywords=["ports", "IMF PortWatch", "UN Global Platform",
                   "vessel traffic", "trade"],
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
    body = f"""## What this is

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

[ports/nga-world-port-index]({rel('nga-world-port-index')}) carries the NGA
World Port Index, a public-domain global ports point layer (over 3,700
ports), buildable and joinable where this pointer is not.
[ports/un-locode]({rel('un-locode')}) resolves UN/LOCODE codes, which
PortWatch's own `LOCODE` column also carries, to a location, useful for
decoding an AIS Message 5 destination string.

## Caveats

- PortWatch's 2,071-port count is smaller than WPI's "over 3,700 ports";
  the two do not cover identical port sets.
- Emailing `copyright@imf.org` for permission was not attempted this
  session; if granted, re-classify this collection and build it properly.
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md: ports/imf-portwatch-ports

## Overview

This collection carries no data. It documents the IMF PortWatch ports
database and links to its public FeatureServer, because the IMF's
copyright terms require written permission for systematic copying or
downloading. There is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection has no `data` asset, so DuckDB and other query tools have
nothing to read here. The source is a public ArcGIS REST endpoint that can
be queried directly, under the IMF's terms:

```
https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0/query?where=1=1&outFields=*&f=geojson
```

Querying the producer's endpoint directly differs from this catalog
redistributing a copy. Whether a particular reuse of the results needs IMF
permission is a question for the IMF, not something this documentation
settles.

## Schema & field notes

None in this catalog. The source layer's own columns include `portid`,
`portname`, `country`, `ISO3`, `LOCODE`, vessel counts by ship type, and
`industry_top1`-`industry_top3` with import/export shares (per the
dossier; not independently re-verified field-by-field this session).

## Data quality & usage notes

Row count (2,071) was verified live via `returnCountOnly=true` on
2026-12-03; re-verify before relying on it, since PortWatch updates
continuously per its own release cadence.

## Example queries

None: this catalog holds no data to query. For a working join recipe
against an open global ports point layer, see
[ports/nga-world-port-index/AGENTS.md]({rel('nga-world-port-index')}) once
that collection is built.

## Related collections

- [ports/nga-world-port-index]({rel('nga-world-port-index')}): public-domain
  NGA World Port Index, the catalog's actual joinable global ports point
  layer.
- [ports/un-locode]({rel('un-locode')}): UN/LOCODE codes, for resolving an
  AIS Message 5 destination string to a location.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
