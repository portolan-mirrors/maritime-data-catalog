# Handoff

## Status

Step 0 of [BUILDER_BRIEF.md](BUILDER_BRIEF.md) is done: the sibling's
tooling and tests are ported and committed, and `CI_LIGHT=1 python3
tests/run_all.py` passes (every gate skips or reports OK; there is nothing
built for it to check yet). There are still no builders, no `catalog/`, no
data, and nothing is published. The research was done by web agents and is
uneven: every claim marked **UNVERIFIED** in `docs/research/` must be
checked on the source page before a builder relies on it.

The registry was revised on 2026-12-03 against three new design documents,
written after the nine dossiers landed:

- [docs/research/gap-analysis.md](research/gap-analysis.md): nineteen
  ranked additions, the candidate directions dropped and why, enhancements
  to existing entries, and the entries that were not worth building.
- [docs/research/derived-collections.md](research/derived-collections.md):
  the design for the whole `derived/` group — eight collections beyond
  `maritime-zones-lookup`, with schemas, sizes, build steps and a license
  lattice to enforce in code.
- [docs/research/styles-plan.md](research/styles-plan.md): the styling
  plan across the catalog.

That revision added 17 source collections and a new
`tools/sources.d/derived.json` with 10 derived entries, and cut four
(see "Build order" below). The registry now holds **86 collections**.

## Research

Nine dossiers in `docs/research/` and the registry drafts in
`tools/sources.d/` were written by web agents on 2026-12-03 and proposed 63
collections; the revision described above brings the registry to 86, each
with a tier and a `license_class`. Several sites were unreachable from the
research environment (msi.nga.mil, some EEA, WWF, UKMTO and Zenodo pages),
so every **UNVERIFIED** item needs a check before its builder is written.
To redo or add a theme, use
[docs/agents/dossier-brief.md](agents/dossier-brief.md). The raw leads from
the first pass are in [docs/research/_leads.md](research/_leads.md).

Verification hotspots, from the agents' reports:

- **NGA msi.nga.mil is 503 site-wide, verified 2026-12-03.** Four
  endpoints — `/api/publications/world-port-index`,
  `/api/publications/asam`, `/api/publications/ngalol/lights-buoys`,
  `/api/publications/ngalol/radio-navaids` — all returned **HTTP 503**
  with an NGA apology page, not 404, from the maintainer's own network.
  The earlier "check from a US network" hypothesis is wrong: the API is
  down or blocking site-wide, not geo-fenced. Tier 1
  `ports/nga-world-port-index` and `maritime-security/nga-asam` are both
  blocked on it, and so are `infrastructure/navigational-aids` and
  `ports/port-approaches`. Retry periodically; the fallbacks (the WPI
  viewer's own exports when the site is up, stale third-party WPI copies,
  the `hrbrmstr/asam` R package, Wayback snapshots) are in
  [gap-analysis.md](research/gap-analysis.md) §0 and are for prototyping,
  not for publishing.
- **EEZ ∩ IHO may carry a non-commercial term.**
  `maritime-zones/marineregions-eez-iho` is tier 1 `open`, but it is the
  intersect of the EEZ layer with IHO Sea Areas, which VLIZ publishes as
  CC BY-NC-SA 4.0. Read VLIZ's licence for the *intersect product* before
  writing that builder. If the NC term propagates, reclass the collection
  and keep it out of `derived/maritime-zones-lookup`, which would
  otherwise be the natural source of the lookup's sea-name column
  ([derived-collections.md](research/derived-collections.md) finding 1).
- **UN/LOCODE's licence conflicts with itself.** UNECE's site terms say
  personal, non-commercial use with no redistribution; the UN/CEFACT
  footer says CC BY 4.0. Ask UNECE for a written answer. Until then
  `ports/un-locode` is built from the `cristan/improved-un-locodes`
  mirror and classed `share-alike`, because the mirror's added
  coordinates are ODbL.
- **ICES Data Policy is not a licence.** `fisheries/ices-statistical-areas`
  is classed `open` provisionally on the strength of "available under the
  terms of the ICES Data Policy". Confirm with accessions@ices.dk; EMODnet
  serves `emodnet:icesareas` under CC BY 4.0 as a licence-clean fallback.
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
  group; add one if more environmental layers arrive. Demoted to tier 3 in
  the meantime: a monthly extent product cannot answer whether there was
  ice at a position on a given day.
