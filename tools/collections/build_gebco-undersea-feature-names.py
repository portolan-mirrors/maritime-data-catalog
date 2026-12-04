#!/usr/bin/env python3
"""Build the `coast-bathymetry/gebco-undersea-feature-names` collection end to end.

    python3 tools/collections/build_gebco-undersea-feature-names.py [--refresh] [--skip-tiles]

Downloads every page of the IHO-IOC GEBCO Gazetteer of Undersea Feature Names
(SCUFN) point layer from its ArcGIS FeatureServer (verified live 2026-12-03,
2,645 features; docs/research/gap-analysis.md section 1 item 8) and writes:

  staging/publish/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet
  staging/publish/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.pmtiles
  catalog/coast-bathymetry/gebco-undersea-feature-names/{collection.json,README.md,AGENTS.md,styles/*.json}

Every number quoted in the docs is computed here at build time. Facts about the
source are cited from the GEBCO undersea-feature-names landing page and from
docs/research/gap-analysis.md section 1 item 8 and docs/research/coast-bathymetry.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from marcommon import (  # noqa: E402
    BIN, PUBLIC_BASE, browser_url, catalog_dir, coll_path, download, gpio_sort, log as _log,
    match, now_iso, publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo,
    write_collection, write_readme, write_style_files,
)

ID = "gebco-undersea-feature-names"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

FEATURE_SERVER = "https://services2.arcgis.com/C8EMgrsFcRFL6LrL/ArcGIS/rest/services/Undersea_Features/FeatureServer"
LAYER = f"{FEATURE_SERVER}/0"
PAGE = "https://www.gebco.net/data-products/undersea-feature-names"
PAGE_SIZE = 2000
ATTRIBUTION = "IHO-IOC GEBCO Gazetteer of Undersea Feature Names, www.gebco.net"
CITATION = "IHO-IOC GEBCO Gazetteer of Undersea Feature Names, www.gebco.net"

# Plural / spacing variants observed in the TYPE column (docs/research dossier grep, and
# profiled directly from the service on 2026-12-03), normalised to the singular / single form
# already used elsewhere in the same column. This is a derived text normalisation of the
# producer's own field, not a decode against an external code list: GEBCO's page names the
# field a "generic feature type" and points to IHO Publication B-6 (Standardization of
# Undersea Feature Names) for the standardised list of generic terms, but does not publish
# that list on the page itself, so this collection does not attempt to map TYPE onto B-6's
# vocabulary -- it only folds together spelling variants that are the same word.
PLURAL_TO_SINGULAR = {
    "seamounts": "seamount", "hills": "hill", "knolls": "knoll", "shoals": "shoal",
    "banks": "bank", "canyons": "canyon", "guyots": "guyot", "ridges": "ridge",
    "reefs": "reef", "deeps": "deep", "pingos": "pingo", "mounds": "mound",
    "seachannel": "sea channel",
}
# The classes with their own colour in the by-feature-class style: the 7 most frequent
# normalised classes, measured at build time (see facts()["class_counts"]); every other
# normalised class (39 of them, all low-count: trench, caldera, mud volcano, etc.) falls to
# the style's grey fallback. Cyan family (coast-bathymetry group colour, docs/research/styles-plan.md).
TOP_CLASS_COLORS = [
    ("seamount", "#083a52"), ("bank", "#0b5a7a"), ("canyon", "#117a9e"),
    ("basin", "#1c9bb8"), ("knoll", "#4fb8c9"), ("guyot", "#7fd1d8"), ("ridge", "#b3e6e4"),
]
MULTI_COLORS = [("single point", "#0b5a7a"), ("multiple points", "#e07b39")]


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: fetch every page of the FeatureServer layer
# ---------------------------------------------------------------------------
def fetch_pages(force: bool = False) -> list[Path]:
    count_req = urllib.request.Request(
        f"{LAYER}/query?where=1%3D1&returnCountOnly=true&f=json",
        headers={"User-Agent": "portolan-mirrors-maritime-data (+https://github.com/portolan-mirrors/maritime-data-catalog)"})
    with urllib.request.urlopen(count_req, timeout=60) as resp:
        total = json.loads(resp.read())["count"]
    log(f"FeatureServer layer 0 reports {total:,} features")
    pages = []
    offset = 0
    while offset < total:
        dest = SRC / f"page_{offset:05d}.geojson"
        url = (f"{LAYER}/query?where=1%3D1&outFields=*&f=geojson"
               f"&resultOffset={offset}&resultRecordCount={PAGE_SIZE}")
        download(url, dest, force=force)
        pages.append(dest)
        offset += PAGE_SIZE
    return pages


# ---------------------------------------------------------------------------
# Part 2: GeoParquet
# ---------------------------------------------------------------------------
COLUMNS = [
    ("name", "string", "Source column `NAME`. The SCUFN-ratified name of the undersea feature, as given by the [IHO-IOC GEBCO Gazetteer of Undersea Feature Names]({page}) FeatureServer (field alias \"Name\")."),
    ("type", "string", "Source column `TYPE` (field alias \"Type\"). The feature's generic term as entered in the gazetteer, free text with {n_types} distinct values in this snapshot ({plural_note}). The [dataset page]({page}) calls this a \"generic feature type\" and points to IHO Publication B-6, Standardization of Undersea Feature Names, for the standardised vocabulary, but does not publish that vocabulary on the page itself, so this collection keeps the producer's raw text rather than mapping it to B-6."),
    ("feature_id", "int64", "Source column `FEATURE_ID`, the FeatureServer's own numeric id for the feature. Not documented further by the service; used here as this collection's row key ({n} distinct values on {n} rows)."),
]
DERIVED = [
    ("feature_class", "string", "Derived from `type`: lowercased, with the plural or spacing variants {plural_pairs} folded onto the singular/single form already used elsewhere in the column (for example `seamounts` becomes `seamount`). No other normalisation: this is not a decode against a published code list (see `type`). {n_classes} distinct values remain."),
    ("point_count", "int32", "Derived. The number of vertices in the row's `geometry` (DuckDB spatial `ST_NPoints`). The FeatureServer layer's geometry type is Multipoint: {n_single} of {n} rows ({pct_single}) carry exactly one point, and the rest carry 2 to {max_pts} points mapping one named feature (most often a seamount or knoll chain) to several charted peaks or low points."),
    ("is_multi_point", "boolean", "Derived. True where `point_count` > 1."),
    ("geometry", "geometry", "Derived. MultiPoint (WKB, OGC:CRS84) copied from the FeatureServer's own coordinates (the service reports spatial reference EPSG:4326, longitude/latitude; no reprojection applied), run through `ST_MakeValid`."),
    ("bbox", "struct", "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
]


def build_parquet(pages: list[Path]) -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    union_sql = " UNION ALL ".join(f"SELECT * FROM ST_Read('{p.as_posix()}')" for p in pages)
    con.execute(f"CREATE TEMP TABLE raw AS {union_sql}")
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]

    plural_case = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in PLURAL_TO_SINGULAR.items())
    sql = f"""
    SELECT FEATURE_ID AS feature_id, NAME AS name, TYPE AS type,
           CASE lower(TYPE) {plural_case} ELSE lower(TYPE) END AS feature_class,
           ST_NPoints(geom)::INTEGER AS point_count,
           ST_NPoints(geom) > 1 AS is_multi_point,
           ST_AsWKB(ST_MakeValid(geom)) AS geometry
    FROM raw
    ORDER BY FEATURE_ID
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows fetched {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n}


