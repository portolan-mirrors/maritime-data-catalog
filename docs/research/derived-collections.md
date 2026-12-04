# Derived collections: design

Design study for the `derived/` group, written 2026-12-03 by a design
agent from `AGENTS.md`, `docs/HANDOFF.md`, `docs/BUILDER_BRIEF.md`, the
nine registry drafts in `tools/sources.d/` and the research dossiers.
It extends the one planned derived collection,
`derived/maritime-zones-lookup`, with eight more. Each combines several
source collections into one layer that answers a vessel-context question
in a single join.

## Design rules

**License lattice** (most restrictive wins, per AGENTS.md):
`open` < `share-alike` < `noncommercial` < `link-only`. A `link-only`
input cannot be used at all (there is no data to read), so none appears
below. One ODbL input (any OSM layer) makes a derived collection
`share-alike`; one GFW or TeleGeography or IHO input makes it
`noncommercial`. Three of the eight deliberately exclude the OSM and GFW
variants of an input to keep the result `open`, and say so in a coverage
caveat.

**Enforce the lattice in code, not prose.** Add `tools/derived_common.py`:

```python
RANK = {"open": 0, "share-alike": 1, "noncommercial": 2, "link-only": 3}
def derived_license_class(input_ids, registry):  # raises on link-only
```

Every `build_<derived>.py` calls it, so the registry entry's
`license_class` is computed from `inputs`, never typed. Every derived
entry also carries `inputs` (collection ids), `input_versions` (pinned
source versions or retrieval dates) and `derived_at`: a derived
collection is reproducible only when its inputs are pinned.

**Geometry rules.** DuckDB `ST_Buffer` on degrees is planar and wrong at
latitude. Every buffer below is
`ST_Transform(geom, 'OGC:CRS84', 'EPSG:6933')` → buffer in metres →
(never the source label `'EPSG:4326'`: its official axis order is
lat/lon, so duckdb-spatial silently swaps the axes of this catalog's
lon/lat geometry, and returns infinity for |longitude| > 90) →
transform back (equal-area, <2% radius error at these radii), never
EPSG:3857. All outputs CRS84, `ST_MakeValid`, split at ±180,
Hilbert-sorted GeoParquet 1.1, with `*-subdivided` (~256 vertices/part)
companions where polygons are large.

---

## Endorsed, ranked by value / effort

### 1. `derived/traffic-corridors` — vectorized global shipping lanes

(The name avoids "lanes", which implies a legal TSS; these are emergent
corridors.)

- **Inputs:** `shipping-traffic/worldbank-shipping-traffic-density`
  (CC BY 4.0).
- **license_class: `open`.** Single input, cleanest story in the set.
- **Build:**
  1. `gdalwarp` each density layer (all, commercial, fishing, oil-gas,
     passenger, leisure) to a common 0.005° grid; `gdal_calc` →
     `log10(x+1)`.
  2. Compute p90 / p99 / p99.9 over water cells only (mask with GEBCO
     depth < 0); store the actual thresholds.
  3. `gdal_calc` → 3-class Byte raster per layer; `gdal_sieve -st 16`
     to remove specks.
  4. `gdal_polygonize` per layer → GeoJSONSeq.
  5. DuckDB: `ST_MakeValid`,
     `ST_SimplifyPreserveTopology(geom, 0.002)`, drop parts < 5 km²,
     union by (layer, band), explode to parts, assign `corridor_id`.
  6. Write GeoParquet + `-subdivided`.
- **Schema:** `corridor_id`, `vessel_class`
  (all|commercial|fishing|oil_gas|passenger|leisure), `density_band`
  (high|very_high|core), `pct_threshold`, `min_density`, `max_density`,
  `area_km2`, `source_layer`, `derived_at`.
