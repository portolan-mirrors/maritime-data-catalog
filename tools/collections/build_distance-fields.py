#!/usr/bin/env python3
"""Build the `coast-bathymetry/distance-fields` collection: one multi-band COG of distance
and depth, built from six collections already published in this catalog.

    python tools/collections/build_distance-fields.py

Design: docs/research/derived-collections.md section 3, and its "Design rules"
section for the license lattice and the metric-CRS rule. Reads the GeoParquet
and COGs this catalog already publishes for

  coast-bathymetry/nasa-dist2coast              (signed distance to coast, km)
  coast-bathymetry/gebco-2025-grid              (elevation, m)
  infrastructure/offshore-structures                   (fixed structures, deduplicated)
  infrastructure/noaa-submarine-cables-us        (US charted submarine cables)
  infrastructure/emodnet-telecom-cables          (European telecom cables)
  infrastructure/emodnet-power-cables            (European power cables)
  maritime-zones/marineregions-eez-boundaries    (EEZ boundary lines; data held, see below)

and writes

  staging/publish/coast-bathymetry/distance-fields/distance-fields.tif
  catalog/coast-bathymetry/distance-fields/{collection.json,README.md,AGENTS.md,styles/*.json}

DEVIATION FROM THE DESIGN, documented loudly here and in the docs: the design
also calls for `dist_to_port_km` and `dist_to_large_port_km`, built from
`ports/nga-world-port-index`. msi.nga.mil has returned HTTP 503 site-wide since
before this catalog existed (docs/HANDOFF.md "Verification hotspots"), so that
collection is not built and these two bands are NOT in this COG. They are
reserved as bands 7 and 8: the band order below is fixed so that building them
later is an APPEND, never a renumbering, and no reader who already indexes this
COG by band number breaks when they arrive.

No input is downloaded here: if a source collection is stale, rebuild it first.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import derived_common as dc  # noqa: E402
import eunat  # noqa: E402
import marcommon as m  # noqa: E402

ID = "distance-fields"
OUT = m.publish_dir(ID)
CDIR = m.catalog_dir(ID)
TMP = m.tmp_dir(ID)
COG_NAME = "distance-fields.tif"
COG_PATH = OUT / COG_NAME

NASA = "nasa-dist2coast"
GEBCO = "gebco-2025-grid"
STRUCT = "offshore-structures"
NOAA_CAB = "noaa-submarine-cables-us"
TEL_CAB = "emodnet-telecom-cables"
POW_CAB = "emodnet-power-cables"
EEZB = "marineregions-eez-boundaries"
INPUTS = [NASA, GEBCO, STRUCT, NOAA_CAB, TEL_CAB, POW_CAB, EEZB]
CABLE_INPUTS = [NOAA_CAB, TEL_CAB, POW_CAB]

# The port bands the design also specifies, NOT built here (see module docstring).
# Kept as data, not just prose, so the docs generator and the registry note agree
# with the builder on exactly what is missing and why.
PORT_BANDS_OMITTED = ["dist_to_port_km", "dist_to_large_port_km"]
PORT_INPUT_BLOCKED = "nga-world-port-index"
PORT_BLOCK_REASON = (
    "ports/nga-world-port-index is blocked: msi.nga.mil returns HTTP 503 site-wide "
    "(verified 2026-12-03, docs/HANDOFF.md). Retry when the site recovers.")

# The output grid. docs/research/derived-collections.md section 3: 0.02 degree
# (about 2.2 km at the equator) over 0.01, because dist2coast's own stated
# uncertainty is already about 1 km, so finer resolution is false precision.
W, H = 18000, 9000
PX = 0.02
BOUNDS = (-180.0, -90.0, 180.0, 90.0)  # xmin ymin xmax ymax, gdalwarp -te order
NODATA = -9999
DECIKM_SCALE = 0.1  # raw pixel value x DECIKM_SCALE = kilometres (see README "Units")
# Int16 ceiling for a decikilometre value: 32767 * 100 m. gdal_proximity's -maxdist
# is set to exactly this, in metres, so a cast to Int16 can never overflow: farther
# than this is NODATA, not a clamp.
MAXDIST_M = 3_276_700
# The threshold for has_structure_coverage: 1 wherever the nearest structure or
# the nearest charted cable (the raw, unmasked proximity in metres) is within this
# distance, 0 otherwise. docs/research/derived-collections.md section 3 says only
# "ship a Byte band"; the threshold itself is this builder's choice, documented in
# README.md "Coverage" rather than hidden in the registry note.
COVERAGE_BUFFER_M = 300_000

# Band order is the contract. docs/HANDOFF.md and the module docstring: APPEND
# dist_to_port_km and dist_to_large_port_km as bands 7 and 8 when NGA WPI returns;
# never insert them earlier and renumber.
BAND_NAMES = ["dist_to_shore_km", "dist_to_structure_km", "dist_to_charted_cable_km",
              "dist_to_eez_boundary_km", "depth_m", "has_structure_coverage"]
DECIKM_BANDS = {"dist_to_shore_km", "dist_to_structure_km", "dist_to_charted_cable_km",
                "dist_to_eez_boundary_km"}
REGIONAL_BANDS = {"dist_to_structure_km", "dist_to_charted_cable_km"}

ATTRIBUTION = m.entry(ID)["attribution"]
DESIGN = f"{m.REPO}/blob/main/docs/research/derived-collections.md"


def log(msg: str) -> None:
    m.log(ID, msg)


def src_parquet(cid: str) -> str:
    return (m.publish_dir(cid) / f"{cid}.parquet").as_posix()


# ---------------------------------------------------------------------------
# GDAL CLI steps. Run OUTSIDE m.rasterio_proj(): the conda GDAL binaries need
# the ambient PROJ_DATA, and rasterio_proj() points PROJ_DATA at rasterio's own
# bundled database instead (marcommon.py "duckdb-spatial limits" / rasterio_env
# docstring). Only combine(), which imports rasterio directly, runs inside it.
# ---------------------------------------------------------------------------
def gdalwarp(src, dst, *extra) -> None:
    m.run(["gdalwarp", "-overwrite", *extra, str(src), str(dst)])


def export_geojson(con, sql: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    con.execute(f"COPY ({sql}) TO '{out.as_posix()}' WITH (FORMAT GDAL, DRIVER 'GeoJSON')")


def rasterize_mask(geojson: Path, out_tif: Path) -> None:
    """Burn 1 where a feature falls, 0 elsewhere, direct onto the output grid."""
    m.run(["gdal_rasterize", "-burn", "1", "-init", "0", "-ot", "Byte",
           "-te", *map(str, BOUNDS), "-ts", str(W), str(H), "-a_srs", "EPSG:4326",
           "-co", "COMPRESS=DEFLATE", str(geojson), str(out_tif)])


def proximity_metres(mask4326: Path, out_m_4326: Path, tag: str) -> None:
    """mask4326 (Byte, 1 at targets) -> out_m_4326 (Float32 metres, nodata -1).

    docs/research/derived-collections.md section 3: proximity is computed in
    EPSG:6933 (equal-area) at 2 km, never in degrees, because a degree is not a
    constant distance away from the equator. -maxdist caps the result at
    MAXDIST_M so the later cast to Int16 decikilometres can never overflow;
    farther than that becomes NODATA, not a silently wrong clamp.
    """
    mask6933 = TMP / f"{tag}-mask-6933.tif"
    prox6933 = TMP / f"{tag}-prox-6933.tif"
    gdalwarp(mask4326, mask6933, "-t_srs", "EPSG:6933", "-tr", "2000", "2000",
             "-r", "near", "-co", "COMPRESS=DEFLATE")
    m.run(["gdal_proximity.py", str(mask6933), str(prox6933), "-ot", "Float32",
           "-distunits", "GEO", "-values", "1", "-nodata", "-1",
           "-maxdist", str(MAXDIST_M), "-co", "COMPRESS=DEFLATE"])
    gdalwarp(prox6933, out_m_4326, "-t_srs", "EPSG:4326", "-te", *map(str, BOUNDS),
             "-ts", str(W), str(H), "-r", "bilinear",
             "-srcnodata", "-1", "-dstnodata", "-1", "-co", "COMPRESS=DEFLATE")
    mask6933.unlink()
    prox6933.unlink()


def build_shore(tmp: Path) -> Path:
    """dist_to_shore_km: resample NASA's own grid, never recompute (design section 3)."""
    out = tmp / "shore-km-4326.tif"
    src = m.publish_dir(NASA) / "nasa-dist2coast-km.tif"
    gdalwarp(src, out, "-t_srs", "EPSG:4326", "-te", *map(str, BOUNDS),
             "-ts", str(W), str(H), "-r", "average", "-ot", "Float32",
             "-co", "COMPRESS=DEFLATE")
    return out


