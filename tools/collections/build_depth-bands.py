#!/usr/bin/env python3
"""Build `derived/depth-bands`: polygonized isobath bands from GEBCO.

    python tools/collections/build_depth-bands.py [--skip-raster] [--skip-tiles]

Reads the COG this catalog already publishes for

  coast-bathymetry/gebco-2025-grid  (GEBCO_2025, 15 arc-second elevation, Int16)

and writes

  staging/publish/derived/depth-bands/depth-bands.{parquet,pmtiles}
  staging/publish/derived/depth-bands/depth-bands-subdivided.parquet
  catalog/derived/depth-bands/{collection.json,README.md,AGENTS.md,styles/*.json}

Pipeline (docs/research/derived-collections.md section 2, "Build"):

  1. gdalwarp -r average, GEBCO 15" -> 1/120 degree (~900 m), so the global
     vectorization stays tractable: 86,400x43,200 -> 43,200x21,600.
  2. gdal_calc.py reclassifies the averaged elevation into an 8-value Byte
     raster: 0 = land/ice (elevation >= 0, NoData, excluded), 1-7 = one of
     the seven isobath bands at the edges 0 / -10 / -20 / -50 / -200 /
     -1000 / -4000 m.
  3. gdal_sieve.py -st 8 merges any contiguous region under 8 pixels
     (~6.5 km^2 at this resolution) into its largest neighbour, so the
     polygonization step is not swamped by single-pixel noise.
  4. gdal_polygonize.py runs PER TILE rather than on the whole globe: a
     43,200x21,600 global polygonize of seven fractal isobath classes is
     unbounded in both memory and wall time (continental shelves, the
     mid-ocean ridge system and every trench are all genuinely complex at
     900 m), so the sieved raster is cut into TILE_DEG x TILE_DEG windows
     with gdal_translate -srcwin and each window is polygonized on its own.
     This is the documented tiling the design note allows ("process in
     tiles/windows if needed"); it also means every tile boundary that
     lands exactly on +/-180 degrees handles the antimeridian split for
     free, the same way osm_polygons.py's 1-degree producer chunks do.
  5. DuckDB over every tile's vectors: map the Byte class to band_code /
     band_min_m / band_max_m, ST_MakeValid, simplify at ~200 m in EPSG:6933
     (the group's equal-area metric CRS; design rules), explode multi-parts,
     drop any single part under 1 km^2, compute area_km2, flag shoal, and
     write GeoParquet 2.0 plus an ST_Subdivide companion.

No input is downloaded: if coast-bathymetry/gebco-2025-grid is stale,
rebuild it first. Design: docs/research/derived-collections.md section 2.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import derived_common as dc  # noqa: E402
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402

ID = "depth-bands"
GEBCO = "gebco-2025-grid"
GEBCO_COG = mc.publish_dir(GEBCO) / "gebco-2025-elevation.tif"
INPUTS = [GEBCO]

OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
TILES_DIR = TMP / "tiles"

AVG_TIF = TMP / "avg-900m.tif"
CLASS_TIF = TMP / "class.tif"
SIEVED_TIF = TMP / "class-sieved.tif"

ATTRIBUTION = mc.entry(ID)["attribution"]
DESIGN = f"{mc.REPO}/blob/main/docs/research/derived-collections.md"

# 1/120 degree, the design's "~900 m": a straight 2x2 block average of the
# GEBCO 15" (1/240 degree) source grid.
PIXEL_DEG = 1.0 / 120.0
WIDTH, HEIGHT = 43200, 21600

# The seven isobath edges (metres, elevation positive-up, so these are all
# negative or zero) and their band_code, exactly as
# docs/research/derived-collections.md section 2 and the registry entry fix
# them. Index 0 is reserved for land/ice (elevation >= 0), which carries no
# band_code and is never polygonized: NoData throughout this pipeline.
BANDS = [
    (1, "0_10", -10.0, 0.0),
    (2, "10_20", -20.0, -10.0),
    (3, "20_50", -50.0, -20.0),
    (4, "50_200", -200.0, -50.0),
    (5, "200_1000", -1000.0, -200.0),
    (6, "1000_4000", -4000.0, -1000.0),
    (7, "deep", None, -4000.0),  # band_min_m filled from the grid's own minimum
]
BAND_CODES = [b[1] for b in BANDS]
SIEVE_PIXELS = 8               # design: "gdal_sieve -st 8"
MIN_AREA_KM2 = 1.0             # design: "drop parts < 1 km2"
SIMPLIFY_M = 200.0             # design: "simplify at ~200 m"
TILE_DEG = 30                  # polygonize window size; see module docstring
PPT = round(TILE_DEG / PIXEL_DEG)          # pixels per tile edge (3600)
EQUAL_AREA = "EPSG:6933"       # the group's metric CRS (design rules)


def log(msg):
    mc.log(ID, msg)


# ---------------------------------------------------------------------------
# Step 1-3: warp, classify, sieve (whole-globe rasters; cheap relative to
# polygonize, and much easier to reason about as one pass each).
# ---------------------------------------------------------------------------
def build_raster() -> dict:
    if not GEBCO_COG.exists():
        raise SystemExit(f"input {GEBCO} is not built: {GEBCO_COG} is missing. "
                         f"Run tools/collections/build_{GEBCO}.py first.")
    TMP.mkdir(parents=True, exist_ok=True)

    if not AVG_TIF.exists():
        log(f"gdalwarp -r average: {GEBCO_COG.name} (15 arcsec) -> {PIXEL_DEG:.10f} deg (~900 m)")
        mc.run(["gdalwarp", "-r", "average",
               "-tr", str(PIXEL_DEG), str(PIXEL_DEG),
               "-te", "-180", "-90", "180", "90",
               "-t_srs", "EPSG:4326", "-ot", "Float32",
               "-co", "COMPRESS=DEFLATE", "-co", "TILED=YES", "-co", "BIGTIFF=IF_SAFER",
               "-multi", "-wo", "NUM_THREADS=ALL_CPUS", "--config", "GDAL_CACHEMAX", "2048",
               "-overwrite", GEBCO_COG, AVG_TIF])
    avg_info = mc.gdal_info(AVG_TIF)
    avg_size = avg_info["size"]
    if avg_size != [WIDTH, HEIGHT]:
        raise SystemExit(f"warped grid is {avg_size}, expected [{WIDTH}, {HEIGHT}]")
    avg_stats = avg_info["bands"][0]["metadata"][""]
    deep_min = float(avg_stats["STATISTICS_MINIMUM"])
    BANDS[-1] = (7, "deep", deep_min, -4000.0)
    log(f"averaged grid: {avg_size}, min {deep_min:,.1f} m, "
        f"max {float(avg_stats['STATISTICS_MAXIMUM']):,.1f} m")

    if not CLASS_TIF.exists():
        # Byte class index, 0 = land/ice/NoData, 1-7 = BANDS in order (deepest last).
        # Build the piecewise expression from BANDS so the thresholds are never
        # duplicated between the raster step and the SQL remap below.
        terms = []
        for idx, _code, lo, hi in BANDS:
            if idx == 1:
                terms.append(f"{idx}*((A<{hi})*(A>={lo}))")
            elif idx == len(BANDS):
                terms.append(f"{idx}*(A<{hi})")
            else:
                terms.append(f"{idx}*((A<{hi})*(A>={lo}))")
        calc = " + ".join(terms)
        log(f"gdal_calc.py classify: {calc}")
        mc.run(["gdal_calc.py", "-A", str(AVG_TIF), "--outfile", str(CLASS_TIF),
               "--type", "Byte", "--NoDataValue", "0", "--overwrite",
               "--co", "COMPRESS=DEFLATE", "--co", "TILED=YES",
               "--calc", calc])

    if not SIEVED_TIF.exists():
        log(f"gdal_sieve.py -st {SIEVE_PIXELS}")
        mc.run(["gdal_sieve.py", "-q", "-st", str(SIEVE_PIXELS),
               "-of", "GTiff", str(CLASS_TIF), str(SIEVED_TIF)])
        mc.run(["gdal_edit.py", "-a_nodata", "0", str(SIEVED_TIF)])

    hist = json.loads(subprocess.run(
        ["gdalinfo", "-json", "-hist", str(SIEVED_TIF)],
        check=True, capture_output=True, text=True).stdout)["bands"][0]["histogram"]
    # A Byte histogram with min=-0.5, max=255.5, count=256 buckets of width 1: bucket
    # i's count is exactly the number of pixels equal to value i, so no bucket-edge
    # arithmetic is needed, only the direct index.
    counts = hist["buckets"]
    pixel_km2 = (PIXEL_DEG * 111.32) ** 2  # a rough equatorial cell area; used only as a sanity count
    px_by_class: dict[int, int] = {v: counts[v] for v in range(8)}
    log(f"sieved raster pixel histogram by class: {px_by_class} "
        f"(class 0 = land/ice/excluded; ~{pixel_km2:.2f} km2/pixel at the equator)")
    return {"deep_min": deep_min, "px_by_class": px_by_class, "pixel_km2": pixel_km2}


# ---------------------------------------------------------------------------
# Step 4: tiled polygonize
# ---------------------------------------------------------------------------
def tile_windows():
    nx, ny = WIDTH // PPT, HEIGHT // PPT
    for ty in range(ny):
        for tx in range(nx):
            yield tx, ty, tx * PPT, ty * PPT


def build_tiles_vector() -> dict:
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    windows = list(tile_windows())
    log(f"polygonizing {len(windows)} tiles of {TILE_DEG} degrees "
        f"({PPT}x{PPT} px each) from the sieved raster")
    kept: list[Path] = []
    empty = 0
    t0 = time.time()
    for i, (tx, ty, xoff, yoff) in enumerate(windows):
        tile_tif = TILES_DIR / f"tile_{tx:02d}_{ty:02d}.tif"
        tile_vec = TILES_DIR / f"tile_{tx:02d}_{ty:02d}.fgb"
        if not tile_vec.exists():
            if not tile_tif.exists():
                mc.run(["gdal_translate", "-q", "-srcwin", str(xoff), str(yoff), str(PPT), str(PPT),
                       str(SIEVED_TIF), str(tile_tif)])
            mc.run(["gdal_polygonize.py", "-q", str(tile_tif), "-f", "FlatGeobuf",
                   str(tile_vec), f"tile_{tx:02d}_{ty:02d}", "band_idx"])
            tile_tif.unlink()
        # No -q: it suppresses the "Feature Count" summary line this depends on.
        n = int(subprocess.run(["ogrinfo", "-al", "-so", str(tile_vec)],
                               check=True, capture_output=True, text=True
                               ).stdout.split("Feature Count: ")[1].split()[0])
        if n:
            kept.append(tile_vec)
        else:
            empty += 1
            tile_vec.unlink()
        if (i + 1) % 12 == 0 or i + 1 == len(windows):
            log(f"  tiles {i + 1}/{len(windows)}: {len(kept)} with features, {empty} empty, "
                f"{time.time() - t0:,.0f}s elapsed")
    return {"n_tiles": len(windows), "kept": len(kept), "empty": empty, "files": kept,
            "seconds": time.time() - t0}


# ---------------------------------------------------------------------------
# Step 5: DuckDB finish: remap, validate, simplify, drop slivers, companion
# ---------------------------------------------------------------------------
def band_case_sql(column: str, value_expr: str) -> str:
    whens = " ".join(f"WHEN {idx} THEN {value_expr(idx, code, lo, hi)}"
                     for idx, code, lo, hi in BANDS)
    return f"CASE {column} {whens} END"


def build_vector(tile_files: list[Path], deep_min: float) -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute(f"SET temp_directory='{TMP.as_posix()}'")
    con.execute("INSTALL spatial; LOAD spatial;")
    q = lambda sql: con.execute(sql).fetchall()

    union_sql = "\nUNION ALL\n".join(
        f"SELECT band_idx, geom FROM ST_Read('{p.as_posix()}')" for p in tile_files)
    con.execute(f"CREATE TABLE raw AS SELECT * FROM ({union_sql})")
    raw_n = q("SELECT count(*) FROM raw")[0][0]
    log(f"loaded {raw_n:,} raw polygonize features from {len(tile_files)} tiles")

    code_case = band_case_sql("band_idx", lambda i, c, lo, hi: f"'{c}'")
    min_case = band_case_sql(
        "band_idx", lambda i, c, lo, hi: "NULL" if lo is None else str(lo))
    max_case = band_case_sql("band_idx", lambda i, c, lo, hi: str(hi))

    # Validate, simplify at ~200 m in the group's equal-area metric CRS, transform
    # back, explode multi-parts, drop slivers under MIN_AREA_KM2, compute area_km2
    # in the same equal-area CRS. EPSG:6933 is equal-area, not equidistant, so the
    # 200 m tolerance is approximate away from its standard parallels, same caveat
    # tools/collections/build_offshore-structures.py documents for its own use of
    # this CRS; it is this group's fixed metric CRS regardless (design rules).
    # IMPORTANT: the source label for a DuckDB-spatial ST_Transform of lon/lat data
    # must be 'OGC:CRS84', never 'EPSG:4326'. EPSG:4326's *official* axis order is
    # (latitude, longitude), and DuckDB-spatial's PROJ pipeline honours that order
    # literally: passing this catalog's (lon, lat) points under the label
    # 'EPSG:4326' silently swaps the axes. For |longitude| <= 90 that still produces
    # a *finite* but wrong result (no exception, wrong geometry); for
    # |longitude| > 90 the swapped "latitude" is out of range and PROJ returns
    # (inf, inf), which is what surfaced this on the Arctic tile (-180..-150 deg)
    # as "Non-finite envelope bounds passed to index insert" out of
    # ST_SimplifyPreserveTopology. 'OGC:CRS84' is the same datum with the
    # conventional (lon, lat) axis order this catalog's geometry actually uses, and
    # transforms every test point (poles, antimeridian, mid-latitude) correctly.
    # docs/research/derived-collections.md "Design rules" writes the 4326 label;
    # flagged for the maintainer, see the build report.
    LONLAT = "OGC:CRS84"
    con.execute(f"""
        CREATE TABLE simplified AS
        SELECT band_idx,
               ST_Transform(
                 ST_SimplifyPreserveTopology(
                   ST_Transform(ST_MakeValid(geom), '{LONLAT}', '{EQUAL_AREA}'),
                   {SIMPLIFY_M}),
                 '{EQUAL_AREA}', '{LONLAT}') AS geom
        FROM raw
        WHERE band_idx BETWEEN 1 AND 7
    """)
    con.execute("""
        CREATE TABLE parts AS
        SELECT band_idx, ST_MakeValid(UNNEST(ST_Dump(geom)).geom) AS geom
        FROM simplified
    """)
    con.execute(f"""
        CREATE TABLE measured AS
        SELECT band_idx, geom,
               ST_Area(ST_Transform(geom, '{LONLAT}', '{EQUAL_AREA}')) / 1e6 AS area_km2
        FROM parts
        WHERE NOT ST_IsEmpty(geom) AND ST_GeometryType(geom) = 'POLYGON'
    """)
    kept_n, dropped_n = q(f"""SELECT count(*) FILTER (WHERE area_km2 >= {MIN_AREA_KM2}),
                                    count(*) FILTER (WHERE area_km2 < {MIN_AREA_KM2})
                             FROM measured""")[0]
    log(f"{raw_n:,} raw features -> {kept_n + dropped_n:,} valid single-polygon parts -> "
        f"{kept_n:,} kept (>= {MIN_AREA_KM2} km2), {dropped_n:,} dropped as slivers")

    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""
        COPY (
          SELECT row_number() OVER (ORDER BY band_idx, ST_XMin(geom), ST_YMin(geom))::BIGINT AS band_id,
                 {code_case} AS band_code,
                 {min_case} AS band_min_m,
                 {max_case} AS band_max_m,
                 ({max_case}) > -20 AS shoal,
                 round(area_km2, 4) AS area_km2,
                 '{GEBCO_VERSION}' AS gebco_version,
                 '{dc.today()}' AS derived_at,
                 ST_AsWKB(geom) AS geometry
          FROM measured WHERE area_km2 >= {MIN_AREA_KM2}
        ) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, ["band_id", "band_code", "band_min_m", "band_max_m",
                                  "shoal", "area_km2", "gebco_version", "derived_at"])

    # The subdivided companion, AGENTS.md "Built for the join": the deep-ocean
    # bands cover whole ocean basins even after per-tile splitting, so the point-
    # in-polygon join over AIS-scale point counts needs the ~256-vertex pieces too.
    sub_unsorted = TMP / "sub-unsorted.parquet"
    con.execute(f"""
        COPY (
          SELECT band_id, band_code, band_min_m, band_max_m, shoal, area_km2,
                 (d.path[1] - 1)::INTEGER AS part_index,
                 ST_AsWKB(d.geom) AS geometry
          FROM (
            SELECT band_id, band_code, band_min_m, band_max_m, shoal, area_km2,
                   UNNEST(ST_Dump(ST_Subdivide(geometry, 256))) AS d
            FROM read_parquet('{PARQUET.as_posix()}')
          )
          WHERE NOT ST_IsEmpty(d.geom)
        ) TO '{sub_unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    log("gpio check (subdivided): " + mc.gpio_sort(sub_unsorted, SUBDIV))
    sub_unsorted.unlink()

    by_code = q(f"""SELECT band_code, count(*), round(sum(area_km2)) FROM read_parquet('{PARQUET}')
                    GROUP BY 1 ORDER BY min(band_min_m) DESC""")
    bbox = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                 f"FROM '{PARQUET.as_posix()}'")[0])
    sub_n = q(f"SELECT count(*) FROM '{SUBDIV.as_posix()}'")[0][0]
    invalid = q(f"SELECT count(*) FROM read_parquet('{PARQUET}') WHERE NOT ST_IsValid(geometry)")[0][0]
    return {"raw_n": raw_n, "kept_n": kept_n, "dropped_n": dropped_n, "by_code": by_code,
           "bbox": bbox, "sub_n": sub_n, "invalid": invalid}


