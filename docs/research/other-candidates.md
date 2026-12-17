# Other candidate sources: maritime zones, protected areas, hazards, environment

Research date: 2026-12-03

Provenance tags: **[A]** attested on producer page (URL). **[R]** researched from another page (URL), usually a search summary or secondary mirror. **UNVERIFIED** not confirmed.

## TL;DR

- Build (tier 2): **NOAA Wrecks and Obstructions** (CC0 per NOAA catalog, `infrastructure`), **Search and Rescue Regions** (AMSA/IMO polygons, `maritime-zones`, license pending), **Ramsar sites** (`protected-areas`, CC BY 4.0), **NSIDC Sea Ice Index v4** (`coast-bathymetry`, citation-only, license class provisional).
- Tier 2 but low priority: **UNESCO World Heritage** (marine subset is small and mostly points or polygons without a marine flag). Build only as a filtered derived set.
- Defer or link only: **PSSA** (no global GIS from IMO; national subsets only), **ISA contract areas** (written permission required), **Overture infrastructure** (theme license not verified; Overture base water is ODbL and duplicates OSM water polygons, so skip it).
- No new group needed except for NSIDC. The environment layer has no obvious theme group; see open questions.

## IMO Particularly Sensitive Sea Areas (PSSA)

- Publisher: International Maritime Organization (IMO).
- Landing: https://www.imo.org/en/ourwork/environment/pages/pssas.aspx [R, search result]. The IMO page direct fetch returned HTTP 500 on 2026-12-03 (UNVERIFIED as a live page).
- Source list: "Worldwide Particularly Sensitive Sea Areas" PDF, https://wwwcdn.imo.org/localresources/en/MediaCentre/Documents/Worldwide%20PSSA%202023.pdf [R; HEAD 200]. Note the 2023 date in the file name; a newer list may exist.
- Format: PDF text only. No official IMO shapefile or GeoJSON was found.
- Geometry: polygon per PSSA, but only in national or per-PSSA publications, not in a global file.
- National subsets seen (license UNVERIFIED for each):
  - Dutch Wadden Sea PSSA boundary zip (ESRI Shapefile, KML, GeoPackage), Dutch Ministry of Defence [R]. The product note says the data are not for navigation and are not updated.
  - Marine Scotland "IMO - MARPOL Special Areas and Particularly Sensitive Sea Areas (PSSA) (1:1M)", Open Government Licence [R, search summary]. Covers UK waters only.
- AIS-join notes: a PSSA label is a regulatory context flag (vessels in a PSSA may face discharge limits). Boundaries from national sources may not match the IMO-adopted area.
- Verdict: **deferred**. Global geometry is not available as open data. Revisit by asking IMO or building a derived set from the PSSA resolutions (out of scope now).
- Proposed collection: none yet. Assessed-source row only.

## Search and Rescue Regions (SAR)

- Publisher: Australian Maritime Safety Authority (AMSA) and International Maritime Organization (IMO), per the service copyright field [A, service metadata].
- Landing: ArcGIS Feature Service, https://services.arcgis.com/UpqbsAzIhYvD0Asu/arcgis/rest/services/Search_and_Rescue_Regions_view/FeatureServer [A, JSON metadata fetched].
- Layer: id 2, "Search and Rescue Regions", geometry polygon, 7 features (count query) [A]. Field: `Name` (string), plus OBJECTID and GlobalID [A]. Max record count 1000 [A].
- Download: ArcGIS `query` with `f=geojson` or `f=shapefile`; the service advertises export formats csv, shapefile, geoPackage, geojson, kml [A, service JSON].
- Service copyright field: "Australian Maritime Safety Authority, International Maritime Organisation" [A]. The copyright text is an attribution field, not a license.
- License: **UNVERIFIED**. No license text found on AMSA or IMO pages. Treated as `link-only` in the registry until confirmed.
- Version: "Search_and_Rescue_Regions_view" view layer. Underlying source date UNVERIFIED. The service's `editingInfo.lastEditDate` was not extracted.
- AIS-join notes: label a point with its SAR region name (e.g. "New Zealand"). Use to route distress reports, not for legal jurisdiction. Polygons are coarse and may overlap at region borders; confirm overlap before assuming a single region.
- Open questions: AMSA or IMO terms; whether the view is a community or agency-maintained copy; authoritative source (IMO GISIS SAR module is login-gated, UNVERIFIED).
- Proposed collection: `maritime-zones/sar-regions`, tier 2.

## ISA contract areas (DeepData)

- Publisher: International Seabed Authority (ISA).
- Landing: https://www.isa.org.jm/deepdata-database/maps/ [A, HTTP 200].
- License text on the page [A]: reproduction of material "except as provided for in the Terms and Conditions ... without permission in writing from ISA." News material can be used with credit. Contract-area map data are not explicitly licensed; the default is written permission.
- Format: web map (ArcGIS-style viewer); no open download for polygons was found on the page (UNVERIFIED).
- Geometry: polygon (exploration contract areas, reserved areas, Clarion-Clipperton Zone).
- AIS-join notes: label points in a deep-sea mining contract area. Low vessel-traffic value; mostly relevant to infrastructure risk. Boundaries change with new contracts.
- Verdict: **link-only** (`license_class` link-only). Permission needed to redistribute.
- Proposed collection: `maritime-zones/isa-contract-areas`, tier 3, link-only.