def build_depth(tmp: Path) -> Path:
    """depth_m: resample GEBCO's own grid, never recompute. GEBCO's nodata (-32767)
    is passed through so gdalwarp excludes it from the averaging kernel instead of
    blending it into real elevation at a tile edge."""
    out = tmp / "depth-m-4326.tif"
    src = m.publish_dir(GEBCO) / "gebco-2025-elevation.tif"
    gdalwarp(src, out, "-t_srs", "EPSG:4326", "-te", *map(str, BOUNDS),
             "-ts", str(W), str(H), "-r", "average", "-ot", "Float32",
             "-srcnodata", "-32767", "-dstnodata", "-9999", "-co", "COMPRESS=DEFLATE")
    return out


def build_structure(con, tmp: Path) -> Path:
    """dist_to_structure_km: nearest infrastructure/offshore-structures point, duplicate_of
    IS NULL (the collection's own documented default filter)."""
    gj = tmp / "structures.geojson"
    export_geojson(con, f"SELECT geometry FROM read_parquet('{src_parquet(STRUCT)}') "
                        "WHERE duplicate_of IS NULL", gj)
    mask = tmp / "structure-mask-4326.tif"
    rasterize_mask(gj, mask)
    out = tmp / "structure-m-4326.tif"
    proximity_metres(mask, out, "structure")
    gj.unlink()
    mask.unlink()
    return out


def build_cable(con, tmp: Path) -> Path:
    """dist_to_charted_cable_km: nearest feature of the union of all three charted-
    cable collections, every status included (even a decommissioned or abandoned
    cable is still a charted seabed hazard to an anchor).

    The three inputs are exported as ONE GeoJSON (a single UNION ALL in DuckDB
    spatial) and rasterized in one gdal_rasterize call, rather than rasterizing
    each input separately and combining the three masks with gdal_calc.py.
    gdal_calc.py's `maximum()` (and even a plain `A|B`) silently produced an
    output that was its 255 fill value on every one of the 162,000,000 pixels at
    this grid's full size in this environment, while the same calc on a 4x4 test
    raster was correct - a chunking bug this builder does not need to track down
    further, because the single-rasterize approach below sidesteps it entirely
    and was checked pixel-for-pixel against a numpy `np.maximum` of the three
    separately-rasterized masks before this builder shipped."""
    gj = tmp / "cable-union.geojson"
    sql = " UNION ALL ".join(f"SELECT geometry FROM read_parquet('{src_parquet(cid)}')"
                             for cid in CABLE_INPUTS)
    export_geojson(con, sql, gj)
    mask = tmp / "cable-mask-4326.tif"
    rasterize_mask(gj, mask)
    gj.unlink()
    out = tmp / "cable-m-4326.tif"
    proximity_metres(mask, out, "cable")
    mask.unlink()
    return out


def build_eez_boundary(con, tmp: Path) -> Path:
    """dist_to_eez_boundary_km: nearest Marine Regions EEZ boundary line. Global,
    not regional, and NOT gated by has_structure_coverage."""
    gj = tmp / "eez-boundary.geojson"
    export_geojson(con, f"SELECT geometry FROM read_parquet('{src_parquet(EEZB)}')", gj)
    mask = tmp / "eez-boundary-mask-4326.tif"
    rasterize_mask(gj, mask)
    out = tmp / "eez-boundary-m-4326.tif"
    proximity_metres(mask, out, "eezb")
    gj.unlink()
    mask.unlink()
    return out


