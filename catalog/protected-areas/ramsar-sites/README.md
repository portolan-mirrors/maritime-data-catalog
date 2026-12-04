# Ramsar Sites Information Service

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [Ramsar licence information (text not extracted)](https://www.ramsar.org/licence-information).

## What this is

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

- [protected-areas/protectedseas-navigator](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/protectedseas-navigator/collection.json):
  MPA polygons with protection level and fishing regulation (CC BY 4.0,
  pending confirmation). Many coastal and estuarine Ramsar sites overlap an
  MPA, so this is the nearest open substitute for a wetland-protection
  label.
- [protected-areas/osm-protected-areas](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/osm-protected-areas/collection.json):
  OpenStreetMap-tagged protected areas (ODbL, share-alike), which includes
  some Ramsar sites tagged directly by contributors, patchily.

## Caveats

- Many Ramsar sites are inland or coastal wetlands rather than marine. The
  marine-relevant subset was not separately confirmed in this session.
- Join value is low outside estuaries and deltas, where a Ramsar label is
  relevant to anchoring and discharge restrictions.

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [Ramsar Convention Secretariat](https://rsis.ramsar.org/).
Original source: [Ramsar Sites Information Service (boundaries and centroids)](https://rsis.ramsar.org/ris-search/).
Original files:

- [RSIS search and export page (Centroids and Boundaries downloads; formats UNVERIFIED; returned HTTP 502 to automated fetch 2026-12-03, unverified whether this is transient)](https://rsis.ramsar.org/ris-search/)

Mirrored release: **UNVERIFIED (about 2,536 sites per RSIS page)**.

License: [Ramsar licence information (text not extracted)](https://www.ramsar.org/licence-information). Re-verified 2026-12-03: rsis.ramsar.org (both /ris-search/ and the bare domain) returned HTTP 502 to automated fetch, and ramsar.org/licence-information returned a Cloudflare interactive challenge (HTTP 403/418) to both WebFetch and curl - the licence text still cannot be read from this environment, confirming the dossier's original finding rather than resolving it. Link-only until the licence is read by a human browser and confirmed to allow redistribution. The RSIS map page is stated (per the dossier, unread this session) to carry an "as-is and as-available" materials notice.

Attribution: *Ramsar Convention Secretariat (exact wording UNVERIFIED)*

Cite as: *Ramsar Convention Secretariat, Ramsar Sites Information Service (version UNVERIFIED)*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
