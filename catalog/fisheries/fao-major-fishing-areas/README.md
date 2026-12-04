# FAO major fishing areas

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode).

The grid every capture-fishery statistic is reported against: [FAO](https://www.fao.org/fishery/en/area)'s [Major Fishing Areas for Statistical Purposes](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28) as 370 polygons, marine areas only, in five nested levels from the 19 major areas down to 6 sub-units. FAO's record calls the boundaries "arbitrary areas, the boundaries of which were determined in consultation with international fishery agencies", drawn so that they "coincide with the areas of competence of other fishery commissions when existing" ([GeoNetwork record](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28)). Built from the `fifao:FAO_AREAS_ERASE` layer on the [FAO Fisheries GeoServer WFS](https://www.fao.org/fishery/geoserver/wfs), the variant FAO erases at the coastline and aligns to the UN Geospatial country boundaries. It supports labeling a vessel position with its FAO area code and name, and comparing a track against a reported catch or effort figure. The levels overlap by design, so one position matches up to five rows; the [agent guide](AGENTS.md) shows how to pick one. A companion `fao-major-fishing-areas-subdivided.parquet` holds the same areas cut into parts of about 256 vertices for fast point-in-polygon joins. Inside Area 27, [ICES statistical areas and rectangles](../ices-statistical-areas/README.md) add the 0.5 by 1 degree statistical rectangle grid European catch returns use, which FAO does not publish, and a non-overlapping partition of the same codes (98 of these rows sit inside Area 27).

Release: FAO edition 2026.1.0 (published 2008-02-15, last revised 2026-02-02, per the
[GeoNetwork record](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28)). Layer `fifao:FAO_AREAS_ERASE`, described by FAO as "FAO statistical areas
(Marine) - Multipolygons / Erased by coastline (intermediate resolution - aligned with UN
countries & territories)".

## What a row is

One FAO statistical area at one level. FAO states the hierarchy as: "The internationally
accepted standard practice is to divide a statistical area into one of more statistical
subareas, then divide a subarea into one of more statistical divisions and finally divide a
division into one or more statistical sub-divisions" ([CWP Handbook](https://www.fao.org/cwp-on-fishery-statistics/handbook/general-concepts/main-water-areas)). The data adds a
fifth level, `SUBUNIT`, which the handbook text does not mention.

| `area_level` | FAO's label | Rows | Endorsed | Draft |
|---|---|---:|---:|---:|
| `MAJOR` | Major areas | 19 | 19 | 0 |
| `SUBAREA` | Subareas | 89 | 74 | 15 |
| `DIVISION` | Divisions | 165 | 163 | 2 |
| `SUBDIVISION` | Sub-divisions | 91 | 91 | 0 |
| `SUBUNIT` | Sub-units | 6 | 6 | 0 |

283 of the 370 rows are leaves: no other row's code extends theirs.

## The levels overlap

A row at one level covers the same water as its parent, so a point matches one row per
level: a probe at 3.5 E, 54.5 N returns `27` (MAJOR), `27.4` (SUBAREA), `27.4.b` (DIVISION). Filtering to a specific `area_level`, or to
`is_leaf` for the finest area that contains the point, resolves the overlap. The
[agent guide](AGENTS.md) carries both recipes.

## The 19 marine major areas

| Code | `name_en` | `ocean` |
|---|---|---|
| 18 | Arctic Sea | Arctic |
| 21 | Atlantic, Northwest | Atlantic |
| 27 | Atlantic, Northeast | Atlantic |
| 31 | Atlantic, Western Central | Atlantic |
| 34 | Atlantic, Eastern Central | Atlantic |
| 37 | Mediterranean and Black Sea | Atlantic |
| 41 | Atlantic, Southwest | Atlantic |
| 47 | Atlantic, Southeast | Atlantic |
| 48 | Atlantic, Antarctic | Atlantic |
| 51 | Indian Ocean, Western | Indian |
| 57 | Indian Ocean, Eastern | Indian |
| 58 | Indian Ocean, Antarctic | Indian |
| 61 | Pacific, Northwest | Pacific |
| 67 | Pacific, Northeast | Pacific |
| 71 | Pacific, Western Central | Pacific |
| 77 | Pacific, Eastern Central | Pacific |
| 81 | Pacific, Southwest | Pacific |
| 87 | Pacific, Southeast | Pacific |
| 88 | Pacific, Antarctic | Pacific |

Only marine areas are here. FAO also publishes 8 major inland fishing areas (codes 01 to
08) as the separate layer `fifao:FAO_AREAS_INLAND`, which this collection does not mirror.

## Quirks

- **Draft boundaries.** 17 rows carry `status = 'draft'`.
  FAO's feature catalogue defines the column as "Area status (endorsed by CWP, or draft)",
  so a draft row is a boundary FAO publishes but the Coordinating Working Party on Fishery
  Statistics has not endorsed. Statistics are not reported against them. They are:

| `fao_code` | Level | `name_en` |
|---|---|---|
| `71.1` | SUBAREA | Pacific, West central / 71.1 |
| `71.2` | SUBAREA | Pacific, West central / 71.2 |
| `71.3` | SUBAREA | Pacific, West central / 71.3 |
| `71.4` | SUBAREA | Pacific, West central / 71.4 |
| `71.5` | SUBAREA | Pacific, West central / 71.5 |
| `71.6` | SUBAREA | Pacific, West central / 71.6 |
| `71.7` | SUBAREA | Pacific, West central / 71.7 |
| `71.8` | SUBAREA | Pacific, West central / 71.8 |
| `81.1` | SUBAREA | Pacific, Southwest / 81.1 |
| `81.1.1` | DIVISION | Pacific, Southwest / 81.1.1 |
| `81.1.2` | DIVISION | Pacific, Southwest / 81.1.2 |
| `81.2` | SUBAREA | Pacific, Southwest / 81.2 |
| `81.3` | SUBAREA | Pacific, Southwest / 81.3 |
| `81.4` | SUBAREA | Pacific, Southwest / 81.4 |
| `81.5` | SUBAREA | Pacific, Southwest / 81.5 |
| `81.6` | SUBAREA | Pacific, Southwest / 81.6 |
| `81.7` | SUBAREA | Pacific, Southwest / 81.7 |

- **Missing names.** `name_en`, `name_fr`, `name_es` and `name` are all null on
  5 rows (`27.3.b, c`, `47.A`, `47.B`, `47.C`, `47.D`). FAO ships
  the codes without names for these. `name` differs from `name_en` on 0
  rows. `name_fr` is null on 32 rows and `name_es` on 32.
- **`subocean` has no published meaning.** FAO's feature catalogue defines the column only as
  "Subocean" and lists no values ([feature catalogue](https://www.fao.org/fishery/geonetwork/srv/eng/csw?service=CSW&request=GetRecordById&version=2.0.2&outputSchema=http://www.isotc211.org/2005/gfc&elementSetName=full&id=ac02a460-da52-11dc-9d70-0017f293bd28_dsd)). The data holds
  the integers 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
  as text. The derived `subocean_label` column pairs each value with the major-area codes that
  carry it, so the grouping is visible; the reading is this catalog's, not FAO's.
- **No country column.** FAO's areas are statistical, not jurisdictional, so there is no
  sovereign and no `iso3` here. For "whose water is this" join to the maritime-zones group.
- **Boundaries are not legal.** FAO's own disclaimer: "The designations employed and the
  presentation of material in the map(s) are for illustration only and do not imply the
  expression of any opinion whatsoever on the part of FAO concerning the legal or
  constitutional status of any country, territory or sea area or concerning the delimitation
  of frontiers or boundaries."
- **Large polygons.** 2,500,190 vertices in total, up to 189,075 on one
  row, mean 6,757; 299 rows hold more than 256. That is
  why `fao-major-fishing-areas-subdivided.parquet` exists: 29,950 parts, at most
  305 vertices each, mean 89.4.
- **Antimeridian.** FAO already splits at 180 degrees: 772 polygon parts and
  0 of them span more than 180 degrees of longitude. The major areas whose
  extent touches both -180 and 180 are
  `18`, `61`, `71`, `81`, `88`. Longitudes are -180 to 180 throughout.
- **Validity.** 0 rows fail `ST_IsValid` after the build runs `ST_MakeValid`.
- **Coastline.** This layer is erased at an intermediate-resolution coastline. A position
  very close to shore can fall outside every polygon. FAO publishes
  `fifao:FAO_AREAS_NOCOASTLINE` for readers who prefer to apply their own coastline.

## Fixing the data

FAO maintains the areas with the Coordinating Working Party on Fishery Statistics. The
handbook sets three conditions for a boundary change: "a) no country should object the
proposed change; b) no RFB should object the change" and "c) countries involved in the
proposed change should be able to provide to FAO revision of historical capture statistics
according to any new boundary". Raise a correction with FAO through the
[GeoNetwork record](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28), not against this mirror.

## Further reading

- [FAO GeoNetwork record for the layer](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28) (abstract, license, revision history)
- [FAO feature catalogue for the layer](https://www.fao.org/fishery/geonetwork/srv/eng/csw?service=CSW&request=GetRecordById&version=2.0.2&outputSchema=http://www.isotc211.org/2005/gfc&elementSetName=full&id=ac02a460-da52-11dc-9d70-0017f293bd28_dsd) (the column definitions this
  collection quotes)
- [CWP Handbook: main water areas](https://www.fao.org/cwp-on-fishery-statistics/handbook/general-concepts/main-water-areas) (the area list and the level hierarchy)
- [FAO Fisheries GeoServer WFS](https://www.fao.org/fishery/geoserver/wfs) (the live service this mirror reads)
- [ICES statistical areas and rectangles](../ices-statistical-areas/README.md) in this catalog (a much finer grid
  inside Area 27)
- This catalog's [fishing-zones dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/fishing-zones.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`fao-major-fishing-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet) | 15.4 MB |
| PMTiles | [`fao-major-fishing-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.pmtiles) | 16.7 MB |
| GeoParquet | [`fao-major-fishing-areas-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas-subdivided.parquet) | 14.3 MB |

Row count: 370 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Ocean (default) | Fill by FAO's `OCEAN` column: dark teal Atlantic, mid teal Pacific, light teal Indian, pale teal Arctic. The five levels nest, so a major area, its subarea and its division stack on the same water; the finer level draws on top. |
| Statistical level | Fill by FAO's `F_LEVEL` column, darkest for a major area and palest for a sub-unit. It shows how far FAO has subdivided each ocean: Area 27 and Area 21 reach sub-unit level, the Pacific areas mostly stop at the major level. |
| Endorsed or draft | Teal where FAO's `F_STATUS` is `endorsed` (endorsed by the Coordinating Working Party on Fishery Statistics), amber where it is `draft`. The draft polygons are boundaries FAO publishes but CWP has not endorsed, so do not report statistics against them. |
| Sub-ocean group | Fill by a derived label that pairs FAO's undefined `SUBOCEAN` integer with the major-area codes that carry it, for example 'Atlantic 2 (areas 21, 27)'. FAO documents the column only as 'Subocean', so the label is this catalog's reading of the data, not FAO's definition. |
| Plain overlay | One teal fill at low opacity with a thin outline, for use as a reference overlay under another layer. A constant colour carries no legend in the data browser. |

## Source and license

Producer: [FAO Fisheries and Aquaculture Division](https://www.fao.org/fishery/en/area).
Original source: [FAO Major Fishing Areas for Statistical Purposes (FAO_AREAS_ERASE)](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28).
Original files:

- [FAO_AREAS_ERASE shapefile (WFS), the download this collection is built from](https://www.fao.org/fishery/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=fifao:FAO_AREAS_ERASE&outputFormat=SHAPE-ZIP)
- [FAO_AREAS_NOCOASTLINE GeoJSON (WFS)](https://www.fao.org/fishery/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=fifao:FAO_AREAS_NOCOASTLINE&outputFormat=application/json)
- [FAO Fisheries GeoServer WFS](https://www.fao.org/fishery/geoserver/wfs)
- [FAO GeoNetwork record (edition 2026.1.0, licence, abstract, revision history)](https://www.fao.org/fishery/geonetwork/srv/api/records/ac02a460-da52-11dc-9d70-0017f293bd28)
- [FAO feature catalogue for the layer (the column definitions this collection quotes)](https://www.fao.org/fishery/geonetwork/srv/eng/csw?service=CSW&request=GetRecordById&version=2.0.2&outputSchema=http://www.isotc211.org/2005/gfc&elementSetName=full&id=ac02a460-da52-11dc-9d70-0017f293bd28_dsd)
- [CWP Handbook: main water areas (the 19 marine areas and the level hierarchy)](https://www.fao.org/cwp-on-fishery-statistics/handbook/general-concepts/main-water-areas)
- [FAO Statistical Database Terms of Use (also in force alongside CC BY 4.0)](https://www.fao.org/contact-us/terms/db-terms-of-use/en/)

Mirrored release: **2026.1.0 (published 2008-02-15, last revised 2026-02-02)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode). VERIFIED 2026-12-03 from the record's ISO 19139 XML. The record's own words: "Creative Commons Attribution 4.0 International"; "This work is made available under the Creative Commons Attribution-4.0 International license (CC BY 4.0; https://creativecommons.org/licenses/by/4.0/legalcode.en). By using this database, you agree to be bound by the terms of this license and the FAO Statistical Database Terms of Use (https://www.fao.org/contact-us/terms/db-terms-of-use/en/)". The record also carries a mandatory citation (see `citation`) and FAO's boundary disclaimer. Built 2026-12-03 from 370 features: MAJOR 19, SUBAREA 89 (15 draft), DIVISION 165 (2 draft), SUBDIVISION 91, SUBUNIT 6 - all confirmed against the data.

Attribution: *(c) FAO*

Cite as: *FAO. 2024. FAO Major Fishing Areas for Statistical Purposes. In: FAO Fisheries and Aquaculture Division [online]. Accessed on <DD Month YYYY>. https://www.fao.org/fishery/geonetwork?uuid=ac02a460-da52-11dc-9d70-0017f293bd28 License: CC-BY 4.0*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names, the .dbf read as ISO-8859-1 and converted to UTF-8, the coordinates flipped to (longitude, latitude) because the shapefile's .prj declares latitude as the first axis, and ST_MakeValid on every polygon. No row is dropped and no attribute value is changed. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
