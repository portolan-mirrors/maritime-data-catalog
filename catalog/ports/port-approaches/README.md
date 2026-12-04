# Port approaches: berth, anchorage and fairway partition

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Open Data Commons Open Database License 1.0 (share-alike, inherited from the OSM input)](https://opendatacommons.org/licenses/odbl/1-0/). Share-alike: attribution is required, and a database derived from this one must be released under the same terms.

29,793 polygons that partition the water around every OSM-mapped port and US waters into `port_area`, `anchorage` or `fairway`, so a vessel position answers "is this at berth, at anchor, or in a fairway" with one `ST_Intersects`, built here from three collections in this catalog. This is a degraded build: the NGA World Port Index input is unavailable (msi.nga.mil has returned HTTP 503 site-wide since at least 2026-12-03); the two WPI-ring zone kinds, `inner_approach` and `approach`, are reserved in the schema but carry no rows yet, and `wpi_port_number` / `harbor_size` / `radius_km` are null on every row. WPI approach rings will be appended, not inserted, when NGA's service returns (the registry entry tracks this). What ships now: 26,459 `port_area` polygons from OSM harbour/port/marina mapping, 2,870 `anchorage` polygons (OSM-mapped anchorages plus US 33 CFR 110 anchorage grounds), and 464 `fairway` polygons (US NOAA ENC fairways, lanes and traffic zones), each erased where a higher-priority zone overlaps it, so the result is a partition rather than a pile of overlapping candidates. ODbL-licensed OSM polygons are the only global source of port-area geometry, which makes this collection `share-alike`: see "Inputs and licenses" for the obligation. See the [agent guide](AGENTS.md) for the join keys, the priority-difference rule and tested queries, and the [design note](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) for why this collection exists.

## Inputs and licenses

This collection holds no data of its own. Every row comes from one of three collections in this
catalog, and carries `geometry_origin` to say which:

| Input collection | Rows used | Producer | License | Class |
|---|---|---|---|---|
| [`ports/osm-harbours`](../../ports/osm-harbours/README.md) | 28,590 | OpenStreetMap contributors | [Open Data Commons Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) | `share-alike` |
| [`ports/marinecadastre-anchorage-areas`](../../ports/marinecadastre-anchorage-areas/README.md) | 739 | U.S. Coast Guard | [US Government work; use constraint "For coastal and ocean planning."; access constraints none](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |
| [`shipping-traffic/noaa-shipping-fairways-lanes`](../../shipping-traffic/noaa-shipping-fairways-lanes/README.md) | 464 | NOAA Office of Coast Survey | [US Government work; use constraint: coastal and ocean use planning, not for navigation](https://www.fisheries.noaa.gov/inport/item/39986) | `open` |

The World Port Index, `ports/nga-world-port-index` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/ports-anchorages.json)), is the design's fourth input and is not read by this
build: see "Degraded build: no World Port Index" below and in AGENTS.md.

[OpenStreetMap](https://www.openstreetmap.org/copyright)'s ODbL licence makes this collection
`share-alike`: `tools/derived_common.py` computes the class from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md)), and the builder fails if the computed class and the
registry entry disagree. **Share-alike, and it is a real cost**: OSM port-area polygons
(28,590 of the 29,793 rows here) are the only global source of port-area geometry;
without them this layer would degrade further, to concentric circles around point centroids with
no way to say "at berth". The ODbL permits copying, distributing and adapting this collection,
requires credit to OpenStreetMap, and requires that a database derived from it also be released
under the ODbL. OSM's own wording
([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)):

> OpenStreetMap® is open data, licensed under the Open Data Commons Open Database License
> (ODbL) by the OpenStreetMap Foundation (OSMF).

Input versions pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)):

- [`ports/osm-harbours`](../../ports/osm-harbours/README.md): Overpass osm_base timestamp of the extract; see maritime:source_release
- [`ports/marinecadastre-anchorage-areas`](../../ports/marinecadastre-anchorage-areas/README.md): 2022-11-17 CFR basis; zip modified 2023-10-26
- [`shipping-traffic/noaa-shipping-fairways-lanes`](../../shipping-traffic/noaa-shipping-fairways-lanes/README.md): zip 2020-11-09; record updated 2026-03-04

Built at `2026-12-04T22:27:28Z` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt, or when the World Port Index becomes reachable and the fourth input can be added.

## What a row is

One row per partitioned polygon part: a contiguous area that is exactly one of `port_area`,
`anchorage` or `fairway`, after the lower-priority candidates are cut away wherever a
higher-priority one overlaps them.

| `zone_kind` | Rows | km² (after differencing) |
|---|---:|---:|
| `port_area` | 26,459 | 4,129 |
| `anchorage` | 2,870 | 14,499 |
| `fairway` | 464 | 1,281,448 |

| `geometry_origin` | Rows |
|---|---:|
| `osm` | 28,590 |
| `marinecadastre` | 739 |
| `noaa` | 464 |

