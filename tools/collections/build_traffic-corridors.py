#!/usr/bin/env python3
"""Build `derived/traffic-corridors`: vectorized global shipping corridors.

    python tools/collections/build_traffic-corridors.py [--skip-raster] [--skip-tiles]

Reads the six COGs this catalog already publishes for

  shipping-traffic/worldbank-shipping-traffic-density  (CC BY 4.0, the only input)

and, only as a computational mask (not a licensing input; see "Design rules" in
docs/research/derived-collections.md), the COG for

  coast-bathymetry/gebco-2025-grid

to write

  staging/publish/shipping-traffic/traffic-corridors/traffic-corridors.{parquet,pmtiles}
  staging/publish/shipping-traffic/traffic-corridors/traffic-corridors-subdivided.parquet
  catalog/derived/traffic-corridors/{collection.json,README.md,AGENTS.md,styles/*.json}

Pipeline (docs/research/derived-collections.md section 1, "Build"):

  1. The six World Bank density GeoTIFFs already share one 0.005 degree grid
     (verified at build time, not re-warped: see `verify_common_grid`).
     GEBCO is warped with `gdalwarp -r average` onto that same grid, then
     `gdal_calc.py` reclassifies it into a Byte water mask (1 = elevation < 0).
  2. Per layer: `gdal_calc.py` builds a float32 "masked log" raster,
     `log10(density + 1)` where the water mask is 1 and the density is not the
     published NoData sentinel, else -1 (excluded). `gdal.Band.GetHistogram`
     (exact, not approximate) over that raster gives p90 / p99 / p99.9 in log
     space in one C-level pass; converting back with `10**x - 1` gives the raw
     thresholds. Both are stored. The intermediate masked-log raster is deleted
     once the thresholds are read off.
  3. `gdal_calc.py` reclassifies the ORIGINAL density raster (not the masked-
     log one) into a 3-class Byte raster with those raw thresholds, then
     `gdal_sieve.py -st 16` merges any contiguous region under 16 pixels into
     its largest neighbour.
  4. `gdal_polygonize.py` runs PER TILE (6000x6000 px, ~30x30 degrees), the
     same reason and pattern as `build_depth-bands.py`'s per-tile polygonize:
     a whole-globe polygonize at 0.005 degrees is unbounded in time and memory
     near busy coasts, and every tile edge landing on a multiple of 30 degrees
     makes the antimeridian split free.
  5. DuckDB over every tile's vectors, per layer: ST_MakeValid,
     ST_SimplifyPreserveTopology(geom, 0.002) in degrees (the design's own
     figure, not transformed to an equal-area CRS first), drop simplified
     fragments under 5 km^2 (measured in EPSG:6933, the group's equal-area
     metric CRS), THEN union by (vessel_class, density_band) so adjoining
     fragments - including across a tile seam - merge into one corridor,
     THEN explode the union back into single-polygon parts and assign
     corridor_id. Finally write GeoParquet 2.0 plus an ST_Subdivide companion.

No input is downloaded: if either source collection is stale, rebuild it
first. Every stage below is checkpointed to a file under
staging/tmp/traffic-corridors/ so a killed run resumes instead of restarting;
`raster_ok` / `vector_ok` detect and discard a truncated file from a previous
kill before recomputing it.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import derived_common as dc  # noqa: E402
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402
from fisheries_subdivide import MAX_VERTICES  # noqa: E402

ID = "traffic-corridors"
WB = "worldbank-shipping-traffic-density"
GEBCO = "gebco-2025-grid"
INPUTS = [WB]  # GEBCO is a computational mask only, never a licensing input (design rules)

WB_DIR = mc.publish_dir(WB)
GEBCO_COG = mc.publish_dir(GEBCO) / "gebco-2025-elevation.tif"

OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
TILES_DIR = TMP / "tiles"

ATTRIBUTION = mc.entry(ID)["attribution"]
DESIGN = f"{mc.REPO}/blob/main/docs/research/derived-collections.md"

# vessel_class -> the published WB GeoTIFF filename. Confirmed identical grid
# across all six files (verify_common_grid): origin (-179.995311275, 85.002648),
# pixel size 0.005 deg, 71999 x 33998, Int32, NoData 2147483647.
LAYERS = [
    ("all", "worldbank-ship-density-all.tif"),
    ("commercial", "worldbank-ship-density-commercial.tif"),
    ("fishing", "worldbank-ship-density-fishing.tif"),
    ("oil_gas", "worldbank-ship-density-oil-and-gas.tif"),
    ("passenger", "worldbank-ship-density-passenger.tif"),
    ("leisure", "worldbank-ship-density-leisure.tif"),
]
VESSEL_CLASSES = [v for v, _ in LAYERS]
NODATA = 2147483647
WIDTH, HEIGHT = 71999, 33998

# The three density bands, in the design's own words and percentile edges.
BANDS = [("high", 0.90, "90"), ("very_high", 0.99, "99"), ("core", 0.999, "99.9")]
BAND_CODES = [b[0] for b in BANDS]


def effective_bands(th: dict) -> dict[str, int]:
    """Band bounds for classification and for the published rows: each raw
    percentile threshold, floored at 1.

    A sparse layer puts a percentile at 0. Most water cells see no fishing,
    leisure, passenger or oil_gas traffic at all, so p90 of those layers is 0,
    and for oil_gas even p99.9 is 0. A band bound of 0 admits every
    zero-density ocean cell, and the union of such a band is a world-covering
    polygon. A cell with no recorded traffic is never part of a corridor, so
    every bound starts at 1. A band whose floored bounds are empty (for
    example fishing high, [1, 1)) classifies no cells and publishes no rows.
    The thresholds JSON keeps the unfloored percentile values.
    """
    return {code: max(1, th["bands"][code]["raw_threshold"]) for code in BAND_CODES}
SIEVE_PIXELS = 16              # design: "gdal_sieve -st 16"
MIN_AREA_KM2 = 5.0              # design: "drop parts < 5 km2"
SIMPLIFY_DEG = 0.002             # design: "SimplifyPreserveTopology 0.002" (plain degrees)
EQUAL_AREA = "EPSG:6933"         # group's metric CRS (design rules), for area only
TILE_PX = 6000                   # ~30 degrees/tile at 0.005 deg; matches build_depth-bands.py
LOG_NBUCKETS = 200_000            # histogram resolution in log10 space: ~4e-5 decade/bucket

MASK_TIF = TMP / "water_mask.tif"
GEBCO_WARPED_TIF = TMP / "gebco_warped.tif"


def log(msg):
    mc.log(ID, msg)


def wb_tif(layer_file: str) -> Path:
    return WB_DIR / layer_file


# ---------------------------------------------------------------------------
# Resume safety: detect a truncated file left by a killed run.
#
# A kill (session restart, OOM) lands mid-write, not between steps: a GDAL CLI
# tool writing straight to a checkpoint path can leave a file there whose
# header is intact (gdalinfo opens it fine) but whose pixel data is a
# nodata-filled placeholder the incremental TIFF writer had not yet
# overwritten - `raster_ok`'s gdalinfo check alone cannot tell that apart from
# a real, finished file. `atomic_run` is the actual fix: every GDAL step below
# writes to a `.part` sibling and the Python side only renames it onto the
# checkpoint path after the subprocess exits 0, so a kill never leaves a
# plausible-looking checkpoint, only an absent one (or a `.part` this process
# does not look at) that the next run rebuilds from scratch. `raster_ok` stays
# as a second line of defence for files written before this fix landed.
# ---------------------------------------------------------------------------
def raster_ok(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    p = subprocess.run(["gdalinfo", str(path)], capture_output=True, text=True)
    return p.returncode == 0 and "Driver:" in p.stdout


def atomic_run(cmd: list, out_path: Path) -> None:
    """Run `cmd`, writing to a `.part` sibling of `out_path`, then rename onto it.

    `cmd` must contain `str(out_path)` exactly once (the output argument); it is
    swapped for the temp path before running. The rename only happens after `mc.run`
    confirms the subprocess exited 0, so a kill mid-write leaves the `.part` file
    behind (ignored by every checkpoint check here) and no file at `out_path` at all,
    never a corrupt-but-present one.
    """
    # ".part" sits before the suffix (foo.part.tif, not foo.tif.part): several of the
    # GDAL CLI tools below guess their output format from the final extension, and a
    # trailing ".part" breaks that guess.
    tmp = out_path.with_name(out_path.stem + ".part" + out_path.suffix)
    tmp.unlink(missing_ok=True)
    target = str(out_path)
    swapped = [str(tmp) if str(c) == target else c for c in cmd]
    if target not in [str(c) for c in cmd]:
        raise ValueError(f"atomic_run: {target!r} does not appear in {cmd}")
    mc.run(swapped)
    tmp.replace(out_path)


def vector_ok(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    p = subprocess.run(["ogrinfo", "-al", "-so", str(path)], capture_output=True, text=True)
    return p.returncode == 0


def discard_if_bad(path: Path, ok) -> None:
    if path.exists() and not ok(path):
        log(f"discarding truncated file from a previous run: {path.name}")
        path.unlink()


# ---------------------------------------------------------------------------
# Step 0: verify the six WB layers really share one grid (no re-warp needed)
# ---------------------------------------------------------------------------
def verify_common_grid() -> dict:
    ref = None
    for _vclass, fname in LAYERS:
        p = wb_tif(fname)
        if not p.exists():
            raise SystemExit(f"input {WB} is not built: {p} is missing. "
                             f"Run tools/collections/build_{WB}.py first.")
        info = mc.gdal_info(p, stats=False)
        gt = info["geoTransform"]
        size = info["size"]
        band0 = info["bands"][0]
        key = (round(gt[0], 9), round(gt[3], 9), round(gt[1], 9), round(gt[5], 9),
               tuple(size), band0["type"])
        if ref is None:
            ref = key
        elif key != ref:
            raise SystemExit(f"{fname} is not on the common grid: {key} != {ref}")
    if not GEBCO_COG.exists():
        raise SystemExit(f"input {GEBCO} is not built: {GEBCO_COG} is missing. "
                         f"Run tools/collections/build_{GEBCO}.py first.")
    xmin, ymax = ref[0], ref[1]
    pw, ph = ref[2], ref[3]
    sx, sy = ref[4]
    if (sx, sy) != (WIDTH, HEIGHT):
        raise SystemExit(f"WB grid is {sx}x{sy}, expected {WIDTH}x{HEIGHT}")
    xmax = xmin + sx * pw
    ymin = ymax + sy * ph
    log(f"verified all six WB layers share one grid: {sx}x{sy}, "
        f"origin ({xmin:.9f}, {ymax:.9f}), pixel {pw}, {ref[5]}; no re-warp needed")
    return {"xmin": xmin, "ymin": ymin, "xmax": xmax, "ymax": ymax, "width": sx, "height": sy}


# ---------------------------------------------------------------------------
# Step 1: GEBCO -> water mask on the WB grid
# ---------------------------------------------------------------------------
def build_water_mask(grid: dict) -> None:
    discard_if_bad(GEBCO_WARPED_TIF, raster_ok)
    discard_if_bad(MASK_TIF, raster_ok)
    TMP.mkdir(parents=True, exist_ok=True)
    if MASK_TIF.exists():
        return  # the warped GEBCO is scratch; the mask is the checkpoint
    if not GEBCO_WARPED_TIF.exists():
        log("gdalwarp -r average: GEBCO 15 arcsec -> the WB 0.005 deg grid")
        atomic_run(["gdalwarp", "-r", "average",
               "-te", str(grid["xmin"]), str(grid["ymin"]), str(grid["xmax"]), str(grid["ymax"]),
               "-ts", str(grid["width"]), str(grid["height"]),
               "-t_srs", "EPSG:4326", "-ot", "Int16",
               "-co", "COMPRESS=DEFLATE", "-co", "TILED=YES", "-co", "BIGTIFF=IF_SAFER",
               "-multi", "-wo", "NUM_THREADS=ALL_CPUS", "--config", "GDAL_CACHEMAX", "2048",
               "-overwrite", str(GEBCO_COG), str(GEBCO_WARPED_TIF)], GEBCO_WARPED_TIF)
    if not MASK_TIF.exists():
        log("gdal_calc.py: water mask (GEBCO elevation < 0)")
        atomic_run(["gdal_calc.py", "-A", str(GEBCO_WARPED_TIF), "--outfile", str(MASK_TIF),
               "--type", "Byte", "--overwrite",
               "--co", "COMPRESS=DEFLATE", "--co", "TILED=YES",
               "--calc", "(A<0)"], MASK_TIF)
    GEBCO_WARPED_TIF.unlink(missing_ok=True)  # scratch only; the mask is what later steps need


# ---------------------------------------------------------------------------
# Step 2: per-layer percentile thresholds, over water cells only
# ---------------------------------------------------------------------------
def compute_thresholds(vclass: str, density_tif: Path) -> dict:
    cache = TMP / f"{vclass}-thresholds.json"
    if cache.exists():
        try:
            return json.loads(cache.read_text())
        except json.JSONDecodeError:
            cache.unlink()

    masked_log = TMP / f"{vclass}-masked-log.tif"
    discard_if_bad(masked_log, raster_ok)
    if not masked_log.exists():
        # valid = water (B==1) AND not the published NoData sentinel (comfortably bounded
        # below it: the largest attested value in any layer is 65,468,393). masked =
        # log10(A+1) where valid, else -1 (excluded by GetHistogram's [0, 8] range below).
        # A*(valid) before the +1/log10 keeps the arithmetic inside Int32 range when A is
        # the published NoData sentinel (2147483647): adding 1 to that directly overflows
        # to a negative Int32 and log10() of it is nan, and nan*0 is nan, not 0 - so the
        # zeroing has to happen before log10 is ever called on the sentinel, not after.
        valid = "((B==1)*(A<2000000000))"
        calc = f"(log10((A*{valid})+1)*{valid}) - (1-{valid})"
        log(f"gdal_calc.py: {vclass} masked log10(density+1) over water cells")
        atomic_run(["gdal_calc.py", "-A", str(density_tif), "-B", str(MASK_TIF),
               "--outfile", str(masked_log), "--type", "Float32", "--NoDataValue", "-1",
               "--overwrite", "--co", "COMPRESS=DEFLATE", "--co", "TILED=YES",
               "--calc", calc], masked_log)

    from osgeo import gdal

    gdal.UseExceptions()
    t0 = time.time()
    ds = gdal.Open(str(masked_log))
    band = ds.GetRasterBand(1)
    hist = band.GetHistogram(0.0, 8.0, LOG_NBUCKETS, include_out_of_range=False, approx_ok=False)
    ds = None
    total = sum(hist)
    binwidth = 8.0 / LOG_NBUCKETS
    cum = 0
    log_thresholds = {}
    pct_target = {code: p * total for code, p, _ in BANDS}
    highest_nonempty = 0
    for i, c in enumerate(hist):
        if c:
            highest_nonempty = i
        cum += c
        for code, _p, _ in BANDS:
            if code not in log_thresholds and cum >= pct_target[code]:
                log_thresholds[code] = (i + 0.5) * binwidth
    for code, _p, _ in BANDS:
        log_thresholds.setdefault(code, (highest_nonempty + 0.5) * binwidth)
    max_log = (highest_nonempty + 0.5) * binwidth
    out = {
        "water_cells": total,
        "seconds": round(time.time() - t0, 1),
        "max_raw": round(10 ** max_log - 1),
        "bands": {
            code: {
                "pct_threshold": label,
                "log_threshold": log_thresholds[code],
                "raw_threshold": round(10 ** log_thresholds[code] - 1),
            }
            for code, _p, label in BANDS
        },
    }
    cache.write_text(json.dumps(out, indent=2))
    masked_log.unlink(missing_ok=True)
    log(f"{vclass}: thresholds p90={out['bands']['high']['raw_threshold']:,} "
        f"p99={out['bands']['very_high']['raw_threshold']:,} "
        f"p99.9={out['bands']['core']['raw_threshold']:,} max={out['max_raw']:,} "
        f"over {total:,} water cells ({out['seconds']}s)")
    return out


# ---------------------------------------------------------------------------
# Step 3: classify (raw thresholds, on the original density raster) + sieve
# ---------------------------------------------------------------------------
def classify_and_sieve(vclass: str, density_tif: Path, thresholds: dict) -> Path:
    class_tif = TMP / f"{vclass}-class.tif"
    sieved_tif = TMP / f"{vclass}-sieved.tif"
    discard_if_bad(class_tif, raster_ok)
    discard_if_bad(sieved_tif, raster_ok)

    eff = effective_bands(thresholds)
    p90, p99, p999 = eff["high"], eff["very_high"], eff["core"]
    if not class_tif.exists():
        # A<NODATA excludes the published sentinel from every class (background), the
        # same guard compute_thresholds uses, even though the WB layers themselves carry
        # no NoData pixel in practice (STATISTICS_VALID_PERCENT=100, attested in the
        # registry): a build must not silently misclassify the sentinel as "core" if a
        # future WB release ever does carry one.
        not_nodata = f"(A<{NODATA})"
        calc = (f"({not_nodata})*(1*((A>={p90})*(A<{p99})) + 2*((A>={p99})*(A<{p999})) "
               f"+ 3*(A>={p999}))")
        log(f"gdal_calc.py: {vclass} classify (p90={p90:,} p99={p99:,} p99.9={p999:,})")
        atomic_run(["gdal_calc.py", "-A", str(density_tif), "--outfile", str(class_tif),
               "--type", "Byte", "--NoDataValue", "0", "--overwrite",
               "--co", "COMPRESS=DEFLATE", "--co", "TILED=YES", "--calc", calc], class_tif)
    if not sieved_tif.exists():
        log(f"gdal_sieve.py -st {SIEVE_PIXELS}: {vclass}")
        # gdal_edit.py runs on the .part file, before the rename: the nodata tag it
        # sets is part of what makes sieved_tif a finished checkpoint, so a kill between
        # the sieve and the edit must not leave a file at the final path either.
        part = sieved_tif.with_name(sieved_tif.stem + ".part" + sieved_tif.suffix)
        part.unlink(missing_ok=True)
        mc.run(["gdal_sieve.py", "-q", "-st", str(SIEVE_PIXELS), "-of", "GTiff",
               str(class_tif), str(part)])
        mc.run(["gdal_edit.py", "-a_nodata", "0", str(part)])
        part.replace(sieved_tif)
    return sieved_tif


# ---------------------------------------------------------------------------
# Step 4: per-tile polygonize
# ---------------------------------------------------------------------------
def tile_windows():
    nx = math.ceil(WIDTH / TILE_PX)
    ny = math.ceil(HEIGHT / TILE_PX)
    for ty in range(ny):
        for tx in range(nx):
            xoff, yoff = tx * TILE_PX, ty * TILE_PX
            xsize = min(TILE_PX, WIDTH - xoff)
            ysize = min(TILE_PX, HEIGHT - yoff)
            yield tx, ty, xoff, yoff, xsize, ysize


def polygonize_layer(vclass: str, sieved_tif: Path) -> dict:
    tiles_dir = TILES_DIR / vclass
    tiles_dir.mkdir(parents=True, exist_ok=True)
    windows = list(tile_windows())
    kept: list[Path] = []
    empty = 0
    t0 = time.time()
    for i, (tx, ty, xoff, yoff, xsize, ysize) in enumerate(windows):
        tile_tif = tiles_dir / f"tile_{tx:02d}_{ty:02d}.tif"
        tile_vec = tiles_dir / f"tile_{tx:02d}_{ty:02d}.fgb"
        discard_if_bad(tile_vec, vector_ok)
        if not tile_vec.exists():
            discard_if_bad(tile_tif, raster_ok)
            if not tile_tif.exists():
                atomic_run(["gdal_translate", "-q", "-srcwin", str(xoff), str(yoff),
                           str(xsize), str(ysize), str(sieved_tif), str(tile_tif)], tile_tif)
            vec_part = tile_vec.with_name(tile_vec.stem + ".part" + tile_vec.suffix)
            vec_part.unlink(missing_ok=True)
            mc.run(["gdal_polygonize.py", "-q", str(tile_tif), "-f", "FlatGeobuf",
                   str(vec_part), f"tile_{tx:02d}_{ty:02d}", "dn"])
            vec_part.replace(tile_vec)
            tile_tif.unlink(missing_ok=True)
        n = int(subprocess.run(["ogrinfo", "-al", "-so", str(tile_vec)],
                               check=True, capture_output=True, text=True
                               ).stdout.split("Feature Count: ")[1].split()[0])
        if n:
            kept.append(tile_vec)
        else:
            empty += 1
            tile_vec.unlink()
        if (i + 1) % 18 == 0 or i + 1 == len(windows):
            log(f"  {vclass}: tiles {i + 1}/{len(windows)}: {len(kept)} with features, "
                f"{empty} empty, {time.time() - t0:,.0f}s elapsed")
    return {"n_tiles": len(windows), "kept": len(kept), "empty": empty, "files": kept,
           "seconds": time.time() - t0}


# ---------------------------------------------------------------------------
# Step 5: DuckDB finish: validate, simplify, filter, union, explode, id, companion
# ---------------------------------------------------------------------------
def band_sql_from_dn(expr: str) -> str:
    whens = " ".join(f"WHEN {i + 1} THEN '{code}'" for i, code in enumerate(BAND_CODES))
    return f"CASE {expr} {whens} END"


def union_group(vclass: str, band: str) -> int:
    """Union one (vessel_class, density_band) group of the fragments checkpoint.

    Runs as a child process (--union-group) and writes the group's exploded polygons
    as WKB to TMP/parts_<vclass>_<band>.parquet, with one progress line on stdout.

    Candidate pairs for the merge come from bounding boxes alone, with no exact
    intersects test. A component that over-merges disjoint polygons still explodes
    back to the same parts after the union, and the exact tests against the largest
    fragments (hundreds of thousands of vertices) were the slowest step of the whole
    build: 33 hours for the biggest group, against minutes for the union itself.
    """
    import duckdb
    import numpy as np
    import shapely
    from shapely.strtree import STRtree

    frag_glob = TMP / "fragments_*.parquet"
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{TMP.as_posix()}'")
    # 8 GB, not the parent's 5: a merged corridor network can be one geometry of
    # several hundred MB, and the COPY below must pin blocks that size. The child
    # is alone in its process and exits right after the COPY, so the memory comes
    # back to the OS. preserve_insertion_order=false keeps the COPY from buffering
    # the whole table to preserve an order nothing depends on.
    con.execute("SET memory_limit='8GB'")
    con.execute("SET preserve_insertion_order=false")
    con.execute("SET threads=1")
    rows = con.execute(
        f"""SELECT pct_threshold, min_density, max_density, source_layer, geom_wkb
            FROM read_parquet('{frag_glob.as_posix()}')
            WHERE vessel_class = ? AND density_band = ?""", [vclass, band]).fetchall()
    meta = rows[0][:4]
    geoms = shapely.from_wkb([r[4] for r in rows])
    del rows
    n = len(geoms)
    tree = STRtree(geoms)
    left, right = tree.query(geoms)
    del tree
    parent = np.arange(n)

    def find(a: int) -> int:
        root = a
        while parent[root] != root:
            root = parent[root]
        while parent[a] != root:
            parent[a], a = root, parent[a]
        return root

    for a, b in zip(left.tolist(), right.tolist()):
        if a < b:
            parent[find(a)] = find(b)
    del left, right
    comps: dict[int, list[int]] = {}
    for idx in range(n):
        comps.setdefault(find(idx), []).append(idx)
    out: list = []
    for members in comps.values():
        g = geoms[members[0]] if len(members) == 1 else shapely.union_all(geoms[members])
        out.extend(shapely.get_parts(g))
    con.execute("""
        CREATE TABLE gparts (
            vessel_class VARCHAR, density_band VARCHAR, pct_threshold VARCHAR,
            min_density BIGINT, max_density BIGINT, source_layer VARCHAR, geom_wkb BLOB
        )
    """)
    con.executemany("INSERT INTO gparts VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(vclass, band, *meta, shapely.to_wkb(g)) for g in out])
    n_comps, n_parts = len(comps), len(out)
    del geoms, comps, out  # the COPY below needs the memory more than Python does
    gp = TMP / f"parts_{vclass}_{band}.parquet"
    part = gp.with_name(gp.name + ".part")
    part.unlink(missing_ok=True)
    con.execute(f"COPY gparts TO '{part.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    part.replace(gp)
    print(f"{n:,} fragments -> {n_comps:,} corridors, {n_parts:,} parts")
    return 0


def build_vector(per_layer_tiles: dict[str, list[Path]], per_layer_thresholds: dict[str, dict],
                 derived_at: str) -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET enable_progress_bar=false")
    con.execute(f"SET temp_directory='{TMP.as_posix()}'")
    # This machine runs several other agents and apps alongside this build (18 GB total
    # RAM, often under 100 MB free). A conservative memory_limit makes DuckDB spill to
    # temp_directory on purpose, instead of growing until the kernel's OOM killer ends
    # the process with no Python traceback - which is what happened twice at this exact
    # stage before this limit and the per-group union loop below were added.
    con.execute("SET memory_limit='5GB'")
    con.execute("SET threads=1")
    con.execute("INSTALL spatial; LOAD spatial;")
    q = lambda sql: con.execute(sql).fetchall()

    per_layer_sql: list[tuple[str, str]] = []
    for vclass, _fname in LAYERS:
        files = per_layer_tiles[vclass]
        th = per_layer_thresholds[vclass]
        if not files:
            continue
        union_sql = "\nUNION ALL\n".join(
            f"SELECT dn, geom FROM ST_Read('{p.as_posix()}')" for p in files)
        band_case = band_sql_from_dn("dn")
        pct_case = " ".join(f"WHEN '{code}' THEN '{label}'" for code, _p, label in BANDS)
        # min_density/max_density: the band's own global threshold bounds for this layer
        # (not a per-polygon statistic), floored at 1 like the classification
        # (effective_bands). core's max is the layer's observed water-cell max.
        eff = effective_bands(th)
        min_case = " ".join(f"WHEN '{code}' THEN {eff[code]}" for code in BAND_CODES)
        max_by_code = {
            "high": eff["very_high"],
            "very_high": eff["core"],
            "core": th["max_raw"],
        }
        max_case = " ".join(f"WHEN '{code}' THEN {max_by_code[code]}" for code in BAND_CODES)
        per_layer_sql.append((vclass, f"""
        SELECT '{vclass}' AS vessel_class,
               {band_case} AS density_band,
               CASE {band_case} {pct_case} END AS pct_threshold,
               CASE {band_case} {min_case} END AS min_density,
               CASE {band_case} {max_case} END AS max_density,
               '{mc.coll_path(WB)}' AS source_layer,
               geom
        FROM ({union_sql})
        WHERE dn BETWEEN 1 AND 3
        """))
    # The raw count is a scalar-only pass: count(*) never materializes the geometries
    # it counts. An earlier, three-materialized-table version of the simplify below
    # (raw, then simplified, then the area-filtered fragments, each its own persisted
    # table) OOM-killed the build at this scale; one streaming statement is the fix,
    # not a bigger machine.
    # One fragments checkpoint per layer (fragments_<vclass>.parquet, with the raw
    # feature count in fragments_<vclass>.meta.json). The simplify pass over a dense
    # layer's raw polygons takes hours, so a redo of one layer must not repeat the
    # other five. A checkpoint without its meta sidecar keeps its rows and recounts.
    # derived_at comes from the current run, not from a checkpoint.
    frag_pqs: list[Path] = []
    raw_n = 0
    for vclass, layer_sql in per_layer_sql:
        fp = TMP / f"fragments_{vclass}.parquet"
        meta = TMP / f"fragments_{vclass}.meta.json"
        frag_pqs.append(fp)
        if fp.exists():
            if meta.exists():
                raw_n += json.loads(meta.read_text())["raw_n"]
                log(f"  fragments {vclass}: checkpoint exists")
            else:
                n = con.execute(f"SELECT count(*) FROM ({layer_sql})").fetchone()[0]
                meta.write_text(json.dumps({"raw_n": n}))
                raw_n += n
                log(f"  fragments {vclass}: checkpoint exists, recounted {n:,} raw features")
            continue
        n = con.execute(f"SELECT count(*) FROM ({layer_sql})").fetchone()[0]
        # Validate and simplify at the design's own tolerance, in plain degrees (design
        # rules single out buffers, not this simplify, for the equal-area CRS
        # requirement). The area filter sits in the SAME COPY statement as the
        # make-valid/simplify step, so DuckDB streams and discards the >99% of rows
        # that are slivers batch by batch instead of materializing them.
        part = fp.with_name(fp.name + ".part")
        part.unlink(missing_ok=True)
        t0 = time.time()
        con.execute(f"""
            COPY (
                WITH simplified AS (
                    SELECT vessel_class, density_band, pct_threshold, min_density,
                           max_density, source_layer,
                           ST_SimplifyPreserveTopology(ST_MakeValid(geom), {SIMPLIFY_DEG}) AS geom
                    FROM ({layer_sql})
                )
                SELECT vessel_class, density_band, pct_threshold, min_density, max_density,
                       source_layer, ST_AsWKB(geom) AS geom_wkb,
                       ST_Area(ST_Transform(geom, 'OGC:CRS84', '{EQUAL_AREA}')) / 1e6 AS area_km2
                FROM simplified
                WHERE NOT ST_IsEmpty(geom) AND
                      ST_Area(ST_Transform(geom, 'OGC:CRS84', '{EQUAL_AREA}')) / 1e6 >= {MIN_AREA_KM2}
            ) TO '{part.as_posix()}' (FORMAT parquet, COMPRESSION zstd)
        """)
        part.replace(fp)
        meta.write_text(json.dumps({"raw_n": n}))
        raw_n += n
        log(f"  fragments {vclass}: {n:,} raw features simplified and filtered "
            f"({time.time() - t0:,.0f}s)")
    fp_list = ", ".join(f"'{p.as_posix()}'" for p in frag_pqs)
    con.execute(f"""
        CREATE TABLE fragments AS
        SELECT vessel_class, density_band, pct_threshold, min_density, max_density,
               source_layer, '{derived_at}' AS derived_at,
               ST_GeomFromWKB(geom_wkb) AS geom, area_km2
        FROM read_parquet([{fp_list}])
    """)
    kept_n = q("SELECT count(*) FROM fragments")[0][0]
    log(f"{raw_n:,} raw features -> {kept_n:,} kept (>= {MIN_AREA_KM2:.0f} km2) "
        f"across {len(frag_pqs)} layers")

    # Union by (vessel_class, density_band): merges adjoining fragments, including across
    # a tile seam, into one corridor per group; then explode back into single polygons.
    # fragments already holds only kept (>= MIN_AREA_KM2) rows, so no area filter here.
    #
    # Each group runs in a child process (--union-group) that reads the fragments
    # checkpoint and writes TMP/parts_<group>.parquet. Three reasons, all learned from
    # failed runs on this 18 GB machine:
    #   1. ST_Union_Agg in DuckDB returns the whole group as one multipolygon, which is
    #      one allocation. On the biggest group that is over 2 GiB, more than the memory
    #      limit above, and the single-threaded aggregate ran 33 hours before that wall.
    #   2. A child process returns its memory to the OS when it exits. The parent stays
    #      small while the other groups wait.
    #   3. A finished group is a parquet file on disk, so a crash or a kill repeats only
    #      the group that was running.
    groups = q("SELECT DISTINCT vessel_class, density_band FROM fragments "
              "ORDER BY vessel_class, density_band")
    group_pqs: list[Path] = []
    for i, (vclass, band) in enumerate(groups):
        gp = TMP / f"parts_{vclass}_{band}.parquet"
        group_pqs.append(gp)
        if gp.exists():
            log(f"  union {i + 1}/{len(groups)}: {vclass}/{band} (checkpoint exists)")
            continue
        t0 = time.time()
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                            "--union-group", vclass, band],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"union of {vclass}/{band} failed (rc={r.returncode}):\n"
                               f"{r.stdout}\n{r.stderr}")
        log(f"  union {i + 1}/{len(groups)}: {vclass}/{band} ({r.stdout.strip()}, "
            f"{time.time() - t0:,.0f}s)")
    pq_list = ", ".join(f"'{p.as_posix()}'" for p in group_pqs)
    con.execute(f"""
        CREATE TABLE parts AS
        SELECT vessel_class, density_band, pct_threshold, min_density, max_density,
               source_layer, '{derived_at}' AS derived_at,
               ST_MakeValid(ST_GeomFromWKB(geom_wkb)) AS geom
        FROM read_parquet([{pq_list}])
    """)
    con.execute(f"""
        CREATE TABLE measured AS
        SELECT *, ST_Area(ST_Transform(geom, 'OGC:CRS84', '{EQUAL_AREA}')) / 1e6 AS area_km2
        FROM parts
        WHERE NOT ST_IsEmpty(geom) AND ST_GeometryType(geom) = 'POLYGON'
    """)
    final_n = q("SELECT count(*) FROM measured")[0][0]
    log(f"union by (vessel_class, density_band) -> explode -> {final_n:,} final corridor parts")

    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""
        COPY (
          SELECT vessel_class || ':' || density_band || ':' ||
                 lpad((row_number() OVER (PARTITION BY vessel_class, density_band
                                          ORDER BY ST_XMin(geom), ST_YMin(geom)))::VARCHAR,
                      5, '0') AS corridor_id,
                 vessel_class, density_band, pct_threshold, min_density, max_density,
                 round(area_km2, 3) AS area_km2, source_layer, derived_at,
                 ST_AsWKB(geom) AS geometry
          FROM measured
        ) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, ["corridor_id", "vessel_class", "density_band", "pct_threshold",
                                  "min_density", "max_density", "area_km2", "source_layer",
                                  "derived_at"])

    # Subdivided companion, AGENTS.md "Built for the join": corridors for the busy
    # vessel classes span whole ocean basins after the union step above.
    sub_unsorted = TMP / "sub-unsorted.parquet"
    con.execute(f"""
        COPY (
          SELECT corridor_id, vessel_class, density_band, pct_threshold, min_density,
                 max_density, area_km2, source_layer, derived_at,
                 (d.path[1] - 1)::INTEGER AS part_index,
                 ST_AsWKB(d.geom) AS geometry
          FROM (
            SELECT corridor_id, vessel_class, density_band, pct_threshold, min_density,
                   max_density, area_km2, source_layer, derived_at,
                   UNNEST(ST_Dump(ST_Subdivide(geometry, {MAX_VERTICES}))) AS d
            FROM read_parquet('{PARQUET.as_posix()}')
          )
          WHERE NOT ST_IsEmpty(d.geom)
        ) TO '{sub_unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    log("gpio check (subdivided): " + mc.gpio_sort(sub_unsorted, SUBDIV, row_group_size=2048))
    sub_unsorted.unlink()

    by_class_band = q(f"""SELECT vessel_class, density_band, count(*), round(sum(area_km2))
                         FROM read_parquet('{PARQUET}') GROUP BY 1, 2
                         ORDER BY 1, min(min_density)""")
    bbox = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                 f"FROM '{PARQUET.as_posix()}'")[0])
    sub_n = q(f"SELECT count(*) FROM '{SUBDIV.as_posix()}'")[0][0]
    invalid = q(f"SELECT count(*) FROM read_parquet('{PARQUET}') "
               f"WHERE NOT ST_IsValid(geometry)")[0][0]
    return {"raw_n": raw_n, "kept_n": final_n, "dropped_n": raw_n - final_n,
           "by_class_band": by_class_band, "bbox": bbox, "sub_n": sub_n, "invalid": invalid}


