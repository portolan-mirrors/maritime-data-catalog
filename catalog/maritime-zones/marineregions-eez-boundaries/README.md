# Maritime Boundaries (EEZ boundary lines), Marine Regions v12

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez-boundaries/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

## Why there is no download here

> **The data for this collection is built and held, not published.** This page carries
> the metadata, the column documentation, the map styles and the tested queries; it
> carries no GeoParquet and no PMTiles asset.

Marine Regions is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which permits
redistribution. But VLIZ asks, on the [disclaimer page](https://www.marineregions.org/disclaimer.php) and on every
download form, that users not redistribute:

> “We kindly request our users not to make our products available for download elsewhere and to always refer to marineregions.org for the most up-to-date products and services.”

and the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetCapabilities) carries
`AccessConstraints` “Please contact VLIZ if you want to use a layer”. The request is not a licence condition — VLIZ
states that where its own provisions and the CC licence diverge, "the CC-license
provisions prevail" — but it is explicit, and this catalog honours it until VLIZ has
been asked.

So `tools/collections/build_marineregions-eez-boundaries.py` runs end to end and writes
`marineregions-eez-boundaries.parquet`, `marineregions-eez-boundaries-subdivided.parquet` and `marineregions-eez-boundaries.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: Maritime Boundaries and Exclusive Economic Zones (200NM), version 12, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:eez_boundaries` — ask VLIZ first, per its
access constraint.

## What a row is

One maritime boundary line segment, as VLIZ holds it. 2,349 rows, all
2,349 with geometry, all tiled; `line_id` is unique and never null. The WFS
reported `numberMatched` = 2,349 for layer `MarineRegions:eez_boundaries` and
2,349 features were read, so nothing was dropped.

