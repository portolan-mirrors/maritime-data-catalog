# OpenStreetMap land polygons (continents and islands)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Share-alike: attribution is required, and a database derived from this one must be released under the same terms.

## Licence and attribution, first

This is [OpenStreetMap](https://www.openstreetmap.org/copyright) data, under the **Open Database License**, a
**share-alike** licence: it may be copied, distributed and adapted, OpenStreetMap must be
credited, and a database derived from it must be released under the ODbL as well. OSM's
own wording ([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)):

> “OpenStreetMap® is open data, licensed under the Open Data Commons Open Database License (ODbL) by the OpenStreetMap Foundation (OSMF).”

and the producer of these polygons repeats it on the dataset page:

> “Data is copyright OpenStreetMap contributors and available under the ODbL.”

Credit **© OpenStreetMap contributors**. OSM's own attribution guidance: credit “© OpenStreetMap contributors”, and make clear that the data is available under the Open Database License. The
[processed-polygon host](https://osmdata.openstreetmap.de/info/license.html) asks for nothing further:

> “If you are using this data we'd be happy if you mention this site or link to it. But you are not required to do so.”

This catalog credits it anyway, in `providers` and in the citation below, because the
assembly, the repairs and the chunking are its own work rather than OSM's.

## What a row is, and when to use this rather than the water file

One piece of land, inside one 1-degree cell. 877,326 rows, all 877,326
with geometry, all 877,326 tiled, from 877,326 features in the source
shapefile, nothing dropped. No name, no country, no ISO code: the source has two columns,
`x` and `y`, and everything else here is derived and labelled as such.

This collection is **tier 3 and deliberately lean**: it is the complement of
[osm-water-polygons](../osm-water-polygons/README.md), from the same rings and the same
release, so most readers need one of the two, not both.

| Question | Use |
|---|---|
| "is this vessel at sea?" | [osm-water-polygons](../osm-water-polygons/README.md), test for a match |
| "is this position on land?" (ports, berths, AIS noise, geocoding a bad fix) | this collection |
| "how far offshore is it?" | [nasa-dist2coast](../nasa-dist2coast/README.md), a raster, far cheaper than a distance to these polygons |
| "the coastline as a line" | `ST_Boundary` of either file; see the [agent guide](AGENTS.md) |
| "is it in a lake or a river?" | neither: inland water is out of scope here |

The producer describes the derivation as:

> “The data has been derived from OpenStreetMap ways tagged with natural=coastline. Ways are assembled into polygons and then split. Some errors in the OSM data are repaired in the process.”

and the dataset as "Polygons for all land areas in the world, ie. continents and islands", in the variant this catalog mirrors (WGS84, large polygons are split, “use for larger scales”).

## Coverage

149,011,751 km² of land in 26,207 distinct 1-degree cells, up to
17,434 rows in one cell. Bounding box
-180.000, -90.000 to 180.000, 83.665: it reaches the south
pole, and stops at 83.67° north, where the Greenland and Arctic ice sheets are
published as the producer's separate
[icesheet](https://osmdata.openstreetmap.de/data/icesheet-polygons.html) datasets, which this collection does
not include.

| Area band | Rows | km² |
|---|---:|---:|
| under 1 km2 | 827,776 | 21,031 |
| 1 to 99 km2 | 22,783 | 266,870 |
| 100 to 9 999 km2 | 20,442 | 76,257,775 |
| 10 000 to 999 999 km2 | 6,325 | 72,466,075 |

| Vertices per row | Rows |
|---|---:|
| under 100 | 804,096 |
| 100 to 999 | 62,946 |
| 1 000 to 9 999 | 9,302 |
| 10 000 and over | 982 |

The heaviest pieces:

| `polygon_id` | `chunk_x` | `chunk_y` | km² | Vertices |
|---:|---:|---:|---:|---:|
| 267045 | -67 | -1 | 12,333 | 5 |
| 267046 | -67 | 0 | 12,333 | 5 |
| 249006 | -71 | -1 | 12,333 | 5 |
| 249007 | -71 | 0 | 12,333 | 5 |
| 252882 | -70 | -1 | 12,333 | 5 |
| 252883 | -70 | 0 | 12,333 | 5 |
| 258031 | -69 | -1 | 12,333 | 5 |
| 258032 | -69 | 0 | 12,333 | 5 |
| 262016 | -68 | -1 | 12,333 | 5 |
| 262017 | -68 | 0 | 12,333 | 5 |

## Quirks

- **Neighbouring pieces overlap**, exactly as in the water file. The producer:
  "Where polygons have been split they overlap slightly to help avoiding rendering artefacts at the seams." Measured here, a piece reaches a median
  2.8″ and at most 206.3″ past its own cell, about
  0.088 km at the equator. Of 200 points tested on a cell's
  eastern edge, 200 fall in more than one row (up to 3).
  `SELECT DISTINCT` or `GROUP BY` the join key.
- **Most rows are tiny.** The median piece is 0.0014 km²: rocks, skerries
  and islets. Anything that counts rows rather than area is counting islets.
- **Inland water is cut out, lakes are not polygons here.** The data is the coastline
  only, so a large lake appears as a hole in a land piece where OSM maps its shore as
  coastline and as plain land where it does not. Do not read a hole as "water".
- **The ice sheets are missing**, which is why the northern limit is 83.67° and
  why Antarctica's coast is the ice edge rather than rock.
- **The coastline can be broken upstream.** "The coastline in OpenStreetMap is often broken. The update process will try to repair it, but this does not always work. If the OSM data can't be repaired automatically, the data here will not be updated."
- **There is no stable identifier.** `polygon_id` is this catalog's row number.
- **Not for navigation**, and not a survey product: OSM's coastline is volunteer-mapped,
  nominally at mean high water, with no stated positional accuracy.

## Fixing the data

A wrong coastline is an OSM edit: find it in the
[Geofabrik OSM Inspector coastline view](https://tools.geofabrik.de/osmi/?view=coastline) and fix the
`natural=coastline` ways upstream. Problems with the assembly or the download go to the
[producer](https://osmdata.openstreetmap.de/info/contact.html) or to
[osmcode/osmcoastline](https://github.com/osmcode/osmcoastline). Nothing is fixable in
this mirror.

## Further reading

- [Land polygons dataset page](https://osmdata.openstreetmap.de/data/land-polygons.html): the producer's own description and every variant
- [Water polygons](https://osmdata.openstreetmap.de/data/water-polygons.html): the other side of the same rings
- [Coastline processing](https://osmdata.openstreetmap.de/processing/coastline.html) and [OSMCoastline](https://osmcode.org/osmcoastline/)
- [`natural=coastline` in the OSM wiki](https://wiki.openstreetmap.org/wiki/Tag:natural=coastline)
- [osmdata.openstreetmap.de licence](https://osmdata.openstreetmap.de/info/license.html) and [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/coast-bathymetry.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`osm-land-polygons.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet) | 704.4 MB |
| PMTiles | [`osm-land-polygons.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.pmtiles) | 80.8 MB |
| GeoParquet | [`osm-land-polygons-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet) | 883.2 MB |

Row count: 877,326 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Land mask (one colour) (default) | Every land polygon in one pale cyan-grey at 0.9 opacity: the land as a single mask, the complement of [osm-water-polygons](../osm-water-polygons/README.md). One question, one answer, so there is nothing to classify and **no legend renders**, by design. |
| Piece size (km², five bands) | Five dark-to-pale bands on the derived `area_km2`, cut at the quintiles of this release so every legend class holds a fifth of the rows. It separates the hundreds of thousands of small islands and rocks from the full 1-degree chunks of continental interior, which is the shape of this file: most rows are tiny, most area is in a few. The only legend-bearing style here. |
| Low-opacity overlay | The same mask at 0.3 opacity with a crisper outline, for drawing under or over another collection without hiding it. No legend, by design. |

## Source and license

Producer: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [osmdata.openstreetmap.de](https://osmdata.openstreetmap.de/).
Original source: [OpenStreetMap land polygons (split, EPSG:4326)](https://osmdata.openstreetmap.de/data/land-polygons.html).
Original files:

- [Land polygons, split, EPSG:4326 (~932 MB) — the file this collection mirrors](https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip)
- [Land polygons, complete (unsplit), EPSG:4326 (~927 MB)](https://osmdata.openstreetmap.de/download/land-polygons-complete-4326.zip)

Mirrored release: **2026-12-03 (zip Last-Modified Thu, 03 Dec 2026 01:51:02 GMT; DBF_DATE_LAST_UPDATE 2026-12-03)**.

License: [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Resolved 2026-12-04 by reading the land-polygon page itself, which the dossier had only HEAD-checked: it carries the same sentence as the water page, “Data is copyright OpenStreetMap contributors and available under the ODbL.” Share-alike: credit “© OpenStreetMap contributors”, and a derived database must be ODbL too.

Attribution: *© OpenStreetMap contributors*

Cite as: *OpenStreetMap contributors, land-polygons (osmdata.openstreetmap.de)*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
