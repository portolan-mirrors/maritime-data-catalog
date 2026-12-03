# Research: submarine cables and landing points

Research date: 2026-12-03

Tags: **[A]** attested on producer page, **[R]** researched from another page, **UNVERIFIED**.

## TL;DR
- All collections go in group `infrastructure` (theme grouping); license_class is set per collection in the registry (noncommercial, open, share-alike).
- Build `infrastructure/telegeography-cables` (lines) and `infrastructure/telegeography-landing-points` (points). Best global coverage (735 cables, 1,929 landing points), but CC BY-NC-SA 3.0, license_class noncommercial, mirrored with notices. Share-alike applies to derived products.
- Build `infrastructure/noaa-submarine-cables-us`: US-only, NOAA OCM, public domain. Use this for US waters in any commercial-safe join.
- Build `infrastructure/emodnet-telecom-cables` and `infrastructure/emodnet-power-cables`: Europe, CC BY 4.0. Commercial-safe fallback for Europe.
- Build `infrastructure/osm-submarine-cables` (lines + landing stations) as the global ODbL alternative. Patchy, but the only global open option. license_class share-alike; keep it apart from other sources.
- Skip nothing outright. Do not merge sources into one layer; a derived "any cable within X m" label should be built per license group.

## TeleGeography Submarine Cable Map
- Publisher: TeleGeography. Landing: https://www.submarinecablemap.com/
- API (all returned HTTP 200 on 2026-12-03, Last-Modified 2026-11-18) **[A]**:
  - Cables: https://www.submarinecablemap.com/api/v3/cable/cable-geo.json (756 KB; 735 MultiLineString features; properties `id, name, color, feature_id, coordinates` where `coordinates` is a label point)
  - Landing points: https://www.submarinecablemap.com/api/v3/landing-point/landing-point-geo.json (362 KB; 1,929 Point features; properties `id, name, is_tbd`)
  - Per-cable detail: `/api/v3/cable/<id>.json` (name, length string e.g. "45,000 km", landing_points with country; fields for RFS/owners/URL are expected but only length+landing points were seen in the truncated read) and `/api/v3/cable/all.json` (id+name index). Landing-point detail at `/api/v3/landing-point/<id>.json` **UNVERIFIED**.
  - `/api/v3/landing-point-geo.json` (without the `landing-point/` segment) is a 1.4 KB stub, not the data.
