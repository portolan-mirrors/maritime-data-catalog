# IHO Sea Areas (Marine Regions)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-iho-sea-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/).

## What this is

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

- [maritime-zones/marineregions-eez-iho](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-iho/collection.json):
  EEZ boundaries intersected with IHO sea names, built separately in this
  catalog. Its own license class is still pending a check of whether the
  IHO Sea Areas non-commercial term propagates into the intersect product
  (see [HANDOFF.md](../../../docs/HANDOFF.md) open decision 1); do not
  assume it is open until that check is recorded.
- [maritime-zones/natural-earth-marine-polys](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/collection.json):
  Natural Earth's public-domain marine polygons with sea names, a fully
  open substitute for labelling a point's sea, with no licence caveat.

## Caveats

- Do not build `derived/maritime-zones-lookup` or any other derived
  product from a personal download of this product: it is excluded from
  that lookup by design (see
  [derived-collections.md](../../../docs/research/derived-collections.md)
  finding 1).

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [IHO Sea Areas v3](https://www.marineregions.org/downloads.php).
Original files:

- [IHO Sea Areas v3 (producer download page; form-gated, not mirrored here)](https://www.marineregions.org/download_file.php?name=World_Seas_IHO_v3.zip)

Mirrored release: **v3 (2018)**.

License: [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/). Product-level download form states NC-SA, which differs from the site-wide 'CC-BY since v11' statement. Re-checked 2026-12-03: https://www.marineregions.org/downloads.php lists "IHO Sea Areas Version 3 (2018), Sea Areas Shapefile (102 MB)" but the static page carries no inline license text next to that entry - the NC-SA statement is shown in a click-through download form/modal that a non-interactive fetch cannot trigger, so this session could not independently re-confirm the exact NC-SA wording, only the dossier's original finding. What was independently reconfirmed 2026-12-03 on https://www.marineregions.org/disclaimer.php: "We kindly request our users not to make our products available for download elsewhere and to always refer to marineregions.org for the most up-to-date products and services." DEMOTED TO link-only 2026-12-03 (docs/research/gap-analysis.md section 4): the NonCommercial term would poison every derived product that read it, and the sea-naming role is already delivered openly by marineregions-eez-iho and natural-earth-marine-polys. This collection carries metadata and a source link only; never download its data into staging/publish/.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2018). IHO Sea Areas, version 3. https://doi.org/10.14284/323*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
