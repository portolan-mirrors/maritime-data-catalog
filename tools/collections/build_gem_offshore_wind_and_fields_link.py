#!/usr/bin/env python3
"""infrastructure/gem-offshore-wind-and-fields-link: link-only cross-catalog pointer.

Not a mirroring-restriction case: Global Energy Monitor's trackers are
already built and published, under CC BY 4.0, by the sibling
global-energy-monitor-catalog. The data belongs there, not duplicated here;
this collection only links to it. See
docs/research/traffic-infrastructure.md "Global Energy Monitor trackers
(cross-catalog)".
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "gem-offshore-wind-and-fields-link"


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="Global Energy Monitor offshore wind and oil/gas fields (see sibling catalog)",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer, not a restriction case: "
            "[Global Energy Monitor](https://globalenergymonitor.org/)'s "
            "trackers are already built, converted and published under CC "
            "BY 4.0 by the sibling "
            "[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog), "
            "maintained by the same team. Copying that data into this "
            "catalog would duplicate it for no benefit, so this entry links "
            "to it instead.\n\n"
            "[renewables-and-other-power/wind](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind) "
            "carries the Global Wind Power Tracker, February 2026 release: "
            "33,248 phases at 27,010 project locations in 165 countries and "
            "areas, with an installation_type column that classes offshore "
            "projects, confirmed live 2026-12-03. "
            "[oil-and-gas/oil-gas-extraction](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction) "
            "carries the Global Oil and Gas Extraction Tracker, March 2026 "
            "release: 7,673 fields in 95 countries and areas (6,481 "
            "operating, 455 discovered, 240 mothballed) plus 972 mapped "
            "field outlines, with an onshore/offshore style, also confirmed "
            "live 2026-12-03. Join vessel points against those collections "
            "directly for offshore wind and oil/gas infrastructure; do not "
            "wait for a copy here. See [AGENTS.md](AGENTS.md) for the exact "
            "cross-catalog recipe."
        ),
        keywords=["offshore wind", "oil and gas", "Global Energy Monitor",
                   "cross-catalog", "infrastructure"],
        bbox=[-180.0, -90.0, 180.0, 90.0],
        temporal=("2026-02-01T00:00:00Z", None),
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

A cross-catalog pointer, not a restriction case. [Global Energy
Monitor](https://globalenergymonitor.org/) (GEM) publishes global trackers
of power infrastructure and fossil-fuel extraction. The same maintainer
already mirrors them, under CC BY 4.0, in
the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog)
on Source Cooperative. Rebuilding or copying that work here would
duplicate it for no reader benefit, so this collection only links to it.

## What this record contains

Metadata and links only: this record and links to the two sibling
collections that actually carry offshore wind and oil/gas field data. No
GeoParquet, no PMTiles, no styles, no thumbnail of its own.

## Where the actual data lives

- [renewables-and-other-power/wind](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind):
  Global Wind Power Tracker, February 2026 release. 33,248 phases at
  27,010 project locations in 165 countries and areas, GeoParquet and
  PMTiles, CC BY 4.0. Confirmed live 2026-12-03. Its installation-type
  column distinguishes offshore from onshore projects; filter on that to
  isolate the maritime-relevant rows.
- [oil-and-gas/oil-gas-extraction](https://source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction):
  Global Oil and Gas Extraction Tracker, March 2026 release. 7,673 fields
  in 95 countries and areas (6,481 operating, 455 discovered, 240
  mothballed), plus 972 mapped field outlines; an onshore-offshore style
  ships with the collection. Confirmed live 2026-12-03.

## Caveats

- This entry's `extent.temporal` start (February 2026) reflects the wind
  tracker's release; the oil/gas tracker's March 2026 release is the more
  recent of the two. Both trackers update periodically; check the sibling
  catalog's own `updated` field before relying on a specific count.
- Do not copy GEM data into `staging/publish/` or `catalog/` in *this*
  repository: it belongs in, and is already served from, the sibling
  catalog.
"""
    mc.write_readme(CID, body)
    agents = """# AGENTS.md: infrastructure/gem-offshore-wind-and-fields-link

## Overview

This collection carries **no data** of its own. It points to two
collections already built and published in the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog):
`renewables-and-other-power/wind` and `oil-and-gas/oil-gas-extraction`,
both CC BY 4.0. There is no GeoParquet, no PMTiles and no join key in this
collection itself.

## Accessing the data

Query the sibling catalog's published GeoParquet directly over HTTP, the
same way you would query any collection in this catalog:

```sql
-- Offshore wind phases (adjust the installation-type filter to the
-- sibling catalog's actual column values; confirm them with a GROUP BY
-- before relying on this filter).
SELECT *
FROM read_parquet(
  'https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.parquet'
)
WHERE installation_type ILIKE '%offshore%';
```

```sql
-- Oil and gas fields, with their mapped outlines where available.
SELECT *
FROM read_parquet(
  'https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction.parquet'
);
```

Both file paths follow this catalog's own `PUBLIC_BASE` convention, applied
to the sibling catalog's bucket. Confirm the exact asset file names on the
sibling catalog's own collection pages before running these in production;
they have not been verified against a downloaded file from this builder.

## Schema & field notes

None in this collection. See the sibling catalog's own `AGENTS.md` for each
collection's column meanings once you are joining against it directly.

## Data quality & usage notes

Treat this as a standing cross-reference, not a snapshot: the sibling
catalog's row counts and release dates will move ahead of the numbers
quoted in this collection's README as GEM publishes new tracker releases.

## Example queries

See "Accessing the data" above; both queries run against the sibling
catalog's own published files, not against anything in this repository.

## Related collections

- `renewables-and-other-power/wind` and `oil-and-gas/oil-gas-extraction` in
  [global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog):
  the actual data.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only cross-catalog pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
