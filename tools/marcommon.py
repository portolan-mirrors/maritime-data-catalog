"""Shared paths, provenance, links and STAC writing for every collection.

Every builder under tools/collections/ imports from here, so the facts that
must agree across the catalog (host provider, navigation links, checksum
format, the README skeleton) have one home. Edit them here, never in a
generated collection.json or README.md.

Unlike a single-publisher mirror, this catalog mixes sources with different
producers and different licenses (public domain, ODbL, CC BY, non-commercial
terms, and terms that forbid redistribution altogether). Every per-source fact
(producer, license, license class, attribution, citation, source page) lives in
tools/sources.json and tools/sources.d/*.json, keyed by collection id, and is
read from there by write_collection() and write_readme().
"""
from __future__ import annotations

import contextlib
import datetime as dt
import gzip
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
SOURCES = ROOT / "sources"
PUBLISH = ROOT / "staging" / "publish"
TMP = ROOT / "staging" / "tmp"
CATALOG = ROOT / "catalog"
REGISTRY = TOOLS / "sources.json"
BIN = Path(sys.executable).parent

# --- Where things live -----------------------------------------------------
# The repository and bucket follow the portolan-mirrors convention used by the
# sibling catalogs (global-airports-catalog, global-energy-monitor-catalog).
# Both exist and the catalog is published: data goes up with
# tools/upload_data.py --confirm, metadata with tools/publish.py --confirm or
# on merge to main.
REPO = "https://github.com/portolan-mirrors/maritime-data-catalog"
PUBLIC_BASE = "https://data.source.coop/portolan-mirrors/maritime-data-catalog"
HOSTING_PAGE = "https://source.coop/portolan-mirrors/maritime-data-catalog"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
ROOT_TITLE = "Global maritime data"

PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
WEB_MAP_LINKS_EXT = "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"
STYLE_TYPE = "application/vnd.mapbox.style+json"
GLYPHS = "https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf"

HOST_PROVIDER = {
    "name": "Portolan Mirrors",
    "description": (
        "Republishes open maritime data (maritime zones, protected areas, ports "
        "and anchorages, offshore infrastructure, submarine cables, maritime "
        "security areas, fishing areas, shipping traffic, coastlines and "
        "bathymetry) as cloud-native GeoParquet, PMTiles and COGs with "
        "documentation and map styles, built so a vessel position can be joined "
        "to any of it. Converts formats, makes geometry valid in CRS84 and "
        "renames columns to snake_case; derived columns are marked 'Derived.' in "
        "their descriptions."
    ),
    "roles": ["processor", "host"],
    "url": REPO,
}


# --- Small helpers -----------------------------------------------------------
def log(cid: str, msg: str) -> None:
    print(f"[{cid}] {msg}", flush=True)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def checksum(path: Path) -> str:
    """file:checksum as a sha2-256 multihash, hex encoded."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def snake(name: str) -> str:
    s = name.strip().lower()
    s = s.replace("%", "pct").replace("&", "and").replace("/", " ")
    s = re.sub(r"\(([^)]*)\)", r" \1 ", s)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return re.sub(r"_+", "_", s)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(map(str, cmd))[:400]}\n{p.stderr[-3000:]}")
    return p


# Sent on every download, so a producer reading its logs can see who fetched the
# file and where the mirror lives. A builder that runs curl itself sends it too.
USER_AGENT = ("portolan-mirrors-maritime-data "
              "(+https://github.com/portolan-mirrors/maritime-data-catalog)")


def download(url: str, dest: Path, *, force: bool = False, timeout: int = 600) -> Path:
    """Fetch url to dest with curl (follows redirects). Skips when present."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    part = dest.with_suffix(dest.suffix + ".part")
    run(["curl", "-sSfL", "--retry", "3", "-m", str(timeout), "-A", USER_AGENT,
         "-o", part, url])
    part.rename(dest)
    return dest


# --- Registry ------------------------------------------------------------------
def registry() -> dict[str, Any]:
    """tools/sources.json plus one file per source under tools/sources.d/.

    sources.d/<name>.json holds {"collections": [...], "assessed_sources": [...]}
    (either key optional), so builders written in parallel never edit the
    same file. Collections are ordered by sources.json first, then file name.
    """
    reg = json.loads(REGISTRY.read_text())
    reg.setdefault("assessed_sources", [])
    for extra in sorted((TOOLS / "sources.d").glob("*.json")):
        d = json.loads(extra.read_text())
        reg["collections"] += d.get("collections", [])
        reg["assessed_sources"] += d.get("assessed_sources", [])
    return reg


def entry(collection_id: str) -> dict[str, Any]:
    for t in registry()["collections"]:
        if t["id"] == collection_id:
            return t
    raise KeyError(collection_id)


def groups() -> list[dict[str, Any]]:
    return registry()["groups"]


def group(slug_or_collection_id: str) -> dict[str, Any]:
    reg = registry()
    for g in reg["groups"]:
        if g["slug"] == slug_or_collection_id:
            return g
    for t in reg["collections"]:
        if t["id"] == slug_or_collection_id:
            return group(t["group"])
    raise KeyError(slug_or_collection_id)


def coll_path(collection_id: str) -> str:
    """Published path of a collection, which is also its STAC id (group/id)."""
    return f"{entry(collection_id)['group']}/{collection_id}"