# ---------------------------------------------------------------------------
# Tiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["corridor_id", "vessel_class", "density_band", "pct_threshold",
             "min_density", "max_density", "area_km2"]


def build_pmtiles() -> dict:
    # tylertoo refuses a row whose decoded geometry is over its 64 MiB read-batch
    # limit. The connected global networks for all/high and commercial/high are one
    # polygon of 600-700 MB WKB each. Split only those rows for the tile input, at
    # 1,000,000 vertices a part, so each network becomes about 40 parts and the
    # subdivision seams stay rare. The published parquet keeps the whole polygons.
    import duckdb

    tiles_in = TMP / "tiles-input.parquet"
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute(f"SET temp_directory='{TMP.as_posix()}'")
    con.execute("SET memory_limit='8GB'")
    con.execute("SET preserve_insertion_order=false")
    cols = ", ".join(TILE_PROPS)
    con.execute(f"""
        COPY (
          SELECT {cols}, geometry FROM read_parquet('{PARQUET.as_posix()}')
          WHERE octet_length(ST_AsWKB(geometry)) <= 50_000_000
          UNION ALL
          SELECT {cols}, d.geom AS geometry
          FROM (
            SELECT {cols}, UNNEST(ST_Dump(ST_Subdivide(geometry, 1_000_000))) AS d
            FROM read_parquet('{PARQUET.as_posix()}')
            WHERE octet_length(ST_AsWKB(geometry)) > 50_000_000
          )
        ) TO '{tiles_in.as_posix()}' (FORMAT parquet, COMPRESSION zstd)
    """)
    con.close()
    t = mc.tylertoo(
        tiles_in, PMTILES, layer=ID, name="Shipping corridors",
        description="Vectorized global shipping corridors from the World Bank / IMF shipping "
                    "traffic density rasters, by vessel class and density band - not a legal "
                    "traffic separation scheme",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="10")
    for z in (0, 2, 4):
        t[f"z{z}_features"] = dc.zoom_features(ID, PMTILES, z)
    t["zmax_features"] = dc.zoom_features(ID, PMTILES, t["zmax"], key="corridor_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 {t['z0_features']:,}, z2 {t['z2_features']:,}, z4 {t['z4_features']:,}, "
        f"z{t['zmax']} {t['zmax_features']:,} of the rows")
    return t


