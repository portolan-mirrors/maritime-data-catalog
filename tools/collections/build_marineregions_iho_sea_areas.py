#!/usr/bin/env python3
"""maritime-zones/marineregions-iho-sea-areas: link-only metadata pointer.

VLIZ's disclaimer (marineregions.org/disclaimer.php, verified 2026-12-03)
asks that Marine Regions products not be made available for download
elsewhere, and the product's own download form states a CC BY-NC-SA term
(dossier finding, not independently re-confirmed this session: the modal is
JS-gated). No data is mirrored here. See HANDOFF.md open decision 1 and
docs/research/marine-regions.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import marcommon as mc  # noqa: E402

CID = "marineregions-iho-sea-areas"


def rel(cid: str) -> str:
    return mc.browser_url(f"{mc.coll_path(cid)}/collection.json")


def main() -> int:
    mc.write_collection(
        collection_id=CID,
        title="IHO Sea Areas (Marine Regions)",
        description=(
            "**No data is mirrored here.** This collection is a metadata-only "
            "pointer to [IHO Sea Areas, version 3](https://www.marineregions.org/downloads.php) "
            "(2018), published by the [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/) "
            "through [Marine Regions](https://www.marineregions.org/), "
            "digitizing the International Hydrographic Organization's "
            "named seas, gulfs, straits and other named water bodies. The "
            "product's own download form states a CC BY-NC-SA 4.0 term, "
            "differing from the site-wide 'CC BY since v11' statement "
            "(dossier finding; the modal itself is JS-gated and could not "
            "be independently re-read this session). Separately, VLIZ's "
            "[disclaimer](https://www.marineregions.org/disclaimer.php), "
            "verified 2026-12-03, states: \"We kindly request our users not "
            "to make our products available for download elsewhere and to "
            "always refer to marineregions.org for the most up-to-date "
            "products and services.\" This catalog respects that request "
            "and carries no geometry, no row count and no "
            "`table:columns` for this product.\n\n"
            "For open sea naming in this catalog, see "
            f"[maritime-zones/marineregions-eez-iho]({rel('marineregions-eez-iho')}) "
            "(EEZ boundaries intersected with IHO sea names, built "
            "separately in this catalog; see HANDOFF.md for its own "
            "pending non-commercial-propagation check) and "
            f"[maritime-zones/natural-earth-marine-polys]({rel('natural-earth-marine-polys')}) "
            "(Natural Earth's public-domain marine polygons with sea "
            "names). See [AGENTS.md](AGENTS.md) for what a reader can and "
            "cannot do with this pointer."
        ),
        keywords=["IHO Sea Areas", "Marine Regions", "VLIZ", "sea name",
                   "gazetteer"],
        bbox=[-180.0, -90.0, 180.0, 90.0],
        temporal=("2018-01-01T00:00:00Z", None),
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

A pointer, not a mirror. [IHO Sea Areas, version 3](https://www.marineregions.org/downloads.php)
(2018) is published by the [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/)
through [Marine Regions](https://www.marineregions.org/), digitizing the
International Hydrographic Organization's named seas, gulfs, straits and
other named water bodies, the standard reference for "which sea is this
point in".

## Why no data is mirrored

Two separate concerns, from two separate pages:

1. **A non-commercial term on this specific product.** The dossier records
   that the product-level download form states a CC BY-NC-SA 4.0 licence
   for this item, which differs from the Marine Regions site's general "CC
   BY since v11" statement. This session re-checked
   [downloads.php](https://www.marineregions.org/downloads.php) and found
   the "IHO Sea Areas Version 3 (2018)" entry, but the licence text itself
   is shown in a click-through download form or modal that a non-interactive
   fetch cannot trigger, so the exact NC-SA wording could not be
   independently re-confirmed this session; only the dossier's original
   finding stands.
2. **A standing request not to rehost, confirmed independently this
   session.** VLIZ's [disclaimer](https://www.marineregions.org/disclaimer.php),
   re-read 2026-12-03, states: "We kindly request our users not to make our
   products available for download elsewhere and to always refer to
   marineregions.org for the most up-to-date products and services."

Either reason alone is enough to keep this product link-only; together
they are decisive. A non-commercial term would also poison every derived
product that read it, including `derived/maritime-zones-lookup`.

## What is available here

Metadata and links only: this record and a link to the producer's download
page. No GeoParquet, no PMTiles, no styles, no thumbnail.

## Open alternatives in this catalog

- [maritime-zones/marineregions-eez-iho]({rel('marineregions-eez-iho')}):
  EEZ boundaries intersected with IHO sea names, built separately in this
  catalog. Its own license class is still pending a check of whether the
  IHO Sea Areas non-commercial term propagates into the intersect product
  (see [HANDOFF.md](../../../docs/HANDOFF.md) open decision 1); do not
  assume it is open until that check is recorded.
- [maritime-zones/natural-earth-marine-polys]({rel('natural-earth-marine-polys')}):
  Natural Earth's public-domain marine polygons with sea names, a fully
  open substitute for labelling a point's sea, with no licence caveat.

## Caveats

- Do not build `derived/maritime-zones-lookup` or any other derived
  product from a personal download of this product: it is excluded from
  that lookup by design (see
  [derived-collections.md](../../../docs/research/derived-collections.md)
  finding 1).
"""
    mc.write_readme(CID, body)
    agents = f"""# AGENTS.md: maritime-zones/marineregions-iho-sea-areas

## Overview

This collection carries no data. It documents IHO Sea Areas v3 (Marine
Regions / VLIZ) and links to the producer, because the product's own
non-commercial licence term and VLIZ's standing request not to rehost its
products both argue against mirroring it. There is no GeoParquet, no
PMTiles and no join key here.

## Accessing the data

This collection cannot be queried with DuckDB or any other tool: there is
no `data` asset. Download the product directly from
[marineregions.org/downloads.php](https://www.marineregions.org/downloads.php)
and read its licence terms in the download form before using it.

## Schema & field notes

None. `table:columns` is empty in `collection.json`.

## Data quality & usage notes

Do not feed a personal download of this product into any derived
collection in this catalog, especially `derived/maritime-zones-lookup`,
which is designed to exclude it.

## Example queries

None: there is nothing to query. For a working join recipe against an open
sea-name layer, see
[maritime-zones/natural-earth-marine-polys/AGENTS.md]({rel('natural-earth-marine-polys')})
once that collection is built.

## Related collections

- [maritime-zones/marineregions-eez-iho]({rel('marineregions-eez-iho')}):
  EEZ boundaries intersected with IHO sea names (license class pending its
  own check; see HANDOFF.md).
- [maritime-zones/natural-earth-marine-polys]({rel('natural-earth-marine-polys')}):
  fully open (public domain) sea-name polygons.
"""
    (mc.catalog_dir(CID) / "AGENTS.md").write_text(agents)
    mc.log(CID, "wrote link-only metadata pointer (no data assets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
