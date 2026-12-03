# Research: maritime security (piracy incidents, risk areas)

Research date: 2026-12-03

Tags: **[A]** attested on producer page, **[R]** researched from another page, **UNVERIFIED**.

## TL;DR
- Group for all: `maritime-security` (theme grouping); `license_class` per collection in the registry.
- **NGA ASAM**: official source is a US Gov work (public domain), but msi.nga.mil did not resolve from the research environment (DNS failure; WebFetch ENOTFOUND), so nothing was tested first-hand. Secondary sources say the API endpoint `/api/publications/asam` is retired (404) and ASAM is a frozen historical archive, still available as a shapefile zip via `/api/media`. Build `nga-asam` from the shapefile at build time from a machine that can reach msi.nga.mil. Fallback: hrbrmstr/asam `subregions.geojson`. Tier 1 if the zip is reachable, else 2.
- **JWC Listed Areas**: boundaries are published as coordinates in circular text (JWLA-033, read in full). Build a hand-digitized derived collection `jwc-listed-areas-digitized` (tier 2). Facts and boundaries are not copyrightable creations by themselves, but the circular is LMA/IUA material; keep a notice and link the PDF. Needs a legal check.
- **UKMTO VRA / MSCHOA HRA**: HRA is defined only on UKHO chart Q6099 (BMP5), not coordinates. The VRA is described as "Suez to the north, 10 S and 78 E" in secondary text. Defer; build only a rough VRA box labelled approximate if wanted (tier 3).
- **MDAT-GoG VRA**: five coordinates published in a Marshall Islands guideline, rounded to whole degrees. Digitize as an approximate polygon (tier 2/3), derived, with the caveat.
- **IMB PRC**: link-only. **ReCAAP ISC**: no API or dataset; site terms reserve rights; link-only (or ask permission). Skip IMO GISIS (login).

