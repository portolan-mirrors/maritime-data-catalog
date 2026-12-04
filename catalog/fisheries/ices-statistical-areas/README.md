# ICES statistical areas and rectangles

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [ICES Data Policy (not an SPDX licence)](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx).

The grid European fisheries data is reported in: [ICES](https://www.ices.dk/)'s [statistical areas](https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb), 66 of them, plus the 11,074 statistical rectangles mapped to them. ICES describes the areas as data that "delineates the divisions and subdivisions of FAO Major Fishing area 27", used "as bounding areas for calculation of fish statistics, e.g. catch per unit effort (CPUE) and stock estimates" ([GeoNetwork record](https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb)). [FAO's own layer](../fao-major-fishing-areas/README.md) carries Area 27 and its subdivisions, but every ICES stock assessment, logbook entry and catch return is keyed to an ICES division (`27.4.b`) or a statistical rectangle (`37F3`), and the rectangles are a 0.5-degree by 1-degree grid FAO does not publish at all. Unlike the FAO layer the ICES areas do not overlap, so a position matches exactly one area. Three GeoParquet files ship here: the areas, the areas subdivided into parts of at most 256 vertices for fast joins, and the rectangles. The [agent guide](AGENTS.md) carries the joins, including the one that links an ICES `area_full` straight to FAO's `fao_code`.

ICES states the terms twice, and this collection quotes both. The [GeoNetwork record](https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb) says only: "Data is available under the terms of the ICES Data Policy." The [ICES Data Policy page](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) states that "All public data are under the Creative Commons (CC BY 4.0) licence", and lists the exclusions from public access as commercial catch data, VMS and logbook data, some biodiversity data and the Vulnerable Marine Ecosystems portal. Statistical areas are none of those, so CC BY 4.0 is the reading this catalog takes. The [ICES Spatial Facility](https://gis.ices.dk/sf/index.html) adds the user obligations: "ICES Spatial datasets are freely available for download", "Data sources must be duly acknowledged", "Correct and appropriate data interpretation is solely the responsibility of data users" and "Data Users must not expressly or otherwise imply ICES substantiation of their work, results, conclusions and/or recommendations". The minimum citation it asks for is "ICES Spatial Facility, ICES, Copenhagen." **The open classification here is still provisional**: the registry entry records that the full policy document behind [doi:10.17895/ices.pub.8883](https://doi.org/10.17895/ices.pub.8883) could not be retrieved, and that accessions@ices.dk has not yet confirmed redistribution in writing.

Release: the GeoNetwork record gives edition 20051103 and a publication date of
2005-11-03. The files themselves are newer and carry their vintage in their names:
`ICES_Areas_20160601_cut_dense_3857.shp` for the areas and `StatRec_map_Areas_Full_20170124.shp` for the rectangles. Both zips were last
modified on the server on 2025-05-05.

## What a row is

**Areas file.** One ICES statistical area, at the finest level ICES draws in that place.
ICES ships no parent rows, so the 66 polygons tile Area 27 once and do not overlap:
a probe at 3.5 E, 54.5 N returns `27.4.b` (DIVISION). This is the opposite of the FAO layer, where the
same point matches one row per level.

| `area_level` | Rows |
|---|---:|
| `DIVISION` | 21 |
| `SUBDIVISION` | 41 |
| `UNIT` | 4 |

By subarea, which is the grouping most ICES advice uses:

| `subarea` | Areas | Area (km2) | `area_full` codes |
|---|---:|---:|---|
| 1 | 2 | 1,625,372 | 27.1.a, 27.1.b |
| 2 | 4 | 2,556,143 | 27.2.a.1, 27.2.a.2, 27.2.b.1, 27.2.b.2 |
| 3 | 14 | 447,474 | 27.3.a.20, 27.3.a.21, 27.3.b.23, 27.3.c.22, 27.3.d.24, 27.3.d.25, 27.3.d.26, 27.3.d.27, 27.3.d.28.1, 27.3.d.28.2, 27.3.d.29, 27.3.d.30, 27.3.d.31, 27.3.d.32 |
| 4 | 3 | 611,927 | 27.4.a, 27.4.b, 27.4.c |
| 5 | 5 | 570,648 | 27.5.a.1, 27.5.a.2, 27.5.b.1.a, 27.5.b.1.b, 27.5.b.2 |
| 6 | 3 | 458,509 | 27.6.a, 27.6.b.1, 27.6.b.2 |
| 7 | 13 | 701,201 | 27.7.a, 27.7.b, 27.7.c.1, 27.7.c.2, 27.7.d, 27.7.e, 27.7.f, 27.7.g, 27.7.h, 27.7.j.1, 27.7.j.2, 27.7.k.1, 27.7.k.2 |
| 8 | 7 | 675,745 | 27.8.a, 27.8.b, 27.8.c, 27.8.d.1, 27.8.d.2, 27.8.e.1, 27.8.e.2 |
| 9 | 3 | 635,492 | 27.9.a, 27.9.b.1, 27.9.b.2 |
| 10 | 3 | 2,643,011 | 27.10.a.1, 27.10.a.2, 27.10.b |
| 12 | 6 | 2,148,126 | 27.12.a.1, 27.12.a.2, 27.12.a.3, 27.12.a.4, 27.12.b, 27.12.c |
| 14 | 3 | 1,326,555 | 27.14.a, 27.14.b.1, 27.14.b.2 |

Largest: `27.1.b` (1,547,338 km2), `27.2.a.2` (1,170,961 km2), `27.2.b.2` (1,067,530 km2). Smallest: `27.3.b.23` (2,281 km2), `27.7.j.1` (2,946 km2), `27.12.a.2` (5,015 km2). Total 14,400,204 square kilometres, as ICES's own
`Area_km2` column reports it.

**Rectangles file.** One ICES statistical rectangle: 11,074 cells, every one of them
0.5 degrees of latitude by 1 degree of longitude (11,074 of 11,074 match
that shape exactly), covering -44 to 69 degrees
longitude and 36 to 85 degrees latitude. ICES
states the coding system: "Latitudinal rows, with intervals of 30', are numbered (two-digits)
from 01 at the southern boundary (latitude 36°00'N) and increasing northwards to 99" and
"Longitudinal columns, with intervals of 1°, are coded according to an alphanumeric system,
beginning with A0 at the western boundary (longitude 44°00'W)", with the letter I omitted and
the northern coordinate stated first ([ICES statistical rectangles](https://www.ices.dk/data/maps/Pages/ICES-statistical-rectangles.aspx)). So
rectangle `37F3` runs 54.0 to 54.5 degrees north and 3.0 to
4.0 degrees east, and ICES maps it to area `4.b`. The probe point above falls in
`37F3` (area 4.b).

## Quirks

- **4,818 rectangles map to no ICES area.** The grid is a plain
  lat/lon lattice, so it covers land, the Mediterranean and water outside Area 27. On those
  rows `area_27`, `area_full`, `areas_list` and `overlap_pct_list` are all null. Examples:
  `01A0`, `01A1`, `01E5`, `01E6`. Filtering on
  `area_27 IS NOT NULL` restricts the result to rectangles that report into an ICES area.
- **377 rectangles straddle more than one area** (up to
  3). `areas_list` holds every area the rectangle touches and
  `overlap_pct_list` the matching percentages in the same order. `area_27` is the single
  largest share, and `max_overlap_pct` says how large. For `01B6`: areas `10.a.1, 10.a.2` with
  percentages `84.56260356, 15.43739644`, so `area_27` is `10.a.1`. A rectangle is therefore a lossy key for
  an area, which is a real source of error when catch data reported by rectangle is rolled up
  by area.
- **The areas shapefile is in Web Mercator.** ICES ships `ICES_Areas_20160601_cut_dense_3857.shp` in EPSG:3857,
  despite the GeoNetwork record stating EPSG:4326. This build reprojects it to CRS84. The
  rectangles shapefile really is EPSG:4326.
- **The record's bounding box says 90 degrees north.** The data reaches
  89.00 degrees for the areas and 85 degrees for the
  rectangles, and the ICES rectangle page states the system stops at 85°30'N. Use the
  computed extent in [collection.json](collection.json), not the record's.
- **Validity.** 0 of the 66 area polygons fail `ST_IsValid` after this
  build runs `ST_MakeValid`; 13 of them failed before it. 0 pairs of areas
  overlap by more than a rounding error.
- **No antimeridian problem.** 287 polygon parts, 0 of which span
  more than 180 degrees of longitude. Longitudes run
  -44 to 68 degrees, well inside -180 to 180.
- **No country column.** ICES areas are statistical, not jurisdictional, so there is no
  sovereign and no `iso3`. For "whose water is this", join to the maritime-zones group.
- **ArcGIS artefacts.** `objectid`, `objectid_1` and `rect_id` are ArcGIS row numbers that
  ICES left in the export. They are stable within this release only. Key on `area_full` or
  `ices_name`.
- **Large polygons.** 1,459,049 vertices across the 66 areas, up to
  184,295 on one row, mean 22,107. That is why
  `ices-statistical-areas-subdivided.parquet` exists: 16,744 parts, at most 256 vertices
  each, mean 93.3. The rectangles need no such file, with
  five vertices each.
- **ICES endorsement is not implied.** The Spatial Facility terms require
  that "Data Users must not expressly or otherwise imply ICES substantiation of their work,
  results, conclusions and/or recommendations". ICES does not endorse this mirror.

## Relationship to the FAO layer

All 66 ICES `area_full` codes also occur as a `fao_code` in [fao-major-fishing-areas](../fao-major-fishing-areas/README.md), so the two collections join on that one column. `area_full` is FAO's code spelling (`27.3.d.28.1`) and `area_27` is the same code
with the leading `27.` removed, which is the spelling ICES uses in its own advice. Keep both:
fisheries data in the wild uses either.

What ICES adds over FAO inside Area 27 is the rectangle grid, which FAO does not publish,
and a non-overlapping partition at the finest level, which saves the caller from picking a
level. What FAO adds is the parent rows and the rest of the world.

## Fixing the data

ICES maintains the layers through the ICES Spatial Facility and asks users to "inform ICES of
any suspected problems in the data" at accessions@ices.dk. The live service is the
[ICES Areas MapServer](https://gis.ices.dk/gis/rest/services/ICES_reference_layers/ICES_Areas/MapServer). Raise corrections with ICES, not against this mirror.
EMODnet Human Activities also serves the same areas as the layer `emodnet:icesareas` on its
[WFS](https://ows.emodnet-humanactivities.eu/wfs) under CC BY 4.0, which is the fallback source if the ICES terms turn out to
restrict mirroring.

## Further reading

- [ICES GeoNetwork record for the statistical areas](https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb) (abstract, purpose, terms)
- [ICES Data Policy](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) (the CC BY 4.0 statement and its exclusions)
- [ICES Spatial Facility](https://gis.ices.dk/sf/index.html) (availability, user obligations, minimum citation)
- [ICES statistical rectangles](https://www.ices.dk/data/maps/Pages/ICES-statistical-rectangles.aspx) (the rectangle coding system this collection
  quotes, including the missing A4 to A9 columns and the sub-rectangle fifth character)
- [FAO major fishing areas](../fao-major-fishing-areas/README.md) in this catalog (Area 27 and the rest of the world)
- This catalog's [fishing-zones dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/fishing-zones.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`ices-statistical-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet) | 19.7 MB |
| PMTiles | [`ices-statistical-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.pmtiles) | 7.5 MB |
| GeoParquet | [`ices-statistical-areas-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas-subdivided.parquet) | 20.6 MB |
| GeoParquet | [`ices-statistical-rectangles.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-rectangles.parquet) | 0.3 MB |

Row count: 66 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Area level (default) | Fill by the level each ICES area sits at, read from which code components it fills: dark teal for a division (`27.4.a`), mid teal for a subdivision (`27.3.d.24`), pale teal for a unit (`27.3.d.28.1`). ICES publishes only the finest unit in each place, so the polygons do not overlap and every row is a leaf. |
| ICES subarea | Fill by `subarea`, the first code component after 27, which is the level most ICES advice is organised by: 1 and 2 Barents Sea and Norwegian Sea, 3 Skagerrak to Baltic, 4 North Sea, 5 Iceland and Faroes, 6 west of Scotland, 7 Celtic Seas and Channel, 8 Bay of Biscay, 9 Iberian waters, 10 Azores, 12 and 14 the north-west Atlantic and East Greenland. Dark to pale teal in code order. |
| Area size | Stepped fill on ICES's own `Area_km2` column: under 25,000 square kilometres, then 25,000 to 100,000, 100,000 to 300,000, 300,000 to 800,000, 800,000 to 1,200,000 and above. It separates the small managed Baltic and North Sea units from the ocean-scale offshore divisions, which matters because a join to a big division says much less about a vessel than a join to a small one. |
| Plain overlay | One teal fill at low opacity with a thin outline, for use as a reference overlay under another layer. A constant colour carries no legend in the data browser. |
| Statistical rectangles | The 0.5 by 1 degree statistical rectangles, the grid European logbooks and catch returns use, filled by the ICES subarea each rectangle mostly falls in and grey where the rectangle meets no ICES area at all. This style reads the companion `ices-statistical-rectangles.pmtiles`, not the areas tiles. |

## Source and license

Producer: [International Council for the Exploration of the Sea (ICES)](https://www.ices.dk/).
Original source: [ICES Statistical Areas (and statistical rectangles mapped to them)](https://gis.ices.dk/geonetwork/srv/api/records/c784a0a3-752f-4b50-b02f-f225f6c815eb).
Original files:

- [ICES_areas.zip (14,890,688 bytes; verified live 2026-12-03)](https://gis.ices.dk/shapefiles/ICES_areas.zip)
- [ICES_StatRec_mapto_ICES_Areas.zip (582,956 bytes; verified live 2026-12-03)](https://gis.ices.dk/shapefiles/ICES_StatRec_mapto_ICES_Areas.zip)
- [ICES Areas MapServer (the live service behind the shapefiles)](https://gis.ices.dk/gis/rest/services/ICES_reference_layers/ICES_Areas/MapServer)
- [ICES statistical rectangles: the rectangle coding system this collection quotes](https://www.ices.dk/data/maps/Pages/ICES-statistical-rectangles.aspx)
- [ICES Data Policy (the CC BY 4.0 statement and its exclusions)](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx)
- [ICES Spatial Facility: availability, user obligations and minimum citation](https://gis.ices.dk/sf/index.html)
- [EMODnet Human Activities WFS, layer emodnet:icesareas (CC BY 4.0 fallback)](https://ows.emodnet-humanactivities.eu/wfs)

Mirrored release: **record edition 20051103; files ICES_Areas_20160601_cut_dense_3857 and StatRec_map_Areas_Full_20170124, both zips Last-Modified 2025-05-05**.

License: [ICES Data Policy (not an SPDX licence)](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx). The GeoNetwork record states only, verbatim: "Data is available under the terms of the ICES Data Policy." That is not an SPDX licence, so `license` stays `other`. The policy itself is now partly read (2026-12-03): the [ICES Data Policy page](https://www.ices.dk/data/guidelines-and-policy/Pages/ICES-data-policy.aspx) states "All public data are under the Creative Commons (CC BY 4.0) licence" and lists the exclusions from public access as RDBES/RDB/InterCatch commercial catch data, VMS and logbook data, some NGO-sourced biodiversity data, and the Vulnerable Marine Ecosystems portal. Statistical areas are in none of those categories, so CC BY 4.0 is the reading taken here, and no clause restricting redistribution of data was found. Note that the policy page must be fetched from the `www` host; the bare `ices.dk` host returns the ICES homepage. The [ICES Spatial Facility terms](https://gis.ices.dk/sf/index.html) add the user obligations, verbatim: "ICES Spatial datasets are freely available for download"; "Data sources must be duly acknowledged"; "Correct and appropriate data interpretation is solely the responsibility of data users"; "Data Users must not expressly or otherwise imply ICES substantiation of their work, results, conclusions and/or recommendations"; minimum citation "ICES Spatial Facility, ICES, Copenhagen." STILL PROVISIONAL: the full policy document behind [doi:10.17895/ices.pub.8883](https://doi.org/10.17895/ices.pub.8883) could not be retrieved (the figshare landing page returns HTTP 403), so the clause-by-clause text is unread. CONFIRM with accessions@ices.dk before upload. Fallback if the answer restricts mirroring: EMODnet serves `emodnet:icesareas` under CC BY 4.0 on its Human Activities WFS; build from there and keep the ICES record as the citation.

Attribution: *ICES Spatial Facility, ICES, Copenhagen.*

Cite as: *ICES. ICES Statistical Areas (edition 20051103). ICES Spatial Facility, ICES, Copenhagen. Retrieved <DD Month YYYY> from https://gis.ices.dk/shapefiles/ICES_areas.zip*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names, reprojection of the areas from EPSG:3857 to OGC:CRS84, and ST_MakeValid on every polygon. No row is dropped and no attribute value is changed. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