- `infrastructure/cable-protection-zones` and
  `shipping-traffic/searoute-marnet-network` both rest on licences read
  from landing pages only. SeaRoute is the weaker of the two: EUPL-1.2
  covers the code, and the MARNET network's own GISCO data terms are
  unread, so its `open` class is provisional and must not be relied on.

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

New in the 2026-12-03 revision, and tier 1 — build these alongside the
list above, and before the blocked ones:

- `derived/mmsi-mid-flag-states`: a non-spatial ~250-row table turning the
  first three MMSI digits into a flag state. The cheapest high-value
  enrichment in the catalog, and it depends on nothing in the registry.
- `ports/un-locode`: resolves the AIS Message 5 free-text destination,
  which is very often a bare LOCODE, to a location. `share-alike` from the
  mirror's ODbL coordinates.
- `infrastructure/boem-wind-lease-areas`: the US Atlantic wind build-out,
  which nothing else in the registry covers.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: the
  first restricted/military-area layer in the registry at all, US waters.

**Tier 2: useful.** EEZ ∩ IHO, MARPOL ECAs, GEBCO, RFMO areas,
ProtectedSeas MPAs, OSM protected areas, US MarineCadastre layers
(fairways, TSS, anchorage areas, pilot boarding areas), SAR regions, and
from the revision: ICES statistical areas and rectangles (the subdivision
FAO Area 27 lacks), the GEBCO undersea-feature gazetteer, EMODnet vessel
density (recent European traffic, where the World Bank raster stops at
2021-02), EMODnet military and munitions areas, regional sea convention
areas, OSM restricted areas and OSM wrecks and obstructions, and GFW
fishing effort (`noncommercial`, but the Zenodo record needs no login).

**Tier 3: restricted or hard.**

- `noncommercial` class: TeleGeography cables and landing points
  (CC BY-NC-SA 3.0), GFW anchorages and offshore infrastructure
  (CC BY-NC 4.0, login).