# ---------------------------------------------------------------------------
# Styles: shipping-traffic hue family (magenta/fuchsia, #a62c6b), 3 warm stops
# per docs/research/styles-plan.md: default step on density_band, one per
# vessel_class, monochrome. 8 styles total.
# ---------------------------------------------------------------------------
BAND_COLORS = [("high", "#e58fc0"), ("very_high", "#a62c6b"), ("core", "#5e1640")]
VCLASS_TITLES = {"all": "All vessel types", "commercial": "Commercial", "fishing": "Fishing",
                 "oil_gas": "Oil and gas", "passenger": "Passenger", "leisure": "Leisure"}


def write_styles() -> None:
    V = dc.verify_match_branches
    F = lambda colour, **kw: eunat.poly_layers(ID, colour, **kw)

    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    band_colour = mc.match("density_band", V(PARQUET, "density_band", BAND_CODES) and BAND_COLORS)
    s["density-band.json"] = doc("Shipping corridors by density band", F(
        band_colour, layer_id="band"))
    for vclass, _fname in LAYERS:
        fname = f"vessel-class-{vclass.replace('_', '-')}.json"
        s[fname] = doc(f"Shipping corridors: {VCLASS_TITLES[vclass]}", F(
            band_colour, layer_id=f"band-{vclass}",
            flt=["==", ["get", "vessel_class"], vclass]))
    s["monochrome.json"] = doc("Shipping corridors", F(
        dc.SLATE["warm"], layer_id="all", opacity=0.6))
    mc.write_style_files(CDIR, s)


