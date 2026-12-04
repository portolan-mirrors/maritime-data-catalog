# World Database on Protected Areas (WDPA) — marine subset

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/wdpa-marine/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [UNEP-WCMC and IUCN Protected Planet terms](https://www.protectedplanet.net/en/legal).

## What this is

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

[protected-areas/protectedseas-navigator](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/protectedseas-navigator/collection.json)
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

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [UNEP-WCMC and IUCN](https://www.protectedplanet.net/).
Original source: [World Database on Protected Areas (marine subset)](https://www.protectedplanet.net/en/legal).
Original files:

- [Protected Planet WDPA thematic area page (confirmed live 2026-12-03; update cadence not stated on the page)](https://www.protectedplanet.net/en/thematic-areas/wdpa)
- [Terms of use](https://www.protectedplanet.net/en/legal)

Mirrored release: **monthly (UNVERIFIED)**.

License: [UNEP-WCMC and IUCN Protected Planet terms](https://www.protectedplanet.net/en/legal). Verified 2026-12-03 on https://www.protectedplanet.net/en/legal: "You may not redistribute the WDPCA and GD-PAME Data contained in the WDPCA and GD-PAME in whole or in part by any means"; "The WDPCA and GD-PAME Materials may not be sub-licensed in whole or in part including within Derivative Works without the prior written permission of UNEP-WCMC"; commercial use of the Materials or any work derived from or based upon them also needs UNEP-WCMC's prior written permission. Metadata-only collection; no data assets.

Attribution: *UNEP-WCMC and IUCN (year), Protected Planet: The World Database on Protected Areas (WDPA). Available at: www.protectedplanet.net*

Cite as: *UNEP-WCMC and IUCN (year), Protected Planet: [component database]. Available at: www.protectedplanet.net*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