## NOAA Wrecks and Obstructions (Office of Coast Survey)

- Publisher: NOAA Office of Coast Survey.
- Landing: https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html [A, HTTP 200]. Catalog: https://data.noaa.gov/dataset/dataset/office-of-coast-survey-wrecks-and-obstructions-database1 [R]. InPort item: https://www.fisheries.noaa.gov/inport/item/70439 [R].
- Downloads (per search summary, not read directly) [R]: KML/KMZ, Shapefile, Excel, plus Esri REST and WMS services.
- Format: Shapefile (preferred for the join). Geometry: point.
- Version: the database is updated periodically; release date UNVERIFIED.
- License: **CC0 1.0** per the NOAA data catalog license field `https://creativecommons.org/publicdomain/zero/1.0/` [R, catalog.data.gov search summary]. Conflict: Data Basin mirrors show CC BY 3.0 [R]. Treat NOAA's catalog as authoritative and confirm on the NOAA page before release. The data are US federal work (public domain in the US); ownership of wrecks is governed by separate state and federal law, which this license does not resolve (per search summary [R]).
- Attribution: "NOAA Office of Coast Survey" (recommended, not required under CC0).
- AIS-join notes:
  - Label: point within a set distance of a charted wreck or obstruction (hazard flag).
  - The database is not comprehensive; its coverage is US waters only.
  - AWOIS, the older service, is retired. Use the current database and the ENC Direct service.
  - Point geometry: use a buffer (e.g. 200 m) for the join.
- Proposed collection: `infrastructure/noaa-wrecks-obstructions`, tier 2, `license_class` open.

## Overture Maps (water, infrastructure)

- Publisher: Overture Maps Foundation.
- Attribution page: https://docs.overturemaps.org/attribution/ [A, HTTP 200]. Lists per-theme licenses.
- Base theme (includes water): "License for theme: ODbL © OpenStreetMap contributors. Available under the Open Database License." [A]. Base theme water is derived from OSM and duplicates `coast-bathymetry/osm-water-polygons`. **Skip.**
- Infrastructure theme: the license section was not located in the attribution page extract (UNVERIFIED). The page's per-theme licenses for Buildings, Divisions and Transportation are ODbL [A]. Do not assume Infrastructure is permissive.
- Overture release: current v2.0.0 docs [A]; release date UNVERIFIED.
- Geometry: GeoParquet (point and polygon), distributed on S3 (UNVERIFIED URL in this session).
- AIS-join notes (infrastructure theme): points for utility and infrastructure features; mainly land-based (power, water, tower) and low maritime value. Offshore-specific features are not confirmed in the theme.
- Verdict: **deferred**. Water is redundant with OSM. Infrastructure needs a license check and a feature inventory showing offshore items.
- Proposed collection: none yet (assessed-source row only).

## NSIDC Sea Ice Index, Version 4

- Publisher: National Snow and Ice Data Center (NSIDC), NOAA-funded.
- Landing: https://nsidc.org/data/g02135/versions/4 [A, HTTP 200].
- Download root: https://noaadata.apps.nsidc.org/NOAA/G02135/ [A, HTTP 200]. Sample monthly north extent CSV URL `https://noaadata.apps.nsidc.org/NOAA/G02135/north/monthly/data/N_01_extent_v4.0.csv` returned HTTP 200 on HEAD [A, HEAD only; file name pattern unverified against the directory listing].
- Formats: PNG, GeoTIFF, CSV, Shapefile [A, NSIDC overview page per fetch]. Data values in GeoTIFF and ASCII [A].
- Geometry: raster (gridded sea-ice concentration) and tabular (monthly and daily extent by region). Vector shapefile is for the extent contours.
- Version: Version 4, DOI 10.7265/a98x-0f50 [R, search summary]. Data from 1 Jan 2025 onward come from JAXA GCOM-W1 AMSR2 [R].
- Level of service: **the data set has been downgraded to a "Basic" Level of Service** [A, NSIDC page banner]. Service may be reduced; keep the source link.
- License: no formal license statement. NSIDC states: "As a condition of using these data, you must cite the use of this data set" [A, NSIDC v4 page]. Citation policy at https://nsidc.org/about/data-use-and-copyright [A; fetched]. The use page does not name a license; the terms are citation-based. Mark as `open` provisionally with this note. Confirm with NSIDC if redistribution is planned.
- Citation (per NSIDC citation format [R, search summary]): Fetterer, F., Knowles, K., Meier, W. N., Savoie, M., Windnagel, A. K. & Stafford, T. (2025). Sea Ice Index (G02135, Version 4). [Data Set]. Boulder, Colorado USA: National Snow and Ice Data Center. https://doi.org/10.7265/a98x-0f50.
- AIS-join notes:
  - Label: sea-ice presence or concentration at point and date. Use as a navigation risk context flag in polar waters (Arctic and Antarctic).
  - Use monthly for trend; daily for event matching.
  - Gridded data are polar stereographic (EPSG:3411 north, 3412 south [R; UNVERIFIED for this release]). Reproject before join.