STYLES = [
    {"file": "density-band.json", "default": True, "title": "Density band",
     "description": "Default. `step`/`match` on `density_band`: pale pink `high` (p90), "
                    "magenta `very_high` (p99), dark magenta `core` (p99.9), using the "
                    "shipping-traffic group's own hue family (`#a62c6b`), three warm stops "
                    "as fills, with a real legend the raster this is built from cannot give."},
] + [
    {"file": f"vessel-class-{vclass.replace('_', '-')}.json", "default": False,
     "title": f"Vessel class: {VCLASS_TITLES[vclass]}",
     "description": f"The `density_band` ramp above, filtered to `vessel_class = '{vclass}'` "
                    f"only. {'The busiest, most continuous corridor network.' if vclass == 'all' else 'Shelf-hugging blobs; the other classes draw longer, great-circle threads.' if vclass == 'fishing' else 'Clustered on offshore fields and platforms, not open-water lanes.' if vclass == 'oil_gas' else 'Concentrated on scheduled routes and ferry crossings.' if vclass == 'passenger' else 'Coastal and concentrated near marinas and cruising grounds.' if vclass == 'leisure' else 'Dominated by the container, tanker and bulk-carrier lanes.'}"}
    for vclass, _fname in LAYERS
] + [
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One warm slate colour for every corridor, any class or band. Use it as a "
                    "backdrop under a vessel track layer; it carries no legend, because the "
                    "colour is constant."},
]