## NGA ASAM (Anti-Shipping Activity Messages)
- Publisher: US National Geospatial-Intelligence Agency (NGA). Landing: https://msi.nga.mil/Piracy. Not reachable in this environment: `curl` "Could not resolve host", WebFetch "ENOTFOUND msi.nga.mil" **UNVERIFIED**; earlier notes also record unreachability.
- Old API: `https://msi.nga.mil/api/publications/asam?output=json|csv` (params include minOccurDate, subreg, navArea). Per Firecrawl Alexandria provider page **[R]** (https://www.firecrawl.dev/alexandria/msi-nga-mil): the endpoint is retired and expected to return 404; ASAM is "frozen", flagged historical; data come from a shapefile whose publication id is the `/api/media` `lastModified`. The page gives neither the URL, record count nor date range **UNVERIFIED**.
- Shapefile: `ASAM_shp.zip` containing `asam_data_download/ASAM_events.shp` per a QGIS tutorial **[R]** (https://www.qgistutorials.com/en/docs/3/animating_time_series.html); URL unknown. An NGA notice says reports can be downloaded as shapefile and/or file geodatabase zips **[R]** (search snippet).
- Archives: Wayback availability API returned no snapshot for the JSON endpoint; the CDX query timed out. Third-party copies: Kaggle "Anti-shipping Activity Messages (ASAM)" https://www.kaggle.com/datasets/mirfanazam/anti-shipping-activity (page fetch returned only a title; license, date range unknown **UNVERIFIED**); ArcGIS Hub item "Anti-Shipping Activity Messages (National Geospatial-Intelligence Agency)" (SDGs Today; metadata not retrievable). hrbrmstr/asam (https://github.com/hrbrmstr/asam, last push 2019-11-04, README says MIT badge, GitHub license "Other") **[A]** holds `subregions.geojson` (ASAM subregion polygons, id "11" etc.) and the schema: reference, date, latitude, longitude, navArea, subreg, hostility, victim, description; about 7,843 rows in its 2019 example.
- License: US Gov work, public domain (secondary; not confirmed on page). Suggested notice from NOAA/MarineCadastre-style practice: "Source: NGA Anti-Shipping Activity Messages, public domain (US Government work)." Descriptions can name crew or vessels; keep as published or drop `description` (open question).
- AIS-join: points; label = incident within X nm / Y days of a vessel point, plus ASAM subregion polygon membership (global subregions, small count, no subdividing). Date range probably ends before 2026 if frozen; document the last date after download.
- Collections: `nga-asam` (point, tier 1, public domain), `nga-asam-subregions` (polygon, tier 2; source hrbrmstr geojson or NGA, confirm provenance of polygons).
- Open question: who froze it and when; whether NGA still serves the zip. Ask the NGA MSI helpdesk or check from a US network.

## IMB Piracy Reporting Centre (ICC International Maritime Bureau)
- https://icc-ccs.org/piracy-reporting-centre/ : live map and PDF reports; per earlier notes no API and no license. Terms fetch was blocked by the auto-mode classifier, so unchecked this session **UNVERIFIED**.
- Verdict: link-only collection `imb-piracy-reports` (no data assets; source links; README names NGA ASAM and ReCAAP as alternatives). Tier 3.

## JWC Listed Areas (Joint War Committee, LMA/IUA)
- Publisher: Lloyd's Market Association / International Underwriting Association Joint War Committee. Circulars are PDFs on lmalloyds.com. Latest named in search results: JWLA-035, 16 September 2026 (Black Sea boundaries) **[R]** (https://eagleintelmari.com/jwc-listed-areas); JWLA-033 of 3 March 2026 read in full from a Skuld copy **[R]** (https://www.skuld.com/493346/contentassets/ff2fb147fe834e62bd931883ebe2a2d5/jwc-listed-areas---hull-war-piracy-terrorism-and-related-perils---3-march-26.pdf). A JWLA-034 of 29 July 2026 exists at lmalloyds.com but its date is unreliable **UNVERIFIED**. Re-pull JWLA-035 from lmalloyds.com before building.
- Geometry is text with coordinates. From JWLA-033 **[R]**:
  - Gulf of Guinea: west from Togo coast 6 06 45 N, 1 12 E south to high-seas point 0 40 S, 3 00 E; then east to Cape Lopez, Gabon 0 40 S, 8 42 E. (Northern limit is the coast; the eastern/southern side is Gabon coast.)
  - Persian/Arabian Gulf, Gulf of Oman, Indian Ocean, Gulf of Aden and Southern Red Sea: Red Sea south of 18 N; Pakistan coast 25 19 15 N, 65 E; to 10 48 N, 65 E; to 10 48 N, 60 15 E; to 6 45 S, 48 45 E; Somalia border 1 40 S, 41 34 E to 6 45 S, 48 45 E.
  - Black Sea and Sea of Azov: long vertex list in degrees/minutes (Romanian waters from 45 10.858 N, 29 45.929 E ... ), plus inland waters of Russia (Don, Donets) and Belarus south of 52 30 N.
  - Cabo Delgado: territorial seas of Mozambique and Tanzania enclosed by listed boundaries.
  - Country entries (e.g. Libya, Nigeria, Somalia, Sudan, Togo, Yemen, Saudi Arabia Red Sea coast excluding transits, Syria, UAE) apply to ports and coastal waters, in general up to 12 nm: join these to EEZ/12 nm territorial seas from Marine Regions rather than digitizing.
- License: no data license; circular is the LMA/IUA's. Copyright text not found in the PDF text (no match on copyright/reproduc). Treat boundary coordinates as facts, publish a hand-digitized derivative with attribution "Digitized from JWC Listed Areas circular JWLA-0xx (LMA/IUA); not official; not for underwriting", and ask LMA for comment. **UNVERIFIED** legal position.
- Derived collection design: `jwc-listed-areas-digitized`, polygons built from the vertex lists above, with properties: area_name, jwla_circular, circular_date, kind (waters polygon | country entry), notes. Coast closure uses a land polygon cut (OSM water polygons or Natural Earth). Country-entry rows reference Marine Regions territorial seas (MRGID) rather than new geometry.
- AIS-join: label = inside a listed area on date D; vessel-date versioning matters (Red Sea cutoff moved 15 N to 18 N). Keep one row per circular so history can be joined. Antimeridian not an issue; polygons are small.
- Tier 2 (high value for risk labelling; depends on legal comfort and digitizing work).

## UKMTO VRA and MSCHOA / BMP5 High Risk Area
- BMP5 defines the HRA on UKHO chart Q6099, not by coordinates (BMP4 used lat/long) **[R]** search results incl. https://www.maritimeglobalsecurity.org/media/1038/bmp5-high_res.pdf (PDF 403 to curl). The 2019 reduction text published coordinates (Red Sea north limit 15 N; 05 S to 50 E; 10 N 60 E; 14 N 60 E; bearing 310 to Arabian coast; Gulf of Oman 22 N) but these are fragmentary excerpts from press and are outdated **[R]**.
- UKMTO VRA: "Suez to the north, 10 S and 78 E" (secondary) **[R]**; UKMTO VRA overview PDF https://www.ukmto.org/-/media/ukmto/products/20260911-ukmto_vra_overview.pdf returned HTTP 403 to curl and WebFetch **UNVERIFIED**; no official GIS or coordinate list confirmed.
- Verdict: defer. If wanted, build an approximate VRA polygon labelled `approximate: true` from the text description. Collection `ukmto-vra-approx` (tier 3, derived).

## MDAT-GoG (Gulf of Guinea VRA and incident data)
- Publisher: MDAT-GoG, run by French and UK navies (Brest, Portsmouth). Sites cited: https://gog-mdat.org/ and https://mdat-gog.org/home (MARAD advisory). First fetch failed with a TLS error; contents unchecked **UNVERIFIED**.
- VRA coordinates, published in a Marshall Islands guideline MG 2-11-14 (Jan 2023) **[R]** (https://www.register-iri.com/wp-content/uploads/MG-2-11-14.pdf; text read locally): 21 N African coast (near Cape Blanc, Western Sahara); 21 N 029 W; 14 N 029 W; 17 S 008 E; 17 S African coast (near Angola-Namibia border). "Coordinates have been rounded to the nearest whole degree of latitude or longitude." Authoritative chart: UKHO Q6114.
- Build as `mdat-gog-vra-approx` polygon (derived, rounded; coast closed with a land cut); tier 3. 
- Incident data: no public download found. A peer-reviewed alternative: "Georeferenced dataset of maritime piracy in the Gulf of Guinea from 2010 to 2021" (Scientific Data, https://www.nature.com/articles/s41597-023-02706-x, 595 attacks); license not read **UNVERIFIED**. Candidate tier 3.

## ReCAAP ISC (Asia)
- Publisher: ReCAAP Information Sharing Centre, Singapore. https://www.recaap.org/. Products: weekly reports (PDF, e.g. 24-30 Nov 2026 listed), monthly/quarterly/annual reports, alerts; no API or dataset download found **[R]** (Quantus guide; the reports page lists PDFs).
- Terms **[A]** https://www.recaap.org/terms: "Any rights not expressly granted herein are reserved." No reuse grant. Verdict: link-only (`recaap-incidents`), tier 3; ask ReCAAP ISC for written permission if wanted.

## Not proposed
- IMO GISIS piracy module: login-gated.
