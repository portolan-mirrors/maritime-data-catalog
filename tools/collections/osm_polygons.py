"""Shared build steps for the two OSMCoastline polygon collections.

    coast-bathymetry/osm-water-polygons   water_polygons.shp   (oceans and seas)
    coast-bathymetry/osm-land-polygons    land_polygons.shp    (continents and islands)

They are the same product cut two ways: `osmdata.openstreetmap.de` runs
[OSMCoastline](https://osmcode.org/osmcoastline/) over every OSM way tagged
`natural=coastline`, assembles the ways into rings, and publishes the sea side and the
land side of the same rings as two shapefiles, in the same release, with the same two
columns (`x`, `y`). So the read, the column set, the subdivision and the geometry checks
live here, and each builder keeps its own documentation, styles and numbers.

Tag and licence facts are in tools/osmcommon.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402
import osmcommon as oc  # noqa: E402

# An equal-area projection for the derived `area_km2`: cylindrical equal area with the
# standard parallel at 30 degrees, the same one `mrcommon.zone_facts` measures on.
CEA = "+proj=cea +lat_ts=30 +datum=WGS84 +units=m"
MAX_VERTICES = 256

# The key columns the `-subdivided` companion repeats on every piece.
SUBDIV_KEYS = ["polygon_id", "chunk_x", "chunk_y", "area_km2"]


def select_sql(shp: Path) -> str:
    """The one SELECT that turns either shapefile into this catalog's columns.

    `ST_Read` reads the shapefile through GDAL, which honours the `.prj` axis order
    (`Data axis to CRS axis mapping: 2,1`) and hands back longitude/latitude; checked at
    build time by `facts()`, which reports the bounding box.

    `polygon_id` is derived: the producer ships no identifier, so rows are numbered over
    a deterministic order (chunk, then descending area, then the chunk's own corner), and
    the number is stable only within a release.
    """
    return f"""
        WITH src AS (
            SELECT x::INTEGER AS chunk_x, y::INTEGER AS chunk_y, {oc.clean()} AS g
            FROM ST_Read('{shp.as_posix()}')
        ), measured AS (
            SELECT chunk_x, chunk_y, g,
                   abs(ST_Area(ST_Transform(g, 'OGC:CRS84', '{CEA}'))) / 1e6 AS area_km2
            FROM src
        )
        SELECT
            (row_number() OVER (ORDER BY chunk_x, chunk_y, area_km2 DESC,
                                         ST_XMin(g), ST_YMin(g)))::INTEGER AS polygon_id,
            chunk_x,
            chunk_y,
            round(area_km2, 6) AS area_km2,
            ST_NPoints(g)::INTEGER AS vertex_count,
            ST_AsWKB(g) AS geometry
        FROM measured
    """


def build_parquet(cid: str, shp: Path, parquet: Path, subdivided: Path, *, tmp: Path) -> dict:
    """Shapefile in; the GeoParquet 2.0 file, its antimeridian check and the companion."""
    c = oc.con()
    oc.write_geoparquet(c, select_sql(shp), parquet, cid=cid, tmp=tmp)
    dl = oc.dateline_check(c, parquet)
    mc.log(cid, f"antimeridian: {dl['parts']:,} parts, {dl['straddling']} straddling, "
                f"{dl['circumpolar']} circumpolar")
    if dl["straddling"]:
        raise SystemExit(
            f"{cid}: {dl['straddling']} geometry part(s) straddle the antimeridian; the "
            "producer's 4326 split files were expected to stop at +/-180")
    sub = oc.subdivide(c, parquet, subdivided, cid=cid, tmp=tmp, key_cols=SUBDIV_KEYS,
                       max_vertices=MAX_VERTICES)
    return {"dateline": dl, "sub": sub}


def facts(cid: str, shp: Path, parquet: Path, subdivided: Path, built: dict) -> dict:
    """Every number the generated documentation states, computed from the built files."""
    c = oc.con()
    p = parquet.as_posix()
    q = lambda sql: c.execute(sql).fetchall()      # noqa: E731
    one = lambda sql: q(sql)[0]                    # noqa: E731
    f = dict(zip(
        ("rows", "with_geom", "invalid", "xmin", "ymin", "xmax", "ymax",
         "vertex_sum", "vertex_max", "vertex_median", "area_sum", "area_min", "area_max",
         "area_median", "cells", "cell_rows_max"),
        one(f"""SELECT count(*), count(geometry),
                       count(*) FILTER (WHERE NOT ST_IsValid(geometry)),
                       min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax),
                       sum(vertex_count), max(vertex_count), round(median(vertex_count)),
                       sum(area_km2), min(area_km2), max(area_km2), median(area_km2),
                       count(DISTINCT (chunk_x, chunk_y)),
                       max(n) FROM (
                          SELECT *, count(*) OVER (PARTITION BY chunk_x, chunk_y) AS n
                          FROM read_parquet('{p}'))""")))
    f["bbox"] = [f["xmin"], f["ymin"], f["xmax"], f["ymax"]]
    f["source_rows"] = one(f"SELECT count(*) FROM ST_Read('{shp.as_posix()}')")[0]
    f["source_invalid"] = one(
        f"SELECT count(*) FROM ST_Read('{shp.as_posix()}') WHERE NOT ST_IsValid(geom)")[0]
    f["chunk_x_range"] = one(f"SELECT min(chunk_x), max(chunk_x), min(chunk_y), max(chunk_y) "
                             f"FROM read_parquet('{p}')")
    # Is a row really the piece of the 1-degree cell named by (chunk_x, chunk_y)? And by
    # how much does it reach past the cell, which is the producer's "slight overlap"?
    f["cell_fit"] = one(f"""
        SELECT round(corr(chunk_x, bbox.xmin), 7), round(corr(chunk_y, bbox.ymin), 7),
               count(*) FILTER (WHERE bbox.xmin >= chunk_x - 0.2 AND bbox.xmax <= chunk_x + 1.2
                                  AND bbox.ymin >= chunk_y - 0.2 AND bbox.ymax <= chunk_y + 1.2)
        FROM read_parquet('{p}')""")
    f["margin"] = one(f"""
        SELECT round(median(m) * 3600, 1), round(max(m) * 3600, 1),
               round(median(m) * 111.32, 3)
        FROM (SELECT greatest(bbox.xmax - (chunk_x + 1), chunk_x - bbox.xmin,
                              bbox.ymax - (chunk_y + 1), chunk_y - bbox.ymin) AS m
              FROM read_parquet('{p}')) WHERE m > 0""")
    f["largest"] = q(f"""SELECT polygon_id, chunk_x, chunk_y, round(area_km2) AS area_km2,
                                vertex_count
                         FROM read_parquet('{p}') ORDER BY area_km2 DESC LIMIT 10""")
    f["area_bands"] = q(f"""
        SELECT CASE WHEN area_km2 < 1 THEN 'under 1 km2'
                    WHEN area_km2 < 100 THEN '1 to 99 km2'
                    WHEN area_km2 < 10000 THEN '100 to 9 999 km2'
                    WHEN area_km2 < 1000000 THEN '10 000 to 999 999 km2'
                    ELSE '1 million km2 and over' END AS band,
               count(*) AS rows, round(sum(area_km2)) AS km2
        FROM read_parquet('{p}') GROUP BY 1
        ORDER BY min(area_km2)""")
    f["vertex_bands"] = q(f"""
        SELECT CASE WHEN vertex_count < 100 THEN 'under 100'
                    WHEN vertex_count < 1000 THEN '100 to 999'
                    WHEN vertex_count < 10000 THEN '1 000 to 9 999'
                    ELSE '10 000 and over' END AS band, count(*)
        FROM read_parquet('{p}') GROUP BY 1 ORDER BY min(vertex_count)""")
    # Five equal-count bands on the derived `area_km2`, for the by-size style: the
    # producer's 1-degree chunking caps a row at about 12 000 km2, so fixed decade
    # edges would leave empty legend classes. Quintile edges, rounded to three
    # significant digits, cannot (tests/test_styles.py checks every band has rows).
    edges = one(f"""SELECT quantile_cont(area_km2, [0.2, 0.4, 0.6, 0.8])
                    FROM read_parquet('{p}')""")[0]
    sig = []
    for e in edges:
        r = float(f"{e:.3g}")
        if not sig or r > sig[-1]:
            sig.append(r)
    f["area_edges"] = sig
    f["area_edge_counts"] = q(
        "SELECT band, count(*) FROM (SELECT " +
        " + ".join(f"CASE WHEN area_km2 >= {e} THEN 1 ELSE 0 END" for e in sig) +
        f" AS band FROM read_parquet('{p}')) GROUP BY 1 ORDER BY 1")
    f["sub"] = built["sub"]
    f["parts"] = built["dateline"]["parts"]
    f["straddling"] = built["dateline"]["straddling"]
    f["circumpolar"] = built["dateline"]["circumpolar"]
    # The producer says the split chunks "overlap slightly". Measure it: how many rows
    # does a point on a chunk seam fall in? Seams are the shared edges of neighbouring
    # chunks, so test the corner of every chunk that has a neighbour to its east.
    f["overlap"] = one(f"""
        WITH seam AS (
            SELECT ST_Point(chunk_x + 1, chunk_y + 0.5) AS pt
            FROM read_parquet('{p}')
            ORDER BY area_km2 DESC LIMIT 200)
        SELECT count(*) FILTER (WHERE hits > 1), count(*), max(hits)
        FROM (SELECT (SELECT count(*) FROM read_parquet('{subdivided.as_posix()}') s
                      WHERE ST_Intersects(s.geometry, seam.pt)) AS hits
              FROM seam)""")
    return f


def area_bands_table(f) -> str:
    rows = [(b, r, f"{k:,.0f}") for b, r, k in f["area_bands"]]
    out = ["| Area band | Rows | km² |", "|---|---:|---:|"]
    out += [f"| {b} | {r:,} | {k} |" for b, r, k in rows]
    return "\n".join(out)


def vertex_bands_table(f) -> str:
    out = ["| Vertices per row | Rows |", "|---|---:|"]
    out += [f"| {b} | {n:,} |" for b, n in f["vertex_bands"]]
    return "\n".join(out)


def largest_table(f) -> str:
    out = ["| `polygon_id` | `chunk_x` | `chunk_y` | km² | Vertices |",
           "|---:|---:|---:|---:|---:|"]
    out += [f"| {i} | {x} | {y} | {a:,.0f} | {v:,} |" for i, x, y, a, v in f["largest"]]
    return "\n".join(out)


def licence_paragraph() -> str:
    """The share-alike obligation, in the producer's words, for the README body."""
    return f"""## Licence and attribution, first

This is [OpenStreetMap]({oc.COPYRIGHT}) data, under the **Open Database License**, a
**share-alike** licence: it may be copied, distributed and adapted, OpenStreetMap must be
credited, and a database derived from it must be released under the ODbL as well. OSM's
own wording ([openstreetmap.org/copyright]({oc.COPYRIGHT})):

> {oc.ODBL_WORDS}

and the producer of these polygons repeats it on the dataset page:

> {oc.OSMDATA_LICENSE_WORDS}

Credit **{oc.ATTRIBUTION}**. {oc.ATTRIBUTION_WORDS} The
[processed-polygon host]({oc.OSMDATA_LICENSE_PAGE}) asks for nothing further:

> {oc.OSMDATA_CREDIT_WORDS}

This catalog credits it anyway, in `providers` and in the citation below, because the
assembly, the repairs and the chunking are its own work rather than OSM's.
"""


def how_built(cid: str, shp_name: str, spec: dict, f, tiles) -> str:
    return f"""## How this file was built

`tools/collections/build_{cid}.py` (with `tools/collections/osm_polygons.py` and
`tools/osmcommon.py`) downloads [`{spec['zip'].rsplit('/', 1)[-1]}`]({spec['zip']}),
unpacks `{shp_name}`, and reads it with DuckDB's `ST_Read`. Geometry goes through
`ST_MakeValid` and `ST_CollectionExtract(..., 3)` ({f['source_invalid']:,} of
{f['source_rows']:,} source rows were not valid), then

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

is the last writer, because GDAL 3.10 cannot write the Parquet-native `GEOMETRY` logical
type. `area_km2` is measured on `{CEA}`. The companion is
`ST_Subdivide(geometry, {MAX_VERTICES})` dumped to one row per piece. Tiles:

```
{tiles['command']}
```

Tile stats: {oc.tile_note(tiles)}.
"""
