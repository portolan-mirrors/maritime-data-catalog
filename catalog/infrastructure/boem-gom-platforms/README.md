# Oil and gas platforms, Gulf of Mexico OCS (BSEE/BOEM)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/platform_meta.html).

7,317 point locations of oil and gas structures on the federal Outer Continental Shelf of the Gulf of Mexico, from the [BSEE/BOEM Data Center](https://www.data.boem.gov/Main/Mapping.aspx) `Platforms` geodatabase: 1,520 that BSEE has not recorded as removed and 5,797 that it has, in 6,399 complexes. Each row carries the structure's complex and structure number, its name, install and removal dates, and - joined from BSEE's own [Platform Structures](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures) table - its structure type (the 11 types that occur here, decoded from BSEE's [published code list](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructuresFields): fixed leg platform, caisson, well protector, semi submersible (column stabilized unit) floating production system, spar platform - floating production system, tension leg platform and more), deck, slot and completion counts, and its OCS block address. **Gulf of Mexico only**: BOEM publishes Pacific OCS platforms separately and they are not in this collection, so empty water off California means 'not covered here', not 'no platforms'. BSEE calls the coordinates approximate and "NOT an OFFICIAL record", and says the data "is not to be used for navigational purposes". Reprojected from NAD27 to CRS84, a shift of 1-30 m. US Government work, no proprietary rights. See the [agent guide](AGENTS.md) for the join keys and a tested vessel-position recipe.

## What a row is

One row per **structure**, not per complex: a complex (`complex_id_num`) is
"a single man-made structure or a group of structures connected by a walkway"
([BSEE](https://www.data.boem.gov/Mapping/Files/platform_meta.html)), and each structure within it has its own
`structure_number`. 7,317 rows in 6,399 complexes,
7,317 with geometry, all 7,317 in the tiles. `structure_id`
(`complex_id_num`-`structure_number`) is unique: a self-join on it finds
0 duplicates.

7,314 rows carry a `structure_name`, but BSEE's names are owner-assigned
short strings ('A', '11'), so they do not identify a platform on their own.

## Coverage, vintage and what is missing

- **Gulf of Mexico federal OCS only.** BSEE's own purpose statement says "Only
  platforms in the Gulf of Mexico, Federal Outer Continental Shelf (OCS) waters
  are included" ([metadata](https://www.data.boem.gov/Mapping/Files/platform_meta.html)). BOEM/BSEE publish Pacific OCS
  structures through a separate page, [Pacific Platform](https://www.data.bsee.gov/Main/PacificPlatform.aspx),
  and this collection deliberately names the Gulf limit in its id rather than
  mixing the two. State waters (inside the Submerged Lands Act boundary) are a
  state matter and are not here either.
- **Both standing and removed structures.** 1,520 rows
  (20.8%) have no removal date; 5,797
  have one, the latest 2026-10-21. A removal date is a record that
  a removal was reported, not an inspection, and `authority_status` describes the
  lease rather than the structure.
- **Monthly.** BSEE states a monthly update cadence and this release carries
  install dates from 1942-01-01 to 2025-07-17.
- **Accuracy.** "Because GIS projection and topology functions can change or
  generalize coordinates, these GIS files are considered to be approximate and
  are NOT an OFFICIAL record" ([BSEE](https://www.data.boem.gov/Mapping/Files/platform_meta.html)). Reprojecting NAD27 to WGS84
  moved every point by 1 to 30 m (median
  13 m), which is the scale of error to assume before any
  further processing. **Not for navigation**, in BSEE's words.
- **Attributes are a join, not a mirror.** The mapping geodatabase publishes
  five attribute columns. Everything from `structure_type_code` onward is joined
  from BSEE's [Platform Structures](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures) fixed-width dump
  (7,092 records) on `complex_id_num` + `structure_number`;
  232 of 7,317 rows (3.2%)
  find no record there and carry nulls for those columns. Those are the same
  rows that carry no `install_date`: 232 rows lack one, and
  232 of them are the unmatched rows, so a structure
  missing from the Platform Structures table is one BSEE has not dated either.
  Read the group as "mapped but not yet described".
- **One install date predates BSEE's own domain.** BSEE documents
  `INSTALL_DATE` as running from 1947-01-01; 1 row is earlier
  (1942-01-01). It is kept rather than clipped. Do not read the
  day as exact either: many values fall on the first of a month or of a year.

## Structure types

Decoded from BSEE's published [code list](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructuresFields).

| Code | BSEE's description | Rows |
|---|---|---:|
| `FIXED` | Fixed Leg Platform | 3,790 |
| `CAIS` | Caisson | 2,583 |
| `WP` | Well Protector | 642 |
| `(no match)` | joined file has no record | 232 |
| `SEMI` | Semi Submersible (Column Stabilized Unit) Floating Production System | 21 |
| `SPAR` | SPAR Platform - floating production system | 19 |
| `TLP` | Tension leg platform | 14 |
| `MOPU` | Mobile Production Unit | 5 |
| `MTLP` | Mini Tension Leg Platform | 5 |
| `CT` | Compliant tower | 3 |
| `FPSO` | Floating production, storage and offloading | 2 |
| `SSTMP` | Subsea templates | 1 |

## Install decades

| Decade | Structures installed |
|---|---:|
| 1940s | 1 |
| 1950s | 62 |
| 1960s | 988 |
| 1970s | 1,001 |
| 1980s | 1,825 |
| 1990s | 1,306 |
| 2000s | 1,456 |
| 2010s | 423 |
| 2020s | 23 |

Deck counts run 0-7 where present (6,984
rows); the largest designed slot count is 62 and the largest number
of slots actually drilled is 60. BSEE flags
2,845 structures as major and 4,240 as
not major.

## Busiest OCS areas

`area_code` plus `block_number` is the OCS block address BSEE and BOEM documents
use for a location.

| Area | BSEE's name | Structures |
|---|---|---:|
| `EI` | EUGENE ISLAND AREA 17 | 905 |
| `SS` | SHIP SHOAL AREA 17 | 885 |
| `WC` | WEST CAMERON AREA 17 | 815 |
| `VR` | VERMILION AREA 17 | 623 |
| `SM` | SOUTH MARSH ISLAND AREA 17 | 542 |
| `ST` | SOUTH TIMBALIER AREA 17 | 541 |
| `HI` | HIGH ISLAND AREA 42 | 456 |
| `MP` | MAIN PASS AREA 17 | 396 |
| `EC` | EAST CAMERON AREA 17 | 379 |
| `WD` | WEST DELTA AREA 17 | 280 |

## Fixing the data

Errors belong with BSEE, not with this mirror. BSEE asks for them by email:
"Notifications of errors are appreciated and shall be reported to the BSEE Public
Information Office" ([metadata](https://www.data.boem.gov/Mapping/Files/platform_meta.html)); geospatial questions go to the
Technical Data Management Section at `tdm@bsee.gov`.

## Further reading

- [BSEE/BOEM Data Center mapping files](https://www.data.boem.gov/Main/Mapping.aspx) - the download page
- [Platforms FGDC metadata](https://www.data.boem.gov/Mapping/Files/platform_meta.html) - the data dictionary for the five mapping columns
- [Field Definitions for Platform Structures](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures) and
  [Field Values for Platform Structures](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructuresFields) - the joined table's layout and code lists
- [Platform/Rig ASCII downloads](https://www.data.bsee.gov/Main/Platform.aspx) - the rest of BSEE's platform tables
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "BOEM / BSEE platforms and pipelines"
- Related here: [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/README.md)
  (the pipelines these structures are connected by) and
  [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/README.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`boem-gom-platforms.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet) | 0.5 MB |
| PMTiles | [`boem-gom-platforms.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.pmtiles) | 2.2 MB |

Row count: 7,317 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Structure type (default) | Colour is BSEE's `Structure Type Code`, the 11 types that occur in this release: Fixed Leg Platform (3,790), Caisson (2,583), Well Protector (642), Semi Submersible (Column Stabilized Unit) Floating Production System (21), SPAR Platform - floating production system (19), Tension leg platform (14), Mobile Production Unit (5), Mini Tension Leg Platform (5), Compliant tower (3), Floating production, storage and offloading (2), Subsea templates (1). Rust tones are the fixed structures (fixed leg, caisson, well protector), yellows the floating production systems (spar, tension-leg), purples the semi-submersibles and FPSOs, blues anything subsea. Grey is the 232 rows for which BSEE's Platform Structures table has no record. |
| Standing or removed | Rust where BSEE has recorded no removal date, grey where it has. Two thirds of the file is history: a removed structure is no longer an obstruction. |
| Decade installed | Pale-to-dark rust steps by the decade of `install_date`: before 1960, then each decade to the 2020s. The Gulf's build-out moved from the shelf to deep water over those decades, so this reads as a map of that move. The structures with no install date take the palest colour as well, so read the pale end as 'pre-1960 or undated'. |
| Structures in the complex | Pale-to-dark rust steps by how many structures share this `complex_id_num`: a lone structure, 2, 3-4, 5-8, or 9 and more. The large complexes are the multi-structure production hubs, and they are where the pipelines in `infrastructure/boem-gom-pipelines` converge. |
| Major structure | Dark rust where BSEE flags the structure as major (at least 6 completions, or more than 2 pieces of production equipment), pale rust where it does not, grey where the flag is missing. |
| Every structure, one colour | A single rust dot per structure, standing or removed, for use as a reference layer under other data. No legend, by design. |

## Source and license

Producer: [BSEE / BOEM](https://www.data.boem.gov/).
Original source: [BOEM/BSEE Gulf of Mexico platforms](https://www.data.boem.gov/Main/Mapping.aspx).
Original files:

- [Platforms.gdb.zip](https://www.data.boem.gov/Mapping/Files/Platforms.gdb.zip)
- [Platforms FGDC metadata (the data dictionary for the geodatabase's five attribute columns)](https://www.data.boem.gov/Mapping/Files/platform_meta.html)
- [Platform Structures, fixed-width ASCII (platstrufixed.zip)](https://www.data.bsee.gov/Platform/Files/platstrufixed.zip)
- [Field Definitions for Platform Structures (fixed-width layout and attribute definitions)](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures)
- [Field Values for Platform Structures (structure-type and OCS area-code lists)](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructuresFields)

Mirrored release: **monthly; Platforms.gdb.zip modified 2026-12-01 and platstrufixed.zip 2026-12-01, both retrieved 2026-12-03; the FGDC metadata is dated 2026-03-02 with a currentness range of 2026-03-02 to 2026-04-01, so the metadata page lags the data file**.

License: [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/platform_meta.html). Verified 2026-12-03 against the FGDC metadata's Access_Constraints, whose wording is: "The data was developed within the U.S. Government; no proprietary rights may be attached to them nor may they be sold to the U.S. Government as part of any procurement of ADP products or services." Use_Constraints add: "Data is not intended to be used as legal documentation" and "Data is not to be used for navigational purposes." The geodatabase is NAD27 (EPSG:4267, Clarke 1866), confirmed from the layer SRS; reprojecting to CRS84 moves points 0.7-30.0 m (median 12.9 m, measured at build time).

Attribution: *BSEE/BOEM Data Center*

Cite as: *Bureau of Safety and Environmental Enforcement, Office of Technical Data Management, Data Administration Unit. Platforms (Gulf of Mexico OCS). https://www.data.boem.gov/Main/Mapping.aspx, with structure attributes from Platform Structures, https://www.data.bsee.gov/Main/Platform.aspx. Retrieved 2026-12-03.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