# ---------------------------------------------------------------------------
# Docs
# ---------------------------------------------------------------------------
def description(f) -> str:
    by_cb = {(c, b): (n, km2) for c, b, n, km2 in f["by_class_band"]}
    all_total = sum(n for (c, _b), (n, _km2) in by_cb.items() if c == "all")
    return (
        f"{f['kept_n']:,} vectorized shipping corridors, built here from one input in this "
        f"catalog, {dc.input_link(WB)}: six vessel-class density rasters (all, commercial, "
        "fishing, oil and gas, passenger, leisure), each reclassified by its own p90/p99/p99.9 "
        "density thresholds (computed over ocean cells only, masked with GEBCO elevation, and "
        "stored on every row as `pct_threshold`/`min_density`/`max_density`), sieved, "
        "polygonized, simplified and unioned into `vessel_class`, `density_band` "
        f"(high|very_high|core) and `area_km2`. {all_total:,} corridors come from the `all` "
        "layer alone. The name avoids \"lanes\": these are emergent corridors read off six "
        "years of AIS-derived density, not a legal traffic separation scheme. The AIS basis "
        "behind the input is January 2015 to February 2021: this is a historical baseline, "
        "with none of the post-2021 Red Sea diversions or Panama Canal drought restrictions, "
        "not current traffic. Use it to answer whether a vessel position sits on a known "
        "corridor, off-route entirely, or (comparing its reported `vessel_class` against a "
        "cargo ship sitting inside a `fishing` corridor) somewhere its declared type does not "
        "belong. See the [agent guide](AGENTS.md) for the join keys, the exact build pipeline "
        f"and tested queries, and the [design note]({DESIGN}) for why this collection exists."
    )


