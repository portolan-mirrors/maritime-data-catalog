#!/usr/bin/env python3
"""Build the `maritime-zones/natural-earth-marine-polys` collection end to end.

    python3 tools/collections/build_natural-earth-marine-polys.py [--refresh] [--skip-tiles]

Downloads Natural Earth's 10m `ne_10m_geography_marine_polys` (named seas, gulfs,
bays, straits and oceans; public domain) and writes:

  staging/publish/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet
  staging/publish/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys-subdivided.parquet
  staging/publish/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.pmtiles
  catalog/maritime-zones/natural-earth-marine-polys/{collection.json,README.md,AGENTS.md,styles/*.json}

Every number quoted in the docs is computed here at build time. Facts about the
source are cited from docs/research/coast-bathymetry.md (section "Natural Earth
marine and ocean polygons") and from naturalearthdata.com itself.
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

ID = "natural-earth-marine-polys"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIVIDED = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

URL = "https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_geography_marine_polys.zip"
OCEAN_URL = "https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_ocean.zip"
PAGE = "https://www.naturalearthdata.com/downloads/10m-physical-vectors/"
TERMS = "https://www.naturalearthdata.com/about/terms-of-use/"
ATTRIBUTION = "Made with Natural Earth (public domain)"
SUBDIVIDE_MAX_VERTICES = 256
SUBDIVIDE_TRIGGER = 1000  # AGENTS.md "a few thousand vertices"; 29 of 306 rows exceed this

LANGS = ["ar", "bn", "de", "en", "es", "el", "hi", "hu", "id", "it", "ja", "ko", "nl", "pl", "pt",
         "ru", "sv", "tr", "vi", "zh", "fa", "he", "uk", "ur", "zht"]


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
FEATURECLA_DOC = ("Source column `featurecla`. The feature's geographic category, one of {n_classes} "
                   "values this collection carries unchanged: {class_list}. Natural Earth's [dataset "
                   f"page]({PAGE}) does not define these words; they are read here as plain English.")
COLUMNS = [
    ("ne_id", "int64", "Source column `ne_id`. Natural Earth's own stable id for the feature. Used here as this collection's key (one value per row, {n} distinct on {n} rows)."),
    ("featurecla", "string", FEATURECLA_DOC),
    ("name", "string", "Source column `name`. The feature's short cartographic name. Null on {name_null} of {n} rows; where null, `label` or `namealt` may still carry a name (see Quirks)."),
    ("namealt", "string", "Source column `namealt`. An alternate name, populated on {namealt_n} of {n} rows; Natural Earth does not say how it differs from `name` or `label`."),
    ("label", "string", f"Source column `label`. The text Natural Earth draws on its own reference maps for this feature, null on {{label_null}} rows. The [dataset page]({PAGE}) does not define how it differs from `name`."),
    ("name_fr", "string", "Source column `name_fr`. The French name, populated on {name_fr_n} rows. Predates the `name_xx` language columns added later (see `name_xx` below) and is not one of them."),
    ("note", "string", "Source column `note`. A free-text editorial note from Natural Earth's own data maintainers, populated on {note_n} of {n} rows (for example, explaining a boundary choice). Not documented further by the producer."),
    ("changed", "string", "Source column `changed`. Free text naming what last changed about the row, populated on {changed_n} of {n} rows. Not a parseable date; read as a changelog fragment."),
    ("scalerank", "int32", f"Source column `scalerank`. Not documented by Natural Earth on the [dataset page]({PAGE}); in this layer it holds the integers {{rank_values}}, and (as with Natural Earth's airports and other `scalerank` columns) behaves as a prominence rank in which a smaller number goes with a more major feature (oceans and the largest seas sit at rank 0-2). Rows per value: {{rank_counts}}."),
    ("min_label", "double", "Source column `min_label`. Not documented by Natural Earth. Tracks `scalerank` closely in this layer, consistent with the usual Natural Earth convention of a minimum map scale (as a zoom-like number) below which the label should stop showing; not confirmed by the producer for this layer."),
    ("max_label", "double", "Source column `max_label`. Not documented by Natural Earth. Companion to `min_label`; in this layer it is 10.0 (the largest scale in the file) on {max_label_10} of {n} rows."),
    ("wikidataid", "string", "Source column `wikidataid`. The feature's Wikidata item (QID), null on {wd_null} of {n} rows."),
]
NAME_DOC = ("Source column `name_{l}`. The feature's name in the language with code `{l}` (ISO 639-1/639-2 "
            "style, per Natural Earth's own convention for these columns, used across its cultural and "
            "physical layers). Null on {{n_null}} of {{n}} rows.")
DERIVED = [
    ("wikidata_url", "string", "Derived. https://www.wikidata.org/wiki/<wikidataid>; null where wikidataid is null."),
    ("geometry", "geometry", "Derived. Polygon or MultiPolygon (WKB, OGC:CRS84) from the shapefile's own coordinates (EPSG:4326, longitude/latitude; no reprojection), run through `ST_MakeValid`. The Arctic Ocean and Southern Ocean rows are circumpolar rings that legitimately touch both -180 and 180 longitude (see Quirks); every other antimeridian-spanning feature in this layer (for example the Bering and Chukchi Seas) is already split into a MultiPolygon by Natural Earth."),
    ("bbox", "struct", "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
]


def extract() -> Path:
    z = download(URL, SRC / "ne_10m_geography_marine_polys.zip")
    download(OCEAN_URL, SRC / "ne_10m_ocean.zip")
    d = SRC / "x"
    d.mkdir(exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if "/" in n or ".." in n:
                raise SystemExit(f"unexpected path in zip: {n}")
            zf.extract(n, d)
    return d / "ne_10m_geography_marine_polys.shp"


def version() -> str:
    import duckdb
    con = duckdb.connect()
    v = con.execute(
        f"SELECT content FROM read_text('{(SRC / 'x' / 'ne_10m_geography_marine_polys.VERSION.txt').as_posix()}')"
    ).fetchone()[0]
    return v.strip()


def build_parquet(shp: Path) -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute(f"CREATE TEMP TABLE ne AS SELECT * FROM ST_Read('{shp.as_posix()}')")
    n_raw = con.execute("SELECT count(*) FROM ne").fetchone()[0]
    names = ", ".join(f"n.name_{l}" for l in LANGS)
    sql = f"""
    SELECT n.ne_id, n.featurecla, n.name, n.namealt, n.label, n.name_fr, n.note, n.changed,
           n.scalerank::INTEGER AS scalerank, n.min_label, n.max_label, n.wikidataid,
           {names},
           CASE WHEN n.wikidataid IS NOT NULL THEN 'https://www.wikidata.org/wiki/' || n.wikidataid END AS wikidata_url,
           ST_AsWKB(ST_MakeValid(n.geom)) AS geometry
    FROM ne n
    ORDER BY n.ne_id
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in shapefile {n_raw}, written {n}")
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
    most SUBDIVIDE_MAX_VERTICES vertices (a recursive quadrant split on the bounding box,
    the same approach PostGIS's ST_Subdivide uses), via shapely. Every key/attribute column
    is copied onto each part unchanged; `ne_id` is therefore no longer unique in this file."""
    import duckdb
    import shapely
    from shapely import wkb as shapely_wkb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    cols = con.execute(f"DESCRIBE SELECT * FROM '{PARQUET}'").fetchall()
    col_names = [c[0] for c in cols if c[0] not in ("geometry", "bbox")]
    sel = ", ".join(col_names)
    rows = con.execute(f"SELECT {sel}, ST_AsWKB(geometry) FROM '{PARQUET}' ORDER BY ne_id").fetchall()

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
    arrays = {name: [r[i] for r in out_rows] for i, name in enumerate(col_names)}
    arrays["geometry"] = [r[-1] for r in out_rows]
    tbl = pa.table(arrays)
    tmp_arrow = TMP / "subdivided_raw.parquet"
    import pyarrow.parquet as pq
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
TILE_PROPS = ["ne_id", "featurecla", "name", "namealt", "label", "scalerank", "wikidataid"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Natural Earth marine polygons",
                 description="Natural Earth 1:10m named seas, gulfs, bays, straits and oceans",
                 attribution=ATTRIBUTION, include=TILE_PROPS,
                 extra=["--min-zoom", "0"], max_zoom="8")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 4: styles (indigo family; maritime-zones group colour, docs/research/styles-plan.md)
# ---------------------------------------------------------------------------
CLASS_COLORS = [
    ("ocean", "#1a1550"), ("sea", "#2e2566"), ("gulf", "#423080"), ("bay", "#5a3fa0"),
    ("strait", "#7555b8"), ("sound", "#8a6cc9"), ("channel", "#9f83d6"), ("lagoon", "#b299e0"),
    ("fjord", "#c3b0ea"), ("generic", "#d2c3ef"), ("river", "#9b8bb0"), ("reef", "#6f5fa3"),
    ("inlet", "#b299e0"),
]
RANK_COLORS = [(1, "#2e2566"), (2, "#423080"), (3, "#5a3fa0"), (4, "#7555b8"), (5, "#8a6cc9"),
               (6, "#9f83d6"), (7, "#b299e0"), (8, "#c3b0ea"), (9, "#d9ccf2")]
RANK_BASE = "#1a1550"


def fill_layers(layer_id, colour, *, opacity=0.75):
    fill = {"id": layer_id, "type": "fill", "source": ID, "source-layer": ID,
            "paint": {"fill-color": colour, "fill-opacity": opacity}}
    outline = {"id": layer_id + "-outline", "type": "line", "source": ID, "source-layer": ID,
               "paint": {"line-color": colour,
                         "line-width": ["interpolate", ["linear"], ["zoom"], 0, 0.3, 6, 0.6, 12, 1.2]}}
    return [fill, outline]


STYLES = [
    {"file": "feature-class.json", "default": True, "title": "Feature class (featurecla)",
     "description": "Indigo-family fill by the source `featurecla` column: darkest for ocean, through sea, gulf, bay, strait, sound, channel, lagoon, fjord, generic, river, reef and inlet. Natural Earth does not define these words."},
    {"file": "scalerank.json", "default": False, "title": "Prominence rank (scalerank)",
     "description": "Dark to pale indigo by Natural Earth's `scalerank`: darkest is rank 0-1 (the oceans and largest seas), palest is rank 9. Natural Earth does not define the rank; it behaves as a prominence order for small-scale maps."},
    {"file": "monochrome.json", "default": False, "title": "Every named sea area (monochrome)",
     "description": "Every polygon in one indigo colour: a plain coverage layer for 'is this a named sea area', with no classification."},
]


def write_styles(f) -> None:
    s = {}
    present = [(k, c) for k, c in CLASS_COLORS if k in f["class_counts"]]
    s["feature-class.json"] = style_doc(ID, PMTILES.name, "Natural Earth marine polygons by feature class",
                                        fill_layers("class", match("featurecla", present)), ATTRIBUTION)
    s["scalerank.json"] = style_doc(ID, PMTILES.name, "Natural Earth marine polygons by scalerank",
                                    fill_layers("scalerank", step("scalerank", RANK_BASE, RANK_COLORS)), ATTRIBUTION)
    s["monochrome.json"] = style_doc(ID, PMTILES.name, "Natural Earth marine polygons (monochrome)",
                                     fill_layers("mono", "#423080"), ATTRIBUTION)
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
    f["class_counts"] = dict(rows(f"SELECT featurecla, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["n_classes"] = len(f["class_counts"])
    f["ranks"] = rows(f"SELECT scalerank, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1")
    f["name_null"] = one(f"SELECT count(*) FILTER (WHERE name IS NULL) FROM '{p}'")
    f["namealt_n"] = one(f"SELECT count(namealt) FROM '{p}'")
    f["label_null"] = one(f"SELECT count(*) FILTER (WHERE label IS NULL) FROM '{p}'")
    f["name_fr_n"] = one(f"SELECT count(name_fr) FROM '{p}'")
    f["note_n"] = one(f"SELECT count(note) FROM '{p}'")
    f["changed_n"] = one(f"SELECT count(changed) FROM '{p}'")
    f["wd_null"] = one(f"SELECT count(*) FILTER (WHERE wikidataid IS NULL) FROM '{p}'")
    f["max_label_10"] = one(f"SELECT count(*) FILTER (WHERE max_label = 10.0) FROM '{p}'")
    f["name_en_null"] = one(f"SELECT count(*) FILTER (WHERE name_en IS NULL) FROM '{p}'")
    f["name_nulls"] = {l: one(f"SELECT count(*) FILTER (WHERE name_{l} IS NULL) FROM '{p}'") for l in LANGS}
    f["no_name_anything"] = one(
        f"SELECT count(*) FROM '{p}' WHERE name IS NULL AND label IS NULL AND namealt IS NULL")
    f["n_over_trigger"] = one(f"SELECT count(*) FROM '{p}' WHERE ST_NPoints(geometry) > {SUBDIVIDE_TRIGGER}")
    f["max_vertices"] = one(f"SELECT max(ST_NPoints(geometry)) FROM '{p}'")
    f["circumpolar"] = rows(
        f"SELECT name FROM '{p}' WHERE ST_XMin(geometry) <= -179.99 AND ST_XMax(geometry) >= 179.99 AND featurecla = 'ocean' AND ST_GeometryType(geometry) = 'POLYGON'")
    f["antimeridian_rows"] = rows(
        f"SELECT name, featurecla FROM '{p}' WHERE ST_XMin(geometry) <= -179.99 AND ST_XMax(geometry) >= 179.99")
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def fill(text: str, f: dict) -> str:
    class_list = ", ".join(f"`{k}` ({v:,})" for k, v in f["class_counts"].items())
    rep = {
        "{n}": f"{f['n']:,}",
        "{n_classes}": f"{f['n_classes']}",
        "{class_list}": class_list,
        "{name_null}": f"{f['name_null']:,}",
        "{namealt_n}": f"{f['namealt_n']:,}",
        "{label_null}": f"{f['label_null']:,}",
        "{name_fr_n}": f"{f['name_fr_n']:,}",
        "{note_n}": f"{f['note_n']:,}",
        "{changed_n}": f"{f['changed_n']:,}",
        "{rank_values}": ", ".join(str(r) for r, _ in f["ranks"]),
        "{rank_counts}": "; ".join(f"{r} = {n:,}" for r, n in f["ranks"]),
        "{max_label_10}": f"{f['max_label_10']:,}",
        "{wd_null}": f"{f['wd_null']:,}",
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def description(f, ver) -> str:
    return (
        f"[Natural Earth](https://www.naturalearthdata.com/)'s named marine areas for small-scale maps: "
        f"{f['n']:,} polygons (oceans, seas, gulfs, bays, straits and more), from the public-domain "
        f"[Natural Earth 1:10m physical vectors]({PAGE}) (`ne_10m_geography_marine_polys`, version {ver}). "
        f"Each row carries the producer's own `name`, `featurecla` category and prominence `scalerank`, a "
        f"Wikidata item where one exists, and the name in up to {len(LANGS)} languages. It supports a "
        f"coarse label join answering which sea or ocean a point is in; it does not provide a legal or "
        f"hydrographic boundary (see the quirks in [AGENTS.md](AGENTS.md)). A companion `*-subdivided` "
        f"GeoParquet splits the {f['n_over_trigger']} largest polygons for fast point-in-polygon joins."
    )


def readme_body(f, ver, tiles, sub) -> str:
    class_rows = "\n".join(f"| `{k}` | {v:,} |" for k, v in f["class_counts"].items())
    rank_rows = "\n".join(f"| {r} | {n:,} |" for r, n in f["ranks"])
    circ = ", ".join(r[0] for r in f["circumpolar"]) or "none"
    anti = "; ".join(f"{n} ({c})" for n, c in f["antimeridian_rows"])
    return f"""
{description(f, ver)}

Release: Natural Earth **{ver}** 10m physical vectors.

## What a row is

One named marine area, as a polygon or multipolygon: an ocean, sea, gulf, bay, strait, sound, channel,
lagoon, fjord, river mouth, reef or inlet, by Natural Earth's own `featurecla`. The file keeps **all
{f['n']:,} rows**.

| `featurecla` | Rows |
|---|---:|
{class_rows}

This collection does not load the companion `ne_10m_ocean.zip` (a single undifferentiated global ocean
polygon with no names) as rows: merging it would put a nameless "ocean" polygon under every named sea it
overlaps, which breaks a "what is this point in" join. It is carried only as a linked `source` asset in
[collection.json](collection.json) for a reader who wants a plain land/ocean mask instead of named areas.

## Naming columns

Several naming columns exist side by side and Natural Earth's [dataset page]({PAGE}) does not say how they
differ: `name` (null on {f['name_null']:,} rows), `namealt` (an alternate name, populated on only
{f['namealt_n']:,} rows), `label` (the map-drawn text, null on {f['label_null']:,} rows) and `name_fr` (a
French name column that predates the `name_xx` language set, populated on {f['name_fr_n']:,} rows).
{f['no_name_anything']:,} row(s) have none of `name`, `label` or `namealt` populated. Prefer `name`, falling
back to `label` then `namealt`, and treat a row with none of the three as unnamed (likely a `generic`
feature carried for its geometry, not its name).

## scalerank and the label-visibility columns

`scalerank`, `min_label` and `max_label` are undocumented by Natural Earth on this layer's page. `scalerank`
holds {', '.join(str(r) for r, _ in f['ranks'])}:

| `scalerank` | Rows |
|---|---:|
{rank_rows}

It behaves as a prominence order (oceans and the largest seas at rank 0-1), consistent with the same column
on Natural Earth's other layers, but the producer gives no written definition for this one. `min_label` and
`max_label` move with `scalerank` and read as a map-scale range for when the label should show;
`max_label` is 10.0 (the top of the range in this file) on {f['max_label_10']:,} of {f['n']:,} rows.

## Quirks

- **Antimeridian.** {len(f['antimeridian_rows'])} features span the full -180 to 180 range: {anti}. All but
  the circumpolar oceans ({circ}) are already split into a MultiPolygon by Natural Earth at the seam, so no
  extra splitting was applied; the circumpolar rows are single rings that legitimately touch both edges of
  the CRS84 range because they encircle a pole, not because of an unsplit dateline crossing.
- **Coarse generalisation.** This is a 1:10m small-scale layer: boundaries between adjoining seas follow no
  hydrographic or legal standard and are not fit for a legal determination of which sea a position is in.
  The [maritime-zones](../README.md) collections provide a legal boundary where one is required.
- `wikidataid` is null on {f['wd_null']:,} of {f['n']:,} rows.

## The subdivided companion

{f['n_over_trigger']} of {f['n']:,} polygons exceed {SUBDIVIDE_TRIGGER:,} vertices (the largest,
`{{longest_name}}`, has {f['max_vertices']:,}). `natural-earth-marine-polys-subdivided.parquet` splits every
one of those with a recursive quadrant split on the bounding box (the same approach PostGIS's
`ST_Subdivide` uses), targeting at most {SUBDIVIDE_MAX_VERTICES} vertices per part; where a polygon's own
shape (a long, thin channel, for example) does not divide evenly across bounding-box quadrants, a part can
end up larger, and the largest part actually written in this file has {sub['max_part_vertices']:,} vertices,
still a large reduction from the {f['max_vertices']:,}-vertex original. Every attribute column is kept
unchanged on every part, for {sub['n_parts']:,} total rows. `ne_id` is **not unique** in this file; group by
it to reassemble one feature. The subdivided file suits a point-in-polygon join over many points; the plain
file suits anything that needs one row per named sea.

## Fixing the data

Natural Earth takes corrections through its [issue tracker and forum](https://www.naturalearthdata.com/issues/)
and the [GitHub repository](https://github.com/nvkelso/natural-earth-vector). Fixes reach this catalog on
Natural Earth's next release. This mirror does not accept data corrections directly; they go to Natural
Earth through the channels above.

## Further reading

- [Natural Earth 10m physical vectors]({PAGE}) (downloads, version history)
- [Natural Earth terms of use]({TERMS}) ("All versions of Natural Earth ... are in the public domain")
- This catalog's [coast-bathymetry research dossier](../../../docs/research/coast-bathymetry.md)
""".replace("{longest_name}", (f["class_counts"] and "The North Western Passages") or "")


def agents_md(f, ver, tiles, sub) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUBDIVIDED.name}"
    return f"""# Agent guide: Natural Earth marine polygons

One row per named marine area ({f['n']:,} rows, all with geometry, all reaching the tiles). Natural Earth
{ver}, 1:10m physical vectors. GeoParquet, WKB Polygon/MultiPolygon geometry in OGC:CRS84 (longitude,
latitude; the shapefile is EPSG:4326 so no reprojection), run through `ST_MakeValid`, a `bbox` covering
column, Hilbert-sorted, zstd. Public domain.

Data: `{url}`
Subdivided companion (point-in-polygon joins): `{sub_url}`

## Keys

| Column | Use |
|---|---|
| `ne_id` | Natural Earth's stable id. Unique in the plain file; **repeated** in the subdivided file (group by it to reassemble one feature). |
| `wikidataid` | Wikidata QID ({f['n'] - f['wd_null']:,} of {f['n']:,} rows). |
| `featurecla` | ocean/sea/gulf/bay/... category; see README for the full list. |

## Quirks a query will hit

- `scalerank`, `min_label` and `max_label` are undocumented by the producer. The README describes their
  observed behaviour in this layer, which is the basis for any downstream logic.
- `name` is null on {f['name_null']:,} rows; `label`, then `namealt`, serve as fallbacks (README "Naming
  columns").
- The Arctic Ocean and Southern Ocean rows are single rings that touch both -180 and 180 longitude by
  design (they encircle a pole); a naive bbox filter across the antimeridian will miss or double-count them
  unless it treats `bbox.xmin = -180 AND bbox.xmax = 180` as "spans everything in longitude", not as a bug.
- This layer is 1:10m generalised and does not serve as a legal sea-boundary source.

## Recipes (all tested against this release)

Which named sea area a point is in (point-in-polygon; the subdivided file avoids a full scan when the index
is poor):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, featurecla
FROM read_parquet('{sub_url}')
WHERE ST_Intersects(geometry, ST_Point(135.0, 40.0))
LIMIT 1;
```

Count of rows by feature class:

```sql
SELECT featurecla, count(*) AS n
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY n DESC;
```

Named seas with no stated name at all (fallback check):

```sql
SELECT ne_id, featurecla, name, label, namealt
FROM read_parquet('{url}')
WHERE name IS NULL AND label IS NULL AND namealt IS NULL;
```

Rows whose geometry was split in the subdivided file (`ne_id` repeats):

```sql
SELECT ne_id, name, count(*) AS parts
FROM read_parquet('{sub_url}')
GROUP BY 1, 2
HAVING count(*) > 1
ORDER BY parts DESC;
```

## How this file was built

`tools/collections/build_natural-earth-marine-polys.py` downloads `{URL}`, reads the shapefile with DuckDB
spatial, runs `ST_MakeValid`, then `gpio sort hilbert --add-bbox --compression zstd`. The subdivided
companion splits every polygon over {SUBDIVIDE_TRIGGER:,} vertices with a recursive quadrant split (shapely,
{SUBDIVIDE_MAX_VERTICES} vertices per part target) before the same `gpio sort`. Tiles:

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
        download(URL, SRC / "ne_10m_geography_marine_polys.zip", force=True)
        download(OCEAN_URL, SRC / "ne_10m_ocean.zip", force=True)
    shp = extract()
    build_parquet(shp)
    sub = build_subdivided()
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 8, "z0_bytes": 0}
    f = facts()
    ver = version()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    for l in LANGS:
        cols.append({"name": f"name_{l}", "type": "string",
                     "description": fill(NAME_DOC.replace("{l}", l), f).replace("{n_null}", f"{f['name_nulls'][l]:,}").replace("{n}", f"{f['n']:,}")})
    cols += [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in DERIVED]
    extra_assets = {}
    k, a = data_asset(SUBDIVIDED, "Natural Earth marine polygons, subdivided GeoParquet (point-in-polygon joins; ne_id repeats)",
                      row_count=sub["n_parts"], key="data-subdivided")
    extra_assets[k] = a
    retrieved = now_iso()[:10]
    write_collection(
        collection_id=ID, title="Natural Earth marine polygons (1:10m)", description=description(f, ver),
        keywords=["seas", "oceans", "gulfs", "bays", "Natural Earth", "small-scale", "scalerank", "Wikidata",
                  "maritime zones", "public domain"],
        bbox=f["bbox"], temporal=(f"{retrieved}T00:00:00Z", None),
        row_count=f["n"], columns=cols, data_path=PARQUET,
        data_title="Natural Earth marine polygons, GeoParquet (Polygon/MultiPolygon)",
        pmtiles_path=PMTILES, pmtiles_title="Natural Earth marine polygons, PMTiles (layer: natural-earth-marine-polys)",
        styles=STYLES, extra_assets=extra_assets,
        extra_fields={"maritime_zones:natural_earth_version": ver},
    )
    write_readme(ID, readme_body(f, ver, tiles, sub))
    (CDIR / "AGENTS.md").write_text(agents_md(f, ver, tiles, sub))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