- **Size:** ~50–150 MB for all six classes plus the subdivided companion.
- **One-join question:** "Is this vessel on a known shipping corridor, or
  off-route?" — and with `vessel_class`, "is a vessel broadcasting
  *cargo* sitting inside a *fishing* corridor?"
- **Beats the sources because:** the raster answers only by point
  sampling (one windowed read per vessel point, no SQL join, no polygon
  identity). Vectorizing turns it into a cheap spatial join, gives
  corridors stable ids a whole track can group by, and makes "off-route"
  expressible as `NOT ST_Intersects`.
- **Styling:** the standout map in the catalog. A three-stop warm ramp on
  a dark basemap reads as glowing arteries; the per-class split gives
  five more distinct styles (fishing corridors look nothing like
  commercial ones — shelf blobs versus great-circle threads). The
  line-layer legend problem in BUILDER_BRIEF does not apply: these are
  fills with a `step` colour.
- **Deps:** only the World Bank builder. **Caveat to document loudly:**
  the AIS behind it is 2015–2021-02, so no post-2021 Red Sea or Panama
  rerouting; it is a historical baseline, not current traffic.

### 2. `coast-bathymetry/depth-bands` — polygonized isobath bands

- **Inputs:** `coast-bathymetry/gebco-2025-grid` (open).
- **license_class: `open`.**
- **Build:**
  1. `gdalwarp -r average` GEBCO 15″ → 1/120° (~900 m) to keep the
     vectorization tractable.
  2. `gdal_calc` → band index for levels 0 / -10 / -20 / -50 / -200 /
     -1000 / -4000 m.
  3. `gdal_sieve -st 8`, then `gdal_polygonize`.
  4. DuckDB: `ST_MakeValid`, simplify at ~200 m, drop parts < 1 km²,
     keep `band_min_m` / `band_max_m`, compute `area_km2`.
  5. Flag `shoal := band_max_m > -20`; write GeoParquet + `-subdivided`.
- **Schema:** `band_id`, `band_code`
  (0_10|10_20|20_50|50_200|200_1000|1000_4000|deep), `band_min_m`,
  `band_max_m`, `shoal`, `area_km2`, `gebco_version`, `derived_at`.
- **Size:** ~150–400 MB with the subdivided companion. Build in a cloud
  workspace: the input is 3 GB and the maintainer's Mac is disk-short.
- **One-join question:** "Is the water here deep enough for this
  vessel?" — draft feasibility and AIS-spoof detection (a VLCC reporting
  20 m draft over a 15 m band, or 18 kn over a 5 m band, is a spoof or a
  bad position).
- **Beats the sources because:** sampling a 3 GB raster per point is a
  per-row windowed read with no SQL path; a 7-class polygon table joins
  to millions of AIS points in one `ST_Intersects` and aggregates by
  band. It also tiles, which the raw grid does not usefully.
- **Styling:** classic hypsometric blues, six steps — immediately
  legible, and the 200 m shelf break traces every continental margin. A
  second style showing only `shoal` over a dark ocean is a striking
  "danger water" layer.
- **Deps:** the GEBCO builder, and the HANDOFF question on mirroring
  GEBCO. If GEBCO stays link-only, this derived collection becomes the
  catalog's only usable bathymetry asset, which raises its value.

### 3. `coast-bathymetry/distance-fields` — multi-band distance COG

AGENTS.md already sanctions distance rasters in `derived`. This merges
them into **one multi-band COG** rather than four collections: the bands
share a grid, a build step and a sampling call; four single-band
collections would quadruple the metadata for no reader benefit.

- **Inputs (open only, deliberately):**
  `coast-bathymetry/nasa-dist2coast`, `coast-bathymetry/gebco-2025-grid`,
  `ports/nga-world-port-index`, `infrastructure/boem-gom-platforms`,
  `infrastructure/emodnet-oil-gas-installations`,
  `infrastructure/emodnet-wind-farms`,
  `infrastructure/noaa-submarine-cables-us`,
  `infrastructure/emodnet-telecom-cables`,
  `maritime-zones/marineregions-eez-boundaries`.
