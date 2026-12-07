# Brief for the first build and for each builder

Read this before you add tooling or write `tools/collections/build_<id>.py`.
The repository rules are in [AGENTS.md](../AGENTS.md); the build order and
open decisions are in [HANDOFF.md](HANDOFF.md).

## Step 0: bring in the tooling (once)

This repository starts with no `tools/*.py` and no `tests/`. Copy them from
[global-airports-catalog](https://github.com/portolan-mirrors/global-airports-catalog)
and rename, rather than writing new ones:

| Sibling file | Here | Change |
|---|---|---|
| `tools/aircommon.py` | `tools/marcommon.py` | catalog id, bucket prefix, providers (host), `TILING_DEFAULTS` |
| `tools/eunat.py`, `tools/style_sheet.py`, `tools/icons.py`, `tools/thumbnail.py` | same names | glyphs and palettes for maritime themes |
| `tools/make_catalog.py` | same | theme groups from AGENTS.md; root "Which collection do I want?" table; root and group **Licenses** tables from `license_class`; `link-only` handling |
| `tools/publish.py`, `tools/upload_data.py`, `tools/prune_bucket.py`, `tools/check_sync.py` | same | prefix; add `.tif` to the upload allow-list for COGs |
| `tools/osmcommon.py` | same | maritime tag filters |
| `tools/build_all.sh` | same | list of builders |
| `tests/*.py` | same | rename env var `AIRPORTS_QUERY_REMOTE` to `MARITIME_QUERY_REMOTE` (already done in `.github/workflows/publish.yml`) |
| `tools/sources.json` | same | groups and `featured` list; merge `tools/sources.d/*.json` |

The sibling builds only vectors. Rasters here (World Bank density, GEBCO,
distance to shore) are COGs: add a `cog()` helper to `marcommon.py` using
`rio cogeo` or GDAL `-of COG` with DEFLATE, overviews, and a `raster:bands`
/ `proj` STAC block. Read the `portolan:portolan-bootstrap` skill's raster
section before you write it.

The `oacommon.py`, `refmatch.py` and `wdqs.py` files are airports-specific.
Do not copy them.

After step 0, the CI gates in `.github/workflows/ci.yml` switch on by
themselves (they wait for `tests/run_all.py`).

## Inputs every builder must read

- The theme's dossier in `docs/research/`. Every column description and
  every sentence in the generated README and AGENTS.md must be one of:
  - **attested**: from the producer's own page or data dictionary, with the link;
  - **researched**: from another page, with the link;
  - **derived**: computed at build time, with the query in AGENTS.md.
  Anything else is invention. When a meaning is unknown, say so.
- The registry entry in `tools/sources.d/<theme>.json`. Fix the entry
  (version, URL, license) when the source page says otherwise, and record
  the correction in the dossier.

## Data rules

- GeoParquet 2.0 (released 2026-11), Hilbert-sorted, bbox column, zstd.
  Geometry in CRS84. Write 2.0 through `marcommon.gpio_sort` (gpio
  `--geoparquet-version 2.0`) or DuckDB `COPY ... (FORMAT parquet,
  GEOPARQUET_VERSION 'V2')`. GDAL 3.10 cannot write the Parquet-native
  geometry type, so never make ogr2ogr the last writer.
- Keep every source row; NULL geometry where the source has none. Report
  total, with-geometry and tiled counts in README and AGENTS.md.
- snake_case column names; name the source column in each description.
- Decode coded columns into a companion `*_desc` from a cited code list.
- Valid geometry, split at the antimeridian, -180..180 longitudes.
- Polygons larger than a few thousand vertices: also write the
  `*-subdivided` asset described in AGENTS.md "Built for the join".
- Add a `iso3` / `sovereign_iso3` column wherever the source names a
  country, so collections join to each other and to the AIS flag state.

## duckdb-spatial limits (this machine's build)

Measured by the BOEM builder: `ST_Distance_Spheroid` and
`ST_Length_Spheroid` return NaN, `ST_DWithin_Spheroid` is unusable,
`ST_Distance_Sphere` takes POINT only, and there is no `ST_Subdivide`.
Work around them: a degree-box prefilter plus `ST_Distance_Sphere` for
point-to-point, `ST_Transform` to a metric CRS for point-to-line,
`pyproj.Geod` for lengths and areas, and
`tools/collections/fisheries_subdivide.py` (shapely) for subdivision.
In `ST_Transform`, the source CRS label for this catalog's lon/lat
geometry is `'OGC:CRS84'`, never `'EPSG:4326'`. The EPSG:4326 axis
order is lat/lon, so that label silently swaps the axes and returns
infinity for |longitude| > 90 (found by the depth-bands build).

## Tiles and styles

- Tiles with tylertoo, never tippecanoe (inherited maintainer decision).
- Keep low zooms dense. tylertoo's default point thinning drops too much
  at low zoom (tylertoo issue 947); `marcommon.tylertoo` already passes
  `--point-thinning 1`. Do not pass a larger value, and check the z0-z4
  tiles of every point collection actually show the data's shape.
- 5 or more styles where the data supports distinct readings (3 minimum),
  one default, palettes distinct from sibling collections. The browser
  derives a legend from a `match` or `step` colour on a circle or fill
  layer; line layers (cables, lanes) get none, so say so in the style
  description or tile a companion point layer (landing points).
- Every `match` branch value must occur in the data.
- A `circle` layer on a polygon or line source needs a geometry-type
  filter (`eunat.POINT_ONLY`). MapLibre draws a circle layer at every
  vertex of a polygon or line, not only at points. `eunat.poly_layers`
  adds the filter, and `tests/test_styles.py` fails a style without it.

## Docs

The maintainer wants these to be exemplar documentation instances of the
Portolan spec best practices, not minimum-compliant ones:

- Every `table:columns` entry carries a real description: what the value
  means, its units, its range or code list, the producer's own column
  name, and a link to the producer's data dictionary where one exists.
- Descriptions link generously: the producer's dataset page, the data
  dictionary, the license page, the download endpoint, the format spec
  pages on first mention, and the related collections in this catalog.
- Data caveats are stated where the reader will hit them: coverage
  limits, vintage and update cadence, known gaps, positional accuracy,
  and what the collection must not be used for.

- README: what a row is, coverage with computed numbers, quirks, the
  license in the producer's words, where to fix data upstream, further
  reading.
- AGENTS.md: keys, CRS, quirks, and a DuckDB recipe that joins vessel
  points to the collection. Every SQL fence must run against the local file.
- No numbers typed by hand in prose.

## link-only collections

`collection.json`, README and AGENTS.md only. Links: `source` (the
producer's download page), `license` (the terms), `related` (the open
alternative in this catalog). No `data` assets, no tiles, no thumbnail
rendered from their data. The README states plainly why the data is not
here.
