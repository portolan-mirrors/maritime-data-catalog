# Brief for dossier agents — maritime-data-catalog

Repo: /Users/cholmes/repos/maritime-data-catalog (new, git-backed Portolan catalog, publishes to
Source Cooperative at portolan-mirrors/maritime-data-catalog). Purpose: global maritime features and
regions as GeoParquet/PMTiles (rasters as COG), to spatially join with a Portolan catalog of AIS
vessel positions and PlanetScope ship detections (label each point: in port, at anchorage, in EEZ /
territorial sea / MPA, near platform / cable, in risk area, in fishing area, in shipping lane).
This session only writes research dossiers and a draft registry; a later session builds.

Read first: docs/research/_leads.md (leads from earlier research; "verified" items were read
on source pages). Re-verify the key facts for YOUR themes with WebFetch/WebSearch: current version,
download URL (try a HEAD/GET with curl -sI to confirm it resolves; do not download big files),
format, license text (quote the exact wording + URL), attribution wording, cadence. Spend at most
~15 web calls per theme. Never invent; mark anything unconfirmed as **UNVERIFIED**.

## Dossier format: docs/research/<theme>.md
- Title, "Research date: 2026-12-03", provenance tags: **[A]** attested on producer page (URL),
  **[R]** researched from another page (URL), **UNVERIFIED**.
- "## TL;DR" bullets: what to build, which group, what to skip and why.
- One "##" section per source: publisher, URLs (landing, download/API), format, geometry, version,
  size, license (exact quote + URL), attribution, cadence, key columns if known, AIS-join notes
  (what label it gives a vessel point; geometry validity / antimeridian / 0-360 issues; whether to
  subdivide large polygons for join speed), proposed collection id(s) and group, open questions.
- Plain, direct English. No marketing. Keep each dossier under ~250 lines.

## Groups (subcatalogs, split by license; a collection's STAC id is <group>/<id>)
- marineregions  — VLIZ Marine Regions products (CC BY 4.0; NC-SA ones go to noncommercial)
- openstreetmap  — OSM-derived (ODbL); never mix ODbL into other groups except derived
- public-domain  — US Gov works (NGA, NOAA, BOEM, MarineCadastre)
- open           — CC BY / CC0 / similar from other producers (FAO, World Bank, EMODnet, GEM, GEBCO...)
- noncommercial  — CC BY-NC / CC BY-NC-SA data we mirror with clear notices (TeleGeography, IHO, GFW)
- link-only      — terms forbid redistribution: metadata-only collection, source-role links upstream,
                   no data assets; README names the open alternative
- derived        — built in this repo from others (e.g. combined region lookup, distance to port)

## Registry: tools/sources.d/<theme>.json
{"collections": [...], "assessed_sources": [...]} — one collection entry per proposed collection:
id (kebab-case), group, built: false, tier (1|2|3), join_role (one short phrase, e.g.
"label point with EEZ sovereign"), geometry ("polygon"|"line"|"point"|"raster"|"none"),
source_cache, source_name, source_page, license (SPDX id or "other"), license_title, license_url,
license_note, attribution, citation, release, providers [{name, description, roles:[producer,
licensor], url}], source_assets [{key, href, type, title}] (upstream originals), links (optional).
Tier 1 = open + high join value; 2 = useful; 3 = restricted/needs permission/hard.
assessed_sources rows: {"name","url","verdict":"rejected"|"deferred","reason"}.
Validate with: python3 -m json.tool <file> > /dev/null

Write only your own files. Do not git commit. Final reply: <=150 words — files written, the
proposed collections with group+tier, and the biggest open questions.
