#!/usr/bin/env python3
"""protected-areas/ramsar-sites: link-only metadata pointer.

The Ramsar licence page (ramsar.org/licence-information) and the RSIS
download page (rsis.ramsar.org) both remained unreachable from this
environment on re-check 2026-12-03 (Cloudflare challenge / HTTP 502), so the
licence still cannot be confirmed; stays link-only. See
docs/research/other-candidates.md "Ramsar Sites Information Service".
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "ramsar-sites"


def rel(cid: str) -> str:
    return mc.browser_url(f"{mc.coll_path(cid)}/collection.json")


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="Ramsar Sites Information Service",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to the [Ramsar Sites Information Service](https://rsis.ramsar.org/ris-search/) "
            "(RSIS), the Ramsar Convention Secretariat's database of "
            "Wetlands of International Importance, which the RSIS search "
            "page reports as covering 2,536 sites over 253,360,894 hectares. "
            "RSIS offers Centroids, Boundaries and a PDF map per site, plus "
            "a link to a stated [data "
            "licence](https://www.ramsar.org/licence-information). Neither "
            "page could be read on re-check 2026-12-03: `rsis.ramsar.org` "
            "returned HTTP 502 and `ramsar.org/licence-information` returned "
            "an interactive Cloudflare challenge (HTTP 403/418) to automated "
            "fetch, so the licence text still cannot be confirmed from this "
            "environment, and this collection stays link-only until a human "
            "reads the licence page directly.\n\n"
            "For an open substitute that overlaps many coastal and "
            "estuarine Ramsar sites, see "
            f"[protected-areas/protectedseas-navigator]({rel('protectedseas-navigator')}) "
            "(MPA polygons, CC BY 4.0 pending confirmation) and "
            f"[protected-areas/osm-protected-areas]({rel('osm-protected-areas')}) "
            "(OpenStreetMap-tagged protected areas, ODbL, share-alike), "
            "which includes some Ramsar sites tagged directly by "
            "contributors. See [AGENTS.md](AGENTS.md) for what a reader "
            "can and cannot do with this pointer."
        ),
        keywords=["Ramsar", "wetlands", "protected areas",
                   "Wetlands of International Importance"],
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

This collection is a metadata pointer, not a mirror, to the [Ramsar Sites
Information Service](https://rsis.ramsar.org/ris-search/) (RSIS), the
Ramsar Convention Secretariat's database of Wetlands of International
Importance, which reports 2,536 sites covering 253,360,894 hectares as of
the RSIS search page. The map page offers Centroids, Boundaries and a PDF
map per site, and links to a [data
licence](https://www.ramsar.org/licence-information) page.

## Why no data is mirrored

Both the RSIS site and the licence page resisted automated reading on
2026-12-03: `rsis.ramsar.org` (both `/ris-search/` and the bare domain)
returned HTTP 502, and `ramsar.org/licence-information` returned an
interactive Cloudflare "Just a moment..." challenge (HTTP 403 to curl,
HTTP 418 with a different user agent) to every automated fetch attempted
this session. Without a human reading the licence text in a real browser,
this catalog cannot confirm redistribution rights, so it carries no
geometry, no row count and no `table:columns`.

## What this collection includes

Metadata and links only: this record and a link to the RSIS search page.
No GeoParquet, no PMTiles, no styles, no thumbnail.

## Open alternatives in this catalog

- [protected-areas/protectedseas-navigator]({rel('protectedseas-navigator')}):
  MPA polygons with protection level and fishing regulation (CC BY 4.0,
  pending confirmation). Many coastal and estuarine Ramsar sites overlap an
  MPA, so this is the nearest open substitute for a wetland-protection
  label.
- [protected-areas/osm-protected-areas]({rel('osm-protected-areas')}):
  OpenStreetMap-tagged protected areas (ODbL, share-alike), which includes
  some Ramsar sites tagged directly by contributors, patchily.

## Caveats

- Many Ramsar sites are inland or coastal wetlands rather than marine. The
  marine-relevant subset was not separately confirmed in this session.
- Join value is low outside estuaries and deltas, where a Ramsar label is
  relevant to anchoring and discharge restrictions.
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md — protected-areas/ramsar-sites

## Overview

This collection carries **no data**. It documents the Ramsar Sites
Information Service and links to it, because the licence page could not be
read this session (it is Cloudflare-gated against automated fetch) and the
RSIS site itself returned a server error on re-check. There is no
GeoParquet, no PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset. The licence should be read directly in a browser at
[ramsar.org/licence-information](https://www.ramsar.org/licence-information)
before anything is downloaded from
[rsis.ramsar.org](https://rsis.ramsar.org/ris-search/).

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

The licence should not be assumed to permit redistribution: it has not
been read by a human this session. It needs verification before a mirror
is built.

## Example queries

None: there is nothing to query. For a working join recipe against an open
protected-area polygon layer, see
[protected-areas/protectedseas-navigator/AGENTS.md]({rel('protectedseas-navigator')})
once that collection is built.

## Related collections

- [protected-areas/protectedseas-navigator]({rel('protectedseas-navigator')}):
  open MPA polygons that overlap many coastal Ramsar sites.
- [protected-areas/osm-protected-areas]({rel('osm-protected-areas')}):
  OpenStreetMap-tagged protected areas, including some Ramsar sites.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