- `link-only` class: IHO sea areas, ISA contract areas. WDPA, IMB, ReCAAP,
  IMF PortWatch and the SAR regions were removed (issues #1 to #5, #6, #4).
- Hand-digitized: UKMTO/JWC high-risk areas (text and PDF only), now on
  an explicit hold — see decision 3.

**Cut in the revision**, with the reasoning recorded in each file's
`assessed_sources`: `maritime-zones/marineregions-longhurst-provinces` (no
vessel-context value, and its NC term would poison every derived product
that read it), `ports/gfw-distance-from-port` (superseded by
`coast-bathymetry/distance-fields`, and its own note already said to hold it),
`coast-bathymetry/osm-coastlines` (the coastline is the boundary of the
water and land polygons; folded into `osm-water-polygons`), and
`protected-areas/mpatlas` (a second link-only pointer to the same
question; its MPAtlas terms match WDPA, which was removed in issue #1).
`maritime-zones/marineregions-iho-sea-areas` was demoted to `link-only`
rather than cut, and `coast-bathymetry/osm-land-polygons` and
`coast-bathymetry/nsidc-sea-ice-index` to tier 3.

**The `derived` group**, designed in
[derived-collections.md](research/derived-collections.md) and registered in
`tools/sources.d/derived.json`, builds in this order:

`offshore-structures` → `traffic-corridors` → `depth-bands` →
`distance-fields` → `port-approaches` → `sensitive-areas` →
`maritime-zones-lookup` → `risk-areas` → `ocean-context-grid`

`offshore-structures` comes first because `distance-fields` and
`sensitive-areas` should read it rather than its four sources;
`risk-areas` comes after the lookup because its JWC country entries join
to the Marine Regions 12 nm polygons by MRGID; `ocean-context-grid` is
last and optional. `maritime-zones-lookup` is still the featured entry
point, and it is the only one of the nine that is hard-blocked (decision 1
below) — which is why it is not first. Every entry carries an `inputs`
list, and its `license_class` is the most restrictive class among them:
compute that in code (`tools/derived_common.py`), never type it.

Already mirrored elsewhere: check
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog)
before building any GEM tracker, and link to it instead of copying.

## Open decisions (maintainer)

1. **VLIZ rehosting.** Marine Regions data is CC BY 4.0, but the disclaimer
   (https://www.marineregions.org/disclaimer.php) asks that it not be made
   downloadable elsewhere. Ask info@marineregions.org for permission to
   mirror. Until then, build the Marine Regions collections but do not
   upload their data, or publish them as link-only.

   When you write to VLIZ, **ask about the derived, subdivided, re-keyed
   product specifically, not about a mirror.** A transformation published
   with MRGID attribution is an easier ask than a redownloadable copy of
   their shapefiles, and it is the thing the catalog actually needs: this
   decision hard-blocks `derived/maritime-zones-lookup`, the featured
   entry point, and nothing else in the `derived` group
   ([derived-collections.md](research/derived-collections.md) finding 2).
2. **Non-commercial data.** The decision so far: mirror CC BY-NC(-SA) data, marked
   `noncommercial` with clear notices; link-only for no-redistribution
   terms. Confirm per source when the GFW and TeleGeography builders are
   written (GFW needs an account and token).
3. **Piracy and high-risk areas.** msi.nga.mil is 503 site-wide (see the
   hotspots above); IMB and ReCAAP are not redistributable; the JWC and
   UKMTO areas exist only as text and PDF. Decide whether a hand-digitized
   `derived/` collection, with each vertex cited, is worth the effort.
   `maritime-security/ukmto-vra-approx` and `mdat-gog-vra-approx` are now
   on an explicit **hold** in the registry until their coordinates can be
   read off a primary document: publishing approximate war-risk boundaries
   that look authoritative is a liability, whatever the README says.
   `derived/risk-areas` is blocked on this decision.
4. **The MID table's licence basis has gone.** `derived/mmsi-mid-flag-states`
   is built and classed `open`, but the ground for that class has changed and
   the maintainer should confirm it. The registry justified `open` by the USCG
   NAVCEN mirror being a US federal work; NAVCEN returns **HTTP 403 to every
   automated fetch** (curl with the catalog's own client string, and WebFetch,
   on both `/maritime-identification-digits` and
   `/maritime-mobile-service-identity`, re-verified 2026-12-04), and no
   Wayback capture of that path exists. The registry's fallback does not exist
   either: **ITU-R M.585-10 contains no MID table** — it defines the MMSI
   formats and refers the reader to the Preface of ITU List VIIA and RR No. 19
   Section VI — and ITU MARS `table-3.pdf` is a list of abbreviations. The
   builder therefore reads the ITU's own live allocation table at
   <https://www.itu.int/gladapp/Allocation/MIDs>, which is what the ITU's
   [MID page](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx)
   embeds in an iframe. That is a *better* source — first-party and current —
   but ITU's [copyright page](https://www.itu.int/en/Pages/copyright.aspx)
   says "ITU holds copyright in the information available on this Web site,
   unless otherwise stated" and directs reproduction requests to jur@itu.int.
   The only remaining ground for `open` is the one the registry already
   states: the MID-to-administration mapping is a table of facts, and the
   collection republishes those facts plus ISO 3166-1 codes derived here,
   never an ITU document. **Decide:** write to jur@itu.int, or reclass. Retry
   NAVCEN periodically; if it comes back, switch the builder's source and the
   question disappears.
5. **Traffic separation schemes.** There is no open global TSS layer.
   Options: OSM seamark tags (patchy), US MarineCadastre (US only), or
   leave it out.
6. **Ops sync.** Add this repository to `sync/manifest.yml` in
   portolan-ops so the ops-sync blocks stay current.

## First-build checklist

1. ~~Step 0 of [BUILDER_BRIEF.md](BUILDER_BRIEF.md): copy and rename the
   sibling's tooling and tests.~~ Done; `CI_LIGHT=1 python3
   tests/run_all.py` passes.
2. ~~Merge `tools/sources.d/*.json` into `tools/sources.json` with the
   group list and the `featured` entry.~~ Done: `marcommon.registry()`
   merges them at read time, so collections stay one file per theme and
   `tools/sources.json` holds only the groups and `featured`.
3. One builder per Tier 1 collection, in the order above. Re-verify each
   source as you go and fix the dossier and registry.
4. `tools/make_catalog.py`, `tools/icons.py`, `tests/run_all.py`.
5. `tools/upload_data.py --confirm`, then merge so CI publishes metadata.
6. Run the `portolan:catalog-grader` skill and fix what it reports.
