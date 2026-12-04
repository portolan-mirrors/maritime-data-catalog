# Danger zones and restricted areas in US waters (33 CFR 334)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html).

422 military danger zones and restricted areas in United States waters, designated by the [US Army Corps of Engineers](https://www.usace.army.mil/) under [33 CFR part 334](https://www.ecfr.gov/current/title-33/chapter-II/part-334) and published by NOAA Office for Coastal Management on [MarineCadastre.gov](https://marinecadastre.gov/data/). [33 CFR 334.2](https://www.ecfr.gov/current/title-33/section-334.2) defines the two main types: a danger zone is "A defined water area (or areas) used for target practice, bombing, rocket firing or other especially hazardous operations, normally for the armed forces", and a restricted area is "A defined water area for the purpose of prohibiting or limiting public access to the area". Each row carries the regulation, the agency the water is reserved for, the office that controls entry, the metes-and-bounds text, and what the outline was digitised from. For AIS work this layer gives context for unusual vessel behavior in US waters: a track that detours around nothing, or a vessel loitering where no port or anchorage explains it, is often beside a live range. This covers US waters only; the companions are `maritime-security/emodnet-military-and-munitions-areas` for Europe and `maritime-security/osm-restricted-areas` globally. The shipped file is from 2022 and the layer has no planned maintenance, so read the vintage note in the README before relying on it. Geometry is CRS84, transformed from the source's NAD83. It is for coastal and ocean planning, not for navigation. [InPort metadata record](https://www.fisheries.noaa.gov/inport/item/48876) · [MarineCadastre data registry](https://marinecadastre.gov/data/) · [eCFR part 334](https://www.ecfr.gov/current/title-33/chapter-II/part-334) · [license and disclaimer](https://www.marinecadastre.gov/about/disclaimer.html).

## What a row is

One row per designated area. 422 rows, 422 with geometry, 422 in the
tiles, covering 560,805.9 km² in total, from 0.0 km² to
431,482.2 km² (median 2.349 km²). 0 rows are multi-part.
The layer is 104,661 vertices in total, the largest polygon 11,677, and
6 rows exceed 2,000 vertices, so a point-in-polygon join over millions of vessel
positions needs no `*-subdivided` companion and none is published.

NOAA's abstract notes that the data come "as outlined by the Code of Federal Regulations (CFR) and
the Raster Navigational Charts (RNC)", and that "Other features in this dataset include: Danger
Area, Missile Testing Area, Naval Operations Area, Prohibited Area, Restricted Airspace, Test
Area, and Torpedo Testing Area" ([InPort record 48876](https://www.fisheries.noaa.gov/inport/item/48876)).

## What is in the data

By type. Only the first two are defined in the regulation; `boundary_type_definition` carries
those definitions verbatim and is null for the rest:

| `boundary_type` | Polygons | Total km² | Median km² |
|---|---:|---:|---:|
| Restricted Area | 260 | 27676.4 | 0.88 |
| Danger Zone | 148 | 99148.5 | 12.76 |
| Danger Area | 5 | 2165.1 | 374.55 |
| Prohibited Area | 3 | 3.6 | 0.61 |
| Restricted Airspace | 2 | 255.0 | 127.52 |
| Torpedo Testing Area | 1 | 16.0 | 16.02 |
| Missile Testing Area | 1 | 431482.2 | 431482.2 |
| Test Area | 1 | 10.8 | 10.78 |
| Naval Operations Area | 1 | 48.3 | 48.29 |

By the agency the water is reserved for (`agency_primary`, the first agency named):

| `agency_primary` | Polygons | Total km² |
|---|---:|---:|
| U.S. Navy | 237 | 30417.0 |
| U.S. Air Force | 56 | 86892.2 |
| U.S. Marine Corps | 50 | 1039.9 |
| U.S. Army | 39 | 433542.9 |
| (null) | 19 | 2286.8 |
| U.S. Coast Guard | 11 | 26.6 |
| NASA | 6 | 3321.6 |
| Missile Defense Agency | 1 | 2.6 |
| U.S. Armed Forces | 1 | 35.3 |
| Air National Guard | 1 | 3238.2 |
| Virginia National Guard | 1 | 2.8 |

By state or territory, the twelve with the most areas:

| `state` | Polygons | Total km² |
|---|---:|---:|
| VA | 79 | 6061.0 |
| FL | 77 | 81760.5 |
| CA | 60 | 2204.5 |
| SC | 47 | 400.1 |
| NC | 36 | 2053.0 |
| MD | 22 | 890.6 |
| WA | 17 | 333.0 |
| AK | 12 | 22646.9 |
| PR | 11 | 804.1 |
| HI | 9 | 1497.5 |
| ME | 9 | 71.5 |
| GU | 5 | 30.9 |

The largest areas, which are the offshore operating areas rather than the coastal ranges:

| `boundary_name` | State | Type | Agency | km² |
|---|---:|---:|---:|---:|
| Pacific Ocean at Kwajalein Atoll, Marshall Isl | MH | Missile Testing Area | U.S. Army | 431482.2 |
| Gulf of Mexico - south from Choctawhatchee Bay | FL | Danger Zone | U.S. Air Force | 40691.6 |
| Straits of Florida and Florida Bay in vicinity | FL | Restricted Area | U.S. Navy | 23963.8 |
| Bristol Bay - air-to-air weapon range, Alaskan | AK | Danger Zone | U.S. Air Force | 13667.9 |
| Gulf of Mexico south of Apalachee Bay - Air Fo | FL | Danger Zone | U.S. Air Force | 9380.9 |
| Blying Sound area, Gulf of Alaska - air-to-air | AK | Danger Zone | U.S. Air Force | 8725.9 |
| Gulf of Mexico south and west of Apalachicola, | FL | Danger Zone | U.S. Air Force | 6448.6 |
| Atlantic Ocean off Georgia Coast - air-to-air  | GA | Danger Zone | U.S. Air Force | 5262.2 |

`contact` names 179 distinct controlling offices: the office a mariner asks for
permission to enter, and the single most operationally useful column here.

## How much to trust an outline

| `boundary_source` | Polygons |
|---|---:|
| U.S. Code of Federal Regulations | 355 |
| Raster Navigational Charts | 63 |
| National Geodetic Survey | 2 |
| Federal Register | 2 |

The Code of Federal Regulations rows are digitisations of a legal metes-and-bounds description,
which `boundary_description` reproduces. The Raster Navigational Chart rows were traced from a
chart note instead, and their `boundary_identifier` is a chart reference rather than a citation.

Original datum, before MarineCadastre put everything in NAD83:

| `native_datum` | Polygons |
|---|---:|
| NAD83 | 393 |
| NAD27 | 12 |
| WGS84 | 6 |
| UTM18N | 3 |
| UTM10N | 3 |
| Guam 1963 | 2 |
| UTM4N | 1 |
| UTM9N | 1 |
| UTM16N | 1 |

The producer does not say whether the NAD27 and Guam 1963 rows had a datum shift applied. An
unapplied NAD27 shift is tens to hundreds of metres in the conterminous US, which matters at the
edge of a live firing range.

## Citations, and the vintage caveat

400 rows carry a CFR citation (355 distinct identifiers over
201 distinct sections). The other 22 identify the area by chart note or
FAA airspace designator instead, for example:

| `boundary_identifier` | `boundary_type` | State |
|---|---:|---:|
| R-6604A | Restricted Airspace | VA |
| R-6604B | Restricted Airspace | VA |
| See RNC #12221 (Note B) | Danger Area | VA |
| See RNC 11490 (Note B) | Danger Area | FL |
| See RNC 11520 (Note B) | Danger Area | NC |
| See RNC 11521 (Note B) | Danger Area | SC |

The zip was last modified 2022-10-27 (checked 2026-12-03) and the
[InPort record](https://www.fisheries.noaa.gov/inport/item/48876) states the time frame as 2022-07-01. This builder checks each cited
section against the live [eCFR structure for title 33](https://www.ecfr.gov/api/versioner/v1/structure/2026-01-01/title-33.json) (the 2026-01-01 edition:
4,693 sections in title 33, 210 of
them in part 334):

- Every section cited in the data still exists in the 2026-01-01 edition of title 33, so `cfr_section_current` is true wherever a citation is present.
- The check cannot see a boundary that was amended in place, and four years of Federal Register
  notices are invisible to it. For current law, read [eCFR part 334](https://www.ecfr.gov/current/title-33/chapter-II/part-334).

The producer's own source links show link rot. `boundary_source_url` has
11 distinct values. Checked at build time with a redirect-following HEAD request,
0 of them failed, which affects 0 rows
(0.0%). Every `gpo.gov/fdsys` path now redirects to
govinfo.gov, and govinfo answers some of those PDFs with a 502, not always the same ones, so
treat the status column below as a sample from one build rather than a fixed verdict, and expect
more of these links to rot than any single run shows. The authoritative, stable substitute for
all of them is [eCFR part 334](https://www.ecfr.gov/current/title-33/chapter-II/part-334):

| `boundary_source_url` | Rows | HTTP |
|---|---:|---:|
| http://www.gpo.gov/fdsys/pkg/CFR-2012-title33-vol3/pdf/CFR-2012-title33-… | 291 | 200 |
| http://seamlessrnc.nauticalcharts.noaa.gov/ArcGIS/rest/services/RNC/NOAA… | 63 | 301 |
| https://www.ecfr.gov/current/title-33/chapter-II/part-334 | 30 | 200 |
| http://www.gpo.gov/fdsys/pkg/CFR-2017-title33-vol3/pdf/CFR-2017-title33-… | 12 | 200 |
| http://www.gpo.gov/fdsys/pkg/CFR-2013-title33-vol3/pdf/CFR-2013-title33-… | 11 | 200 |
| https://www.gpo.gov/fdsys/pkg/CFR-2015-title33-vol3/pdf/CFR-2015-title33… | 5 | 200 |
| http://www.gpo.gov/fdsys/pkg/CFR-2014-title33-vol3/pdf/CFR-2014-title33-… | 4 | 200 |
| http://www.gpo.gov/fdsys/pkg/FR-2004-06-09/pdf/04-12968.pdf | 2 | 200 |
| http://www.ngs.noaa.gov/NSDE/ | 2 | 200 |
| https://www.gpo.gov/fdsys/pkg/CFR-2016-title33-vol2/pdf/CFR-2016-title33… | 1 | 200 |
| https://www.gpo.gov/fdsys/pkg/CFR-2017-title33-vol3/pdf/CFR-2017-title33… | 1 | 200 |

## Accuracy and fitness

MarineCadastre's use constraint is "For coastal and ocean planning" ([InPort record](https://www.fisheries.noaa.gov/inport/item/48876)).
This layer is not for navigation and is not a live picture of what is active. A danger zone
is often closed only intermittently (33 CFR 334.2 says they "may be closed to the public on a
full-time or intermittent basis, as stated in the regulations"), and nothing in this layer says
when. The authority for entry is the office in `contact` and the regulation in
`boundary_identifier`; the broadcast authority for what is active today is the Local Notice to
Mariners.

## Where to fix the data

Errors in the polygons belong with NOAA Office for Coastal Management,
[coastal.info@noaa.gov](mailto:coastal.info@noaa.gov), through
[MarineCadastre.gov](https://marinecadastre.gov/data/). Errors in the regulation belong with the US Army Corps of
Engineers district, or the office named in `contact`.

## Further reading

- [33 CFR part 334, Danger Zone and Restricted Area Regulations](https://www.ecfr.gov/current/title-33/chapter-II/part-334), and the definitions at
  [334.2](https://www.ecfr.gov/current/title-33/section-334.2)
- [InPort metadata record 48876](https://www.fisheries.noaa.gov/inport/item/48876)
- [MarineCadastre.gov data registry](https://marinecadastre.gov/data/) and [disclaimer](https://www.marinecadastre.gov/about/disclaimer.html)
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 6, which proposed this collection, and the
  [maritime-security dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/maritime-security.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`marinecadastre-danger-zones-restricted-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet) | 1.4 MB |
| PMTiles | [`marinecadastre-danger-zones-restricted-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.pmtiles) | 2.3 MB |

Row count: 422 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Type of area (default) | Colour by `boundary_type`: crimson danger zones (target practice, bombing, rocket firing), dark crimson restricted areas (access prohibited or limited), and the seven smaller chart-note types in distinct reds and purples. The two main types are the ones 33 CFR 334.2 defines. |
| Agency the area is reserved for | Colour by the first agency in `agency_of_use`: Navy, Air Force, Marine Corps, Army, Coast Guard (blue, because it is not a combat range) and NASA. Areas with no agency recorded are grey. Answers 'whose range is this'. |
| Area of the zone | Stepped crimson by area in square kilometres: under 1, 1-10, 10-100, 100-1,000, 1,000-5,000 and over 5,000. A few offshore operating areas are thousands of square kilometres and dominate the total; most are small. |
| What the boundary came from | Dark crimson where the boundary was digitised from the Code of Federal Regulations, orange where it was traced from a raster navigational chart note, crimson from the Federal Register, grey from a National Geodetic Survey source. A map of how much to trust each outline. |
| Single colour | Every polygon in one crimson tone: a plain overlay to put under a track or another layer. No legend, by design. |

## Source and license

Producer: [U.S. Army Corps of Engineers](https://www.usace.army.mil/).
Original source: [Danger Zones and Restricted Areas, MarineCadastre.gov](https://www.fisheries.noaa.gov/inport/item/48876).
Original files:

- [DangerZoneRestrictedArea.zip (1,243,035 bytes; verified live 2026-12-03)](https://marinecadastre.gov/downloads/data/mc/DangerZoneRestrictedArea.zip)
- [InPort metadata record 48876](https://www.fisheries.noaa.gov/inport/item/48876)

Mirrored release: **zip Last-Modified 2022-10-27**.

License: [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html). No formal license; US federal work, as with the other MarineCadastre layers in this catalog. Derived from the Code of Federal Regulations and raster nautical charts. Not for navigation.

Attribution: *U.S. Army Corps of Engineers (33 CFR 334); NOAA Office for Coastal Management, MarineCadastre.gov*

Cite as: *NOAA Office for Coastal Management. Danger Zones and Restricted Areas. MarineCadastre.gov. Retrieved <date>.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
