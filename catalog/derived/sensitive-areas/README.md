# Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/).

20,712 sensitive areas in one table, normalized here from seven collections in this catalog: 5,403 marine protected areas (NOAA and Natura 2000), 4,722 submarine cable corridors, 8,934 platform/installation safety zones, 1,231 offshore wind farms and 422 US danger zones and restricted areas. Answers 'is this vessel somewhere it should not be loitering or anchoring' - anchor-drag risk over a cable, fishing inside an MPA, drifting into a platform's 500 m safety zone - in one `ST_Intersects`. Platform safety zones and most EMODnet cable corridors are buffers this catalog computed (`buffer_m` records the radius); MPAs, US restricted areas, NOAA's own charted cable corridors and most wind-farm outlines are a producer's polygon, passed through unbuffered. **Coverage is the US and European seas only, not global**: `protected-areas/protectedseas-navigator`, the one source that would add global MPA coverage, is not yet built (see HANDOFF), and cables/platforms/wind farms are US+EU+Gulf of Mexico by construction. `coverage_region` is on every row so a reader does not mistake a gap for safety. See the [agent guide](AGENTS.md) for the join keys and tested queries, and the [design note](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) for why this collection exists.

## Inputs and licenses

This collection holds no data of its own. Every row comes from one of seven collections in
this catalog, and carries `source_collection` and `source_id` to say which row of which one:

| Input collection | Producer | License | Class |
|---|---|---|---|
| [`protected-areas/noaa-mpa-inventory`](../../protected-areas/noaa-mpa-inventory/README.md) | NOAA National Marine Protected Areas Center | [US Government work, public domain](https://www.fisheries.noaa.gov/inport/item/69506) | `open` |
| [`protected-areas/eea-natura2000-marine`](../../protected-areas/eea-natura2000-marine/README.md) | European Environment Agency | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) | Portolan maritime-data-catalog | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md) | NOAA Office for Coastal Management | [US Government work, public domain (17 U.S.C. 105)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |
| [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md) | Cogea Srl for EMODnet Human Activities | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md) | Cogea Srl for EMODnet Human Activities | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`maritime-security/marinecadastre-danger-zones-restricted-areas`](../../maritime-security/marinecadastre-danger-zones-restricted-areas/README.md) | U.S. Army Corps of Engineers | [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |

All seven inputs are `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md)), raises on a `link-only` input, and the builder
fails if the computed class and the registry entry disagree.

Three inputs the design considered are deliberately left out.
`protected-areas/protectedseas-navigator` is not built: it is blocked on the ProtectedSeas
written-permission question recorded in `docs/HANDOFF.md`, and it is the only input that
would make MPA coverage here global rather than US+EU. `infrastructure/boem-gom-pipelines`,
though built, is not read this release: `pipeline_corridor` is a value in this collection's
`sensitivity_kind` vocabulary with no row in this build (reserved, the way
`ports/port-approaches` reserves `inner_approach`/`approach`), to be appended later without
renumbering anything. `infrastructure/emodnet-oil-gas-installations` and
`infrastructure/emodnet-wind-farms` are not read directly: this collection reads
[`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) instead, which already normalizes and deduplicates those two plus
BOEM platforms and NOAA wrecks/obstructions (`duplicate_of IS NULL` only; `wreck` and
`obstruction` rows are excluded, since a charted hazard is a navigation hazard, not a place a
vessel is told to avoid loitering near).

Input versions pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)):

- [`protected-areas/noaa-mpa-inventory`](../../protected-areas/noaa-mpa-inventory/README.md): **feature service titled 'NOAA Marine Protected Areas Inventory 2024', AGOL item modified 2026-10-22 (read 2026-12-04); the zip on the inventory page is still the 2023 release**
- [`protected-areas/eea-natura2000-marine`](../../protected-areas/eea-natura2000-marine/README.md): **EEA end-2024 release, as processed by Cogea for EMODnet Human Activities on 2026-02-06 (release id EMODnet_HA_Environment_Natura2000_end2024_20260206)**
- [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md): **rebuilt when an input changes; carries derived_at and input_versions**
- [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md): **data through 2024-09-30; file 2025-02-19**
- [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md): **2026-11-02, dataset EMODnet_HA_Cables_Telecommunication_20261102 (record dateStamp 2026-11-04; annual)**
- [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md): **2026-11-02, dataset EMODnet_HA_Cables_Power_20261102 (record dateStamp 2026-11-04; annual)**
- [`maritime-security/marinecadastre-danger-zones-restricted-areas`](../../maritime-security/marinecadastre-danger-zones-restricted-areas/README.md): **zip Last-Modified 2022-10-27**