def readme_body(f, tiles, thresholds: dict[str, dict]) -> str:
    by_cb = {(c, b): (n, km2) for c, b, n, km2 in f["by_class_band"]}
    class_band_tbl = eunat.md_table(
        [(vclass, code, *by_cb.get((vclass, code), (0, 0)))
         for vclass, _f in LAYERS for code in BAND_CODES],
        ("`vessel_class`", "`density_band`", "Rows", "km²"))
    threshold_tbl = eunat.md_table(
        [(vclass, th["bands"]["high"]["raw_threshold"], th["bands"]["very_high"]["raw_threshold"],
          th["bands"]["core"]["raw_threshold"], th["max_raw"], f"{th['water_cells']:,}")
         for vclass, _f in LAYERS for th in [thresholds[vclass]]],
        ("`vessel_class`", "p90 (`high` min)", "p99 (`very_high` min)", "p99.9 (`core` min)",
         "observed max", "water cells"))
    inputs_tbl = dc.inputs_table(INPUTS, {WB: f["raw_n"]})
    versions = dc.input_link(WB) + f": {mc.entry(WB)['release']}"
    gebco_version = mc.entry(GEBCO)["release"]
    return f"""
{description(f)}

## Historical baseline, not current traffic

The World Bank / IMF density rasters this collection vectorizes are built from AIS positions
reported January 2015 to February 2021 ({dc.input_link(WB)} documents this in full). That
window ends nearly five years before this catalog is being built. It carries none of:

- the 2023-2024 Red Sea and Gulf of Aden diversions around the Bab-el-Mandeb Strait, which moved
  most Europe-Asia container traffic around the Cape of Good Hope;
- the 2023-2024 Panama Canal drought transit restrictions, which cut daily transits and pushed
  traffic onto the Suez and Cape routes instead;
- any other rerouting, canal closure, sanction, or new terminal that postdates February 2021.

A corridor here is where ships travelled 2015-2021, generalized and thresholded. It is a
historical baseline for comparison, never a live traffic picture. Every derived product built
from {dc.input_link(WB)} inherits this cut-off, including this one, and this collection is no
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

{inputs_tbl}

The single licensing input is `open`, so this collection is `open`. The class is not typed into
the registry: `tools/derived_common.py` computes it from `inputs` with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md]({mc.REPO}/blob/main/AGENTS.md)), and the builder fails if the computed class and the
registry entry disagree.

`coast-bathymetry/gebco-2025-grid` is read but is not an input in the licensing sense. It
contributes no attribute and no geometry to the output: it is warped onto the World Bank grid
once, at build time, purely to decide which cells are ocean (elevation < 0) so the percentile
thresholds below are computed over water, not over the much larger share of the raster that is
land. If GEBCO were unavailable the thresholds could still be computed over the whole raster;
the result would be noisier near coastlines, not differently licensed. GEBCO's own terms are
themselves not fully reconciled (see `coast-bathymetry/depth-bands` and {dc.input_link(GEBCO)}); this
collection cites it anyway for transparency about how the mask was built:
{mc.citation(GEBCO)} (version pinned: {gebco_version}).

Input version pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)): {versions}. Built at `{f['prov']['derived_at']}`
(`maritime:derived_at`). Rebuild whenever the input World Bank rasters are rebuilt; nothing here
is fetched from a producer directly.

## What a row is

One row per corridor part: a contiguous area of one vessel class's density raster whose value
crossed that class's own p90, p99 or p99.9 threshold, generalized (sieved, simplified, unioned
across tile seams, slivers under {MIN_AREA_KM2:.0f} km2 dropped).

{class_band_tbl}

## Thresholds, computed over water cells only

Each vessel class carries its own thresholds: a layer where almost nothing happens outside a
few shelf fields (`oil_gas`) has a far lower p90 than `all` or `commercial`. Thresholds are
computed over ocean cells only, masked with the warped `{GEBCO}` grid at elevation < 0, in
`log10(density + 1)` space (an exact histogram, not an approximation from a pyramid level), then
converted back with `10**x - 1`. The actual percentile values this build computed (the row
columns `min_density` / `max_density` carry these same bounds, floored at 1 as described
below the table):

{threshold_tbl}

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
{dc.input_link(WB)}'s own README for the arithmetic that shows the magnitudes do not reconcile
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
   exact pass, not approximate, over {LOG_NBUCKETS:,} buckets spanning log10 0-8) gives p90, p99
   and p99.9 in log space in one call; `10**x - 1` converts back to the raw thresholds in the
   table above. This scratch raster is deleted once the thresholds are read off.
4. `gdal_calc.py` reclassifies the original density raster (not the log one) into a 3-class
   Byte raster with those raw thresholds, each floored at 1 so zero-density cells never
   classify, then `gdal_sieve.py -st {SIEVE_PIXELS}` merges any
   contiguous region under {SIEVE_PIXELS} pixels into its largest neighbour.
5. `gdal_polygonize.py` runs per {TILE_PX}x{TILE_PX} pixel tile (~30x30 degrees), the same
   reason `coast-bathymetry/depth-bands` tiles its own polygonize: a whole-globe polygonize at 0.005
   degrees is unbounded in time and memory near busy coasts, and every tile edge lands on a
   round number of degrees, so the antimeridian split AGENTS.md requires falls out for free.
6. DuckDB unions every tile's vectors per vessel class, runs `ST_MakeValid`, simplifies at
   {SIMPLIFY_DEG} degrees (the design's own figure, left in plain degrees; the design rules'
   equal-area requirement is for buffers, not this simplify), drops fragments under
   {MIN_AREA_KM2:.0f} km2 (measured in EPSG:6933, the group's equal-area metric CRS), unions
   the survivors by `(vessel_class, density_band)` so fragments that touch (including across
   a tile seam) merge into one corridor, explodes the union with `ST_Dump` into final single
   polygons, assigns `corridor_id`, and writes GeoParquet 2.0 plus the `{SUBDIV.name}` companion
   (`ST_Subdivide` at {MAX_VERTICES} vertices/part).

From the raw tile polygonize output to the published table: {f['raw_n']:,} raw single-value
regions, unioned and exploded, to the {f['kept_n']:,} rows above. {f['invalid']} rows fail
`ST_IsValid` after the pipeline (0 expected; a nonzero count here is a build bug).

## Quirks and unfit uses

- Not a legal traffic separation scheme, fairway, or any charted feature. Stated repeatedly
  in this README on purpose.
- A historical baseline (2015-2021), not current traffic. Also stated repeatedly on purpose;
  see "Historical baseline, not current traffic" above.
- The density value is a relative index, not a count. See {dc.input_link(WB)}.
- Moving and stationary vessels are mixed in the source raster. An anchorage or a port scores
  as high as a lane; `derived/traffic-corridors` cannot distinguish the two without
  `ports/port-approaches` to subtract known port and anchorage areas.
- Coverage stops at about 85 N / 85 S, the World Bank grid's own limit; no corridor exists,
  or can exist, poleward of that.
- A large corridor spans many parts. The union-then-explode step merges adjoining fragments
  into one corridor per contiguous connected region, but a connected region the size of the whole
  North Atlantic lane network is still one row with a large, complex `geometry`; use the
  `{SUBDIV.name}` companion for a point-in-polygon join at AIS scale.
- This is a convenience, never a replacement. For the raw per-cell density, sample
  {dc.input_link(WB)} directly; this collection answers "which band", not "how dense exactly".

## Fixing the data

Nothing here is fixable directly. An error in the underlying density is an error in
{dc.input_link(WB)}'s own build: see that collection's README for where to report it. An error in
the thresholds, the sieve, the tiling or the union is a bug in
`tools/collections/build_traffic-corridors.py` and belongs in this catalog's
[issue tracker]({mc.REPO}/issues).

## Further reading

- [The design note for the derived group]({DESIGN}), section 1, which specifies this collection
- [AGENTS.md]({mc.REPO}/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- {dc.input_link(WB)}, the sole input, including its own "historical baseline" and
  "relative index" caveats, which this collection inherits in full
- {dc.input_link(GEBCO)}, read only as a computational water mask
- This catalog's research dossier
  [docs/research/traffic-infrastructure.md]({mc.REPO}/blob/main/docs/research/traffic-infrastructure.md)
"""