GEBCO_VERSION = mc.entry(GEBCO)["release"]

# ---------------------------------------------------------------------------
# Tiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["band_id", "band_code", "band_min_m", "band_max_m", "shoal", "area_km2"]


def build_pmtiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="Depth bands (derived)",
        description="Polygonized isobath bands from GEBCO_2025, generalized to ~900 m and "
                    "simplified to a ~200 m tolerance - not for navigation",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="10")
    for z in (0, 2, 4):
        t[f"z{z}_features"] = dc.zoom_features(ID, PMTILES, z)
    t["zmax_features"] = dc.zoom_features(ID, PMTILES, t["zmax"], key="band_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 {t['z0_features']:,}, z2 {t['z2_features']:,}, z4 {t['z4_features']:,}, "
        f"z{t['zmax']} {t['zmax_features']:,} of the rows")
    return t


# ---------------------------------------------------------------------------
# Styles: the group's slate family, plus the one documented exception every
# depth map needs - a real cyan bathymetric ramp, per docs/research/styles-plan.md
# "depth-bands: default hypsometric match on band_code ... the legend-bearing
# bathymetry the GEBCO raster can't give."
# ---------------------------------------------------------------------------
CYAN = [  # deep to shallow, same family as coast-bathymetry's #1c6fa5 anchor
    ("deep", "#09253a"), ("1000_4000", "#13426b"), ("200_1000", "#1c6fa5"),
    ("50_200", "#3f8ec4"), ("20_50", "#7cbbe0"), ("10_20", "#b3dcf0"), ("0_10", "#e3f3fb"),
]
SHOAL_COLORS = [(True, "#e6962e"), (False, "#13426b")]
SHELF_COLORS = [("50_200", "#e6962e"), ("200_1000", "#13426b")]
S = dc.SLATE
AREA_BANDS = [(10, S["lightest"]), (100, S["light"]), (1000, S["mid"]),
             (10000, S["anchor"]), (100000, S["darker"]), (1000000, S["darkest"])]

