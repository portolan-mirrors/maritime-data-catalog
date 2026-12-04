# Offshore structures, deduplicated across sources (derived)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/offshore-structures/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/).

82,610 fixed offshore structures in one table, built here from four collections in this catalog: 7,317 US Gulf of Mexico platforms, 1,617 European oil and gas installations, 1,231 European offshore wind farms, 17,871 charted wrecks and 54,574 charted obstructions in US waters. Four schemas, four status vocabularies and four coverage footprints become one keyed point table with `structure_kind`, `status_class`, `install_year`, `country_iso3` and a documented cross-source dedup rule: a row within 150 m of a higher-priority row from another source carries `duplicate_of`, so the default filter is `duplicate_of IS NULL` and nothing is deleted. Every row keeps `source_collection` and `source_id`, so a reader can trace any value back to the producer that published it. **Coverage is the US, European seas and the Gulf of Mexico only, not global**: the two global sources of offshore structures are deliberately excluded to keep this collection `open`. Use it to answer what fixed structure a vessel position is next to. See the [agent guide](AGENTS.md) for the join keys, the dedup rule and tested queries, and the [design note](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) for why this collection exists.

## Inputs and licenses

This collection holds no data of its own. Every row comes from one of four collections in this
catalog, and carries `source_collection` and `source_id` to say which row of which one:

