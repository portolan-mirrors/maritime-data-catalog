"""Shared steps for the `protected-areas` polygon collections.

Two collections in this catalog are marine-protected-area polygon sets built from
a live service rather than a file:

  protected-areas/noaa-mpa-inventory      ArcGIS FeatureServer (NOAA MPA Center)
  protected-areas/eea-natura2000-marine   GeoServer WFS (EMODnet Human Activities)

What they share is everything after the fetch: the antimeridian cut, the geodesic
size and representative-point columns, the `*-subdivided` companion writer, the
polygon tile call, the fact and table helpers, and the builder tail. Anything
source-specific (columns, decoding, styles, prose) stays in the per-collection
builder.

The green hue family is this group's, per `docs/research/styles-plan.md` section
"Cross-catalog palette plan" (anchor `#1f7a4d`). The two collections take
different positions in it so they stay apart in a card grid: NOAA takes the dark
forest end, Natura 2000 the brighter emerald end.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import marcommon as mc  # noqa: E402
from fisheries_subdivide import MAX_VERTICES, subdivide_rows  # noqa: E402

GREEN_ANCHOR = "#1f7a4d"


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def split_antimeridian(gdf):
    """Cut any polygon that spans more than 180 degrees of longitude at +/-180.

    Both sources publish -180..180 longitudes, so a Pacific site that straddles
    the antimeridian (the Pacific Remote Islands and Papahanaumokuakea monuments
    are the cases to watch) arrives as a single ring whose vertices jump from
    +179 to -179. Left alone it draws a band right round the globe and a bbox
    filter over the Pacific misses it. The cut is done in a 0..360 frame, where
    such a ring is contiguous, then each half is shifted back.

    Returns (gdf, number of rows cut).
    """
    import geopandas as gpd
    import shapely
    from shapely import box, intersection, union_all
    from shapely.affinity import translate

    wide = gdf.geometry.apply(
        lambda g: g is not None and not g.is_empty
        and (g.bounds[2] - g.bounds[0]) > 180)
    if not wide.any():
        return gdf, 0

    def cut(geom):
        # Shift every part that sits in the western hemisphere by +360, so the
        # ring becomes contiguous around 180, then clip either side of it.
        # `shapely.get_parts` rather than `.geoms`: a dense cluster of small islands
        # (Alaska Maritime NWR's 20,000+ parts) can touch at a single vertex, and
        # `make_valid` then returns a GeometryCollection with Point artifacts, not a
        # clean Multi*.
        parts = []
        for part in shapely.get_parts(geom):
            parts.append(translate(part, xoff=360) if part.bounds[0] < 0 else part)
        shifted = union_all(parts)
        xmin, ymin, xmax, ymax = shifted.bounds
        east = intersection(shifted, box(xmin, ymin, 180, ymax))        # still -180..180
        west = intersection(shifted, box(180, ymin, xmax, ymax))        # needs -360
        pieces = [p for p in (east, translate(west, xoff=-360)) if not p.is_empty]
        merged = shapely.make_valid(union_all(pieces))
        # Keep only the polygonal parts: a union of many near-touching islands can leave a
        # zero-area Point or LineString where two pieces meet at a single coordinate, and
        # those are not polygons this collection publishes.
        polys = []
        for p in shapely.get_parts(merged):
            if p.geom_type == "Polygon":
                polys.append(p)
            elif p.geom_type == "MultiPolygon":
                polys.extend(p.geoms)
        return shapely.geometry.MultiPolygon(polys)

    geoms = [cut(g) if w else g for g, w in zip(gdf.geometry, wide)]
    out = gdf.copy()
    out = out.set_geometry(gpd.GeoSeries(geoms, index=gdf.index, crs=gdf.crs))
    return out, int(wide.sum())


def geodesic_area_km2(geom) -> float | None:
    """Area on the WGS 84 ellipsoid in km2, from pyproj. Null for null geometry.

    DuckDB spatial's `ST_Area_Spheroid` reads its coordinates as (latitude,
    longitude) and returns `nan` wherever |longitude| > 90, so these collections
    measure with pyproj instead (see `docs/BUILDER_BRIEF.md`, "duckdb-spatial
    limits").
    """
    from pyproj import Geod

    if geom is None or geom.is_empty:
        return None
    return round(abs(Geod(ellps="WGS84").geometry_area_perimeter(geom)[0]) / 1e6, 6)


def geodesic_perimeter_km(geom) -> float | None:
    from pyproj import Geod

    if geom is None or geom.is_empty:
        return None
    return round(Geod(ellps="WGS84").geometry_length(geom) / 1e3, 4)


def vertex_count(geom) -> int | None:
    import shapely

    return None if geom is None else int(shapely.get_num_coordinates(geom))


def part_count(geom) -> int | None:
    import shapely

    if geom is None:
        return None
    return int(shapely.get_num_geometries(geom)) if geom.geom_type.startswith("Multi") else 1


DERIVED_COLUMNS = [
    ("area_km2", "double",
     "Derived. Area of the polygon on the WGS 84 ellipsoid in square kilometres, from "
     "[`pyproj.Geod.geometry_area_perimeter`](https://pyproj4.github.io/pyproj/stable/api/geod.html)"
     " over the published CRS84 geometry. A true geodesic area, not a planar one in square "
     "degrees. Computed here rather than with DuckDB `ST_Area_Spheroid`, which reads its "
     "coordinates in the opposite order and returns `nan` past 90 degrees of longitude."),
    ("perimeter_km", "double",
     "Derived. Perimeter of the polygon in kilometres, from `pyproj.Geod.geometry_length` on the "
     "same geometry."),
    ("part_count", "int32",
     "Derived. Number of polygon parts, from `shapely.get_num_geometries`. More than one means "
     "the site covers separated patches."),
    ("vertex_count", "int32",
     "Derived. Number of vertices in the published geometry, from "
     "`shapely.get_num_coordinates`. Read it with the `*-subdivided` companion asset: a "
     "point-in-polygon join over millions of vessel positions should use that file, not this "
     "one, wherever this number is large."),
    ("point_lon", "double",
     "Derived. Longitude in CRS84 of a representative point inside the polygon, from "
     "`shapely.representative_point`, rounded to six decimals. A label position, not a "
     "regulatory point."),
    ("point_lat", "double", "Derived. Latitude of the same representative point."),
]


def add_derived(gdf):
    """Add the six derived geometry columns in DERIVED_COLUMNS, in place order."""
    gdf["area_km2"] = [geodesic_area_km2(g) for g in gdf.geometry]
    gdf["perimeter_km"] = [geodesic_perimeter_km(g) for g in gdf.geometry]
    gdf["part_count"] = [part_count(g) for g in gdf.geometry]
    gdf["vertex_count"] = [vertex_count(g) for g in gdf.geometry]
    pts = [None if g is None or g.is_empty else g.representative_point() for g in gdf.geometry]
    gdf["point_lon"] = [None if p is None else round(p.x, 6) for p in pts]
    gdf["point_lat"] = [None if p is None else round(p.y, 6) for p in pts]
    return gdf


GEOMETRY_COLUMN_CRS84 = (
    "Derived. MultiPolygon (WKB) in OGC:CRS84 (longitude, latitude), passed through "
    "`shapely.make_valid` and cut at the antimeridian so no ring spans more than 180 degrees "
    "of longitude. Longitudes are -180..180.")
BBOX_COLUMN = {
    "name": "bbox",
    "type": "struct",
    "description": ("Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
                    "CRS84, so a reader can skip row groups on a spatial filter."),
}


# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------
def write_parquet(cid: str, gdf, columns: list[tuple[str, str, str]], parquet: Path) -> dict:
    """Write the documented columns plus WKB geometry as Hilbert-sorted GeoParquet 2.0."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    from shapely import to_wkb

    parquet.parent.mkdir(parents=True, exist_ok=True)
    names = [n for n, _, _ in columns]
    missing = [n for n in names if n not in gdf.columns]
    if missing:
        raise SystemExit(f"{cid}: documented columns absent from the frame: {missing}")
    extra = [c for c in gdf.columns
             if c not in names and c != "geometry" and not c.startswith("_")]
    if extra:
        raise SystemExit(f"{cid}: undocumented columns in the frame: {extra}")
    # `pa.Array.from_pandas` rather than `.to_list()`: a pandas nullable extension column
    # (Int32, Int64, Float64, boolean) mixes native Python scalars with `pd.NA`, and pyarrow's
    # type inference over a plain Python list does not recognise `pd.NA` as a null.
    # `from_pandas` reads the column's own dtype and converts its mask correctly.
    data = {n: pa.Array.from_pandas(gdf[n]) for n in names}
    data["geometry"] = pa.array([None if g is None else to_wkb(g, output_dimension=2)
                                 for g in gdf.geometry])
    tmp = mc.tmp_dir(cid) / "unsorted.parquet"
    pq.write_table(pa.table(data), tmp, compression="zstd")
    summary = mc.gpio_sort(tmp, parquet)
    tmp.unlink()
    mc.log(cid, f"{len(gdf):,} rows -> {parquet.name} ({parquet.stat().st_size:,} bytes)")
    return {"gpio": summary, "rows": len(gdf)}


def write_subdivided(cid: str, parquet: Path, out: Path, keys: list[str]) -> dict:
    """The companion file: the same polygons cut into parts of at most 256 vertices."""
    import duckdb
    import pyarrow as pa
    import pyarrow.parquet as pq

    con = duckdb.connect()
    con.execute("LOAD spatial;")
    cols = ", ".join(f'"{k}"' for k in keys)
    rows = con.execute(f"SELECT {cols}, geometry FROM '{parquet.as_posix()}' "
                       f"WHERE geometry IS NOT NULL").fetchall()
    parts = subdivide_rows(rows, wkb_index=len(keys))
    names = [*keys, "part_index", "geometry"]
    tmp = mc.tmp_dir(cid) / "subdiv.parquet"
    pq.write_table(pa.table({n: [r[i] for r in parts] for i, n in enumerate(names)}), tmp,
                   compression="zstd")
    # Small row groups: the point of this file is that a bbox filter skips most of it.
    summary = mc.gpio_sort(tmp, out, row_group_size=2048)
    tmp.unlink()
    stats = con.execute(f"""SELECT count(*), max(ST_NPoints(geometry)),
                                   round(avg(ST_NPoints(geometry)), 1)
                            FROM '{out.as_posix()}'""").fetchone()
    mc.log(cid, f"subdivided rows {stats[0]:,}, max vertices {stats[1]}, mean {stats[2]}")
    return {"rows": stats[0], "max_vertices": stats[1], "mean_vertices": stats[2],
            "gpio": summary, "parents": len(rows)}


SUBDIV_NOTE = (
    "The same polygons as the default asset, cut into parts of at most {mv} vertices each with "
    "`tools/collections/fisheries_subdivide.py`, with the key columns repeated on every part and "
    "a 0-based `part_index` added. {parents:,} polygons become {rows:,} parts (mean "
    "{mean} vertices, largest {max}). Use this file for a point-in-polygon join over many "
    "positions: a bbox filter skips almost all of it, where the un-subdivided file has to read "
    "whole coastline-following rings. A point can match several parts of one site, so "
    "`SELECT DISTINCT` on the key or `GROUP BY` it. Areas and perimeters on this file are the "
    "**parent's**, not the part's.")


# ---------------------------------------------------------------------------
# Tiles, styles and facts
# ---------------------------------------------------------------------------
def poly_tiles(cid: str, parquet: Path, pmtiles: Path, *, name: str, description: str,
               attribution: str, include: list[str], max_zoom: str = "10") -> dict:
    """Tile the polygons, collapsing the small ones to a point at the zooms that lose them.

    These sets mix a 1,500,000 km2 Pacific monument with a 0.01 km2 state reserve, so without
    `--collapse` most rows vanish below z6 and the browser opens on an almost empty ocean. The
    styles pair this with the circle layer in `eunat.poly_layers`.
    """
    t = mc.tylertoo(parquet, pmtiles, layer=cid, name=name, description=description,
                    attribution=attribution, include=include, max_zoom=max_zoom,
                    extra=["--min-zoom", "0", "--collapse", "--polygon-visibility", "0"])
    mc.log(cid, f"pmtiles {pmtiles.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
                f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


def verify_match_branches(parquet: Path, column: str, values: list[str]) -> list[str]:
    """Raise unless every value occurs in `column`; return the values.

    Written so a style reads `match(col, verify(...))` and the build fails rather
    than shipping a legend entry that paints nothing (BUILDER_BRIEF, "Tiles and styles").
    """
    import duckdb

    present = {r[0] for r in duckdb.connect().execute(
        f'SELECT DISTINCT "{column}" FROM \'{parquet.as_posix()}\'').fetchall()}
    missing = [v for v in values if v not in present]
    if missing:
        raise SystemExit(f"{parquet.name}: {column} has no rows for {missing}")
    return values


def common_facts(parquet: Path) -> dict:
    """Row, geometry, size and bbox facts both collections report."""
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = parquet.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    return {
        "n": q(f"SELECT count(*) FROM '{p}'")[0][0],
        "geom": q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0],
        "bbox": list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0]),
        "area": q(f"SELECT round(min(area_km2), 4), round(median(area_km2), 3), "
                  f"round(max(area_km2), 1), round(sum(area_km2), 1) FROM '{p}'")[0],
        "verts": q(f"SELECT max(vertex_count), round(median(vertex_count)), "
                   f"count(*) FILTER (WHERE vertex_count > 2000), sum(vertex_count) "
                   f"FROM '{p}'")[0],
        "parts": q(f"SELECT max(part_count), count(*) FILTER (WHERE part_count > 1) FROM '{p}'")[0],
    }