These lines are not a separate product on the Marine Regions downloads page: VLIZ ships
them inside the EEZ download, described as "two shapefiles: polylines that represent the
maritime boundaries of the world's countries, the other one is a polygon layer
representing the Exclusive Economic Zone of countries". The sources page lists the pair
under one DOI, [10.14284/632](https://doi.org/10.14284/632), as "Exclusive Economic Zones
(200NM), version 12 (including the boundary polylines)".

VLIZ's description of the lines:

> “Boundaries have been built using information about treaties between coastal countries. When treaties are not available, median lines have been calculated. This dataset also contains delimitation of disputed boundaries and joint regimes.”

## The fifteen line types, in VLIZ's words

All fifteen documented types occur in this file. `line_type_desc` carries this table
verbatim, so the meaning travels with the data:

| `line_type` | Rows | VLIZ's definition ([line types page](https://marineregions.org/eezlinetype.php)) |
|---|---:|---|
| `Straight baseline` | 1,147 | The straight baseline provided by a state, sourced from the United Nations' DOALOS repository (see UNCLOS part II, article 7). |
| `Connection line` | 353 | A line added to bridge gaps between different types of lines (e.g. a median line to a treaty line). |
| `Treaty` | 272 | A division line defined by a treaty or agreement between two or more coastal states, sourced from the United Nations' DOALOS repository. |
| `Median line` | 215 | A line, known as the median line, is calculated as the boundary when boundaries are not defined by a treaty or agreement between coastal states. The median line connects points equidistant from the coastlines or baselines of both coastal states. |
| `200 NM` | 146 | Line calculated at a distance of 200 NM from straight, normal, or archipelagic baselines. |
| `Archipelagic baseline` | 66 | Baselines in Archipelagic Waters established by a state, sourced from the United Nations' DOALOS repository (see UNCLOS part IV, article 47). |
| `Unsettled median line (land)` | 44 | A median line calculated by VLIZ in cases where the unsettled status concerns sovereignty over land and no map or coordinates are provided. |
| `Court ruling` | 25 | A line representing a decision made by an international court or tribunal. |
| `Joint regime` | 21 | A line delineating joint regimes, geographical areas delimited by agreement between two or more coastal states with specific arrangements in relation to the exploration and exploitation of natural marine resources. Sourced from the United Nations' DOALOS repository. |
| `Unilateral claim (undisputed)` | 15 | An EEZ boundary defined by one state that is uncontested by another state. |
| `Unsettled (maritime)` | 15 | A line used in cases where the unsettled status is purely maritime in nature and (1) where a maritime boundary is being claimed by one state by means of a map or coordinates in an official document, but the matter is being contested by its neighbour/contradictory to claims made by its neighbours/unresolved in any other way, or (2) as the boundary between an overlapping claim and the high seas. |
| `Unsettled median line (maritime)` | 11 | A median line calculated by VLIZ in cases where the unsettled status is purely maritime in nature and no map or coordinates are provided. |
| `Unsettled (land)` | 10 | A line used in cases where the unsettled status concerns sovereignty over land and (1) where a maritime boundary is being claimed by one state by means of a map or coordinates in an official document, but the matter is being contested by its neighbour/contradictory to claims made by its neighbours/unresolved in any other way, or (2) as the boundary between an overlapping claim and the high seas. |
| `Normal baseline (official)` | 8 | The official normal baseline provided by a state (see UNCLOS part II, article 5). |
| `12 NM` | 1 | Outer limit of the 12 NM zone, as provided by an external source. |

Grouped into the six classes this catalog derives, for filtering:

| `line_class` (derived) | Rows |
|---|---:|
| `baseline` | 1,221 |
| `connection` | 353 |
| `agreed boundary` | 333 |
| `calculated boundary` | 215 |
| `outer limit` | 147 |
| `unsettled` | 80 |

### The unsettled lines

80 rows are one of the four `Unsettled*` types. This is the most useful
thing in the collection that no other open global dataset carries: a geometry of the
world's contested maritime boundaries, with VLIZ's reason for calling each one contested.
The longest:

| `line_name` | `line_type` | `territory1` | `territory2` | km |
|---|---|---|---|---:|
| South Georgia and the South Sandwich Islands 200 NM | Unsettled (land) | South Georgia and the South Sandwich Islands | Argentina | 4,636.6 |
| Wake Island / Enenkio 200 NM | Unsettled (land) | Wake Island / Enenkio | Wake Island / Enenkio | 1,809.4 |
| Falkland / Malvinas Islands 200 NM | Unsettled (land) | Falkland / Malvinas Islands |  | 1,547.8 |
| Taiwan - China | Unsettled median line (land) | Taiwan | China | 1,440.7 |
| Greece - Turkey | Unsettled median line (maritime) | Greece | Turkey | 1,397.1 |
| Falkland / Malvinas Islands - Argentina | Unsettled median line (land) | Falkland / Malvinas Islands | Falkland / Malvinas Islands | 1,242.5 |
| Vietnam 200 NM | Unsettled (land) | Vietnam |  | 1,211.5 |
| Philippines - Malaysia | Unsettled median line (land) | Philippines | Malaysia | 1,116.9 |
| Philippines 200 NM | Unsettled (maritime) | Philippines |  | 1,021.5 |
| Russia - Overlapping claim Japan / Russia | Unsettled median line (land) | Russia | Overlapping claim Japan / Russia | 957.6 |
| Overlapping claim France / Republic of Mauritius - Republic of Mauritius | Unsettled median line (land) | Overlapping claim area Réunion (France) / Republic of Mauritius | Republic of Mauritius | 946.4 |
| Overlapping claim France / Republic of Mauritius - Madagascar | Unsettled median line (land) | Overlapping claim area Réunion (France) / Republic of Mauritius | Madagascar | 684.6 |

Note VLIZ's own position: it "expresses no opinion about the legal state neither of any
country, territory or area nor concerning its delimitation, frontier or borders", and the
data "has no legal value whatsoever". Treat `is_unsettled` as VLIZ's editorial judgement
about its own sources, not as a legal finding.

### Joint regimes

22 rows delimit a joint regime — an area two or more states agreed to
administer together instead of dividing — across 20 named
regimes:

| `joint_reg` | Lines | km |
|---|---:|---:|
| Joint regime area: South Korea / Japan | 1 | 1,299.1 |
| Joint regime area: Ecuador / Colombia | 1 | 1,155.0 |
| Joint regime area: Senegal / Guinea-Bissau | 1 | 1,129.3 |
| Joint regime area: Costa Rica / Ecuador (Galapagos) | 1 | 1,043.7 |
| Joint regime area: São Tomé and Principe / Nigeria | 1 | 999.6 |
| Joint regime area: Peru / Ecuador | 1 | 976.1 |
| Joint regime area: Iceland / Norway (Jan Mayen) | 1 | 892.1 |
| Joint regime area: Uruguay / Argentina | 1 | 816.6 |
| Joint regime area: United States / Russia | 3 | 800.0 |
| Joint regime area: United Kingdom / Denmark (Faeroe Islands) | 1 | 754.1 |
| Joint regime area: Jamaica / Colombia | 1 | 622.2 |
| Joint regime area: Dominican Republic / Colombia | 1 | 504.3 |

## Provenance, and how much of it is VLIZ's own construction

| `origin` | Rows |
|---|---:|
| `Database` | 1,519 |
| `Link` | 373 |
| `Median` | 265 |
| `Buffer` | 119 |
| `External` | 73 |

The [methodology page](https://marineregions.org/eezmethodology.php) is what makes `origin` readable. `Median` lines
are VLIZ's: "the boundary between nations was calculated by Marine Regions and defined as
the Median Line … achieved by drawing Thiessen polygons rooted on points along both the
straight and normal baselines". `Buffer` lines are the 12, 24 and 200 NM limits generated
from a baseline. `Connection line` rows — a `line_type`, not an origin — exist because
"there is an unavoidable mismatch between the median lines calculated by Marine Regions
and those published by or retrieved from points from third parties", and polygons cannot
be closed without them. So a line here can be a treaty, or it can be a line VLIZ drew to
make the polygons close. `origin` and `line_type` together tell you which.

Every row carries `source1` and, on 2,349 rows, a `url1` to the
document.

By document date, with the 2 placeholder rows excluded:

| `doc_year` | Rows |
|---|---:|
| 1960-1979 | 293 |
| 1980-1999 | 514 |
| 2000 and later | 1,529 |
| before 1960 | 11 |

## Longest lines

| `line_name` | `line_type` | `origin` | km | Vertices |
|---|---|---|---:|---:|
| Hawaii (United States) 200 NM | 200 NM | External | 15,673.5 | 8,833 |
| Chile 200 NM | 200 NM | Buffer | 11,928.4 | 28,612 |
| Brazil 200 NM | 200 NM | Buffer | 11,230.5 | 32,008 |
| Australia 200 NM | 200 NM | External | 10,790.7 | 6,442 |
| New Zealand 200 NM | 200 NM | Link | 10,379.9 | 6,095 |
| Japan 200 NM | 200 NM | Buffer | 8,839.9 | 20,910 |
| Russia 200 NM | 200 NM | Buffer | 8,420.1 | 924 |
| French Polynesia (France) 200 NM | 200 NM | Buffer | 8,127.6 | 20,518 |
| Greenland (Denmark) Straight Baseline | Straight baseline | Database | 6,876.6 | 191 |
| Canada 200 NM | 200 NM | Buffer | 6,738.1 | 7,134 |

## Quirks

- **Lines, so no legend.** The data browser derives a legend only from a `match` or
  `step` colour on a fill or circle layer. All five styles here are line styles and none
  produces one; each description says so. A companion point layer of boundary midpoints
  was considered and left out: it would carry a legend but invent geometry that is not
  VLIZ's.
- **`doc_date` has a 1899-12-31 placeholder** on 2 rows. Use `doc_year`,
  which is null there.
- **`length_km` is VLIZ's figure, and this catalog could not check it.** It is
  not independently verified: DuckDB's `ST_Length_Spheroid` returns NaN on 0 of the 2,338 rows with a non-zero length, and differs from VLIZ by a median 51.3% on the rest, which is a tool limitation rather than a measurement. Unlike the area figures in the polygon collections, which were
  verified against an equal-area measurement, this one is taken on trust.
- **No ISO codes in the source.** `iso3`, `sovereign_iso3`, `iso3_2` and
  `sovereign_iso3_2` are derived by looking the MRGIDs up in the EEZ layer, and are
  filled on 2,254, 2,327, 824 and
  850 rows of 2,349.
- **One-sided lines.** 1,463 rows have no `territory2`: a baseline or
  an outer limit has only one party.
- **4 of 2,349 source rows are not valid geometry.**
  `ST_MakeValid` repaired each and only the linear parts were kept.
- **Geometry is split at the antimeridian already** — 2,995 line parts, of which
  0 straddle it, though 11 rows have parts on both sides.
- **These are boundaries, not navigational aids.** VLIZ: “Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes. It is developed solely for scientific, educational and research purposes.” VLIZ adds: “VLIZ expresses no opinion about the legal state neither of any country, territory or area nor concerning its delimitation, frontier or borders. The data has no legal value whatsoever.”

## Fixing the data

Corrections go to the producer, not to this catalog. VLIZ takes them at
[info@marineregions.org](mailto:info@marineregions.org) and on its public issue tracker,
[vlizBE/marineregions-issues](https://github.com/vlizBE/marineregions-issues). VLIZ also asks: "If Marine Regions' data is used
for a publication or product, we kindly request to inform us."

## Further reading

- [Marine Regions downloads](https://www.marineregions.org/downloads.php) — the producer's own files, and the form
- [Maritime Boundaries methodology](https://marineregions.org/eezmethodology.php) — baselines, median lines, connection lines, and how each zone is computed
- [Attribute table](https://marineregions.org/eezattribute.php) — the data dictionary every column description cites
- [Line types](https://marineregions.org/eezlinetype.php) — all 15 values of `line_type`, defined by VLIZ
- [Licence, terms of use and citation](https://www.marineregions.org/disclaimer.php)
- [MRGID in the Marine Regions gazetteer](https://www.marineregions.org/mrgid.php)
- [UNCLOS, the full text](https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_e.pdf)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/marine-regions.md)

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Map styles

| Style | What it shows |
|---|---|
| Type of line (LINE_TYPE) (default) | VLIZ's own 15-value `LINE_TYPE`, grouped by colour family: indigo for the three kinds of baseline, teal for the 12 and 200 NM outer limits, green for treaty and court-ruling boundaries, amber for joint regimes and unilateral claims, violet for median lines VLIZ calculated, red for the four unsettled types, grey for connection lines. The red lines are the contested ones and the point of the style. This collection is lines, and the data browser derives a legend only from a `match` or `step` colour on a fill or circle layer, so **no legend appears for this style**; the colours are documented here instead. |
| What kind of line it is (grouped) | The same 15 types collapsed into six classes this catalog derives: baseline, outer limit, agreed boundary, calculated boundary, unsettled, connection. Read it as a provenance map: how much of the world's maritime delimitation is agreed, how much VLIZ computed, and how much is in dispute. A line layer, so no legend appears; the colours are documented here. |
| How the line was produced (ORIGIN) | VLIZ's `ORIGIN`: Database for a line held in the Marine Regions database, Link for one linked from a source document, Median for a line VLIZ calculated as a median, Buffer for one generated by buffering a baseline, External for one taken from an outside dataset. A quality-control read: buffered and calculated lines are VLIZ's own construction, not a state's claim. A line layer, so no legend appears; the colours are documented here. |
| Line length (km) | Five dark-to-light bands on VLIZ's `LENGTH_KM`: under 10 km, 10-49, 50-199, 200-999, and 1 000 km and over. Most rows are short baseline segments; the long ones are 200 NM outer limits. A line layer, so no legend appears; the colours are documented here. |
| Plain overlay | Every line in one indigo, thin at low zoom and heavier close in, for use as a boundary graticule under another collection. A line layer, so no legend appears; the colours are documented here. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World EEZ v12 boundary polylines](https://www.marineregions.org/downloads.php).
Original files:

- [World EEZ v12 boundary polylines (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_EEZ_v12_20231025_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:eez_boundaries (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez_boundaries&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v12 (2023-10-25)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Lines are included in the EEZ download and served as WFS layer eez_boundaries (2349 features, 2026-12-03). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2023). Maritime Boundaries Geodatabase: Maritime Boundaries and Exclusive Economic Zones (200NM), version 12. Available online at https://www.marineregions.org/. https://doi.org/10.14284/632*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