- Proposed collection: `coast-bathymetry/nsidc-sea-ice-index`, tier 2. The group is a fit of last resort: sea ice is a physical environment layer, not a coast or bathymetry layer. See open questions.

## UNESCO World Heritage (marine subset)

- Publisher: UNESCO World Heritage Centre. DataHub: https://data.unesco.org/ [A, HTTP 200]. Dataset: https://data.unesco.org/explore/dataset/whc001/export/ [R].
- License: "CC BY-SA 4.0" for the DataHub World Heritage List, per the DataHub download prompt [R, search summary; not read on the page]. Treat as `share-alike` and confirm the exact wording on the dataset page. The syndication terms page https://whc.unesco.org/en/syndication returned HTTP 200 [A, HEAD]; its text not extracted.
- Formats: CSV (semicolon or comma), GeoJSON, Shapefile (export capped at 50,000 records) [R, search summary].
- Geometry: mixed. Many properties are points; some are polygons.
- Marine subset: there is no UNESCO marine-only layer. Natural and mixed sites with coastal or marine values must be selected by tag or by hand. Glo-CoH (Scientific Data, 2026, https://www.nature.com/articles/s41597-026-07758-3 [R]) gives coastal World Heritage polygons under 20 m AMSL; its license was not verified.
- AIS-join notes: label a point inside a marine World Heritage property. Low vessel-traffic relevance except for reef and sanctuary restrictions.
- Proposed collection: `protected-areas/unesco-marine-world-heritage` (derived filter of whc001), tier 3, `license_class` share-alike, `built` false. Confirm marine-tag selection before building.

## Ramsar Sites Information Service

- Publisher: Ramsar Convention Secretariat.
- Landing: https://rsis.ramsar.org/ris-search/ [A, HTTP 200]. The map page offers "Download: Centroids | Boundaries | PDF map | Data licence" [A].
- Licence page: https://www.ramsar.org/licence-information [R, linked from RSIS]. The maintainer confirmed with the Ramsar Secretariat (itadmin@ramsar.org) that the site data is CC BY 4.0. RIS photos are CC BY NC and are not mirrored.
- Format: the RSIS WFS (`https://rsis.ramsar.org/geoserver/wfs`) serves boundaries and centroids as GeoJSON.
- Geometry: polygon (boundaries) and point (centroids). About 2,536 sites [A, RSIS page: "Search found 2536 Ramsar Sites covering 253,360,894 ha"]. Many are inland or coastal wetlands; the marine subset is UNVERIFIED.
- AIS-join notes: label a point inside a Ramsar site. Relevant to near-shore operations and wetland restrictions; low vessel-traffic value except in estuaries and deltas.
- Proposed collection: `protected-areas/ramsar-sites`, tier 2, `license_class` open (CC BY 4.0).

## Summary table

| Source | Proposed collection | Group | Tier | license_class | Status |
|---|---|---|---|---|---|
| NOAA Wrecks and Obstructions | infrastructure/noaa-wrecks-obstructions | infrastructure | 2 | open (CC0 per catalog [R]) | build |
| Search and Rescue Regions | maritime-zones/sar-regions | maritime-zones | 2 | link-only (license UNVERIFIED) | build when license read |
| NSIDC Sea Ice Index v4 | coast-bathymetry/nsidc-sea-ice-index | coast-bathymetry | 2 | open (citation-only; provisional) | build |
| Ramsar sites | protected-areas/ramsar-sites | protected-areas | 2 | open (CC BY 4.0) | built |
| UNESCO marine WH | protected-areas/unesco-marine-world-heritage | protected-areas | 3 | share-alike (CC BY-SA 4.0 per [R]) | build as filter |
| ISA contract areas | maritime-zones/isa-contract-areas | maritime-zones | 3 | link-only | link only |
| PSSA | none yet | maritime-zones | 3 | link-only | deferred |
| Overture infrastructure | none yet | infrastructure | 3 | UNVERIFIED | deferred |
| Overture base water | (skipped) | (OSM duplicate) | - | share-alike (ODbL) | skip |

## Open questions

- Which group holds NSIDC sea ice? No environment group exists in the theme list. Proposed: `coast-bathymetry`. Confirm or add an `environment` theme.
- SAR regions: obtain AMSA or IMO license text. Until then the registry marks it link-only.
- Ramsar licence resolved: CC BY 4.0 for site data. RIS photos are CC BY NC and stay out of the mirror.
- PSSA: ask whether IMO will publish GIS, or whether the national subsets (Dutch Wadden, UK) are enough for a derived global set.
- Not researched (outside this brief): ICES statistical areas, EMODnet bathymetry. Both appear in the notes and need an owner.
