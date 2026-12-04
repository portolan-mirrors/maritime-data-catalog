#!/usr/bin/env python3
"""protected-areas/wdpa-marine: link-only metadata pointer.

UNEP-WCMC and IUCN's terms (https://www.protectedplanet.net/en/legal, verified
2026-12-03) forbid redistributing WDPA/WDOECM data by any means, including web
downloads, so no data is mirrored here: metadata, source links and a related
link to the catalog's open MPA alternative only. See AGENTS.md
"Licenses: prominent, not structural" and docs/research/protected-areas.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "wdpa-marine"


def rel(cid: str) -> str:
    return mc.browser_url(f"{mc.coll_path(cid)}/collection.json")


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="World Database on Protected Areas (WDPA) — marine subset",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to the marine subset of the World Database on Protected "
            "Areas (WDPA) and the World Database on Other Effective Area-based "
            "Conservation Measures (WDOECM), maintained by UNEP-WCMC and IUCN "
            "and served through [Protected Planet](https://www.protectedplanet.net/). "
            "Protected Planet's [terms of use](https://www.protectedplanet.net/en/legal) "
            "state: \"You may not redistribute the WDPCA and GD-PAME Data "
            "contained in the WDPCA and GD-PAME in whole or in part by any "
            "means\", and that commercial use or sub-licensing of the data, "
            "\"including within Derivative Works\", needs UNEP-WCMC's prior "
            "written permission. A derived join flag (for example, 'this "
            "vessel point is inside an MPA') would itself be a Derivative Work, "
            "so this catalog carries no WDPA geometry, no row count and no "
            "`table:columns`: only this record, its license links, and links "
            "out to the producer and to an open alternative.\n\n"
            "Access to the actual WDPA/WDOECM polygons is through the "
            "[WDPA thematic area page](https://www.protectedplanet.net/en/thematic-areas/wdpa) "
            "on Protected Planet, under UNEP-WCMC's terms. "
            "For a redistributable substitute already built in this catalog, "
            f"see [protected-areas/protectedseas-navigator]({rel('protectedseas-navigator')}), "
            "an MPA polygon layer with protection-level and fishing-regulation "
            "attributes under CC BY 4.0 (confirmation pending; see HANDOFF.md). "
            "[MPAtlas](https://www.marine-conservation.org/mpatlas/) (Marine "
            "Conservation Institute) is a second global MPA database with "
            "protection-level assessments WDPA does not carry, but its terms "
            "are equally non-commercial and no-redistribution "
            "(https://www.marine-conservation.org/data-use/), so it is named "
            "here rather than built as its own collection. "
            "See [AGENTS.md](AGENTS.md) for what a reader can and cannot do "
            "with this pointer."
        ),
        keywords=["protected areas", "marine protected area", "MPA", "WDPA",
                   "WDOECM", "UNEP-WCMC", "IUCN"],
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

This collection is a metadata pointer, not a mirror, to the World Database
on Protected Areas (WDPA) and the World Database on Other Effective
Area-based Conservation Measures (WDOECM), published by [Protected
Planet](https://www.protectedplanet.net/) (UNEP-WCMC and IUCN) as the
global reference for marine protected area boundaries. Protected Planet's
[terms of use](https://www.protectedplanet.net/en/legal) forbid
redistribution "by any means including (but not limited to) electronic
formats such as web downloads," bar sub-licensing ("including within
Derivative Works"), and require UNEP-WCMC's prior written permission for
commercial use. A join flag built from WDPA geometry would itself be a
Derivative Work, so nothing derived from WDPA is published here either.

## What this collection includes

Metadata and links only: this record, the attribution UNEP-WCMC and IUCN
ask for, and pointers to the producer's own pages. No GeoParquet, no
PMTiles, no styles, no thumbnail.

## Where to get the actual data

Access is granted through the [WDPA thematic area
page](https://www.protectedplanet.net/en/thematic-areas/wdpa) under
Protected Planet's own terms. [IBAT](https://www.ibat-alliance.org/) is the
producer's named route for commercial users.

## Open alternative in this catalog

[protected-areas/protectedseas-navigator]({rel('protectedseas-navigator')})
carries MPA polygons with protection level and fishing-regulation attributes
under CC BY 4.0, pending written confirmation (see
[HANDOFF.md](../../../docs/HANDOFF.md) open decisions). Vessel points can
be joined to it directly; it is buildable and redistributable where WDPA is
not.

## A second non-redistributable pointer

[MPAtlas](https://www.marine-conservation.org/mpatlas/) (Marine Conservation
Institute) adds protection-level assessments WDPA does not carry, but its
[terms](https://www.marine-conservation.org/data-use/) are equally
non-commercial and bar redistribution "including... web downloads, through
web services, through interactive web maps". It is named here as a
`related` link rather than built as its own collection in this catalog.

## Caveats

- Release cadence is stated as "updated regularly" on Protected Planet's own
  pages; this session could not confirm an exact cadence (the WDPA thematic
  page carries no update-frequency statement as of 2026-12-03).
- Even a "within an MPA" boolean derived from WDPA would require UNEP-WCMC
  permission under the Derivative Works clause above, and building one from
  a WDPA download without that permission would violate the terms.
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md — protected-areas/wdpa-marine

## Overview

This collection carries **no data**. It documents the World Database on
Protected Areas (WDPA) marine subset and links to the producer, because
[Protected Planet's terms](https://www.protectedplanet.net/en/legal) forbid
redistribution. There is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset. WDPA data must be requested directly from [Protected
Planet](https://www.protectedplanet.net/en/thematic-areas/wdpa) under
UNEP-WCMC's own terms.

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

A derived "inside an MPA" flag built from a WDPA download is a Derivative
Work under UNEP-WCMC's terms and needs their written permission. Publishing
one from a personal WDPA download would violate those terms.

## Example queries

None: there is nothing to query. For a working join recipe against an open
MPA layer, see
[protected-areas/protectedseas-navigator/AGENTS.md]({rel('protectedseas-navigator')})
once that collection is built.

## Related collections

- [protected-areas/protectedseas-navigator]({rel('protectedseas-navigator')}):
  open (CC BY 4.0, pending confirmation) MPA polygons with protection level
  and fishing regulation, the catalog's joinable MPA layer.
- [MPAtlas](https://www.marine-conservation.org/mpatlas/): a second
  non-commercial, non-redistributable MPA database, named for its
  protection-level assessments.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
