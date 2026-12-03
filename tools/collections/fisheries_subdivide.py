"""Subdivide large polygons, for the `*-subdivided` companion assets.

AGENTS.md "Built for the join" asks every large-polygon collection to publish a
companion GeoParquet whose parts hold about 256 vertices each, with the same key
columns, so a point-in-polygon join over millions of AIS positions reads few
bytes per probe. DuckDB spatial has no `ST_Subdivide`, so this module does the
same job with shapely: it cuts a polygon along the longer side of its bounding
box, over and over, until every part is small enough.

The result covers the input exactly. Each output row keeps its parent's key
columns and adds `part_index`, so a join aggregates back to one row per area.
"""
from __future__ import annotations

from shapely import box, from_wkb, get_num_coordinates, intersection, to_wkb
from shapely.geometry.base import BaseGeometry

MAX_VERTICES = 256
MAX_DEPTH = 24


def _flatten(geom: BaseGeometry) -> list[BaseGeometry]:
    """Polygon parts of a geometry, dropping empty and non-areal pieces."""
    if geom.is_empty:
        return []
    kind = geom.geom_type
    if kind == "Polygon":
        return [geom]
    if kind in ("MultiPolygon", "GeometryCollection"):
        out: list[BaseGeometry] = []
        for part in geom.geoms:
            out += _flatten(part)
        return out
    return []


def _split(geom: BaseGeometry, max_vertices: int, depth: int) -> list[BaseGeometry]:
    parts = _flatten(geom)
    out: list[BaseGeometry] = []
    for part in parts:
        if get_num_coordinates(part) <= max_vertices or depth >= MAX_DEPTH:
            out.append(part)
            continue
        xmin, ymin, xmax, ymax = part.bounds
        if xmax - xmin >= ymax - ymin:
            mid = (xmin + xmax) / 2
            halves = (box(xmin, ymin, mid, ymax), box(mid, ymin, xmax, ymax))
        else:
            mid = (ymin + ymax) / 2
            halves = (box(xmin, ymin, xmax, mid), box(xmin, mid, xmax, ymax))
        for half in halves:
            piece = intersection(part, half)
            if not piece.is_empty:
                out += _split(piece, max_vertices, depth + 1)
    return out


def subdivide_wkb(wkb: bytes, max_vertices: int = MAX_VERTICES) -> list[bytes]:
    """WKB in, a list of polygon-part WKB out. Vertex count per part <= max_vertices."""
    geom = from_wkb(wkb)
    return [to_wkb(p, output_dimension=2) for p in _split(geom, max_vertices, 0)]


def subdivide_rows(rows: list[tuple], wkb_index: int,
                   max_vertices: int = MAX_VERTICES) -> list[tuple]:
    """Expand each row into one row per part, appending (part_index, part_wkb).

    `rows` holds the key columns and the parent WKB at `wkb_index`. The parent
    WKB is removed from the output tuple; the part WKB is the last element.
    """
    out: list[tuple] = []
    for row in rows:
        keys = tuple(v for i, v in enumerate(row) if i != wkb_index)
        for i, part in enumerate(subdivide_wkb(row[wkb_index], max_vertices)):
            out.append((*keys, i, part))
    return out