def tile_stats(pmtiles: Path, build_fn, skip: bool) -> dict[str, Any]:
    """Run a builder's tile step, or reuse its cached stats.

    A real tile build returns stats (feature counts per zoom, tile sizes) that
    the generated docs quote. A --skip-tiles run used to substitute zeros,
    which then overwrote the real numbers in README/AGENTS. This helper caches
    the stats next to the PMTiles file on every real build, and a skip run
    loads the cache. No cache means the numbers cannot be known, so the tiles
    are rebuilt even when skip is requested.
    """
    cache = Path(str(pmtiles) + ".stats.json")
    if skip and pmtiles.exists() and cache.exists():
        return json.loads(cache.read_text())
    stats = build_fn()
    cache.write_text(json.dumps(stats, indent=1))
    return stats


def unbuilt_ref(collection_id: str, registry_file: str) -> str:
    """A reference to a collection that is not built yet.

    A relative link (`../<id>/README.md` etc.) 404s on GitHub, in the data
    browser and on the hosting page until that collection is actually built,
    so an unbuilt peer is named in plain text plus an absolute GitHub link to
    its registry entry, never by relative path. When the collection is built,
    switch the caller back to a relative link (e.g. `derived_common.input_link`
    or the collection's own `rel()` helper) — this function exists only to
    avoid a dangling relative link in the meantime.
    """
    url = f"{REPO}/blob/main/tools/sources.d/{registry_file}"
    return f"`{coll_path(collection_id)}` (not yet built; [registry entry]({url}))"


def catalog_dir(collection_id: str) -> Path:
    return CATALOG / coll_path(collection_id)


def publish_dir(collection_id: str) -> Path:
    return PUBLISH / coll_path(collection_id)


def tmp_dir(collection_id: str) -> Path:
    d = TMP / collection_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def source_dir(collection_id: str) -> Path:
    d = SOURCES / entry(collection_id).get("source_cache", collection_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def coll_url(collection_id: str) -> str:
    return f"{PUBLIC_BASE}/{coll_path(collection_id)}"


def json_url(rel: str) -> str:
    return f"{PUBLIC_BASE}/{rel}"


def browser_url(rel: str) -> str:
    return BROWSER + json_url(rel).removeprefix("https://")


def icon_link(up: str, name: str, title: str) -> dict[str, Any]:
    return {"rel": "icon", "href": f"{up}_assets/icons/{name}.png",
            "type": "image/png", "title": title}


def navigation_links(rel_json: str, title: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser_url(rel_json), "type": "text/html",
         "title": f"{title} in the Portolan data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Issue tracker"},
        {"rel": "about", "href": HOSTING_PAGE, "type": "text/html",
         "title": "Hosting page on Source Cooperative"},
    ]


def nav_markdown(rel_json: str) -> str:
    return (
        f"[Open in data browser]({browser_url(rel_json)}) · "
        f"[Source repository]({REPO}) · "
        f"[Report a problem]({REPO}/issues) · "
        f"[Hosting repository]({HOSTING_PAGE})"
    )


# --- PMTiles -----------------------------------------------------------------
def pmtiles_layers(path: Path) -> dict[str, list[str]]:
    """Vector layer name -> attribute names, read from a PMTiles v3 header."""
    with path.open("rb") as fh:
        header = fh.read(127)
        if header[:7] != b"PMTiles":
            raise ValueError(f"{path} is not PMTiles v3")
        meta_off, meta_len = struct.unpack("<QQ", header[24:40])
        compression = header[97]
        fh.seek(meta_off)
        raw = fh.read(meta_len)
    if compression == 2:
        raw = gzip.decompress(raw)
    meta = json.loads(raw)
    return {layer["id"]: sorted(layer.get("fields", {}).keys())
            for layer in meta.get("vector_layers", [])}


def geometry_kinds(parquet: Path) -> set[str]:
    """{'point'}, {'line'}, {'polygon'} or a mix, from the GeoParquet `geo` metadata.

    gpio writes `geometry_types` on every file this catalog publishes. A file without it
    returns an empty set, and the caller then adds no geometry-specific tiling flag.
    """
    import pyarrow.parquet as pq

    md = pq.read_schema(parquet).metadata or {}
    geo = json.loads(md.get(b"geo", b"{}") or b"{}")
    col = (geo.get("columns") or {}).get(geo.get("primary_column", "geometry"), {})
    out = set()
    for g in col.get("geometry_types") or []:
        g = g.lower()
        if "point" in g:
            out.add("point")
        elif "linestring" in g:
            out.add("line")
        elif "polygon" in g:
            out.add("polygon")
    return out


# Tiling defaults, by what the file holds. tylertoo thins coarse zooms twice over: a
# per-level density budget, and a cell-winner grid. Both are meant for basemap layers that
# must stay legible under labels. A catalog layer is read on its own, and a reader opening
# the world view wants to see where the data is, so this catalog thins only as far as the
# per-tile byte budget demands.
#
# - Points: turn the density budget off and shrink the thinning cell. Port, anchorage,
#   platform and piracy-incident points cluster hard along coasts and in a few sea areas,
#   which is exactly what the density budget thins away; a reader opening the world view
#   wants to see those clusters. The per-tile byte budget still applies.
# - Polygons: no default. Unlike the sibling catalog's airfields, most polygons here (EEZs,
#   high seas, FAO areas, IHO sea areas, large MPAs) are degrees across and draw fine at z0,
#   so the sibling's `--collapse` would be wrong for them. A builder whose polygons *are*
#   sub-pixel at low zoom (harbour and anchorage areas, cable protection zones, small MPAs)
#   passes `--collapse --polygon-visibility 0` itself and gives its styles the circle layer
#   from `eunat.poly_layers` that draws the collapsed point. That layer keeps to point
#   features (eunat.POINT_ONLY): an unfiltered circle layer draws every polygon vertex.
# - Lines: left alone (submarine cables, pipelines, fairways, traffic separation schemes).
#   tylertoo has no line-to-point collapse.
# Each entry gives the flags to add, and the flags that mean the builder decides this itself.
# The maintainer wants low zooms to show lots of data: tylertoo's default
# point thinning (grid cell 4 x GSD) thins far too much there
# (https://github.com/geoparquet-io/tylertoo/issues/947). A 1 x GSD cell
# keeps ~16x more points per tile; the size valve still bounds tile bytes.
TILING_DEFAULTS = {
    "point": {
        "flags": ["--point-thinning", "1"],
        "overrides": ("--point-thinning", "--verbatim", "--cluster"),
    },
}


