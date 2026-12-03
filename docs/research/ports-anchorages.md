# Ports and anchorages: research dossier

Research date: 2026-12-03

Tags: **[A]** attested on producer page (URL), **[R]** researched from another page (URL), **UNVERIFIED**.
`msi.nga.mil` did not resolve from the research environment (curl and WebFetch both failed), so all NGA facts are second-hand.

Groups follow the revised brief (theme groups plus `license_class` in the registry: open, share-alike, noncommercial, link-only). Tiers and verdicts unchanged.

## TL;DR
- Build `ports/nga-world-port-index` (NGA WPI points, tier 1) as the main "in port" label. A point only: pair it with a buffer or nearest-port distance, not point-in-polygon.
- Build `ports/marinecadastre-anchorage-areas` (MarineCadastre, USCG 33 CFR 110 polygons, tier 1). Only US waters; the dataset is a 2022/2023 snapshot, maintenance "None Planned".
- Build `ports/osm-harbours` (seamark anchorage/harbour polygons+points, `landuse=port`/`industrial=port` areas, tier 2). ODbL stays in its own group. Only source of port-area polygons worldwide.
- GFW named anchorages: `noncommercial` tier 2, only if login download is acceptable. Best global anchorage coverage (>160,000 anchorages, ~32,000 ports), but behind a login and CC BY-NC.
- IMF PortWatch ports/chokepoints: `link-only`. Metadata says permission is required to copy or download in any systematic way. Open alternative: WPI.
- UN/LOCODE: defer. License unclear; coordinates are degree-minute text; use only to enrich WPI with codes (PortWatch has a `LOCODE` column too).

## NGA World Port Index (Pub 150)
- Publisher: NGA, Maritime Safety Information. Landing: https://msi.nga.mil/Publications/WPI **[R]** (search result snippets).
- Download: CSV at `https://msi.nga.mil/api/publications/download?type=view&key=16920959/SFH00000/UpdatedPub150.csv` **[R]** (URL surfaced by web search; not reachable here, **UNVERIFIED** that it resolves). The API form `https://msi.nga.mil/api/publications/world-port-index?output=csv` from the brief could not be tested. Notes also mention scripted 403s on 2026-10-06 and a JS-gated page. Fallback: ArcGIS Open Data copy https://arctic-nga.opendata.arcgis.com/datasets/world-port-index **[R]** (listed in search; a stamp of Oct 2026 was shown, unconfirmed).
- Format: CSV (official); beta GPKG/JSON/SHP/FGDB per notes **UNVERIFIED**. Geometry: point (lat/lon columns). "Over 3,700 ports" **[R]** (search summary).
- Version/cadence: updated monthly **[R]**. Record the retrieval date as the release.
- License: **UNVERIFIED** from the producer. NGA is a US Government agency; US federal works carry no copyright (17 U.S.C. 105). Check the page's distribution statement in a browser.
- Attribution: "National Geospatial-Intelligence Agency, World Port Index (Pub. 150)".
- Key columns (from memory of Pub 150, **UNVERIFIED**): World Port Number, Main Port Name, Region Name, UN/LOCODE, Harbor Size, Harbor Type, Shelter, Channel Depth, Latitude/Longitude, facilities flags. Check header on download.
- AIS join: a point label. Join as "within N km of a port with harbor size >= S" or nearest port with distance. Do not label by exact point. WPI positions are the harbour centre, not the berths.
- Collection: `ports/nga-world-port-index`, point, tier 1. Open question: a scripted fetch path (browser download, then commit to `sources/`).

## UN/LOCODE
- Publisher: UNECE. Official: https://unlocode.unece.org/downloads/unlocode-latest.zip (pre-release) via https://unlocode.unece.org/publications **[R]** (github.com/datasets/un-locode datapackage). unece.org download page returned 403 to curl.
- Mirror used: https://github.com/datasets/un-locode (`data/code-list.csv`) **[R]**.
- Coordinates are text such as `2515N 05516E` (degrees+minutes), often empty. Geometry would need parsing.
- License: unclear. Quote from the mirror's ATTRIBUTION.txt **[R]**: the site terms "allow personal, non-commercial use without any right to resell or redistribute or to create derivative works", while the footer says "All UN/CEFACT standards are free to use under CC By 4.0 license". Mirror's PDDL covers only the maintainers' scripts.
- Verdict: defer. Value is the code, which WPI and PortWatch already carry. Proposed collection `ports/un-locode` is not worth a slot; recorded as assessed.

