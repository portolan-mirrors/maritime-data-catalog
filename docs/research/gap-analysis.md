# Gap analysis: additions and cuts to the draft registry

Written 2026-12-03 by a research agent, after the nine dossiers and
registry drafts landed. Verification method: live `curl -I`, ArcGIS and
WFS `GetCapabilities`, and taginfo API calls where possible (marked
**verified live 2026-12-03**); WebFetch/WebSearch otherwise (marked
**[R]**). Everything here still follows the dossier rule: a builder must
re-verify on the source page before relying on a claim.

## 0. Finding that affects the existing plan

**NGA msi.nga.mil is 503 from the maintainer's own network too.** Four
endpoints tested 2026-12-03 — `/api/publications/world-port-index`,
`/api/publications/asam`, `/api/publications/ngalol/lights-buoys`,
`/api/publications/ngalol/radio-navaids` — all returned **HTTP 503**
with an NGA apology page (not 404). HANDOFF's "check from a US network"
hypothesis is wrong: the API is down or blocking site-wide, not
geo-fenced. Tier 1 `ports/nga-world-port-index` and
`maritime-security/nga-asam` are both blocked on this. Mitigations: the
NGA WPI viewer offers csv/gpkg/json/shp/fgdb when the site is up
**[R]**; third-party WPI copies exist (NASA Harvest Portal
GeoJSON/SHP, geodataviewer) but are stale; for ASAM, the
`hrbrmstr/asam` R package and Wayback snapshots are the fallback already
noted in the dossier. Retry msi.nga.mil periodically.

## 1. Ranked additions (best first)

### 1. `derived/mmsi-mid-flag-states` — non-spatial reference table

- Source: ITU-R Recommendation M.585-10 Annex (MID allocation),
  `https://www.itu.int/dms_pubrec/itu-r/rec/m/R-REC-M.585-10-202604-I!!PDF-E.pdf`;
  consolidated ITU MARS "Table 3"
  `https://itu.int/ITU-R/terrestrial/mars/help/table-3.pdf`; USCG NAVCEN
  mirror `https://navcen.uscg.gov/maritime-identification-digits`
  (US federal, public domain).
- License: ITU publication terms are restrictive for the document; the
  MID→country mapping is a factual table republished by USCG (public
  domain). Build from the NAVCEN/USCG table and cite ITU M.585.
  `license_class: open` (with that caveat).
- Format: CSV/Parquet, ~250 rows, non-spatial. Size: KB.
- Join role: turns the first three digits of every AIS MMSI into a flag
  state — the cheapest high-value enrichment in the catalog.
- Tier 1. Confidence: source documents exist and are linked from
  ITU/USCG **[R]**; NAVCEN returned 403 to automated fetch, so
  transcribe from the ITU PDF and verify counts by hand.

**Corrected at build time, 2026-12-04** (`tools/collections/build_mmsi-mid-flag-states.py`):

- **NAVCEN is 403 to everything**, re-verified on
  `/maritime-identification-digits` and
  `/maritime-mobile-service-identity`, with curl (catalog client string and
  default) and with WebFetch. No Wayback capture of the path exists.
- **ITU-R M.585-10 contains no MID table.** The PDF was downloaded
  (447,277 bytes) and read: it defines the MMSI formats and refers the reader
  to the Preface of ITU List VIIA and to RR No. 19 Section VI for the
  allocations. The MARS `table-3.pdf` (15,026 bytes) is a list of
  abbreviations and symbols, not MIDs. Both fallbacks in this item are wrong.
- **The allocation table is a live ITU database**, served at
  <https://www.itu.int/gladapp/Allocation/MIDs> and embedded in an iframe by
  the ITU's own [Table of Maritime Identification
  Digits](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx). That
  is what the builder reads: first-party and current.
- **"~250 rows" was low.** 249 GLAD rows expand to **294** allocations
  (a GLAD row lists every MID of one administration), covering **292**
  distinct MIDs and **231** ISO 3166-1 alpha-3 codes.
