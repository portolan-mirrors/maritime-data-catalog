# NOAA submarine cables (US waters)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work, public domain (17 U.S.C. 105)](https://www.marinecadastre.gov/about/disclaimer.html).

Charted submarine cable corridors in US waters from the [NOAA Office for Coastal Management](https://marinecadastre.gov/)'s [Submarine Cables](https://www.fisheries.noaa.gov/inport/item/66190) product: 2,816 polygons compiled from NOAA Electronic Navigational Charts, FCC filings, Notices to Mariners, the North American Submarine Cable Association (NASCA), USACE and BOEM records, covering data through 2024-09-30. Each polygon is the charted corridor around a cable, not a line following its exact route; most rows carry no owner, cable system or status text. The data flags a US-waters vessel position near a charted cable corridor and is a commercial-safe, public-domain US alternative to the globally broader but non-commercial [TeleGeography](https://www.submarinecablemap.com/) cable map. See [AGENTS.md](AGENTS.md) for the join recipe and for a correction to this product's documented geometry type.

## Correction to this product's documented geometry type

docs/research/cables.md and this catalog's registry describe the NOAA/MarineCadastre submarine cables
product as line geometry. The file actually downloaded from `https://marinecadastre.gov/downloads/data/mc/SubmarineCable.zip` is a GeoPackage whose single layer,
`SubmarineCable`, is MultiPolygon, not LineString: 2,816 charted cable-corridor polygons, not cable
routes drawn as lines. This collection's registry entry (`tools/sources.d/cables.json`) has been corrected
to `"geometry": "polygon"`. Because the geometry is polygon, this collection's map styles use ordinary
`fill-color` `match` expressions, which the Portolan browser already derives a real legend from
(docs/research/styles-plan.md "Legend mechanics"); the companion point layer that a line-only cable
collection needs for a legend is not needed here.

## What a row is

One charted submarine cable corridor polygon, through data dated 2024-09-30 per the
[InPort record](https://www.fisheries.noaa.gov/inport/item/66190). The file keeps all 2,816 rows; 2,816 of them are valid
geometry after `ST_MakeValid` (all of them, in this release).

| `region` | Rows |
|---|---:|
| `East Coast` | 1,393 |
| `West Coast` | 443 |
| `Gulf of America` | 391 |
| `Great Lakes` | 371 |
| `Pacific Northwest` | 84 |
| `Pacific Islands` | 80 |
| `Caribbean` | 54 |

`region` is always populated; `short_name`, `cable_system` and `owner` are not: only 389
of 2,816 rows (13.8%) carry any of the three, meaning most rows are an
unnamed charted corridor. Where `owner` is given (368 rows, 118 distinct
values), the most frequent are `AT&T Corp` (54), `Department of Defense` (34), `Edge USA` (32), `GCI Communication Corp` (19), `<Null>` (10).

## Status

| `status` | Rows |
|---|---:|
| `In Service` | 307 |
| `Out of Service` | 48 |
| `Abandoned` | 46 |
| `Under Construction` | 4 |
| (not stated) | 2,411 |

NOAA's [InPort record](https://www.fisheries.noaa.gov/inport/item/66190) does not explain why most rows have no stated status; treat a null `status`
as "not reported", not as "inactive".

## Quirks

- "Gulf of America" is NOAA's current label (as downloaded) for the region long called the Gulf of
  Mexico; this collection keeps the producer's own text unchanged.
- The product's CRS is NAD83 (EPSG:4269); this collection reprojects to OGC:CRS84 with `ST_Transform(..., always_xy := true)` (the `always_xy` flag matters: duckdb-spatial's default axis handling for an EPSG-labeled geographic source CRS does not match this catalog's lon/lat coordinate order).
  The InPort record and docs/research/cables.md both describe the NAD83-to-WGS84 shift as negligible at this
  data's own accuracy; this build does not skip the transform regardless.
- One cable corridor (`short_name` `JUS`, region Pacific Islands) crosses the antimeridian: OBJECTID 549 (JUS, Pacific Islands). NOAA's
  own export already carries it as a MultiPolygon split at the seam (including several very thin sliver
  parts exactly at longitude ±180), so no extra splitting was applied here.
- Coverage is through 2024-09-30; incomplete near EEZ limits and the Pacific territories; recovered cables
  are excluded (per docs/research/cables.md, citing the InPort record).

## The subdivided companion

91 of 2,816 polygons exceed 1,000 vertices (the largest has
38,668). `noaa-submarine-cables-us-subdivided.parquet` splits every one of those with a
recursive quadrant split on the bounding box (the same approach PostGIS's `ST_Subdivide` uses), targeting
at most 256 vertices per part; the largest part actually written in this file has
992 vertices. Every attribute column is kept unchanged on every part, for
6,243 total rows. `objectid` is not unique in this file. The subdivided file is for a
point-in-polygon join over many AIS points, and the plain file is for anything that needs one row per cable
corridor.

## Fixing the data

NOAA's Office for Coastal Management maintains this product; corrections go through the contacts on the
[InPort record](https://www.fisheries.noaa.gov/inport/item/66190) or the [MarineCadastre hub page](https://hub.marinecadastre.gov/datasets/submarine-cables). Do not file data corrections against
this mirror.

## Further reading

- [NOAA InPort item 66190, Submarine Cables](https://www.fisheries.noaa.gov/inport/item/66190)
- [MarineCadastre.gov Submarine Cables hub page](https://hub.marinecadastre.gov/datasets/submarine-cables)
- This catalog's [cables research dossier](../../../docs/research/cables.md), section "NOAA / MarineCadastre
  Submarine Cables (US)"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`noaa-submarine-cables-us.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet) | 9.7 MB |
| PMTiles | [`noaa-submarine-cables-us.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.pmtiles) | 2.6 MB |
| GeoParquet | [`noaa-submarine-cables-us-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us-subdivided.parquet) | 9.9 MB |

Row count: 2,816 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Region (region) (default) | Rust-family fill by the source `region` column: East Coast, West Coast, Gulf of America (NOAA's current label for the Gulf of Mexico), Great Lakes, Pacific Northwest, Pacific Islands and Caribbean. Always populated. |
| Operational status (status) | Rust-family fill by `status`: in service, out of service, abandoned, under construction; pale tan where NOAA states no status, which is most rows. |
| Every charted cable corridor (monochrome) | Every polygon in one rust colour: a plain coverage layer for 'is there a charted submarine cable corridor here', with no classification. |

## Source and license

Producer: [NOAA Office for Coastal Management](https://marinecadastre.gov/).
Original source: [NOAA OCM Submarine Cables (MarineCadastre)](https://www.fisheries.noaa.gov/inport/item/66190).
Original files:

- [GeoPackage zip, 2,816 MultiPolygon features, NAD83/EPSG:4269 (8.0 MB; CORRECTED 2026-12-03 from 'Shapefile zip' -- the zip holds SubmarineCable.gpkg, not a .shp, and the layer is MultiPolygon, not line)](https://marinecadastre.gov/downloads/data/mc/SubmarineCable.zip)
- [ArcGIS FeatureServer](https://coast.noaa.gov/arcgis/rest/services/Hosted/SubmarineCables/FeatureServer)

Mirrored release: **data through 2024-09-30; file 2025-02-19**.

License: [US Government work, public domain (17 U.S.C. 105)](https://www.marinecadastre.gov/about/disclaimer.html). No formal license on the InPort record; hub states the information is public domain in the US. Data use constraint: 'For coastal and ocean planning.' Some inputs (NASCA) may carry third-party rights (UNVERIFIED).

Attribution: *NOAA Office for Coastal Management (OCM), Submarine Cables, MarineCadastre.gov*

Cite as: *NOAA Office for Coastal Management. Submarine Cables. InPort 66190.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