- **license_class: `open`.** `osm-coastlines` (ODbL) and
  `gfw-distance-from-port` (CC BY-NC) are excluded on purpose; the
  registry itself says of the GFW layer "hold, prefer derived WPI-based
  distance". NASA dist2coast carries a HANDOFF hold on NASA's formal
  terms — if that hold stands, substitute OSM coastlines and the whole
  collection becomes `share-alike`. Flag for the maintainer.
- **Build:** for each target feature set: rasterize to EPSG:6933 at
  2 km → `gdal_proximity -distunits GEO` (proximity in an equal-area
  CRS, not in degrees) → `gdalwarp` back to EPSG:4326 at 0.02°
  (18000×9000) → scale to Int16 decikilometres with a nodata value →
  `gdal_translate -of COG` DEFLATE + overviews. `dist_to_shore` is a
  resample of NASA's native 0.01° grid, not recomputed. Stack bands with
  `gdalbuildvrt -separate`, then one COG.
- **Bands:** `dist_to_shore_km`, `dist_to_port_km`,
  `dist_to_large_port_km` (WPI harbour size ≥ medium),
  `dist_to_platform_km`, `dist_to_charted_cable_km`,
  `dist_to_eez_boundary_km`, `depth_m`.
- **Size:** ~40–120 MB per band compressed, ~400 MB total. 0.02° (~2 km)
  chosen over 0.01° to halve the footprint; dist2coast's own stated
  uncertainty is already ~1 km, so finer is false precision.
- **One-join question:** "How far is this point from shore / a port /
  the nearest structure / a maritime boundary?" — the four numbers every
  AIS feature table starts with, from one raster read.
- **Beats the sources because:** nearest-neighbour distance across
  millions of AIS points against 3,700 ports plus tens of thousands of
  structures is an expensive repeated k-NN; precomputing it is the whole
  point. `dist_to_eez_boundary_km` is also the honest replacement for an
  `eez-disputes` collection: "near a contested line" becomes a number.
- **Styling:** `dist_to_shore` as a cool banded ramp is the catalog's
  best "ocean as gradient" image; `dist_to_platform` lights up the Gulf
  of Mexico and the North Sea as hot clusters.
- **Deps:** after WPI, dist2coast, GEBCO, BOEM, EMODnet, NOAA cables and
  Marine Regions boundaries. **Cable and platform bands are regional
  only** (US + Europe + GoM): ship a `has_structure_coverage` Byte band
  so a reader cannot mistake "no structures within 500 km" for
  "unsurveyed".

### 4. `ports/port-approaches` — berth / anchorage / approach / open water

- **Inputs:** `ports/nga-world-port-index` (public domain),
  `ports/marinecadastre-anchorage-areas` (open), `ports/osm-harbours`
  (ODbL), `shipping-traffic/noaa-shipping-fairways-lanes` (open).
- **license_class: `share-alike`** (ODbL from `osm-harbours`). This is a
  real cost: OSM port areas are the only global source of port-area
  *polygons*; without them the layer degrades to concentric circles
  around WPI centroids. Endorsed, with the share-alike obligation stated
  first in the README per AGENTS.md. An ODbL-free fallback is a
  WPI-rings-only variant at `open` — but WPI positions are harbour
  centres, not berths, so the open variant cannot say "at berth".
- **Build:**
  1. WPI → rings by `harbor_size`: large 1/5/15 km, medium 1/3/10,
     small 0.5/2/6 (buffers in EPSG:6933).
  2. OSM port areas → `zone_kind='port_area'`; OSM + MarineCadastre
     anchorages → `zone_kind='anchorage'`.
  3. Attach each OSM/MC polygon to its nearest WPI port within 25 km
     (`ST_DistanceSphere`) → `wpi_port_number`, so every row keys back
     to a port.
  4. Priority-difference the overlaps so the output is a **partition**,
     not a pile: `port_area` erases `inner_approach`, `anchorage` erases
     `approach`, and so on (`ST_Difference` in priority order).
  5. Union fairway polygons as `zone_kind='fairway'` where they fall
     inside the outer ring.
  6. `ST_MakeValid`; subdivided companion.
