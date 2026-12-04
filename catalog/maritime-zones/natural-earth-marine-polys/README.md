# Natural Earth marine polygons (1:10m)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Natural Earth Terms of Use (public domain)](https://www.naturalearthdata.com/about/terms-of-use/).

[Natural Earth](https://www.naturalearthdata.com/)'s named marine areas for small-scale maps: 306 polygons (oceans, seas, gulfs, bays, straits and more), from the public-domain [Natural Earth 1:10m physical vectors](https://www.naturalearthdata.com/downloads/10m-physical-vectors/) (`ne_10m_geography_marine_polys`, version 5.1.0). Each row carries the producer's own `name`, `featurecla` category and prominence `scalerank`, a Wikidata item where one exists, and the name in up to 25 languages. It supports a coarse label join answering which sea or ocean a point is in; it does not provide a legal or hydrographic boundary (see the quirks in [AGENTS.md](AGENTS.md)). A companion `*-subdivided` GeoParquet splits the 9 largest polygons for fast point-in-polygon joins.

Release: Natural Earth **5.1.0** 10m physical vectors.

## What a row is

One named marine area, as a polygon or multipolygon: an ocean, sea, gulf, bay, strait, sound, channel,
lagoon, fjord, river mouth, reef or inlet, by Natural Earth's own `featurecla`. The file keeps **all
306 rows**.

| `featurecla` | Rows |
|---|---:|
| `sea` | 71 |
| `gulf` | 61 |
| `bay` | 60 |
| `strait` | 36 |
| `sound` | 21 |
| `channel` | 16 |
| `generic` | 11 |
| `lagoon` | 9 |
| `fjord` | 8 |
| `ocean` | 7 |
| `river` | 3 |
| `reef` | 2 |
| `inlet` | 1 |

This collection does not load the companion `ne_10m_ocean.zip` (a single undifferentiated global ocean
polygon with no names) as rows: merging it would put a nameless "ocean" polygon under every named sea it
overlaps, which breaks a "what is this point in" join. It is carried only as a linked `source` asset in
[collection.json](collection.json) for a reader who wants a plain land/ocean mask instead of named areas.

## Naming columns

Several naming columns exist side by side and Natural Earth's [dataset page](https://www.naturalearthdata.com/downloads/10m-physical-vectors/) does not say how they
differ: `name` (null on 11 rows), `namealt` (an alternate name, populated on only
7 rows), `label` (the map-drawn text, null on 47 rows) and `name_fr` (a
French name column that predates the `name_xx` language set, populated on 295 rows).
11 row(s) have none of `name`, `label` or `namealt` populated. Prefer `name`, falling
back to `label` then `namealt`, and treat a row with none of the three as unnamed (likely a `generic`
feature carried for its geometry, not its name).

## scalerank and the label-visibility columns

`scalerank`, `min_label` and `max_label` are undocumented by Natural Earth on this layer's page. `scalerank`
holds 0, 1, 2, 3, 4, 5, 6, 7, 8, 9:

| `scalerank` | Rows |
|---|---:|
| 0 | 7 |
| 1 | 22 |
| 2 | 32 |
| 3 | 13 |
| 4 | 44 |
| 5 | 72 |
| 6 | 14 |
| 7 | 57 |
| 8 | 35 |
| 9 | 10 |

It behaves as a prominence order (oceans and the largest seas at rank 0-1), consistent with the same column
on Natural Earth's other layers, but the producer gives no written definition for this one. `min_label` and
`max_label` move with `scalerank` and read as a map-scale range for when the label should show;
`max_label` is 10.0 (the top of the range in this file) on 232 of 306 rows.

## Quirks

- **Antimeridian.** 8 features span the full -180 to 180 range: Ross Sea (sea); SOUTHERN OCEAN (ocean); South Pacific Ocean (ocean); Arctic Ocean (ocean); Chukchi Sea (sea); Gulf of Anadyr' (gulf); Bering Sea (sea); North Pacific Ocean (ocean). All but
  the circumpolar oceans (SOUTHERN OCEAN, Arctic Ocean) are already split into a MultiPolygon by Natural Earth at the seam, so no
  extra splitting was applied; the circumpolar rows are single rings that legitimately touch both edges of
  the CRS84 range because they encircle a pole, not because of an unsplit dateline crossing.
- **Coarse generalisation.** This is a 1:10m small-scale layer: boundaries between adjoining seas follow no
  hydrographic or legal standard and are not fit for a legal determination of which sea a position is in.
  The [maritime-zones](../README.md) collections provide a legal boundary where one is required.
- `wikidataid` is null on 35 of 306 rows.

## The subdivided companion

9 of 306 polygons exceed 1,000 vertices (the largest,
`The North Western Passages`, has 3,148). `natural-earth-marine-polys-subdivided.parquet` splits every
one of those with a recursive quadrant split on the bounding box (the same approach PostGIS's
`ST_Subdivide` uses), targeting at most 256 vertices per part; where a polygon's own
shape (a long, thin channel, for example) does not divide evenly across bounding-box quadrants, a part can
end up larger, and the largest part actually written in this file has 987 vertices,
still a large reduction from the 3,148-vertex original. Every attribute column is kept
unchanged on every part, for 509 total rows. `ne_id` is **not unique** in this file; group by
it to reassemble one feature. The subdivided file suits a point-in-polygon join over many points; the plain
file suits anything that needs one row per named sea.

## Fixing the data

Natural Earth takes corrections through its [issue tracker and forum](https://www.naturalearthdata.com/issues/)
and the [GitHub repository](https://github.com/nvkelso/natural-earth-vector). Fixes reach this catalog on
Natural Earth's next release. This mirror does not accept data corrections directly; they go to Natural
Earth through the channels above.

## Further reading

- [Natural Earth 10m physical vectors](https://www.naturalearthdata.com/downloads/10m-physical-vectors/) (downloads, version history)
- [Natural Earth terms of use](https://www.naturalearthdata.com/about/terms-of-use/) ("All versions of Natural Earth ... are in the public domain")
- This catalog's [coast-bathymetry research dossier](../../../docs/research/coast-bathymetry.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`natural-earth-marine-polys.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet) | 0.9 MB |
| PMTiles | [`natural-earth-marine-polys.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.pmtiles) | 4.8 MB |
| GeoParquet | [`natural-earth-marine-polys-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys-subdivided.parquet) | 0.9 MB |

Row count: 306 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Feature class (featurecla) (default) | Indigo-family fill by the source `featurecla` column: darkest for ocean, through sea, gulf, bay, strait, sound, channel, lagoon, fjord, generic, river, reef and inlet. Natural Earth does not define these words. |
| Prominence rank (scalerank) | Dark to pale indigo by Natural Earth's `scalerank`: darkest is rank 0-1 (the oceans and largest seas), palest is rank 9. Natural Earth does not define the rank; it behaves as a prominence order for small-scale maps. |
| Every named sea area (monochrome) | Every polygon in one indigo colour: a plain coverage layer for 'is this a named sea area', with no classification. |

## Source and license

Producer: [Natural Earth](https://www.naturalearthdata.com/).
Original source: [Natural Earth 10m marine and ocean polygons](https://www.naturalearthdata.com/downloads/10m-physical-vectors/).
Original files:

- [Marine polygons (named seas), 10m (~0.9 MB)](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_geography_marine_polys.zip)
- [Ocean polygon, 10m (~3.2 MB)](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_ocean.zip)

Mirrored release: **Natural Earth 10m physical, current release (exact version UNVERIFIED)**.

License: [Natural Earth Terms of Use (public domain)](https://www.naturalearthdata.com/about/terms-of-use/). Page states: "All versions of _Natural Earth_ raster + vector map data found on this website are in the public domain." Attribution not required.

Attribution: *Made with Natural Earth.*

Cite as: *Made with Natural Earth. Free vector and raster map data @ naturalearthdata.com.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
