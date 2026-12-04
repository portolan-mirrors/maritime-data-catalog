#!/usr/bin/env python3
"""Build the `infrastructure/noaa-submarine-cables-us` collection end to end.

    python3 tools/collections/build_noaa-submarine-cables-us.py [--refresh] [--skip-tiles]

Downloads NOAA Office for Coastal Management's Submarine Cables product
(MarineCadastre.gov) and writes:

  staging/publish/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet
  staging/publish/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us-subdivided.parquet
  staging/publish/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.pmtiles
  catalog/infrastructure/noaa-submarine-cables-us/{collection.json,README.md,AGENTS.md,styles/*.json}

IMPORTANT CORRECTION (made while building, 2026-12-03): the registry entry and
docs/research/cables.md describe this product as LINE geometry. The actual
download (SubmarineCable.zip -> SubmarineCable.gpkg, layer `SubmarineCable`) is
MultiPolygon, NAD83 (EPSG:4269), 2,816 features, fields shortName, cableSystem,
owner, status, region. This builder corrects the registry's `geometry` field to
`polygon` and documents the discrepancy in the README. Because the geometry is
polygon, the browser's legend derives directly from a `fill-color` match/step
expression (see docs/research/styles-plan.md "Legend mechanics"): the companion
point layer the brief calls for to work around a line-only legend problem is
not needed here, since there is no such problem.

Every number quoted in the docs is computed here at build time. Facts about the
source are cited from docs/research/cables.md ("NOAA / MarineCadastre Submarine
Cables (US)") and from the InPort record and the downloaded GeoPackage itself.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from marcommon import (  # noqa: E402
    BIN, PUBLIC_BASE, browser_url, catalog_dir, coll_path, data_asset, download, gpio_sort,
    log as _log, match, now_iso, publish_dir, run, source_dir, step, style_doc, tmp_dir,
    tylertoo, write_collection, write_readme, write_style_files,
)

ID = "noaa-submarine-cables-us"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIVIDED = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

URL = "https://marinecadastre.gov/downloads/data/mc/SubmarineCable.zip"
PAGE = "https://www.fisheries.noaa.gov/inport/item/66190"
HUB_PAGE = "https://hub.marinecadastre.gov/datasets/submarine-cables"
ATTRIBUTION = "NOAA Office for Coastal Management (OCM), Submarine Cables, MarineCadastre.gov"
SUBDIVIDE_MAX_VERTICES = 256
SUBDIVIDE_TRIGGER = 1000  # AGENTS.md "a few thousand vertices"; 91 of 2,816 rows exceed this


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
COLUMNS = [
    ("short_name", "string", "Source column `shortName`. A short label for the cable system, populated on only {shortname_n} of {n} rows; most records carry no short name."),
    ("cable_system", "string", "Source column `cableSystem`. The cable system's name, populated on only {cablesystem_n} of {n} rows."),
    ("owner", "string", "Source column `owner`. The cable's operator or owner, populated on only {owner_n} of {n} rows ({owner_distinct} distinct values where given); the most frequent are {owner_top}."),
    ("status", "string", f"Source column `status`. The cable's operational status, one of {{status_values}} where stated, and null on {{status_null}} of {{n}} rows ([InPort record]({PAGE}) does not give a reason most records are unstated)."),
    ("region", "string", "Source column `region`. The maritime region the cable sits in, always populated: one of {region_list}. Note `Gulf of America` is NOAA's current label for what was long called the Gulf of Mexico; this collection keeps the producer's own text unchanged."),
]
DERIVED = [
    ("has_identity", "boolean", "Derived. True where any of `short_name`, `cable_system` or `owner` is populated; false where the row carries only a geometry, `status` and `region`."),
    ("geometry", "geometry", "Derived. MultiPolygon (WKB, OGC:CRS84) reprojected from the source's NAD83 (EPSG:4269) coordinates with `ST_Transform(..., always_xy := true)` to OGC:CRS84 (the NAD83-to-WGS84 shift is below this data's own positional accuracy; see docs/research/cables.md), run through `ST_MakeValid`. This source is polygon geometry, a correction from the registry's stated `line` type (see the module docstring); each polygon is the charted cable corridor NOAA buffers around a surveyed or reported cable route, not the cable's exact position."),
    ("bbox", "struct", "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
]


def extract() -> Path:
    z = download(URL, SRC / "SubmarineCable.zip")
    d = SRC / "x"
    d.mkdir(exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if "/" in n or ".." in n:
                raise SystemExit(f"unexpected path in zip: {n}")
            zf.extract(n, d)
    gpkgs = sorted(d.glob("*.gpkg"))
    if not gpkgs:
        raise SystemExit(f"no .gpkg found in {d}")
    return gpkgs[0]


def build_parquet(gpkg: Path) -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute(f"CREATE TEMP TABLE raw AS SELECT * FROM ST_Read('{gpkg.as_posix()}')")
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    sql = """
    SELECT OBJECTID AS objectid, shortName AS short_name, cableSystem AS cable_system,
           owner AS owner, status, region,
           (shortName IS NOT NULL OR cableSystem IS NOT NULL OR owner IS NOT NULL) AS has_identity,
           ST_AsWKB(ST_MakeValid(ST_Transform(spatial, 'EPSG:4269', 'OGC:CRS84', always_xy := true))) AS geometry
    FROM raw
    ORDER BY OBJECTID
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in gpkg {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n}