def table(rows, head) -> str:
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join("---:" if i else "---" for i in range(len(head))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(
            f"{c:,}" if isinstance(c, int) else ("" if c is None else str(c)) for c in r) + " |")
    return "\n".join(out)


def pct(a, b) -> str:
    return f"{100 * a / b:.1f}%" if b else "n/a"


def subdivided_asset(out: Path, title: str, sub: dict) -> dict:
    return {
        "href": f"./{out.name}",
        "type": "application/vnd.apache.parquet",
        "title": title,
        "description": SUBDIV_NOTE.format(mv=MAX_VERTICES, rows=sub["rows"],
                                          parents=sub["parents"], mean=sub["mean_vertices"],
                                          max=sub["max_vertices"]),
        "roles": ["data"],
        "file:size": out.stat().st_size,
        "file:checksum": mc.checksum(out),
        "table:primary_geometry": "geometry",
        "table:row_count": sub["rows"],
    }


def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path | None,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, extra_assets: dict | None = None,
           extra_links: list[dict] | None = None, extra_fields: dict | None = None) -> None:
    """collection.json + README.md + AGENTS.md. No thumbnail: that is a later step."""
    mc.write_collection(
        collection_id=cid, title=title, description=description, keywords=keywords,
        bbox=bbox, temporal=temporal, row_count=row_count, columns=columns,
        data_path=parquet, data_title=data_title, pmtiles_path=pmtiles,
        pmtiles_title=pmtiles_title, styles=styles_meta, extra_assets=extra_assets,
        extra_links=extra_links, extra_fields=extra_fields)
    mc.write_readme(cid, readme)
    (mc.catalog_dir(cid) / "AGENTS.md").write_text(agents)
    mc.log(cid, f"done: {mc.browser_url(mc.coll_path(cid) + '/collection.json')}")