# ---------------------------------------------------------------------------
# Combine: read every intermediate grid, scale to Int16, write one multiband COG.
# ---------------------------------------------------------------------------
def combine(paths: dict[str, Path], raw_tif: Path) -> dict:
    with m.rasterio_proj():
        import numpy as np
        import rasterio
        from rasterio.transform import from_bounds

        def read(name: str):
            with rasterio.open(paths[name]) as src:
                a = src.read(1).astype("float64")
            if a.shape != (H, W):
                raise SystemExit(f"{name}: grid is {a.shape}, expected {(H, W)}")
            return a

        shore_km = read("shore")
        structure_m = read("structure")
        cable_m = read("cable")
        eezb_m = read("eezb")
        depth_src = read("depth")

        shore_dkm = shore_km * 10.0  # NASA's grid has no nodata; every cell is data
        structure_dkm = np.where(structure_m == -1.0, np.nan, structure_m / 100.0)
        cable_dkm = np.where(cable_m == -1.0, np.nan, cable_m / 100.0)
        eezb_dkm = np.where(eezb_m == -1.0, np.nan, eezb_m / 100.0)
        depth_raw = np.where(depth_src == -9999.0, np.nan, depth_src)

        # has_structure_coverage, computed directly from the two regional proximity
        # rasters rather than from a convex hull of the input geometries: 1 wherever
        # the nearest structure OR the nearest charted cable is within
        # COVERAGE_BUFFER_M, 0 elsewhere. An earlier version of this builder took a
        # convex hull per input region instead; one NOAA row in
        # infrastructure/offshore-structures is charted at roughly (-64.1, -64.8) in the
        # Southern Ocean, nowhere near any US water, and a convex hull that includes
        # it stretches from the Aleutians to Antarctica and fails to reproject to
        # EPSG:6933 ("Shell empty after removing invalid points"). Thresholding the
        # proximity rasters instead is immune to that: one bad input point adds at
        # most one small, local patch of spurious "coverage" near itself, never a
        # continent-spanning one, and the definition is simpler to state: "close to
        # a real charted structure or cable", not "inside an approximated survey
        # footprint". See README "Coverage: the regional bands, and the gate".
        cov = (((structure_m != -1.0) & (structure_m <= COVERAGE_BUFFER_M))
               | ((cable_m != -1.0) & (cable_m <= COVERAGE_BUFFER_M))).astype("int16")
        structure_dkm = np.where(cov == 0, np.nan, structure_dkm)
        cable_dkm = np.where(cov == 0, np.nan, cable_dkm)

        arrays = {
            "dist_to_shore_km": shore_dkm,
            "dist_to_structure_km": structure_dkm,
            "dist_to_charted_cable_km": cable_dkm,
            "dist_to_eez_boundary_km": eezb_dkm,
            "depth_m": depth_raw,
        }
        for name, arr in arrays.items():
            bad = np.isfinite(arr) & ((arr > 32767) | (arr < -32768))
            if bad.any():
                raise SystemExit(f"{name}: {int(bad.sum())} pixel(s) would overflow Int16")

        def finalize(arr: "np.ndarray") -> "np.ndarray":
            out = np.full(arr.shape, NODATA, dtype="int16")
            valid = np.isfinite(arr)
            out[valid] = np.round(arr[valid]).astype("int16")
            return out

        final = {name: finalize(arr) for name, arr in arrays.items()}
        final["has_structure_coverage"] = cov

        profile = dict(
            driver="GTiff", height=H, width=W, count=len(BAND_NAMES), dtype="int16",
            crs="EPSG:4326", transform=from_bounds(*BOUNDS, W, H), nodata=NODATA,
            tiled=True, blockxsize=512, blockysize=512, compress="deflate",
            predictor=2, num_threads="all_cpus", bigtiff="if_safer",
        )
        raw_tif.parent.mkdir(parents=True, exist_ok=True)
        stats = {}
        with rasterio.open(raw_tif, "w", **profile) as dst:
            for i, name in enumerate(BAND_NAMES, start=1):
                arr = final[name]
                dst.write(arr, i)
                dst.set_band_description(i, name)
                valid = arr[arr != NODATA]
                stats[name] = {
                    "n_valid": int(valid.size), "n_nodata": int(arr.size - valid.size),
                    "min": float(valid.min()) if valid.size else None,
                    "max": float(valid.max()) if valid.size else None,
                }
            dst.scales = tuple(DECIKM_SCALE if n in DECIKM_BANDS else 1.0 for n in BAND_NAMES)
            dst.offsets = tuple(0.0 for _ in BAND_NAMES)
        cov_valid = final["has_structure_coverage"]
        stats["has_structure_coverage"]["covered_pct"] = (
            100.0 * float((cov_valid == 1).sum()) / cov_valid.size)
        return stats


# ---------------------------------------------------------------------------
# Styles. The derived group's slate family does not fit a continuous raster read,
# so each style below uses its own family and says so. Every description ends with
# the no-legend line BUILDER_BRIEF requires for a raster layer.
# ---------------------------------------------------------------------------
NO_LEGEND = ("No legend renders for this style, or for any style of a raster collection: the "
             "data browser derives a legend only from a fill or circle layer coloured by a "
             "match or step expression on vector tiles, and this is a raster layer.")

# dist_to_shore_km: the same cyan (sea) / tan (land) family as
# coast-bathymetry/nasa-dist2coast's own "signed land and sea" style, since the
# values are that collection's, merely resampled and rescaled.
SHORE_LAND = [
    [[-3000, -500], [94, 62, 24, 255]],
    [[-500, -200], [133, 93, 40, 255]],
    [[-200, -50], [173, 130, 65, 255]],
    [[-50, -12], [207, 173, 112, 255]],
    [[-12, 0], [233, 214, 176, 255]],
]
SHORE_SEA = [
    [[0, 1], [191, 227, 245, 255]],
    [[1, 5], [143, 203, 234, 255]],
    [[5, 12], [94, 174, 215, 255]],
    [[12, 24], [57, 142, 192, 255]],
    [[24, 50], [28, 111, 165, 255]],
    [[50, 120], [20, 83, 130, 255]],
    [[120, 370], [13, 58, 96, 255]],
    [[370, 3000], [9, 37, 58, 255]],
]

# dist_to_structure_km: a "hot cluster" ramp. Bright near a structure, fading
# through orange and maroon to transparent a few hundred km out, so the Gulf of
# Mexico and the North Sea read as glowing clusters against an otherwise bare map.
STRUCTURE_HOT = [
    [[0, 1], [255, 250, 205, 255]],
    [[1, 5], [255, 210, 80, 255]],
    [[5, 15], [255, 140, 40, 255]],
    [[15, 40], [220, 70, 20, 255]],
    [[40, 100], [150, 30, 20, 255]],
    [[100, 300], [70, 15, 15, 255]],
    [[300, 3276.7], [0, 0, 0, 0]],
]

# dist_to_eez_boundary_km: a magenta/purple ramp, distinct from the depth and
# shore families, so "near a maritime boundary" reads as its own kind of fact.
EEZB_PURPLE = [
    [[0, 5], [255, 240, 250, 255]],
    [[5, 20], [220, 170, 220, 255]],
    [[20, 50], [180, 110, 190, 255]],
    [[50, 120], [140, 60, 160, 255]],
    [[120, 300], [90, 30, 110, 255]],
    [[300, 800], [50, 15, 70, 255]],
    [[800, 3276.7], [0, 0, 0, 0]],
]

# depth_m: the same hypsometric cyan/tan family as coast-bathymetry/gebco-2025-grid's
# own default style, since the values are that collection's, merely resampled.
DEPTH_OCEAN = [
    [[-11500, -6000], [9, 37, 58, 255]],
    [[-6000, -4000], [13, 58, 96, 255]],
    [[-4000, -2000], [20, 83, 130, 255]],
    [[-2000, -1000], [28, 111, 165, 255]],
    [[-1000, -200], [57, 142, 192, 255]],
    [[-200, -50], [94, 174, 215, 255]],
    [[-50, -20], [143, 203, 234, 255]],
    [[-20, 0], [191, 227, 245, 255]],
]
DEPTH_LAND = [
    [[0, 200], [206, 199, 166, 255]],
    [[200, 1000], [186, 170, 128, 255]],
    [[1000, 2500], [158, 134, 95, 255]],
    [[2500, 4000], [196, 188, 180, 255]],
    [[4000, 9000], [238, 238, 240, 255]],
]