- **Schema:** `approach_id`, `wpi_port_number`, `port_name`,
  `country_iso3`, `zone_kind`
  (port_area|anchorage|inner_approach|approach|fairway), `priority`,
  `radius_km` (null for real polygons), `geometry_origin`
  (wpi_buffer|osm|marinecadastre|noaa), `harbor_size`, `area_km2`.
- **Size:** ~50k features, 30–80 MB.
- **One-join question:** "Is this vessel at berth, at anchor, inbound, or
  at sea?" — the single most-written piece of AIS boilerplate, usually
  hand-rolled per project with magic radii.
- **Beats the sources because:** the partition step is the value.
  Queried separately, the sources give four overlapping candidate hits
  and no rule for which wins; here one `ST_Intersects` returns exactly
  one `zone_kind` per point. Port dwell time, turnaround and anchorage
  congestion all become `GROUP BY approach_id`.
- **Styling:** nested rings around every port of the world, warm at the
  berth and cooling outward — reads at z3 (a global necklace of coastal
  dots) and at z12 (real port geometry). Four `match` branches, all
  present in the data.
- **Deps:** WPI, OSM harbours, MarineCadastre anchorages, NOAA fairways.

### 5. `derived/risk-areas` — war-risk and piracy, with incident density

- **Inputs:** `maritime-security/jwc-listed-areas-digitized`,
  `maritime-security/mdat-gog-vra-approx`,
  `maritime-security/ukmto-vra-approx`,
  `maritime-security/nga-asam-subregions`, `maritime-security/nga-asam`
  (incidents), `maritime-zones/marineregions-territorial-sea-12nm` (for
  JWC's "ports and coastal waters up to 12 nm" country entries).
- **license_class: `open`** (public domain plus digitized-fact
  derivatives). `imb-piracy-reports` and `recaap-incidents` are
  `link-only` and excluded — the README must name them as the incident
  sources it cannot include.
- **Two design points:**
  1. **Temporal.** JWC listed areas move (JWLA-033's Red Sea limit was
     15 N, later 18 N). One row per area *per circular*, with
     `valid_from` / `valid_to`, so the join is point-in-polygon **and**
     `vessel_ts BETWEEN valid_from AND valid_to`. Without this the layer
     silently mislabels historical voyages — the main use (insurance and
     charter-party analysis).
  2. **Incident density as attributes, not a second grid.** Compute
     `incidents_5y`, `incidents_total`, `incidents_per_1000km2`,
     `last_incident_date` per polygon from an ASAM spatial join. One
     table, choropleth-ready.
- **Build:** load digitized vertex lists (each vertex cited to its
  circular, per the dossier) → close coastal sides against a land cut →
  union country entries to their Marine Regions 12 nm polygons by
  MRGID → `ST_MakeValid` → ASAM join + aggregate → GeoParquet (small; no
  subdivided companion needed).
- **Schema:** `risk_area_id`, `area_name`, `risk_kind`
  (jwc_listed|vra|hra_approx|asam_subregion), `issuer`, `circular_id`,
  `circular_date`, `valid_from`, `valid_to`, `is_current`, `approximate`
  (bool), `incidents_5y`, `incidents_total`, `incidents_per_1000km2`,
  `last_incident_date`, `source_collection`, `notes`.
- **Size:** < 5 MB.
- **One-join question:** "Was this vessel in a war-risk or piracy listed
  area on this date, and how active is that area?"
- **Beats the sources because:** the issuers publish prose and PDFs, not
  geometry; the per-circular validity and the incident rate exist
  nowhere else as a joinable table.
- **Styling:** a small number of large, dramatic polygons — the Gulf of
  Guinea wedge, the Indian Ocean box, the Black Sea — graduated by
  incident rate, with a hatched fill for `approximate: true`. The most
  editorially compelling layer in the catalog.
- **Deps:** blocked on HANDOFF open decision 3 (is hand-digitizing worth
  it; the LMA/IUA legal position) and on ASAM being reachable from a US
  network. High value; schedule behind the unblocked ones. Mark
  `approximate` rows unmistakably and keep the dossier's "not official,
  not for underwriting" notice.

### 6. `derived/sensitive-areas` — where a vessel should not linger

- **Inputs:** `protected-areas/protectedseas-navigator`,
  `protected-areas/noaa-mpa-inventory`,
  `protected-areas/eea-natura2000-marine`,
  `infrastructure/boem-gom-platforms`,
  `infrastructure/emodnet-oil-gas-installations`,
  `infrastructure/emodnet-wind-farms`,
  `infrastructure/noaa-submarine-cables-us`,
  `infrastructure/emodnet-telecom-cables`,
  `infrastructure/emodnet-power-cables`,
  `infrastructure/boem-gom-pipelines`.
- **license_class: `open`** — only because `osm-protected-areas`,
  `osm-cable-areas` (ODbL) and `gfw-fixed-infrastructure` (CC BY-NC) are
  dropped. **Military areas have no source in the registry at all**;
  say so rather than implying coverage.
- **Build:** MPAs pass through with a normalized `protection_level`;
  platforms → 500 m buffers (the IMO safety-zone radius, cite it);
  cables and pipelines → 0.25 nm corridors; union per
  `sensitivity_kind`; priority-difference so overlaps resolve;
  `ST_MakeValid`; subdivided companion.
- **Schema:** `sensitive_id`, `sensitivity_kind`
  (mpa|cable_corridor|pipeline_corridor|platform_safety_zone|wind_farm),
  `name`, `protection_level`, `buffer_m`, `authority`,
  `source_collection`, `source_id`, `coverage_region`
  (global|us|eu|gom), `area_km2`.
- **Size:** ~150 MB with companion.
- **One-join question:** "Is this vessel somewhere it should not be
  loitering or anchoring?" — anchor-drag over cables, fishing inside an
  MPA, drifting in a safety zone.
- **Beats the sources because:** it normalizes five authorities' schemas
  into one `sensitivity_kind`, applies the buffers (which no source
  ships), and resolves overlaps.
- **Styling:** a single alarm-red/amber layer with pattern fills per kind
  over a muted basemap; cable corridors as thin hairlines crossing MPA
  blobs is an arresting image.
- **Deps:** ProtectedSeas written permission (HANDOFF), NOAA MPA,
  Natura 2000, BOEM, EMODnet, NOAA cables. **Biggest honest weakness:
  coverage.** WDPA is `link-only`, so global MPA coverage is
  ProtectedSeas-only, and cables/platforms are US+EU+GoM. The
  `coverage_region` column and a loud README caveat are mandatory;
  without them this layer's silence looks like safety.

### 7. `infrastructure/offshore-structures` — one table of fixed structures

- **Inputs:** `infrastructure/boem-gom-platforms`,
  `infrastructure/emodnet-oil-gas-installations`,
  `infrastructure/emodnet-wind-farms`,
  `infrastructure/noaa-wrecks-obstructions`.
- **license_class: `open`** (OSM platforms and GFW detections excluded;
  both would be the only truly global sources, so note a future
  `-global` variant at `share-alike` / `noncommercial`).
- **Build:** normalize each source to a common schema → dedup across
  sources at 150 m with priority BOEM > EMODnet > NOAA (`ST_DWithin`
  self-join in EPSG:6933, keep the highest priority, record
  `duplicate_of`) → single point table; wind farms also keep their
  polygon in a companion asset.
- **Schema:** `structure_id`, `structure_kind`
  (platform|wind_turbine|wind_farm|oil_gas_installation|wreck|obstruction),
  `name`, `operator`, `status`, `install_year`, `water_depth_m`,
  `country_iso3`, `source_collection`, `source_id`, `duplicate_of`,
  `coverage_region`.
- **Size:** ~50k points, < 20 MB.
- **One-join question:** "What fixed structure is this vessel next to?"
  — crew-transfer and wind-farm service-vessel attribution, and the
  input to the `dist_to_platform_km` band.
- **Beats the sources because:** four schemas, four coverage footprints
  and overlapping GoM / North Sea records become one keyed table with a
  documented dedup rule.
- **Styling:** dense point clusters that make the GoM and the North Sea
  unmistakable; `match` on `structure_kind` gives a clean legend.
- **Deps:** BOEM, EMODnet ×2, NOAA wrecks. Feeds #3 and #6 — build it
  **before** them and have them read it instead of the four sources.

### 8. `derived/ocean-context-grid` — H3 res-6 enrichment table (build last, optional)

A much narrower version than the "pre-join everything" idea, and only
after the rest exist.

- **Rejected parts:** the categorical pre-joins (zone, in-MPA,
  in-risk-area, near-cable). An H3 res-6 cell straddles the 12 nm line
  and every EEZ boundary, so a cell-level zone label is wrong exactly
  where zone labels matter. Once `maritime-zones-lookup` ships a
  subdivided table, the exact polygon join is already cheap; trading
  correctness for speed you do not need is a bad deal. Pre-joining MPAs
  and risk areas would also drag their coverage caveats and licenses
  into the flagship.
- **Endorsed:** the **continuous fields only**, where a cell mean is
  meaningful — a tabular rendering of `coast-bathymetry/distance-fields` for
  readers who want pure SQL with no raster reads.
- **Inputs:** `coast-bathymetry/distance-fields`, `coast-bathymetry/depth-bands`,
  `derived/traffic-corridors`. **license_class: `open`** (inherits).
- **Resolution, worked:** H3 res 5 ≈ 2.0 M cells (~1.4 M ocean), ~9 km
  edge — too coarse. **Res 6 ≈ 14.1 M cells (~10 M ocean), ~3.2 km
  edge** — the sweet spot: ~250–600 MB at 12 columns. Res 7 ≈ 98 M cells
  (~2–5 GB) and still 1.2 km, coarser than a port, so it buys nothing
  the rasters do not already give. A quarter-degree grid is 28 km at the
  equator and anisotropic with latitude — worse than H3 res 5 on every
  axis. **Use H3 res 6**, and say in the README that anything needing
  sub-3 km truth must join the source polygons.
- **Schema:** `h3_6` (string + uint64), `lon`, `lat`,
  `dist_to_shore_km`, `dist_to_port_km`, `depth_mean_m`,
  `depth_band_code`, `traffic_band_all`, `traffic_band_fishing`,
  `is_ocean`, `derived_at`.
- **Build:** DuckDB `h3` extension — generate ocean cell centroids,
  sample each COG band at the centroid (`depth` as a cell mean),
  left-join `traffic_band` by centroid containment, write Hilbert-sorted
  GeoParquet partitioned by the H3 res-2 parent.
- **One-join question:** "Enrich 500 M AIS points with context using
  nothing but an equi-join on cell id" — no spatial index, no raster
  library; works in BigQuery, Snowflake, pandas.
- **Beats the sources because:** `JOIN ... ON h3_6` is O(1) per row and
  portable to engines with no GIS support. Portability, not speed, is
  the real argument.
- **Styling:** an H3 ocean mosaic coloured by any band — legible, though
  a coarser rendering of maps #1–#3 rather than a new one. Lowest
  styling payoff of the eight.
- **Deps:** last. Needs #1, #2, #3 and `maritime-zones-lookup` (so the
  README can point readers at the exact-join alternative).