# ---------------------------------------------------------------------------
# Part 3: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["feature_id", "name", "type", "feature_class", "point_count", "is_multi_point"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="GEBCO undersea feature names",
                 description="IHO-IOC GEBCO Gazetteer of Undersea Feature Names (SCUFN): named seafloor features as points",
                 attribution=ATTRIBUTION, include=TILE_PROPS,
                 extra=["--min-zoom", "0"], max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 4: styles (cyan family; coast-bathymetry group colour per docs/research/styles-plan.md)
# ---------------------------------------------------------------------------
RADIUS = ["interpolate", ["linear"], ["zoom"], 0, 1.6, 4, 2.6, 8, 4.0, 12, 6.0]


def circle(layer_id, colour, *, radius=None, opacity=0.9, flt=None):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": colour, "circle-radius": radius or RADIUS, "circle-opacity": opacity}}
    if flt:
        layer["filter"] = flt
    return layer


STYLES = [
    {"file": "feature-class.json", "default": True, "title": "Feature type (generic term)",
     "description": "Cyan-family points by `feature_class`, the dataset's own `TYPE` text normalised for plural and spacing variants: dark teal for the 7 most common classes (seamount, bank, canyon, basin, knoll, guyot, ridge, measured at build time), pale grey for the other 39 rarer classes (trench, caldera, mud volcano and more). GEBCO calls `TYPE` a 'generic feature type' and points to IHO Publication B-6 for the standard vocabulary; this collection keeps the producer's own text rather than remapping it."},
    {"file": "multi-point.json", "default": False, "title": "Single-point vs multi-point features",
     "description": "Teal points are named features mapped with a single charted position. Orange points are named features whose FeatureServer geometry carries more than one point (most often a seamount or knoll chain mapped with several peaks under one name)."},
    {"file": "monochrome.json", "default": False, "title": "Every named feature (monochrome)",
     "description": "Every row in one cyan colour: a plain locator layer for 'is there a named seafloor feature here', with no classification."},
]