- **Row count cross-checked**, as this item asked: the English Wikipedia MID
  article yields 236 MIDs, every one of which is in the table, and the table
  holds 56 more. No MID exists in Wikipedia and not in GLAD.
- **`license_class: open` now rests on one leg only** — the "table of facts"
  argument — because the US-federal-work leg is gone and ITU asserts
  copyright over its website materials. Raised as open decision 4 in
  [HANDOFF.md](../HANDOFF.md).
- MID **306** is allocated to three Netherlands Caribbean territories at once,
  so `mid` is not a primary key. The published table carries
  `administrations_for_mid` so a consumer can refuse to multiply rows.

### 2. `ports/un-locode`

- Named in AGENTS.md's ports group but **absent from the registry**; the
  ports dossier deferred it ("the value is the code, which WPI and
  PortWatch already carry"). That misses the main join: **AIS Message 5
  carries a free-text destination field that is very often a UN/LOCODE**
  (e.g. `NLRTM`), so a LOCODE→coordinate table is what resolves declared
  destinations, not just an alternate key.
- Sources: UNECE `https://unlocode.unece.org/publications`
  (csv/txt/mdb); coordinates-improved mirror
  `https://github.com/cristan/improved-un-locodes` —
  `code-list-improved.csv` has coordinates for **98.7%** of locations vs
  ~80% official, plus `parents.csv` and 670k+ aliases
  **[R, repo README]**.
- License: UNECE's own terms conflict (site terms say personal,
  non-commercial, no redistribution; the UN/CEFACT footer says
  CC BY 4.0) — **unresolved, ask UNECE**. The improved mirror is
  explicitly mixed: UN/LOCODE CC BY 4.0, Nominatim/OSM ODbL, Wikidata
  CC0 → build from the mirror and class the collection
  **`share-alike`**.
- Format: CSV → GeoParquet points, ~110k rows, a few MB.
- Join role: resolve an AIS declared destination to a location;
  crosswalk WPI / PortWatch / OSM port records.
- Tier 1. Confidence: mirror verified **[R]**; the official license
  needs a written answer.

**Corrected at build time, 2026-12-04** (`tools/collections/build_un-locode.py`):

- **The raw paths are under `data/`**, not the repo root:
  `.../main/data/code-list-improved.csv`. The registry's href 404'd.
- **"~110k rows" is 116,095**, of which **114,596** carry a coordinate. The
  mirror's **98.7%** claim is confirmed by counting: 98.71%. **17,531** rows
  carry UNECE's maritime-port function.