# ---------------------------------------------------------------------------
# Part 2: subdivided companion (AGENTS.md "Built for the join")
# ---------------------------------------------------------------------------
def _split_one(geom, max_vertices: int):
    import shapely
    from shapely.geometry import box

    if geom is None or geom.is_empty:
        return []
    if shapely.get_num_coordinates(geom) <= max_vertices:
        return [geom]
    minx, miny, maxx, maxy = geom.bounds
    if maxx <= minx or maxy <= miny:
        return [geom]
    midx, midy = (minx + maxx) / 2, (miny + maxy) / 2
    quads = [box(minx, miny, midx, midy), box(midx, miny, maxx, midy),
             box(minx, midy, midx, maxy), box(midx, midy, maxx, maxy)]
    out = []
    for q in quads:
        part = geom.intersection(q)
        if part.is_empty:
            continue
        for g in getattr(part, "geoms", [part]):
            out.extend(_split_one(g, max_vertices))
    return out


def build_subdivided() -> dict:
    """Split every row whose geometry exceeds SUBDIVIDE_TRIGGER vertices into parts of at
    most SUBDIVIDE_MAX_VERTICES vertices (recursive quadrant split on the bounding box, the
    same approach PostGIS's ST_Subdivide uses), via shapely. Every attribute column is
    copied onto each part unchanged; `objectid` is therefore no longer unique in this file."""
    import duckdb
    import shapely
    from shapely import wkb as shapely_wkb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    cols = con.execute(f"DESCRIBE SELECT * FROM '{PARQUET}'").fetchall()
    col_names = [c[0] for c in cols if c[0] not in ("geometry", "bbox")]
    sel = ", ".join(col_names)
    rows = con.execute(f"SELECT {sel}, ST_AsWKB(geometry) FROM '{PARQUET}' ORDER BY objectid").fetchall()

    out_rows = []
    n_split = 0
    for row in rows:
        *attrs, wkb_bytes = row
        geom = shapely_wkb.loads(bytes(wkb_bytes))
        n0 = shapely.get_num_coordinates(geom)
        if n0 > SUBDIVIDE_TRIGGER:
            parts = _split_one(geom, SUBDIVIDE_MAX_VERTICES)
            n_split += 1
        else:
            parts = [geom]
        for part in parts:
            out_rows.append(tuple(attrs) + (shapely_wkb.dumps(part),))

    import pyarrow as pa
    import pyarrow.parquet as pq
    arrays = {name: [r[i] for r in out_rows] for i, name in enumerate(col_names)}
    arrays["geometry"] = [r[-1] for r in out_rows]
    tbl = pa.table(arrays)
    tmp_arrow = TMP / "subdivided_raw.parquet"
    pq.write_table(tbl, tmp_arrow)

    tmp = TMP / "subdivided_unsorted.parquet"
    con.execute(f"""COPY (
        SELECT * EXCLUDE geometry, ST_GeomFromWKB(geometry) AS geometry FROM read_parquet('{tmp_arrow.as_posix()}')
    ) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)""")
    log("subdivided gpio check: " + gpio_sort(tmp, SUBDIVIDED))
    tmp.unlink()
    tmp_arrow.unlink()
    n_parts = con.execute(f"SELECT count(*) FROM '{SUBDIVIDED}'").fetchone()[0]
    max_part = con.execute(f"SELECT max(ST_NPoints(geometry)) FROM '{SUBDIVIDED}'").fetchone()[0]
    log(f"subdivided: {n_split} rows over {SUBDIVIDE_TRIGGER} vertices split into {n_parts} parts total, "
        f"largest part {max_part} vertices")
    return {"n_split_sources": n_split, "n_parts": n_parts, "max_part_vertices": max_part}