| `geometry_origin` | `zone_kind` | Rows |
|---|---:|---:|
| `marinecadastre` | `anchorage` | 739 |
| `noaa` | `fairway` | 464 |
| `osm` | `anchorage` | 2,131 |
| `osm` | `port_area` | 26,459 |

The priority-difference step works as follows (dossier section 4, step 4, degraded to three tiers):

1. Normalize OSM `area` polygons tagged anything but `anchorage` (port, harbour, harbour basin,
   marina) to `zone_kind='port_area'`, priority 1; OSM `area` polygons tagged `anchorage`, plus
   every MarineCadastre 33 CFR 110 anchorage ground, to `zone_kind='anchorage'`, priority 2; every
   NOAA fairway/lane/zone polygon to `zone_kind='fairway'`, priority 3.
2. `ST_MakeValid`, then `ST_Dump` to single polygons (OSM and MarineCadastre both publish
   MultiPolygon).
3. `ST_Difference` each `anchorage` polygon against the union of all `port_area` polygons; each
   `fairway` polygon against the union of `port_area` and the now-differenced `anchorage`
   polygons. A row that differences down to nothing is dropped, not kept empty.
   180 of 2,843 anchorage parts intersected an
   overlapping port area and were clipped (41 of those clipped away to
   nothing entirely, and dropped); 37 of 332 fairway
   parts intersected a port area or anchorage and were clipped (0 dropped
   entirely).
4. `ST_Dump` again (a difference can split one polygon into several), compute `area_km2` in
   EPSG:6933 (this group's equal-area metric CRS; `ST_Transform` always labelled source
   `'OGC:CRS84'`, never `'EPSG:4326'`, per AGENTS.md's axis-order rule), and assign `approach_id`.

What this does not resolve is overlap *within* one tier. `port_area` rows are not differenced
against each other, so a marina polygon inside a harbour-basin polygon inside a port polygon (a
documented OSM quirk, see [`ports/osm-harbours`](../../ports/osm-harbours/README.md) "Quirks") still produces more than one `port_area`
row at the same point. The partition is exact *across* `zone_kind`, not within one.

Geometry is polygon, OGC:CRS84, `ST_MakeValid`, one simple polygon per row
(0 invalid after the pipeline; 0 expected). No row spans more than 180 degrees of
longitude (checked at build time), so nothing here straddles the antimeridian.

## Degraded build: no World Port Index

The design (`derived-collections.md` section 4) specifies a fourth input, `ports/nga-world-port-index` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/ports-anchorages.json)), which
supplies two things this build does not have:

- Harbor-size rings. WPI gives every port a `harbor_size` (large/medium/small) and this
  collection was designed to buffer each port centroid into concentric rings
  (`zone_kind='inner_approach'` and `'approach'`) at a radius keyed to that size. No ring exists
  in this build. `zone_kind`, `harbor_size` and `radius_km` are reserved columns: the two ring
  values are valid `zone_kind` values that occur in zero rows here, and `harbor_size` /
  `radius_km` are null on every row.
- The port join. WPI's `wpi_port_number` was meant to tie every OSM and MarineCadastre
  polygon back to its nearest named port within 25 km. `wpi_port_number` is null on every row
  of this build. `port_name` instead carries whatever name the row's own source publishes
  (OSM `name`/`seamark:name`, the 33 CFR 110 anchorage name, or the NOAA ENC object name), a
  weaker, per-source name rather than an authoritative port name.