Built at `2026-12-04T22:30:44Z` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt; nothing here is fetched from a producer.

## What a row is

One row per sensitive area, as one of seven sources defines it:

| `sensitivity_kind` | Rows | Share |
|---|---:|---:|
| platform_safety_zone | 8,934 | 43.1% |
| mpa | 5,403 | 26.1% |
| cable_corridor | 4,722 | 22.8% |
| wind_farm | 1,231 | 5.9% |
| restricted_area | 422 | 2.0% |

| Input (`source_collection`) | `sensitivity_kind` | Rows |
|---|---:|---:|
| infrastructure/emodnet-power-cables | cable_corridor | 1,149 |
| infrastructure/emodnet-telecom-cables | cable_corridor | 756 |
| infrastructure/noaa-submarine-cables-us | cable_corridor | 2,817 |
| infrastructure/offshore-structures | platform_safety_zone | 8,934 |
| infrastructure/offshore-structures | wind_farm | 1,231 |
| maritime-security/marinecadastre-danger-zones-restricted-areas | restricted_area | 422 |
| protected-areas/eea-natura2000-marine | mpa | 4,418 |
| protected-areas/noaa-mpa-inventory | mpa | 985 |

Total area per kind (overlaps included - rows of different kinds, and occasionally the same
kind from different sources, can cover the same water, so these do not sum to one
non-overlapping total):

| `sensitivity_kind` | Total area (km2) | Rows |
|---|---:|---:|
| mpa | 4,884,631.3 | 5,403 |
| restricted_area | 560,990.3 | 422 |
| cable_corridor | 262,021.2 | 4,722 |
| wind_farm | 146,254.1 | 1,231 |
| platform_safety_zone | 6,972.1 | 8,934 |

This collection applies no priority-difference partition. Unlike `ports/port-approaches`, it
does not erase one kind's geometry under another's. A vessel loitering over a cable inside an
MPA has two independent reasons to be flagged, and overlaps are real and left in the data;
`sensitive_id` is still a unique, stable key (checked at build time).

## Buffers: computed here vs. a producer's own polygon

`buffer_m` is non-null on 11,470 of 20,712 rows (radii in this build:
463.0 m, 500.0 m):