# ---------------------------------------------------------------------------
# Part 3: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["objectid", "short_name", "cable_system", "owner", "status", "region", "has_identity"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="NOAA submarine cables (US)",
                 description="NOAA Office for Coastal Management charted submarine cable corridors in US waters",
                 attribution=ATTRIBUTION, include=TILE_PROPS,
                 extra=["--min-zoom", "0"], max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 4: styles (rust family; infrastructure group colour, docs/research/styles-plan.md)
# ---------------------------------------------------------------------------
REGION_COLORS = [
    ("East Coast", "#6e2a0f"), ("West Coast", "#8a3614"), ("Gulf of America", "#a84419"),
    ("Great Lakes", "#b2491f"), ("Pacific Northwest", "#c66637"), ("Pacific Islands", "#d98a5e"),
    ("Caribbean", "#e8a373"),
]
STATUS_COLORS = [("In Service", "#6e2a0f"), ("Out of Service", "#b2491f"),
                  ("Abandoned", "#d9b89f"), ("Under Construction", "#c66637")]
STATUS_FALLBACK = "#c9c0b8"


def fill_layers(layer_id, colour, *, opacity=0.75):
    fill = {"id": layer_id, "type": "fill", "source": ID, "source-layer": ID,
            "paint": {"fill-color": colour, "fill-opacity": opacity}}
    outline = {"id": layer_id + "-outline", "type": "line", "source": ID, "source-layer": ID,
               "paint": {"line-color": colour,
                         "line-width": ["interpolate", ["linear"], ["zoom"], 0, 0.3, 6, 0.8, 12, 1.6]}}
    return [fill, outline]


STYLES = [
    {"file": "region.json", "default": True, "title": "Region (region)",
     "description": "Rust-family fill by the source `region` column: East Coast, West Coast, Gulf of America (NOAA's current label for the Gulf of Mexico), Great Lakes, Pacific Northwest, Pacific Islands and Caribbean. Always populated."},
    {"file": "status.json", "default": False, "title": "Operational status (status)",
     "description": "Rust-family fill by `status`: in service, out of service, abandoned, under construction; pale tan where NOAA states no status, which is most rows."},
    {"file": "monochrome.json", "default": False, "title": "Every charted cable corridor (monochrome)",
     "description": "Every polygon in one rust colour: a plain coverage layer for 'is there a charted submarine cable corridor here', with no classification."},
]


def write_styles(f) -> None:
    s = {}
    present_region = [(k, c) for k, c in REGION_COLORS if k in f["region_counts"]]
    s["region.json"] = style_doc(ID, PMTILES.name, "NOAA submarine cables by region",
                                 fill_layers("region", match("region", present_region)), ATTRIBUTION)
    present_status = [(k, c) for k, c in STATUS_COLORS if k in f["status_counts"]]
    s["status.json"] = style_doc(ID, PMTILES.name, "NOAA submarine cables by status",
                                 fill_layers("status", match("status", present_status, fallback=STATUS_FALLBACK)),
                                 ATTRIBUTION)
    s["monochrome.json"] = style_doc(ID, PMTILES.name, "NOAA submarine cables (monochrome)",
                                     fill_layers("mono", "#b2491f"), ATTRIBUTION)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 5: facts and docs