| Input collection | Rows used | Producer | License | Class |
|---|---|---|---|---|
| [`infrastructure/boem-gom-platforms`](../../infrastructure/boem-gom-platforms/README.md) | 7,317 | BSEE / BOEM | [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/platform_meta.html) | `open` |
| [`infrastructure/emodnet-oil-gas-installations`](../../infrastructure/emodnet-oil-gas-installations/README.md) | 1,617 | Cogea / EMODnet | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/emodnet-wind-farms`](../../infrastructure/emodnet-wind-farms/README.md) | 1,231 | CETMAR / EMODnet | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/noaa-wrecks-obstructions`](../../infrastructure/noaa-wrecks-obstructions/README.md) | 72,445 | NOAA Office of Coast Survey | [CC0 1.0 Universal Public Domain Dedication, per NOAA Office of Coast Survey data licensing](https://nauticalcharts.noaa.gov/data/data-licensing.html) | `open` |

All four inputs are `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md)), raises on a `link-only` input, and the builder
fails if the computed class and the registry entry disagree. Attribute every producer in the
table above, not just this catalog.

**Two global sources are deliberately left out.** OpenStreetMap's offshore platforms are ODbL,
which would make this collection `share-alike`, and Global Fishing Watch's offshore fixed
infrastructure detections are CC BY-NC, which would make it `noncommercial`. Both are the only
truly global sources of offshore structures. Keeping them out is what buys the `open` class and
costs the global coverage; a future `-global` variant at `share-alike` or `noncommercial` is the
place for them, never a quiet mix.

Input versions pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)):

- [`infrastructure/boem-gom-platforms`](../../infrastructure/boem-gom-platforms/README.md): **monthly; Platforms.gdb.zip modified 2026-12-01 and platstrufixed.zip 2026-12-01, both retrieved 2026-12-03; the FGDC metadata is dated 2026-03-02 with a currentness range of 2026-03-02 to 2026-04-01, so the metadata page lags the data file**
- [`infrastructure/emodnet-oil-gas-installations`](../../infrastructure/emodnet-oil-gas-installations/README.md): **2024-02-16 revision, dataset EMODnet_HA_OG_OffshoreInstallations_20240216 (annual)**
- [`infrastructure/emodnet-wind-farms`](../../infrastructure/emodnet-wind-farms/README.md): **2026-07-10 revision, dataset EMODnet_HA_Energy_WindFarms_20260710 (annual)**
- [`infrastructure/noaa-wrecks-obstructions`](../../infrastructure/noaa-wrecks-obstructions/README.md): **read from the live ENC Direct service on 2026-12-03 (the service tracks the NOAA ENC suite, which is updated weekly; it publishes no dataset version)**

Built at `2026-12-04T10:54:40Z` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt; nothing here is fetched from a producer.

## What a row is

One row per structure, as one of the four inputs published it. `structure_id` is
`<source prefix>:<the producer's own id>` (`boem:`, `emodnet-og:`, `emodnet-wf:`, `noaa:`), which
is unique across the table; the producer's id alone is not, because two inputs can both number a
feature `1219`.

| `structure_kind` | Rows | Share |
|---|---:|---:|
| obstruction | 54,574 | 66.1% |
| wreck | 17,871 | 21.6% |
| platform | 7,317 | 8.9% |
| oil_gas_installation | 1,617 | 2.0% |
| wind_farm | 1,231 | 1.5% |

`wind_turbine` is in the design's `structure_kind` vocabulary but occurs in no row: none of the
four inputs publishes turbine-level geometry, only farm outlines and farm centres. A wind-farm
row is therefore a farm, not a turbine.

Geometry is a single point in OGC:CRS84 for all 82,610 rows. BOEM, EMODnet oil and gas and
NOAA publish points, which are carried through unchanged. EMODnet publishes its wind farms as
points *and* as outlines: the 600 outline rows are carried here as `ST_PointOnSurface`
of the outline, a point guaranteed to lie inside the farm, and the outlines themselves are kept in
the companion asset `offshore-structures-wind-farm-polygons.parquet`, keyed by `structure_id`
(600 of 600 join back).

## The dedup rule, exactly

The four inputs overlap: NOAA charts the remains of Gulf of Mexico platforms that BSEE also
publishes as structures. Rather than drop rows, this collection flags them.

1. Normalize all 82,610 rows onto the schema above, with a priority per input:
   BOEM `1` > EMODnet `2` > NOAA `3`.
2. Form candidate pairs only **across a priority boundary** (a lower-priority row against a
   strictly higher-priority one). Within one input, two structures 150 m apart are two
   structures: a BOEM complex carries several platforms on one block, and NOAA charts dozens of
   snags in one river reach.
3. Prefilter on a 0.01 degree cell key and a 200 m `ST_DWithin` in **EPSG:6933**,
   the equal-area metric CRS this catalog's derived builds use for every metric operation. Then
   test exactly with `ST_Distance_Sphere` at **150 m**. EPSG:6933 is equal-area, not
   equidistant, so it is only ever the prefilter.
4. Keep the highest-priority row. The lower-priority row keeps its geometry and all its
   attributes, and records the winner's `structure_id` in `duplicate_of`. Chains are resolved, so
   `duplicate_of` always names a row that is itself not a duplicate.

In this build, 635 candidate pairs crossed a priority boundary within 150 m and
472 rows were flagged, leaving 82,138 distinct structures:

| Duplicate from | Kept from | Rows | Distance apart |
|---|---:|---:|---:|
| noaa-wrecks-obstructions | boem-gom-platforms | 472 | 0.4-149.4 m |

That one number is the interesting one: the Gulf of Mexico overlap between BSEE's platform
register and NOAA's charted wrecks and obstructions, which is mostly NOAA charting what is left
of a platform BSEE records as removed, plus charted wellheads under standing structures.
**Nothing is deleted.** The default query filter is `duplicate_of IS NULL`; a reader comparing the
sources wants the duplicates, and a reader counting structures does not.

## Coverage: not global, and silence is not absence

| `coverage_region` | Rows | Share |
|---|---:|---:|
| united-states | 72,445 | 87.7% |
| gulf-of-mexico | 7,317 | 8.9% |
| european-seas | 2,848 | 3.4% |

Countries in `country_iso3`: USA 79,762, NOR 723, GBR 639, NLD 324, ITA 260, DNK 164, ESP 123, DEU 117, SWE 114, IRL 95, FRA 55, FIN 52, EST 42, POL 34, BEL 21, HRV 19, GRC 19, PRT 12, LTU 11, LVA 10, RUS 5, UKR 3, ROU 3, BGR 1, LBY 1, MLT 1.

- **`gulf-of-mexico`**: the US Outer Continental Shelf in the Gulf of Mexico, from BSEE's
  register. No other US offshore region, and no Mexican or Cuban waters.
- **`european-seas`**: EMODnet Human Activities' coverage, from the Canary Islands to the Gulf of
  Finland. Both inputs are harmonized national registers, so a country absent from a register is
  absent here.
- **`united-states`**: NOAA ENC coverage, which is US charted waters including Alaska, Hawaii,
  Puerto Rico, Guam, the Northern Marianas and American Samoa.

Everywhere else - West Africa, the Persian Gulf, South and East Asia, Brazil, Australia - holds
thousands of offshore structures and **no row here**. An empty result outside the three regions
above means no source, not no structures. For global coverage, see the two excluded sources named
in "Inputs and licenses"; treat a global question as unanswerable from this collection.

## Status: four vocabularies, one column

`status` keeps each producer's own word, unchanged. `status_class` is the normalization, and the
full mapping is this table - it is the only place in the catalog where it exists:

| `status_class` | Input | Producer's own `status` | Rows |
|---|---:|---:|---:|
| `charted_hazard` | infrastructure/noaa-wrecks-obstructions | (none published) | 72,445 |
| `decommissioned` | infrastructure/emodnet-oil-gas-installations | Decommissioned | 128 |
| `decommissioned` | infrastructure/emodnet-oil-gas-installations | Closed down | 91 |
| `operational` | infrastructure/boem-gom-platforms | standing | 1,520 |
| `operational` | infrastructure/emodnet-oil-gas-installations | Operational | 1,319 |
| `operational` | infrastructure/emodnet-wind-farms | Production | 199 |
| `operational` | infrastructure/emodnet-wind-farms | Test site | 3 |
| `planned` | infrastructure/emodnet-wind-farms | Planned | 901 |
| `planned` | infrastructure/emodnet-wind-farms | Approved | 71 |
| `removed` | infrastructure/boem-gom-platforms | removed | 5,797 |
| `removed` | infrastructure/emodnet-wind-farms | Dismantled | 31 |
| `removed` | infrastructure/emodnet-oil-gas-installations | Removed | 2 |
| `under_construction` | infrastructure/emodnet-oil-gas-installations | Under construction | 77 |
| `under_construction` | infrastructure/emodnet-wind-farms | Construction | 26 |

| `status_class` | Rows | Share |
|---|---:|---:|
| charted_hazard | 72,445 | 87.7% |
| removed | 5,830 | 7.1% |
| operational | 3,041 | 3.7% |
| planned | 972 | 1.2% |
| decommissioned | 219 | 0.3% |
| under_construction | 103 | 0.1% |

`charted_hazard` is the honest answer for the NOAA rows: a wreck or an obstruction is a charted
hazard, not a structure with a lifecycle, and NOAA publishes no status for it. Do not read
`charted_hazard` as "operational" or as "removed".

## Quirks and unfit uses

- **`water_depth_m` is mostly null** (1,088 of 82,610 rows carry it, all from
  EMODnet oil and gas, 2.0 to 1,315.0 m, median
  115.0 m). BSEE publishes no water depth per structure in the Gulf of Mexico
  mapping files, so every BOEM row is null, and EMODnet publishes none for wind farms. NOAA
  publishes `value_of_sounding_m`, the charted depth **over** the obstruction, which is a
  different quantity from the depth of water at a structure - mapping it into `water_depth_m`
  would have been wrong, so it is left null here and kept in
  [`infrastructure/noaa-wrecks-obstructions`](../../infrastructure/noaa-wrecks-obstructions/README.md). EMODnet's zeros are dropped to null:
  its own column description says a zero reads as "not stated".
- **`install_year` is sparse** (8,659 of 82,610 rows, 1942 to
  2052). The NOAA rows have none at all: the ENC publishes a chart source date, not a
  date the hazard appeared. 139 rows carry a year later than 2026,
  138 of them wind farms, where the value is an expected start rather than a fact;
  the single row reading 2052 is an error in EMODnet's own `valid_from`, carried through
  rather than silently corrected.
- **`operator` is EMODnet oil and gas only** (1,527 rows), in the national source's
  own spelling, so one company appears under several names.
- **`name` means different things per source.** EMODnet gives the installation or farm name. BOEM
  names a structure by a letter within its complex, so `name` here is the derived
  `<area code> <block number> <letter>` designation a Gulf platform is normally called by. Most
  NOAA rows have no name at all (11,037 of 82,610 rows across the table carry one).
- **Not a navigational product.** Positions come through two format conversions and, for the wind
  farms, a representative point inside a polygon. Use the official chart or notice to mariners
  for safety of navigation.
- **Position accuracy varies by input.** It is the producer's, unchanged; see each input's own
  README.
- **This is a convenience, never a replacement.** Every input collection carries columns this one
  drops (BOEM's complex and slot counts, EMODnet's capacity and weights, NOAA's S-57 sounding and
  quality attributes). Join back on `source_collection` and `source_id` to get them.

## Fixing the data

Nothing here is fixable here. An error in a value is an error in one of the four inputs: follow
`source_collection` to that collection's README, which names the producer's own reporting route.
An error in the dedup, the status mapping or the coverage story is a bug in
`tools/collections/build_offshore-structures.py` and belongs in this catalog's
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [The design note for the derived group](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md), section 7, which specifies this collection
- [AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The four input collections, in the table above
- This catalog's research dossier
  [docs/research/traffic-infrastructure.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`offshore-structures.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/offshore-structures/offshore-structures.parquet) | 3.2 MB |
| PMTiles | [`offshore-structures.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/offshore-structures/offshore-structures.pmtiles) | 16.6 MB |
| GeoParquet | [`offshore-structures-wind-farm-polygons.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/offshore-structures/offshore-structures-wind-farm-polygons.parquet) | 0.9 MB |

Row count: 82,610 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Structure kind (default) | Colour by `structure_kind`, the one vocabulary all four inputs are mapped onto: dark blue-slate BOEM platforms, slate oil and gas installations, teal-slate wind farms, warm slate wrecks, pale slate obstructions. The legend is this collection's point: four schemas read as one. |
| Status class | Colour by `status_class`, the normalized lifecycle: operational, under construction, planned, decommissioned, removed, and charted hazard for the wrecks and obstructions, whose source publishes no lifecycle status. `status` keeps each producer's own word beside it. |
| Installation era | Pale-to-dark slate steps by `install_year`: before 1960, the 1960s and 1970s, the 1980s, the 1990s, the 2000s, the 2010s, and 2020 onwards. The palest tone also carries every row with no published year, which is most of the table; filter `install_year IS NOT NULL` to read it as an era map. |
| Source collection (QA) | Colour by `source_collection`. A provenance read, not a thematic one: it shows each input's coverage footprint, so the Gulf of Mexico, European seas and US chart coverage are visible as the separate datasets they are. |
| Plain overlay | One slate colour for every structure. Use it as a backdrop under a vessel track layer. It carries no legend, because the colour is constant. |

## Source and license

Producer: [Portolan maritime-data-catalog](https://github.com/portolan-mirrors/maritime-data-catalog).
Original source: [Offshore structures, deduplicated across sources (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog).

Mirrored release: **rebuilt when an input changes; carries derived_at and input_versions**.

License: [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/). `open` because the two truly global sources are deliberately EXCLUDED: infrastructure/osm-offshore-platforms (ODbL) and infrastructure/gfw-fixed-infrastructure (CC BY-NC). Note a possible future `-global` variant at share-alike or noncommercial rather than quietly mixing them in.

Attribution: *Derived by the Portolan maritime-data-catalog from BOEM/BSEE, EMODnet Human Activities and NOAA sources; see the inputs table in the collection README.*

Cite as: *Portolan maritime-data-catalog. derived/offshore-structures. Built from the collections listed in its inputs field; cite those producers as well.*

Changes from the sources: the four input schemas are normalized onto one (structure_kind, status_class, install_year, water_depth_m, country_iso3, coverage_region), every row keeps source_collection and source_id, rows within 150 m of a higher-priority row from another input are flagged in duplicate_of rather than dropped, and EMODnet wind-farm outlines are carried as a representative interior point with the outlines in a companion asset. No value is invented: a column a producer does not publish is null, and the README says why. Columns marked *Derived.* are computed here.
The producer does not endorse this mirror.