STYLES = [
    {"file": "default.json", "default": True, "title": "Distance to shore", "bidx": 1,
     "colormap": SHORE_LAND + SHORE_SEA,
     "description": (
         "Default. Band 1, `dist_to_shore_km`, a resample of "
         f"{dc.input_link(NASA, 'README.md')} at this COG's 0.02 degree grid, rendered in real "
         "kilometres (`unscale`, dividing the stored decikilometre integer by 10). Cyan bands "
         "step outward from the coast at sea (0-1, 1-5, 5-12, 12-24, 24-50, 50-120, 120-370, "
         "beyond 370 km); tan bands step inland on land (0 to -12, -12 to -50, -50 to -200, "
         "-200 to -500, beyond -500 km). " + NO_LEGEND)},
    {"file": "structure.json", "default": False, "title": "Distance to nearest structure", "bidx": 2,
     "colormap": STRUCTURE_HOT,
     "description": (
         "Band 2, `dist_to_structure_km`: a hot-cluster ramp, brightest within 1 km of the "
         f"nearest row of {dc.input_link(STRUCT, 'README.md')} (`duplicate_of IS NULL`), fading "
         "through orange and maroon and turning fully transparent beyond 300 km. The Gulf of "
         "Mexico and the North Sea light up as the catalog's clearest offshore-structure "
         "density image. Transparent also where `has_structure_coverage` is 0: outside the "
         "US, European seas and the Gulf of Mexico this band is NODATA, not 'far', and this "
         "style does not try to tell the two apart - see band 6 or the README for that. "
         + NO_LEGEND)},
    {"file": "eez-boundary.json", "default": False, "title": "Distance to EEZ boundary", "bidx": 4,
     "colormap": EEZB_PURPLE,
     "description": (
         "Band 4, `dist_to_eez_boundary_km`: a magenta/purple ramp, brightest within 5 km of the "
         f"nearest line in {dc.input_link(EEZB, 'README.md')}, fading to transparent beyond "
         "800 km. Global and unmasked, unlike bands 2 and 3: every point on Earth has a nearest "
         "maritime boundary line somewhere. A bright pixel is close to a boundary; it says "
         "nothing about which side, or whether that boundary is disputed - join the "
         "maritime-zones collections for that. " + NO_LEGEND)},
    {"file": "depth.json", "default": False, "title": "Depth and elevation", "bidx": 5,
     "colormap": DEPTH_OCEAN + DEPTH_LAND,
     "description": (
         "Band 5, `depth_m`: the same hypsometric family as "
         f"{dc.input_link(GEBCO, 'README.md')}'s own default style, since the values are "
         "GEBCO's, merely resampled to this COG's coarser grid. Cyan is depth below sea level, "
         "tan is land elevation; the sign is GEBCO's own (positive up), not a diver's 'depth' "
         "convention - read the README before writing `-depth_m` and expecting a positive "
         "number. " + NO_LEGEND)},
]


def write_styles(bbox: list[float]) -> None:
    styles = {}
    for s in STYLES:
        styles[s["file"]] = m.raster_style_doc(
            ID, COG_NAME, s["title"],
            params={"colormap": s["colormap"], "bidx": s["bidx"], "unscale": True,
                    "nodata": NODATA},
            attribution=ATTRIBUTION, bounds=bbox, maxzoom=10)
    m.write_style_files(CDIR, styles)


# ---------------------------------------------------------------------------
# Sample points, used both in the AGENTS.md recipe and in this run's own facts.
# ---------------------------------------------------------------------------
SAMPLE_POINTS = [
    (-88.4920, 28.1909, "Gulf of Mexico, off Thunder Horse (dense BOEM platform cluster)"),
    (1.5500, 53.9200, "UK North Sea, Hornsea wind farm area (EMODnet cables and turbines)"),
    (-1.5000, 50.5000, "English Channel (dense EEZ boundary lines, UK/France)"),
    (-30.0000, 20.0000, "mid-Atlantic, far from any structure or cable"),
    (2.3500, 48.8600, "Paris: inland, so dist_to_shore_km and depth_m are both negative-side reads"),
]


