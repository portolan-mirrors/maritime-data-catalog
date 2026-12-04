# Offshore pipelines, Gulf of Mexico OCS (BSEE/BOEM)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html).

15,592 pipeline, flowline, umbilical and cable segments on the federal Outer Continental Shelf of the Gulf of Mexico, from the [BSEE/BOEM Data Center](https://www.data.boem.gov/Main/Mapping.aspx) [`Pipelines`](https://www.data.boem.gov/Mapping/Files/Pipelines.gdb.zip) geodatabase: 78,026 km drawn in all, of which the 2,938 segments BSEE records as active account for 29,032 km. Each row carries BSEE's segment number and right-of-way number, its status, the product it carries, its nominal diameter and its operator, each coded column decoded from the code lists in [BSEE's own FGDC metadata](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html). The file holds current and historic segments alike: two thirds of it is abandoned, removed or out of service, so filter on `status_code` before using it as an obstruction layer. It covers the Gulf of Mexico only; BOEM publishes [Pacific OCS pipelines](https://www.data.boem.gov/Main/PacificPipeline.aspx) separately, and those segments are not included here. A companion [endpoints file](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.parquet) carries both ends of every segment as points with the segment's attributes, which is what every style in this collection draws its legend from. Reprojected from NAD27 to CRS84. BSEE says the data "is not to be used for navigational purposes". US Government work, no proprietary rights. See the [agent guide](AGENTS.md) for the join keys, the product grouping and a tested vessel-position recipe.

## What a row is

One row per pipeline segment as BSEE numbers them: `segment_num` is unique
here (0 duplicates), and is the same number BSEE's
[pipeline permit and right-of-way tables](https://www.data.bsee.gov/Main/Pipeline.aspx) use. 15,592 rows,
15,592 with geometry, all 15,592 in the tiles, drawn with
669,664 vertices in total and at most 9,883 in one
segment. Every geometry is a single-part MultiLineString.

"Pipeline" is the file's name rather than its contents: BSEE's product code
covers umbilicals, power and communications cables, methanol and water lines,
protective casings and even tow routes. `prod_group` buckets them so a map can
tell them apart.

## Coverage, vintage and what is missing

- The collection covers the Gulf of Mexico federal OCS only. BSEE's purpose
  statement is "Current and historic pipeline locations in the Gulf of Mexico
  Outer Continental Shelf" ([metadata](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html)). Pacific OCS pipelines are
  published through [a separate page](https://www.data.boem.gov/Main/PacificPipeline.aspx) and are not in this
  collection; the id names the Gulf limit so that empty water off California
  reads as "not covered here".
- The file holds current and historic segments together. Only 2,938
  of 15,592 segments (18.8%) are active. An
  abandoned line is usually still on the seabed; a removed one is not. Both
  are in the file.
- BSEE updates the source monthly, per its metadata, but the metadata page
  lags the data file. The FGDC page is dated 2026-03-02 and states a
  feature count of 15,480; this release holds 15,592
  segments. Where the two disagree, the file wins. The exact file date this
  collection mirrors is in the "Mirrored release" line below.
- On accuracy: as with BSEE's platforms, the geometry is an approximate
  mapping product, "not to be used for navigational purposes"
  ([metadata](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html)). Reprojecting NAD27 to WGS84 moved segment
  centroids by 1 to 30 m (median
  10 m).
- The attributes have gaps: 603 segments have no size code,
  1,493 no operator name, 10,390 no right-of-way number
  (expected, since those are the lease-term segments), and 167
  no federal-portion length.
- Lengths disagree, for a documented reason. The drawn geometry totals
  78,026 km; BSEE's `SEG_LENGTH` column totals 74,912
  km, because it measures only "the Federal portion of the pipeline segment"
  and stops at the seaward edge of the state's territorial sea.

## Status

| Code | BSEE's description | Segments | km drawn |
|---|---|---:|---:|
| `ABN` | Abandoned | 9,958 | 40,559 |
| `ACT` | Active | 2,938 | 29,032 |
| `REM` | Removed | 1,264 | 1,517 |
| `OUT` | Out of service | 719 | 3,610 |
| `PABN` | Propose abandonment | 377 | 2,446 |
| `A/C` | Abandoned and combined | 185 | 403 |
| `PREM` | Propose removal | 117 | 342 |
| `PROP` | Proposed | 32 | 89 |
| `COMB` | Combined | 1 | 27 |
| `CNCL` | Cancelled | 1 | 0 |

## What the lines carry

Grouped by this catalog from BSEE's 43 product codes; the mapping is in
[AGENTS.md](AGENTS.md).

| Group | Segments | km drawn |
|---|---:|---:|
| gas | 8,063 | 35,480 |
| oil | 4,687 | 21,394 |
| oil and gas | 1,303 | 9,015 |
| umbilical or cable | 776 | 9,086 |
| service or other | 414 | 2,136 |
| water or chemical | 349 | 916 |

The twelve most common product codes, in BSEE's own words (BSEE truncates some
of its definitions at its column width, so a few end mid-word):

| Code | BSEE's description | Segments |
|---|---|---:|
| `BLKG` | Bulk gas - full well stream production from gas well(s) prio | 4,075 |
| `BLKO` | Bulk oil - full well stream production from oil well(s) prio | 3,510 |
| `GAS` | Gas transported after first processing | 2,097 |
| `LIFT` | Gas lift | 1,251 |
| `G/C` | Gas and condensate service after first processing | 1,071 |
| `OIL` | Oil transported after first processing | 994 |
| `SPLY` | Supply gas | 314 |
| `UMB` | Umbilical line. usually includes pneumatic or hydraulic cont | 268 |
| `FLG` | Flare gas | 244 |
| `G/O` | Gas and oil service after first processing | 230 |
| `UBEH` | Electro /hydraulic umbilical | 218 |
| `SERV` | Service or utility line used for pigging and pipeline mainte | 189 |

## Approval basis

| Code | BSEE's description | Segments |
|---|---|---:|
| `L` | Lease term | 10,282 |
| `R` | Right-of-way | 5,212 |
| `U` | Right of use and easement | 85 |
| `S` | State | 13 |

## Diameter

Nominal outside diameter, parsed from BSEE's size code: 1 to
54 inches, median 6, with 603 segments
carrying no size code.

## Operators

389 distinct operator labels. BSEE truncates the name at 30
characters and the field is a map label rather than a company key, so the same
company can appear under more than one spelling.

| Operator (as BSEE writes it) | Segments | km drawn |
|---|---:|---:|
| CHEVRON USA INC | 1,789 | 3,640 |
| APACHE CORPORATION | 651 | 1,972 |
| SHELL OFFSHORE INC. | 418 | 1,746 |
| ENERGY XXI GOM LLC | 415 | 691 |
| MOBIL OIL EXPLORATION & PRODUC | 392 | 520 |
| STONE ENERGY CORPORATION | 374 | 952 |
| EPL OIL & GAS INC | 363 | 673 |
| BP EXPLORATION & PRODUCTION IN | 312 | 777 |

## The endpoints file

31,184 points: both ends of every segment, each carrying the segment's
status, product, diameter, approval basis, operator and length. It exists because
the data browser derives a legend only from a `match` or `step` colour on a fill
or circle layer, so a line-only collection would ship five styles and no legend
at all. It is also the cheaper file to query when the question is "which
pipelines end at this platform".

- GeoParquet: [`boem-gom-pipelines-endpoints.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.parquet)
- PMTiles (layer `boem-gom-pipelines-endpoints`): [`boem-gom-pipelines-endpoints.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.pmtiles)

The Files table below lists only the primary assets; both endpoint files are
also in `assets` in [collection.json](collection.json).

## Fixing the data

Errors belong with BSEE. Its metadata asks that they go to the BSEE Public
Information Office, and geospatial questions to the Technical Data Management
Section at `tdm@bsee.gov`. Do not file data corrections against this mirror.

## Further reading

- [BSEE/BOEM Data Center mapping files](https://www.data.boem.gov/Main/Mapping.aspx) - the download page
- [Pipelines FGDC metadata](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html) - the data dictionary and every code list used here
- [BSEE pipeline tables](https://www.data.bsee.gov/Main/Pipeline.aspx) - permits, right-of-way descriptions and locations keyed by segment number
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "BOEM / BSEE platforms and pipelines"
- Related here: [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/README.md)
  (the structures these segments run between) and
  [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/README.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`boem-gom-pipelines.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet) | 9.6 MB |
| PMTiles | [`boem-gom-pipelines.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.pmtiles) | 12.5 MB |
| GeoParquet | [`boem-gom-pipelines-endpoints.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.parquet) | 1.3 MB |

Row count: 15,592 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Pipeline status (default) | Rust for the active segments, greys for the abandoned, removed and combined ones, yellow for out of service, pale rust for proposed abandonment or removal, green for proposed. Lines plus a dot at each segment end: the legend comes from the dots, because the data browser derives none from a line layer. |
| What the line carries | Colour by product group: dark rust oil, mid rust gas, rust oil and gas together, blue umbilicals and cables, teal water and chemical lines, grey service and other. Grouped from BSEE's 43 product codes, which include power cables and tow routes - not every row is a pipeline. Legend from the endpoint dots. |
| Nominal diameter | Pale-to-dark rust steps by nominal outside diameter: under 4 inches, 4-7, 8-11, 12-19, 20-29, and 30 inches and over. Line width grows with the same bands. Segments for which BSEE publishes no size code take the palest colour too, so read the pale end as 'small or unsized'. Legend from the endpoint dots. |
| Approved under lease or right-of-way | Rust where the segment was approved under lease terms, pale rust under a right-of-way, dark rust under a right of use and easement, blue where the approval is a state one. This is the difference between a field flowline and a trunkline, and it is what decides which BSEE table holds the permit. Legend from the endpoint dots. |
| Active segments only | One rust line and two dots per segment that BSEE records as active, with everything historic hidden. This is the layer to use as an obstruction overlay; the default style shows how much of the file is history. |

## Source and license

Producer: [BSEE / BOEM](https://www.data.boem.gov/).
Original source: [BOEM/BSEE Gulf of Mexico pipelines](https://www.data.boem.gov/Main/Mapping.aspx).
Original files:

- [Pipelines.gdb.zip](https://www.data.boem.gov/Mapping/Files/Pipelines.gdb.zip)
- [Pipelines FGDC metadata (the data dictionary, and the only published code lists for STATUS_CODE, PROD_CODE, PPL_SIZE_CODE and APRV_CODE)](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html)
- [BSEE pipeline permits, right-of-way descriptions and locations, keyed by segment number](https://www.data.bsee.gov/Main/Pipeline.aspx)

Mirrored release: **monthly; Pipelines.gdb.zip modified 2026-12-01, retrieved 2026-12-03. The FGDC metadata is dated 2026-03-02 with a currentness range of 2026-03-02 to 2026-04-01 and a feature count of 15,480; the December file holds 15,592 segments, so the metadata page lags the data file**.

License: [US Government work, no proprietary rights](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html). Verified 2026-12-03 against the Pipelines FGDC metadata, whose Access_Constraints read: "The data was developed within the U.S. Government; no proprietary rights may be attached to them nor may they be sold to the U.S. Government as part of any procurement of ADP products or services." Use_Constraints add "Data is not to be used for navigational purposes." NAD27 is CONFIRMED for pipelines (EPSG:4267, Clarke 1866, read from the layer SRS); reprojecting to CRS84 moves segment centroids 0.7-30.2 m (median 10.2 m, measured at build time).

Attribution: *BSEE/BOEM Data Center*

Cite as: *Bureau of Safety and Environmental Enforcement, Office of Technical Data Management, Data Administration Unit. Pipelines (Gulf of Mexico OCS). https://www.data.boem.gov/Main/Mapping.aspx. Retrieved 2026-12-03.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