## Global Fishing Watch named anchorages
- Publisher: Global Fishing Watch. Page: https://globalfishingwatch.org/datasets-and-code-anchorages/ **[A]** and Data Download Portal https://globalfishingwatch.org/data-download/datasets/public-anchorages:v2 (page body is JS-rendered, nothing readable by fetch).
- Page states **[A]**: "more than 160,000 anchorage locations associated with nearly 32,000 ports"; detection on S2 level 14 cells (~0.5 km). Unnamed anchorages within 4 km of a WPI port take its name **[R]**.
- Same page says anchorages are not yet in the GFW map or APIs; only the Data Download Portal. Access needs a free GFW account **[R]** (https://globalfishingwatch.org/faqs/how-can-i-obtain-global-fishing-watch-data-or-code/).
- Format: CSV points (`s2id`, `label`, lat/lon, ...); a 2022 snapshot `named_anchorages_v2_20221206.csv` is on Kaggle **[R]**. Current release date **UNVERIFIED**.
- License: CC BY-NC 4.0 per secondary source only **[R]**; no license text on the pages fetched. **UNVERIFIED**. Attribution: "Global Fishing Watch" and the dataset name/version.
- AIS join: gives "at anchorage" and port-label for ~0.5 km cells; much denser than WPI and derived from AIS, so circular if the vessel data is the same AIS. Cells, not polygons: build S2-cell polygons or buffer points to ~0.5 km.
- Collection: `ports/gfw-named-anchorages`, point, tier 2. Needs a manual login download and a check on redistribution terms.

## IMF PortWatch ports and chokepoints
- Publisher: IMF PortWatch with UN Global Platform. Site https://portwatch.imf.org/.
- ArcGIS FeatureServers **[A]** (queried 2026-12-03): ports `https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0` (2,071 points); chokepoints `.../PortWatch_chokepoints_database/FeatureServer/0` (28 points). Columns include portid, portname, country, ISO3, LOCODE, vessel_count_* by ship type, industry_top1-3, share_country_maritime_import/export.
- License (item 4124aa7e230a419d85af134e7e8af82d, https://www.arcgis.com/sharing/rest/content/items/4124aa7e230a419d85af134e7e8af82d?f=json) **[A]**: "Permission is required to copy or download IMF Content in any systematic way or to re-use, publish, and disseminate a substantial amount beyond 'Fair Use,' whether for commercial or noncommercial purposes." Terms: https://www.imf.org/en/about/copyright-and-terms. Credit line: "Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)."
- Verdict: `ports/imf-portwatch-ports` (point, tier 3): metadata-only, source-role link to the FeatureServer. Optionally email copyright@imf.org for permission. Open alternative: WPI. Chokepoints are covered in the traffic dossier.

## OpenStreetMap harbours, anchorages, port land use
- Publisher: OpenStreetMap contributors. License **[A]** (https://www.openstreetmap.org/copyright): "OpenStreetMap is open data, licensed under the Open Data Commons Open Database License (ODbL) by the OpenStreetMap Foundation (OSMF)." Attribution: "(c) OpenStreetMap contributors", and make clear the data is under ODbL.
- Tag counts from taginfo on 2026-12-03 **[R]** (https://taginfo.openstreetmap.org): `seamark:type=anchorage` 4,704 (2,545 nodes, 2,099 ways, 60 relations); `seamark:type=harbour` 25,533; `harbour=yes` 5,247; `industrial=port` 5,513 (mostly ways); `seamark:type=mooring` 76,314 (mostly nodes; marina buoys, skip); `landuse=port` only 2 (not used; use `industrial=port` and `harbour=yes` areas).
- Access: planet extract via Geofabrik/planet PBF, filtered with osmium/DuckDB. Not an API fetch; Overpass is too heavy at global scale.
- AIS join: `industrial=port` and harbour polygons give true "inside port area" labels. Polygons are hand-drawn and uneven by country. Anchorage polygons in OSM are sparse vs GFW. Subdivide large polygons (ST_Subdivide-style, ~256 vertices) for join speed; validate with `ST_MakeValid`; split antimeridian crossers.
- Collection: `ports/osm-harbours`, polygon+point (store a `kind` column), tier 2. Possibly two collections (`osm-port-areas`, `osm-anchorages`) if mixed geometry types hurt tiles.

## US MarineCadastre anchorage areas
- Publisher: US Coast Guard (originator), compiled by NOAA Office for Coastal Management / MarineCadastre. InPort record https://www.fisheries.noaa.gov/inport/item/48849 **[A]**. Download https://marinecadastre.gov/downloads/data/mc/Anchorage.zip **[A]** (HTTP 200, 1.97 MB, Last-Modified 2023-10-26).
- Basis: 33 CFR Part 110, eCFR of 2022-11-17 **[R]** (search summary of InPort). Geometry from CFR text plus ENC/RNC, 10 m accuracy at 95% **[R]**. Some inland lakes excluded. Extent W -161, E 146, N 61, S 16 **[A]** (includes Guam side, so it crosses the antimeridian region: check validity).
- Format: zipped shapefile/GDB, polygons (**UNVERIFIED** which; inspect on download).
- License **[A]**: Use constraints "For coastal and ocean planning."; Access constraints "None"; distribution liability refers to https://www.marinecadastre.gov/about/disclaimer.html. No formal license; US Government work, public domain. Maintenance: "None Planned".
- Attribution: "U.S. Coast Guard; NOAA Office for Coastal Management, MarineCadastre.gov, Anchorage Areas (33 CFR 110)".
- AIS join: label "in designated US anchorage" with name and class. US waters only.
- Collection: `ports/marinecadastre-anchorage-areas`, polygon, tier 1.

## Assessed and not proposed
- UN/LOCODE (deferred, see above). Kaggle/HDX/GeoDataViewer WPI mirrors (rejected, stale or third-party copies of an official source).
