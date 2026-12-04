# Search and Rescue Regions (AMSA/IMO)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/sar-regions/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

**No data is mirrored here.** The producer's terms forbid redistribution, so this collection holds the metadata and links to the producer's own download page. License: [No published license; ArcGIS service copyright field only (UNVERIFIED)](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer/2?f=json).

## What this is

This record points to the source service rather than mirroring its data.
The [Search and Rescue Regions
view](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer)
is an ArcGIS Feature Service with one relevant layer (id 2, "Search and
Rescue Regions", polygon, 7 features, field `Name`), describing maritime
search and rescue regions, each tied to a national Rescue Coordination
Centre (RCC). Its own description reads: "An SRR is an area of defined
dimensions associated with a Rescue Coordination Centre (RCC)", and cites
RCC New Zealand's region, "one of the largest search and rescue areas in
the world", at about 30 million square kilometres.

## Why no data is mirrored

The service's copyright field reads "Australian Maritime Safety Authority,
International Maritime Organisation." This is attribution text; it does
not grant a license. Re-checked 2026-12-03: `amsa.gov.au` returned HTTP 403
to automated fetch, and no IMO page stating terms for this layer was found.
Without a confirmed license this catalog cannot redistribute the polygons,
so it carries no geometry, no row count and no `table:columns`.

## What this collection holds

This record holds metadata and a link to the FeatureServer itself. The
endpoint is a public ArcGIS REST service that can be queried directly;
querying it is not the same as this catalog redistributing a copy. The
collection has no GeoParquet asset, no PMTiles, no styles and no
thumbnail.

## No open alternative

No other search-and-rescue-region layer exists in this registry. A reader
who needs SAR region membership today can query the FeatureServer
directly, at their own risk under AMSA and IMO's unstated terms, or
contact AMSA or IMO for written permission to redistribute.

## Caveats

- The 7-feature layer is **not a global partition**: its reported extent is
  -180 to 180 longitude but only -89.99 to 3.49 latitude, so it covers
  Southern Hemisphere RCC regions (including Antarctic waters) and misses
  the Northern Hemisphere entirely. The layer does not provide full world
  coverage.
- This is a "view" layer (`Search_and_Rescue_Regions_view`); whether it is
  an agency-maintained copy or a community mirror of an authoritative IMO
  GISIS SAR dataset is unconfirmed.

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Source and license

Producer: [Australian Maritime Safety Authority](https://www.amsa.gov.au/), [International Maritime Organization](https://www.imo.org/).
Original source: [Search and Rescue Regions (ArcGIS view)](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer).
Original files:

- [ArcGIS FeatureServer layer 2, polygon, 7 features, field Name](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer/2)

Mirrored release: **UNVERIFIED**.

License: [No published license; ArcGIS service copyright field only (UNVERIFIED)](https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer/2?f=json). Verified 2026-12-03: service copyright field (layer 2 JSON) reads "Australian Maritime Safety Authority, International Maritime Organisation" (an attribution string, not a license grant). amsa.gov.au and the IMO site returned HTTP 403 to automated fetch this session, so no license page could be read; still link-only until AMSA or IMO confirm terms in writing. Layer 2 ('Search and Rescue Regions') description: 'An SRR is an area of defined dimensions associated with a Rescue Coordination Centre (RCC)', and gives RCC New Zealand as an example covering 'one of the largest search and rescue areas in the world' at about 30 million square kilometres. The 7-feature layer's own reported extent is -180 to 180 longitude, -89.99 to 3.49 latitude: this view holds the Southern Hemisphere RCC regions (including Antarctic waters), not a full world partition - do not assume it is the complete global SAR region set.

Attribution: *Australian Maritime Safety Authority, International Maritime Organisation*

Cite as: *AMSA and IMO, Search and Rescue Regions (ArcGIS view; version UNVERIFIED)*

No changes: no data is mirrored. This record documents the producer's own metadata and links; nothing here is converted, reprojected or renamed.
The producer does not endorse this mirror.