STYLES = [
    {"file": "hypsometric.json", "default": True, "title": "Hypsometric depth bands",
     "description": "Default. `match` on `band_code`, seven cyan steps from the palest "
                    "0-10 m band to the darkest `deep` (below 4000 m) - the classic depth "
                    "map, but as legend-bearing polygons rather than a raster. The 200 m "
                    "shelf break and every trench and ridge the 900 m grid resolves are "
                    "visible as the boundary between bands."},
    {"file": "shoal-alert.json", "default": False, "title": "Shoal water alert",
     "description": "`match` on the derived `shoal` flag (water shallower than 20 m) in "
                    "warning amber over a dark slate wash for everything deeper. The "
                    "grounding-and-anchoring read: one colour, on or off."},
    {"file": "shelf-break.json", "default": False, "title": "Continental shelf break",
     "description": "The `50_200` (continental shelf) and `200_1000` (slope) bands only, "
                    "amber over dark slate; every other band is left out of this style "
                    "entirely so the 200 m shelf edge traces every continental margin on "
                    "its own, uncluttered by the open ocean or the shallows."},
    {"file": "area-size.json", "default": False, "title": "Polygon size",
     "description": "`step` on the derived `area_km2`, pale for the smallest generalized "
                    "patches (a seamount, a bank) through to the darkest tone for the "
                    "ocean-basin-scale `deep` parts - a provenance read on how fragmented "
                    "each band is after simplification and the 1 km2 sliver drop."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One slate colour for every band. Use it as a backdrop under a vessel "
                    "track or a draft-feasibility join; it carries no legend, because the "
                    "colour is constant."},
]


