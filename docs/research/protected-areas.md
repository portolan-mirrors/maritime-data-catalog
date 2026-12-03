# Protected areas (marine)

Research date: 2026-12-03

Tags: **[A]** attested on producer page (URL), **[R]** researched from another page (URL), **UNVERIFIED**.
Groups follow the theme split: all collections here are group `protected-areas`.

## TL;DR
- `wdpa-marine` and `mpatlas` are link-only (terms forbid redistribution): metadata-only collections with source links. Name the open alternatives in the README: ProtectedSeas Navigator, NOAA MPA Inventory, Natura 2000.
- ProtectedSeas Navigator is the best global open candidate: terms page says CC BY 4.0. It has caveats (extra third-party terms, data on request). Tier 1, but get written confirmation from the publisher before mirroring.
- NOAA MPA Inventory 2023 (US, public domain) is a clean, directly downloadable tier 2 build. Fetch confirmed (25.9 MB zip).
- Natura 2000 (EEA): CC BY 4.0 per EEA catalogue records (second-hand), EEA services were down during research so the end-2024 record is UNVERIFIED. Europe only, tier 2. The EMODnet Natura 2000 layer already flags marine sites.
- OSM protected areas: ODbL, patchy at sea. Tier 3, deferred; belongs in a share-alike collection, never mixed with open ones.

## WDPA / WDOECM (Protected Planet)
- Publisher: UNEP-WCMC and IUCN. Terms: https://www.protectedplanet.net/en/legal **[A]**.
- Quotes **[A]**: users "may not redistribute the WDPCA and GD-PAME Data contained in the WDPCA and GD-PAME in whole or in part by any means including (but not limited to) electronic formats such as web downloads." Sub-licensing, "including within Derivative Works", needs prior written permission. Commercial use needs written permission (IBAT for commercial users). Online publishing allowed only if "the WDPCA and GD-PAME Data are not downloadable".
- Attribution: "UNEP-WCMC and IUCN (year), Protected Planet: [component database]... Available at: www.protectedplanet.net."
- Verdict: link-only. A derived point label (e.g. an "in_mpa" flag) would still be a Derivative Work needing permission. Do not build joins from WDPA in this catalog without it.
- Proposed: `protected-areas/wdpa-marine`, license_class `link-only`, tier 3. Version and download URL not re-checked (the download is behind the terms page); **UNVERIFIED**: monthly releases.

## MPAtlas (Marine Conservation Institute)
- Download page https://www.marine-conservation.org/mpatlas/download/ **[A]**: intended for non-commercial use; access by request form; formats .gdb or .csv; API on request (info@mpatlas.org). Version not stated. (mpatlas.org/data/download/ returned 404.)
- Terms https://www.marine-conservation.org/data-use/ **[A]**: no commercial use of the Materials or "any work derived from or based upon" them without written permission; no sub-licensing or redistribution including "web downloads" or "interactive web maps"; publishing allowed if data not downloadable; do not use superseded versions. Citation: "Marine Conservation Institute [and Partners]. (year), MPAtlas [On-line]. Glen Ellen, CA. Available at: mpatlas.org." WDPA data must also be credited.
- Verdict: link-only, tier 3. Proposed `protected-areas/mpatlas`.

## ProtectedSeas Navigator
- Publisher: ProtectedSeas (Anthropocene Institute). Data page: https://navigatormap.org/data-request/ (301 from https://protectedseas.net/mpa-download-data) **[A]**; terms https://www.protectedseas.net/terms **[A]**; map https://mpa.protectedseas.net/.
- License **[A]**: terms page: the Marine Area Map is "licensed under a Creative Commons Attribution 4.0 International License"; data-request page also says CC BY 4.0. Caveats from the terms page **[A]**: data provided "on an 'AS-IS' basis", access requires clicking "I AGREE" to the Terms of Use, and "the Data may be subject to additional terms and conditions, including, without limitation, ownership and/or restrictions on the use, copying, or distribution of the Data." Redistributors must indemnify Anthropocene Institute. Those indemnity and extra-terms clauses sit awkwardly with plain CC BY: ask admin@anthinst.org (lead from notes, address **UNVERIFIED**) to confirm that mirroring is fine.
- Formats offered on request **[A]**: shapefile + CSV, GeoJSON, Esri geodatabase, REST API, database view, vector tiles (PMTiles, MBTiles), Esri Living Atlas feature services. Esri layers show "Last update: 07-14-2026". Cadence not stated. Contact Us form is the access path (no stable public URL), so a build needs a manual download or an agreement. Size: **UNVERIFIED**.
- Attribution **[A]**: "The ProtectedSeas Navigator Map of Conservation Regulations, ProtectedSeas, https://mpa.protectedseas.net/" and "Navigator Data Download, ProtectedSeas, https://protectedseas.net/mpa-download-data".
- Content: MPA polygons with regulation attributes (fishing restrictions, protection level). **UNVERIFIED** column names.
- AIS-join: label a point "inside MPA" plus protection level and whether fishing is allowed. High value for fishing-vessel behaviour. Large polygon set: subdivide. Check geometry validity and antimeridian crossings (Pacific MPAs).
- Proposed: `protected-areas/protectedseas-navigator`, license_class `open`, tier 1 (pending confirmation).

