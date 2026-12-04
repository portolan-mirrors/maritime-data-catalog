<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Agents MUST read the complete contents of [norms](https://github.com/portolan-sdi/portolan-ops/blob/main/norms) and [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) before starting work, with no exceptions, ever.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include `### Priority` with one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`. The writing hook denies a body that skips its form, and issue governance flags one.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>. Canonical URLs live in [copy/urls.md](https://github.com/portolan-sdi/portolan-ops/blob/main/copy/urls.md). Do not hardcode variants.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

## This Repository

The git-backed Portolan catalog of global maritime data: maritime zones,
protected areas, ports and anchorages, offshore infrastructure, submarine
cables, maritime security areas, fishing areas, shipping traffic, coastlines
and bathymetry. It will publish to
`s3://portolan-mirrors/maritime-data-catalog` and be served at
https://data.source.coop/portolan-mirrors/maritime-data-catalog.

The catalog exists to be **joined**. Its main consumer is a Portolan catalog
of AIS vessel positions and PlanetScope ship detections. A reader takes a
vessel point and asks: which EEZ or territorial sea is it in, is it in a port
or anchorage, in a protected area, near a platform or cable, in a risk area,
in which fishing area, how far from shore. Every design choice below serves
that query.

**Status: scaffold only.** No builders, no data, no `catalog/` yet. Read
[docs/HANDOFF.md](docs/HANDOFF.md) before anything else: it holds the build
order, the open decisions and the first-build checklist.

### Read before you change anything

1. [docs/HANDOFF.md](docs/HANDOFF.md): status, tiers, open decisions, next steps.
2. [docs/BUILDER_BRIEF.md](docs/BUILDER_BRIEF.md): how to bring the tooling
   in from the sibling catalog, and the rules every builder follows.
3. `docs/research/*.md`: one cited dossier per theme. Every column
   description and every claim in the published docs must trace to a
   dossier, to the producer's own pages, or to a query run at build time.
   Claims marked **UNVERIFIED** must be checked on the source page before a
   builder relies on them.
4. `tools/sources.d/*.json`: the draft registry. One entry per proposed
   collection with group, tier, join role, license and source URLs. All
   entries start `built: false`.

### Skills to use

- `portolan:git-backed-catalog` for repository shape, CI and publishing.
- `portolan:portolan-bootstrap` for each source: research, conversion,
  documentation, styles.
- `portolan:portolan-thumbnails` for thumbnails.
- `portolan:catalog-grader` before you call the catalog done.

### Sibling to copy

The layout and tooling copy
[portolan-mirrors/global-airports-catalog](https://github.com/portolan-mirrors/global-airports-catalog),
which itself copies `global-energy-monitor-catalog`. Same maintainer, same
gates. Do not invent new tooling where the sibling has it; copy and rename
(see the brief). Its `AGENTS.md` sections "Generated files", "Builders" and
"Publishing" apply here unchanged unless this file says otherwise.

### Catalog shape: subcatalogs by theme, licenses up front

Groups split by **what the data is**, because a reader navigates by theme
("I need ports"), not by license. A collection lives at
`catalog/<group>/<id>/` and its STAC id is `<group>/<id>`. The collection id
names the source (`nga-world-port-index`, `osm-harbours`, `wdpa-marine`), so
several sources for one theme sit side by side and the reader compares them.

| Group | Holds |
|---|---|
| `maritime-zones` | EEZ, territorial seas, contiguous zones, internal and archipelagic waters, high seas, ECS, IHO sea areas, ECAs, Longhurst, ecoregions |
| `protected-areas` | MPAs: WDPA (link-only), ProtectedSeas, OSM, regional sets |
| `ports` | ports, harbours, anchorages, UN/LOCODE |
| `infrastructure` | offshore platforms, wind farms, oil and gas, submarine cables and landing points, pipelines |
| `shipping-traffic` | traffic density rasters, fairways, traffic separation schemes, chokepoints |
| `maritime-security` | piracy and armed robbery incidents, high-risk and listed areas |
| `fisheries` | FAO fishing areas, RFMO and ICES areas, fishing effort |
| `coast-bathymetry` | water and land polygons, coastlines, distance to shore, bathymetry, undersea feature names |
| `derived` | cross-theme aggregates built from inputs in several themes: the maritime-zones lookup, sensitive areas, the MMSI flag-state table. An aggregate built from one theme's inputs lives in that theme (depth-bands, distance-fields, port-approaches, offshore-structures, traffic-corridors). |

### Licenses: prominent, not structural

The sources range from public domain to non-commercial to "do not
redistribute". Readers must see that before they use a collection, so:

- Every registry entry has a `license_class`: `open` (public domain, CC0,
  CC BY), `share-alike` (ODbL, CC BY-SA), `noncommercial` (any NC term), or
  `link-only` (terms forbid redistribution).
- The root README and description carry a **Licenses** section: what the
  four classes mean, and a table of every collection with its group,
  license and class. `tools/make_catalog.py` generates it from the registry.
  Each group README carries the same table filtered to its collections.
- A collection's README and description open with a license line in the
  producer's words, with the URL. `noncommercial` and `link-only`
  collections put a bold notice first; `share-alike` ones state the
  share-alike obligation.
- Add a STAC keyword per class (`license:open`, `license:share-alike`,
  `license:noncommercial`, `license:link-only`) so a browser or agent can
  filter on it.
- `link-only` collections carry no data assets. They hold the metadata, a
  `source`-role link to the producer's download page, the terms that forbid
  mirroring, and a `related` link to the open alternative in this catalog.
  Never download their data into `staging/publish/`.
- Derived collections list every input license and take the most
  restrictive class of their inputs (an ODbL input makes it share-alike,
  an NC input makes it noncommercial). Keep NC inputs out of
  `maritime-zones-lookup` so the featured layer stays usable by anyone.
- Some sources ask that data not be rehosted even where the license allows
  it (VLIZ Marine Regions). Respect the open decision in HANDOFF; do not
  publish such data until the maintainer records the answer there.

### Built for the join

- Every polygon and point collection carries a stable, documented key
  (`<source>_id`, the producer's own id where one exists) and a
  human-readable `name`.
- Geometry in CRS84, valid (`ST_MakeValid`), split at the antimeridian.
  Use the producer's -180..180 variant where one exists, never 0..360.
- Large polygons (EEZs, high seas, FAO areas) get a companion
  `*-subdivided` GeoParquet (ST_Subdivide-style, about 256 vertices per
  part, same key columns) so point-in-polygon joins over millions of AIS
  points stay fast. The un-subdivided file stays the default asset.
- Each collection's AGENTS.md has a working DuckDB recipe that joins
  sample vessel points to it. `tests/test_queries.py` runs it.
- The featured entry point is a `derived/maritime-zones-lookup` collection:
  one flat, subdivided polygon table with `zone_id`, `zone_kind`
  (eez, territorial_sea, contiguous_zone, internal_waters, high_seas,
  fao_area, ...), `name`, `sovereign`, `source_collection`. It is a
  convenience over the source collections, never a replacement; build it
  last.

### Generated files: edit the generator

Same as the sibling: everything under `catalog/` is generated by
`tools/make_catalog.py` and `tools/collections/build_<id>.py`. Edit the
generator, not the output.

### Environment notes

The maintainer's Mac is short of disk. Rasters (World Bank density, GEBCO)
and OSM extracts are large; build them in a cloud workspace. Builders
re-download everything, so a fresh checkout rebuilds with
`tools/build_all.sh`. Never write a key or token into this repository, into
`catalog/`, or into a URL the metadata records; pass it in the environment
(GFW needs `GFW_API_TOKEN` if a GFW collection is built).

### Working efficiently

`CLAUDE.md` is overwritten by ops sync, so these notes live here.

- `sources/` and `staging/` hold downloads and built data: query them with
  DuckDB, never read them (`.claude/settings.json` denies it).
- `catalog/` is generated: edit the builder, not the output.
- Dossiers in `docs/research/` are long: grep for the source you need.
- Run one test file (`python3 tests/test_queries.py`) before
  `python3 tests/run_all.py`.