def write_styles() -> None:
    V = dc.verify_match_branches
    F = lambda colour, **kw: eunat.poly_layers(ID, colour, **kw)

    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["hypsometric.json"] = doc("Depth bands, hypsometric", F(
        mc.match("band_code", V(PARQUET, "band_code", BAND_CODES) and CYAN), layer_id="band"))
    s["shoal-alert.json"] = doc("Depth bands, shoal water alert", F(
        mc.match("shoal", V(PARQUET, "shoal", [True, False]) and SHOAL_COLORS), layer_id="shoal"))
    s["shelf-break.json"] = doc("Depth bands, continental shelf break", F(
        mc.match("band_code", SHELF_COLORS, fallback="rgba(0,0,0,0)"), layer_id="shelf",
        flt=["match", ["get", "band_code"], [c for c, _ in SHELF_COLORS], True, False]))
    s["area-size.json"] = doc("Depth bands, by polygon size", F(
        mc.step("area_km2", S["lightest"], AREA_BANDS), layer_id="area"))
    s["monochrome.json"] = doc("Depth bands", F(S["anchor"], layer_id="all", opacity=0.75))
    mc.write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Docs
# ---------------------------------------------------------------------------
def description(f) -> str:
    by_code = dict((c, (n, km2)) for c, n, km2 in f["by_code"])
    shoal_km2 = sum(km2 for c, (n, km2) in by_code.items() if c in ("0_10", "10_20"))
    return (
        f"{f['kept_n']:,} polygonized isobath bands, built here from one input in this "
        f"catalog, coast-bathymetry/gebco-2025-grid. GEBCO_2025's 15 arc-second elevation "
        "grid is averaged to 1/120 degree (~900 m), reclassified into seven bands at 0, "
        "-10, -20, -50, -200, -1000 and -4000 m, generalized (small regions merged, slivers "
        "under 1 km2 dropped, boundaries simplified to a ~200 m tolerance) and polygonized "
        "into `band_code`, `band_min_m`, `band_max_m`, a derived `shoal` flag for water "
        f"shallower than 20 m ({shoal_km2:,.0f} km2 of it), and `area_km2`. A vessel position "
        "joins this table in one `ST_Intersects` instead of a windowed read of a 3 GB raster. "
        "**Band edges are a ~900 m, ~200 m-simplified generalization of GEBCO's own "
        "interpolated model, not a chart: never use this for navigation, draft clearance or "
        "any purpose touching safety at sea.** See the [agent guide](AGENTS.md) for the join "
        "keys, the build pipeline and tested queries, and the "
        f"[design note]({DESIGN}) for why this collection exists."
    )