- Format: GeoJSON, EPSG:4326. Cable lines are MultiLineString per cable (feature_id `<id>-N` suggests one feature per segment/part).
- License: the producer site and API give no license text; the website `/about` page returned nothing useful. The official GitHub repo (github.com/telegeography/www.submarinecablemap.com) now returns 404 **[R]**. Forks state **[R]** (https://github.com/stealthscooty/www.submarinecablemap.com): "Our map is made available under the following Creative Commons License: Attribution-NonCommercial-ShareAlike 3.0 Unported (CC BY-NC-SA 3.0)." Search snippets say TeleGeography's repo is no longer maintained. **Open question**: the license is unattested on a live producer page; email TeleGeography (or cite the archived README) before publishing.
- SPDX: CC-BY-NC-SA-3.0. License URL: https://creativecommons.org/licenses/by-nc-sa/3.0/
- Attribution (proposed, to confirm): "Submarine Cable Map data (c) TeleGeography, submarinecablemap.com, CC BY-NC-SA 3.0."
- Cadence: site updated frequently; API timestamp 2026-11-18. Re-fetch monthly, hash to detect change.
- AIS-join notes: label = near cable (buffer 500 m to 2 km; cable lines are schematic, not survey-accurate, so use a wide buffer and flag low confidence). Anchoring-near-cable risk is the use case. Lines can cross the antimeridian; check whether geometries use lon beyond +/-180 (Pacific cables) and split if needed. Lines are small (under 1 MB); no subdividing. Landing points are port-level locations, not exact station coordinates.
- Collections: `infrastructure/telegeography-cables` (tier 2), `infrastructure/telegeography-landing-points` (tier 2). Join cable metadata (RFS, owners, length) from per-cable JSON if licensing is the same.

## NOAA / MarineCadastre Submarine Cables (US)
- Publisher: NOAA Office for Coastal Management. InPort item 66190: https://www.fisheries.noaa.gov/inport/item/66190 **[R]**; hub page https://hub.marinecadastre.gov/datasets/submarine-cables.
- Download: https://marinecadastre.gov/downloads/data/mc/SubmarineCable.zip (HTTP 200, 8.0 MB, Last-Modified 2025-02-19) **[A]**. Also a hosted FeatureServer at https://coast.noaa.gov/arcgis/rest/services/Hosted/SubmarineCables/FeatureServer (hub item modified 2025-12-30 per hub search API; fields not read).
- Format: shapefile zip (also FeatureServer). Lines, NAD83 (EPSG:4269) in metadata; extent W -180 E 180 N 71.80 S -14.28.
- Content: commercial and research cables in US waters, mostly telecom, some power. Features through 2024-09-30; 10 m horizontal accuracy target; incomplete near EEZ limits and Pacific territories; recovered cables excluded. Sources: NOAA ENC/RNC, FCC, Notices to Mariners, NASCA, USACE, BOEM.
- License: no formal license; public domain via the hub's statement **[A]**: "As required by 17 U.S.C. 403, ... The information on government web pages is in the public domain and not subject to copyright protection within the United States unless specifically annotated otherwise (copyright may be held elsewhere)." Metadata note: "For coastal and ocean planning." Some sources (NASCA) may carry third-party rights: **UNVERIFIED**.
- Attribution: "NOAA Office for Coastal Management (OCM), Submarine Cables, MarineCadastre.gov."
- Cadence: annual.
- AIS-join: higher-accuracy near-cable label for US waters; can validate TeleGeography lines. Reproject to EPSG:4326 (NAD83 to WGS84 shift is negligible here). Small; no subdividing. A second, older NOAA product, "NOAA Charted Submarine Cables" (InPort 57238, from 2010 ENCs), is superseded; skip.
- Collection: `infrastructure/noaa-submarine-cables-us` (tier 1 for US; the pipeline/platform sibling themes are covered by another agent).

## EMODnet Human Activities cables (Europe)
- Publisher: EMODnet Human Activities; data originator Cogea Srl, with national providers (BSH, Shom, NVE, CICA, Malta, UK OGA).
- Telecom record **[A]**: https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de. Power record **[A]**: https://emodnet.ec.europa.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc.
- License text on both **[A]**: "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/" and "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is Cogea Srl." Access constraint: "No limitations on public access". Revised 2026-11-02. Update: "every year".
- WFS (GetCapabilities read 2026-12-03) **[A]**: https://ows.emodnet-humanactivities.eu/wfs. Telecom layers: `emodnet:bshcontiscables` (DE), `cicacables` (ES), `shomcables` (FR), `sigcables` (FR), `maltacables` (MT), `ukfibrecables` (UK). Power layers: `emodnet:pcablesbshcontis` (DE), `pcablesshom` (FR), `pcablesnve` (NO). Dutch telecom was removed from the set (per earlier notes; HubOcean lists "Telecommunication Cables - NL Rijkswaterstaat" separately **[R]**).
- Format: WFS, request outputFormat=application/json or SHAPE-ZIP. Lines, EPSG:4326. Per-country layers have differing schemas: merge with a common schema and keep a `source_layer` column.
- Coverage is partial (national providers only), so absence of a feature is not absence of a cable.
- AIS-join: near-cable label in European waters, actual routes (more accurate than TeleGeography schematics). Small; no subdividing.
- Collections: `infrastructure/emodnet-telecom-cables` (tier 2), `infrastructure/emodnet-power-cables` (tier 2). A schematic-route EMODnet dataset exists (data.europa.eu `emodnet_human_activities_cables_schematic`) **[R]**; skip, TeleGeography is better globally.
- Open question: the sibling theme agent for wind farms/pipelines may mirror the same WFS; share a downloader.

### Build verification, 2026-12-03 (both collections built)

Both collections are built. The shared downloader is `tools/emodnet_ha.py`, which the wind-farms
and offshore-installations builders use as well, so the open question above is settled.

- **Layer names and counts confirmed live [A].** Telecom: `bshcontiscables` 28, `cicacables` 29,
  `shomcables` 603, `sigcables` 60, `maltacables` 6, `ukfibrecables` 30, total 756. Power:
  `pcablesbshcontis` 89, `pcablesshom` 142, `pcablesnve` 918, total 1,149.
- **Dataset identifiers [A]**: `EMODnet_HA_Cables_Telecommunication_20261102` and
  `EMODnet_HA_Cables_Power_20261102`, record `dateStamp` 2026-11-04. The shapefile attachments the
  records link are still named `..._20230628.zip`, so **the WFS is fresher than the producer's own
  download** and is what the builds read. Both records' `gmd:otherConstraints` re-read 2026-12-03
  and confirmed CC BY 4.0, originator Cogea Srl, access constraint `otherRestrictions`.
- **The power record's canonical host** is `ows.emodnet-humanactivities.eu`, not
  `emodnet.ec.europa.eu`; the registry `source_page` was corrected.
- **Per-layer schemas [A]**, all read from real features (the GeoJSON output carries `name` and
  `location` columns that `DescribeFeatureType` omits):
  - `bshcontiscables` / `pcablesbshcontis`: `featureid`, `featurespe`, `status`, `featuretyp`,
    `name_`, `uuid`, `shape_leng`.
  - `cicacables`: `length`, `name`, `location` only. Its `name` is a Spanish category, not a cable
    name: "CABLES DE TELEFONO ABANDONADOS" (17) or "OPERATIVOS" (12).
  - `shomcables` / `pcablesshom`: `catcbl`, `status`, `inspireid` only. No name.
  - `sigcables`: `name`, `sgc_id`, `status`, `inst_year`, `dism_year`, `length`, `location`.
  - `maltacables`: `name` only.
  - `ukfibrecables`: 17 columns including `pipe_name`, `desc_`, `fluid`, `status`, `operator`,
    `diameter`, dates. `exposed` and `untrenched` are empty on every row.
  - `pcablesnve`: 19 SOSI columns including `navn`, `eier`, `spenning_k` (kV), `nettnivaa`,
    `driftsatta`, `lokalid`. Extract date `datauttaks` is 2020-06-16 on every row.
- **Two status code lists stay undecoded.** Shom publishes `status` = `4` on 330 telecom rows and
  one power row, and `catcbl` = 0 or 4 (telecom) and 1 (power); SIGCables publishes `status` = 1 or
  2. IHO S-57 Appendix A defines `STATUS` and `CATCBL` with the same acronyms, but neither provider
  states that it follows it, and the telecom `catcbl` values do not read sensibly under it
  (S-57 `CATCBL` 4 is a mooring cable). Both collections group them as
  "coded, not documented" rather than guess. **This is the main open gap on these two collections.**
- **The UK telecom layer is not only telecom.** `fluid` is `FIBRE` on all 30 rows, but several
  `pipe_name` values read "... POWER CABLE ..." or "... UMBILICAL", so the UK rows are platform
  service cables more than carrier trunk cables.
- **The French extracts are global.** `shomcables` spans -178.2 to 179.0 degrees of longitude and
  `sigcables` reaches -64.5 to 57.4, because Shom and Orange include the French overseas
  territories. No single feature spans more than 180 degrees, so nothing crosses the antimeridian
  and no splitting was needed, but **both collection bboxes are near-global**, which a thumbnail
  step must handle.
- **Line-only, so the legend fix was built.** Each collection also publishes an `-endpoints`
  GeoParquet and PMTiles pair holding the first and last vertex of every route (1,512 telecom and
  2,298 power points), and every style draws lines plus those circles so the Portolan browser can
  derive a legend. The endpoints are route ends, not producer-published landing points, and the
  docs say so.
- **No provider publishes a positional accuracy.** `n_vertices` is the only proxy: 270 telecom
  routes have under 10 vertices, and one UK route has zero length because its two vertices share a
  coordinate. `source_length` from CICA and SIGCables carries no stated unit and the two scales
  disagree, so it is kept as text and a geodesic `length_km` is derived instead.

## OpenStreetMap submarine cables and landing stations
- ODbL. Taginfo counts on 2026-12-03 **[R]** (taginfo.openstreetmap.org): `communication=line` 15,781 (15,521 ways); `power=cable` 191,492 (mostly land); `seamark:type=cable_submarine` 8,779; `seamark:type=cable_area` 137; `telecom=cable_landing_station` 61. `location=underwater` is the filter for submarine telecom/power.
- Landing stations: `telecom=cable_landing_station` is a tiny, proposal-level tag (61 features); expect poor coverage.
- Build: extract from a planet/Geofabrik pbf with osmium tags-filter (`w/communication=line`, `w/power=cable`, `w/seamark:type=cable_submarine`, `nwr/telecom=cable_landing_station`), keep only `location=underwater` or seamark types, ogr2ogr to GeoParquet. Or Overpass for a quick prototype.
- Attribution: "(c) OpenStreetMap contributors, ODbL 1.0." License URL https://opendatacommons.org/licenses/odbl/1-0/
- AIS-join: seamark cables mostly mark cable corridors (charted warning areas); cable_area polygons (137) are useful as "do not anchor" polygons. Quality is inconsistent; label with low confidence.
- Collections: `infrastructure/osm-submarine-cables` (tier 2), `infrastructure/osm-cable-areas` (tier 3, 137 polygons). Landing stations folded into the first as a point layer, or tier 3 and skipped.

## Assessed and not proposed
- Cable-area/charted features via NOAA ENC Direct (portal.midatlanticocean.org mirror): superseded by the OCM product above.
- Infrapedia, Greg's Cable Map, ITU cable data: not checked; likely restricted. **UNVERIFIED**.
