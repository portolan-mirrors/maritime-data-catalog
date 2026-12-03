# Handoff

## Status

Scaffold only. The repository holds instructions, research dossiers and a
draft registry. There are no builders, no `catalog/`, no data, and nothing
is published. The research was done by web agents and is uneven: every claim
marked **UNVERIFIED** in `docs/research/` must be checked on the source page
before a builder relies on it.

## Research

Nine dossiers in `docs/research/` and matching registry drafts in
`tools/sources.d/` propose 63 collections across the theme groups, each
with a tier and a `license_class`. They were written by web agents on
2026-12-03. Several sites were unreachable from that environment
(msi.nga.mil, some EEA, WWF, UKMTO and Zenodo pages), so every
**UNVERIFIED** item needs a check before its builder is written. To redo
or add a theme, use [docs/agents/dossier-brief.md](agents/dossier-brief.md).
The raw leads from the first pass are in
[docs/research/_leads.md](research/_leads.md).

Verification hotspots, from the agents' reports:

- NGA World Port Index and ASAM: not reachable from the research
  environment. ASAM's API is reportedly retired and the archive frozen.
  Check from a US network.
- TeleGeography: the CC BY-NC-SA 3.0 wording is quoted only from forks;
  the official GitHub repo 404s. Confirm with TeleGeography.
- ProtectedSeas Navigator: CC BY 4.0 plus extra terms and an indemnity
  clause, data by request. Get written confirmation.
- GEBCO: "public domain" on gebco.net versus "licence with attribution"
  elsewhere.
- MARPOL ECAs: the Marine Regions layer is from 2019 and lacks the
  Mediterranean SOx ECA (in force 2025-05-01). A digitized derived set may
  be needed.
- JWC Listed Areas: JWLA-033 gives vertex coordinates in text, so a
  digitized collection is feasible; the copyright position is unchecked.
- World Bank density: the download URL is unverified.
- NSIDC sea ice sits in `coast-bathymetry` for lack of an environment
  group; add one if more environmental layers arrive.

## Purpose, in one query

```sql
-- for each vessel point: which zone, which port, how far from shore, ...
SELECT v.*, z.zone_kind, z.name, z.sovereign
FROM ais_points v
JOIN 'maritime-zones-lookup.parquet' z ON ST_Intersects(v.geometry, z.geometry);
```

Every collection should make a join like this possible and cheap: stable
keys, valid CRS84 geometry, subdivided companions for big polygons, a
working recipe in its AGENTS.md.

## Build order

The full per-collection list, with tier and join role, is in
`tools/sources.d/*.json`. Summary:

**Tier 1: open, high join value. Build first.**

- Maritime zones: Marine Regions EEZ v12, 12 nm, 24 nm, internal waters,
  archipelagic waters, high seas (blocked on decision 1 below).
- Ports: NGA World Port Index (public domain).
- Piracy incidents: NGA ASAM (public domain; the API may be retired, see
  dossier).
- Coast: OSM water and land polygons (ODbL); distance-to-shore raster
  derived from them.
- Fishing: FAO Major Fishing Areas (CC BY 4.0).
- Traffic: World Bank / IMF global shipping density rasters (CC BY 4.0).
- Infrastructure: EMODnet wind farms and oil and gas (Europe), OSM
  offshore platforms, harbours and submarine cables.

**Tier 2: useful.** EEZ ∩ IHO, Longhurst, MARPOL ECAs, GEBCO, RFMO areas,
ProtectedSeas MPAs, OSM protected areas, US MarineCadastre layers
(fairways, TSS, anchorage areas), SAR regions.

**Tier 3: restricted or hard.**

- `noncommercial` class: TeleGeography cables and landing points
  (CC BY-NC-SA 3.0), IHO sea areas (CC BY-NC-SA 4.0), GFW anchorages and
  offshore infrastructure (CC BY-NC 4.0, login).
- `link-only` class: WDPA/WDOECM, MPAtlas, IMB Piracy Reporting Centre, IMF
  PortWatch, ISA contract areas.
- Hand-digitized: UKMTO/JWC high-risk areas (text and PDF only).

**Last:** `derived/maritime-zones-lookup`, the featured entry point.

Already mirrored elsewhere: check
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog)
before building any GEM tracker, and link to it instead of copying.

## Open decisions (maintainer)

1. **VLIZ rehosting.** Marine Regions data is CC BY 4.0, but the disclaimer
   (https://www.marineregions.org/disclaimer.php) asks that it not be made
   downloadable elsewhere. Ask info@marineregions.org for permission to
   mirror. Until then, build the Marine Regions collections but do not
   upload their data, or publish them as link-only.
2. **Non-commercial data.** The decision so far: mirror CC BY-NC(-SA) data, marked
   `noncommercial` with clear notices; link-only for no-redistribution
   terms. Confirm per source when the GFW and TeleGeography builders are
   written (GFW needs an account and token).
3. **Piracy and high-risk areas.** ASAM may be gone from the NGA API; IMB
   is not redistributable; the JWC and UKMTO areas exist only as text and
   PDF. Decide whether a hand-digitized `derived/` collection, with each
   vertex cited, is worth the effort.
4. **Traffic separation schemes.** There is no open global TSS layer.
   Options: OSM seamark tags (patchy), US MarineCadastre (US only), or
   leave it out.
5. **Ops sync.** Add this repository to `sync/manifest.yml` in
   portolan-ops so the ops-sync blocks stay current.

## First-build checklist

1. Step 0 of [BUILDER_BRIEF.md](BUILDER_BRIEF.md): copy and rename the
   sibling's tooling and tests.
2. Merge `tools/sources.d/*.json` into `tools/sources.json` with the group
   list and the `featured` entry.
3. One builder per Tier 1 collection, in the order above. Re-verify each
   source as you go and fix the dossier and registry.
4. `tools/make_catalog.py`, `tools/icons.py`, `tests/run_all.py`.
5. `tools/upload_data.py --confirm`, then merge so CI publishes metadata.
6. Run the `portolan:catalog-grader` skill and fix what it reports.