def readme_body(f, tiles, raster) -> str:
    by_code_tbl = eunat.md_table(
        [(f"`{c}`", n, f"{km2:,.0f}") for c, n, km2 in f["by_code"]],
        ("`band_code`", "Rows", "km²"))
    # No `rows` dict: the sole input is a raster (coast-bathymetry/gebco-2025-grid), which
    # has pixels, not rows, so dc.inputs_table's "Rows used" column does not apply here.
    inputs_tbl = dc.inputs_table(INPUTS)
    px_tbl = eunat.md_table(
        [(i, c, n, f"{n * raster['pixel_km2']:,.0f}")
         for i, c, lo, hi in BANDS for cc, n in [(c, raster["px_by_class"].get(i, 0))]
         for c in [cc]],
        ("Class", "`band_code`", "Pixels (900 m grid)", "Equatorial-pixel estimate, km²"))
    versions = "\n".join(f"- {dc.input_link(cid)}: **{f_prov}**"
                         for cid, f_prov in [(GEBCO, GEBCO_VERSION)])
    return f"""
{description(f)}

## Inputs and licenses

This collection holds no data of its own; every row is derived from one collection in this
catalog:

{inputs_tbl}

The single input is `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md]({mc.REPO}/blob/main/AGENTS.md)), and the builder fails if the computed class and
the registry entry disagree.

**GEBCO's own terms are not fully reconciled** (public domain on gebco.net versus a
licence-with-attribution reading elsewhere; see
{dc.input_link(GEBCO)}). This collection carries the GEBCO citation either way:
{mc.citation(GEBCO)}

Input version pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)): **{GEBCO_VERSION}**. Built at `{f_derived_at}`
(`maritime:derived_at`). Rebuild whenever the input GEBCO grid is rebuilt; nothing here is
fetched from a producer directly.

## What a row is

One row per generalized isobath band part: a contiguous area of GEBCO's averaged grid falling
inside one of seven elevation bands, simplified and with slivers dropped. **Land and ice are not
polygonized at all** (every cell with elevation >= 0 m is excluded, the same way GEBCO's grid
marks an elevation sign, not a separate land layer): this collection answers depth questions
only, and a point with no match here is a position on land, or the query made an error.

{by_code_tbl}

`shoal` is `true` for the `0_10` and `10_20` bands (`band_max_m > -20`): {dict((c, (n, km2)) for c, n, km2 in f['by_code']).get('0_10', (0, 0))[0] + dict((c, (n, km2)) for c, n, km2 in f['by_code']).get('10_20', (0, 0))[0]:,} of the {f['kept_n']:,} rows.

Geometry is polygon, OGC:CRS84, valid (`ST_MakeValid`), one part per row (multipolygons from the
raster step are exploded with `ST_Dump` before the area filter, so `area_km2` always describes
the one polygon in the row). No part crosses the antimeridian: the tiled build (see "How this
file was built") cuts the raster on {TILE_DEG} degree windows whose edges land exactly on
+/-180, +/-150, ... so no polygon spans the seam.

## Band edges are a generalization, not a chart

- **Resolution.** GEBCO's native grid is 15 arc-seconds (~450 m); this collection averages four
  cells into one at 1/120 degree (~900 m) before classifying, so a band boundary here is a
  neighbourhood average, not a sounding.
- **Simplification.** Boundaries are simplified to a ~{SIMPLIFY_M:.0f} m tolerance in EPSG:6933
  after validation, and any single polygon part under {MIN_AREA_KM2:.0f} km2 is dropped as a
  sliver (a gdal_sieve pass at {SIEVE_PIXELS} pixels, ~{SIEVE_PIXELS * raster['pixel_km2']:.1f} km2
  at the equator, already removed most speck noise in the raster before vectorizing).
  **Band edges are therefore generalized to roughly a kilometre and must not be read as a
  precise isobath.**
- **Never for navigation.** GEBCO's own disclaimer ({dc.input_link(GEBCO)}) says its grid must
  not be used for navigation or any purpose involving safety at sea; a generalized polygonization
  of that grid inherits the same limit and adds its own generalization on top. Use the official
  chart or notice to mariners for depth clearance, anchoring or passage planning.
- **GEBCO is a compilation, not survey truth.** Only a fraction of the sea floor has modern
  survey coverage; the rest of the input grid is interpolated or satellite-predicted (see
  {dc.input_link(GEBCO)} for the caveat in full). This collection cannot tell a measured band
  from a predicted one; neither does the input it is built from.

## The pipeline, exactly

1. `gdalwarp -r average` from the published GEBCO COG's 15 arc-second grid to 1/120 degree.
2. `gdal_calc.py` reclassifies the averaged elevation into a Byte raster: 0 for land/ice
   (elevation >= 0 m, carried as NoData and never polygonized), 1-7 for the seven bands at the
   edges above.
3. `gdal_sieve.py -st {SIEVE_PIXELS}` merges any contiguous region under {SIEVE_PIXELS} pixels
   into its largest neighbour.
4. `gdal_polygonize.py` runs **per {TILE_DEG} degree tile** ({raster_tiles_n} tiles, "How this
   file was built" has the count that actually produced features), because a single global
   polygonize of seven fractal isobath classes at 900 m is unbounded in time and memory: the
   continental shelves, the mid-ocean ridge system and every trench are genuinely complex at
   this resolution. Every tile boundary lands exactly on a multiple of {TILE_DEG} degrees, so
   the antimeridian split AGENTS.md requires falls out of the tiling for free.
5. DuckDB unions every tile's vectors, maps the Byte class to `band_code` / `band_min_m` /
   `band_max_m`, runs `ST_MakeValid`, simplifies at ~{SIMPLIFY_M:.0f} m in EPSG:6933 and
   transforms back, explodes multi-parts with `ST_Dump`, drops parts under {MIN_AREA_KM2:.0f}
   km2, computes `area_km2` in EPSG:6933, derives `shoal`, and writes GeoParquet 2.0 plus the
   `{SUBDIV.name}` companion (`ST_Subdivide` at 256 vertices/part).

From the raw tile polygonize output to the published table: {f['raw_n']:,} raw single-value
regions -> {f['kept_n'] + f['dropped_n']:,} valid single-polygon parts after `ST_MakeValid` and
`ST_Dump` ({f['raw_n'] - f['kept_n'] - f['dropped_n']:,} raw region(s) produced no valid polygon
part at all) -> {f['dropped_n']:,} of those dropped as slivers under {MIN_AREA_KM2:.0f} km2,
leaving the {f['kept_n']:,} rows above.
{f['invalid']} rows fail `ST_IsValid` after the pipeline (0 expected; a nonzero count here is a
build bug, not an acceptable quirk).

Pixels behind the published bands, from the sieved classification raster, as a coarse
cross-check on the band-by-band row counts above (not an area measurement: the last column
multiplies every pixel by one fixed equatorial pixel size, {raster['pixel_km2']:.2f} km2,
which overstates area for any band with real extent toward the poles, where a 1/120 degree
pixel is physically smaller - unlike `area_km2` in the published table, which is measured in
the equal-area EPSG:6933 and is the number to use):

{px_tbl}

## Quirks and unfit uses

- **Not for navigation, draft clearance or any safety-at-sea purpose.** Stated three times in
  this README on purpose: this is the one fact a reader must not miss.
- **Land and ice carry no row.** A query that finds nothing here for a position is either on
  land or made an error; it is never "no data available offshore".
- **The `deep` band's `band_min_m` is the averaged grid's own minimum ({raster['deep_min']:,.0f}
  m), not a fixed constant.** It will shift slightly on a future GEBCO release; every other
  band's edges are the fixed design values above.
- **This is a convenience, never a replacement.** For an exact elevation at a point, sample
  {dc.input_link(GEBCO)} directly; this collection answers "which band", not "how many metres".
- **Tile-seam artifacts are possible but rare.** The per-tile polygonize can, in principle,
  leave two polygons meeting exactly at a {TILE_DEG} degree seam without merging into one
  multipart feature (each tile is polygonized independently); this is the same accepted quirk
  `coast-bathymetry/osm-water-polygons` documents for its own 1 degree producer chunks, and the
  `{SUBDIV.name}` companion already expects a large real-world feature to be split into many
  rows, so a reader joining on `ST_Intersects` sees no difference.

## Fixing the data

Nothing here is fixable here. An error in a depth value is an error in GEBCO's own grid: see
{dc.input_link(GEBCO)} for where to report it. An error in the band thresholds, the
simplification or the tiling is a bug in `tools/collections/build_depth-bands.py` and belongs
in this catalog's [issue tracker]({mc.REPO}/issues).

## Further reading

- [The design note for the derived group]({DESIGN}), section 2, which specifies this collection
- [AGENTS.md]({mc.REPO}/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- {dc.input_link(GEBCO)}, the sole input, including its own navigation and compilation caveats
- This catalog's research dossier
  [docs/research/coast-bathymetry.md]({mc.REPO}/blob/main/docs/research/coast-bathymetry.md)
"""