def tylertoo(parquet: Path, pmtiles: Path, *, layer: str, name: str, description: str,
             attribution: str, include: list[str], extra: list[str] | None = None,
             max_zoom: str = "auto:12", memory: str = "1500MB") -> dict:
    """Tile one GeoParquet into PMTiles with tylertoo; returns stats + the command shown in docs."""
    spill = parquet.parent.parent / "spill"
    spill = TMP / "spill"
    spill.mkdir(parents=True, exist_ok=True)
    cmd = [BIN / "tylertoo", "tiles", parquet, pmtiles, "--layer-name", layer,
           "--max-zoom", max_zoom, "--name", name, "--description", description,
           "--attribution", attribution, "--spill-dir", spill, "--memory-limit", memory, "-f"]
    extra = list(extra or [])
    kinds = geometry_kinds(parquet)
    for kind, spec in TILING_DEFAULTS.items():
        if kind in kinds and not any(f in extra for f in spec["overrides"]):
            cmd += spec["flags"]
    cmd += extra
    for p in include:
        cmd += ["--include-property", p]
    run(cmd)
    stats = json.loads(run([BIN / "tylertoo", "stats", "--json", pmtiles]).stdout)
    zooms = [z["z"] for z in stats["per_zoom"]]
    by = {z["z"]: z for z in stats["per_zoom"]}
    shown = " ".join(str(c) if " " not in str(c) else f'"{c}"' for c in cmd)
    shown = (shown.replace(str(parquet), parquet.name).replace(str(pmtiles), pmtiles.name)
             .replace(str(BIN) + "/", "").replace(str(spill), "<tmp dir>"))
    return {"zmin": min(zooms), "zmax": max(zooms), "command": shown,
            "z0_bytes": by[min(zooms)]["max_bytes"],
            "max_tile_bytes": max(z["max_bytes"] for z in stats["per_zoom"])}


def ensure_geo_metadata(path: Path) -> None:
    """Add GeoParquet `geo` metadata to a plain-WKB parquet file that lacks it.

    gpio 1.7 reads an un-annotated BINARY column as a blob and fails on ST_XMin.
    The geometry is WKB in OGC:CRS84, as every builder here writes it.
    """
    import pyarrow.parquet as pq
    schema = pq.read_schema(path)
    if b"geo" in (schema.metadata or {}):
        return
    from pyproj import CRS
    crs = CRS.from_user_input("OGC:CRS84").to_json_dict()
    geo = {"version": "1.1.0", "primary_column": "geometry",
           "columns": {"geometry": {"encoding": "WKB", "geometry_types": [],
                                    "crs": crs}}}
    table = pq.read_table(path)
    table = table.replace_schema_metadata({**(schema.metadata or {}), b"geo": json.dumps(geo).encode()})
    pq.write_table(table, path, compression="zstd")


def gpio_sort(unsorted: Path, out: Path, row_group_size: int = 16384) -> str:
    """Hilbert-sort, write GeoParquet 2.0 with a bbox covering column, zstd.

    GeoParquet 2.0 stores geometry as the Parquet GEOMETRY logical type, so
    readers prune row groups from the column-chunk bounding boxes; the bbox
    covering column stays for 1.x readers. Row groups of ~10k rows let a
    reader skip most of a file on a bbox filter.
    """
    ensure_geo_metadata(unsorted)
    run([BIN / "gpio", "sort", "hilbert", "--add-bbox", "--geoparquet-version", "2.0",
         "--compression", "zstd", "--row-group-size", str(row_group_size), "--overwrite", unsorted, out])
    chk = subprocess.run([str(BIN / "gpio"), "check", "all", str(out)], capture_output=True, text=True)
    return " | ".join(line.strip() for line in chk.stdout.splitlines() if line.strip())[:600]


# --- Rasters: Cloud-Optimized GeoTIFF ----------------------------------------
# The sibling catalog builds only vectors. Several collections here are rasters
# (World Bank shipping-traffic density, GEBCO bathymetry, NASA distance to shore,
# GFW distance from port), and a raster asset in this catalog is always a COG.
COG_TYPE = "image/tiff; application=geotiff; profile=cloud-optimized"
RASTER_EXT = "https://stac-extensions.github.io/raster/v1.1.0/schema.json"
PROJ_EXT = "https://stac-extensions.github.io/projection/v2.0.0/schema.json"


def _bundled_proj_data() -> str | None:
    """rasterio's own PROJ database, when it ships one.

    The rasterio and rio-cogeo wheels bundle a newer PROJ than a conda GDAL
    install, and a conda environment exports PROJ_DATA pointing at the older
    database. PROJ then refuses to open it ("DATABASE.LAYOUT.VERSION.MINOR = 5
    whereas a number >= 6 is expected"), so every rasterio call fails while the
    GDAL command-line tools, which need the conda database, keep working. The
    two cannot share one PROJ_DATA, so rasterio gets its own.
    """
    try:
        import rasterio
    except ImportError:
        return None
    path = Path(rasterio.__file__).parent / "proj_data"
    return str(path) if (path / "proj.db").exists() else None


