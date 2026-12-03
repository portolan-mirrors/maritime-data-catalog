# Traffic density and offshore infrastructure: research dossier

Research date: 2026-12-03

Tags: **[A]** attested on producer page (URL), **[R]** researched from another page (URL), **UNVERIFIED**.
The World Bank data catalog page returned 404 to curl; Zenodo's API record was read instead.

Groups follow the revised brief (theme groups plus `license_class` in the registry: open, share-alike, noncommercial, link-only). Tiers and verdicts unchanged.

## TL;DR
- Build (no new collection) GEM wind and oil/gas extraction: do NOT copy. The sibling catalog portolan-mirrors/global-energy-monitor-catalog already publishes both (CC-BY-4.0). Propose cross-catalog `related` links and, at most, a derived offshore-only subset later.
- Build `infrastructure/boem-gom-platforms` and `infrastructure/boem-gom-pipelines` (BOEM/BSEE, fresh 2026-12-01 files, tier 1 for US Gulf).
- Build `shipping-traffic/noaa-shipping-fairways-lanes` (NOAA Office of Coast Survey, tier 1). Only open TSS/fairway source, US waters.
- Build `infrastructure/emodnet-wind-farms`, `infrastructure/emodnet-oil-gas-installations` (CC BY 4.0, Europe, updated 2026-07), tier 2. Skip EMODnet vessel density (see below).
- Build `shipping-traffic/worldbank-shipping-traffic-density` (raster COG, CC BY 4.0, tier 2): background "shipping lane" label. Static, 2015 to Feb 2021.
- Build `infrastructure/osm-offshore-platforms` and `shipping-traffic/osm-traffic-separation` (tier 2).
- GFW fixed infrastructure: `noncommercial`, tier 2, only if license confirmed; skip until license text is read.
- IMF PortWatch chokepoints: `link-only`; the 28 chokepoint points are not worth a collection.