## NOAA MPA Inventory (US)
- Publisher: NOAA National MPA Center with US Dept. of the Interior. Page: https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/ **[A]**; InPort https://www.fisheries.noaa.gov/inport/item/69506 **[A]**.
- Download (HTTP 200, 25,921,124 bytes on 2026-12-03) **[A]**: https://marineprotectedareas.noaa.gov/media/data/NOAA_Marine_Protected_Areas_Inventory_2023.zip (zipped file geodatabase). Also .xlsx and a hosted feature service. ArcGIS Hub item "NOAA MPA Inventory (v2024)" updated 2026-02-04 **[R]** (https://noaa.hub.arcgis.com/datasets/b63cfce03a1e4ca2b09ac1f0b0e6952e), so a newer file than the page's 2023 zip may exist: check at build time.
- License **[A]** (InPort): "Data Use Constraints: These data are in the Public domain. The data are not to be used for navigation." Credit: "NOAA Marine Protected Areas Center in joint effort with the US Department of the Interior". Cadence: "updated annually" (page); InPort says "As Needed". Disclaimer: not for regulatory purposes. Contact mpainventory@noaa.gov.
- Geometry: polygons, US waters (bbox -180..180, -15.4..70.3 per InPort). FGDB: convert with GDAL; reproject to EPSG:4326; fix invalid rings.
- AIS-join: US-waters MPA flag with name, managing agency, level of protection. Proposed: `protected-areas/noaa-mpa-inventory`, license_class `open` (public domain), tier 2.

## Natura 2000 (EEA), marine sites
- Publisher: European Environment Agency (data from DG ENV / member states). Datasets: "Natura 2000 (vector) - version end 2024" (SHP, GeoPackage, WMS, ESRI REST) **[R]** via search results; EEA SDI record https://sdi.eea.europa.eu/catalogue/srv/api/records/91357f39-7866-41ce-b447-43905c364ec8 (HTTP 503 and a "temporary disruption" page during research; not read). Landing https://www.eea.europa.eu/data-and-maps/data/natura-12 (404 for our fetch). A December 2025 release was suggested by the datahub **[R]**, unconfirmed.
- License **[R]** (EEA SDI records for versions 2018 and 2022, https://sdi.eea.europa.eu/catalogue/srv/api/records/95e717d4-81dc-415d-a8f0-fecdf7e686b0): "License CC-BY 4.0 (https://creativecommons.org/licenses/by/4.0/)". Not confirmed for end-2024: **UNVERIFIED**. EEA general re-use allows commercial and non-commercial use with acknowledgement **[R]**.
- Geometry: polygons in EPSG:3035; layer `NaturaSite_polygon` joins on SITECODE to tables including marine area percentage **[R]**. Marine-only subset needs a filter (marine area % > 0, as EMODnet does) **[R]** (https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ac911c34-1692-4642-a031-87bcb5822158). Includes SPAs and SACs; coastal sites include land: clip to sea or flag.
- AIS-join: "inside Natura 2000 site" with SITECODE, type (SAC/SPA). Proposed `protected-areas/eea-natura2000-marine`, license_class `open`, tier 2. Verify license and URL when EEA services return.

## OSM protected areas
- Tags: boundary=protected_area (+ protect_class, protection_title, marine=yes / sea tags) **[R]** general knowledge; not re-verified. License ODbL (https://www.openstreetmap.org/copyright). Marine coverage is patchy and inconsistent; a 2026 OSM wiki entry suggests the EC authorised OSM to import Natura 2000 **[R]** (search snippet, https://wiki.openstreetmap.org/wiki/Natura_2000), which would overlap with EEA data.
- Verdict: deferred; if built, `protected-areas/osm-protected-areas`, license_class `share-alike`, tier 3.

## Other regional sets worth noting (not researched)
- Australia CAPAD, Canada CPCAD, UK JNCC MPA data, OSPAR MPA database, HELCOM MPAs, Pacific MPA datasets: **UNVERIFIED** license and URL. Revisit if regional coverage is wanted.

## Open questions
1. Permission from UNEP-WCMC for a derived "in WDPA MPA" flag (probably no).
2. Navigator: written confirmation that CC BY applies to a public mirror despite the "additional terms" and indemnity clauses; a stable download URL.
3. NOAA: use the 2023 zip or the newer 2024 hub version.
4. Natura 2000: confirm end-2024 licence and download link.