---

## Rejected

- **`derived/regulatory-context`** — three of its four inputs do not
  exist: no global open TSS layer (HANDOFF decision 4 unresolved),
  fairways are US-only, no speed-zone source at all. The one real input,
  `marineregions-marpol-eca-2019`, is stale (missing the Mediterranean
  SOx ECA in force 2025-05-01). A union of one stale layer is not a
  derived collection. Revisit if a global TSS or refreshed ECA set
  appears.
- **`derived/eez-disputes`** — an attribute filter (`POL_TYPE`,
  unsettled-median-line types) on `marineregions-eez` and
  `marineregions-eez-boundaries`, not a new layer. Deliver it as a
  *style* on those collections, plus an `overlap_count` / `contested`
  flag in `maritime-zones-lookup` and the `dist_to_eez_boundary_km` band
  in #3.
- **Global anchorages union** — the only global source is
  `gfw-named-anchorages` (CC BY-NC, login); the rest are OSM (ODbL,
  ~4,700 anchorage objects worldwide) and US-only MarineCadastre. The
  union would be `noncommercial` with poor coverage. Anchorage polygons
  are already a `zone_kind` in #4.
- **Coastal proximity bands (0–12 / 12–24 / 24–200 nm rings)** — that
  *is* `maritime-zones-lookup` (territorial sea, contiguous zone, EEZ).
  Recomputed rings from the coastline would also be legally wrong: zones
  run from baselines, not the coast, and the 200 nm line is modified by
  every boundary agreement.
