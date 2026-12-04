#!/usr/bin/env python3
"""maritime-security/recaap-incidents: link-only metadata pointer.

ReCAAP ISC's terms (https://www.recaap.org/terms, verified 2026-12-03) state
"Any rights not expressly granted herein are reserved" and grant no public
license over report content, so no data is mirrored here. See
docs/research/maritime-security.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "recaap-incidents"


def rel(cid: str) -> str:
    return mc.browser_url(f"{mc.coll_path(cid)}/collection.json")


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="ReCAAP ISC piracy and armed robbery incident reports",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to the [ReCAAP Information Sharing Centre](https://www.recaap.org/) "
            "(ReCAAP ISC), the intergovernmental body that reports piracy and "
            "armed robbery incidents against ships in Asia under the Regional "
            "Cooperation Agreement on Combating Piracy and Armed Robbery "
            "against Ships in Asia. ReCAAP ISC publishes weekly, monthly, "
            "quarterly, half-yearly, annual and special "
            "[reports](https://www.recaap.org/reports) as PDFs, with no API "
            "or structured dataset. Its "
            "[terms](https://www.recaap.org/terms) state: \"Any rights not "
            "expressly granted herein are reserved.\" No public license over "
            "report content was found, so this catalog carries no geometry, "
            "no row count and no `table:columns`.\n\n"
            "For the catalog's own open, public-domain piracy and "
            "maritime-crime point layer, see "
            f"[maritime-security/nga-asam]({rel('nga-asam')}) (NGA "
            "Anti-Shipping Activity Messages), built separately. For the "
            "global counterpart to this Asia-focused pointer, see "
            f"[maritime-security/imb-piracy-reports]({rel('imb-piracy-reports')}), "
            "the ICC IMB Piracy Reporting Centre, also link-only. See "
            "[AGENTS.md](AGENTS.md) for what a reader can and cannot do "
            "with this pointer."
        ),
        keywords=["piracy", "armed robbery", "maritime security",
                   "ReCAAP", "Asia", "incident reports"],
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

This collection points to the [ReCAAP Information Sharing Centre](https://www.recaap.org/)
(ReCAAP ISC) and mirrors none of its data. ReCAAP ISC, based in Singapore,
is the intergovernmental body set up under the Regional Cooperation
Agreement on Combating Piracy and Armed Robbery against Ships in Asia. It
publishes weekly, monthly, quarterly,
half-yearly, annual and special [incident reports](https://www.recaap.org/reports),
spanning an archive from 2006 to the present (the most recent report seen
on 2026-12-03 covered 24-30 November 2026), as PDFs, with no API or
structured download.

## Why no data is mirrored

ReCAAP ISC's [terms](https://www.recaap.org/terms) state: "Any rights not
expressly granted herein are reserved." No license grant for bulk reuse or
redistribution of report content was found; the terms instead reserve a
broad license *to* ReCAAP ISC over anything a visitor submits to the site,
not a license *from* it over its own publications. There is no public API
or structured dataset to request.

## What this record contains

Metadata and links only: this record and a link to ReCAAP ISC's own
[reports page](https://www.recaap.org/reports). No GeoParquet, no PMTiles,
no styles, no thumbnail.

## Open alternative in this catalog

[maritime-security/nga-asam]({rel('nga-asam')}) carries NGA Anti-Shipping
Activity Messages, a public-domain point layer of piracy and other maritime
crime incidents, buildable and joinable where this pointer is not.

## Global counterpart

[maritime-security/imb-piracy-reports]({rel('imb-piracy-reports')}) is the
equivalent link-only pointer for the ICC IMB Piracy Reporting Centre's
global reporting, kept as its own entry because it is a distinct producer
with a distinct reporting area.

## Caveats

- Reports are PDFs. Turning them into a time series a machine can join to
  vessel points would need manual digitization and ReCAAP ISC's permission.
- Coverage is Asia only (Bangladesh, India, Indonesia, Malaysia, Myanmar,
  Philippines, Singapore, Sri Lanka, Thailand, Vietnam and other member
  states); do not treat this pointer as a global piracy source.
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md — maritime-security/recaap-incidents

## Overview

This collection carries **no data**. It documents ReCAAP ISC's incident
reports and links to its reports page, because ReCAAP ISC's terms reserve
rights and grant no public license over report content. There is no
GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset. Current incidents are on ReCAAP ISC's
[reports page](https://www.recaap.org/reports), as a PDF for each
reporting period.

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

Reports are PDF text, not a queryable dataset, and cover Asia only. Do not
digitize and redistribute report content without ReCAAP ISC's permission.

## Example queries

None: there is nothing to query. For a working join recipe against an open
piracy/incident point layer, see
[maritime-security/nga-asam/AGENTS.md]({rel('nga-asam')}) once that
collection is built.

## Related collections

- [maritime-security/nga-asam]({rel('nga-asam')}): public-domain NGA
  Anti-Shipping Activity Messages, the catalog's actual joinable piracy and
  maritime-crime point layer.
- [maritime-security/imb-piracy-reports]({rel('imb-piracy-reports')}): the
  global counterpart to this regional pointer, also link-only.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
