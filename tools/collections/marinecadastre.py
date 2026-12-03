"""Shared steps for the US federal zipped-vector collections (MarineCadastre and ENC Direct).

Three collections in this catalog come from the same place in the same shape: NOAA Office for
Coastal Management publishes a single-layer GeoPackage in a zip under
https://marinecadastre.gov/downloads/data/mc/, in EPSG:4269 (NAD83), with MultiPolygon geometry
and a handful of text attributes.

  ports/marinecadastre-anchorage-areas                     Anchorage.zip
  ports/marinecadastre-pilot-boarding-areas                PilotBoardingArea.zip
  maritime-security/marinecadastre-danger-zones-restricted-areas  DangerZoneRestrictedArea.zip

This module holds what they share: the download and unzip, the NAD83 to CRS84 transform, the
derived size and representative-point columns, and the polygon tile and fact helpers. Anything
source-specific (columns, decoding, styles, prose) stays in the per-collection builder.

Verified 2026-12-03: all three zips return HTTP 200 and each holds exactly one `.gpkg`.

`shipping-traffic/noaa-shipping-fairways-lanes` reuses the same steps from a different host and a
different format — a zipped shapefile already in EPSG:4326 from NOAA ENC Direct — through
`fetch_zip(..., suffix=".shp")` and `build_parquet(..., src_crs=None)`.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import marcommon as mc

# EPSG:4269 is NAD83 (the GeoPackages' declared CRS); the catalog publishes OGC:CRS84. The two
# agree to about a metre in the conterminous US, which is below the 10 m positional accuracy
# MarineCadastre claims for these layers, but the transform is applied anyway so the published
# file is honestly CRS84.
SRC_CRS = "EPSG:4269"
DST_CRS = "OGC:CRS84"
DISCLAIMER = "https://www.marinecadastre.gov/about/disclaimer.html"
MC_DATA = "https://marinecadastre.gov/data/"


def fetch_zip(cid: str, zip_name: str, *, suffix: str = ".gpkg", force: bool = False,
              asset_key: str = "zip") -> Path:
    """Download the registry's `zip` asset, extract it, and return the one file ending in suffix.

    The whole archive is extracted (a shapefile needs its .dbf, .shx and .prj siblings) into a
    directory of its own beside the zip, which keeps the untrusted archive contents away from the
    builder's own files.
    """
    t = mc.entry(cid)
    url = next(a["href"] for a in t["source_assets"] if a["key"] == asset_key)
    assert url.endswith(zip_name), f"{cid}: registry zip href {url} does not end in {zip_name}"
    zpath = mc.source_dir(cid) / zip_name
    mc.download(url, zpath, force=force)
    out = zpath.with_suffix(".d")
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.lower().endswith(suffix)]
        if len(names) != 1:
            raise SystemExit(f"{cid}: expected one {suffix} in {zip_name}, found {names}")
        z.extractall(out)
    return out / names[0]


def fetch_gpkg(cid: str, zip_name: str, *, force: bool = False) -> Path:
    """Download <zip_name> from the MarineCadastre download path and return the .gpkg inside it."""
    return fetch_zip(cid, zip_name, suffix=".gpkg", force=force)


# --- Derived geometry columns, in SQL -------------------------------------------------
def geom_sql(geom_col: str, src_crs: str | None = SRC_CRS) -> str:
    """The published geometry: src_crs to CRS84 (skipped when src_crs is None), then ST_MakeValid."""
    if src_crs is None:
        return f'ST_MakeValid("{geom_col}")'
    return (f'ST_MakeValid(ST_Transform("{geom_col}", \'{src_crs}\', \'{DST_CRS}\', '
            f"always_xy := true))")


# NOTE on ST_Area_Spheroid / ST_Perimeter_Spheroid: in DuckDB spatial (checked against 1.5.6)
# these take their coordinates as (latitude, longitude), not (longitude, latitude) like the rest
# of the extension. Called on a CRS84 geometry directly they return the wrong number, and `nan`
# wherever |longitude| > 90 because the value is read as a latitude. Hence ST_FlipCoordinates.
# Verified: a 0.01 degree square at 21.27 N measures 1,149,045 m2 flipped, which agrees with
# ST_Area on the same square reprojected to EPSG:6933 (1,149,045 m2), and `nan` unflipped.
DERIVED_SQL = {
    "area_km2": "round(ST_Area_Spheroid(ST_FlipCoordinates({g})) / 1e6, 6)",
    "perimeter_km": "round(ST_Perimeter_Spheroid(ST_FlipCoordinates({g})) / 1e3, 4)",
    "part_count": "ST_NumGeometries({g})",
    "vertex_count": "ST_NPoints({g})",
    "point_lon": "round(ST_X(ST_ReducePrecision(ST_Centroid({g}), 0.000001)), 6)",
    "point_lat": "round(ST_Y(ST_ReducePrecision(ST_Centroid({g}), 0.000001)), 6)",
}

DERIVED_COLUMNS = [
    ("area_km2", "double",
     "Derived. Area of the polygon in square kilometres, from DuckDB `ST_Area_Spheroid` on the "
     "WGS84 spheroid (a true geodesic area, not a planar one in square degrees). The geometry is "
     "passed through `ST_FlipCoordinates` first, because that function reads its coordinates as "
     "(latitude, longitude); see the agent guide."),
    ("perimeter_km", "double",
     "Derived. Perimeter of the polygon in kilometres, from DuckDB `ST_Perimeter_Spheroid` on the "
     "flipped geometry, for the same reason as `area_km2`."),
    ("part_count", "int32",
     "Derived. Number of polygon parts in the MultiPolygon, from `ST_NumGeometries`. More than one "
     "means the designation covers separated patches of water."),
    ("vertex_count", "int32",
     "Derived. Number of vertices in the geometry, from `ST_NPoints`. Useful for judging whether a "
     "polygon is a simple regulatory rectangle or a traced shoreline."),
    ("point_lon", "double",
     "Derived. Longitude of the polygon centroid in CRS84, rounded to six decimal places. A label "
     "or marker position, not a regulatory point; a centroid can fall outside a concave polygon."),
    ("point_lat", "double",
     "Derived. Latitude of the same centroid."),
]


def build_parquet(cid: str, gpkg: Path, *, layer: str, geom_col: str,
                  select: dict[str, str], columns: list[tuple[str, str, str]],
                  parquet: Path, src_crs: str | None = SRC_CRS) -> dict:
    """Read one GeoPackage layer, apply `select`, add the derived columns, write GeoParquet 2.0.

    `select` maps output column name to a SQL expression over the source columns; a column named
    in `columns` with no entry in `select` and no entry in DERIVED_SQL is taken as-is.
    Returns {"gpio": <gpio check summary>, "rows": n}.
    """
    import duckdb

    parquet.parent.mkdir(parents=True, exist_ok=True)
    tmp = mc.tmp_dir(cid)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    g = geom_sql(geom_col, src_crs)
    con.execute(f"CREATE TABLE src AS SELECT *, {g} AS _geom "
                f"FROM ST_Read('{gpkg.as_posix()}', layer = '{layer}')")
    n = con.execute("SELECT count(*) FROM src").fetchone()[0]
    bad = con.execute("SELECT count(*) FROM src WHERE _geom IS NULL OR NOT ST_IsValid(_geom)"
                      ).fetchone()[0]
    if bad:
        mc.log(cid, f"WARNING: {bad} rows have null or invalid geometry after ST_MakeValid")
    wide = con.execute("SELECT count(*) FROM src WHERE ST_XMax(_geom) - ST_XMin(_geom) > 180"
                       ).fetchone()[0]
    if wide:
        raise SystemExit(f"{cid}: {wide} polygons span more than 180 degrees of longitude: they "
                         "cross the antimeridian unsplit and must be cut before publishing")
    parts = []
    for name, _, _ in columns:
        if name in select:
            parts.append(f'{select[name]} AS "{name}"')
        elif name in DERIVED_SQL:
            parts.append(f'{DERIVED_SQL[name].format(g="_geom")} AS "{name}"')
        else:
            parts.append(f'"{name}"')
    unsorted = tmp / "unsorted.parquet"
    con.execute(f"COPY (SELECT {', '.join(parts)}, ST_AsWKB(_geom) AS geometry FROM src) "
                f"TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    summary = mc.gpio_sort(unsorted, parquet)
    unsorted.unlink()
    documented = {name for name, _, _ in columns} | {"geometry", "bbox"}
    got = {r[0] for r in duckdb.connect().execute(f"DESCRIBE SELECT * FROM '{parquet}'").fetchall()}
    if got != documented:
        raise SystemExit(f"{cid}: column mismatch: undocumented {got - documented}, "
                         f"missing {documented - got}")
    mc.log(cid, f"{n:,} rows -> {parquet.name} ({parquet.stat().st_size:,} bytes)")
    return {"gpio": summary, "rows": n}


GEOMETRY_COLUMN = {
    "name": "geometry",
    "type": "geometry",
    "description": ("Derived. MultiPolygon (WKB) in OGC:CRS84, transformed from the source "
                    "GeoPackage's EPSG:4269 (NAD83) with DuckDB `ST_Transform` and passed through "
                    "`ST_MakeValid`. The NAD83 to CRS84 shift is about a metre, well inside the "
                    "producer's own positional accuracy."),
}
BBOX_COLUMN = {
    "name": "bbox",
    "type": "struct",
    "description": ("Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
                    "CRS84, so a reader can skip row groups on a spatial filter."),
}


def poly_tiles(cid: str, parquet: Path, pmtiles: Path, *, name: str, description: str,
               attribution: str, include: list[str], max_zoom: str = "12") -> dict:
    """Tile small polygons: collapse to a point at the zooms where they are sub-pixel.

    Anchorage grounds, pilot boarding areas and most danger zones are a few hundred metres to a
    few kilometres across, so without `--collapse` they vanish at low zoom and the browser opens
    on an empty ocean. The styles pair this with the circle layer in `eunat.poly_layers`.

    max_zoom is fixed rather than `auto`: tylertoo's sample-based estimate settles on z9 for these
    layers, which quantises the boundary to about 19 m, and a reader zoomed into one berth sees
    that. z12 is about 2.4 m, below the producer's own 10 m positional accuracy, and the archives
    stay well under a megabyte.
    """
    t = mc.tylertoo(parquet, pmtiles, layer=cid, name=name, description=description,
                    attribution=attribution, include=include, max_zoom=max_zoom,
                    extra=["--min-zoom", "0", "--collapse", "--polygon-visibility", "0"])
    mc.log(cid, f"pmtiles {pmtiles.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
                f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


def common_facts(parquet: Path) -> dict:
    """Row, geometry, size and bbox facts every one of these collections reports."""
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = parquet.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = {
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
    return f


def table(rows, head) -> str:
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join("---:" if i else "---" for i in range(len(head))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(
            f"{c:,}" if isinstance(c, int) else ("" if c is None else str(c)) for c in r) + " |")
    return "\n".join(out)


def pct(a, b) -> str:
    return f"{100 * a / b:.1f}%" if b else "n/a"


def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path | None,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, extra_fields: dict | None = None) -> None:
    """write_collection + README + AGENTS.md. No thumbnail: those are rendered separately."""
    mc.write_collection(
        collection_id=cid, title=title, description=description, keywords=keywords, bbox=bbox,
        temporal=temporal, row_count=row_count, columns=columns, data_path=parquet,
        data_title=data_title, pmtiles_path=pmtiles, pmtiles_title=pmtiles_title,
        styles=styles_meta, extra_fields=extra_fields)
    mc.write_readme(cid, readme)
    (mc.catalog_dir(cid) / "AGENTS.md").write_text(agents)
    mc.log(cid, f"done: {mc.browser_url(mc.coll_path(cid) + '/collection.json')}")
