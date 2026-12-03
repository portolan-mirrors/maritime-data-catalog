# Fishing zones (FAO areas, RFB/RFMO areas, ICES, CCAMLR)

Research date: 2026-12-03

Tags: **[A]** attested on producer page (URL), **[R]** researched from another page (URL), **UNVERIFIED**.
All collections here are group `fisheries`.

## TL;DR
- Build `fao-major-fishing-areas` (all levels in one polygon collection with an `F_LEVEL` column): CC BY 4.0, FAO WFS works, tier 1. It labels any ocean point with an FAO statistical area (the reporting unit used by fisheries statistics).
- Build `fao-rfb-competence-areas` (106 polygons for ~55 bodies) from the same FAO WFS, tier 2. Licence for this layer is not stated separately (UNVERIFIED; likely the same FAO CC BY terms). Competence area is not the same as a regulated convention area, and many bodies are advisory.
- Build `ccamlr-statistical-areas` (Southern Ocean ASD) from CCAMLR's GitHub repo: CC0, tier 2. Add other CCAMLR layers (SSRUs, MPAs, research blocks) later from the same repo.
- ICES statistical areas: skip as a separate collection for now. They subdivide FAO Area 27, which FAO already covers (divisions and subdivisions). Licence is "ICES Data Policy" with no clear open licence found. Deferred.
- Other RFMO convention areas (IOTC, WCPFC, ICCAT, IATTC, NAFO, NEAFC, SPRFMO, SIOFA, GFCM): use the FAO `rfb:RFB_*` layers as the common source. Not researched individually.

