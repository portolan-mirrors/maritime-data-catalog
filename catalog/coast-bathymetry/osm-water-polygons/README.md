# OpenStreetMap water polygons (oceans and seas)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Share-alike: attribution is required, and a database derived from this one must be released under the same terms.

## Licence and attribution, first

This is OpenStreetMap data, and the Open Database License is a **share-alike** licence:
you may copy, distribute and adapt it, you must credit OpenStreetMap, and if you
distribute a database derived from it you must release that derived database under the
ODbL as well. OSM's own wording ([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)):

> “OpenStreetMap® is open data, licensed under the Open Data Commons Open Database License (ODbL) by the OpenStreetMap Foundation (OSMF).”

and the producer of these polygons repeats it on the dataset page:

> “Data is copyright OpenStreetMap contributors and available under the ODbL.”

Credit **© OpenStreetMap contributors**. OSM's own attribution guidance: credit “© OpenStreetMap contributors”, and make clear that the data is available under the Open Database License. The
[processed-polygon host](https://osmdata.openstreetmap.de/info/license.html) asks for nothing further:

> “If you are using this data we'd be happy if you mention this site or link to it. But you are not required to do so.”

This catalog credits it anyway, in `providers` and in the citation below, because the
assembly, the repairs and the chunking are its work rather than OSM's.

## What a row is

One piece of sea, inside one 1-degree cell. 53,328 rows, all 53,328 with
geometry, all 53,328 tiled, from 53,328 features in the source
shapefile — nothing dropped. There is **no name, no sea, no country** on a row: the
source has exactly two columns, `x` and `y`, and everything else here is derived and
labelled as such. If you want named sea areas, use
[maritime-zones/marineregions-iho-sea-areas](../../maritime-zones/marineregions-iho-sea-areas/README.md)
or [maritime-zones/natural-earth-marine-polys](../../maritime-zones/natural-earth-marine-polys/README.md);
if you want legal zones, use the [EEZ](../../maritime-zones/marineregions-eez/README.md)
and its siblings. This collection answers one question — water or not — and answers it at
full OSM resolution.

The producer describes the derivation as:

> “The data has been derived from OpenStreetMap ways tagged with natural=coastline. Ways are assembled into polygons and then split. Some errors in the OSM data are repaired in the process.”

and the dataset as "Polygons for oceans and seas", in the variant this catalog mirrors (WGS84, large polygons are split).

## Coverage

362,365,491 km² of water in total, in 45,511 distinct 1-degree cells, at
most 28 rows in one cell. Bounding box
-180.000, -78.739 to 180.000, 90.000: the data reaches the
north pole and stops at -78.74° south, where the Antarctic ice sheet takes over
(the producer publishes that separately as the
[Antarctic icesheet](https://osmdata.openstreetmap.de/data/icesheet-polygons.html) datasets, which this
collection does not include).

| Area band | Rows | km² |
|---|---:|---:|
| under 1 km2 | 4,795 | 568 |
| 1 to 99 km2 | 2,765 | 64,080 |
| 100 to 9 999 km2 | 27,223 | 147,922,456 |
| 10 000 to 999 999 km2 | 18,545 | 214,378,387 |

Vertices, which is why the companion file exists:

| Vertices per row | Rows |
|---|---:|
| under 100 | 43,742 |
| 100 to 999 | 3,899 |
| 1 000 to 9 999 | 4,184 |
| 10 000 and over | 1,503 |

The heaviest pieces:

| `polygon_id` | `chunk_x` | `chunk_y` | km² | Vertices |
|---:|---:|---:|---:|---:|
| 49249 | 155 | -1 | 12,333 | 5 |
| 49250 | 155 | 0 | 12,333 | 5 |
| 49402 | 156 | -1 | 12,333 | 5 |
| 49403 | 156 | 0 | 12,333 | 5 |
| 49554 | 157 | -1 | 12,333 | 5 |
| 49555 | 157 | 0 | 12,333 | 5 |
| 49704 | 158 | -1 | 12,333 | 5 |
| 49705 | 158 | 0 | 12,333 | 5 |
| 49858 | 159 | -1 | 12,333 | 5 |
| 49859 | 159 | 0 | 12,333 | 5 |

## Quirks

- **Neighbouring pieces overlap.** The producer: "Where polygons have been split they overlap slightly to help avoiding rendering artefacts at the seams." Measured
  here, a piece reaches a median 2.4″ and at most 206.3″ past its
  own cell — about 0.074 km at the equator. Of
  200 points tested exactly on a cell's eastern edge, 200 fall
  in more than one row (up to 3). A point-in-polygon join therefore
  returns duplicates near cell edges: `SELECT DISTINCT` your vessel key, or `GROUP BY` it,
  as the [agent guide](AGENTS.md) recipes do.
- **Sea only, not water in general.** "This dataset only contains bodies of water bordered by ways tagged natural=coastline, it does not contain lakes, reservoirs, etc. tagged with natural=water etc." A vessel on the
  Great Lakes, the Caspian or a European canal is in *none* of these polygons, and a
  naive "not in water, therefore on land" flag will call it a lorry. Use
  `coast-bathymetry/gebco-2025-grid` depth or an OSM `natural=water` extract if inland
  navigation matters to you.
- **The coastline can be broken upstream, and then nothing updates.** The producer:
  "The coastline in OpenStreetMap is often broken. The update process will try to repair it, but this does not always work. If the OSM data can't be repaired automatically, the data here will not be updated." So a release can be older than its timestamp suggests in
  the places where OSM's coastline is currently unclosed. Errors are visible in the
  [Geofabrik OSM Inspector coastline view](https://tools.geofabrik.de/osmi/?view=coastline).
- **Mean high water, mapped by volunteers.** OSM's rule is
  "Those ways need to connect end-to-end to form an unbroken line around every island and every continent. And the land always has to be on the left side, the water on the right side of those ways." The line is the coast at mean high water where
  mappers follow the convention, and the convention is not always followed; tidal flats,
  harbour works and reclaimed land are the usual disagreements. Positional accuracy is
  not stated by anyone and varies by hundreds of metres between regions.
- **There is no stable identifier.** `polygon_id` is this catalog's row number. See its
  column description.
- **No row is a sea.** `area_km2` tops out at 12,333 km² because a row is
  capped by its 1-degree cell.
- **Not for navigation.** Nothing in OSM is surveyed to a hydrographic standard. For
  navigation use an official ENC.

## Fixing the data

Both layers of this are fixable upstream, and neither is fixable here:

- a wrong coastline is an OSM edit. Find the error in the
  [OSM Inspector coastline view](https://tools.geofabrik.de/osmi/?view=coastline), then fix the `natural=coastline`
  ways in an OSM editor; the next regeneration picks it up.
- a problem with the assembly, the chunking or the download is for the producer:
  [osmdata.openstreetmap.de contact](https://osmdata.openstreetmap.de/info/contact.html), and OSMCoastline
  itself is at [osmcode/osmcoastline](https://github.com/osmcode/osmcoastline).

## Further reading

- [Water polygons dataset page](https://osmdata.openstreetmap.de/data/water-polygons.html) — the producer's own description and downloads
- [Coastline processing](https://osmdata.openstreetmap.de/processing/coastline.html) — how the rings are assembled and repaired
- [OSMCoastline](https://osmcode.org/osmcoastline/) — the program that does it
- [`natural=coastline` in the OSM wiki](https://wiki.openstreetmap.org/wiki/Tag:natural=coastline) — the tag and its left/right rule
- [OSM Inspector, coastline view](https://tools.geofabrik.de/osmi/?view=coastline) — current errors, and where to help
- [osmdata.openstreetmap.de licence](https://osmdata.openstreetmap.de/info/license.html) and [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/coast-bathymetry.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`osm-water-polygons.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet) | 660.5 MB |
| PMTiles | [`osm-water-polygons.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.pmtiles) | 64.3 MB |
| GeoParquet | [`osm-water-polygons-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet) | 825.5 MB |

Row count: 53,328 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Water mask (one colour) (default) | Every water polygon in one mid-cyan at 0.9 opacity: the sea as a single mask, which is what this collection is for. The map answers one question — is this position water? — so there is nothing to classify and **no legend renders**, by design. Pair it with a land-coloured basemap, or with the land side of the same rings in [osm-land-polygons](../osm-land-polygons/README.md). |
| Piece size (km², five bands) | Five deep-to-pale cyan bands on the derived `area_km2`, cut at the quintiles of this release so every legend class holds a fifth of the rows. Deep cyan is a sliver of water inside a 1-degree chunk, pale cyan a full open-ocean chunk; the pattern it draws is the coastline, because the small pieces are the ones the coast cuts up. The only legend-bearing style here. |
| Low-opacity overlay | The same mask at 0.3 opacity with a crisper outline, for drawing over vessel tracks, a bathymetry raster or another collection without hiding them. No legend, by design. |

## Source and license

Producer: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [osmdata.openstreetmap.de](https://osmdata.openstreetmap.de/).
Original source: [OpenStreetMap water polygons (split, EPSG:4326)](https://osmdata.openstreetmap.de/data/water-polygons.html).
Original files:

- [Water polygons, split, EPSG:4326 (~910 MB) — the file this collection mirrors](https://osmdata.openstreetmap.de/download/water-polygons-split-4326.zip)
- [Water polygons, split, EPSG:3857 (~935 MB)](https://osmdata.openstreetmap.de/download/water-polygons-split-3857.zip)
- [Simplified water polygons, EPSG:3857, for zoom 0-9 (~24 MB)](https://osmdata.openstreetmap.de/download/simplified-water-polygons-split-3857.zip)
- [Coastlines as linestrings, split, EPSG:4326 (the same rings as a line layer)](https://osmdata.openstreetmap.de/download/coastlines-split-4326.zip)

Mirrored release: **2026-12-03 (zip Last-Modified Thu, 03 Dec 2026 01:53:47 GMT; DBF_DATE_LAST_UPDATE 2026-12-03)**.

License: [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The dataset page states: “Data is copyright OpenStreetMap contributors and available under the ODbL.” The licence page adds: “As required by this license all files containing data directly based on the original OpenStreetMap data are available under the same license as the original OpenStreetMap data, the Open Database License (ODbL).” Share-alike: credit “© OpenStreetMap contributors”, and a derived database must be ODbL too. Resolved 2026-12-04: the host asks for no attribution of its own and places no restriction on redistribution — “If you are using this data we'd be happy if you mention this site or link to it. But you are not required to do so.”

Attribution: *© OpenStreetMap contributors*

Cite as: *OpenStreetMap contributors, water-polygons (osmdata.openstreetmap.de)*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