- **Platform / installation safety zones** (8,934 rows): a
  500 m buffer in EPSG:6933 around each [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) point
  with `structure_kind` `platform` or `oil_gas_installation`
  (`duplicate_of IS NULL`). 500 m is the maximum a coastal State may
  declare under
  [UNCLOS article 60(5)](https://www.un.org/depts/los/convention_agreements/texts/unclos/UNCLOS-TOC.htm):
  "reasonable safety zones ... around ... installations and structures ... shall not exceed a
  distance of 500 metres around them, measured from each point of their outer edge". This
  collection applies that maximum uniformly; an individual coastal State's actual declared
  zone for a specific structure may be smaller.
- **EMODnet cable corridors** (1,905
  rows): a 0.25 nmi (463 m) buffer in EPSG:6933 around each
  charted line, [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md) and [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md). NOAA's own
  submarine-cable collection, [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md), is **not** buffered here: it already
  publishes a charted corridor polygon, not a line (see that collection's own README).
- **Wind farms with no published outline** (631 of 1,231
  rows): the same 500 m buffer as a platform, around the
  [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) representative point. This almost certainly understates a
  working farm's true extent, which is normally many times larger than one platform's
  safety zone; it is the best available approximation when no outline exists, documented
  rather than silently shipped. The remaining 600 wind-farm rows carry
  EMODnet's own farm outline (from `offshore-structures-wind-farm-polygons.parquet`) and are not
  buffered at all.
- **Everything else** (MPAs, US restricted areas, NOAA's own cable corridors): a producer's
  polygon, passed through with `ST_MakeValid` (and, for the few rows DuckDB resolved to a
  `GEOMETRYCOLLECTION`, `ST_CollectionExtract(..., 3)` to keep only the polygon parts).
  `buffer_m` is null.

## Coverage: not global, and silence is not absence

| `coverage_region` | Rows | Share |
|---|---:|---:|
| eu | 9,171 | 44.3% |
| gom | 7,317 | 35.3% |
| us | 4,224 | 20.4% |

- **`us`**: NOAA MPAs, US danger zones/restricted areas, and NOAA's own charted cable
  corridors - all from US federal sources.
- **`eu`**: Natura 2000 marine sites and EMODnet's telecom/power cable corridors - European
  seas, EMODnet Human Activities' own coverage.
- **`gom`**: BOEM Gulf of Mexico platform safety zones, via [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md).

Everywhere else holds MPAs, cables and platforms this collection has **no row for at all**.
The single biggest gap is global MPA coverage: WDPA is `link-only` (no data to mirror), and
`protected-areas/protectedseas-navigator`, the one source that would close most of the rest of
the gap, is blocked on a written-permission question and not built (`docs/HANDOFF.md`). An
empty `ST_Intersects` result outside the `us`/`eu`/`gom` footprints above means **no source**,
not "nothing sensitive is there": treat a global "is this safe" question as unanswerable from
this collection alone.

## `protection_level`: each producer's own field, not one scale

Populated only for `mpa` and `restricted_area` rows (5,825 of 20,712 total), and
even there it is not cross-walked to one vocabulary: it is each producer's own field, carried
under one column name:

| `sensitivity_kind` | Value | Rows |
|---|---:|---:|
| mpa | SCI (Special Conservation Interest) | 3,068 |
| mpa | SPA (Special Protection Areas) | 864 |
| mpa | Uniform Multiple Use | 658 |
| mpa | Both SPA and SCI | 486 |
| mpa | No Take | 158 |
| mpa | Zoned Multiple Use | 67 |
| mpa | No Access | 57 |
| mpa | Zoned w/No Take Areas | 36 |
| mpa | No Impact | 9 |
| restricted_area | Restricted Area | 260 |
| restricted_area | Danger Zone | 148 |
| restricted_area | Danger Area | 5 |
| restricted_area | Prohibited Area | 3 |
| restricted_area | Restricted Airspace | 2 |
| restricted_area | Test Area | 1 |
| restricted_area | Naval Operations Area | 1 |
| restricted_area | Missile Testing Area | 1 |
| restricted_area | Torpedo Testing Area | 1 |

[`protected-areas/noaa-mpa-inventory`](../../protected-areas/noaa-mpa-inventory/README.md) publishes its own `protection_level`, an access-restriction scale
(No Take, No Access, Uniform Multiple Use, Zoned Multiple Use, Zoned w/No Take Areas, No
Impact), carried through unchanged. [`protected-areas/eea-natura2000-marine`](../../protected-areas/eea-natura2000-marine/README.md) publishes no access-restriction
field at all; its own `site_type_desc` (the EU legal designation - SPA, SCI, or both) is
carried in `protection_level` instead, because it is the closest field that collection has, not
because it measures the same thing. For `restricted_area` rows, `protection_level` carries
`boundary_type` (Danger Zone, Restricted Area, Prohibited Area, ...) for the same reason. It is
null for every buffered zone (`cable_corridor`, `platform_safety_zone`, most `wind_farm` rows):
a geometric safety margin this catalog computed has no legal protection level to report.

## Quirks and unfit uses

- **Not a legal or navigational product.** `buffer_m` radii are this catalog's own
  computation, not a coastal State's or operator's declared zone; a charted corridor is a
  producer's generalization, not the cable's exact route (see each cable collection's own
  README). Use the official chart, notice to mariners, or the regulator's own published
  safety-zone coordinates for navigation or compliance.
- **`name` and `authority` mean different things per source.** For cables, `authority` is the
  commercial owner or operator, not a government body; for MPAs and restricted areas it is a
  managing agency. [`protected-areas/eea-natura2000-marine`](../../protected-areas/eea-natura2000-marine/README.md)'s `authority` carries the EU member state name,
  because Natura 2000 publishes no separate managing-agency field. `authority` is sparse
  outside MPAs and restricted areas (8,649 of 20,712 rows overall): most cable
  and platform records carry no owner or operator at all.
- **Overlaps are real, not an error.** See "No priority-difference partition" above.
- **`iso3` is the publishing or charting jurisdiction, not a sovereignty claim** over the
  position; for that, join the `maritime-zones` collections.
- **This table is a convenience over the inputs; it does not replace them.** Every input keeps columns this table drops
  (NOAA's full MPA metadata, EMODnet's cable system and voltage, offshore-structures'
  `status_class` and `install_year`). Join back on `source_collection` and `source_id`.

## Fixing the data

Nothing here can be fixed directly. An error in a value is an error in one of the seven inputs:
follow `source_collection` to that collection's README, which names the producer's own
reporting route. An error in the buffering, the antimeridian split or the coverage story is a
bug in `tools/collections/build_sensitive-areas.py` and belongs in this catalog's
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [The design note for the derived group](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md), section 6, which specifies this
  collection, and the module docstring of `tools/collections/build_sensitive-areas.py` for
  where this build deviates from that one-paragraph sketch and why
- [AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The seven input collections, in the table above
- This catalog's research dossiers
  [docs/research/traffic-infrastructure.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md)
  and [docs/research/derived-collections.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`sensitive-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet) | 326.5 MB |
| PMTiles | [`sensitive-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.pmtiles) | 123.8 MB |
| GeoParquet | [`sensitive-areas-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas-subdivided.parquet) | 375.6 MB |

Row count: 20,712 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Sensitivity kind (default) | Default. `match` on `sensitivity_kind`: crimson MPAs, burnt-amber cable corridors, alarm-red platform safety zones, ochre wind farms and near-black restricted areas. One normalized vocabulary over seven producers' schemas - the legend is this collection's point. |
| Coverage region | `match` on `coverage_region` (`us`, `eu`, `gom`): a provenance read showing this collection's three real footprints side by side, which the README's coverage caveat asks every reader to check before reading a gap as safety. |
| Buffered vs. pass-through | `match` on the derived `is_buffered` flag (`buffer_m IS NOT NULL`): alarm red for a geometric safety margin this catalog computed (platform and most wind-farm zones, EMODnet cable corridors), crimson for a polygon a producer published directly (MPAs, restricted areas, NOAA's own charted cable corridors, wind-farm outlines). |
| Source collection (QA) | Colour by `source_collection`. A provenance read: shows each of the seven inputs' coverage footprint separately, so a reader can see which producer any given polygon traces back to before trusting its `protection_level` or `authority` wording. |
| Plain overlay | One crimson colour for every sensitive area. Use it as a backdrop under a vessel track or an anchor-drag analysis; it carries no legend, because the colour is constant. |

## Source and license

Producer: [Portolan maritime-data-catalog](https://github.com/portolan-mirrors/maritime-data-catalog).
Original source: [Sensitive areas: MPAs, cable and pipeline corridors, safety zones (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog).

Mirrored release: **rebuilt when an input changes; carries derived_at and input_versions**.

License: [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/). `open` ONLY because protected-areas/osm-protected-areas and infrastructure/osm-cable-areas (ODbL) and infrastructure/gfw-fixed-infrastructure (CC BY-NC) are dropped from the inputs. Military and restricted areas now DO have sources in the registry (maritime-security/marinecadastre-danger-zones-restricted-areas, emodnet-military-and-munitions-areas, osm-restricted-areas), but the first two are US and Europe only and the third is ODbL; adding the OSM one would make this collection share-alike. Decide explicitly at build time and say which way in the README.

Attribution: *Derived by the Portolan maritime-data-catalog from ProtectedSeas, NOAA, EEA, BOEM and EMODnet sources; see the inputs table in the collection README.*

Cite as: *Portolan maritime-data-catalog. derived/sensitive-areas. Built from the collections listed in its inputs field; cite those producers as well.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