def rasterio_env() -> dict[str, str]:
    """os.environ with PROJ_DATA pointed at rasterio's bundled PROJ database."""
    import os

    env = dict(os.environ)
    bundled = _bundled_proj_data()
    if bundled:
        env["PROJ_DATA"] = bundled
        env.pop("PROJ_LIB", None)
    return env


@contextlib.contextmanager
def rasterio_proj():
    """Point this process's PROJ at rasterio's bundled database, then put it back.

    Wrap in-process rasterio work in this; GDAL command-line calls outside it
    keep the environment's own PROJ_DATA. See _bundled_proj_data.
    """
    import os

    bundled = _bundled_proj_data()
    if not bundled:
        yield
        return
    previous = os.environ.get("PROJ_DATA")
    os.environ["PROJ_DATA"] = bundled
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("PROJ_DATA", None)
        else:
            os.environ["PROJ_DATA"] = previous


def have(tool: str) -> bool:
    """True when `tool` is on PATH (or beside the interpreter)."""
    import shutil

    return bool(shutil.which(tool) or shutil.which(str(BIN / tool)))


def cog(src: Path, out: Path, *, overwrite: bool = True, extra: list[str] | None = None) -> str:
    """Convert a GeoTIFF to a Cloud-Optimized GeoTIFF. Returns the command that was run.

    Prefers `rio cogeo create` (rio-cogeo), which writes the COG with internal
    overviews and validates the layout; falls back to GDAL's own COG driver.
    DEFLATE keeps the files readable by every GDAL build and by DuckDB's spatial
    reader, and AUTO overviews let a reader open a world view in one range request.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and not overwrite:
        return "skipped: output exists"
    extra = list(extra or [])
    env = None
    if have("rio"):
        cmd = [BIN / "rio", "cogeo", "create", src, out, "--cog-profile", "deflate",
               "--overview-resampling", "average", *extra]
        env = rasterio_env()  # rio needs its own PROJ database; see _bundled_proj_data
    elif have("gdal_translate"):
        cmd = ["gdal_translate", "-of", "COG", "-co", "COMPRESS=DEFLATE",
               "-co", "OVERVIEWS=AUTO", *extra, src, out]
    else:
        raise SystemExit("no COG writer: install rio-cogeo (pip install rio-cogeo) or GDAL")
    run(cmd, env=env)
    shown = " ".join(str(c) for c in cmd)
    return shown.replace(str(src), src.name).replace(str(out), out.name).replace(str(BIN) + "/", "")


def gdal_info(path: Path | str, *, stats: bool = True) -> dict:
    """`gdalinfo -json` for one raster.

    `stats=False` skips the statistics pass, which reads every pixel: use it when
    only the grid, the transform or the data type is wanted. A statistics pass
    over a multi-gigabyte source also leaves a `.aux.xml` cache beside the file.
    """
    if not have("gdalinfo"):
        raise SystemExit("gdalinfo is not on PATH: install GDAL to describe a raster asset")
    cmd = ["gdalinfo", "-json", *(["-stats"] if stats else []), path]
    return json.loads(run(cmd).stdout)


def raster_fields(path: Path) -> dict:
    """`proj:` and `raster:bands` STAC fields for a COG, read from gdalinfo -json.

    GDAL 3.5 and later put the STAC spellings under a top-level `stac` key; older
    builds do not, so the shape, transform and CRS are rebuilt from the plain keys
    and each band is described from `bands[]`. Put the result on the asset, and add
    RASTER_EXT and PROJ_EXT to the collection's `stac_extensions`.
    """
    info = gdal_info(path)
    stac = info.get("stac") or {}
    out: dict[str, Any] = {}
    size = info.get("size") or []
    out["proj:shape"] = stac.get("proj:shape") or ([size[1], size[0]] if len(size) == 2 else None)
    gt = info.get("geoTransform")
    out["proj:transform"] = stac.get("proj:transform") or (
        [gt[1], gt[2], gt[0], gt[4], gt[5], gt[3], 0.0, 0.0, 1.0] if gt else None)
    cs = info.get("coordinateSystem") or {}
    code = cs.get("epsg") or (stac.get("proj:epsg") if "proj:epsg" in stac else None)
    if code:
        out["proj:code"] = f"EPSG:{code}" if not str(code).startswith("EPSG:") else str(code)
    elif stac.get("proj:wkt2") or cs.get("wkt"):
        out["proj:wkt2"] = stac.get("proj:wkt2") or cs.get("wkt")
    # GDAL's own `stac.raster:bands` is thin and one key behind the extension: it
    # spells the statistics object `stats`, which raster v1.1 calls `statistics`,
    # and it omits nodata, unit, scale and offset. Start from the plain `bands[]`,
    # which has all of them, and let GDAL's block fill any gap.
    stac_bands = stac.get("raster:bands") or []
    bands = []
    for i, b in enumerate(info.get("bands", [])):
        band: dict[str, Any] = {"data_type": (b.get("type") or "").lower()}
        for src_key, dst_key in (("noDataValue", "nodata"), ("scale", "scale"),
                                 ("offset", "offset"), ("unit", "unit")):
            if b.get(src_key) not in (None, ""):
                band[dst_key] = b[src_key]
        md = b.get("metadata", {}).get("", {})
        stats = {k: float(md[v]) for k, v in
                 (("minimum", "STATISTICS_MINIMUM"), ("maximum", "STATISTICS_MAXIMUM"),
                  ("mean", "STATISTICS_MEAN"), ("stddev", "STATISTICS_STDDEV"))
                 if v in md}
        extra = dict(stac_bands[i]) if i < len(stac_bands) else {}
        stats = stats or extra.pop("stats", None) or extra.pop("statistics", None)
        extra.pop("stats", None)
        extra.pop("statistics", None)
        if stats:
            band["statistics"] = stats
        for key, value in extra.items():
            band.setdefault(key, value)
        bands.append(band)
    out["raster:bands"] = bands or stac_bands
    return {k: v for k, v in out.items() if v is not None}


def overview_widths(band: dict) -> list[int]:
    """Pixel widths of a band's overview levels, largest first.

    `gdalinfo -json` reports each level as `{"size": [width, height]}`, not as a
    number, so a builder quoting overview sizes in its documentation needs this
    rather than `band["overviews"]` itself.
    """
    out = []
    for level in band.get("overviews", []):
        out.append(level["size"][0] if isinstance(level, dict) else int(level))
    return out


def cog_asset(path: Path, title: str, *, description: str | None = None,
              key: str = "data") -> tuple[str, dict]:
    """A `data`-role COG asset, with its `proj:` and `raster:bands` fields."""
    a: dict[str, Any] = {
        "href": f"./{path.name}",
        "type": COG_TYPE,
        "title": title,
        "roles": ["data"],
        "file:size": path.stat().st_size,
        "file:checksum": checksum(path),
        **raster_fields(path),
    }
    if description:
        a["description"] = description
    return key, a


# --- Raster styles -----------------------------------------------------------
# A COG is not a MapLibre source. MapLibre reads raster tiles, so a style for a
# raster collection points a `raster` source at a dynamic tiler that serves
# {z}/{x}/{y} PNGs from the published COG over HTTP range requests. TITILER is
# the public TiTiler demo (https://developmentseed.org/titiler/), which every
# reader can use without deploying anything; swap the host for your own TiTiler,
# rio-tiler service or GDAL-backed tiler and the rest of the URL is unchanged.
#
# No legend ever renders for a raster collection. portolan-browser derives a
# legend only from `fill-color` or `circle-color` with a `match` or `step`
# expression (see docs/research/styles-plan.md "Legend mechanics"); a `raster`
# layer carries neither, so every raster style description must say in words
# what its colours mean.
TITILER = "https://titiler.xyz"


def titiler_tiles(cog_url: str, params: dict[str, Any]) -> str:
    """A {z}/{x}/{y} PNG tile template for one COG, rendered by TiTiler.

    A `colormap` parameter is a JSON document (TiTiler reads intervals as
    `[[[min, max], [r, g, b, a]], ...]`), so lists and dicts are serialised as
    JSON rather than as Python repr.
    """
    from urllib.parse import urlencode

    flat = {"url": cog_url}
    for key, value in params.items():
        flat[key] = json.dumps(value, separators=(",", ":")) if isinstance(
            value, (list, dict)) else value
    return f"{TITILER}/cog/tiles/WebMercatorQuad/{{z}}/{{x}}/{{y}}.png?{urlencode(flat)}"


def cog_url(collection_id: str, cog_name: str) -> str:
    """The public URL of a COG asset in this catalog."""
    return f"{PUBLIC_BASE}/{coll_path(collection_id)}/{cog_name}"


def raster_style_doc(collection_id: str, cog_name: str, name: str, *,
                     params: dict[str, Any], attribution: str,
                     opacity: float = 1.0, resampling: str = "nearest",
                     bounds: list[float] | None = None, maxzoom: int = 12,
                     source_id: str | None = None) -> dict:
    """A MapLibre style for one COG, served as raster tiles by TiTiler.

    `params` are TiTiler query parameters (`rescale`, `colormap_name`,
    `colormap`, `expression`, `algorithm`, `nodata`), so one COG yields as many
    readings as the data supports. Never produces a legend: see TITILER above.
    """
    sid = source_id or coll_path(collection_id).replace("/", "-")
    src: dict[str, Any] = {
        "type": "raster",
        "tiles": [titiler_tiles(cog_url(collection_id, cog_name), params)],
        "tileSize": 256,
        "minzoom": 0,
        "maxzoom": maxzoom,
        "attribution": attribution,
    }
    if bounds:
        src["bounds"] = [round(v, 6) for v in bounds]
    return {
        "version": 8,
        "name": name,
        "metadata": {"portolan:collection": coll_path(collection_id),
                     "portolan:legend": "none (raster layer)"},
        "sources": {sid: src},
        "layers": [{
            "id": f"{sid}-raster",
            "type": "raster",
            "source": sid,
            "paint": {"raster-opacity": opacity, "raster-resampling": resampling},
        }],
    }


def xyz_link(collection_id: str, cog_name: str, params: dict[str, Any],
             title: str) -> dict:
    """A web-map-links `xyz` link for a COG, for a client that wants tiles only."""
    # PTL-LNK-006 rejects a literal {z}/{x}/{y} in a link href (RFC 3986), so
    # the placeholders are percent-encoded here. The MapLibre styles keep the
    # literal template, because a style `tiles` array is not a link.
    href = titiler_tiles(cog_url(collection_id, cog_name), params)
    for ch, enc in (("{", "%7B"), ("}", "%7D")):
        href = href.replace(ch, enc)
    return {"rel": "xyz", "href": href,
            "type": "image/png", "title": title}


# --- Styles ------------------------------------------------------------------
def _luminance(hex_colour: str) -> float | None:
    if not (isinstance(hex_colour, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", hex_colour)):
        return None
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(colour):
    lum = _luminance(colour)
    if lum is None:
        return "rgba(20,20,20,0.55)"
    return "rgba(20,20,20,0.6)" if lum > 0.18 else "rgba(255,255,255,0.85)"


def _mirror(expr):
    if isinstance(expr, str):
        return _contrast(expr)
    if not isinstance(expr, list) or not expr:
        return "rgba(20,20,20,0.55)"
    if expr[0] == "match":
        out = ["match", expr[1]]
        pairs = expr[2:-1]
        for i in range(0, len(pairs), 2):
            out += [pairs[i], _mirror(pairs[i + 1])]
        return out + [_mirror(expr[-1])]
    if expr[0] == "step":
        out = ["step", expr[1], _mirror(expr[2])]
        for i in range(3, len(expr) - 1, 2):
            out += [expr[i], _mirror(expr[i + 1])]
        return out
    return "rgba(20,20,20,0.55)"


def polish_styles(coll_dir: Path) -> None:
    """Give every match/step-coloured circle layer a per-class contrast stroke.

    Keeps pale and dark palette ends visible on light and dark basemaps.
    Idempotent; runs inside write_collection before style checksums.
    """
    for path in sorted((coll_dir / "styles").glob("*.json")):
        style = json.loads(path.read_text())
        changed = False
        for layer in style.get("layers", []):
            if layer.get("type") != "circle":
                continue
            paint = layer.setdefault("paint", {})
            colour = paint.get("circle-color")
            if not (isinstance(colour, list) and colour and colour[0] in ("match", "step")):
                continue
            if layer.get("metadata", {}).get("keep-stroke"):
                continue
            stroke = _mirror(colour)
            if paint.get("circle-stroke-color") != stroke:
                paint["circle-stroke-color"] = stroke
                changed = True
            width = ["interpolate", ["linear"], ["zoom"], 0, 0.3, 6, 0.5, 10, 0.9, 14, 1.2]
            if paint.get("circle-stroke-width") != width:
                paint["circle-stroke-width"] = width
                changed = True
            paint.pop("circle-stroke-opacity", None)
        if changed:
            path.write_text(json.dumps(style, indent=2, ensure_ascii=False) + "\n")


def match(field, pairs, fallback="#d9d9d9"):
    expr = ["match", ["get", field]]
    for k, v in pairs:
        expr += [k, v]
    return expr + [fallback]


def step(field, base, edges):
    expr = ["step", ["get", field], base]
    for edge, col in edges:
        expr += [edge, col]
    return expr


def style_doc(collection_id: str, pmtiles_name: str, name: str, layers: list[dict],
              attribution: str, labels: bool = False, source_id: str | None = None) -> dict:
    sid = source_id or collection_id
    s = {
        "version": 8,
        "name": name,
        "metadata": {"portolan:collection": coll_path(collection_id)},
        "sources": {sid: {"type": "vector", "url": f"pmtiles://../{pmtiles_name}",
                          "attribution": attribution}},
        "layers": layers,
    }
    if labels:
        s["glyphs"] = GLYPHS
    return s


def write_style_files(coll_dir: Path, styles: dict[str, dict]) -> None:
    sd = coll_dir / "styles"
    sd.mkdir(parents=True, exist_ok=True)
    for old in sd.glob("*.json"):
        if old.name not in styles:
            old.unlink()
    for fn, doc in styles.items():
        (sd / fn).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def style_asset(coll_dir: Path, filename: str, title: str, default: bool, description: str) -> dict:
    path = coll_dir / "styles" / filename
    return {
        "href": f"./styles/{filename}",
        "type": STYLE_TYPE,
        "title": title,
        "description": description,
        "roles": ["style", "default"] if default else ["style"],
        "file:size": path.stat().st_size,
        "file:checksum": checksum(path),
    }


# --- Providers and licensing from the registry -----------------------------------
def providers(collection_id: str) -> list[dict]:
    t = entry(collection_id)
    # PTL-PRV-002: exactly one provider carries the host role, and it is this
    # catalog. A registry provider that only hosted the producer's own copy
    # (CEDA for GEBCO, NCEI for the gazetteer) loses the role. A provider with
    # no other role stays listed without roles, so the attribution survives.
    out = []
    for p in t["providers"]:
        roles = [r for r in p.get("roles", []) if r != "host"]
        q = {k: v for k, v in p.items() if k != "roles"}
        if roles:
            q["roles"] = roles
        out.append(q)
    return [*out, HOST_PROVIDER]


def license_link(collection_id: str) -> dict:
    t = entry(collection_id)
    return {"rel": "license", "href": t["license_url"], "type": "text/html",
            "title": t["license_title"]}


# The four license classes, in the order the catalog documents them. The meanings are the
# ones AGENTS.md "Licenses: prominent, not structural" fixes; make_catalog.py writes them
# into the root and group READMEs, and every collection carries `license:<class>` as a STAC
# keyword so a browser or an agent can filter on it.
LICENSE_CLASSES = {
    "open": "Public domain, CC0 or CC BY. Use it for anything, with attribution where the "
            "producer asks for it.",
    "share-alike": "ODbL or CC BY-SA. Attribution, and a derived database must be released "
                   "under the same terms.",
    "noncommercial": "Any non-commercial term. Not usable in a commercial product.",
    "link-only": "The producer's terms forbid redistribution, so no data is mirrored here. "
                 "The collection holds the metadata and links to the producer's own download.",
}


def license_class(collection_id: str) -> str:
    cls = entry(collection_id).get("license_class")
    if cls not in LICENSE_CLASSES:
        raise ValueError(f"{collection_id}: license_class is {cls!r}, "
                         f"not one of {', '.join(LICENSE_CLASSES)}")
    return cls


def license_keyword(collection_id: str) -> str:
    return f"license:{license_class(collection_id)}"


def is_link_only(collection_id: str) -> bool:
    """True when the producer's terms forbid mirroring: metadata and links only."""
    return entry(collection_id).get("license_class") == "link-only"