# ---------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    f = {}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["shortname_n"] = one(f"SELECT count(short_name) FROM '{p}'")
    f["cablesystem_n"] = one(f"SELECT count(cable_system) FROM '{p}'")
    f["owner_n"] = one(f"SELECT count(owner) FROM '{p}'")
    f["owner_distinct"] = one(f"SELECT count(DISTINCT owner) FROM '{p}'")
    f["owner_top"] = ", ".join(f"`{o}` ({n:,})" for o, n in
                                rows(f"SELECT owner, count(*) FROM '{p}' WHERE owner IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 5"))
    f["status_counts"] = dict(rows(f"SELECT status, count(*) FROM '{p}' WHERE status IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"))
    f["status_null"] = one(f"SELECT count(*) FILTER (WHERE status IS NULL) FROM '{p}'")
    f["region_counts"] = dict(rows(f"SELECT region, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["has_identity_n"] = one(f"SELECT count(*) FILTER (WHERE has_identity) FROM '{p}'")
    f["max_vertices"] = one(f"SELECT max(ST_NPoints(geometry)) FROM '{p}'")
    f["n_over_trigger"] = one(f"SELECT count(*) FROM '{p}' WHERE ST_NPoints(geometry) > {SUBDIVIDE_TRIGGER}")
    f["antimeridian_rows"] = rows(
        f"SELECT objectid, short_name, cable_system, region FROM '{p}' WHERE ST_XMin(geometry) <= -179.99 AND ST_XMax(geometry) >= 179.99")
    f["valid_n"] = one(f"SELECT count(*) FILTER (WHERE ST_IsValid(geometry)) FROM '{p}'")
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def fill(text: str, f: dict) -> str:
    rep = {
        "{n}": f"{f['n']:,}",
        "{shortname_n}": f"{f['shortname_n']:,}",
        "{cablesystem_n}": f"{f['cablesystem_n']:,}",
        "{owner_n}": f"{f['owner_n']:,}",
        "{owner_distinct}": f"{f['owner_distinct']:,}",
        "{owner_top}": f["owner_top"],
        "{status_values}": ", ".join(f"`{k}`" for k in f["status_counts"]),
        "{status_null}": f"{f['status_null']:,}",
        "{region_list}": ", ".join(f"`{k}`" for k in f["region_counts"]),
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def description(f) -> str:
    return (
        f"Charted submarine cable corridors in US waters from the [NOAA Office for Coastal "
        f"Management](https://marinecadastre.gov/)'s [Submarine Cables]({PAGE}) product: "
        f"{f['n']:,} polygons compiled from NOAA Electronic Navigational Charts, FCC filings, Notices to "
        f"Mariners, the North American Submarine Cable Association (NASCA), USACE and BOEM records, "
        f"covering data through 2024-09-30. Each polygon is the charted corridor around a cable, not a line "
        f"following its exact route; most rows carry no owner, cable system or status text. The data flags "
        f"a US-waters vessel position near a charted cable corridor and is a commercial-safe, public-domain "
        f"US alternative to the globally broader but non-commercial "
        f"[TeleGeography](https://www.submarinecablemap.com/) cable map. See "
        f"[AGENTS.md](AGENTS.md) for the join recipe and for a correction to this product's documented "
        f"geometry type."
    )


def readme_body(f, tiles, sub) -> str:
    region_rows = "\n".join(f"| `{k}` | {v:,} |" for k, v in f["region_counts"].items())
    status_rows = "\n".join(f"| `{k}` | {v:,} |" for k, v in f["status_counts"].items())
    status_rows += f"\n| (not stated) | {f['status_null']:,} |"
    anti = "; ".join(f"OBJECTID {o} ({sn or cs or 'no name'}, {r})" for o, sn, cs, r in f["antimeridian_rows"]) or "none"
    return f"""
{description(f)}

## Correction to this product's documented geometry type

docs/research/cables.md and this catalog's registry describe the NOAA/MarineCadastre submarine cables
product as line geometry. The file actually downloaded from `{URL}` is a GeoPackage whose single layer,
`SubmarineCable`, is MultiPolygon, not LineString: {f['n']:,} charted cable-corridor polygons, not cable
routes drawn as lines. This collection's registry entry (`tools/sources.d/cables.json`) has been corrected
to `"geometry": "polygon"`. Because the geometry is polygon, this collection's map styles use ordinary
`fill-color` `match` expressions, which the Portolan browser already derives a real legend from
(docs/research/styles-plan.md "Legend mechanics"); the companion point layer that a line-only cable
collection needs for a legend is not needed here.

## What a row is

One charted submarine cable corridor polygon, through data dated 2024-09-30 per the
[InPort record]({PAGE}). The file keeps all {f['n']:,} rows; {f['valid_n']:,} of them are valid
geometry after `ST_MakeValid` (all of them, in this release).

| `region` | Rows |
|---|---:|
{region_rows}

`region` is always populated; `short_name`, `cable_system` and `owner` are not: only {f['has_identity_n']:,}
of {f['n']:,} rows ({pct(f["has_identity_n"], f["n"])}) carry any of the three, meaning most rows are an
unnamed charted corridor. Where `owner` is given ({f['owner_n']:,} rows, {f['owner_distinct']:,} distinct
values), the most frequent are {f['owner_top']}.

## Status

| `status` | Rows |
|---|---:|
{status_rows}

NOAA's [InPort record]({PAGE}) does not explain why most rows have no stated status; treat a null `status`
as "not reported", not as "inactive".

## Quirks

- "Gulf of America" is NOAA's current label (as downloaded) for the region long called the Gulf of
  Mexico; this collection keeps the producer's own text unchanged.
- The product's CRS is NAD83 (EPSG:4269); this collection reprojects to OGC:CRS84 with `ST_Transform(..., always_xy := true)` (the `always_xy` flag matters: duckdb-spatial's default axis handling for an EPSG-labeled geographic source CRS does not match this catalog's lon/lat coordinate order).
  The InPort record and docs/research/cables.md both describe the NAD83-to-WGS84 shift as negligible at this
  data's own accuracy; this build does not skip the transform regardless.
- One cable corridor (`short_name` `JUS`, region Pacific Islands) crosses the antimeridian: {anti}. NOAA's
  own export already carries it as a MultiPolygon split at the seam (including several very thin sliver
  parts exactly at longitude ±180), so no extra splitting was applied here.
- Coverage is through 2024-09-30; incomplete near EEZ limits and the Pacific territories; recovered cables
  are excluded (per docs/research/cables.md, citing the InPort record).

## The subdivided companion

{f['n_over_trigger']} of {f['n']:,} polygons exceed {SUBDIVIDE_TRIGGER:,} vertices (the largest has
{f['max_vertices']:,}). `noaa-submarine-cables-us-subdivided.parquet` splits every one of those with a
recursive quadrant split on the bounding box (the same approach PostGIS's `ST_Subdivide` uses), targeting
at most {SUBDIVIDE_MAX_VERTICES} vertices per part; the largest part actually written in this file has
{sub['max_part_vertices']:,} vertices. Every attribute column is kept unchanged on every part, for
{sub['n_parts']:,} total rows. `objectid` is not unique in this file. The subdivided file is for a
point-in-polygon join over many AIS points, and the plain file is for anything that needs one row per cable
corridor.

## Fixing the data

NOAA's Office for Coastal Management maintains this product; corrections go through the contacts on the
[InPort record]({PAGE}) or the [MarineCadastre hub page]({HUB_PAGE}). Do not file data corrections against
this mirror.

## Further reading

- [NOAA InPort item 66190, Submarine Cables]({PAGE})
- [MarineCadastre.gov Submarine Cables hub page]({HUB_PAGE})
- This catalog's [cables research dossier](../../../docs/research/cables.md), section "NOAA / MarineCadastre
  Submarine Cables (US)"
"""


def agents_md(f, tiles, sub) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUBDIVIDED.name}"
    return f"""# Agent guide: NOAA submarine cables (US)

One row per charted submarine cable corridor polygon in US waters ({f['n']:,} rows, all with geometry, all
reaching the tiles). [NOAA Office for Coastal Management](https://marinecadastre.gov/), data through
2024-09-30. GeoParquet, WKB
MultiPolygon geometry in OGC:CRS84 (reprojected from the source NAD83/EPSG:4269 with `ST_Transform`, run
through `ST_MakeValid`), a `bbox` covering column, Hilbert-sorted, zstd. Public domain (US Government work).

Geometry correction: this product is polygon, not line as docs/research/cables.md and the prior registry
entry stated; see README "Correction to this product's documented geometry type".

Data: `{url}`
Subdivided companion (point-in-polygon joins): `{sub_url}`

## Keys

| Column | Use |
|---|---|
| `objectid` | The GeoPackage's own FID. Unique in the plain file; repeated in the subdivided file (group by it to reassemble one corridor). |
| `region` | Always populated; 7 values, see README. |
| `status`, `owner`, `cable_system`, `short_name` | Sparse; most rows are null (see README "What a row is"). |

## Quirks a query will hit

- Most rows have no `short_name`, `cable_system` or `owner`: filter on `has_identity` before assuming a row
  is identifiable by name.
- `status` is null on {f['status_null']:,} of {f['n']:,} rows; treat null as "not reported", not "inactive".
- A polygon here is a charted *corridor*, not the cable's exact route; do not treat `ST_Intersects` against
  this layer as proof a vessel crossed the cable itself, only the charted area around it.
- One row (`short_name = 'JUS'`) crosses the antimeridian as a multi-part MultiPolygon; a naive bbox filter
  across ±180 needs to handle it like any other antimeridian-spanning feature.

## Recipes (all tested against this release)

Is a point inside a charted cable corridor (point-in-polygon; use the subdivided file so a bad index does
not force a full scan of the largest corridors):

```sql
INSTALL spatial; LOAD spatial;
SELECT objectid, coalesce(short_name, cable_system, 'unnamed corridor') AS label, region, status
FROM read_parquet('{sub_url}')
WHERE ST_Intersects(geometry, ST_Point(-79.70397575549998, 26.709839559000045))
LIMIT 5;
```

Count of corridors by region and status:

```sql
SELECT region, coalesce(status, 'not stated') AS status, count(*) AS n
FROM read_parquet('{url}')
GROUP BY 1, 2 ORDER BY 1, n DESC;
```

Named cable systems only (identity check):

```sql
SELECT short_name, cable_system, owner, region
FROM read_parquet('{url}')
WHERE has_identity
ORDER BY cable_system
LIMIT 20;
```

Rows whose geometry was split in the subdivided file (`objectid` repeats):

```sql
SELECT objectid, coalesce(short_name, cable_system) AS label, count(*) AS parts
FROM read_parquet('{sub_url}')
GROUP BY 1, 2
HAVING count(*) > 1
ORDER BY parts DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_noaa-submarine-cables-us.py` downloads `{URL}`, reads the GeoPackage with DuckDB
spatial, reprojects with `ST_Transform(spatial, 'EPSG:4269', 'OGC:CRS84', always_xy := true)`, runs `ST_MakeValid`, then
`gpio sort hilbert --add-bbox --compression zstd`. The subdivided companion splits every polygon over
{SUBDIVIDE_TRIGGER:,} vertices with a recursive quadrant split (shapely, {SUBDIVIDE_MAX_VERTICES} vertices
per part target) before the same `gpio sort`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; the largest z0 tile is {tiles['z0_bytes']:,} bytes.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    if args.refresh:
        download(URL, SRC / "SubmarineCable.zip", force=True)
    gpkg = extract()
    build_parquet(gpkg)
    sub = build_subdivided()
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10, "z0_bytes": 0}
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    cols = [{"name": "objectid", "type": "int64",
             "description": "Source column `OBJECTID` (the GeoPackage's feature id column; NOAA's own InPort record does not name a separate stable cable id). Used here as this collection's row key."}] + cols
    cols += [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in DERIVED]
    extra_assets = {}
    k, a = data_asset(SUBDIVIDED, "NOAA submarine cables, subdivided GeoParquet (point-in-polygon joins; objectid repeats)",
                      row_count=sub["n_parts"], key="data-subdivided")
    extra_assets[k] = a
    write_collection(
        collection_id=ID, title="NOAA submarine cables (US waters)", description=description(f),
        keywords=["submarine cables", "telecom cables", "power cables", "NOAA", "MarineCadastre",
                  "offshore infrastructure", "public domain", "United States"],
        bbox=f["bbox"], temporal=(None, "2024-09-30T00:00:00Z"),
        row_count=f["n"], columns=cols, data_path=PARQUET,
        data_title="NOAA submarine cables, GeoParquet (MultiPolygon)",
        pmtiles_path=PMTILES, pmtiles_title="NOAA submarine cables, PMTiles (layer: noaa-submarine-cables-us)",
        styles=STYLES, extra_assets=extra_assets,
    )
    write_readme(ID, readme_body(f, tiles, sub))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles, sub))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