msi.nga.mil has returned HTTP 503 on every WPI endpoint, site-wide, since at least 2026-12-03
(re-checked at this build's run time); see the registry entry's `notes` for the verification
history. WPI approach areas will be appended when NGA's service returns. That rebuild adds
rows and fills the three reserved columns; it does not renumber `approach_id` on any row this
build already ships, because `inner_approach` / `approach` are appended as new rows, never
inserted into the middle of the existing priority order.

## Coverage is uneven, and by design

- `port_area` and the OSM half of `anchorage` are worldwide (wherever OSM mapped a polygon;
  density follows the mapper community, exactly as [`ports/osm-harbours`](../../ports/osm-harbours/README.md) documents for itself).
- The MarineCadastre half of `anchorage`, and every `fairway` row, are US waters only.
  `country_iso3` is `USA` on those rows and null on the OSM-origin rows (OSM carries no reliable
  country code on most harbour polygons). A null `country_iso3` is not "unknown country"; it is
  "this row's source does not publish one".
- Outside the OSM mapper community's reach and outside US waters, this collection has no
  `anchorage` or `fairway` row at all. An empty query result there means no source, not no
  anchorages or fairways; see [`shipping-traffic/noaa-shipping-fairways-lanes`](../../shipping-traffic/noaa-shipping-fairways-lanes/README.md) and [`ports/marinecadastre-anchorage-areas`](../../ports/marinecadastre-anchorage-areas/README.md) for their own
  coverage statements.

## Quirks and unfit uses

- This is a degraded build (see "Degraded build: no World Port Index" above): no
  `inner_approach` / `approach` rings, `wpi_port_number` / `harbor_size` / `radius_km` null on
  every row, `port_name` per-source rather than authoritative.
- `port_area` can still overlap itself. The priority-difference only resolves overlap across
  `zone_kind` tiers, not within `port_area`; see "What a row is" above.
- `approach_id` for MarineCadastre and NOAA rows is a surrogate, built from a deterministic
  row ordering over this build's input files (`marinecadastre:<n>`, `noaa:<n>`), because neither
  source publishes a persistent per-polygon id. It is stable only as far as a rebuild preserves
  that ordering; the OSM-origin half of `approach_id` (`osm:<harbour_id>`) is fully stable,
  because OSM element ids are.
- Only area-geometry OSM rows are included. `ports/osm-harbours` also carries point and line
  rows for the same tags (a harbour mapped as a single node, for instance); those have no extent
  to partition with and are left out of this collection entirely. Query [`ports/osm-harbours`](../../ports/osm-harbours/README.md)
  directly for those.
- This is not a navigational product. These are OSM, 33 CFR 110 and ENC-derived polygons through
  a partition step, not a chart. Use the official chart or notice to mariners for navigation.

## Fixing the data

Nothing here is directly fixable. An error in a polygon's shape or name is an error in one of the
three inputs: follow `geometry_origin` to [`ports/osm-harbours`](../../ports/osm-harbours/README.md), [`ports/marinecadastre-anchorage-areas`](../../ports/marinecadastre-anchorage-areas/README.md) or
[`shipping-traffic/noaa-shipping-fairways-lanes`](../../shipping-traffic/noaa-shipping-fairways-lanes/README.md) for that source's own reporting route. An error in the
priority-difference, the surrogate ids or the WPI omission is a bug in
`tools/collections/build_port-approaches.py` and belongs in this catalog's
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [The design note for the derived group](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md), section 4, which specifies this collection
- [AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The three input collections, in the table above, and `ports/nga-world-port-index` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/ports-anchorages.json)), the fourth input this build
  does not yet have
- This catalog's research dossiers
  [docs/research/ports-anchorages.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md) and
  [docs/research/traffic-infrastructure.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`port-approaches.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/port-approaches.parquet) | 13.9 MB |
| PMTiles | [`port-approaches.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/port-approaches.pmtiles) | 31.2 MB |
| GeoParquet | [`port-approaches-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/port-approaches-subdivided.parquet) | 14.3 MB |

Row count: 29,793 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Zone kind (berth, anchor, fairway) (default) | Default. `match` on `zone_kind`: rust for `port_area` (the berth), amber for `anchorage`, cooling to slate-teal for `fairway`, warmest at the berth and coolest in open water, per the design note. This is a degraded build: only these three values occur; `inner_approach` and `approach`, the World Port Index ring zones, are reserved but empty until NGA's service returns (see AGENTS.md). |
| Source collection (provenance) | `match` on `geometry_origin`: slate for OpenStreetMap (worldwide coverage, share-alike), amber for MarineCadastre anchorages (US only), warm slate for NOAA fairways (US only). Shows the coverage footprint each input has: everywhere OSM mapped a polygon, versus US waters only for the other two. |
| Polygon size (km²) | `step` on `area_km2`, the same rust-to-slate ramp as the default style, pale for the smallest berth polygon through to the largest fairway zone, a provenance read on how fragmented the partition is after the priority-difference step. |
| Named or unnamed | `match` on the derived `name_status`: amber where `port_name` is populated, pale slate where it is not. Most MarineCadastre and NOAA rows carry a name; OSM polygon names are uneven, the same completeness gap ports/osm-harbours documents for itself. |
| Plain overlay | One slate colour for every polygon. Use it as a backdrop under a vessel track layer. Carries no legend, because the colour is constant. |

## Source and license

Producer: [Portolan maritime-data-catalog](https://github.com/portolan-mirrors/maritime-data-catalog).
Original source: [Port approach partition: berth, anchorage, approach, fairway (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog).

Mirrored release: **rebuilt when an input changes; carries derived_at and input_versions**.

License: [Open Data Commons Open Database License 1.0 (share-alike, inherited from the OSM input)](https://opendatacommons.org/licenses/odbl/1-0/). SHARE-ALIKE, and that is a real cost: ports/osm-harbours (ODbL) is the only global source of port-area POLYGONS, and without it the layer degrades to concentric circles around WPI centroids. Endorsed with the share-alike obligation stated FIRST in the README, per AGENTS.md. An ODbL-free fallback exists - a WPI-rings-only variant at `open` - but WPI positions are harbour centres, not berths, so the open variant cannot say 'at berth'.

Attribution: *Derived by the Portolan maritime-data-catalog from the NGA World Port Index, NOAA MarineCadastre, NOAA fairways and OpenStreetMap (ODbL); see the inputs table in the collection README.*

Cite as: *Portolan maritime-data-catalog. ports/port-approaches. Built from the collections listed in its inputs field; cite those producers as well, including (c) OpenStreetMap contributors (ODbL).*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
