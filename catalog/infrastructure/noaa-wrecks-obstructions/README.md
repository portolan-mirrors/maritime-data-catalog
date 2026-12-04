# Charted wrecks and obstructions in US waters (NOAA ENC Direct)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [CC0 1.0 Universal Public Domain Dedication, per NOAA Office of Coast Survey data licensing](https://nauticalcharts.noaa.gov/data/data-licensing.html).

72,445 charted wreck and obstruction points in United States waters, read from [NOAA Office of Coast Survey](https://nauticalcharts.noaa.gov/)'s [ENC Direct to GIS](https://nauticalcharts.noaa.gov/learn/encdirect/) service: 17,871 wrecks and 54,574 obstructions, taken from all six S-57 usage bands (overview to berthing) of the NOAA Electronic Navigational Chart suite. Every S-57 attribute the service exposes is kept, and the coded ones (category of wreck, water level effect, quality and technique of sounding, vertical datum) are decoded into companion `*_desc` columns from [IHO S-57 Appendix A, Object Catalogue](https://iho.int/uploads/user/pubs/standards/s-57/31Main.pdf). A vessel track that slows, stops or diverts near a charted wreck is often doing so because of it, which is why this collection exists as a hazard flag. Not for navigation; use the official ENC. A usage band is a scale range, not an area, so one physical wreck charted at several scales appears once per band: [see the agent guide](AGENTS.md) for the dedupe recipe. [NOAA ENC Direct to GIS, charted wrecks and obstructions](https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html) · [InPort metadata record](https://www.fisheries.noaa.gov/inport/item/70439) · [license and disclaimer](https://nauticalcharts.noaa.gov/data/data-licensing.html).

## What a row is

One row per charted wreck or obstruction point in one ENC usage band. The row carries the
S-57 attributes of the charted object: its category, its relationship to the water surface
(`water_level_desc`), the charted depth over it (`value_of_sounding_m`), how that depth was found
(`technique_of_sounding_desc`) and how much it can be trusted (`quality_of_sounding_desc`), and
the chart or report it came from (`source_indication`, `source_date`).

72,445 rows, 72,445 with geometry, 72,445 in the tiles.
17,871 wrecks, 54,574 obstructions.

## Coverage, and the usage-band duplication

ENC Direct serves one layer set per S-57 usage band. A band is a scale range, not a region,
so a wreck that matters at approach scale and at harbour scale is charted in both and therefore
appears twice here. This collection keeps every row, because dropping one loses the band-specific
attributes; the counts are:

| Usage band | S-57 band | Wrecks | Obstructions | Rows |
|---|---:|---:|---:|---:|
| overview | 1 | 421 | 392 | 813 |
| general | 2 | 2,205 | 1,761 | 3,966 |
| coastal | 3 | 3,790 | 4,347 | 8,137 |
| approach | 4 | 3,259 | 8,910 | 12,169 |
| harbour | 5 | 8,175 | 38,508 | 46,683 |
| berthing | 6 | 21 | 656 | 677 |

Rounded to five decimal places of longitude and latitude, the 72,445 rows sit on
60,757 distinct positions, and 7,101 of those positions carry rows from
more than one band. The [agent guide](AGENTS.md) has a tested one-row-per-position query.

Coverage is everything NOAA charts, which is wider than "US waters". The bounding box is
-179.946, -64.781 to 179.928, 73.973, and both
extremes are real data rather than bad coordinates:

- 577 rows are south of 15°N, almost all of them American Samoa (ENC cells
  `US4AS1LH`, `US5SP30M`).
- 798 rows are east of the prime meridian, in Guam, the Northern Marianas and the
  freely associated states.
- The southernmost row, at -64.78°, is the wreck of the *Bahia Paraiso* off Anvers
  Island, Antarctica, charted on `US5AN01M`. NOAA charts the Antarctic Peninsula, so this is a
  genuine row.

The extent is wider than the contiguous US: a naive US bounding-box clip drops the territories.

## Position and depth quality

NOAA's own [InPort record](https://www.fisheries.noaa.gov/inport/item/70439) says: "The exact position of many wrecks is difficult to
determine because of changes in the environment, varied survey methods, and human error."

- The S-57 attribute that would carry positional quality, `QUAPOS`, is not exposed by the
  ENC Direct feature layers used here, so this collection has no position-quality column. What it
  does carry is the quality of the *depth*: `quality_of_sounding_desc`, `technique_of_sounding_desc`,
  `sounding_accuracy_m` and `vertical_accuracy_m`.
- `value_of_sounding_m` is present on 19,662 of 72,445 rows
  (27.1%), from -18.4 m to 4977.0 m
  (median 8.8 m).
- `source_year` (the first four digits of `SORDAT`) is present on 72,429 rows and runs
  from 1907 to 2026. That is the age of the charted *information*, not of
  the wreck.
- Most rows are unnamed: `object_name` is set on 895 rows and the free-text
  `information` field on 6,380.

Quality of sounding, most common first:

| `quality_of_sounding_desc` | Rows |
|---|---:|
| depth unknown | 45,660 |
| least depth known | 17,577 |
| (null) | 7,503 |
| value reported (not confirmed) | 1,036 |
| least depth unknown, safe clearance at value shown | 451 |
| depth known | 183 |
| value reported (not surveyed) | 31 |
| depth known; value reported (not surveyed) | 3 |

Technique of sounding, most common first:

| `technique_of_sounding_desc` | Rows |
|---|---:|
| (null) | 71,282 |
| found by multi-beam | 857 |
| swept by wire-drag | 231 |
| found by multi-beam; found by side scan sonar | 28 |
| found by side scan sonar | 20 |
| found by side scan sonar; found by multi-beam | 13 |
| found by levelling | 6 |
| found by laser | 4 |

Source type (`source_kind`, the third field of the S-57 `SORIND` citation):

| `source_kind` | Rows |
|---|---:|
| graph | 65,698 |
| reprt | 6,652 |
| Graph | 57 |
| (null) | 16 |
| Reprt | 13 |
| survy | 4 |
| geaph | 2 |
| repet | 1 |

## What is in the data

Water level effect, which is the practical hazard reading:

| `water_level_desc` | Rows |
|---|---:|
| always under water/submerged | 63,885 |
| always dry | 4,671 |
| covers and uncovers | 3,284 |
| (null) | 264 |
| partly submerged at high water | 230 |
| awash | 111 |

Category of wreck (wreck rows only):

| `cat_wreck_desc` | Rows |
|---|---:|
| dangerous wreck | 10,193 |
| non-dangerous wreck (test) | 4,556 |
| wreck showing any portion of hull or superstructure | 2,789 |
| wreck showing mast/masts | 228 |
| distributed remains of wreck | 54 |
| " " | 51 |

Category of obstruction (obstruction rows only, top values):

| `cat_obstruction_desc` | Rows |
|---|---:|
| snag/stump | 30,634 |
| (null) | 19,240 |
| foul area | 1,604 |
| wellhead | 1,460 |
| crib | 977 |
| fish haven | 502 |
| boom | 87 |
| foul ground | 42 |
| diffuser | 14 |
| ground tackle | 14 |

## Quirks

- The service truncates the text it renders for the list-valued string attributes: `CATWRK` is
  clipped at 30 characters and `CATOBS` at 25, so `cat_wreck` arrives as
  `wreck showing any portion of h`. The `*_desc` columns carry the full S-57 wording.
- `QUASOU` and `TECSOU` arrive as comma-separated numeric codes, not words, unlike `CATWRK`.
  They are decoded into `; `-joined meanings.
- This collection holds the point layers only. Each band also has `Wreck_area`,
  `Obstruction_area` and `Obstruction_line` layers, which are not included; see the agent guide.
- Not for navigation. The ENC itself is the only legal chart.

## Where to fix the data

Report a charted wreck or obstruction that is wrong to NOAA Office of Coast Survey, not to this
mirror: use the [Coast Survey inquiry and discrepancy report form](https://www.nauticalcharts.noaa.gov/customer-service/assist/)
or [ocs.feedback@noaa.gov](mailto:ocs.feedback@noaa.gov). Corrections reach this collection when
the builder is re-run.

## Further reading

- [ENC Direct to GIS](https://nauticalcharts.noaa.gov/learn/encdirect/), the service this collection reads
- [Wrecks and obstructions](https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html) on the Office of Coast Survey site, which retires
  AWOIS and points at ENC Direct
- [InPort metadata record 70439](https://www.fisheries.noaa.gov/inport/item/70439) for NOAA's own abstract and use constraints
- [IHO S-57 Appendix A, Object Catalogue](https://iho.int/uploads/user/pubs/standards/s-57/31Main.pdf), the attribute and object-class definitions
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/other-candidates.md),
  section "NOAA Wrecks and Obstructions"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`noaa-wrecks-obstructions.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet) | 3.1 MB |
| PMTiles | [`noaa-wrecks-obstructions.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.pmtiles) | 18.5 MB |

Row count: 72,445 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Wreck or obstruction (default) | Dark red for wrecks, orange for obstructions: the two ENC object classes this collection holds (S-57 WRECKS and OBSTRN). |
| Water level effect | Colour by the S-57 WATLEV attribute, decoded: submerged features darkest, always-dry ones palest. This is the practical hazard reading: an awash wreck threatens any hull. |
| ENC usage band | Pale to dark by the chart scale band the feature is charted in, overview through berthing. Shows the scale duplication described in the README. |
| Charted depth over the feature | Stepped colour by `value_of_sounding_m`: under 0 m (drying), 0-5, 5-10, 10-20, 20-50 and over 50 m. Rows with no charted depth are grey. |
| Age of the charted source | Stepped colour by `source_year`, the year of the chart or report the feature was charted from: before 1900, 1900-1949, 1950-1979, 1980-1999, 2000-2014 and 2015 or later. Rows with no source year are grey. |
| Single colour | Every point in one rust tone, small radius: a plain overlay for use under another layer. No legend, by design. |

## Source and license

Producer: [NOAA Office of Coast Survey](https://nauticalcharts.noaa.gov/).
Original source: [NOAA ENC Direct to GIS, charted wrecks and obstructions](https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html).
Original files:

- [ENC Direct to GIS ArcGIS REST services (one MapServer per S-57 usage band; verified live 2026-12-03)](https://encdirect.noaa.gov/arcgis/rest/services/encdirect)
- [ENC Direct to GIS, NOAA's guide to the service](https://nauticalcharts.noaa.gov/learn/encdirect/)
- [InPort metadata record 70439, Wrecks and Obstructions](https://www.fisheries.noaa.gov/inport/item/70439)

Mirrored release: **read from the live ENC Direct service on 2026-12-03 (the service tracks the NOAA ENC suite, which is updated weekly; it publishes no dataset version)**.

License: [CC0 1.0 Universal Public Domain Dedication, per NOAA Office of Coast Survey data licensing](https://nauticalcharts.noaa.gov/data/data-licensing.html). VERIFIED 2026-12-03 on the producer's own page: "All data acquired by Coast Survey is formally dedicated to the public domain via the Creative Commons Zero 1.0 Universal Public Domain Dedication (CC0-1.0), which removes all copyright from the data so that it may be used by anyone, for any purpose." (https://nauticalcharts.noaa.gov/data/data-licensing.html). This resolves the CC BY 3.0 conflict the dossier recorded from Data Basin mirrors: that claim is wrong. Ownership and access law for wrecks (Abandoned Shipwreck Act, National Historic Preservation Act, state law) is separate and is not resolved by the license. The data are not for navigation.

Attribution: *NOAA Office of Coast Survey, ENC Direct to GIS*

Cite as: *NOAA Office of Coast Survey. Charted wrecks and obstructions, ENC Direct to GIS. Read 2026-12-03.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