# --- Collection writer -------------------------------------------------------------
def data_asset(path: Path, title: str, *, row_count: int | None, description: str | None = None,
               primary_geometry: str | None = "geometry", key: str = "data") -> tuple[str, dict]:
    a = {
        "href": f"./{path.name}",
        "type": "application/vnd.apache.parquet",
        "title": title,
        "roles": ["data"],
        "file:size": path.stat().st_size,
        "file:checksum": checksum(path),
    }
    if description:
        a["description"] = description
    if primary_geometry:
        a["table:primary_geometry"] = primary_geometry
    if row_count is not None:
        a["table:row_count"] = row_count
    return key, a


def write_collection(
    *,
    collection_id: str,
    title: str,
    description: str,
    keywords: list[str],
    bbox: list[float],
    temporal: tuple[str, str | None],
    row_count: int | None,
    columns: list[dict],
    data_path: Path | None,
    data_title: str | None,
    pmtiles_path: Path | None,
    pmtiles_title: str | None,
    styles: list[dict],
    extra_assets: dict | None = None,
    extra_links: list[dict] | None = None,
    primary_geometry: str | None = "geometry",
    extra_fields: dict | None = None,
) -> dict:
    """Write catalog/<group>/<id>/collection.json and return it.

    `styles`: list of {"file", "title", "description", "default"}; the style
    JSON files must already exist under the collection's styles/ directory.
    `temporal`: (start, end) ISO datetimes; end None = open.
    The source page (`via`), license, providers and attribution come from
    tools/sources.json.

    A `link-only` collection (the producer's terms forbid mirroring) passes
    `data_path=None`, `pmtiles_path=None`, `styles=[]` and `row_count=None`: it
    gets no data asset and no table fields, only its metadata and its links.
    """
    t = entry(collection_id)
    if is_link_only(collection_id) and data_path is not None:
        raise ValueError(f"{collection_id} is link-only: it must carry no data asset")
    cpath = coll_path(collection_id)
    g = group(collection_id)
    coll_dir = CATALOG / cpath
    coll_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{cpath}/collection.json"
    up = "../" * (cpath.count("/") + 1)

    assets: dict[str, Any] = {}
    if data_path is not None:
        k, a = data_asset(data_path, data_title, row_count=row_count,
                          primary_geometry=primary_geometry)
        assets[k] = a
    layers: dict[str, list[str]] = {}
    if pmtiles_path is not None:
        layers = pmtiles_layers(pmtiles_path)
        assets["pmtiles"] = {
            "href": f"./{pmtiles_path.name}",
            "type": "application/vnd.pmtiles",
            "title": pmtiles_title,
            "roles": ["visual"],
            "file:size": pmtiles_path.stat().st_size,
            "file:checksum": checksum(pmtiles_path),
            "pmtiles:layers": list(layers),
        }
    if styles:
        if sum(bool(s["default"]) for s in styles) != 1:
            raise ValueError("exactly one style must be the default")
        polish_styles(coll_dir)
        for s in styles:
            assets["style-" + Path(s["file"]).stem] = style_asset(
                coll_dir, s["file"], s["title"], s["default"], s["description"])
    thumb = coll_dir / "thumbnail.png"
    if thumb.exists():
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png",
            "title": "Thumbnail rendered from the default style",
            "roles": ["thumbnail"],
            "file:size": thumb.stat().st_size, "file:checksum": checksum(thumb),
        }
    for src in t.get("source_assets", []):
        if src["key"] in assets:
            raise SystemExit(
                f"{t['id']}: registry source_assets key {src['key']!r} collides "
                f"with a built asset; rename it (e.g. source-<name>)")
        assets[src["key"]] = {
            "href": src["href"], "type": src["type"], "title": src["title"],
            "roles": src.get("roles", ["source"]),
            **({"description": src["description"]} if src.get("description") else {}),
        }
    if extra_assets:
        assets.update(extra_assets)

    links = [
        {"rel": "root", "href": f"{up}catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": g["title"]},
        {"rel": "self", "href": json_url(rel), "type": "application/json", "title": title},
        icon_link(up, collection_id, f"{title} icon"),
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Collection README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Collection agent guide"},
        {"rel": "via", "href": t["source_page"], "type": "text/html",
         "title": f"{t['source_name']} (original source)"},
        license_link(collection_id),
    ]
    for extra in t.get("links", []):
        links.append(extra)
    if pmtiles_path is not None:
        links.append({"rel": "pmtiles", "href": f"./{pmtiles_path.name}",
                      "type": "application/vnd.pmtiles", "title": pmtiles_title,
                      "pmtiles:layers": list(layers)})
    links += navigation_links(rel, title)
    if extra_links:
        links.extend(extra_links)

    # The web-map-links extension's schema requires at least one link whose
    # `rel` is xyz/wms/wmts/tilejson/pmtiles/3d-tiles whenever it is declared
    # (https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json); only
    # a `pmtiles_path` collection ever adds such a link (the "pmtiles" rel
    # above), so declaring the extension on a link-only or otherwise mapless
    # collection fails validation. Likewise table:columns/table:row_count only
    # ever apply when there is a data asset to describe.
    extensions = [PORTOLAN_SCHEMA, FILE_EXT]
    if data_path is not None or columns:
        extensions.append(TABLE_EXT)
    if pmtiles_path is not None or any(link.get("rel") == "pmtiles" for link in links):
        extensions.append(WEB_MAP_LINKS_EXT)
    coll: dict[str, Any] = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": extensions,
        "id": cpath,
        "title": title,
        "description": description,
        "license": t["license"],
        "keywords": [*keywords, license_keyword(collection_id)]
        if license_keyword(collection_id) not in keywords else keywords,
        "providers": providers(collection_id),
        "attribution": t["attribution"],
        "extent": {
            "spatial": {"bbox": [[round(v, 6) for v in bbox]]},
            "temporal": {"interval": [[temporal[0], temporal[1]]]},
        },
        "updated": now_iso(),
        "assets": assets,
        "links": links,
    }
    if row_count is not None:
        coll["table:row_count"] = row_count
    if columns:
        coll["table:columns"] = columns
    if primary_geometry and data_path is not None:
        coll["table:primary_geometry"] = primary_geometry
    if t.get("release"):
        coll["maritime:source_release"] = t["release"]
    if extra_fields:
        coll.update(extra_fields)
    (coll_dir / "collection.json").write_text(json.dumps(coll, indent=2, ensure_ascii=False) + "\n")
    return coll


