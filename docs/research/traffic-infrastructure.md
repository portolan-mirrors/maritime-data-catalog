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

### Build verification, 2026-12-03 (collection built)

Every **UNVERIFIED** above is now settled, and the upstream question is decided.

- **The World Bank page is not 404.** It serves complete server-rendered HTML and reads fine; the earlier 404 was the research environment, not the site. It is the upstream used, and **Zenodo record 16894236 is a third-party re-upload**, not a World Bank deposit (its own description reads "To build ship density raster and use it further to compute availability matrix for renewables"). The Zenodo link is kept as a mirror, demoted in the entry.
- **Official, version-pinned download URLs** (all verified by fetching the files): `https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/<resourceId>/<file>`, with `DR0045406/shipdensity_global.zip` (510 MB), `DR0045405/shipdensity_commercial_.zip` (458 MB, note the producer's trailing underscore), `DR0045403/ShipDensity_Fishing.zip` (97 MB), `DR0045404/ShipDensity_Passenger.zip` (21.8 MB), `DR0045402/ShipDensity_OilGas.zip` (20.5 MB), `DR0045401/ShipDensity_Leisure.zip` (28.1 MB), plus `DR0045407/readme_ddh.txt` and `DR0084213/readme.txt`. The `/5/` and the resource ids are pinned to version 5 and would change at a version 6. The `datacatalogapi.worldbank.org/ddhxext/...` JSON API rate-limits hard (HTTP 429 with an escalating `Retry-After`); read the HTML page instead.
- **AIS basis CONFIRMED [A]**, from the page and from `readme.txt`: "hourly AIS positions received between Jan-2015 and Feb-2021". The caveat in the registry entry is correct and stays prominent.
- **Pixel meaning CONFIRMED [A]**: the "total number of AIS positions that have been reported by ships in each grid cell", on cells of "0.005 degree by 0.005 degree (approximately a 500m x 500m grid at the Equator)"; positions "may have been transmitted by both moving and stationary ships within each grid cell, therefore the density is analogous to the general intensity of shipping activity". It is a **count**, never divided by time or area, so anchorages outscore lanes.
- **Not a COG** (the open question): each archive holds a plain tiled GeoTIFF, 72006 x 33998, Int32, nodata 2147483647, pixel 0.005 degrees, EPSG:4326, 9.82 GB uncompressed, with a separate 3.29 GB `.ovr` pyramid and an `.aux.xml` of statistics. Converted here.
- **Two grid traps found.** (1) Coverage stops at about 85 N and 85 S, not 90: there is no polar data at all. (2) The grid **overhangs the antimeridian**, running from -180.015311 to 180.014689 degrees of longitude, so the producer's own corner coordinates are outside the valid longitude range and a STAC bbox built from them would be invalid. The published COGs are cropped with `gdal_translate -srcwin` to the largest whole-pixel window inside -180..180; nothing is resampled, and the dropped sliver (about 0.02 degrees on each side of the antimeridian) is named in the collection README so a reader can go back to the source for it.
- **Vessel groupings attested** from `readme_ddh.txt`, which lists every AIS ship type per grouping; those lists are reproduced verbatim in the collection's AGENTS.md. Worth repeating because it is counter-intuitive: **"Oil and Gas" is platforms, rigs, FPSOs, drilling units and well stimulation vessels, not tankers** — tankers are in "Commercial". The groupings were "aggregated to suit the needs of the WBG Offshore Wind Development Program".
- **No citation string is published.** The page gives no suggested citation, no DOI and no recommended-citation field, so attribution rests on CC BY 4.0 plus the two sentences it does give: the data "was obtained through a partnership with IMF", and "The data analysis was supported by the World Bank's ESMAP and PROBLUE programs." The entry's citation is built from those.
- **The magnitudes do not reconcile with a literal message count [D, computed 2026-12-04 from the built COGs].** The all-vessels grid holds 2,447,822,002 cells with mean 268,009 and maximum 65,468,393. The mean implies about 6.6e14 positions in total. The maximum implies one position every 3.0 seconds for the whole six-year window from a single 500 m cell. Both figures are far larger than a plausible tally of AIS messages. The producer documents no scale factor, and the GeoTIFFs carry no scale, offset or unit tag. Route interpolation in the IMF method explains part of the inflation, because one received position can paint many cells, but not its size. Resolution attempt: the page, `readme.txt` and `readme_ddh.txt` were all read and none mentions a scaling; the IMF working paper was not re-read for this question, so that avenue is open. The collection therefore presents the values as a **relative index of shipping intensity**, which is also how the producer's own sentence reads, tells readers to compare by ratio, and tells them not to quote an absolute total. Pixel values are published unchanged. Anyone revisiting this should start with the working paper's gridding section.
- **The IMF reference is author-year, not a working-paper number.** The page credits "IMF's World Seaborne Trade Monitoring System (Cerdeiro, Komaromi, Liu and Saeed, 2020)" and links the working paper; the string "WP/20/57" appears nowhere on it, so the registry citation no longer claims it.

## EMODnet Human Activities
- Publisher: EMODnet Human Activities (CETMAR, Cogea). WFS **[A]** https://ows.emodnet-humanactivities.eu/wfs (capabilities fetched 2026-12-03, 159 layers; AccessConstraints "NONE"). Portal https://emodnet.ec.europa.eu/en/human-activities states "Data are free and free of any restrictions" **[A]**.
- Layers **[A]**: `emodnet:windfarms` (points), `emodnet:windfarmspoly`, `emodnet:platforms` ("Offshore Installations", oil and gas points), `emodnet:pipelines` (lines), `emodnet:dredging`, etc. Wind farm sources include The Wind Power, WindEurope, and GEM's Global Wind Power Tracker. Cable layers skipped as instructed. All "updated every year".
- Wind farms record 8201070b-4b0b-4d54-8910-abcea5dce57f **[A]**: dateStamp 2026-07-13, dataset id `EMODnet_HA_Energy_WindFarms_20260710`; constraints: "No limitations on public access", "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/", "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is CETMAR." Licenses for platforms and pipelines records not individually read (**UNVERIFIED**; expect same).
- Vessel density: WMS layers `routedensity_01`, `_01avg`, `_01seasonal` only; portal unit "Number of routes per square km per month" **[A]**. Input data and license **UNVERIFIED**. Skip: Europe only, raster WMS, World Bank covers global.
- AIS join: wind farm polygons give "inside/near wind farm"; platforms give "near platform" (buffer 500 m safety zone). Europe only. Overlaps GEM wind data (EMODnet ingests it), so offshore wind coverage is better in GEM for global use, EMODnet for polygons in Europe.
- Fetch: WFS GetFeature, `outputFormat=application/json`, page with `startIndex` (server returns `next` links).
- Collections: `infrastructure/emodnet-wind-farms` (point+polygon, store as two collections or one with polygon preferred), `infrastructure/emodnet-oil-gas-installations` (point), tier 2.

### Build verification, 2026-12-03 (both collections built)

Both collections are built. The registry entries were corrected from the records.

- **Offshore installations record found and read [A]**: `ddbe3597-4e3f-4e74-8d31-947c4efef2e9`, located by a CSW `GetRecords` title search on the GeoNetwork at `https://ows.emodnet-humanactivities.eu/geonetwork/srv/eng/csw`. The portal search API `/geonetwork/srv/api/q` returns "Service not found"; use CSW. Its `gmd:otherConstraints` reads "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/" and "The data originator is Cogea Srl", with access constraint `otherRestrictions`. The earlier **UNVERIFIED** license note is settled: CC BY 4.0 confirmed per record, not inherited from the wind-farms record.
- **Dataset identifiers and vintages [A]**: wind farms `EMODnet_HA_Energy_WindFarms_20260710`, revision 2026-07-10; offshore installations `EMODnet_HA_OG_OffshoreInstallations_20240216`, revision 2024-02-16. The installations layer is therefore nearly two years older than the wind farms layer, which the registry `release` fields now say.
- **Paging is not needed.** Every layer used here returns under 2,000 features in one `GetFeature` call, and `numberMatched` equals `numberReturned`. `tools/eunat.py: wfs_pages` sorts by `cleabs`, which this service does not publish, so `tools/emodnet_ha.py: fetch` asks for one page and fails loudly if the service ever reports more matches than it returns.
- **Registry `source_cache` was wrong** on both entries: it held `sources/<id>/`, which `marcommon.source_dir` joins under `sources/` again. Corrected to a bare directory name.
- **The two wind-farm layers are not two views of one set.** 631 points and 600 polygons, and only 5 `name` plus `country` pairs occur in both, which matches the record's wording "points and/or (where available) polygons". The collection therefore joins both layers in one table with a `geom_kind` column and an `also_in_other_layer` flag.
- **Wind-farm schema [A]** (GeoJSON output, which carries one column more than `DescribeFeatureType`): `name`, `country`, `n_turbines`, `power_mw`, `status`, `type_inst`, `updateyear`, `year`, `dist_coast`, `notes`, plus `area_sqkm`, `shape_leng` and `shape_area` on the polygon layer. `name` is missing from `DescribeFeatureType` but present in the data: read a real feature, not only the schema document. `status` values present: Planned 901, Production 199, Approved 71, Dismantled 31, Construction 26, Test site 3. `type_inst`: Grounded, Floating. Rows for Malta and Romania appear although the record's country list omits them.
- **Installations schema [A]**: `platformid`, `name`, `country`, `current_status`, `category`, `function`, `operator`, `location_blocks`, `primary_production`, `weight_sub`, `weight_top`, `valid_from`, `water_depth`, `coast_dist`, `remarks`. Two attributes the record's abstract lists, `production_start` and `valid_to`, are **empty in every one of the 1,617 rows**, so the collection omits them. `category` mixes an OSPAR title-case vocabulary with one provider's upper case, so the collection adds a derived `structure_class`. `water_depth` is 0 on 529 rows, which means "not stated".
- **No per-feed provenance column exists** in either layer, so the planned "by-source-feed" style in `docs/research/styles-plan.md` cannot be built. The wind-farms set ships by-status, by-capacity, by-country, by-foundation-type and monochrome instead.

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

### Built 2026-12-03: corrections and additions from the build **[A]**

- **Platforms schema is five columns, not the rich one assumed.** `Platforms.gdb.zip` (7,317 points, NAD27 confirmed) carries only `STRUCTURE_NUMBER`, `COMPLEX_ID_NUM`, `STRUCTURE_NAME`, `INSTALL_DATE`, `REMOVAL_DATE`. No structure type, no status, no water depth. `docs/research/styles-plan.md` proposed by-structure-type, by-status, by-install-era, by-water-depth and monochrome; only install era and a status derived from `REMOVAL_DATE` were available from the mapping file.
- **Fix: join BSEE's Platform Structures table.** `https://www.data.bsee.gov/Platform/Files/platstrufixed.zip` **[A]** (fixed-width, 7,092 records, modified 2026-12-01) carries `Structure Type Code`, `Major Structure Flag`, deck / slot / completion counts and the OCS `Area Code` + `Block Number`. Its layout is published at `https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures` **[A]** and its code lists (14 structure types, 69 OCS areas) at `...?page=platformStructuresFields` **[A]**. Joined on `COMPLEX_ID_NUM` + `STRUCTURE_NUMBER`; 232 of 7,317 points find no record, and those same 232 are the rows with no install date. The delimited variant `platstrudelimit.zip` returns a 404 page: **verified negative**.
- **No water depth anywhere in these files.** BSEE publishes water depth through its Offshore Statistics by Water Depth online query, not as a per-structure column. The planned by-water-depth style is therefore impossible from this source and was replaced by by-complex-size and by-major-structure-flag.
- **Pipelines code lists are fully attested.** `ppl_arcs_meta.html` **[A]** carries `Enumerated_Domain` blocks for `STATUS_CODE` (15), `PROD_CODE` (43), `PPL_SIZE_CODE` (64) and `APRV_CODE` (4), so no decode in that collection is guessed. Some definitions are truncated by BSEE at its own column width and end mid-word. December file: 15,592 segments against the 15,480 the (March-dated) metadata states; 2,938 active, so the file is two-thirds historic. `PROD_CODE` includes umbilicals, power and communications cables, protective casings and tow routes, so not every row is a pipeline.
- **`SEG_LENGTH` is the federal portion only**, stopping at the seaward edge of the state territorial sea: 74,912 km against 78,026 km of drawn geometry.
- **Datum shift measured, not quoted.** NAD27 to CRS84 moves platform points 0.7-30.0 m (median 12.9) and pipeline centroids 0.7-30.2 m (median 10.2), using PROJ 9.6.2's best available operation for the Gulf OCS.
- **License wording corrected.** The registry paraphrased the Access_Constraints; the actual sentence is "The data was developed within the U.S. Government; no proprietary rights may be attached to them nor may they be sold to the U.S. Government as part of any procurement of ADP products or services."
- **DuckDB spatial caveat for the recipes.** In duckdb-spatial as shipped with DuckDB 1.4/1.5, `ST_Distance_Spheroid` and `ST_Length_Spheroid` return NaN and `ST_DWithin_Spheroid` is consequently useless, and `ST_Distance_Sphere` accepts points only. Point-to-line proximity recipes in this catalog therefore project to a local CRS (EPSG:32615 for the Gulf) and point-to-point ones use `ST_Distance_Sphere` behind a `bbox` prefilter.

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
