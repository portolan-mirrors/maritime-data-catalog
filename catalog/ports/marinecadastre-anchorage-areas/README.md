# Anchorage areas in US waters (MarineCadastre, 33 CFR 110)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work; use constraint "For coastal and ocean planning."; access constraints none](https://www.marinecadastre.gov/about/disclaimer.html).

679 designated anchorage polygons in United States waters, as the US Coast Guard designates them in [33 CFR part 110](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-D/part-110) and NOAA Office for Coastal Management publishes them on [MarineCadastre.gov](https://marinecadastre.gov/data/). Each row carries the regulation that creates it (`code_federal_regulations`, e.g. `110.4(b)(1)`), the producer's one-word `anchorage_type`, the water body and state, and the date the designation took effect. The join this exists for is "is this vessel sitting in a designated anchorage, and which one": an AIS track that stops for hours inside one of these polygons is anchored legally, and the same stop outside one is worth a second look. Covers US waters only (170 named locations from Maine to Guam); some inland lakes are excluded, and MarineCadastre's maintenance frequency for the layer is 'None Planned', so read the vintage note in the [README](README.md) before using it as current law. Geometry is CRS84, transformed from the source's NAD83. **For coastal and ocean planning, not for navigation.** [MarineCadastre data registry](https://marinecadastre.gov/data/) · [InPort metadata record](https://www.fisheries.noaa.gov/inport/item/48849) · [33 CFR 110 on eCFR](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-D/part-110) · [license and disclaimer](https://www.marinecadastre.gov/about/disclaimer.html).

## What a row is

One row per anchorage polygon: one paragraph of 33 CFR part 110 designating one area of water.
679 rows, 679 with geometry, 679 in the tiles. The total designated area is
6,311.3 km², from 0.0037 km² (a single berth) to 864.0 km²
(median 0.473 km²). 13 rows are multi-part polygons, the largest with
3 parts. The whole layer is 176,868 vertices; the most complex single
polygon has 21,617 and only 13 rows exceed 2,000, so a point-in-polygon
join over millions of vessel positions needs no `*-subdivided` companion file and none is
published.

NOAA's abstract for the layer reads: "Anchorages are well-defined navigable waters where a vessel
may safely drop anchor. The size, shape, and conditions for use of these areas can vary widely.
Generally, anchorages are not used for an indefinite duration, nor are they routinely used for
maintenance, repair, overhaul, bunkering, or sea trials." ([InPort record 48849](https://www.fisheries.noaa.gov/inport/item/48849))

## What is in the data

By the producer's `anchorage_type`:

| `anchorage_type` | Polygons | Total km² | Median km² |
|---|---:|---:|---:|
| special | 254 | 102.4 | 0.155 |
| unrestricted | 212 | 2868.4 | 0.694 |
| general | 49 | 610.6 | 1.316 |
| explosives | 39 | 123.2 | 0.945 |
| fairway | 28 | 2185.3 | 37.105 |
| naval | 24 | 56.4 | 0.328 |
| commercial | 20 | 61.5 | 0.801 |
| temporary | 19 | 123.8 | 1.003 |
| restricted | 13 | 73.0 | 0.475 |
| small craft | 6 | 0.9 | 0.139 |
| emergency | 4 | 62.5 | 7.198 |
| (null) | 4 | 1.2 | 0.177 |
| quarantine | 4 | 13.5 | 3.73 |
| security zone | 1 | 0.7 | 0.657 |
| dead ship | 1 | 0.4 | 0.419 |
| safety zone | 1 | 27.4 | 27.444 |

The producer publishes no definition for these words. What does have a legal definition is the
subpart of 33 CFR 110 the citation falls in, which this collection derives:

| `cfr_subpart` | Polygons |
|---|---:|
| B (anchorage grounds) | 369 |
| A (special anchorage areas) | 276 |
| (null, not a part 110 citation) | 34 |

Not every polygon in this "anchorage" layer is designated under part 110. The citations break
down by CFR part as follows — part 166 is shipping safety fairways and fairway anchorages, 165 is
regulated navigation areas, 150 is deepwater ports:

| `cfr_part` | Polygons | Sections gone from title 33 |
|---|---:|---:|
| 110 | 645 | 0 |
| 166 | 28 | 0 |
| (null) | 4 | 0 |
| 165 | 1 | 0 |
| 150 | 1 | 0 |

[33 CFR 110.1(a)](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-D/part-110) says of subpart A: "The areas described in subpart A of this part are
designated as special anchorage areas for the purposes of rule 30 (33 CFR 83.30) and rule 35
(33 CFR 83.35) of the Inland Navigation Rules... Vessels of less than 20 meters in length; and
barges, canal boats, scows, or other nondescript craft, are not required to sound signals required
by rule 35... Vessels of less than 20 meters are not required to exhibit anchor lights or shapes
required by rule 30." Subpart B anchorage grounds are "established, and the rules and regulations
in relation thereto adopted, pursuant to the authority contained in section 7 of the act of
March 4, 1915" (110.1(b)).

The ten locations with the most polygons, and the largest anchorages:

| State suffix of `location` | Polygons |
|---|---:|
| CA | 93 |
| NY | 82 |
| MA | 54 |
| LA | 48 |
| FL | 45 |
| CT | 43 |
| ME | 32 |
| VA | 30 |
| HI | 23 |
| WA | 22 |

| `anchorage_name` | `location` | Type | km² |
|---|---:|---:|---:|
| Vineyard and Nantucket Sounds Anchorage J | Buzzards Bay, MA | unrestricted | 864.0 |
| Vineyard and Nantucket Sounds Anchorage I | Buzzards Bay, MA | unrestricted | 812.6 |
| Vineyard and Nantucket Sounds Anchorage G | Buzzards Bay, MA | unrestricted | 387.8 |
| Galveston Entrance | Galveston Entrance, TX | fairway | 355.7 |
| Aransas Pass | Aransas Pass, TX | fairway | 261.0 |
| Anchorage 9 | San Francisco Bay, CA | general | 192.0 |
| Sabine Pass Inshore | Sabine Pass, LA | fairway | 187.9 |
| Freeport Harbor | Freeport Harbor, TX | fairway | 154.7 |

## Vintage: the most important caveat

The shipped GeoPackage was generated from the Code of Federal Regulations of **2022-11-17** and
published 2023-10; the zip has not changed since (Last-Modified 2023-10-26, checked 2026-12-03),
and the [InPort record](https://www.fisheries.noaa.gov/inport/item/48849) gives the maintenance frequency as "None Planned". The CFR has
had four years to move on, and nothing in the file says whether it did. This builder checks every
cited section against the live
[eCFR structure for title 33](https://www.ecfr.gov/api/versioner/v1/structure/2026-01-01/title-33.json) (the 2026-01-01 edition, which lists
4,693 sections in title 33, 169 of
them in part 110) and records the answer in `cfr_section_current`:

- 655 distinct paragraph citations across 162 distinct sections.
- **Every section cited in the data still exists** in the 2026-01-01 edition of title 33, so `cfr_section_current` is true on all 679 rows. That is the reassuring half of the answer.
- `cfr_section_current` being true means the section *number* still exists, not that its text or
  its boundary is unchanged, and this check cannot see a boundary that was amended in place. For
  current law, read [eCFR part 110](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-D/part-110).

Other gaps: `code_federal_regulations` is null on 4 rows, `anchorage_type` on
4, and `effective_date` on 60. Effective dates run
1967-12-12 to 2022-06-21 on the 619 rows that have one.

## Accuracy and fitness

MarineCadastre's use constraint for the layer is "For coastal and ocean planning" and its access
constraint is "None" ([InPort record](https://www.fisheries.noaa.gov/inport/item/48849)). The geometry was built from the CFR text plus
electronic and raster navigational charts. **Do not navigate with it**: the polygon is a
digitisation of a legal description, and the controlling document is the regulation, not this file.
Positions are published in NAD83 and converted here to CRS84, a shift of about a metre.

## Where to fix the data

Errors in the polygons or the citations belong with the producer, not this mirror: NOAA Office for
Coastal Management, [coastal.info@noaa.gov](mailto:coastal.info@noaa.gov), via
[MarineCadastre.gov](https://marinecadastre.gov/data/). Errors in the regulation itself belong with the US Coast
Guard district named in the regulation.

## Further reading

- [33 CFR part 110, Anchorage Regulations, on eCFR](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-D/part-110)
- [InPort metadata record 48849](https://www.fisheries.noaa.gov/inport/item/48849) for NOAA's own abstract, constraints and lineage
- [MarineCadastre.gov data registry](https://marinecadastre.gov/data/)
- [MarineCadastre disclaimer](https://www.marinecadastre.gov/about/disclaimer.html)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md),
  section "US MarineCadastre anchorage areas"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`marinecadastre-anchorage-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet) | 2.4 MB |
| PMTiles | [`marinecadastre-anchorage-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.pmtiles) | 1.2 MB |

Row count: 679 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| MarineCadastre anchorage type (default) | Colour by the source `anchorageType`: dark amber special anchorage areas, amber unrestricted, light amber general, red explosives, olive fairway, violet naval, orange commercial. The eight types with fewer than twenty polygons share the grey 'other' swatch, so the legend stays readable. |
| Area of the anchorage | Stepped amber by area in square kilometres: under 0.1, 0.1-0.5, 0.5-2, 2-10, 10-50 and over 50. Separates a single-berth special anchorage from an offshore anchorage ground. |
| Subpart of 33 CFR 110 | Amber for subpart A special anchorage areas, where vessels under 20 m need no anchor light or sound signal, violet for subpart B anchorage grounds. The legal distinction the type field does not make. |
| Era the designation took effect | Stepped amber by the year in `effective_date`: before 1970, 1970-1989, 1990-2004, 2005-2014 and 2015 or later. Rows with no effective date take the darkest step, so read it with the null count in the README. |
| Single colour | Every polygon in one amber tone: a plain overlay to put under a track or a density raster. No legend, by design. |

## Source and license

Producer: [U.S. Coast Guard](https://www.uscg.mil/).
Original source: [Anchorage Areas (33 CFR 110), MarineCadastre.gov](https://www.fisheries.noaa.gov/inport/item/48849).
Original files:

- [Anchorage.zip (1,971,766 bytes; Last-Modified 2023-10-26; verified 2026-12-03)](https://marinecadastre.gov/downloads/data/mc/Anchorage.zip)

Mirrored release: **2022-11-17 CFR basis; zip modified 2023-10-26**.

License: [US Government work; use constraint "For coastal and ocean planning."; access constraints none](https://www.marinecadastre.gov/about/disclaimer.html). No formal license; US federal work. Maintenance 'None Planned'; data from eCFR 2022-11-17, published 2023-10.

Attribution: *U.S. Coast Guard; NOAA Office for Coastal Management, MarineCadastre.gov, Anchorage Areas*

Cite as: *U.S. Coast Guard (2022). Anchorage Areas (CFR 2022, Title 33, Part 110). NOAA Office for Coastal Management, MarineCadastre.gov.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
