#!/usr/bin/env python3
"""maritime-zones/sar-regions: link-only metadata pointer.

No license text was found for this AMSA/IMO ArcGIS view after re-checking on
2026-12-03 (amsa.gov.au blocked automated fetch; no IMO license page found),
so it stays link-only until the terms are confirmed. See
docs/research/other-candidates.md "Search and Rescue Regions (SAR)".
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "sar-regions"


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="Search and Rescue Regions (AMSA/IMO)",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to an [ArcGIS Feature Service](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer) "
            "layer of maritime search and rescue (SAR) regions, each "
            "associated with a Rescue Coordination Centre (RCC). The "
            "service's own layer description reads: \"An SRR is an area of "
            "defined dimensions associated with a Rescue Coordination "
            "Centre (RCC)\", naming RCC New Zealand's region as one of the "
            "largest in the world at about 30 million square kilometres. "
            "The service's copyright field names the Australian Maritime "
            "Safety Authority and the International Maritime Organization "
            "as co-credited producers, but that is an attribution string, "
            "not a license grant: no license text was found on either "
            "organization's site (amsa.gov.au returned HTTP 403 to automated "
            "fetch on 2026-12-03; no IMO GISIS SAR terms page was located), "
            "so this stays link-only until AMSA or IMO confirm terms in "
            "writing. There is no open global alternative for this question "
            "in this registry.\n\n"
            "This view's own reported extent is -180 to 180 longitude, "
            "-89.99 to 3.49 latitude: it holds Southern Hemisphere RCC "
            "regions only, not a complete world partition, so do not treat "
            "it as a global SAR layer even once a license is secured. See "
            "[AGENTS.md](AGENTS.md) for what a reader can and cannot do "
            "with this pointer."
        ),
        keywords=["search and rescue", "SAR region", "AMSA", "IMO",
                   "rescue coordination centre"],
        bbox=[-180.0, -89.99, 180.0, 3.49],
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

A pointer, not a mirror. The [Search and Rescue Regions
view](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer)
is an ArcGIS Feature Service with one relevant layer (id 2, "Search and
Rescue Regions", polygon, 7 features, field `Name`), describing maritime
search and rescue regions, each tied to a national Rescue Coordination
Centre (RCC). Its own description: "An SRR is an area of defined dimensions
associated with a Rescue Coordination Centre (RCC)", citing RCC New
Zealand's region, "one of the largest search and rescue areas in the
world", at about 30 million square kilometres.

## Why no data is mirrored

The service's copyright field reads "Australian Maritime Safety Authority,
International Maritime Organisation" — an attribution string, not a license
grant. Re-checked 2026-12-03: `amsa.gov.au` returned HTTP 403 to automated
fetch, and no IMO page stating terms for this layer was found. Without a
confirmed license this catalog cannot redistribute the polygons, so it
carries no geometry, no row count and no `table:columns`.

## What you get here

Metadata and links only: this record and a link to the FeatureServer
itself, which anyone can query directly (it is a public ArcGIS REST
endpoint; querying it is not the same as this catalog redistributing a
copy). No GeoParquet, no PMTiles, no styles, no thumbnail.

## No open alternative

There is no other search-and-rescue-region layer in this registry. If you
need SAR region membership today, query the FeatureServer directly at your
own risk under AMSA/IMO's unstated terms, or contact AMSA or IMO for
written permission to redistribute.

## Caveats

- The 7-feature layer is **not a global partition**: its reported extent is
  -180 to 180 longitude but only -89.99 to 3.49 latitude, so it covers
  Southern Hemisphere RCC regions (including Antarctic waters) and misses
  the Northern Hemisphere entirely. Do not assume full world coverage.
- This is a "view" layer (`Search_and_Rescue_Regions_view`); whether it is
  an agency-maintained copy or a community mirror of an authoritative IMO
  GISIS SAR dataset is unconfirmed.
"""
    mc.write_readme(CID, body)
    agents = """# AGENTS.md — maritime-zones/sar-regions

## Overview

This collection carries **no data**. It documents an AMSA/IMO ArcGIS
Feature Service of search and rescue (SAR) regions and links to it,
because no license text could be found for the underlying polygons. There
is no GeoParquet, no PMTiles and no join key here.

## Accessing the data

You cannot query this collection with DuckDB or any other tool: there is no
`data` asset in this catalog. The source is a public ArcGIS REST endpoint
you can query yourself:

```
https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer/2/query?where=1=1&outFields=*&f=geojson
```

Querying the producer's own endpoint directly is not the same as this
catalog redistributing a copy; whether *your* reuse of the result is
permitted is between you and AMSA/IMO.

## Schema & field notes

None in this catalog. The source layer carries one attribute field,
`Name`, plus `OBJECTID` and `GlobalID`.

## Data quality & usage notes

The layer's reported extent (-180 to 180 lon, -89.99 to 3.49 lat) shows it
holds only Southern Hemisphere RCC regions: do not treat 7 features as a
complete world partition of SAR regions.

## Example queries

None: this catalog holds no data to query. There is no open alternative
collection for SAR regions in this registry.

## Related collections

None open in this catalog for this question; see HANDOFF.md for the
registry's own note that no substitute exists.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