- **Three source columns are undocumented** by the mirror's
  `datapackage.json`, which does not cover `code-list-improved.csv` at all:
  `Source`, `Distance` and `CoordinatesDecimal`. Their meanings were read off
  the mirror's own
  [`generate-improved-coordinates.js`](https://github.com/cristan/improved-un-locodes/blob/main/scripts/analyze-and-improve/generate-improved-coordinates.js)
  and are cited to it in `table:columns`: `Source` says where the coordinate
  came from (UNECE / Nominatim URL / Wikidata URL / another UN/LOCODE / none),
  and `Distance` is the rounded km disagreement between the chosen coordinate
  and the alternative compared against, with four distinct `N/A (...)`
  sentinels that the builder preserves in `coordinate_note`.
- **The improved file overwrites UNECE's `Coordinates`** with the DDMM form of
  whichever coordinate it finally chose, so on 25,474 rows that field is *not*
  UNECE's published position. UNECE's original survives only in
  `data/code-list.csv`. This is not stated anywhere in the mirror's docs.
- **`share-alike` is correct and load-bearing.** The mirror's README says
  outright that `code-list-improved.csv` "contains coordinates from
  [Nominatim], so that file is shared under ODbL 1.0". 24,178 rows carry OSM
  coordinates; the collection publishes `coordinate_source` so a consumer can
  drop exactly those rows and escape the obligation, and the README states
  what that costs.
- **The UNECE conflict is confirmed in UNECE's own words**, via the mirror's
  [`ATTRIBUTION.txt`](https://github.com/cristan/improved-un-locodes/blob/main/ATTRIBUTION.txt):
  the site terms allow "personal, non-commercial use without any right to
  resell or redistribute or to create derivative works", the footer of the same
  site says "All UN/CEFACT standards are free to use under CC By 4.0 license",
  and the mirror "could not establish which applies to the code list". Still
  unresolved; still needs a written answer from UNECE.
- **Two mirror lookups have duplicate keys** and would have multiplied rows:
  `parents.csv` records more than one parent for 63 LOCODEs, and
  `subdivision-codes.csv` carries two names for `MA-KES`. The builder collapses
  each to one row per key keeping every value, and asserts the join does not
  change the row count.
- `XZ` ("Installations in International Waters", 46 rows, named offshore oil
  and gas fields) is a UN/LOCODE country code that ISO 3166 does not define, so
  those rows have no `iso3`. UNECE's function codes `8` (inland water
  transport) and `A` (Special Economic Zone) do not occur in this release.
- The **670k+ alias** claim was not used: `aliases-improved.csv` is 17 MB and a
  name-alias table is a separate collection if it is wanted at all.

### 3. `fisheries/ices-statistical-areas` (+ `ices-statistical-rectangles`)

- Flagged "not researched, needs an owner" in `other-candidates.md` and
  never entered the registry — the biggest hole in `fisheries`: FAO
  Major Area 27 (the whole NE Atlantic) is one undivided polygon while
  every European fishery statistic is reported by ICES division and
  rectangle.
- Source: `https://gis.ices.dk/shapefiles/ICES_areas.zip` —
  **verified live: HTTP 200, 14,890,688 bytes, Last-Modified
  2025-05-05**. Rectangles:
  `https://gis.ices.dk/shapefiles/ICES_StatRec_mapto_ICES_Areas.zip` —
  **HTTP 200, 582,956 bytes, 2025-05-05**. Metadata:
  `https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb`
  (EPSG:4326 shapefile, OGC services).
- License: "available under the terms of the ICES Data Policy"
  (`https://ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx`)
  — not an SPDX license. Class `open` provisionally; confirm with
  accessions@ices.dk. EMODnet also serves `emodnet:icesareas` under
  CC BY 4.0 — a cleaner-licensed fallback.
- Join role: label a point with its ICES division/subdivision and
  statistical rectangle (the unit European catch and effort data use).
- Tier 2. Confidence: download URLs and sizes verified live; license
  classification not.

### 4. `fisheries/gfw-fishing-effort`

- AGENTS.md's `fisheries` group lists "fishing effort"; no collection
  delivers it.
- Source: Zenodo `https://zenodo.org/records/14982712` — "Global
  AIS-based Apparent Fishing Effort Dataset v3.0.0", Global Fishing
  Watch. Verified by fetch: **CC BY-NC 4.0**, 26.3 GB, CSV zipped per
  year, 2012–2024, 0.01° and 0.1°, daily→monthly, fleet-level /
  MMSI-level / vessel metadata, JSON schemas; also BigQuery
  `global-fishing-watch.fishing_effort_v3`.
- Key advantage over the registry's existing GFW entries: **Zenodo needs
  no login.** Mirror only the 0.1° monthly fleet-level aggregate
  (single-digit GB → a few hundred MB as GeoParquet).
- Join role: how much apparent fishing effort occurs in this cell/month
  — is a detected vessel in a fished area, and is its behaviour
  consistent with the fleet around it.
- `license_class: noncommercial`. Tier 2. Confidence: high (license,
  size, contents read off the Zenodo record).

### 5. `infrastructure/boem-wind-lease-areas`

- Real gap: the registry has BOEM Gulf of Mexico platforms/pipelines and
  EMODnet European wind, and nothing for the US Atlantic wind build-out,
  where transit and survey traffic is heaviest.
- Source: BOEM Renewable Energy GIS Data
  `https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data`;
  FeatureServers (read off that page): Wind Lease Outlines
  `https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer`,
  Active Wind Leases `.../Wind_Leases__BOEM_/FeatureServer`; last file
  update 2025-02-05. Also
  `https://www.boem.gov/renewable-energy/boem-renewable-energy-shapefiles`.
- License: US federal work, public domain → `open`. Polygons, < 10 MB.
- Join role: is the vessel inside a leased offshore wind area (and which
  lessee).
- Tier 1 (US). Confidence: page and service URLs read **[R]**;
  `marinecadastre.gov/downloads/data/mc/WindLease*.zip` guesses all
  **404 (verified)** — use BOEM's services. BOEM's "planning areas" were
  rescinded 2025-07-30, so only lease outlines are current.

**Built 2026-12-03. Corrections from the build [A]:**

- Both FeatureServer URLs above are confirmed present on BOEM's GIS data page
  and both services answer. Layer 8 of `Wind_Lease_Boundaries__BOEM_` is
  `Offshore Wind Lease Outlines`, 52 polygons.
- **The license is attested, not inferred.** The layer's ArcGIS Online item
  (`709831444a234968966667d84bcc0357`) carries
  `licenseInfo: https://www.usa.gov/publicdomain/label/1.0/`, the U.S.
  Government Works public-domain label, and `accessInformation` naming BOEM's
  Office of Renewable Energy Programs. `license_url` in the registry pointed at
  the GIS data page, which states no terms; it now points at the label.
- **"last file update 2025-02-05" is the file downloads' date, not the
  service's.** The ArcGIS Online item was last modified 2026-04-03; the newest
  lease in the release is dated 2024-12-16. BOEM states no cadence for the
  service.
- **Not Atlantic-only.** Coverage is the Atlantic, the Pacific (5 lease areas
  off California) and the Gulf of America (1). The gap statement above reads as
  if the build-out were Atlantic only.
- **A `-subdivided` companion is needed after all.** 52 polygons sounded small,
  but one export-cable easement is a digitised corridor holding 197,057 of the
  file's 207,496 vertices, so a point-in-polygon probe reads it whole. The
  companion holds 1,326 parts of at most 256 vertices.
- **The rescission claim above is wrong as written**, and is kept only so the
  correction has something to point at. BOEM still publishes planning-area
  layers on its GIS page. What is attested: a presidential memorandum of
  2025-01-20 invoked OCSLA section 12(a) to withdraw unleased OCS areas from
  wind leasing indefinitely, and BOEM rescinded 30 CFR 585.150 — the two-yearly
  renewable energy leasing schedule — by direct final rule published 2025-08-05,
  effective 2025-09-04
  ([FR 2025-14805](https://www.federalregister.gov/documents/2025/08/05/2025-14805/rescission-of-renewable-energy-leasing-schedule)),
  which recites that withdrawal. The build decision is unchanged: lease outlines
  only, because a lease is a property interest a vessel can be inside while a
  planning area is a proposal.
- **BOEM's own values are untidy** and are published as they stand: `STATE` has
  16 spellings for 15 states, including `Massachussets` and `Louisanna/Texas`;
  `PROJECT_EASEMENT` carries both `TBD` and the typo `TDB`; `FAST41` sometimes
  holds the literal text `n/a - constructed`. `LEASE_NUMBER` is **not** unique
  (45 numbers over 52 rows) because an export-cable easement shares its lease's
  number.

### 6. `maritime-security/marinecadastre-danger-zones-restricted-areas`

- Source:
  `https://marinecadastre.gov/downloads/data/mc/DangerZoneRestrictedArea.zip`
  — **verified live: HTTP 200, 1,243,035 bytes, Last-Modified
  2022-10-27**. InPort
  `https://www.fisheries.noaa.gov/inport/item/48876`; CFR + RNC derived.
- License: US public domain → `open`. Polygons, 1.2 MB.
- Join role: is the vessel inside a military danger zone or restricted
  area (firing range, naval restricted water) — the best "why is this
  vessel behaving oddly" context layer in US waters; nothing in the
  registry covers restricted/military areas anywhere.
- Tier 1 (US). Confidence: high (URL, size, date verified).

### 7. `ports/marinecadastre-pilot-boarding-areas`

- Source:
  `https://marinecadastre.gov/downloads/data/mc/PilotBoardingArea.zip` —
  **verified live: HTTP 200, 2,440,426 bytes, Last-Modified 2026-07-06**
  (freshest MarineCadastre layer touched).
  `https://catalog.data.gov/dataset/pilot-boarding-areas`.
- License: public domain, `open`. Points + polygons, 2.4 MB.
- Join role: pilot boarding places explain the near-port stop/slow-down
  signature in AIS tracks; also where a port call effectively begins.
- Tier 2. Confidence: high.

### 8. `coast-bathymetry/gebco-undersea-feature-names`

- AGENTS.md's `coast-bathymetry` group explicitly lists "undersea
  feature names"; `_leads.md` has it unverified; the registry has
  nothing.
- Source: IHO-IOC GEBCO Gazetteer (SCUFN), hosted at IHO DCDB/NOAA NCEI.
  **Verified live**:
  `https://services2.arcgis.com/C8EMgrsFcRFL6LrL/ArcGIS/rest/services/Undersea_Features/FeatureServer`
  — export formats csv/shapefile/geoPackage/geojson/kml, **2,645
  features** (layer 0 count query). Landing:
  `https://www.gebco.net/data-products/undersea-feature-names`.
- License: no formal license; citation required — "IHO-IOC GEBCO
  Gazetteer of Undersea Feature Names, www.gebco.net" **[R]**. Class
  `open` with the same caveat GEBCO already carries. Points/lines,
  < 10 MB.
- Join role: name the seafloor feature nearest a vessel point (bank,
  seamount, trench) — human-readable location context where no zone or
  port applies.
- Tier 2. Confidence: high on the service, medium on license.

### 9. `maritime-zones/regional-sea-convention-areas`

- Gap: HELCOM, OSPAR, Barcelona and Bucharest convention areas are the
  regulatory frame for discharge and reporting rules in European seas;
  none are in the registry.
- Source: EMODnet Human Activities WFS
  `https://ows.emodnet-humanactivities.eu/wfs`. **Verified live in
  GetCapabilities**: layers `emodnet:helcom`, `emodnet:ospar`,
  `emodnet:barcelona`, `emodnet:bucharest`, `emodnet:intconventions`.
- License: EMODnet Human Activities records are CC BY 4.0 (same basis as
  `emodnet-telecom-cables`) → `open`; confirm per record.
- Join role: which regional sea convention area (and so which
  discharge/reporting regime) contains the point.
- Tier 2. Confidence: high on layer existence; per-layer license unread.

### 10. `maritime-security/emodnet-military-and-munitions-areas`

- Source: same WFS, **verified layer names**: `emodnet:militaryareas`,
  `emodnet:militaryareaspoly`, `emodnet:munitions`,
  `emodnet:munitionspoly`, plus `emodnet:dredgespoil` /
  `emodnet:dredgespoilpoly` and `emodnet:dredging` for
  dredging/disposal.
- License: EMODnet CC BY 4.0 (confirm per record) → `open`. Polygons +
  points, small.
- Join role: is the vessel in a military practice area or over a
  dumped-munitions site (anchoring and fishing restriction, and an
  explanation for odd loitering).
- Tier 2 (Europe). Confidence: high on layers.

### 11. `shipping-traffic/emodnet-vessel-density`

- Enhancement over `worldbank-shipping-traffic-density` (AIS
  2015–2021-02, ends five years ago).
- Source: EMODnet Human Activities vessel density + EMSA route density;
  monthly rasters **2017–2023+**, by ship type;
  `https://emodnet.ec.europa.eu/geonetwork/srv/api/records/0f2f3ff1-30ef-49e1-96e7-8ca78d58a07c`,
  method PDF
  `.../HumanActivities_20231101_VesselDensityMethod.pdf`.
- License: **CC BY 4.0** **[R]** → `open`. GeoTIFF rasters, several GB
  for the full monthly series; mirror annual composites.
- Join role: recent traffic density at a point. Europe only — keep World
  Bank for global.
- Tier 2. Confidence: medium-high **[R]**; the earlier lead's worry that
  "AIS input is commercial" does not block the derived product, which is
  published CC BY 4.0.

### 12. `infrastructure/osm-wrecks-obstructions`

- The registry's only wreck layer, `noaa-wrecks-obstructions`, is
  US-only. OSM gives global coverage: **verified via taginfo 2026-12-03
  — `seamark:type=wreck` 8,501, `seamark:type=obstruction` 11,666**.
- License: ODbL → `share-alike`. Points/polygons, small.
- Join role: global "near a charted wreck or obstruction" hazard flag
  (~200 m buffer); explains dive/salvage vessel loitering.
- Tier 2. Confidence: high (counts verified).

### 13. `maritime-security/osm-restricted-areas`

- **Verified via taginfo**: `seamark:type=restricted_area` 4,733;
  `seamark:type=military_area` 104; related:
  `seamark:type=anchor_berth` 775, `seamark:type=fairway` 1,810,
  `seamark:type=dredged_area` 383.
- License: ODbL → `share-alike`. Polygons, small.
- Join role: the only *global* restricted/no-entry layer available;
  complements the US (MarineCadastre) and European (EMODnet) sets.
  Label with low confidence — coverage is uneven by country.
- Tier 2. Confidence: high on counts, low on completeness.

### 14. `coast-bathymetry/depth-bands`

- Covered in detail in
  [derived-collections.md](derived-collections.md) §2; listed here for
  completeness. The highest-value derived layer after
  `maritime-zones-lookup`.

### 15. `infrastructure/cable-protection-zones` (or fold into `osm-cable-areas`)

- Topical: anchor-dragging cable damage is the live maritime-security
  question of 2024–2026; the registry has only `osm-cable-areas`
  (tier 3, 137 polygons).
- Sources: ACMA declared protection zones (Perth, Northern Sydney,
  Southern Sydney) — shapefiles per zone, e.g.
  `https://www.acma.gov.au/publications/2019-10/data/geospatial-data-new-south-wales-protection-zones`
  (zip, updated 2025-10) **[R]**; Geoscience Australia "Australia's
  Submarine Telecommunication Cable Locations 2021" on data.gov.au
  (CC BY 4.0, WFS) **[R]**; NZ "Cable Protection Areas" on
  `catalogue.data.govt.nz` **[R]**.
- License: Australian agency data is normally CC BY 4.0; NZ portal items
  usually CC BY 4.0 → `open`, confirm per item. Tiny.
- Join role: is the vessel anchoring inside a statutory cable protection
  zone (an offence, not just a risk).
- Tier 3. Confidence: medium **[R]**, per-zone URLs not individually
  HEAD-checked.

### 16. `infrastructure/navigational-aids` (lights, beacons, buoys)

- Sources, in order of preference: NGA List of Lights via the NGALOL API
  (`msi.nga.mil/api/publications/ngalol/lights-buoys`, public domain) —
  **currently 503, verified 2026-12-03**; OSM — **verified taginfo:
  `man_made=lighthouse` 15,141, `seamark:type=light_major` 4,713,
  `seamark:type=buoy_lateral` 64,872** (ODbL → `share-alike`); EMODnet
  `emodnet:lighthouses` (**verified layer exists**, Europe, CC BY 4.0).
- Join role: nearest charted light/mark; buoyed channel proximity.
  Honest assessment: lower AIS-join value than its intuitive appeal —
  mostly explains near-shore track geometry.
- Tier 3. Confidence: high on OSM/EMODnet, blocked on NGA.

### 17. `shipping-traffic/searoute-marnet-network`

- Source: Eurostat SeaRoute / MARNET maritime network,
  `https://github.com/eurostat/searoute` (code **EUPL-1.2**), network
  `marnet.gpkg`; GISCO transport networks
  `https://ec.europa.eu/eurostat/en/web/gisco/geodata/transport-networks`
  (SHP/GDB) **[R]**.
- License: EUPL-1.2 covers the software; the network data's terms are
  the GISCO data terms — **unverified**; treat as `open` only after
  reading them.
- Join role: distance from a vessel point to the nearest standard
  shipping route — "is this vessel off-route", which no density raster
  answers crisply.
- Tier 3. Confidence: medium; licensing is the open question.

### 18. `protected-areas/allen-coral-atlas-reef-extent`

- Source: `https://www.allencoralatlas.org`, mirrored in Earth Engine
  `ACA/reef_habitat/v2_0`. **CC BY 4.0** **[R]**, 5 m pixels, global
  shallow reefs, v2 (2022+).
- Join role: reef extent as a grounding-hazard and anchoring-restriction
  polygon, and the physical basis under many reef MPAs. Mirror the
  **reef extent** vectorization only; the full 5 m benthic/geomorphic
  rasters are far too large and have little vessel value.
- Tier 3. Confidence: medium-high on license **[R]**, size unmeasured.

### 19. `infrastructure/emodnet-aquaculture` (+ `oenergy`)

- **Verified layers**: `emodnet:finfish`, `emodnet:shellfish`,
  `emodnet:shellfishlics`, `emodnet:macroalgae`, `emodnet:freshwater`,
  `emodnet:oenergy`, `emodnet:oenergytests`, `emodnet:activelicenses`,
  `emodnet:mspzoningpoly` (marine spatial plan zoning by use function).
- License: EMODnet CC BY 4.0 (confirm) → `open`. Europe.
- Join role: is the vessel inside an aquaculture lease, ocean-energy
  site, or a planned-use zone — the "fixed obstruction that isn't a
  platform" case.
- Tier 3. Confidence: high on layers, low on priority.

## 2. Candidate directions dropped (with reasons)

- **Ocean currents / metocean** — out of scope: time-varying 4-D fields
  (CMEMS/HYCOM), not joinable polygons; they belong in a separate
  environmental catalog. Same for tides.
- **MEOW (Marine Ecoregions of the World)** — TNC/Spalding:
  **CC BY-NC 3.0 plus a request not to alter the data** **[R]**.
  Noncommercial *and* effectively no-derivatives kills the subdividing
  and re-keying this catalog requires, and it has no vessel-context
  value. Skip. (The same reasoning weighs against
  `marineregions-longhurst-provinces` — see §4.)
- **Port State Control MoU regions** — Paris and Tokyo MoU publish
  membership lists, not geometry. Derivable as a union of member-state
  EEZs if ever wanted; not worth a source collection.
- **NAVAREA / METAREA boundaries** — IHO states the NAVAREA map is "for
  information purposes only" and does not vouch for validity; no
  authoritative open GIS exists **[R]**. Defer, same bucket as PSSA.
- **Canal/chokepoint transit geometry** — OSM `waterway=canal` has
  816,916 objects globally (**verified taginfo**), almost all inland;
  the registry already has `imf-portwatch-chokepoints` link-only. If a
  chokepoint layer is wanted, hand-build ~30 cited polygons as a
  `derived/` collection; do not attempt an OSM extraction.

## 3. Enhancements to existing registry entries

1. `ports/nga-world-port-index` — add the UN/LOCODE crosswalk (#2) as a
   documented column; record the 503 finding and fallback mirrors.
2. `fisheries/fao-major-fishing-areas` — pair with ICES (#3) so Area 27
   is subdividable; note EMODnet `emodnet:fao_areas` as a licence-clean
   fallback for the FAO geometry.
3. `shipping-traffic/worldbank-shipping-traffic-density` — label clearly
   as 2015–2021-02; add EMODnet vessel density (#11) for recency.
4. `infrastructure/boem-gom-platforms` / `-pipelines` — BOEM also
   publishes Pacific OCS platforms. Either widen the collection or name
   the limit in the description.
5. `infrastructure/osm-cable-areas` — fold in ACMA/NZ statutory
   protection zones (#15) so the "do not anchor" layer has some
   authoritative geometry.
6. `derived/maritime-zones-lookup` — add `zone_kind` values for
   `fao_area`, `ices_area`, `sar_region` and `restricted_area`; keep
   every `noncommercial` input out, as AGENTS.md requires.
7. Adopt a convention for **non-spatial lookup tables** (#1 MID codes,
   #2 LOCODE): the nine groups assume geometry, and these two are the
   highest-leverage AIS joins in this report.

## 4. Existing entries that look redundant or not worth building

| Entry | Problem |
|---|---|
| `marineregions-longhurst-provinces` (tier 3, NC) | Purely scientific layer, no vessel-context value, and NC poisons derived products. **Drop.** |
| `marineregions-iho-sea-areas` (tier 3, NC) | Sea naming already delivered by `marineregions-eez-iho` and `natural-earth-marine-polys`. **Drop or demote to link-only.** |
| `coast-bathymetry/osm-coastlines` (tier 2) | Same osmdata.openstreetmap.de product as the water/land polygons — the coastline *is* their shared boundary — and the distance role is covered by `nasa-dist2coast`. **Merge into the water/land collection.** |
| `coast-bathymetry/osm-land-polygons` (tier 2) | Strict complement of `osm-water-polygons`; one of the two plus an ST_Difference recipe is enough. **Demote to tier 3 or derive.** |
| `ports/gfw-distance-from-port` (tier 2, NC) | The registry's own note says "hold, prefer derived WPI-based distance". NC, login-gated, trivially derivable. **Drop.** |
| `protected-areas/mpatlas` + `wdpa-marine` (both link-only) | Two link-only pointers to the same question. Keep `wdpa-marine`; make MPAtlas a `related` link inside it. |
| `maritime-security/recaap-incidents` + `imb-piracy-reports` (both link-only) | Two metadata-only pointers, zero join value. Collapse to one pointer with both links. |
| `ukmto-vra-approx`, `mdat-gog-vra-approx` (tier 3, approx) | Hand-drawn boxes from secondary prose; the UKMTO PDF returns 403. Publishing approximate war-risk boundaries that look authoritative is a liability. **Hold until coordinates are read off a primary document** (HANDOFF decision 3); if built, keep `-approx` in the id and a bold notice. |
| `nsidc-sea-ice-index` | Misfiled in `coast-bathymetry`; the monthly extent product is weak for point-in-time joins. Add the `environment` group HANDOFF asks about, or drop to tier 3. |
| `unesco-marine-world-heritage` (tier 3) | No marine subset exists upstream; the useful sites are already in WDPA/ProtectedSeas. Lowest-value build in the registry. |

## 5. Suggested priority order for the additions

- Build first (cheap, open, high AIS value): **#1 MID codes,
  #2 UN/LOCODE, #6 US danger/restricted areas, #5 BOEM wind leases,
  #3 ICES areas.**
- Next: **#8 GEBCO gazetteer, #7 pilot boarding, #9 convention areas,
  #10 EMODnet military/munitions, #12 OSM wrecks, #13 OSM restricted
  areas.**
- After the GEBCO builder lands: **#14 depth bands.**
- Opportunistic / restricted: **#4 GFW effort (NC), #11 EMODnet density,
  #15 cable protection zones, #16 navaids, #17 searoute, #18 reef
  extent, #19 aquaculture.**

Registry files to edit if accepted: `ports-anchorages.json` (#2, #7),
`fishing-zones.json` (#3, #4), `traffic-infrastructure.json`
(#5, #11, #19), `maritime-security.json` (#6, #10, #13),
`coast-bathymetry.json` (#8), `marine-regions.json` (#9), `cables.json`
(#15), `other-candidates.json` (#12, #16, #17, #18), a new
`derived.json` (#1, #14 and the collections in
[derived-collections.md](derived-collections.md)), and the
verification-hotspot list in `docs/HANDOFF.md` for the NGA 503 finding.