def citation(collection_id: str) -> str:
    t = entry(collection_id)
    return t.get("citation") or f"{t['source_name']}."


def license_notice(collection_id: str) -> str:
    """The license line a collection README and description open with.

    AGENTS.md "Licenses: prominent, not structural": the producer's own words with
    the URL, a bold notice first for `noncommercial` and `link-only`, and the
    share-alike obligation stated for `share-alike`.
    """
    t = entry(collection_id)
    cls = license_class(collection_id)
    line = f"License: [{t['license_title']}]({t['license_url']})."
    if cls == "link-only":
        return ("**No data is mirrored here.** The producer's terms forbid redistribution, so "
                "this collection holds the metadata and links to the producer's own download "
                f"page. {line}")
    if cls == "noncommercial":
        return ("**Non-commercial use only.** The producer's terms bar commercial use of this "
                f"data, and of anything derived from it. {line}")
    if cls == "share-alike":
        return (f"{line} Share-alike: attribution is required, and a database derived from this "
                "one must be released under the same terms.")
    return line


def write_readme(collection_id: str, body_markdown: str) -> None:
    """README.md = generated header + license notice + builder-supplied body + footer.

    The builder owns the body. Never edit README.md by hand; edit the builder.
    """
    t = entry(collection_id)
    cpath = coll_path(collection_id)
    coll = json.loads((CATALOG / cpath / "collection.json").read_text())
    rel = f"{cpath}/collection.json"
    a = coll["assets"]

    def size(b):
        return f"{b / 1e9:.2f} GB" if b >= 1e9 else f"{b / 1e6:.1f} MB"

    files = []
    for key, v in a.items():
        if "data" in v.get("roles", []) or key == "pmtiles" or v.get("type", "").endswith("pmtiles"):
            kind = ("GeoParquet" if v["type"].endswith("parquet")
                    else "COG" if "geotiff" in v["type"] else "PMTiles")
            name = Path(v["href"]).name
            url = (v["href"] if v["href"].startswith(("http://", "https://"))
                   else f"{PUBLIC_BASE}/{cpath}/{name}")  # absolute: served by another catalog
            files.append(f"| {kind} | [`{name}`]({url}) | {size(v['file:size'])} |")
    styles = [v for k, v in a.items() if k.startswith("style-")]
    style_rows = "\n".join(
        f"| {s['title']}{' (default)' if 'default' in s['roles'] else ''} | {s['description']} |"
        for s in styles)
    style_block = f"""## Map styles

| Style | What it shows |
|---|---|
{style_rows}
""" if styles else ""
    sources_rows = "\n".join(
        f"- [{s['title']}]({s['href']})" for s in t.get("source_assets", []))
    rows = coll.get("table:row_count")
    # A raster collection has files but no rows: it is described by `raster:bands`
    # and `proj:` on the COG asset, not by `table:row_count` and `table:columns`.
    detail = (f"""Row count: {rows:,} (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries."""
              if rows is not None else
              """Pixel grid, CRS and per-band data type, nodata and statistics: `proj:` and
`raster:bands` on the data asset in [collection.json](collection.json). The
[agent guide](AGENTS.md) has the sampling recipes and the quirks.""")
    files_block = f"""## Files

| Asset | File | Size |
|---|---|---|
{chr(10).join(files)}

{detail}
""" if files else """## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.
"""
    text = f"""# {coll['title']}

{nav_markdown(rel)}

{license_notice(collection_id)}

{body_markdown.strip()}

{files_block}
{style_block}
## Source and license

Producer: {', '.join(f"[{p['name']}]({p['url']})" for p in t['providers'] if 'producer' in p['roles'])}.
Original source: [{t['source_name']}]({t['source_page']}).
{('Original files:' + chr(10) + chr(10) + sources_rows + chr(10)) if sources_rows else ''}
Mirrored release: **{t.get('release', 'see collection.json `updated`')}**.

License: [{t['license_title']}]({t['license_url']}). {t.get('license_note', '')}

Attribution: *{t['attribution']}*

Cite as: *{citation(collection_id)}*

{t.get('changes_note', 'Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.')}
The producer does not endorse this mirror.
"""
    (CATALOG / cpath / "README.md").write_text(re.sub(r"\n{3,}", "\n\n", text))
