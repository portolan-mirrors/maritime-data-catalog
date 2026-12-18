# Traffic corridors: vectorized global shipping routes

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International (inherited from the World Bank density rasters)](https://creativecommons.org/licenses/by/4.0/).

859,429 vectorized shipping corridors, built here from one input in this catalog, [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md): six vessel-class density rasters (all, commercial, fishing, oil and gas, passenger, leisure), each reclassified by its own p90/p99/p99.9 density thresholds (computed over ocean cells only, masked with GEBCO elevation, and stored on every row as `pct_threshold`/`min_density`/`max_density`), sieved, polygonized, simplified and unioned into `vessel_class`, `density_band` (high|very_high|core) and `area_km2`. 431,469 corridors come from the `all` layer alone. The name avoids "lanes": these are emergent corridors read off six years of AIS-derived density, not a legal traffic separation scheme. The AIS basis behind the input is January 2015 to February 2021: this is a historical baseline, with none of the post-2021 Red Sea diversions or Panama Canal drought restrictions, not current traffic. Use it to answer whether a vessel position sits on a known corridor, off-route entirely, or (comparing its reported `vessel_class` against a cargo ship sitting inside a `fishing` corridor) somewhere its declared type does not belong. See the [agent guide](AGENTS.md) for the join keys, the exact build pipeline and tested queries, and the [design note](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) for why this collection exists.

## Historical baseline, not current traffic

The World Bank / IMF density rasters this collection vectorizes are built from AIS positions
reported January 2015 to February 2021 ([`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md) documents this in full). That
window ends nearly five years before this catalog is being built. It carries none of:

- the 2023-2024 Red Sea and Gulf of Aden diversions around the Bab-el-Mandeb Strait, which moved
  most Europe-Asia container traffic around the Cape of Good Hope;
- the 2023-2024 Panama Canal drought transit restrictions, which cut daily transits and pushed
  traffic onto the Suez and Cape routes instead;
- any other rerouting, canal closure, sanction, or new terminal that postdates February 2021.

A corridor here is where ships travelled 2015-2021, generalized and thresholded. It is a
historical baseline for comparison, never a live traffic picture. Every derived product built
from [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md) inherits this cut-off, including this one, and this collection is no
more current than its input.

## Corridors are emergent traffic, not legal routes

This is not a traffic separation scheme, a fairway, or any other charted or regulatory
feature. A corridor here is wherever six years of AIS-derived density crossed a statistical
threshold over ocean cells; it has no legal status, no IMO routeing measure behind it, and no
promise that the water inside it is navigable or that the water outside it is not used. For the
charted alternative, see `shipping-traffic/noaa-shipping-fairways-lanes` and
`shipping-traffic/osm-traffic-separation`, which unlike a raster or this collection can carry an
authoritative legend.

## Inputs and the one computational exception

This collection holds no data of its own; every row is derived from one collection in this
catalog:

| Input collection | Rows used | Producer | License | Class |
|---|---|---|---|---|
| [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md) | 168,767,767 | World Bank, International Monetary Fund | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |

The single licensing input is `open`, so this collection is `open`. The class is not typed into
the registry: `tools/derived_common.py` computes it from `inputs` with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md)), and the builder fails if the computed class and the
registry entry disagree.

`coast-bathymetry/gebco-2025-grid` is read but is not an input in the licensing sense. It
contributes no attribute and no geometry to the output: it is warped onto the World Bank grid
once, at build time, purely to decide which cells are ocean (elevation < 0) so the percentile
thresholds below are computed over water, not over the much larger share of the raster that is
land. If GEBCO were unavailable the thresholds could still be computed over the whole raster;
the result would be noisier near coastlines, not differently licensed. GEBCO's own terms are
themselves not fully reconciled (see `coast-bathymetry/depth-bands` and [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md)); this
collection cites it anyway for transparency about how the mask was built:
GEBCO Compilation Group (2025) GEBCO 2025 Grid (doi:10.5285/37c52e96-24ea-67ce-e063-7086abc05f29) (version pinned: GEBCO_2025 (release note dated 2025-08-06; CEDA archive files dated 2025-08-04)).

Input version pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)): [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md): v5, files dated 2021-05-03 (dataset metadata last updated 2023-01-18). Built at `2026-12-18T16:32:57Z`
(`maritime:derived_at`). Rebuild whenever the input World Bank rasters are rebuilt; nothing here
is fetched from a producer directly.

## What a row is

One row per corridor part: a contiguous area of one vessel class's density raster whose value
crossed that class's own p90, p99 or p99.9 threshold, generalized (sieved, simplified, unioned
across tile seams, slivers under 5 km2 dropped).

| `vessel_class` | `density_band` | Rows | km² |
|---|---:|---:|---:|
| all | high | 420,407 | 28560693.0 |
| all | very_high | 9,398 | 2181820.0 |
| all | core | 1,664 | 188835.0 |
| commercial | high | 354,857 | 24566552.0 |
| commercial | very_high | 9,164 | 2204863.0 |
| commercial | core | 1,671 | 189938.0 |
| fishing | high | 0 | 0 |
| fishing | very_high | 38,705 | 2569347.0 |
| fishing | core | 2,099 | 165981.0 |
| oil_gas | high | 0 | 0 |
| oil_gas | very_high | 0 | 0 |
| oil_gas | core | 2,110 | 74416.0 |
| passenger | high | 0 | 0 |
| passenger | very_high | 13,964 | 327357.0 |
| passenger | core | 2,691 | 413757.0 |
| leisure | high | 0 | 0 |
| leisure | very_high | 703 | 21078.0 |
| leisure | core | 1,996 | 98427.0 |

## Thresholds, computed over water cells only

Each vessel class carries its own thresholds: a layer where almost nothing happens outside a
few shelf fields (`oil_gas`) has a far lower p90 than `all` or `commercial`. Thresholds are
computed over ocean cells only, masked with the warped `gebco-2025-grid` grid at elevation < 0, in
`log10(density + 1)` space (an exact histogram, not an approximation from a pyramid level), then
converted back with `10**x - 1`. The actual percentile values this build computed (the row
columns `min_density` / `max_density` carry these same bounds, floored at 1 as described
below the table):

| `vessel_class` | p90 (`high` min) | p99 (`very_high` min) | p99.9 (`core` min) | observed max | water cells |
|---|---:|---:|---:|---:|---:|
| all | 1 | 18,291,949 | 33,976,605 | 65,466,631 | 1,638,168,483 |
| commercial | 1 | 18,281,843 | 33,914,076 | 62,652,729 | 1,638,168,483 |
| fishing | 0 | 1 | 11 | 1,009,763 | 1,638,168,483 |
| oil_gas | 0 | 0 | 0 | 1,359,877 | 1,638,168,483 |
| passenger | 0 | 0 | 3 | 108,347 | 1,638,168,483 |
| leisure | 0 | 0 | 670,470 | 2,996,814 | 1,638,168,483 |

`min_density`/`max_density` are the band's own threshold bounds for that vessel class, not a
per-polygon statistic: every `very_high` row for `fishing` carries the same `min_density` (that
class's p99) and `max_density` (that class's p99.9), because what defines the band is the
threshold, not the particular polygon.

Every band bound is floored at 1: a cell with no recorded traffic is never part of a corridor.
The floor matters for the sparse classes, where most water cells see no traffic at all, so a
low percentile of the density over water cells is 0 (`fishing`'s p90, `leisure`'s and
`passenger`'s p90 and p99, every `oil_gas` percentile including p99.9). A band whose floored
bounds collapse (for example `fishing` `high`, which would span [1, 1)) publishes no rows,
which is why not every class carries all three bands. For `oil_gas`, whose p99.9 is 0, `core`
means every cell with any recorded oil-and-gas traffic: being seen at all puts a cell past
the 99.9th percentile of that layer.

The density value itself is a relative intensity index, not a literal AIS message count; see
[`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md)'s own README for the arithmetic that shows the magnitudes do not reconcile
with a position tally. Compare `min_density`/`max_density` across classes and bands by ratio,
never as an absolute count of ships or messages.

## The pipeline, exactly

1. The six World Bank density GeoTIFFs already share one 0.005 degree grid (verified, not
   re-warped: `verify_common_grid` in the builder asserts identical origin, pixel size and
   dimensions across all six before anything else runs).
2. `gdalwarp -r average` warps GEBCO's 15 arc-second elevation grid onto that exact grid, and
   `gdal_calc.py` reclassifies it into a Byte water mask (1 = elevation < 0).
3. Per vessel class: `gdal_calc.py` builds a float32 `log10(density + 1)` raster, masked to -1
   (excluded) outside water or at the published NoData sentinel; `gdal.Band.GetHistogram` (an
   exact pass, not approximate, over 200,000 buckets spanning log10 0-8) gives p90, p99
   and p99.9 in log space in one call; `10**x - 1` converts back to the raw thresholds in the
   table above. This scratch raster is deleted once the thresholds are read off.
4. `gdal_calc.py` reclassifies the original density raster (not the log one) into a 3-class
   Byte raster with those raw thresholds, each floored at 1 so zero-density cells never
   classify, then `gdal_sieve.py -st 16` merges any
   contiguous region under 16 pixels into its largest neighbour.
5. `gdal_polygonize.py` runs per 6000x6000 pixel tile (~30x30 degrees), the same
   reason `coast-bathymetry/depth-bands` tiles its own polygonize: a whole-globe polygonize at 0.005
   degrees is unbounded in time and memory near busy coasts, and every tile edge lands on a
   round number of degrees, so the antimeridian split AGENTS.md requires falls out for free.
6. DuckDB unions every tile's vectors per vessel class, runs `ST_MakeValid`, simplifies at
   0.002 degrees (the design's own figure, left in plain degrees; the design rules'
   equal-area requirement is for buffers, not this simplify), drops fragments under
   5 km2 (measured in EPSG:6933, the group's equal-area metric CRS), unions
   the survivors by `(vessel_class, density_band)` so fragments that touch (including across
   a tile seam) merge into one corridor, explodes the union with `ST_Dump` into final single
   polygons, assigns `corridor_id`, and writes GeoParquet 2.0 plus the `traffic-corridors-subdivided.parquet` companion
   (`ST_Subdivide` at 256 vertices/part).

From the raw tile polygonize output to the published table: 168,767,767 raw single-value
regions, unioned and exploded, to the 859,429 rows above. 0 rows fail
`ST_IsValid` after the pipeline (0 expected; a nonzero count here is a build bug).

## Quirks and unfit uses

- Not a legal traffic separation scheme, fairway, or any charted feature. Stated repeatedly
  in this README on purpose.
- A historical baseline (2015-2021), not current traffic. Also stated repeatedly on purpose;
  see "Historical baseline, not current traffic" above.
- The density value is a relative index, not a count. See [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md).
- Moving and stationary vessels are mixed in the source raster. An anchorage or a port scores
  as high as a lane; `derived/traffic-corridors` cannot distinguish the two without
  `ports/port-approaches` to subtract known port and anchorage areas.
- Coverage stops at about 85 N / 85 S, the World Bank grid's own limit; no corridor exists,
  or can exist, poleward of that.
- A large corridor spans many parts. The union-then-explode step merges adjoining fragments
  into one corridor per contiguous connected region, but a connected region the size of the whole
  North Atlantic lane network is still one row with a large, complex `geometry`; use the
  `traffic-corridors-subdivided.parquet` companion for a point-in-polygon join at AIS scale.
- This is a convenience, never a replacement. For the raw per-cell density, sample
  [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md) directly; this collection answers "which band", not "how dense exactly".

## Fixing the data

Nothing here is fixable directly. An error in the underlying density is an error in
[`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md)'s own build: see that collection's README for where to report it. An error in
the thresholds, the sieve, the tiling or the union is a bug in
`tools/collections/build_traffic-corridors.py` and belongs in this catalog's
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [The design note for the derived group](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md), section 1, which specifies this collection
- [AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- [`shipping-traffic/worldbank-shipping-traffic-density`](../../shipping-traffic/worldbank-shipping-traffic-density/README.md), the sole input, including its own "historical baseline" and
  "relative index" caveats, which this collection inherits in full
- [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md), read only as a computational water mask
- This catalog's research dossier
  [docs/research/traffic-infrastructure.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`traffic-corridors.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors.parquet) | 490.3 MB |
| PMTiles | [`traffic-corridors.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors.pmtiles) | 783.6 MB |
| GeoParquet | [`traffic-corridors-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/traffic-corridors/traffic-corridors-subdivided.parquet) | 401.3 MB |

Row count: 859,429 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Density band (default) | Default. `step`/`match` on `density_band`: pale pink `high` (p90), magenta `very_high` (p99), dark magenta `core` (p99.9), using the shipping-traffic group's own hue family (`#a62c6b`), three warm stops as fills, with a real legend the raster this is built from cannot give. |
| Vessel class: All vessel types | The `density_band` ramp above, filtered to `vessel_class = 'all'` only. The busiest, most continuous corridor network. |
| Vessel class: Commercial | The `density_band` ramp above, filtered to `vessel_class = 'commercial'` only. Dominated by the container, tanker and bulk-carrier lanes. |
| Vessel class: Fishing | The `density_band` ramp above, filtered to `vessel_class = 'fishing'` only. Shelf-hugging blobs; the other classes draw longer, great-circle threads. |
| Vessel class: Oil and gas | The `density_band` ramp above, filtered to `vessel_class = 'oil_gas'` only. Clustered on offshore fields and platforms, not open-water lanes. |
| Vessel class: Passenger | The `density_band` ramp above, filtered to `vessel_class = 'passenger'` only. Concentrated on scheduled routes and ferry crossings. |
| Vessel class: Leisure | The `density_band` ramp above, filtered to `vessel_class = 'leisure'` only. Coastal and concentrated near marinas and cruising grounds. |
| Plain overlay | One warm slate colour for every corridor, any class or band. Use it as a backdrop under a vessel track layer; it carries no legend, because the colour is constant. |

## Source and license

Producer: [Portolan maritime-data-catalog](https://github.com/portolan-mirrors/maritime-data-catalog).
Original source: [Vectorized global shipping corridors (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog).

Mirrored release: **rebuilt when the input changes; carries derived_at and input_versions**.

License: [Creative Commons Attribution 4.0 International (inherited from the World Bank density rasters)](https://creativecommons.org/licenses/by/4.0/). Single CC BY 4.0 input: the cleanest licence story in the derived group.

Attribution: *Derived by the Portolan maritime-data-catalog from the World Bank / IMF Global Shipping Traffic Density rasters (Cerdeiro et al., 2020).*

Cite as: *Portolan maritime-data-catalog. shipping-traffic/traffic-corridors. Built from shipping-traffic/worldbank-shipping-traffic-density; cite Cerdeiro, Komaromi, Liu and Saeed (2020) as well.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