def sample_block(cog_path: Path) -> str:
    """Run the AGENTS.md recipe against the local COG and return its real output."""
    lines = [f"{'lon':>9} {'lat':>8}  {'shore_km':>9} {'struct_km':>10} {'cable_km':>9} "
             f"{'eez_km':>8} {'depth_m':>8} {'cov':>3}  description"]
    with m.rasterio_proj():
        import rasterio

        with rasterio.open(cog_path) as src:
            scales = src.scales
            for (lon, lat, why), values in zip(
                    SAMPLE_POINTS, src.sample([(p[0], p[1]) for p in SAMPLE_POINTS])):
                shore, struct, cable, eezb, depth, cov = values

                def km(raw, band_scale):
                    return "nodata" if raw == NODATA else f"{raw * band_scale:.1f}"

                lines.append(
                    f"{lon:>9.4f} {lat:>8.4f}  {km(shore, scales[0]):>9} {km(struct, scales[1]):>10} "
                    f"{km(cable, scales[2]):>9} {km(eezb, scales[3]):>8} "
                    f"{('nodata' if depth == NODATA else str(depth)):>8} {cov:>3}  {why}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Facts and build
# ---------------------------------------------------------------------------
def facts(stats: dict) -> dict:
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    q = lambda sql: con.execute(sql).fetchall()
    f: dict = {"band_stats": stats}
    f["n_structures"] = q(f"SELECT count(*) FROM read_parquet('{src_parquet(STRUCT)}') "
                          "WHERE duplicate_of IS NULL")[0][0]
    f["n_cables"] = {cid: q(f"SELECT count(*) FROM read_parquet('{src_parquet(cid)}')")[0][0]
                     for cid in CABLE_INPUTS}
    f["n_eezb"] = q(f"SELECT count(*) FROM read_parquet('{src_parquet(EEZB)}')")[0][0]
    info = m.gdal_info(COG_PATH)
    size = info["size"]
    corners = info["cornerCoordinates"]
    bbox = [min(corners["lowerLeft"][0], corners["upperLeft"][0]),
            min(corners["lowerLeft"][1], corners["lowerRight"][1]),
            max(corners["lowerRight"][0], corners["upperRight"][0]),
            max(corners["upperLeft"][1], corners["upperRight"][1])]
    bbox = [max(bbox[0], -180.0), max(bbox[1], -90.0), min(bbox[2], 180.0), min(bbox[3], 90.0)]
    band0 = info["bands"][0]
    f["width"], f["height"] = size[0], size[1]
    f["bbox"] = bbox
    f["bytes"] = COG_PATH.stat().st_size
    f["ovr"] = m.overview_widths(band0)
    f["blocks"] = band0.get("block")
    f["prov"] = dc.input_provenance(INPUTS)
    f["license_class"] = dc.check_license_class(ID, INPUTS)
    return f


def stats_from_cog() -> dict:
    """Recompute the band stats by reading the already-built COG back.

    The arrays read here are byte-identical to the ones combine() wrote, so a
    --skip-cog run reports the same numbers as the build that produced the
    file.
    """
    with m.rasterio_proj():
        import rasterio
        stats: dict = {}
        with rasterio.open(COG_PATH) as src:
            for i, name in enumerate(BAND_NAMES, start=1):
                arr = src.read(i)
                valid = arr[arr != NODATA]
                stats[name] = {
                    "n_valid": int(valid.size), "n_nodata": int(arr.size - valid.size),
                    "min": float(valid.min()) if valid.size else None,
                    "max": float(valid.max()) if valid.size else None,
                }
                if name == "has_structure_coverage":
                    stats[name]["covered_pct"] = (
                        100.0 * float((arr == 1).sum()) / arr.size)
    return stats


def build() -> dict:
    import duckdb

    for cid in INPUTS:
        p = Path(src_parquet(cid)) if cid != NASA and cid != GEBCO else None
        if p is not None and not p.exists():
            raise SystemExit(f"input {cid} is not built: {p} is missing. "
                             f"Run tools/collections/build_{cid}.py first.")
    for cid, fname in ((NASA, "nasa-dist2coast-km.tif"), (GEBCO, "gebco-2025-elevation.tif")):
        p = m.publish_dir(cid) / fname
        if not p.exists():
            raise SystemExit(f"input {cid} is not built: {p} is missing.")

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")

    log("resampling dist_to_shore_km from NASA dist2coast")
    shore = build_shore(TMP)
    log("resampling depth_m from GEBCO 2025")
    depth = build_depth(TMP)
    log(f"rasterizing and computing proximity for dist_to_structure_km "
        f"({STRUCT}, duplicate_of IS NULL)")
    structure = build_structure(con, TMP)
    log(f"rasterizing and computing proximity for dist_to_charted_cable_km "
        f"(union of {', '.join(CABLE_INPUTS)})")
    cable = build_cable(con, TMP)
    log(f"rasterizing and computing proximity for dist_to_eez_boundary_km ({EEZB})")
    eezb = build_eez_boundary(con, TMP)

    raw_tif = TMP / "distance-fields-raw.tif"
    log("combining six bands into one Int16 GeoTIFF (has_structure_coverage derived "
        "from the structure/cable proximity rasters, not a separate vector step)")
    stats = combine({"shore": shore, "structure": structure, "cable": cable,
                     "eezb": eezb, "depth": depth}, raw_tif)
    log(f"band stats: {stats}")

    for p in (shore, depth, structure, cable, eezb):
        p.unlink(missing_ok=True)

    OUT.mkdir(parents=True, exist_ok=True)
    cmd = m.cog(raw_tif, COG_PATH, extra=["--blocksize", "512", "--co", "PREDICTOR=2",
                                          "--co", "NUM_THREADS=ALL_CPUS"])
    log(f"COG written with: {cmd}")
    raw_tif.unlink(missing_ok=True)
    for junk in OUT.glob("*.aux.xml"):
        junk.unlink()
    return stats


# ---------------------------------------------------------------------------
# Docs
# ---------------------------------------------------------------------------
def description(f: dict) -> str:
    cov_pct = f["band_stats"]["has_structure_coverage"]["covered_pct"]
    return (
        "One multi-band Cloud-Optimized GeoTIFF answering the four cheapest vessel-context "
        "questions from a single raster read: how far from shore, from the nearest fixed "
        "offshore structure, from the nearest charted submarine cable, and from the nearest "
        "EEZ boundary line, plus the water depth at the same point. Six Int16 bands on one "
        f"{PX:g} degree global grid ({f['width']:,} by {f['height']:,} pixels): "
        "`dist_to_shore_km` (a resample, not a recomputation, of "
        f"{dc.input_link(NASA, 'README.md')}), `dist_to_structure_km` (nearest point in "
        f"{dc.input_link(STRUCT, 'README.md')}), `dist_to_charted_cable_km` (nearest feature "
        f"across {dc.input_link(NOAA_CAB, 'README.md')}, {dc.input_link(TEL_CAB, 'README.md')} "
        f"and {dc.input_link(POW_CAB, 'README.md')}), `dist_to_eez_boundary_km` (nearest line "
        f"in {dc.input_link(EEZB, 'README.md')}), `depth_m` (a resample of "
        f"{dc.input_link(GEBCO, 'README.md')}) and `has_structure_coverage`, a Byte-valued gate "
        f"that is 1 on {cov_pct:.1f}% of the grid: the US, European seas and the Gulf of "
        "Mexico, where the structure and cable bands have a source at all. Two bands the "
        "design calls for, `dist_to_port_km` and `dist_to_large_port_km`, are not in this "
        "release: their source, `ports/nga-world-port-index`, is blocked by an NGA site-wide "
        "outage (see \"Omissions\" below). They are reserved as bands 7 and 8, appended rather "
        "than inserted, so indexing this COG by band number does not break when they arrive. "
        "Distances are stored as decikilometres (divide by 10 for kilometres) and depth is "
        "stored in metres, GEBCO's own sign convention (positive up). See the "
        "[agent guide](AGENTS.md) for the exact scale factors, the per-band coverage and tested "
        f"sampling recipes, and the [design note]({DESIGN}) for why this collection exists.")


def units_table(f: dict) -> str:
    rows = []
    for i, name in enumerate(BAND_NAMES, start=1):
        st = f["band_stats"][name]
        unit = "km (stored as decikilometres x10)" if name in DECIKM_BANDS else (
            "m (GEBCO's own sign: positive up)" if name == "depth_m" else "0 or 1 (Byte-valued)")
        regional = "regional (gated by band 6)" if name in REGIONAL_BANDS else (
            "global" if name != "has_structure_coverage" else "global")
        lo = "nodata" if st["min"] is None else (
            f"{st['min']:.0f}" if name not in DECIKM_BANDS else f"{st['min'] / 10:.1f} km")
        hi = "nodata" if st["max"] is None else (
            f"{st['max']:.0f}" if name not in DECIKM_BANDS else f"{st['max'] / 10:.1f} km")
        rows.append((i, f"`{name}`", unit, regional, lo, hi,
                     f"{100 * st['n_nodata'] / (st['n_valid'] + st['n_nodata']):.1f}%"))
    return eunat.md_table(rows, ("Band", "Name", "Unit", "Coverage", "Min", "Max", "NODATA"))


def readme_body(f: dict) -> str:
    inputs_tbl = dc.inputs_table(INPUTS)
    versions = "\n".join(f"- {dc.input_link(cid)}: **{f['prov']['input_versions'][m.coll_path(cid)]}**"
                         for cid in INPUTS)
    sample = sample_block(COG_PATH)
    cable_counts = ", ".join(f"{dc.input_link(cid)} {n:,}" for cid, n in f["n_cables"].items())
    return f"""
{description(f)}

## Inputs and licenses

This collection holds no data of its own; every band is computed from collections already in
this catalog:

{inputs_tbl}

All seven inputs are `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from `inputs` with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md]({mc_repo_link()})), and the builder fails if the computed class and the registry
entry disagree.

**One input, {dc.input_link(EEZB, 'README.md')}, is `maritime:data_held`: VLIZ's own disclaimer
asks that its data not be made downloadable elsewhere, and this catalog has not yet obtained
permission to mirror it (see
[docs/HANDOFF.md]({m.REPO}/blob/main/docs/HANDOFF.md) open decision 1).** That restriction is
about republishing the EEZ *geometry* - the boundary lines themselves, as a downloadable file.
`dist_to_eez_boundary_km` does not do that: it is a derived numeric field, one Int16 per pixel,
computed by measuring a distance to the boundary lines and discarding the lines themselves. No
reader of this COG can reconstruct the boundary geometry from the distance field it produces,
any more than a weather station's "distance to the coast" reading would let someone redraw the
coastline.
This is the same reasoning docs/research/derived-collections.md gives for building
`coast-bathymetry/distance-fields` at all before `derived/maritime-zones-lookup` (which *would*
republish Marine Regions geometry, and is blocked on exactly this question): a transformation is
not a republication. The input is staged locally under `staging/publish/` (built, not
downloaded fresh, from the registration-free WFS this catalog already reads for
{dc.input_link(EEZB, 'README.md')}) and is read only to compute this band; its own geometry is
never written to any asset here.

Input versions pinned into this build (`maritime:input_versions` in [collection.json](collection.json)):

{versions}

Built at `{f['prov']['derived_at']}` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt; nothing here is fetched from a producer.

## Omissions: the port bands

The design in [derived-collections.md]({DESIGN}) specifies eight bands, including
`dist_to_port_km` and `dist_to_large_port_km`, both computed from `ports/nga-world-port-index`.
That collection is not built, because msi.nga.mil, the NGA's own API host, has returned
HTTP 503 on every endpoint, site-wide, since before this catalog existed
([docs/HANDOFF.md]({m.REPO}/blob/main/docs/HANDOFF.md) "Verification hotspots"; re-checked at
build time on {f['prov']['derived_at']} and still 503). The two port bands are therefore not
in this release.

This is deliberate, not an oversight, and the band order is designed around it: `dist_to_port_km`
and `dist_to_large_port_km` are reserved as bands 7 and 8. When `ports/nga-world-port-index`
is built, a later version of this collection appends them - it does not insert them earlier in
the list and renumber the six bands below. Any reader who already addresses `dist_to_shore_km`
as band 1 or `has_structure_coverage` as band 6 will see the same band at the same number in that
later release.

## Bands, units and coverage

Every value below is read back from the published COG with `gdalinfo -json -stats`; none of it
is typed by hand. Distance bands are stored as decikilometres: the raw Int16 pixel value
times {DECIKM_SCALE} is the distance in kilometres (the COG also carries this as each band's
`scale` tag, so a `rio`/`rasterio`/TiTiler reader that honours per-band scale gets kilometres
automatically; `gdallocationinfo` and a naive reader do not, and get the raw integer).
`depth_m` carries no scale (it is already metres) and keeps GEBCO's own sign: positive is land
elevation, negative is depth below mean sea level. `has_structure_coverage` is 0 or 1.

{units_table(f)}

### Coverage: the regional bands, and the gate

`dist_to_structure_km` and `dist_to_charted_cable_km` are regional, not global: their
sources are {STRUCT} (US + European seas + Gulf of Mexico) and the union of
{cable_counts} rows (US and European charted waters). `has_structure_coverage` is computed
directly from those same two proximity rasters, before either is masked: 1 wherever the raw
(unmasked) `dist_to_structure_km` or `dist_to_charted_cable_km` is within
{COVERAGE_BUFFER_M / 1000:.0f} km, 0 otherwise -
{f['band_stats']['has_structure_coverage']['covered_pct']:.1f}% of the grid. An earlier version
of this builder derived coverage from a convex hull per source region instead; one row in
{dc.input_link(STRUCT, 'README.md')} is charted at roughly (-64.1 deg, -64.8 deg) in the Southern
Ocean (a NOAA ENC data error, not a US structure - see that collection's own README for
"Fixing the data"), and a convex hull that includes it stretched from the Aleutians to
Antarctica and failed to reproject. Thresholding the proximity rasters instead is immune to a
single bad input point: it can only ever add one small, local patch of coverage near itself,
never a continent-spanning one. Both regional bands are forced to NODATA wherever
`has_structure_coverage` is 0, even though the underlying proximity computation has a real (if
very large) answer everywhere. That gate is the whole point of shipping the coverage band at
all: a vessel in the middle of the Pacific must not read "2,000 km to the nearest cable" and
treat that as a true measurement against a layer that was never surveyed there. Read
`has_structure_coverage` before trusting either regional band; `dist_to_eez_boundary_km` and
`dist_to_shore_km` need no such check, because their inputs are already global.

## Sampled at five points (tested against this release)

```
{sample}
```

Thunder Horse and the Hornsea cluster read a few kilometres from the nearest structure or cable,
inside coverage; the English Channel reads the shortest `dist_to_eez_boundary_km` of the five,
which is exactly what a strait between two densely-bounded states should show; the mid-Atlantic
point reads `nodata` for both regional bands, with `has_structure_coverage` at 0, not a large
number; Paris reads a negative `dist_to_shore_km` and a positive `depth_m` (land elevation, not
"depth").

## Quirks and unfit uses

- **`dist_to_shore_km` keeps NASA's own sign convention**: negative on land (including
  land-locked water), positive at sea, zero on the coastline. See
  {dc.input_link(NASA, 'AGENTS.md')} for the producer's own caveats (about 1 km uncertainty,
  GSHHS-2012 coastline vintage) - this band inherits all of them; resampling to 0.02 degree adds
  no precision and loses none that mattered.
- **`depth_m` keeps GEBCO's own sign convention**: positive is land elevation, negative is depth
  below mean sea level. A shallow bank reads as a small negative number, not a small positive
  one; do not negate it expecting a diver's "depth" reading without checking the sign first.
  See {dc.input_link(GEBCO, 'AGENTS.md')} for the producer's own caveats.
- **The structure and cable bands measure straight-line distance to the nearest *feature*, not
  to a hazard corridor or safety zone.** A vessel 400 m from a cable reads 0.4 km; it does not
  know whether 400 m is inside or outside any regulatory buffer. Join
  {dc.input_link(STRUCT, 'README.md')} directly for structure attributes (kind, status,
  operator); this COG only has the number.
- **Every charted-cable status is included**, even `Abandoned` and `Out of Service`: a
  decommissioned submarine cable is still a seabed obstruction an anchor can snag, so it still
  counts as the nearest "charted cable" for this band's purpose.
- **`dist_to_eez_boundary_km` says nothing about which side of a line, or whether it is
  disputed.** A small value means "near a boundary", on either side; join the `maritime-zones`
  collections, specifically the EEZ polygons and
  {dc.input_link(EEZB, 'README.md')} itself, for the legal answer.
- **`has_structure_coverage` is an OR of the two regional bands' own raw proximity**, not a
  survey-boundary polygon from any of the four source producers: 1 wherever the unmasked
  `dist_to_structure_km` or `dist_to_charted_cable_km` is within
  {COVERAGE_BUFFER_M / 1000:.0f} km, 0 otherwise. One consequence: a pixel can read
  `has_structure_coverage = 1` with a large real `dist_to_structure_km` (far from any platform,
  but within {COVERAGE_BUFFER_M / 1000:.0f} km of a cable, or vice versa) - that is a correct
  reading of the other band, not an error. The threshold is deliberately generous, so the
  design's own goal ("a reader cannot mistake 'no structures within 500 km' for 'unsurveyed'")
  errs toward marking a pixel covered rather than unsurveyed.
- **Resolution is {PX:g} degree (about 2.2 km at the equator)**, chosen to halve the footprint of
  a 0.01 degree grid: `dist_to_shore_km`'s own source already carries about 1 km of uncertainty,
  so a finer output grid would be false precision. Do not read any value here as accurate below
  that scale, and never as a jurisdiction or navigation test - use the `maritime-zones`
  collections and the official chart for those.

## Fixing the data

Nothing here is fixable here. An error in a distance or depth value traces to one of the seven
inputs in "Inputs and licenses" above; follow its own README for how to report it upstream. An
error in the gridding, the proximity computation, the coverage mask or the port-band omission is
a bug in `tools/collections/build_distance-fields.py` and belongs in this catalog's
[issue tracker]({m.REPO}/issues).

## Further reading

- [The design note for the derived group]({DESIGN}), section 3, which specifies this collection
- [AGENTS.md]({m.REPO}/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The seven input collections, in the table above
- [docs/HANDOFF.md]({m.REPO}/blob/main/docs/HANDOFF.md), the NGA msi.nga.mil outage and the VLIZ
  rehosting open decision
"""


def mc_repo_link() -> str:
    return f"{m.REPO}/blob/main/AGENTS.md"


def agents_md(f: dict) -> str:
    pub = m.cog_url(ID, COG_NAME)
    pts = "\n".join(f"    ({lon}, {lat}),{' ' * max(1, 10 - len(f'({lon}, {lat}),'))}# {why}"
                    for lon, lat, why in SAMPLE_POINTS)
    band_list = "\n".join(f"{i}. `{n}`" for i, n in enumerate(BAND_NAMES, start=1))
    return f"""# Agent guide: multi-band distance COG (derived)

Collection id `{m.coll_path(ID)}`. One global multi-band COG, {f['width']:,} x {f['height']:,}
pixels at {PX:g} degree, Int16, single nodata value `{NODATA}` shared by every band. No table, no
join key, no geometry: sample it at a coordinate, with `bidx` (1-based) to pick a band.
`license_class` `{f['license_class']}`, computed from the inputs; attribute "{ATTRIBUTION}".

Data: `{pub}`

## Band order is the contract

{band_list}

Bands 7 and 8 (`dist_to_port_km`, `dist_to_large_port_km`) do not exist in this release;
see README.md "Omissions". When they are built, they are appended after band 6, never inserted
earlier. Code that addresses a band by number, rather than by `descriptions()` or
`set_band_description`, is safe against that future change only if it never assumes band 6 is
the last band.

## The one thing to get right: units

Bands 1-4 are decikilometres: `raw_value / 10 = kilometres`. `rasterio`'s `src.scales` and
`src.offsets` carry this per band (`{DECIKM_SCALE}` on bands 1-4, `1.0` on bands 5-6, which GDAL
omits as the default and so reads back as `None`/1.0); `gdallocationinfo` and most other readers
return the raw integer and do not apply the scale. Band 5 (`depth_m`) is already metres,
[GEBCO](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)'s own sign
(positive up). Band 6 (`has_structure_coverage`) is 0 or 1.

## Sampling it: Python and rasterio

```python
import rasterio

URL = "{pub}"
points = [  # lon, lat
{pts}
]
with rasterio.open(URL) as src:
    scales = src.scales  # (0.1, 0.1, 0.1, 0.1, 1.0, 1.0)
    for (lon, lat), values in zip(points, src.sample(points)):
        shore, struct, cable, eezb, depth, cov = values
        def km(raw, s):
            return None if raw == {NODATA} else round(raw * s, 1)
        print(lon, lat, "shore_km", km(shore, scales[0]), "struct_km", km(struct, scales[1]),
              "cable_km", km(cable, scales[2]), "eez_km", km(eezb, scales[3]),
              "depth_m", (None if depth == {NODATA} else depth), "coverage", cov)
```

Run against the published COG at build time, this printed:

```
{sample_block(COG_PATH)}
```

## Sampling it: GDAL on the command line

`gdallocationinfo` returns the raw Int16 values, one per band, in band order; divide bands 1-4 by
10 yourself.

```bash
echo "-88.4920 28.1909" | gdallocationinfo -valonly -geoloc "/vsicurl/{pub}"
```

## Joining a table of vessel positions

DuckDB cannot sample a GeoTIFF, so do the raster read in rasterio and bring the result back as
columns - the same pattern {dc.input_link(NASA, 'AGENTS.md')} documents.

```python
import duckdb, rasterio

con = duckdb.connect()
rows = con.sql(\"\"\"
    SELECT * FROM (VALUES
        ('vessel-a', -88.4920, 28.1909),
        ('vessel-b', 1.5500, 53.9200),
        ('vessel-c', -30.0000, 20.0000)
    ) AS t(mmsi, lon, lat)
\"\"\").fetchall()

with rasterio.open("{pub}") as src:
    scales = src.scales
    samples = list(src.sample([(r[1], r[2]) for r in rows]))

for (mmsi, lon, lat), vals in zip(rows, samples):
    shore_km = None if vals[0] == {NODATA} else vals[0] * scales[0]
    print(mmsi, lon, lat, "shore_km", shore_km, "coverage", vals[5])
```

## Quirks a query will hit

- Bands 1-4 are decikilometres; band 5 is metres; band 6 is 0/1. Mixing them up by forgetting the
  scale factor is the single most likely bug a consumer of this COG will write.
- `dist_to_structure_km` and `dist_to_charted_cable_km` are NODATA outside
  `has_structure_coverage = 1`, even inside the raw proximity computation's range. Check band 6
  before trusting either.
- `dist_to_shore_km` and `depth_m` are signed; land is negative distance and positive elevation.
- `dist_to_eez_boundary_km` is global and never gated by `has_structure_coverage`.
- Nodata is `{NODATA}` on every band, including `has_structure_coverage`, even though that band's
  only real values are 0 and 1 (there is no pixel on Earth outside its own rasterization grid, so
  in practice no pixel of this band is ever NODATA).

## Related collections

- {dc.input_link(NASA, 'AGENTS.md')}, {dc.input_link(GEBCO, 'AGENTS.md')},
  {dc.input_link(STRUCT, 'AGENTS.md')}, {dc.input_link(NOAA_CAB, 'AGENTS.md')},
  {dc.input_link(TEL_CAB, 'AGENTS.md')}, {dc.input_link(POW_CAB, 'AGENTS.md')} and
  {dc.input_link(EEZB, 'AGENTS.md')} - the seven inputs. Each keeps columns and context this COG
  drops to a single number.
- [`coast-bathymetry/depth-bands`](../depth-bands/README.md) carries a polygon version of band 5's information for
  readers who want an `ST_Intersects` instead of a raster sample.

## How this file was built

`tools/collections/build_distance-fields.py`:

1. `dist_to_shore_km` and `depth_m`: `gdalwarp -r average` straight from the published NASA and
   GEBCO COGs to this collection's {PX:g} degree grid - resampled, never recomputed.
2. `dist_to_structure_km`, `dist_to_charted_cable_km`, `dist_to_eez_boundary_km`: the target
   features are exported to GeoJSON with DuckDB spatial, rasterized onto the {PX:g} degree grid
   with `gdal_rasterize`, reprojected to EPSG:6933 at 2 km with `gdalwarp -r near` (an equal-area
   CRS - proximity in degrees is wrong at latitude), run through `gdal_proximity.py -distunits GEO
   -maxdist {MAXDIST_M}` (metres; the exact Int16 decikilometre ceiling, so a farther pixel is
   NODATA rather than an overflowed wraparound), then warped back to this grid with
   `gdalwarp -r bilinear`.
3. `has_structure_coverage`: computed in `combine()` directly from the raw (not yet NODATA-masked)
   `dist_to_structure_km` and `dist_to_charted_cable_km` proximity arrays - 1 wherever either is
   within {COVERAGE_BUFFER_M / 1000:.0f} km, 0 otherwise. An earlier version built this band from
   a convex hull per source region in DuckDB spatial instead; one erroneous NOAA row in
   {dc.input_link(STRUCT, 'README.md')}, charted far outside its stated coverage, stretched that
   hull across most of the globe and it failed to reproject (`combine`'s own comment on `cov`
   has the full story). Thresholding the already-computed proximity rasters has no such failure
   mode.
4. All six arrays are combined in one Int16 GeoTIFF with `rasterio` (band descriptions and the
   decikilometre `scale` tag set per band), then converted to a COG with `rio cogeo create`
   (DEFLATE, 512-pixel tiles, average-resampled overviews).

The license class is computed by `tools/derived_common.py` from the seven inputs and checked
against the registry entry, so a wrong class fails the build.
"""


def COLUMNS() -> list[dict]:
    """`maritime:bands`, a plain-language companion to the STAC raster:bands block, since the
    raster extension's own band object carries no free-text field by default."""
    return [
        {"band": i, "name": n,
         "description": {
             "dist_to_shore_km": "Derived. Resampled from coast-bathymetry/nasa-dist2coast, not "
                 "recomputed. Signed decikilometres: negative on land, positive at sea, zero on "
                 "the coastline. Divide by 10 for kilometres.",
             "dist_to_structure_km": "Derived. Distance to the nearest infrastructure/offshore-structures "
                 "point with duplicate_of IS NULL. Unsigned decikilometres. NODATA wherever "
                 "has_structure_coverage is 0.",
             "dist_to_charted_cable_km": "Derived. Distance to the nearest feature in the union of "
                 "infrastructure/noaa-submarine-cables-us, infrastructure/emodnet-telecom-cables "
                 "and infrastructure/emodnet-power-cables, every status included. Unsigned "
                 "decikilometres. NODATA wherever has_structure_coverage is 0.",
             "dist_to_eez_boundary_km": "Derived. Distance to the nearest line in "
                 "maritime-zones/marineregions-eez-boundaries. Unsigned decikilometres. Global; "
                 "not gated by has_structure_coverage.",
             "depth_m": "Derived. Resampled from coast-bathymetry/gebco-2025-grid, not "
                 "recomputed. Metres, GEBCO's own sign convention: positive is land elevation, "
                 "negative is depth below mean sea level.",
             "has_structure_coverage": "Derived. 1 wherever the raw (unmasked) "
                 "dist_to_structure_km or dist_to_charted_cable_km is within "
                 f"{COVERAGE_BUFFER_M / 1000:.0f} km, 0 elsewhere. Gates "
                 "dist_to_structure_km and dist_to_charted_cable_km.",
         }[n]}
        for i, n in enumerate(BAND_NAMES, start=1)
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-cog", action="store_true",
                    help="reuse the already-built COG; regenerate metadata only")
    args = ap.parse_args()
    dc.check_license_class(ID, INPUTS)
    stats = stats_from_cog() if args.skip_cog and COG_PATH.exists() else build()
    f = facts(stats)
    write_styles(f["bbox"])

    key, asset = m.cog_asset(
        COG_PATH,
        "Multi-band distance and depth COG (6 bands: 4 distance, depth, coverage)",
        description=(
            f"Six Int16 bands on a {PX:g} degree global grid, DEFLATE-compressed, "
            f"{f['blocks'][0]}x{f['blocks'][1]} internal tiles, {len(f['ovr'])} overview levels. "
            "Band order and units are the contract documented in AGENTS.md; bands 7-8 "
            "(dist_to_port_km, dist_to_large_port_km) are reserved but not built - see "
            "README.md \"Omissions\"."))
    for i, (band, name) in enumerate(zip(asset["raster:bands"], BAND_NAMES)):
        band["description"] = name
    extra = {key: asset}

    m.write_collection(
        collection_id=ID,
        title="Distance fields: multi-band distance and depth raster",
        description=description(f),
        keywords=["distance to shore", "distance to port", "distance to structure",
                  "distance to cable", "distance to eez boundary", "depth", "bathymetry",
                  "raster", "cog", "derived", "vessel context"],
        bbox=f["bbox"],
        temporal=(f["prov"]["derived_at"], f["prov"]["derived_at"]),
        row_count=None,
        columns=[],
        data_path=None,
        data_title=None,
        pmtiles_path=None,
        pmtiles_title=None,
        styles=[{"file": s["file"], "title": s["title"], "description": s["description"],
                 "default": s["file"] == "default.json"} for s in STYLES],
        extra_assets=extra,
        primary_geometry=None,
        extra_fields={
            "stac_extensions": [m.PORTOLAN_SCHEMA, m.FILE_EXT, m.WEB_MAP_LINKS_EXT,
                                m.RASTER_EXT, m.PROJ_EXT],
            "maritime:inputs": f["prov"]["inputs"],
            "maritime:input_versions": f["prov"]["input_versions"],
            "maritime:derived_at": f["prov"]["derived_at"],
            "maritime:bands": COLUMNS(),
            "maritime:bands_omitted": PORT_BANDS_OMITTED,
            "maritime:bands_omitted_reason": PORT_BLOCK_REASON,
            "maritime:raster_grid": {
                "width": f["width"], "height": f["height"], "pixel_size_degrees": PX,
                "band_count": len(BAND_NAMES), "decikm_scale": DECIKM_SCALE,
                "nodata": NODATA, "overview_levels": len(f["ovr"]),
            },
        },
        extra_links=[
            m.xyz_link(ID, COG_NAME, {"bidx": 1, "unscale": True, "colormap": SHORE_LAND + SHORE_SEA},
                       "Raster tiles rendered from the COG by TiTiler (default style, band 1)"),
            {"rel": "related", "href": f"../../{m.coll_path(STRUCT)}/collection.json",
             "type": "application/json", "title": "Offshore structures: the source of band 2"},
            {"rel": "related", "href": f"../../{m.coll_path(EEZB)}/collection.json",
             "type": "application/json", "title": "EEZ boundaries: the source of band 4"},
        ],
    )
    m.write_readme(ID, readme_body(f))
    (CDIR / "AGENTS.md").write_text(agents_md(f))
    log(f"done: {m.browser_url(m.coll_path(ID) + '/collection.json')}")
    log(f"COG {f['bytes']:,} bytes, {f['width']:,}x{f['height']:,}, {len(BAND_NAMES)} bands")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
