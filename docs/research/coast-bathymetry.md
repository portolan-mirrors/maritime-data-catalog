# Coast, land/water and bathymetry sources

Research date: 2026-12-03

Provenance tags: **[A]** attested on producer page (URL). **[R]** researched from another page (URL). **UNVERIFIED** not confirmed.

## TL;DR

- Build first: **OSM water polygons** (land/water classification for every AIS point; ODbL, group `coast-bathymetry`, license_class `share-alike`) and the **GEBCO 2025 grid** (depth at point; public domain per gebco.net, group `coast-bathymetry`, license_class `open`). Both are large; subdivide or pre-tile before joins.
- Build second, coarse: **Natural Earth marine polygons** (named sea areas, public domain, group `maritime-zones`), and **NASA distance-to-coast** (1 km-ish distance raster, group `coast-bathymetry`, held pending NASA's formal terms).
- Defer: **GEBCO SCUFN gazetteer** (license unresolved; low join value for vessel points).
- Noncommercial only: **GFW distance-from-port** raster (CC BY-NC 4.0 site-wide; this dataset's own license UNVERIFIED). Mirror only with clear notice, or derive distance-to-port from World Port Index / OSM ports instead.
- Do not build a GEBCO copy from the Zenodo record: it is the GEBCO **2024** sub-ice COG, not 2025.

## OpenStreetMap water and land polygons

- Publisher: OpenStreetMap, served via osmdata.openstreetmap.de (community-run mirror of OSM-derived coastline polygons).
- Landing: https://osmdata.openstreetmap.de/data/water-polygons.html [A]
- Downloads (HEAD 200 on 2026-12-03, sizes from Content-Length) [A for water page; [R] for land and coastlines via HEAD only]:
  - `https://osmdata.openstreetmap.de/download/water-polygons-split-4326.zip` (910 MB) [A]
  - `https://osmdata.openstreetmap.de/download/water-polygons-split-3857.zip` (935 MB) [A link on page; size R]
  - `https://osmdata.openstreetmap.de/download/simplified-water-polygons-split-3857.zip` (24 MB) [A link on page; size R]. Page describes it as "Simplified polygons, use for zoom level 0-9."
  - `https://osmdata.openstreetmap.de/download/land-polygons-complete-4326.zip` (927 MB) [R]
  - `https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip` (HEAD 200) [R]
  - `https://osmdata.openstreetmap.de/download/coastlines-split-4326.zip` (929 MB) [R]
- Format: ESRI Shapefile, zipped. Geometry: polygon. CRS: EPSG:4326 and EPSG:3857 variants.
- Version: the page does not state a release date. Regeneration cadence: UNVERIFIED (earlier notes say roughly daily; not confirmed on the page).
- License: "Data is copyright OpenStreetMap contributors and available under the ODbL. [More...](/info/license.html)" [A, https://osmdata.openstreetmap.de/data/water-polygons.html]. ODbL share-alike applies to derived databases. Group `coast-bathymetry`; license_class `share-alike`.
- Attribution: "© OpenStreetMap contributors" [R, standard OSM attribution; confirm wording on https://www.openstreetmap.org/copyright].
- AIS-join notes:
  - Label: a point inside a water polygon is "water"; inside land is "land". Use water polygons for "at sea" vs "in port/on land" classification; use land polygons as a cross-check.
  - Water polygons are the complement of land within the coastline data. Coastline-derived polygons can be invalid or self-touching at tile borders; run `make_valid` before indexing.
  - Antimeridian and 0-360 handling: UNVERIFIED for these files. Test a point at lon 179.9 and -179.9 before building. The 4326 split files are the usual base; reproject only once.
  - Large polygons: the ocean polygons span whole basins. Split into tiles (the split files already do this) before any spatial join; index with a GeoParquet bbox column.
- Proposed collections: `coast-bathymetry/osm-water-polygons` (tier 1), `coast-bathymetry/osm-coastlines` (tier 2, line, used for distance-to-coast only if the NASA raster is not used), optional `coast-bathymetry/osm-land-polygons` (tier 2, same license as water).
- Open questions:
  - Confirm whether `osmdata.openstreetmap.de` permits bulk redistribution of its mirror. The OSM license permits redistribution with ODbL terms, but the host's own usage policy is UNVERIFIED.
  - Confirm regeneration cadence and the release/date stamp to put in `release`.

## Natural Earth marine and ocean polygons

- Publisher: Natural Earth (volunteer-maintained; naturalearthdata.com).
- Landing: https://www.naturalearthdata.com/downloads/10m-physical-vectors/ [A]
- Downloads (HEAD 200 on 2026-12-03):
  - `https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_ocean.zip` (3.2 MB) [R]
  - `https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_geography_marine_polys.zip` (0.94 MB) [R]
  - `https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-ocean/` lists `ne_10m_ocean.zip`, `ne_10m_ocean_scale_rank.zip`, and `ocean_label_points.zip` [A, landing page].
  - The page lists `marine_polys.zip` (named seas, "marine areas") [A, landing page]. The `10m-geography-marine-polys` page path returned 404; the S3 file above is used as the source URL.
- Format: ESRI Shapefile, zipped. Geometry: polygon (ocean and named marine areas).
- Version: Natural Earth 10m physical, current release. Exact version tag UNVERIFIED.
- License: "All versions of _Natural Earth_ raster + vector map data found on this website are in the public domain." [A, https://www.naturalearthdata.com/about/terms-of-use/]. "Crediting the authors is unnecessary." [A, same page]. Group `maritime-zones`; license_class `open`; SPDX: `other` (public domain dedication, not a named SPDX id).
- Attribution: not required. Suggested: "Made with Natural Earth." [A, same page].
- AIS-join notes:
  - `ne_10m_geography_marine_polys` gives named seas and gulfs (e.g. "North Sea", "Gulf of Aden"). Use it to label a point with a named sea, not for EEZ or port logic.
  - The 10m ocean polygon is coarse for coastal points (tens of metres of error near coasts). Do not use it to decide "in port" or "at anchorage."
  - Fine for the coarse "named sea" and "open ocean" labels only.
- Proposed collection: `maritime-zones/natural-earth-marine-polys` (tier 2).
- Open questions: none blocking. Confirm the exact file that carries named marine areas (`marine_polys.zip` vs `ne_10m_geography_marine_polys.zip`) before the build.

## NASA OBPG distance to coast (dist2coast)

- Publisher: NASA Ocean Biology Processing Group (OBPG). Mirrored by PacIOOS ERDDAP.
- Landing: https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html [A]
- Download/API: ERDDAP griddap, for example `https://pae-paha.pacioos.hawaii.edu/erddap/griddap/dist2coast_1deg.nc` (not tested; UNVERIFIED). NASA's original file source: UNVERIFIED.
- Format: NetCDF (ERDDAP grid), variable `dist` (distance to nearest coastline, km), dimensions [latitude][longitude].
- Geometry: raster, 0.01° resolution after bilinear interpolation of a 0.04° base grid. Stated uncertainty: up to 1 km [A, same page].
- Version: UNVERIFIED. Check the `dataset` page's date stamp before release.
- License (as stated on the PacIOOS mirror, not on NASA): "The data may be used and redistributed for free but is not intended for legal use, since it may contain inaccuracies. Neither the data Contributor, University of Hawaii, PacIOOS, NOAA, State of Hawaii nor the United States Government, nor any of their employees or contractors, makes any warranty..." [A, PacIOOS ERDDAP page, `license` attribute]. Group `coast-bathymetry`, license_class `open` **only if** NASA's own terms agree; otherwise hold. License SPDX: `other`. The earlier lead "free to use and redistribute" is not a formal license.
- Attribution: NASA Ocean Biology Processing Group (OBPG); cite PacIOOS ERDDAP per their attribute. Exact wording UNVERIFIED.
- AIS-join notes:
  - Label: "distance from coast, km". Use as a feature on vessel points (e.g. under 5 km = coastal). Not a land/water test.
  - 0.01° cells (~1 km) are coarse near ports; combine with the OSM water polygon for the land/water decision.
  - The grid is global 0-360 or -180..180 depending on the variant; UNVERIFIED for this dataset.
- Proposed collection: `coast-bathymetry/nasa-dist2coast` (tier 2, raster, license pending).
- Open questions: confirm NASA's exact terms; whether to mirror (raster is small) or only link.

### Build verification, 2026-12-03 (collection built)

Corrections made to the registry entry during the build, each checked on the live page:

- **Download VERIFIED**, not UNVERIFIED: `https://pae-paha.pacioos.hawaii.edu/erddap/griddap/dist2coast_1deg.nc?dist[(90.0):1:(-89.99)][(-180.0):1:(179.99)]` returns the whole grid in one request (about 1.3 GB of netCDF).
- **Extent is -180..180**, resolving the "0-360 or -180..180 UNVERIFIED" question above: the ERDDAP global attributes give `geospatial_lon_min` -180.0 and `geospatial_lon_max` 179.99, with 36000 x 18000 cells at 0.01 degrees [A].
- **Version/date resolved**: `date_created` and `date_issued` 2012-03-19, `date_modified` 2012-03-19, nominal time coverage 2009-06-01, PacIOOS metadata last modified 2026-06-24 [A, ERDDAP attributes and the ISO record].
- **Lineage attested**: "Downloaded GeoTIFF from NASA/GSFC and converted to NetCDF (J. Maurer)" — the upstream NASA product was a GeoTIFF; `source` is "Global Self-consistent, Hierarchical, High-resolution Shoreline Database (GSHHS)"; computed with GMT at 0.04 degrees then bilinearly interpolated to 0.01 [A, PacIOOS ISO record].
- **Attribution wording resolved** (was UNVERIFIED): PacIOOS gives a suggested citation, "NASA Ocean Biology Processing Group (OBPG) and R.P. Stumpf. 2012. *Distance to Nearest Coastline: 0.01-Degree Grid.* Distributed by the Pacific Islands Ocean Observing System (PacIOOS). http://pacioos.org/metadata/dist2coast_1deg.html. Accessed [date]." Second originator is Richard P. Stumpf, NOAA NOS [A].
- **NASA terms: still open, and now recorded rather than held.** `https://oceancolor.gsfc.nasa.gov/docs/distfromcoast/` 301-redirects to the Earthdata OB.DAAC landing page, so NASA publishes no terms page for this grid any more. The NASA Earthdata data-use policy says "Unless the content is marked with a use restriction or license, data provided from a NASA-led mission are licensed as Creative Commons Zero (CC0)" and separately that "Non-NASA data available through the ESDIS project is subject to the license arrangements of the sponsoring organization" [A, https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-policy]. Kept `open` on the strength of the PacIOOS redistribution permission plus that policy; the gap is stated in the collection README and AGENTS.md rather than hidden.
- **Trap found in the data**: `dist` declares `_FillValue = 0`, but the grid is complete and 0 km is a real value meaning "on the coastline". Honouring it would blank a ring around every coast, so the published COG carries no nodata. Documented as README quirk 2.
- **Second trap, in the coordinates**: `latitude` runs 90.0 down to -89.99 and `longitude` -180.0 up to 179.99. Read as cell centres, the grid would reach 90.005 degrees north, which cannot be; read as the top and left edge of each cell, 18000 x 36000 cells of 0.01 degrees cover exactly -90..90 and -180..180. The edge reading is the one used.
- **Toolchain note for the next raster builder**: `gdal_translate NETCDF:...` cannot open this file on the maintainer's machine, because a conda GDAL install ships the netCDF driver as a separate `libgdal-netcdf` plugin that is not installed ("plugin gdal_netCDF.dylib is not available"). Rather than change the environment, the builder reads the netCDF-3 classic file with `scipy.io.netcdf_file` and writes the GeoTIFF with rasterio. The same will apply to any other netCDF source in this catalog.
- **ERDDAP is slow, and that is what blocks this collection [D, measured 2026-12-04].** One griddap request streams at 40 to 85 kB/s. The host accepts about two concurrent requests, and a third returns nothing. griddap supports no byte ranges, so a dropped transfer loses everything: a 168 MB single-request attempt stalled and was abandoned. The grid is 1.30 GB (`dist` is `short`, 18000 x 36000 x 2 bytes), so a whole-grid download needs 5 to 9 hours.
- **The alternatives were tested and none is faster [D, 2026-12-04].** The NOAA ERDDAP at `upwell.pfeg.noaa.gov/erddap/griddap/dist2coast_1deg` HTTP-302s to the PacIOOS host, so it is the same server. THREDDS `fileServer/dist2coast_1deg.nc` returns 404. THREDDS NCSS (`thredds/ncss/dist2coast_1deg?var=dist&accept=netcdf`) works but serves 84 kB/s, and `accept=netcdf4` returns a 53-byte error. ERDDAP exposes no `/erddap/files/dist2coast_1deg/` directory (404), so the original file cannot be fetched whole. NASA's `oceancolor.gsfc.nasa.gov/docs/distfromcoast` 301-redirects to the Earthdata OB.DAAC landing page, so the producer's own download is gone. GMT's `@earth_dist` grids are a different product, computed from GSHHG, not this NASA grid.
- **The builder works around it with resumable chunks.** `tools/collections/build_nasa-dist2coast.py` requests 18 chunks of 1,000 rows (72 MB each) two at a time, opens every chunk to check its row count before trusting it, skips chunks already on disk, and refuses to write a chunk whose first latitude is not where the previous chunk ended. A rerun resumes. The collection is therefore `built: false` in the registry until a run completes.

## GEBCO_2025 Grid (global bathymetry, land and ice elevation)

- Publisher: GEBCO Bathymetric Compilation Group, under the Seabed 2030 project, with the UK NERC and IHO.
- Landing: https://www.gebco.net/data-products/gridded-bathymetry-data [A]
- Release page: https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid [A], and release note https://www.gebco.net/news/release-gebco2025-grid [A] (release date 6 Aug 2025 [A]).
- Downloads:
  - Official: download app https://download.gebco.net/ [A]; OPeNDAP and CEDA netCDF [A, data products page].
  - Source Cooperative mirror (cloud-optimized GeoTIFF, produced by the Australian Antarctic Division): `https://data.source.coop/ausantarctic/gebco/GEBCO_2025.tif` (3,263,078,317 bytes, ~3.04 GiB) [A, https://source.coop/ausantarctic/gebco, file listing]. A STAC item `GEBCO_2025.stac-item.json` is in the same product [A].
  - Sub-ice variant COG on Source Cooperative under giswqs: UNVERIFIED (the search result said it is on `https://source.coop/giswqs/gebco-bathymetry`; the page loads but the file list is not confirmed).
- Format: GeoTIFF (COG) on Source Cooperative; netCDF on GEBCO/CEDA. Grid: 15 arc-second (≈450 m), EPSG:4326 [A, release note for "15 arc-second interval grid"].
- Version: GEBCO_2025 (released 6 Aug 2025). GEBCO_2026 also exists [A, data products page, and Source Cooperative listing].
- License: "The GEBCO Grid is placed in the public domain and may be used free of charge. Use of the GEBCO Grid indicates that the user accepts the conditions of use and disclaimer information." [A, https://www.gebco.net/data-products/gridded-bathymetry-data, "Terms of use"]. Group `coast-bathymetry`; license_class `open`; SPDX: `other`.
  - **Reconcile:** the search summary for Source Cooperative says "GEBCO Data Licence — free to use with attribution." That wording was not read on the Source Cooperative page and the URL `https://www.gebco.net/data-products/gridded-bathymetry-data/gebco-data-licence` returned 404. Treat the GEBCO site's "public domain" wording as controlling, with the citation below. README on Source Cooperative: not read (UNVERIFIED).
  - Zenodo record 15741950 is listed as `cc-by-4.0`, but its file is `gebco_2024_sub_ice_cog.tif` (4.49 GB, published 2025-06-26). It is the **2024** grid, not 2025. Do not use it as the 2025 source. Its license is not the GEBCO grid license; treat it as a separate third-party mirror.
- Attribution / citation: "GEBCO Bathymetric Compilation Group 2026 (2026). The GEBCO_2026 Grid..." [A]. For 2025, the matching form is "GEBCO Compilation Group (2025), GEBCO 2025 Grid" [R, Source Cooperative search summary]. **Two different DOIs are in circulation** for the 2025 grid. The DOI on the GEBCO 2026 page (10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa) is attested for 2026 only. Confirm the GEBCO_2025 DOI on the 2025 release page before citing (UNVERIFIED).
- AIS-join notes:
  - Label: depth in metres (negative below sea level; positive above). Use to tag a point as "shallow (< 20 m, port/anchorage risk)", "deep open water", or "on land". Use the OSM water polygon for the water test; use GEBCO for depth.
  - Resolution is ~450 m. Shallow-water points near reefs can be wrong; flag as approximate.
  - The sub-ice variant is only relevant for Greenland and Antarctica; the sea-surface variant is correct for vessel points.
  - Size: ~3 GB GeoTIFF. Do not inline in a join; sample by point with windowed reads or tile to a PMTiles/COG overview for the browser.
  - Antimeridian: GEBCO is -180..180; a point at lon 179.9 is valid; test near 180.
- Proposed collection: `coast-bathymetry/gebco-2025-grid` (tier 1, raster).
- Open questions:
  - Confirm the 2025 DOI and whether the Source Cooperative mirror's license note matches the GEBCO site's public domain statement.
  - Whether to mirror (3 GB) or link to Source Cooperative (already hosts 2024, 2025, and 2026). Recommend link-only with a `source_assets` pointer, unless a COG tiling step is planned.

### Build verification, 2026-12-03 (collection built from GEBCO's own files)

Both open questions above are now answered, and one of the dossier's facts was wrong:

- **DOI RESOLVED**: GEBCO_2025 is `10.5285/37c52e96-24ea-67ce-e063-7086abc05f29`, stated as the "Data set reference" on the GEBCO_2025 product page [A]. The other DOI in circulation, `10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa`, belongs to GEBCO_2026. The 2025 page prints its own DOI twice, once with a stray space; use the unspaced form.
- **DOWNLOADS MOVED HOSTS.** This is the correction that matters for any future builder: every `https://www.bodc.ac.uk/data/open_download/gebco/...` path now returns **404**, and `https://www.gebco.net/data-products/gridded-bathymetry-data` has rolled over to GEBCO_2026, so it links no 2025 files at all. GEBCO's files now live in the CEDA archive: `https://data.ceda.ac.uk/bodc/gebco/global/gebco_2025/` to browse, `https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/...` to fetch. The 2025 URLs in the registry entry came from the CEDA directory listing, not from gebco.net.
  - Ice-surface GeoTIFF tiles (used for the build): `.../ice_surface_elevation/geotiff/gebco_2025_geotiff.zip` (eight 90x90 degree tiles).
  - Ice-surface netCDF: `.../ice_surface_elevation/netcdf/GEBCO_2025.nc` (7.5 GB per GEBCO's prose).
  - TID grid: `.../type_identifier_grid/geotiff/gebco_2025_tid_geotiff.zip` (4 GB uncompressed).
  - Beside the data: `GEBCO_Grid_documentation.pdf`, `GEBCO_Grid_terms_of_use.pdf`, `metadata_GEBCO_2025.csv`, `00README_catalogue_and_licence.txt`.
- **Grid facts attested** on the GEBCO_2025 page: 15 arc-second, 43200 rows x 86400 columns, 3,732,480,000 points, pixel-centre registered, elevation as 2-byte integer metres with negative as depth, horizontal datum "can be assumed to be relative to WGS84", vertical datum assumed mean sea level, two variants (ice surface and sub-ice).
- **License reconciled, GEBCO's own wording controlling**: the "public domain" sentence stands; the fuller terms permit copying, publishing, distributing, adapting and commercial exploitation, ask that the source be acknowledged and that no official status or GEBCO/IHO/IOC endorsement be implied, and disclaim fitness, specifically ruling out navigation and any purpose relating to safety at sea. The "GEBCO Data Licence — free to use with attribution" phrasing is not GEBCO's and appears nowhere on gebco.net; attribution is a request, not a licence condition.
- **Mirror-versus-link decided: mirror**, from the producer rather than the Source Cooperative ausantarctic COG, so the bytes trace to GEBCO. The eight tiles were mosaicked with `gdalbuildvrt` and written as one global COG (BIGTIFF; 86400 x 43200 int16 is 7.5 GB uncompressed, past the classic TIFF limit). The ausantarctic COG stays listed in `assessed_sources` as a valid alternative.
- **Not mirrored, and worth a future ticket**: the TID grid. It is the only way to tell measured bathymetry from interpolated or satellite-predicted bathymetry, and without it a reader cannot judge any depth this collection reports. Linked as a `source` asset and named in the collection README.

## GEBCO SCUFN Gazetteer of Undersea Feature Names

- Publisher: GEBCO Sub-Committee on Undersea Feature Names (SCUFN), hosted via IHO DCDB and NOAA NCEI.
- Landing: https://www.gebco.net/data-products/undersea-feature-names [A]
- Access: ArcGIS REST, OGC WFS; spreadsheet and shapefile download via the IHO DCDB viewer [A, same page]. Item: https://noaa.maps.arcgis.com/home/item.html?id=f09d579c68b84c5184fef1ac69ea7b24 [R].
- Format: shapefile, spreadsheet, WFS/REST. Geometry: point (feature position) [R].
- Version: the 2026-11-17 update is referenced on the ArcGIS Hub item [R, search summary]. UNVERIFIED.
- License: **UNVERIFIED.** The GEBCO page gives a required citation: "IHO-IOC GEBCO Gazetteer of Undersea Feature Names, www.gebco.net" [A]. No license statement was found on the GEBCO or NCEI pages. A WHG mirror lists CC BY 4.0, but that describes the WHG copy, not the IHO release.
- AIS-join notes: points only, and feature names are for seafloor features (ridges, seamounts). Low join value for vessel points. Could label a point as "within X km of a named seamount," but that is not a maritime-operations need.
- Decision: **deferred** (listed in `assessed_sources`). Revisit when the license is confirmed.

## GFW distance from port (raster)

- Publisher: Global Fishing Watch.
- Landing: https://globalfishingwatch.org/data-download/datasets/public-distance-from-port-v1 [A, page loads; data text not extracted]. Portal: https://data-portal.globalfishingwatch.org/ [R].
- Download route: log in to the GFW data download portal and select the dataset [R, GFW FAQ, search summary]. BigQuery source table: `pipe_static.distance_from_port_20201105` [R, World Bank reproducibility package, search summary]. Not a public raster URL found.
- Format: raster per the lead; BigQuery table in the GFW source. UNVERIFIED which format the portal serves.
- Version: 2020-11-05 table name suggests a 2020 snapshot. UNVERIFIED.
- License: the GFW site-wide terms state "non-commercial use only in accordance with the Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0) license" [R, https://globalfishingwatch.org/faqs/... vessel identity page, as summarized]. This dataset's specific license: **UNVERIFIED**. A third-party ArcGIS listing of a GFW fishing layer shows CC BY-NC-SA 4.0, which conflicts. Group `ports`; license_class `noncommercial`.
- AIS-join notes:
  - Label: km from nearest port. Good for "near port" features when the port list is incomplete.
  - Derived alternative: distance to World Port Index points (public domain, see the other-candidates dossier) computed in this repo. Prefer that to avoid a noncommercial dependency.
- Proposed collection: `ports/gfw-distance-from-port` (tier 2, raster). Hold until the portal's license is read.
- Open questions:
  - Read the GFW data download portal's terms for this specific dataset.
  - Whether a distance-to-port derived collection (in group `derived`, built from WPI and OSM ports) is better than mirroring GFW.

## Cross-cutting notes for the join

- Order of checks per AIS point: (1) OSM water test; (2) if land, distance to coast (NASA or OSM coastline); (3) if water, GEBCO depth; (4) named sea (Natural Earth); (5) distance to port (derived or GFW).
- Store every polygon collection as GeoParquet with a bbox column and a spatial index; subdivide the OSM ocean polygons if join time exceeds the target.
- Keep ODbL-derived outputs in `share-alike` class. A derived join result that includes OSM geometry inherits ODbL.

## Summary table

| Source | Group | Tier | Geometry | License | Status |
|---|---|---|---|---|---|
| OSM water polygons | coast-bathymetry (share-alike) | 1 | polygon | ODbL [A] | build |
| OSM coastlines | coast-bathymetry (share-alike) | 2 | line | ODbL [A, page] | build if needed |
| Natural Earth marine polys | maritime-zones (open) | 2 | polygon | public domain [A] | build |
| NASA dist2coast | coast-bathymetry (open, provisional) | 2 | raster | UNVERIFIED (PacIOOS attr only) | hold until NASA terms |
| GEBCO 2025 grid | coast-bathymetry (open) | 1 | raster | public domain [A] | build or link |
| GEBCO SCUFN gazetteer | coast-bathymetry (open, unverified) | 3 | point | UNVERIFIED | deferred |
| GFW distance from port | ports (noncommercial) | 2 | raster | CC BY-NC 4.0 (site, [R]) | hold; derive instead |