## FAO Major Fishing Areas for Statistical Purposes
- Publisher: FAO Fisheries and Aquaculture Division. Record (GeoNetwork): https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28 **[A]**. Overview: https://www.fao.org/fishery/en/area.
- Version **[A]**: 2026.1.0; first published 2008-02-15; last revision 2026-02-02; maintenance "As needed".
- License **[A]**: Creative Commons Attribution 4.0 International (https://creativecommons.org/licenses/by/4.0/legalcode); use also subject to the FAO Statistical Database Terms of Use. Maps carry an FAO disclaimer that they imply no opinion on boundaries or sovereignty. ArcGIS Hub copy shows "No License Provided" **[R]**, which is outdated.
- Citation **[A]**: "FAO. 2024. FAO Major Fishing Areas for Statistical Purposes. In: FAO Fisheries and Aquaculture Division [online]. Accessed on <DD Month YYYY>." Attribution "(c) FAO" per earlier notes.
- API: WFS https://www.fao.org/fishery/geoserver/wfs (GetCapabilities OK). Download: `...wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=fifao:FAO_AREAS_ERASE&outputFormat=SHAPE-ZIP` returned HTTP 200 application/zip (FAO_AREAS_ERASE.zip); also application/json and CSV **[A]**/tested.
- Layers **[A]**: FAO_AREAS_ERASE (intermediate resolution, coastline erased and aligned with UN countries), FAO_AREAS_ERASE_LOWRES, FAO_AREAS_NOCOASTLINE (use with your own coastline), FAO_AREAS_INLAND (inland waters; skip). Also `FAO_AREAS_SINGLEPART` and per-level layers FAO_MAJOR (194 features), FAO_SUB_AREA (264), FAO_DIV (201), FAO_SUB_DIV (106), FAO_SUB_UNIT (7) from WFS hit counts. Those per-level layers are more than the clean counts below, so they may include coastline variants; prefer FAO_AREAS_ERASE.
- Levels in FAO_AREAS_ERASE (370 features, tested 2026-12-03): MAJOR 19, SUBAREA 74 endorsed + 15 draft, DIVISION 163 endorsed + 2 draft, SUBDIVISION 91, SUBUNIT 6. Columns: ID, F_CODE, F_LEVEL, F_STATUS, F_NAME, OCEAN, SUBOCEAN, F_AREA, F_SUBAREA, F_DIVISION, F_SUBDIVIS, F_SUBUNIT, NAME_EN/FR/ES. Geometry MultiPolygon. Drop or flag `draft` rows.
- Levels are nested and overlapping: a point in Area 27.4.b matches the MAJOR, SUBAREA, and DIVISION rows. For the join, either keep all rows and let the join return the deepest level, or build one flat table with the finest level per point (recommended: add a `is_leaf` column).
- AIS-join: label = FAO area code and name, e.g. "27.4.b North Sea". Antarctic Areas 48/58/88 are split by CCAMLR into subareas and divisions; FAO's layer holds the Major level there. Antimeridian: Pacific areas (61, 67, 71, 77, 81, 87) cross +-180; check geometry validity and whether FAO splits at 180. Polygons are large; subdivide.
- Proposed: `fisheries/fao-major-fishing-areas`, license_class `open`, tier 1. Cadence: as needed; re-check at each build.

## FAO RFB / RFMO competence areas
- Layer `fifao:RFB_COMP` (106 MultiPolygon features; attrs RFB, AREATYPE, ANCFEATURE) plus per-body `rfb:RFB_<CODE>` layers on the FAO WFS (tested 2026-12-03). Bodies present include CCAMLR, CCSBT, GFCM, IATTC, ICCAT, ICES, IOTC, NAFO, NEAFC, NPFC, SEAFO, SIOFA, SPRFMO, WCPFC, WECAFC, CECAF, plus advisory and regional bodies (APFIC, FFA, SPC, SWIOFC, RECOFI...). Other layers useful later: `vme:regulatory_areas`, `vme:closures`, `vme:bottom_fishing_areas`, `iccat:iccat_sa_master`, `iotc:iotc_indian_ocean_areas_*`, `fifao:GFCM_SUB_AREA`, `fifao:SIOFA_SUB_AREA`.
- License: not stated per layer. GeoServer Capabilities returned no AccessConstraints/Fees text in our query. Assume FAO CC BY 4.0 as for the Major Areas record, but **UNVERIFIED**; check the GeoNetwork record for RFB competence areas before building.
- Caveats: "competence area" is the area a body covers, with overlaps (106 polygons for ~55 bodies; many overlap). Not a legal convention area for each RMFO measure. Some are inland or freshwater (MRC, LVFO, EIFAAC).
- AIS-join: label = list of RFMOs whose area contains a point (multi-valued). Useful for tuna RFMO context (IOTC, WCPFC, ICCAT, IATTC, CCSBT). Output as one row per overlap, aggregate at join time.
- Proposed: `fisheries/fao-rfb-competence-areas`, license_class `open` (pending), tier 2.

## CCAMLR (Southern Ocean)
- Publisher: CCAMLR Secretariat. Public data repository https://github.com/ccamlr/data **[A]** (latest GitHub release v0.6.3, 2026-03-23); support ccamlr@ccamlr.org. GIS viewer https://gis.ccamlr.org (our fetch got HTTP 403).
- License **[A]**: repo README: "The data in this repository are licensed under a CC0 license unless noted differently in the data set metadata. Some data sets are copies of or derived from data sets made available by other organisations and therefore subject to originating licencing terms." ASD README: "This dataset is licensed under a CC0 license".
- Statistical Areas, Subareas and Divisions (folder `geographical_data/asd`) **[A]**: v0.9, version date 2022-08-04; files CCAMLR_ASD.json (1.09 MB), .kml, and shapefiles in EPSG:4326, EPSG:6932, ESRI:102020. Raw URL base: https://raw.githubusercontent.com/ccamlr/data/main/geographical_data/asd/. Citation: "CCAMLR. 2022. Geographical data layer: CCAMLR Statistical Areas, Subareas and Divisions. Version 0.9, URL: https://github.com/ccamlr/data/tree/main/geographical_data/asd/versions/v0.9".
- Other folders **[A]**: aspa, asma, cemp, ckfmu, eez, mpa (CCAMLR marine protected areas), mpapd, oma, rb (research blocks), sass, ssmu, ssru, bathymetry (GEBCO copy; carries GEBCO terms). Not individually checked; some may derive from third parties.
- Geometry notes: Antarctic polygons reaching the pole, and area 58/88 cross the antimeridian. Use the EPSG:4326 shapefile; check validity near +-180 and at -90; JSON file is small, so no subdivision needed.
- AIS-join: label = CCAMLR area/subarea/division (e.g. 48.1, 58.4.1) for krill and toothfish fishing vessels. Proposed: `fisheries/ccamlr-statistical-areas` (tier 2), later `fisheries/ccamlr-ssru`, `fisheries/ccamlr-mpas` (tier 3 until checked).

## ICES statistical areas
- Publisher: ICES. GeoNetwork record https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb **[A]**; download https://gis.ices.dk/shapefiles/ICES_areas.zip (HTTP 200, 14.9 MB zip) **[A]**; bbox -44 68.3 36 90 per record. Areas delineate divisions and subdivisions of FAO Major Fishing Area 27.
- License: record says "Data is available under the terms of the ICES Data Policy" (https://ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) **[A]**; the policy page text was not retrievable. ICES Spatial Facility page: spatial datasets "freely available for download", acknowledge with minimum citation "ICES Spatial Facility, ICES, Copenhagen." **[A]** (https://gis.ices.dk/sf/index.html). Marine Scotland lists CC BY 4.0 **[R]**, not authoritative. Verdict: **UNVERIFIED** licence; do not mirror without clarification (accessions@ices.dk).
- Related layers: ICES statistical rectangles (EEA copy: https://www.eea.europa.eu/data-and-maps/data/external/ices-statistical-rectangles), ICES ecoregions. VLIZ WFS also serves `ices_areas`, `ices_ecoregions`, `ices_statistical_rectangles` (VLIZ terms apply).
- AIS-join: finer than FAO in the North-East Atlantic (rectangles are 1 deg x 0.5 deg, used in logbooks). Value is moderate; FAO Area 27 gives most of it. Verdict: deferred.

## Open questions
1. FAO RFB layer licence: confirm on the FAO GeoNetwork record for competence areas.
2. Which FAO layer to build from (FAO_AREAS_ERASE vs NOCOASTLINE + our coastline). Tradeoff: NOCOASTLINE avoids gaps between FAO polygons and our coast, and lets the "ocean point" test be clean.
3. Whether to flatten nested FAO levels in the catalog or keep one table with `F_LEVEL`.
4. ICES licence wording.
5. FAO "draft" subareas (17): include flagged or drop.