def agents_md(f, tiles, raster) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    by_code_rows = eunat.md_table(
        [(f"`{c}`", f"{lo if lo is not None else raster['deep_min']:.0f}", f"{hi:.0f}")
         for idx, c, lo, hi in BANDS],
        ("`band_code`", "`band_min_m`", "`band_max_m`"))
    return f"""# Agent guide: depth bands (derived)

{f['kept_n']:,} rows, one per generalized isobath band polygon, built here from
coast-bathymetry/gebco-2025-grid. GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox`
covering column, Hilbert-sorted, zstd. `license_class` `open`, computed from the input;
attribute "{ATTRIBUTION}".

Data: `{url}`
Subdivided companion (join-friendly parts, ~256 vertices each, {f['sub_n']:,} rows): `{sub_url}`

**This is not a navigational product.** Band edges are generalized to roughly a kilometre
(900 m averaging, ~{SIMPLIFY_M:.0f} m simplification) from GEBCO's own interpolated model.
Use it for draft-feasibility screening and spoof detection, never for passage planning.

## Keys

| Column | Use |
|---|---|
| `band_id` | Derived, stable only within this build: a row's surrogate key. |
| `band_code` | One of {', '.join('`' + c + '`' for c in BAND_CODES)}. The join target for "which band is this point in". |
| `band_min_m` / `band_max_m` | Elevation bounds of the band, metres, positive up (so both are <= 0 here). `deep`'s `band_min_m` is the averaged grid's own observed minimum, not a fixed edge. |
| `shoal` | Derived: `band_max_m > -20`, i.e. `band_code` in (`0_10`, `10_20`). The grounding/anchoring flag. |
| `area_km2` | Derived, measured in EPSG:6933. |

{by_code_rows}

## Quirks a query will hit

- **No row for land or ice.** Every cell with elevation >= 0 m in the averaged grid is excluded
  from the polygonize step entirely; a point that returns nothing here is on land (or the point
  is wrong), not "unsurveyed water".
- **Band edges are ~900 m / ~200 m generalized**, from `gdalwarp -r average` and
  `ST_SimplifyPreserveTopology`. Do not read a boundary here as a sounding or a charted isobath.
- **Single polygon per row.** The raster's multi-part regions are exploded with `ST_Dump` before
  the area filter, so `ST_GeometryType(geometry)` is always `POLYGON`, never `MULTIPOLYGON`.
- **A real-world contiguous feature (an ocean basin's `deep` band) is split across many rows**,
  both because the tiled polygonize cuts at {TILE_DEG} degree seams and because large polygons
  are the exact case the `{SUBDIV.name}` companion exists for. `GROUP BY band_code` before
  reading "how many deep-ocean regions exist" from `count(*)`.

## Recipes (tested against this release)

Which depth band is a vessel position in, and is it shoal water:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -88.4920, 28.1909),  -- Gulf of Mexico shelf
         (999000111,  142.2000, 11.3500),  -- Mariana Trench: deep
         (538001234,    2.3500, 51.9000)   -- Dover Strait: very shallow
)
SELECT v.mmsi, v.lon, v.lat, d.band_code, d.band_min_m, d.band_max_m, d.shoal
FROM vessels v
JOIN read_parquet('{url}') d
  ON ST_Intersects(d.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Draft-feasibility screen: can a vessel of a given draft safely be where it says it is? A vessel
whose draft does not fit comfortably inside its reported band's minimum depth is either in a
band too shallow for it (a spoofed or erroneous position) or is a shallow-draft vessel for which
the band is irrelevant:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, draft_m, lon, lat) AS (
  VALUES (211234567, 14.5,  -88.4920, 28.1909),  -- a laden tanker-depth draft
         (211234568, 14.5,    2.3500, 51.9000)   -- same draft, Dover Strait: suspect
)
SELECT v.mmsi, v.draft_m, d.band_code, d.band_min_m, d.band_max_m,
       CASE WHEN -d.band_min_m < v.draft_m THEN 'band too shallow for reported draft: check position'
            ELSE 'band depth is consistent with the reported draft' END AS screen
FROM vessels v
JOIN read_parquet('{url}') d
  ON ST_Intersects(d.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Count distinct shoal-water area within 50 km of a point, using the subdivided companion so the
join does not read one enormous multipart geometry:

```sql
INSTALL spatial; LOAD spatial;
WITH pt AS (SELECT ST_Point(2.35, 51.90) AS g, ST_Transform(ST_Point(2.35, 51.90), 'OGC:CRS84', 'EPSG:6933') AS g6933)
SELECT round(sum(ST_Area(ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933'))) / 1e6, 1) AS shoal_km2_within_50km
FROM read_parquet('{sub_url}') s, pt
WHERE s.shoal
  AND ST_DWithin(ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933'), pt.g6933, 50000);
```

## Related collections

- {dc.input_link(GEBCO, 'AGENTS.md')}: the sole input and the place to sample an exact elevation
  rather than a band.
- `derived/distance-fields` (not yet built) carries a `depth_m` band at a coarser 0.02 degree
  resolution; use this collection instead when a legend-bearing polygon, rather than a raster
  sample, is what the join needs.

## How this file was built

`tools/collections/build_depth-bands.py` runs the five-step pipeline in the module docstring:
`gdalwarp -r average` to 1/120 degree, `gdal_calc.py` to classify, `gdal_sieve.py -st
{SIEVE_PIXELS}`, a per-{TILE_DEG}-degree-tile `gdal_polygonize.py` ({raster_tiles_n} tiles,
{raster_tiles_kept} with at least one feature, {raster_tiles_seconds:,.0f}s), then DuckDB to
validate, simplify, explode, filter and write GeoParquet 2.0 with `gpio sort hilbert
--add-bbox --geoparquet-version 2.0 --compression zstd`. The license class is computed by
`tools/derived_common.py` from the input and checked against the registry entry. Tiles:

```
{tiles['command']}
```

Largest tile {tiles['max_tile_bytes']:,} bytes, z0 tile {tiles['z0_bytes']:,} bytes, zooms
z{tiles['zmin']}-z{tiles['zmax']}, max zoom capped at 10 because a band boundary generalized to
~1 km has nothing more to show past that. z0 holds {tiles['z0_features']:,} of the
{f['kept_n']:,} rows, z2 {tiles['z2_features']:,}, z4 {tiles['z4_features']:,}, and
z{tiles['zmax']} carries {tiles['zmax_features']:,} distinct `band_id` values.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-raster", action="store_true", help="reuse an already-built raster/tiles")
    ap.add_argument("--skip-tiles", action="store_true", help="skip the PMTiles build")
    args = ap.parse_args()
    dc.check_license_class(ID, INPUTS)

    raster = build_raster()
    tilevec = build_tiles_vector()
    f = build_vector(tilevec["files"], raster["deep_min"])
    f["prov"] = dc.input_provenance(INPUTS)

    global f_derived_at, raster_tiles_n, raster_tiles_kept, raster_tiles_seconds
    f_derived_at = f["prov"]["derived_at"]
    raster_tiles_n = tilevec["n_tiles"]
    raster_tiles_kept = tilevec["kept"]
    raster_tiles_seconds = tilevec["seconds"]

    tiles = (build_pmtiles() if not args.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 10, "z0_bytes": 0,
                   "max_tile_bytes": 0, "z0_features": 0, "z2_features": 0,
                   "z4_features": 0, "zmax_features": 0})
    write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS(f, raster)]
    prov = f["prov"]
    license_class = dc.check_license_class(ID, INPUTS)
    dc.finish(
        ID, title="Polygonized isobath bands from GEBCO (derived)",
        description=description(f),
        keywords=["bathymetry", "depth", "isobath", "gebco", "derived", "draft feasibility",
                  "vessel context", "shoal water"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles, raster),
        agents=agents_md(f, tiles, raster), parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(prov["derived_at"], prov["derived_at"]),  # derived_at is a full ISO instant
        row_count=f["kept_n"],
        data_title="Depth bands, GeoParquet (one polygon part per band region)",
        pmtiles_title=f"Depth bands, PMTiles (layer: {ID})",
        extra_assets=dict([mc.data_asset(
            SUBDIV, "Depth bands, subdivided companion GeoParquet (~256 vertices per part)",
            row_count=f["sub_n"], key="depth-bands-subdivided",
            description="Large band polygons split into ~256-vertex parts with the same key "
                        "columns plus part_index, so a point-in-polygon join over millions of "
                        "AIS positions stays fast. Use the main table unless the join is at "
                        "that scale.")]),
        extra_fields={"maritime:inputs": prov["inputs"],
                      "maritime:input_versions": prov["input_versions"],
                      "maritime:derived_at": prov["derived_at"],
                      "maritime:gebco_version": GEBCO_VERSION,
                      "maritime:license_class_computed": license_class})
    log(f"{f['kept_n']:,} rows ({f['sub_n']:,} subdivided), "
        f"{raster_tiles_kept}/{raster_tiles_n} tiles held features, "
        f"raster pixels by class: {raster['px_by_class']}")
    return 0


def COLUMNS(f, raster) -> list[tuple[str, str, str]]:
    return [
        ("band_id", "int64",
         "Derived. A surrogate row key, stable only within this build: rebuilding reassigns it."),
        ("band_code", "string",
         "Derived. One of " + ", ".join(f"`{c}`" for c in BAND_CODES) + ". The elevation band "
         "this polygon falls in, from the fixed edges 0 / -10 / -20 / -50 / -200 / -1000 / "
         "-4000 m; `deep` is everything below -4000 m."),
        ("band_min_m", "double",
         "Derived. The band's lower elevation bound, metres, positive up (so negative is "
         "depth). Fixed for every band except `deep`, whose `band_min_m` is the averaged "
         f"grid's own observed minimum ({raster['deep_min']:,.0f} m in this build), not a "
         "constant: it can shift slightly on a future GEBCO release."),
        ("band_max_m", "double",
         "Derived. The band's upper elevation bound, metres, positive up. Fixed for every "
         "band, including `deep` (-4000 m)."),
        ("shoal", "boolean",
         "Derived. `band_max_m > -20`: true for `0_10` and `10_20`, false for every deeper "
         "band. The grounding-and-anchoring flag the design fixes at 20 m."),
        ("area_km2", "double",
         "Derived. This polygon part's area, measured by transforming to EPSG:6933 (the "
         "group's equal-area metric CRS) and dividing by 1e6. Every row is >= "
         f"{MIN_AREA_KM2:.0f} km2; smaller parts were dropped as slivers during the build."),
        ("gebco_version", "string",
         f"Derived. The input GEBCO release string pinned at build time: `{GEBCO_VERSION}`. "
         "The same value for every row in one build; changes only when the collection is "
         "rebuilt against a newer GEBCO release."),
        ("derived_at", "string",
         "Derived. The ISO date this build ran, so a reader can tell which GEBCO snapshot a "
         "row traces to without cross-referencing `collection.json`."),
        ("geometry", "geometry",
         "Polygon (WKB, OGC:CRS84). Always a single `POLYGON`, never `MULTIPOLYGON`: the "
         "raster step's multi-part regions are exploded with `ST_Dump` before the area "
         "filter runs, so one row is always one simple polygon."),
        ("bbox", "struct",
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
    ]


if __name__ == "__main__":
    raise SystemExit(main())
