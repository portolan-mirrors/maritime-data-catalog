#!/usr/bin/env python3
"""maritime-security/imb-piracy-reports: link-only metadata pointer.

The ICC International Maritime Bureau (IMB) Piracy Reporting Centre's terms
and conditions (https://icc-ccs.org/terms-conditions/, verified 2026-12-03)
reserve reproduction rights and offer no license over the live map or report
content, so no data is mirrored here. See docs/research/maritime-security.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "imb-piracy-reports"


def rel(cid: str) -> str:
    return mc.browser_url(f"{mc.coll_path(cid)}/collection.json")


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="ICC IMB Piracy Reporting Centre incident reports",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to the [IMB Piracy Reporting Centre](https://icc-ccs.org/imb-piracy-reporting-centre-2/), "
            "run by the [ICC International Maritime Bureau](https://icc-ccs.org/) since 1992 as a "
            "24-hour, free reporting point for ship masters and a "
            "[live piracy map](https://icc-ccs.org/map/) of attempted, "
            "boarded, fired-upon, hijacked and suspicious-vessel incidents "
            "worldwide. ICC CCS's "
            "[terms and conditions](https://icc-ccs.org/terms-conditions/) "
            "state: \"This website contains material which is owned by or "
            "licensed to us... Reproduction is prohibited other than in "
            "accordance with the copyright notice, which forms part of these "
            "terms and conditions.\" No separate data license or bulk-download "
            "grant for incident records was found, so this catalog treats the "
            "map and report content as all rights reserved and carries no "
            "geometry, no row count and no `table:columns`.\n\n"
            "For the catalog's own open, public-domain piracy and "
            "maritime-crime point layer, see "
            f"[maritime-security/nga-asam]({rel('nga-asam')}) (NGA "
            "Anti-Shipping Activity Messages), built separately. For Asia "
            "specifically, see "
            f"[maritime-security/recaap-incidents]({rel('recaap-incidents')}), "
            "a parallel link-only pointer to the regional ReCAAP ISC reports. "
            "See [AGENTS.md](AGENTS.md) for what a reader can and cannot do "
            "with this pointer."
        ),
        keywords=["piracy", "armed robbery", "maritime security",
                   "IMB", "ICC", "incident reports"],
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

This collection points to the [ICC International Maritime Bureau (IMB)
Piracy Reporting Centre](https://icc-ccs.org/imb-piracy-reporting-centre-2/)
and mirrors none of its data. The Centre, based in Kuala Lumpur with an
office in London, has operated a 24-hour, free piracy and armed-robbery
reporting service for ship masters since 1992. Its
[live piracy map](https://icc-ccs.org/map/) plots attempted attacks,
boarded vessels, vessels fired upon, hijackings and suspicious-vessel
sightings for the current year, with archived maps for prior years, and the
Centre issues periodic piracy and armed robbery reports on request.

## Why no data is mirrored

ICC Commercial Crime Services' [terms and
conditions](https://icc-ccs.org/terms-conditions/) state: "This website
contains material which is owned by or licensed to us... Reproduction is
prohibited other than in accordance with the copyright notice, which forms
part of these terms and conditions." No separate license grant for bulk
reuse of incident records was found on the site, and there is no public API
or structured download. The terms do permit linking to the ICC CCS website
without prior written consent, which is what this collection does.

## What this record contains

Metadata and links only: this record, a link to the live map, and a link to
the Piracy Reporting Centre's own page. No GeoParquet, no PMTiles, no
styles, no thumbnail.

## Open alternative in this catalog

[maritime-security/nga-asam]({rel('nga-asam')}) carries NGA Anti-Shipping
Activity Messages, a public-domain point layer of piracy and other maritime
crime incidents, buildable and joinable where this pointer is not.

## Regional counterpart

[maritime-security/recaap-incidents]({rel('recaap-incidents')}) is the
equivalent link-only pointer for ReCAAP ISC's Asia-focused reporting, kept
as its own entry because it is a distinct producer with a distinct
reporting area.

## Caveats

- "Live" here means continuously updated by the producer; this catalog's
  record is a snapshot of the pointer, verified 2026-12-03, not of the
  incidents themselves.
- Report content can name crews and vessels; this catalog does not carry
  or republish any of it.
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md — maritime-security/imb-piracy-reports

## Overview

This collection carries **no data**. It documents the ICC IMB Piracy
Reporting Centre and links to its live map and reports, because ICC
Commercial Crime Services' terms reserve reproduction rights and grant no
public license over the content. There is no GeoParquet, no PMTiles and no
join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is no
`data` asset. Current incidents are on the
[live piracy map](https://icc-ccs.org/map/), and reports can be requested
from the [Piracy Reporting Centre](https://icc-ccs.org/imb-piracy-reporting-centre-2/).

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

Do not scrape or bulk-download the live map: ICC CCS's terms reserve
reproduction rights, and no bulk-reuse grant was found on the site.

## Example queries

None: there is nothing to query. For a working join recipe against an open
piracy/incident point layer, see
[maritime-security/nga-asam/AGENTS.md]({rel('nga-asam')}) once that
collection is built.

## Related collections

- [maritime-security/nga-asam]({rel('nga-asam')}): public-domain NGA
  Anti-Shipping Activity Messages, the catalog's actual joinable piracy and
  maritime-crime point layer.
- [maritime-security/recaap-incidents]({rel('recaap-incidents')}): the
  regional (Asia) counterpart to this global pointer, also link-only.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