- **Separate per-target distance collections** — folded into #3 as
  bands.
- **Standalone piracy-incident density grid** — folded into #5 as
  polygon attributes.

**Borderline, not endorsed:** `derived/sea-names-open` — open named sea
areas from `natural-earth-marine-polys` ∩ EEZ ∩ FAO, giving every point
a sea name without the `noncommercial` IHO layer. Pretty map, low
analytic value; only matters if the `eez-iho` licensing problem below is
real.

---

## Findings for the maintainer

1. **Registry license inconsistency.** `maritime-zones/marineregions-eez-iho`
   is tier 1 `license_class: open`, but it intersects the EEZ layer with
   IHO Sea Areas, which the same registry marks `noncommercial`
   (CC BY-NC-SA 4.0). If the NC term propagates through VLIZ's own
   intersect product, `eez-iho` is `noncommercial` and must stay out of
   `derived/maritime-zones-lookup` — which currently looks like the
   natural source of its `name` column. Check VLIZ's licence for the
   intersect product before writing that builder.
2. **Marine Regions (HANDOFF decision 1) gates the flagship.**
   `maritime-zones-lookup` cannot publish data until the rehosting
   question is answered. Ask info@marineregions.org specifically about
   the *derived, subdivided, re-keyed* product rather than a mirror — a
   transformation with MRGID attribution is an easier ask than a
   redownloadable copy, and it is the only one of the nine derived
   collections that is hard-blocked. #1, #2, #3, #4 and #7 are buildable
   today without it.
3. **Drop `ports/gfw-distance-from-port`** once #3 exists; the
   registry's own note already says "hold, prefer derived WPI-based
   distance", and removing it keeps an NC input out of the derived chain
   entirely.
4. **Build order:** #7 → #1 → #2 → #3 → #4 → #6 →
   (`maritime-zones-lookup`) → #5 → #8. #7 first because #3 and #6
   should read it rather than its four sources; #5 after the lookup
   because its JWC country entries join to Marine Regions 12 nm polygons
   by MRGID.
5. **`derived` group README** should carry an inputs-and-licenses matrix
   (derived collection × input × input license × resulting class)
   generated by `make_catalog.py` from the `inputs` field — the one
   place a reader can check the most-restrictive rule was applied
   honestly.