def agents_md(f, tiles, thresholds: dict[str, dict]) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    threshold_rows = eunat.md_table(
        [(vclass, th["bands"]["high"]["raw_threshold"], th["bands"]["very_high"]["raw_threshold"],
          th["bands"]["core"]["raw_threshold"])
         for vclass, _f in LAYERS for th in [thresholds[vclass]]],
        ("`vessel_class`", "p90", "p99", "p99.9"))
    return f"""# Agent guide: shipping corridors (derived)

{f['kept_n']:,} rows, one per corridor part, built here from
{dc.input_link(WB)}. GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox` covering column,
Hilbert-sorted, zstd. `license_class` `open`, computed from the input; attribute
"{ATTRIBUTION}".

Data: `{url}`
Subdivided companion (join-friendly parts, ~{MAX_VERTICES} vertices each, {f['sub_n']:,} rows):
`{sub_url}`

This is a historical baseline from 2015-2021, not a legal route, and not current traffic. Read
"Historical baseline, not current traffic" and "Corridors are emergent traffic, not legal
routes" in README.md before using this collection in anything that implies regulatory or
navigational authority.

## Keys

| Column | Use |
|---|---|
| `corridor_id` | Derived, stable only within this build: `<vessel_class>:<density_band>:<sequence>`. |
| `vessel_class` | One of {', '.join('`' + v + '`' for v in VESSEL_CLASSES)}. Which of the six World Bank density layers this corridor came from. |
| `density_band` | One of {', '.join('`' + b + '`' for b in BAND_CODES)}: p90, p99 and p99.9 of that vessel class's own density, over water cells. |
| `pct_threshold` | `'90'`, `'99'` or `'99.9'`: which percentile defines this row's `density_band`. |
| `min_density` / `max_density` | The band's own threshold bounds for this vessel class (not a per-polygon statistic): see README.md's threshold table. |
| `area_km2` | Derived, measured in EPSG:6933. |
| `source_layer` | Always `{mc.coll_path(WB)}`: the one input. |

## Thresholds this build computed (raw density units; README.md has the full table with water-cell counts and observed max)

{threshold_rows}

## Quirks a query will hit

- A historical baseline, 2015-2021 only. No post-2021 Red Sea diversion or Panama Canal
  drought rerouting exists anywhere in this collection.
- Not a legal traffic separation scheme. `ST_Intersects` against this table answers "was
  there a lot of recorded AIS density here, 2015-2021", never "is a vessel required to be here".
- Each `vessel_class` has its own thresholds. Do not compare `min_density` across classes as
  though they shared a scale; `fishing`'s p90 is three to four orders of magnitude below `all`'s.
- Density is a relative index, not a count. See {dc.input_link(WB)}.
- Moving and stationary vessels are mixed. A busy anchorage can register as a `core` corridor
  the same way a strait does.
- A corridor can be large and complex. Use `{SUBDIV.name}` for a point-in-polygon join over
  millions of AIS positions; the main table is for everything else.
- Coverage stops at about 85 N / 85 S.

## Recipes (tested against this release)

Is a vessel position on a known shipping corridor, or off-route, and in which band:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (236123456,   1.26, 51.05),  -- Dover Strait
         (538001234, -30.00, 20.00)   -- mid-Atlantic, away from any lane
)
SELECT v.mmsi, v.lon, v.lat, c.vessel_class, c.density_band, c.corridor_id
FROM vessels v
LEFT JOIN read_parquet('{url}') c
  ON c.vessel_class = 'all' AND ST_Intersects(c.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Is a vessel broadcasting a cargo-like AIS ship type sitting inside a `fishing` corridor: a
simple fishing-gear or dark-fleet screen.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ais_ship_type, lon, lat) AS (
  VALUES (111222333, 'CONTAINER SHIP', 5.00, 60.50),  -- a cargo type reporting inside a fishing ground
         (111222334, 'FISHING VESSEL',  5.00, 60.50)
)
SELECT v.mmsi, v.ais_ship_type, v.lon, v.lat, f.density_band, f.corridor_id,
       (v.ais_ship_type NOT IN ('FISHING VESSEL', 'TRAWLER')) AS cargo_type_in_fishing_ground
FROM vessels v
JOIN read_parquet('{url}') f
  ON f.vessel_class = 'fishing' AND ST_Intersects(f.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

How much `core` corridor area does each vessel class carry, using the subdivided companion so the
join does not read one enormous multipart geometry:

```sql
INSTALL spatial; LOAD spatial;
SELECT vessel_class, round(sum_distinct_area, 1) AS core_km2 FROM (
  SELECT vessel_class, sum(area_km2) FILTER (WHERE part_index = 0) AS sum_distinct_area
  FROM read_parquet('{sub_url}')
  WHERE density_band = 'core'
  GROUP BY vessel_class, corridor_id
) GROUP BY vessel_class ORDER BY 2 DESC;
```

## Related collections

- {dc.input_link(WB, 'AGENTS.md')}: the sole input, including the sampling recipes this
  collection's thresholds were computed from.
- `shipping-traffic/noaa-shipping-fairways-lanes` and `shipping-traffic/osm-traffic-separation`:
  the charted, legally authoritative alternative, where this collection is only an emergent read
  of recorded traffic.
- `ports/port-approaches`: subtracting known port and anchorage areas from this
  collection's corridors is the fix for "moving and stationary vessels are mixed".

## How this file was built

`tools/collections/build_traffic-corridors.py` runs the six-step pipeline in the module
docstring: verifies the six World Bank layers already share one grid, warps GEBCO onto it for a
water mask, computes each vessel class's own p90/p99/p99.9 thresholds over water cells with an
exact `gdal.Band.GetHistogram` pass in log space, classifies and sieves
(`gdal_sieve.py -st {SIEVE_PIXELS}`), polygonizes per {TILE_PX}x{TILE_PX} pixel tile, then DuckDB
validates, simplifies, filters, unions by `(vessel_class, density_band)`, explodes and writes
GeoParquet 2.0 with `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.
The license class is computed by `tools/derived_common.py` from the input and checked against
the registry entry. Tiles:

```
{tiles['command']}
```

Largest tile {tiles['max_tile_bytes']:,} bytes, z0 tile {tiles['z0_bytes']:,} bytes, zooms
z{tiles['zmin']}-z{tiles['zmax']}. z0 holds {tiles['z0_features']:,} of the {f['kept_n']:,} rows,
z2 {tiles['z2_features']:,}, z4 {tiles['z4_features']:,}, and z{tiles['zmax']} carries
{tiles['zmax_features']:,} distinct `corridor_id` values.
"""


