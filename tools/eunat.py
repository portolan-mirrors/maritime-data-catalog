"""Helpers shared by the collection builders, over and above marcommon.py.

Copied from the sibling global-airports-catalog, where this file held the helpers its
national-authority builders shared. Its OurAirports code-and-position matching went with
`oacommon.py`, which this catalog does not use. What is left is source-agnostic:

- `wfs_pages`: page a WFS 2.0 layer to JSON files in source_dir via marcommon.download.
  EMODnet, EEA and several national hydrographic offices publish WFS.
- `local_metrics`: area and minimum-rotated-rectangle length/width in metres, computed on a
  local equirectangular projection (good to well under 1 % at harbour scale, and not to be
  used on an EEZ-sized polygon: project those properly or use a geodesic area).
- `poly_layers`: the fill, outline and collapsed-point layers a polygon style needs.
- `finish`: the common tail of every builder (write the collection twice so the thumbnail is
  included, README, AGENTS.md).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402

UA_NOTE = "pages fetched with marcommon.download (curl)"


# ---------------------------------------------------------------------------
# Downloads
# ---------------------------------------------------------------------------
def wfs_pages(base: str, typename: str, dest: Path, *, count: int = 1000, sortby: str = "cleabs",
              force: bool = False) -> tuple[list[Path], int]:
    """Download a WFS 2.0 layer as GeoJSON pages (EPSG:4326, stable order). Returns (files, hits)."""
    hits_file = mc.download(
        f"{base}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={typename}&RESULTTYPE=hits",
        dest / f"{typename.replace(':', '_')}_hits.xml", force=force)
    hits = int(re.search(r'numberMatched="(\d+)"', hits_file.read_text()).group(1))
    files = []
    for i, start in enumerate(range(0, hits, count)):
        url = (f"{base}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={typename}"
               f"&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&SORTBY={sortby}"
               f"&COUNT={count}&STARTINDEX={start}")
        files.append(mc.download(url, dest / f"{typename.replace(':', '_')}_{i:03d}.json", force=force))
    return files, hits


def _local(geom, lat0, lon0):
    """Project a lon/lat geometry to metres around (lat0, lon0)."""
    kx = 111_320.0 * math.cos(math.radians(lat0))
    ky = 110_574.0
    return shapely.transform(geom, lambda c: np.column_stack(((c[:, 0] - lon0) * kx, (c[:, 1] - lat0) * ky)))


# ---------------------------------------------------------------------------
# Geometry metrics
# ---------------------------------------------------------------------------
def local_metrics(geom) -> tuple[float, float, float]:
    """(area_m2, length_m, width_m) of a lon/lat polygon; length and width are the sides of its
    minimum rotated rectangle, in metres, on a local equirectangular projection."""
    c = geom.representative_point()
    g = _local(geom, c.y, c.x)
    rect = g.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return float(g.area), 0.0, 0.0
    xs, ys = rect.exterior.coords.xy
    s1 = math.hypot(xs[1] - xs[0], ys[1] - ys[0])
    s2 = math.hypot(xs[2] - xs[1], ys[2] - ys[1])
    return float(g.area), max(s1, s2), min(s1, s2)


# ---------------------------------------------------------------------------
# Docs helpers
# ---------------------------------------------------------------------------
def pct(a, b) -> str:
    return f"{100 * a / b:.1f}%" if b else "n/a"


def md_table(rows: list[tuple], head: tuple[str, ...]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---:" if i else "---" for i in range(len(head))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(f"{c:,}" if isinstance(c, int) else str(c) for c in r) + " |")
    return "\n".join(out)


def check_columns(parquet: Path, documented: list[str]) -> None:
    import duckdb
    cols = [r[0] for r in duckdb.connect().execute(f"DESCRIBE SELECT * FROM '{parquet}'").fetchall()]
    want = set(documented) | {"geometry", "bbox"}
    if set(cols) != want:
        raise SystemExit(f"column mismatch: undocumented {set(cols) - want}, missing {want - set(cols)}")


# ---------------------------------------------------------------------------
# Styles and the common builder tail
# ---------------------------------------------------------------------------
# A circle layer on a source that holds polygons or lines needs this filter. Without it,
# MapLibre draws a circle at every vertex of every polygon and line. MapLibre reports a
# multi-part point as "MultiPoint", so the filter accepts both names.
POINT_ONLY = ["match", ["geometry-type"], ["Point", "MultiPoint"], True, False]


def poly_layers(cid: str, colour, *, layer_id: str, flt=None, opacity: float = 0.8, line_width=None) -> list[dict]:
    """A fill layer coloured by `colour`, an outline layer, and a dot layer, in the same colours.

    The legend comes from the fill layer's match or step. The dot layer draws the points
    tylertoo writes for a builder that passes `--collapse`: a harbour or anchorage area is
    far below one pixel at a world zoom, so the tiles carry it as a point there, and a fill
    layer does not draw a point.

    The dot layer must carry the POINT_ONLY filter. MapLibre draws a circle layer at every
    vertex of a polygon or line feature, not only at point features. An unfiltered dot layer
    covers each polygon outline with circles. With the filter it draws nothing at the zooms
    that carry the polygon, so a style for EEZ-sized polygons can keep it too."""
    lw = line_width or ["interpolate", ["linear"], ["zoom"], 4, 0.4, 10, 0.8, 14, 1.4]
    fill = {"id": layer_id, "type": "fill", "source": cid, "source-layer": cid,
            "paint": {"fill-color": colour, "fill-opacity": opacity}}
    line = {"id": layer_id + "-outline", "type": "line", "source": cid, "source-layer": cid,
            "paint": {"line-color": colour, "line-width": lw}}
    dot = {"id": layer_id + "-dot", "type": "circle", "source": cid, "source-layer": cid,
           "paint": {"circle-color": colour,
                     "circle-radius": ["interpolate", ["linear"], ["zoom"], 0, 1.6, 4, 2.4, 8, 3.2],
                     "circle-opacity": opacity}}
    if flt:
        fill["filter"] = flt
        line["filter"] = flt
    dot["filter"] = ["all", POINT_ONLY, flt] if flt else POINT_ONLY
    return [fill, line, dot]


def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, window: str, extra_fields: dict | None = None,
           marker: float = 7.0) -> None:
    cdir = mc.catalog_dir(cid)
    for attempt in range(2):
        mc.write_collection(collection_id=cid, title=title, description=description, keywords=keywords,
                            bbox=bbox, temporal=temporal, row_count=row_count, columns=columns,
                            data_path=parquet, data_title=data_title, pmtiles_path=pmtiles,
                            pmtiles_title=pmtiles_title, styles=styles_meta, extra_fields=extra_fields)
        if attempt == 0:
            thumbnail(cid, window, marker=marker)
    mc.write_readme(cid, readme)
    (cdir / "AGENTS.md").write_text(agents)
    mc.log(cid, f"done: {mc.browser_url(mc.coll_path(cid) + '/collection.json')}")


def thumbnail(cid: str, window: str, marker: float = 7.0) -> None:
    """Like tools/thumbnail.py, but also draws a dot on every polygon's representative point.

    A harbour, anchorage or small-MPA polygon is at most a few kilometres across, so at sea-area
    scale tools/thumbnail.py draws it as a speck or not at all. This reuses its land layer and
    colour-expression evaluator, and adds the dots. A point layer gets dots only, and a
    collection that mixes polygons and points gets both. Use tools/thumbnail.py itself for the
    large polygons (zones, sea areas, fishing areas)."""
    import matplotlib
    matplotlib.use("Agg")
    import geopandas as gpd
    import matplotlib.pyplot as plt
    import thumbnail as th

    coll_dir = mc.CATALOG / mc.coll_path(cid)
    coll = json.loads((coll_dir / "collection.json").read_text())
    default = next(a for a in coll["assets"].values() if "default" in a.get("roles", []))
    style = json.loads((coll_dir / default["href"]).read_text())
    layer = next(l for l in style["layers"] if l["type"] in ("circle", "line", "fill"))
    key = {"circle": "circle-color", "line": "line-color", "fill": "fill-color"}[layer["type"]]
    expr = layer["paint"][key]
    gdf = gpd.read_parquet(mc.PUBLISH / mc.coll_path(cid) / Path(coll["assets"]["data"]["href"]).name)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
    cols = [c for c in gdf.columns if c != "geometry"]
    gdf["_c"] = [th.colour_for(expr, dict(zip(cols, row))) for row in gdf[cols].itertuples(index=False)]
    minx, miny, maxx, maxy = map(float, window.split(","))
    fig = plt.figure(figsize=(6, 4), dpi=150, facecolor="#dfe6ec")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#dfe6ec")
    th.land().plot(ax=ax, color="#f6f4ef", edgecolor="#c9c4b8", linewidth=0.2)
    # A collection can hold both (a port collection with harbour areas and berth points), so
    # fill the polygons it has and dot every row. representative_point() returns a point as itself.
    polys = gdf[gdf.geometry.geom_type.isin(("Polygon", "MultiPolygon"))]
    if not polys.empty:
        polys.plot(ax=ax, color=polys["_c"], linewidth=0)
    pts = gdf.geometry.representative_point()
    ax.scatter(pts.x, pts.y, s=marker, c=gdf["_c"], linewidths=0.3, edgecolors="#33333388", zorder=3)
    # Frame to 3:2 on the ground: a degree of longitude is cos(lat) as long as a degree of latitude.
    k = math.cos(math.radians((miny + maxy) / 2))
    w, h = (maxx - minx) * k, maxy - miny
    if w / h > 1.5:
        cy = (miny + maxy) / 2
        miny, maxy = cy - w / 3, cy + w / 3
    else:
        cx = (minx + maxx) / 2
        minx, maxx = cx - h * 0.75 / k, cx + h * 0.75 / k
    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_aspect("auto")
    ax.set_axis_off()
    out = coll_dir / "thumbnail.png"
    fig.savefig(out, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    mc.log(cid, f"wrote {out} ({out.stat().st_size // 1024} KB)")
