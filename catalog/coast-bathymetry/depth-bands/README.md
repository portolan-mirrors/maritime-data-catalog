# Depth bands: polygonized isobaths from GEBCO

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Inherited from the GEBCO grid terms (public domain per gebco.net; see the input's unresolved terms)](https://www.gebco.net/data-products/gridded-bathymetry-data).

148,477 polygonized isobath bands, built here from one input in this catalog, coast-bathymetry/gebco-2025-grid. The [GEBCO_2025](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid) 15 arc-second elevation grid is averaged to 1/120 degree (~900 m), reclassified into seven bands at 0, -10, -20, -50, -200, -1000 and -4000 m, generalized (small regions merged, slivers under 1 km2 dropped, boundaries simplified to a ~200 m tolerance) and polygonized into `band_code`, `band_min_m`, `band_max_m`, a derived `shoal` flag for water shallower than 20 m (4,623,207 km2 of it), and `area_km2`. A vessel position joins this table in one `ST_Intersects` instead of a windowed read of a 3 GB raster. **Band edges are a ~900 m, ~200 m-simplified generalization of GEBCO's own interpolated model, not a chart: never use this for navigation, draft clearance or any purpose touching safety at sea.** The [agent guide](AGENTS.md) has the join keys, the build pipeline and tested queries; the [design note](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) specifies why this collection exists.

## Inputs and licenses

This collection holds no data of its own; every row is derived from one collection in this
catalog:

| Input collection | Producer | License | Class |
|---|---|---|---|
| [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md) | GEBCO Bathymetric Compilation Group, Nippon Foundation-GEBCO Seabed 2030 Project | [GEBCO Grid terms of use (public domain)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` |

The single input is `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md)), and the builder fails if the computed class and
the registry entry disagree.

**GEBCO's own terms are not fully reconciled** (public domain on
[gebco.net](https://www.gebco.net/data-products/gridded-bathymetry-data) versus a
licence-with-attribution reading elsewhere; see
[`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md)). This collection carries the GEBCO citation either way:
GEBCO Compilation Group (2025) GEBCO 2025 Grid (doi:10.5285/37c52e96-24ea-67ce-e063-7086abc05f29)

Input version pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)): **GEBCO_2025 (release note dated 2025-08-06; CEDA archive files dated 2025-08-04)**. Built at `2026-12-04T22:32:27Z`
(`maritime:derived_at`). Rebuild whenever the input GEBCO grid is rebuilt; nothing here is
fetched from a producer directly.

## What a row is

One row per generalized isobath band part: a contiguous area of GEBCO's averaged grid falling
inside one of seven elevation bands, simplified and with slivers dropped. **Land and ice are not
polygonized at all** (every cell with elevation >= 0 m is excluded, the same way GEBCO's grid
marks an elevation sign, not a separate land layer): this collection answers depth questions
only, and a point with no match here is a position on land, or the query made an error.

| `band_code` | Rows | km² |
|---|---:|---:|
| `0_10` | 29,954 | 2,328,541 |
| `10_20` | 21,025 | 2,294,666 |
| `20_50` | 20,314 | 7,046,875 |
| `50_200` | 14,408 | 14,717,798 |
| `200_1000` | 7,604 | 15,746,249 |
| `1000_4000` | 37,608 | 127,257,843 |
| `deep` | 17,564 | 192,401,864 |

`shoal` is `true` for the `0_10` and `10_20` bands (`band_max_m > -20`): 50,979 of the 148,477 rows.

Geometry is polygon, OGC:CRS84, valid (`ST_MakeValid`), one part per row (multipolygons from the
raster step are exploded with `ST_Dump` before the area filter, so `area_km2` always describes
the one polygon in the row). No part crosses the antimeridian: the tiled build (see "How this
file was built") cuts the raster on 30 degree windows whose edges land exactly on
+/-180, +/-150, ... so no polygon spans the seam.

## Generalization limits

- **Resolution.** GEBCO's native grid is 15 arc-seconds (~450 m); this collection averages four
  cells into one at 1/120 degree (~900 m) before classifying, so a band boundary here is a
  neighbourhood average, not a sounding.
- **Simplification.** Boundaries are simplified to a ~200 m tolerance in EPSG:6933
  after validation, and any single polygon part under 1 km2 is dropped as a
  sliver (a gdal_sieve pass at 8 pixels, ~6.9 km2
  at the equator, already removed most speck noise in the raster before vectorizing).
  Band edges are therefore generalized to roughly a kilometre and must not be read as a
  precise isobath.
- **Never for navigation.** GEBCO's own disclaimer ([`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md)) says its grid must
  not be used for navigation or any purpose involving safety at sea; a generalized polygonization
  of that grid inherits the same limit and adds its own generalization on top. Use the official
  chart or notice to mariners for depth clearance, anchoring or passage planning.