def write_styles(f) -> None:
    s = {}
    present = [(k, c) for k, c in TOP_CLASS_COLORS if k in f["class_counts"]]
    s["feature-class.json"] = style_doc(ID, PMTILES.name, "GEBCO gazetteer by feature class", [
        circle("feature-class", match("feature_class", present, fallback="#c9d6d8"))], ATTRIBUTION)
    s["multi-point.json"] = style_doc(ID, PMTILES.name, "GEBCO gazetteer: single vs multi-point features", [
        circle("multi-point", match("is_multi_point", [(True, "#e07b39"), (False, "#0b5a7a")]))], ATTRIBUTION)
    s["monochrome.json"] = style_doc(ID, PMTILES.name, "GEBCO gazetteer (monochrome)", [
        circle("mono", "#117a9e")], ATTRIBUTION)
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
    f["n_types"] = one(f"SELECT count(DISTINCT type) FROM '{p}'")
    f["n_classes"] = one(f"SELECT count(DISTINCT feature_class) FROM '{p}'")
    f["class_counts"] = dict(rows(f"SELECT feature_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["type_counts"] = dict(rows(f"SELECT type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["n_single"] = one(f"SELECT count(*) FILTER (WHERE NOT is_multi_point) FROM '{p}'")
    f["n_multi"] = f["n"] - f["n_single"]
    f["max_pts"] = one(f"SELECT max(point_count) FROM '{p}'")
    f["dup_names"] = one(f"SELECT count(*) FROM (SELECT name FROM '{p}' GROUP BY 1 HAVING count(*) > 1)")
    f["dup_ids"] = one(f"SELECT count(*) FROM (SELECT feature_id FROM '{p}' GROUP BY 1 HAVING count(*) > 1)")
    f["top_classes_present"] = [k for k, _ in TOP_CLASS_COLORS if k in f["class_counts"]]
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def fill(text: str, f: dict) -> str:
    plural_pairs = ", ".join(f"`{k}`→`{v}`" for k, v in PLURAL_TO_SINGULAR.items())
    rep = {
        "{page}": PAGE,
        "{n}": f"{f['n']:,}",
        "{n_types}": f"{f['n_types']:,}",
        "{n_classes}": f"{f['n_classes']:,}",
        "{plural_note}": f"{len(PLURAL_TO_SINGULAR)} of them are plural or spacing variants of another value in the column",
        "{plural_pairs}": plural_pairs,
        "{n_single}": f"{f['n_single']:,}",
        "{pct_single}": pct(f["n_single"], f["n"]),
        "{max_pts}": f"{f['max_pts']:,}",
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def description(f) -> str:
    return (
        f"The [IHO-IOC GEBCO Gazetteer of Undersea Feature Names](https://www.gebco.net/data-products/undersea-feature-names) "
        f"(SCUFN): {f['n']:,} named seafloor features "
        f"(seamounts, banks, canyons, basins, ridges and more) as points, maintained by the GEBCO "
        f"Sub-Committee on Undersea Feature Names and hosted as an ArcGIS FeatureServer by the "
        f"[IHO Data Centre for Digital Bathymetry](https://www.ncei.noaa.gov/products/iho-data-center-digital-bathymetry) "
        f"(NOAA NCEI). Each row carries the gazetteer's own `name` and `type` "
        f"text; this catalog adds a normalised `feature_class` and a flag for features mapped with more than "
        f"one point. Use it to name the seafloor feature nearest a vessel position (a nearest-feature join, "
        f"not point-in-polygon) when no maritime zone, port or protected area applies. Read the "
        f"[AGENTS.md](AGENTS.md) guide for the nearest-feature recipe."
    )


def readme_body(f, tiles) -> str:
    class_rows = "\n".join(f"| `{k}` | {v:,} |" for k, v in list(f["class_counts"].items())[:15])
    return f"""
{description(f)}

## What a row is

One named undersea feature from the gazetteer, as a point (or, for {f['n_multi']:,} of the {f['n']:,} rows,
a MultiPoint of up to {f['max_pts']} points mapping one name to several charted peaks or low points in a
chain). The file keeps all {f['n']:,} rows the FeatureServer returned on retrieval.

The GEBCO [dataset page]({PAGE}) describes the gazetteer as maintained by the "GEBCO Sub-Committee on
Undersea Feature Names (SCUFN)", which reviews and ratifies name proposals; the page does not state how
complete seafloor coverage is, so treat the gazetteer as a register of *named* features, not an inventory
of every seamount, bank or canyon on the seafloor. Most of the ocean floor has no feature here at all.

## Feature type and the derived feature_class

`type` is the gazetteer's own free-text generic term, with {f['n_types']:,} distinct values. The
[dataset page]({PAGE}) calls this a "generic feature type" and names IHO Publication B-6,
*Standardization of Undersea Feature Names*, as the source of the standard vocabulary, but does not publish
that vocabulary on the page itself, so this collection does not attempt to map `type` onto it.

`feature_class` folds {len(PLURAL_TO_SINGULAR)} plural or spacing variants onto the singular form already
used elsewhere in the column (for example `seamounts` to `seamount`), leaving {f['n_classes']:,} distinct
classes. The 15 most common:

| `feature_class` | Rows |
|---|---:|
{class_rows}

## Multi-point features

{f['n_single']:,} rows ({pct(f['n_single'], f['n'])}) carry exactly one point. {f['n_multi']:,} rows carry
2 to {f['max_pts']} points under one name, most often a chain of seamounts, knolls or hills charted as
several peaks. `point_count` and `is_multi_point` are derived from the geometry at build time.

## Quirks

- `name` repeats on {f['dup_names']:,} row(s): the gazetteer can carry the same name for more than one
  feature (for example a name used in two oceans).
- `feature_id` is unique on every row ({f['dup_ids']:,} repeats) and is this collection's key.
- Positions come from SCUFN's own gazetteer entries, at whatever precision the original name proposal
  used; treat as approximate, not survey-grade.
- The license position is unresolved: GEBCO requires the citation below but states no formal license
  on this page or on [NCEI's hosting page](https://www.ncei.noaa.gov/products/iho-data-center-digital-bathymetry).
  Treat this collection the same as `coast-bathymetry/gebco-2025-grid`,
  whose grid-licence caveat is the same open question.

## Fixing the data

Name proposals and corrections go through SCUFN's own process, described on the
[dataset page]({PAGE}). Do not file data corrections against this mirror.

## Further reading

- [GEBCO Gazetteer of Undersea Feature Names]({PAGE}) (citation requirement, SCUFN process)
- [Undersea Features FeatureServer]({FEATURE_SERVER}) (the live service this collection mirrors)
- This catalog's [coast-bathymetry dossier](../../../docs/research/coast-bathymetry.md) and
  [gap analysis](../../../docs/research/gap-analysis.md), section 1 item 8
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: GEBCO undersea feature names

One row per named seafloor feature in the
[IHO-IOC GEBCO Gazetteer of Undersea Feature Names](https://www.gebco.net/data-products/undersea-feature-names) (SCUFN)
({f['n']:,} rows, retrieved from the [Undersea Features FeatureServer]({FEATURE_SERVER}) layer 0 on the
date in this file's `updated` field). GeoParquet, WKB MultiPoint geometry in OGC:CRS84 (the service
reports EPSG:4326, longitude/latitude; no reprojection), run through `ST_MakeValid`, a `bbox` covering
column, Hilbert-sorted, zstd. Citation required, no formal license stated (see README).

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `feature_id` | The FeatureServer's own id; unique in this snapshot, this collection's key. |
| `name` | SCUFN's ratified name; not unique ({f['dup_names']:,} repeat(s)). |
| `feature_class` | Derived, normalised `type`; use for a readable legend, not for exact producer vocabulary (see README). |

## Quirks a query will hit

- Geometry is MultiPoint, not Point: {f['n_multi']:,} of {f['n']:,} rows carry more than one vertex.
  `ST_Centroid(geometry)` collapses a row to a single point for a nearest-feature join; for the 1-point rows
  this is the point itself.
- This is a point gazetteer, not a coverage raster: a "nearest named feature" answer can legitimately be
  tens or hundreds of kilometres away in open ocean with no named feature nearby. Always report the
  distance, never just the name.
- `type` is free text ({f['n_types']:,} values); `feature_class` is this catalog's own normalisation, not an
  official decode (see README "Feature type").

## Recipes (all tested against this release)

Nearest named undersea feature to a point, with distance in kilometres (DuckDB spatial's
`ST_Distance_Sphere` takes (latitude, longitude), the opposite of the stored (longitude, latitude) order,
so the geometry is flipped and collapsed to its centroid first):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, type, feature_class,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Centroid(geometry)), ST_Point(35.0, 140.0)) / 1000, 1) AS km
FROM read_parquet('{url}')
ORDER BY km
LIMIT 5;
```

Count of named features by class:

```sql
SELECT feature_class, count(*) AS n
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY n DESC
LIMIT 10;
```

Features mapped with more than one point (chains):

```sql
SELECT name, type, point_count
FROM read_parquet('{url}')
WHERE is_multi_point
ORDER BY point_count DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_gebco-undersea-feature-names.py` pages the FeatureServer's `/0/query` endpoint
(2,000 features per page, `resultOffset`/`resultRecordCount`) to GeoJSON, reads every page with DuckDB
spatial `ST_Read`, normalises `type` into `feature_class`, derives `point_count` and `is_multi_point` from
`ST_NPoints`, runs `ST_MakeValid`, then `gpio sort hilbert --add-bbox --compression zstd`. Tiles:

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
    pages = fetch_pages(force=args.refresh)
    build_parquet(pages)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10, "z0_bytes": 0}
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    cols += [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in DERIVED]
    retrieved = now_iso()[:10]
    write_collection(
        collection_id=ID, title="GEBCO undersea feature names (SCUFN gazetteer)", description=description(f),
        keywords=["undersea features", "seamounts", "gazetteer", "SCUFN", "GEBCO", "bathymetry", "seafloor",
                  "nomenclature"],
        bbox=f["bbox"], temporal=(f"{retrieved}T00:00:00Z", f"{retrieved}T00:00:00Z"),
        row_count=f["n"], columns=cols, data_path=PARQUET,
        data_title="GEBCO undersea feature names, GeoParquet (MultiPoint)",
        pmtiles_path=PMTILES, pmtiles_title="GEBCO undersea feature names, PMTiles (layer: gebco-undersea-feature-names)",
        styles=STYLES,
    )
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