def COLUMNS(f, thresholds: dict[str, dict]) -> list[tuple[str, str, str]]:
    return [
        ("corridor_id", "string",
         "Derived. `<vessel_class>:<density_band>:<sequence>`, stable only within this build: "
         "rebuilding reassigns the sequence part."),
        ("vessel_class", "string",
         "Derived. One of " + ", ".join(f"`{v}`" for v in VESSEL_CLASSES) + ": which World Bank "
         "density layer this corridor was polygonized from. `oil_gas` is offshore structures and "
         "drilling units, not tankers (tankers are `commercial`); see "
         f"{dc.input_link(WB)} for the full AIS ship-type groupings."),
        ("density_band", "string",
         "Derived. One of " + ", ".join(f"`{b}`" for b in BAND_CODES) + ": `high` (>= this "
         "vessel class's own p90, over water cells), `very_high` (>= p99), `core` (>= p99.9)."),
        ("pct_threshold", "string",
         "Derived. Which percentile defines `density_band`: `'90'`, `'99'` or `'99.9'`."),
        ("min_density", "int64",
         "Derived. The lower raw-density bound of this row's `(vessel_class, density_band)`, "
         "i.e. that class's own threshold at `pct_threshold`. The same value on every row "
         "sharing that class and band: it describes the band, not this one polygon. See "
         "README.md's threshold table for the actual values computed in this build."),
        ("max_density", "int64",
         "Derived. The upper raw-density bound of this row's `(vessel_class, density_band)`: "
         "the next threshold up, or (for `core`) that class's observed maximum over water "
         "cells in this build."),
        ("area_km2", "double",
         f"Derived. This polygon's area, measured by transforming to EPSG:6933 (the group's "
         f"equal-area metric CRS) and dividing by 1e6. Every row is >= {MIN_AREA_KM2:.0f} km2 "
         "contributed from at least one simplified fragment that itself met that threshold "
         "before the union step; a unioned, exploded corridor is never smaller."),
        ("source_layer", "string",
         f"Derived. Always `{mc.coll_path(WB)}`: the STAC path of the one collection this table "
         "is built from."),
        ("derived_at", "string",
         "Derived. The ISO date this build ran, so a reader can tell which World Bank snapshot "
         "a row traces to without cross-referencing `collection.json`."),
        ("geometry", "geometry",
         "Polygon (WKB, OGC:CRS84). Always a single `POLYGON`, never `MULTIPOLYGON`: the "
         "union-by-class-and-band step's result is exploded with `ST_Dump` before the area "
         "filter runs, so one row is always one simple polygon."),
        ("bbox", "struct",
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-raster", action="store_true",
                    help="reuse already-built per-layer tile vectors")
    ap.add_argument("--skip-tiles", action="store_true", help="skip the PMTiles build")
    ap.add_argument("--union-group", nargs=2, metavar=("VCLASS", "BAND"),
                    help="internal: union one fragment group in a child process")
    args = ap.parse_args()
    if args.union_group:
        return union_group(*args.union_group)
    dc.check_license_class(ID, INPUTS)

    grid = verify_common_grid()
    per_layer_tiles: dict[str, list[Path]] = {}
    per_layer_thresholds: dict[str, dict] = {}

    if args.skip_raster:
        for vclass, _fname in LAYERS:
            cache = TMP / f"{vclass}-thresholds.json"
            if not cache.exists():
                raise SystemExit(f"--skip-raster but no cached thresholds for {vclass}: {cache}")
            per_layer_thresholds[vclass] = json.loads(cache.read_text())
            tiles_dir = TILES_DIR / vclass
            per_layer_tiles[vclass] = sorted(tiles_dir.glob("*.fgb")) if tiles_dir.exists() else []
    else:
        build_water_mask(grid)
        for vclass, fname in LAYERS:
            density_tif = wb_tif(fname)
            th = compute_thresholds(vclass, density_tif)
            per_layer_thresholds[vclass] = th
            sieved = classify_and_sieve(vclass, density_tif, th)
            pv = polygonize_layer(vclass, sieved)
            per_layer_tiles[vclass] = pv["files"]
            log(f"{vclass}: {pv['kept']}/{pv['n_tiles']} tiles held features "
                f"({pv['seconds']:,.0f}s)")

    derived_at = dc.today()
    f = build_vector(per_layer_tiles, per_layer_thresholds, derived_at)
    f["derived_at"] = derived_at
    f["prov"] = dc.input_provenance(INPUTS)

    tiles = mc.tile_stats(PMTILES, build_pmtiles, args.skip_tiles)
    write_styles()
    cols = [{"name": n, "type": t, "description": d}
           for n, t, d in COLUMNS(f, per_layer_thresholds)]
    prov = f["prov"]
    license_class = dc.check_license_class(ID, INPUTS)
    dc.finish(
        ID, title="Traffic corridors: vectorized global shipping routes",
        description=description(f),
        keywords=["shipping traffic", "shipping corridors", "vessel density", "AIS", "derived",
                  "vessel context", "world bank", "polygonized raster"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles, per_layer_thresholds),
        agents=agents_md(f, tiles, per_layer_thresholds), parquet=PARQUET, pmtiles=PMTILES,
        bbox=f["bbox"],
        temporal=("2015-01-01T00:00:00Z", "2021-02-28T00:00:00Z"), row_count=f["kept_n"],
        data_title="Shipping corridors, GeoParquet (one polygon part per corridor)",
        pmtiles_title=f"Shipping corridors, PMTiles (layer: {ID})",
        extra_assets=dict([mc.data_asset(
            SUBDIV, "Shipping corridors, subdivided companion GeoParquet "
                   f"(~{MAX_VERTICES} vertices per part)",
            row_count=f["sub_n"], key="traffic-corridors-subdivided",
            description="Large corridor polygons split into ~256-vertex parts with the same key "
                        "columns plus part_index, so a point-in-polygon join over millions of "
                        "AIS positions stays fast. Use the main table unless the join is at "
                        "that scale.")]),
        extra_fields={"maritime:inputs": prov["inputs"],
                      "maritime:input_versions": prov["input_versions"],
                      "maritime:derived_at": prov["derived_at"],
                      "maritime:license_class_computed": license_class,
                      "maritime:ais_basis": "2015-01 to 2021-02"})
    log(f"{f['kept_n']:,} rows ({f['sub_n']:,} subdivided) across {len(LAYERS)} vessel classes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