- **GEBCO is a compilation, not survey truth.** Only a fraction of the sea floor has modern
  survey coverage; the rest of the input grid is interpolated or satellite-predicted (see
  [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md) for the caveat in full). This collection cannot tell a measured band
  from a predicted one; neither does the input it is built from.

## The pipeline, exactly

1. `gdalwarp -r average` from the published GEBCO COG's 15 arc-second grid to 1/120 degree.
2. `gdal_calc.py` reclassifies the averaged elevation into a Byte raster: 0 for land/ice
   (elevation >= 0 m, carried as NoData and never polygonized), 1-7 for the seven bands at the
   edges above.
3. `gdal_sieve.py -st 8` merges any contiguous region under 8 pixels
   into its largest neighbour.
4. `gdal_polygonize.py` runs per 30 degree tile (72 tiles, "How this
   file was built" has the count that actually produced features), because a single global
   polygonize of seven fractal isobath classes at 900 m is unbounded in time and memory: the
   continental shelves, the mid-ocean ridge system and every trench are genuinely complex at
   this resolution. Every tile boundary lands exactly on a multiple of 30 degrees, so
   the antimeridian split AGENTS.md requires falls out of the tiling for free.
5. DuckDB unions every tile's vectors, maps the Byte class to `band_code` / `band_min_m` /
   `band_max_m`, runs `ST_MakeValid`, simplifies at ~200 m in EPSG:6933 and
   transforms back, explodes multi-parts with `ST_Dump`, drops parts under 1
   km2, computes `area_km2` in EPSG:6933, derives `shoal`, and writes GeoParquet 2.0 plus the
   `depth-bands-subdivided.parquet` companion (`ST_Subdivide` at 256 vertices/part).

From the raw tile polygonize output to the published table: 182,065 raw single-value
regions -> 182,064 valid single-polygon parts after `ST_MakeValid` and
`ST_Dump` (1 raw region(s) produced no valid polygon
part at all) -> 33,587 of those dropped as slivers under 1 km2,
leaving the 148,477 rows above.
0 rows fail `ST_IsValid` after the pipeline (0 expected; a nonzero count here is a
build bug, not an acceptable quirk).

Pixels behind the published bands, from the sieved classification raster, as a coarse
cross-check on the band-by-band row counts above (not an area measurement: the last column
multiplies every pixel by one fixed equatorial pixel size, 0.86 km2,
which overstates area for any band with real extent toward the poles, where a 1/120 degree
pixel is physically smaller - unlike `area_km2` in the published table, which is measured in
the equal-area EPSG:6933 and is the number to use):

| Class | `band_code` | Pixels (900 m grid) | Equatorial-pixel estimate, km² |
|---|---:|---:|---:|
| 1 | 0_10 | 4,214,995 | 3,627,279 |
| 2 | 10_20 | 4,584,284 | 3,945,076 |
| 3 | 20_50 | 14,110,650 | 12,143,138 |
| 4 | 50_200 | 30,987,928 | 26,667,140 |
| 5 | 200_1000 | 41,079,598 | 35,351,683 |
| 6 | 1000_4000 | 229,322,964 | 197,347,418 |
| 7 | deep | 291,487,182 | 250,843,796 |

## Quirks and unfit uses

- **Not for navigation, draft clearance or any safety-at-sea purpose.** Stated three times in
  this README on purpose.
- **Land and ice carry no row.** A query that finds nothing here for a position is either on
  land or made an error; it is never "no data available offshore".
- **The `deep` band's `band_min_m` is the averaged grid's own minimum (-10,916
  m), not a fixed constant.** It will shift slightly on a future GEBCO release; every other
  band's edges are the fixed design values above.
- **This is a convenience, never a replacement.** For an exact elevation at a point, sample
  [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md) directly; this collection answers "which band", not "how many metres".
- **Tile-seam artifacts are possible but rare.** The per-tile polygonize can, in principle,
  leave two polygons meeting exactly at a 30 degree seam without merging into one
  multipart feature (each tile is polygonized independently); this is the same accepted quirk
  `coast-bathymetry/osm-water-polygons` documents for its own 1 degree producer chunks, and the
  `depth-bands-subdivided.parquet` companion already expects a large real-world feature to be split into many
  rows, so a reader joining on `ST_Intersects` sees no difference.

## Fixing the data

Nothing here is fixable here. An error in a depth value is an error in GEBCO's own grid: see
[`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md) for where to report it. An error in the band thresholds, the
simplification or the tiling is a bug in `tools/collections/build_depth-bands.py` and belongs
in this catalog's [issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [The design note for the derived group](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md), section 2, which specifies this collection
- [AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md), the sole input, including its own navigation and compilation caveats
- This catalog's research dossier
  [docs/research/coast-bathymetry.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/coast-bathymetry.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`depth-bands.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.parquet) | 39.9 MB |
| PMTiles | [`depth-bands.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.pmtiles) | 205.9 MB |
| GeoParquet | [`depth-bands-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands-subdivided.parquet) | 35.0 MB |

Row count: 148,477 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Hypsometric depth bands (default) | Default. `match` on `band_code`, seven cyan steps from the palest 0-10 m band to the darkest `deep` (below 4000 m) - the classic depth map, but as legend-bearing polygons rather than a raster. The 200 m shelf break and every trench and ridge the 900 m grid resolves are visible as the boundary between bands. |
| Shoal water alert | `match` on the derived `shoal` flag (water shallower than 20 m) in warning amber over a dark slate wash for everything deeper. The grounding-and-anchoring read: one colour, on or off. |
| Continental shelf break | The `50_200` (continental shelf) and `200_1000` (slope) bands only, amber over dark slate; every other band is left out of this style entirely so the 200 m shelf edge traces every continental margin on its own, uncluttered by the open ocean or the shallows. |
| Polygon size | `step` on the derived `area_km2`, pale for the smallest generalized patches (a seamount, a bank) through to the darkest tone for the ocean-basin-scale `deep` parts - a provenance read on how fragmented each band is after simplification and the 1 km2 sliver drop. |
| Plain overlay | One slate colour for every band. Use it as a backdrop under a vessel track or a draft-feasibility join; it carries no legend, because the colour is constant. |

## Source and license

Producer: [Portolan maritime-data-catalog](https://github.com/portolan-mirrors/maritime-data-catalog).
Original source: [Polygonized isobath bands (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog).

Mirrored release: **rebuilt per GEBCO release; carries derived_at and gebco_version**.

License: [Inherited from the GEBCO grid terms (public domain per gebco.net; see the input's unresolved terms)](https://www.gebco.net/data-products/gridded-bathymetry-data). Single input, coast-bathymetry/gebco-2025-grid, whose own terms are not fully reconciled (public domain on gebco.net versus licence-with-attribution elsewhere). Resolve that question on the input before publishing this collection, and carry the GEBCO citation either way.

Attribution: *Derived by the Portolan maritime-data-catalog from the GEBCO 2025 Grid (GEBCO Compilation Group, 2025).*

Cite as: *Portolan maritime-data-catalog. coast-bathymetry/depth-bands. Built from coast-bathymetry/gebco-2025-grid; cite GEBCO Compilation Group (2025) as well.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