## World Bank Global Shipping Traffic Density
- Publisher: World Bank (method: Cerdeiro, Komaromi, Liu, Saeed, IMF, 2020). Catalog: https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density **[R]** (referenced from Zenodo; page 404 to curl).
- Zenodo record 16894236 **[A]** (https://zenodo.org/api/records/16894236): title "Global Shipping Traffic Density", published 2021-05-03, version v5, license `cc-by-4.0`, one file `shipdensity_global.zip` (534,907,254 bytes). Direct URL **UNVERIFIED** (Zenodo returned 403 to HEAD from the research env); expected `https://zenodo.org/records/16894236/files/shipdensity_global.zip`.
- Content: 0.005 deg raster; layers all, commercial, fishing, oil & gas, passenger, leisure; AIS 2015 to Feb 2021 per notes **UNVERIFIED** here. Whether it is already COG is **UNVERIFIED**; inspect.
- License: CC BY 4.0 **[A]** (Zenodo). Attribution: "World Bank / IMF, Global Shipping Traffic Density (Cerdeiro et al. 2020)".
- AIS join: sample the raster at each point. Gives a density value, not a lane polygon. Pre-2021, so does not capture newer routes. Rasters via COG; no polygon processing.
- Collection: `shipping-traffic/worldbank-shipping-traffic-density`, raster, tier 2. Open question: Zenodo vs World Bank copy as upstream; check the zip for nodata and CRS.

## EMODnet Human Activities
- Publisher: EMODnet Human Activities (CETMAR, Cogea). WFS **[A]** https://ows.emodnet-humanactivities.eu/wfs (capabilities fetched 2026-12-03, 159 layers; AccessConstraints "NONE"). Portal https://emodnet.ec.europa.eu/en/human-activities states "Data are free and free of any restrictions" **[A]**.
- Layers **[A]**: `emodnet:windfarms` (points), `emodnet:windfarmspoly`, `emodnet:platforms` ("Offshore Installations", oil and gas points), `emodnet:pipelines` (lines), `emodnet:dredging`, etc. Wind farm sources include The Wind Power, WindEurope, and GEM's Global Wind Power Tracker. Cable layers skipped as instructed. All "updated every year".
- Wind farms record 8201070b-4b0b-4d54-8910-abcea5dce57f **[A]**: dateStamp 2026-07-13, dataset id `EMODnet_HA_Energy_WindFarms_20260710`; constraints: "No limitations on public access", "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/", "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is CETMAR." Licenses for platforms and pipelines records not individually read (**UNVERIFIED**; expect same).
- Vessel density: WMS layers `routedensity_01`, `_01avg`, `_01seasonal` only; portal unit "Number of routes per square km per month" **[A]**. Input data and license **UNVERIFIED**. Skip: Europe only, raster WMS, World Bank covers global.
- AIS join: wind farm polygons give "inside/near wind farm"; platforms give "near platform" (buffer 500 m safety zone). Europe only. Overlaps GEM wind data (EMODnet ingests it), so offshore wind coverage is better in GEM for global use, EMODnet for polygons in Europe.
- Fetch: WFS GetFeature, `outputFormat=application/json`, page with `startIndex` (server returns `next` links).
- Collections: `infrastructure/emodnet-wind-farms` (point+polygon, store as two collections or one with polygon preferred), `infrastructure/emodnet-oil-gas-installations` (point), tier 2.

## Global Fishing Watch fixed offshore infrastructure
- Publisher: GFW (Paolo et al. 2024, Nature). Release post https://globalfishingwatch.org/platform-update/2024-june-data-download-portal-global-dataset-release-fixed-infrastructure-detections-from-sentinel-1-and-sentinel-2/ **[A]**: released 2024-06-27; labels oil, wind, unknown, noise, lake_maracaibo; confidence high/medium/low; 2017 to ~3 months before download; dataset `public-fixed-infrastructure:v1.1`; license not stated on the page.
- Download: Data Download Portal page https://globalfishingwatch.org/data-download/datasets/public-fixed-infrastructure-filtered:latest (HTTP 200, last modified 2026-08-26 **[A]**, but body is JS-rendered). Bulk Download API endpoint `public-fixed-infrastructure-data:latest` (CSV/JSON) added 2025-07-01 **[A]** (https://globalfishingwatch.org/our-apis/documentation/docs/release-notes).
- July 2026 status: the release notes read contain no entry about SAR datasets going offline; the Bellingcat claim in the notes is **UNVERIFIED**. A 2026-08-20 platform note only mentions paused registry updates (Canada, Ecuador, EU) **[R]** (search summary), unrelated. The portal page changed on 2026-08-26, so something was updated.
- License: CC BY-NC 4.0 via OpenEPI mirror only **UNVERIFIED**.
- AIS join: points with label oil/wind and confidence; "near platform" at 500 m. Detections include moving-ship false positives at low confidence: filter to high/medium.
- Collection: `infrastructure/gfw-fixed-infrastructure`, point, tier 2 (pending license read and access).

## Global Energy Monitor trackers (cross-catalog)
- Sibling catalog https://github.com/portolan-mirrors/global-energy-monitor-catalog **[A]** (catalog files read 2026-12-03). It already has `renewables-and-other-power/wind` (CC-BY-4.0, Feb 2026 release, 33,248 phases at 27,010 locations, `wind.parquet` + PMTiles; installation column with offshore classes) and `oil-and-gas/oil-gas-extraction` (CC-BY-4.0, March 2026, 7,673 field rows, `onshore-offshore` style, plus `oil-gas-extraction-outlines.parquet`). Also oil-gas-plants (Aug 2026) and oil-ngl-pipelines (June 2026).
- Proposal: no copy. In our catalog add STAC links (`rel: related`) to those collections; downstream joins read them directly. If a pure offshore subset is needed for fast joins, build `derived/gem-offshore-infrastructure` from them.
- Registry rows below mark them `link-only`-style references with `built: false`; they are cross-links, not data assets. Open question: whether the Portolan spec supports cross-catalog links in `links`; otherwise record in README.

## OSM offshore platforms
- Publisher: OSM contributors (ODbL; license text quoted in ports dossier; https://www.openstreetmap.org/copyright **[A]**).
- Taginfo 2026-12-03 **[R]**: `man_made=offshore_platform` 4,140 (3,690 nodes, 444 ways); `seamark:type=platform` 3,546.
- Includes wind turbines? No; turbines are `power=generator` with `generator:source=wind` (6.9 million generators in total; filter by `location=offshore` or by intersection with sea). Keep out of v1.
- AIS join: "near platform"; mostly points, buffer. Duplicates between OSM and BOEM/EMODnet are expected.
- Collection: `infrastructure/osm-offshore-platforms`, point/polygon, tier 2.

## BOEM / BSEE platforms and pipelines (Gulf of Mexico)
- Publisher: BSEE/BOEM Data Center. Page https://www.data.boem.gov/Main/Mapping.aspx **[A]**.
- Files **[A]** (HTTP 200): https://www.data.boem.gov/Mapping/Files/Platforms.gdb.zip (214 KB, modified 2026-12-01), https://www.data.boem.gov/Mapping/Files/Pipelines.gdb.zip (4.6 MB, modified 2026-12-01); shapefile forms `platform.zip`, and pipeline shapefile linked on the same page. Also `Fairways.gdb.zip`/`fairway.zip` (BOEM Gulf fairways).
- Platforms metadata https://www.data.boem.gov/Mapping/Files/platform_meta.html **[A]**: 7,317 points, monthly, NAD27 geographic (Clarke 1866) so reproject to WGS84 (NADCON shift of tens of metres); "not to be used for navigation"; "The data was developed within the U.S. Government and has no proprietary rights attached"; coordinates approximate, not an official record.
- Pacific region platforms/pipelines exist on separate pages (PacificPlatform, PacificPipeline) **[A]**.
- AIS join: "near platform" (buffer), pipeline corridor proximity. Gulf only.
- Collections: `infrastructure/boem-gom-platforms` (point), `infrastructure/boem-gom-pipelines` (line), tier 1. Attribution: "BSEE/BOEM Data Center". Open question: add Pacific files.

## NOAA/MarineCadastre shipping fairways, lanes, zones (US TSS)
- Publisher: NOAA Office of Coast Survey. InPort https://www.fisheries.noaa.gov/inport/item/39986 **[A]**: "intended for coastal and ocean use planning", "Not for navigation", access constraints none, no license field, maintenance weekly, record updated 2026-03-04.
- Download **[A]** https://encdirect.noaa.gov/theme_layers/data/shipping_lanes/shippinglanes.zip (2.08 MB, Last-Modified 2020-11-09, shapefile; NAD27 or WGS84 variants per InPort **[R]**). REST: https://encdirect.noaa.gov/arcgis/rest/services/NavigationChartData/MarineTransportation/MapServer. Guessed marinecadastre.gov/downloads URLs all 404. The zip date (2020) disagrees with the "weekly" record, so the REST layers may be fresher: prefer REST query, compare.
- Geometry: polygons (lanes, zones, fairways) and lines **UNVERIFIED** mix; inspect layers.
- AIS join: "in traffic separation scheme / fairway / lane", with lane type. US only. Subdivide long fairway polygons.
- Collection: `shipping-traffic/noaa-shipping-fairways-lanes`, polygon, tier 1.

## OSM traffic separation (seamark)
- Taginfo **[R]**: `seamark:type=separation_zone` 378; `separation_line` 150; `separation_boundary` 892; `separation_lane` 964; `precautionary_area` 225. Small counts: coverage patchy and edited from official charts by volunteers; the only global open TSS approximation. No IMO open dataset exists (not verified; Shom is French-only).
- Fetch: planet extract filter. ODbL, openstreetmap group.
- Collection: `shipping-traffic/osm-traffic-separation`, polygon+line, tier 2.

## IMF PortWatch chokepoints
- FeatureServer https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0 **[A]**: 28 points (same schema as ports: portid, portname, vessel_count_*, ...). Daily transit series is a separate table; weekly updates **[R]** (https://portwatch.imf.org/pages/data-and-methodology via search).
- License (ArcGIS item for the ports database) **[A]**: "Permission is required to copy or download IMF Content in any systematic way..." (full quote in ports dossier); chokepoint item license not read separately, assume same.
- Verdict: `shipping-traffic/imf-portwatch-chokepoints` is optional. 28 points do not give a lane label; skip in v1.

## Assessed
- EMODnet vessel density: rejected (Europe only; WMS; license unread).
- IMO TSS: no open dataset found.
