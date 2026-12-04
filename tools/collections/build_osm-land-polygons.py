#!/usr/bin/env python3
"""Build the `coast-bathymetry/osm-land-polygons` collection end to end.

    python3 tools/collections/build_osm-land-polygons.py [--refresh] [--skip-tiles]

The land side of the same OSMCoastline rings that
`coast-bathymetry/osm-water-polygons` publishes the sea side of: continents and islands,
cut into 1-degree chunks, from `land-polygons-split-4326.zip`. Tier 3 in the registry,
because one of the two files plus a negated test answers the land/water question on its
own; this one exists for the reader who needs the land side as its own indexed table.

Writes:

  staging/publish/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet
  staging/publish/coast-bathymetry/osm-land-polygons/osm-land-polygons-subdivided.parquet
  staging/publish/coast-bathymetry/osm-land-polygons/osm-land-polygons.pmtiles
  catalog/coast-bathymetry/osm-land-polygons/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import marcommon as mc  # noqa: E402
import osm_polygons as op  # noqa: E402
import osmcommon as oc  # noqa: E402
from eunat import poly_layers  # noqa: E402
from marcommon import checksum, step, style_doc, write_collection, write_readme  # noqa: E402

ID = "osm-land-polygons"
WATER = "osm-water-polygons"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
SPEC = oc.POLYGON_SOURCES[ID]
DARK, ANCHOR, LIGHT = oc.PALETTE[ID]
ATTRIBUTION = f"{oc.ATTRIBUTION} (ODbL), polygons by osmdata.openstreetmap.de"
# The pale end of the catalog's cyan family, so land and water read as complements
# rather than as two datasets (docs/research/styles-plan.md palette plan).
SIZE_RAMP = ["#123b4d", "#235c75", "#3f8ca8", "#8ccadd", "#d6ecf3"]
TILE_PROPS = ["polygon_id", "chunk_x", "chunk_y", "area_km2", "vertex_count"]
MAX_ZOOM = "8"

STYLES = [
    {"file": "land-mask.json", "default": True, "title": "Land mask (one colour)",
     "description": "Every land polygon in one pale cyan-grey at 0.9 opacity: the land as a "
                    "single mask, the complement of "
                    "[osm-water-polygons](../osm-water-polygons/README.md). One question, one "
                    "answer, so there is nothing to classify and **no legend renders**, by "
                    "design."},
    {"file": "polygon-size.json", "default": False, "title": "Piece size (km², five bands)",
     "description": "Five dark-to-pale bands on the derived `area_km2`, cut at the quintiles of "
                    "this release so every legend class holds a fifth of the rows. It separates "
                    "the hundreds of thousands of small islands and rocks from the full "
                    "1-degree chunks of continental interior, which is the shape of this file: "
                    "most rows are tiny, most area is in a few. The only legend-bearing style "
                    "here."},
    {"file": "overlay.json", "default": False, "title": "Low-opacity overlay",
     "description": "The same mask at 0.3 opacity with a crisper outline, for drawing under or "
                    "over another collection without hiding it. No legend, by design."},
]

TILE_NOTE = (
    "The tiles stop at z8, for the same reason as the water collection: the full coastline at "
    "z14 would be a tens-of-gigabytes archive that nothing in this collection's job needs, since "
    "the land/water test runs against the GeoParquet. z8 is about 600 m per pixel. The producer "
    "publishes a simplified variant for z0-z9 only; for finer tiles, re-tile a bbox of the "
    "Parquet with the command below and a larger `--max-zoom`.")


def log(msg):
    mc.log(ID, msg)


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="OpenStreetMap land polygons (continents and islands)",
        description="Continents and islands as polygons, from OSM coastline ways assembled by "
                    "OSMCoastline and cut into 1-degree chunks",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom=MAX_ZOOM,
        extra=["--min-zoom", "0"], memory="4000MB")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes {oc.tile_note(t)}")
    return t


def write_styles(f) -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    bands = list(zip(f["area_edges"], SIZE_RAMP[1:]))
    styles = {
        "land-mask.json": doc("Land mask", poly_layers(ID, ANCHOR, layer_id="land", opacity=0.9)),
        "polygon-size.json": doc("Land pieces by area",
                                 poly_layers(ID, step("area_km2", SIZE_RAMP[0], bands),
                                             layer_id="size", opacity=0.9)),
        "overlay.json": doc("Land, low-opacity overlay",
                            poly_layers(ID, ANCHOR, layer_id="wash", opacity=0.3,
                                        line_width=["interpolate", ["linear"], ["zoom"],
                                                    0, 0.4, 6, 0.9, 12, 1.6])),
    }
    mc.write_style_files(CDIR, styles)
    log(f"{len(styles)} styles; size bands at {f['area_edges']} km²")


def columns(f) -> list[dict]:
    return [
        {"name": "polygon_id", "type": "int32", "description":
            "Derived by this catalog. The source shapefile has two columns, `x` and `y`, and no "
            f"identifier, so rows are numbered 1 to {f['rows']:,} over a deterministic order "
            "(`chunk_x`, `chunk_y`, descending `area_km2`, then the piece's own west and south "
            "edge). **Stable within a release only**: the polygons are regenerated from OSM "
            "continuously. Unique and never null (checked at build time)."},
        {"name": "chunk_x", "type": "int32", "description":
            "Source column `x`. Undocumented by the producer; established here by measurement. "
            "It is the integer longitude of the south-west corner of the 1-degree cell this "
            f"piece was clipped to: correlation with the piece's own `bbox.xmin` is "
            f"{f['cell_fit'][0]}, and {f['cell_fit'][2]:,} of {f['rows']:,} rows sit inside "
            f"[`chunk_x`, `chunk_x` + 1] widened by 0.2 degrees. Range {f['chunk_x_range'][0]} "
            f"to {f['chunk_x_range'][1]}; {f['cells']:,} distinct cells carry land."},
        {"name": "chunk_y", "type": "int32", "description":
            "Source column `y`, the integer latitude of the same cell corner (correlation with "
            f"`bbox.ymin` {f['cell_fit'][1]}). Range {f['chunk_x_range'][2]} to "
            f"{f['chunk_x_range'][3]}. With `chunk_x` it identifies the cell, and up to "
            f"{f['cell_rows_max']:,} rows share one cell — the small-island archipelagos."},
        {"name": "area_km2", "type": "double", "description":
            "Derived by this catalog: the piece's area in square kilometres, measured with "
            f"`ST_Area` on a cylindrical equal-area projection (`{op.CEA}`). The producer "
            f"publishes no area. Range {f['area_min']:.6f} to {f['area_max']:,.1f} km², median "
            f"{f['area_median']:,.4f}, {f['area_sum']:,.0f} km² in total — close to the "
            "148.9 million km² of the Earth's land surface, short of it by the ice sheets the "
            "producer ships separately and by inland water, which is cut out of these polygons. "
            "A 1-degree cell is about 12 300 km² at the equator, which is the ceiling for a "
            "row: this is the area of a *piece*, never of an island."},
        {"name": "vertex_count", "type": "int32", "description":
            "Derived by this catalog: `ST_NPoints` of the repaired geometry. "
            f"{f['vertex_sum']:,} vertices in all, median {f['vertex_median']:,.0f}, "
            f"{f['vertex_max']:,} in the heaviest row. The reason the `{SUBDIV.name}` companion "
            "exists."},
        {"name": "geometry", "type": "geometry", "description":
            "The land piece, WKB MultiPolygon in OGC:CRS84, longitudes -180 to 180. Read from "
            f"`{SPEC['shp']}` through GDAL (which applies the `.prj` axis order, latitude first, "
            "so coordinates arrive as longitude/latitude) and passed through `ST_MakeValid` — "
            f"{f['source_invalid']:,} of {f['source_rows']:,} source rows needed it. Already cut "
            f"at +/-180 by the producer: {f['parts']:,} polygon parts, {f['straddling']} "
            "straddling the antimeridian (checked at build time; the build fails if any does)."},
        {"name": "bbox", "type": "struct", "description":
            "Derived. The GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
            "degrees, written by [gpio](https://github.com/developmentseed/geoparquet-io). "
            "Filter on it before `ST_Contains`; with 1-degree pieces it prunes very well."},
    ]


SUBDIV_NOTE = (
    "The same land pieces, cut along the longer side of each part's bounding box until a part "
    "holds at most {mv} vertices, so a point-in-polygon join reads few bytes per probe. "
    "{pieces:,} rows, mean {mean} vertices, {max} at most. Columns: `polygon_id`, `chunk_x`, "
    "`chunk_y`, `area_km2` (the **parent** piece's area, repeated on every part), `part_index`, "
    "`vertex_count` (the part's own), `geometry` and `bbox`. Join vessel positions against this "
    "one; the un-subdivided file stays the default asset.")


def description(f) -> str:
    return (
        f"The land, as {f['rows']:,} polygons: continents and islands, the **strict complement** "
        "of [osm-water-polygons](../osm-water-polygons/README.md). Both come from one run of "
        f"[OSMCoastline]({oc.OSMCOASTLINE}) over every OpenStreetMap way tagged "
        f"[`natural=coastline`]({oc.COASTLINE_WIKI}): the rings are assembled once, and "
        f"[osmdata.openstreetmap.de]({SPEC['page']}) publishes the sea side and the land side as "
        "two shapefiles in the same release. One row is one piece of land inside one 1-degree "
        f"cell ({f['cells']:,} cells carry land), because the producer cuts the big polygons "
        "into chunks.\n\n"
        "**Which of the two do you want?** For an at-sea flag on a vessel position, use the "
        "water collection and test for a match. Use this one when you need the land side as its "
        f"own indexed table: nearest-land distance, a land mask to subtract, or a "
        f"\"which positions are implausibly inland\" check on an AIS feed. The companion "
        f"`{SUBDIV.name}` ({f['sub']['pieces']:,} pieces of at most {op.MAX_VERTICES} vertices) "
        "is the file to join against.\n\n"
        "The same two caveats as its sibling apply, in the producer's words: the chunks "
        f"\"{oc.OSMDATA_OVERLAP_WORDS[1:-1]}\", so a position near a cell edge matches more than "
        "one row; and the data is cut from the coastline only, so inland water is simply absent "
        "— a vessel on a lake is in neither collection. Licensed under the ODbL: share-alike, "
        f"and credit {oc.ATTRIBUTION}."
    )


def readme_body(f, tiles) -> str:
    return f"""
{op.licence_paragraph()}

## What a row is, and when to use this rather than the water file

One piece of land, inside one 1-degree cell. {f['rows']:,} rows, all {f['with_geom']:,}
with geometry, all {f['rows']:,} tiled, from {f['source_rows']:,} features in the source
shapefile — nothing dropped. No name, no country, no ISO code: the source has two columns,
`x` and `y`, and everything else here is derived and labelled as such.

This collection is **tier 3 and deliberately lean**: it is the complement of
[osm-water-polygons](../osm-water-polygons/README.md), from the same rings and the same
release, so most readers need one of the two, not both.

| You want | Use |
|---|---|
| "is this vessel at sea?" | [osm-water-polygons](../osm-water-polygons/README.md), test for a match |
| "is this position on land?" (ports, berths, AIS noise, geocoding a bad fix) | this collection |
| "how far offshore is it?" | [nasa-dist2coast](../nasa-dist2coast/README.md) — a raster, far cheaper than a distance to these polygons |
| "the coastline as a line" | `ST_Boundary` of either file; see the [agent guide](AGENTS.md) |
| "is it in a lake or a river?" | neither: inland water is out of scope here |

The producer describes the derivation as:

> {oc.OSMDATA_DERIVATION_WORDS}

and the dataset as "{SPEC['what']}", in the variant this catalog mirrors ({SPEC['variant']}).

## Coverage

{f['area_sum']:,.0f} km² of land in {f['cells']:,} distinct 1-degree cells, up to
{f['cell_rows_max']:,} rows in one cell. Bounding box
{f['xmin']:.3f}, {f['ymin']:.3f} to {f['xmax']:.3f}, {f['ymax']:.3f}: it reaches the south
pole, and stops at {f['ymax']:.2f}° north, where the Greenland and Arctic ice sheets are
published as the producer's separate
[icesheet]({oc.OSMDATA}data/icesheet-polygons.html) datasets, which this collection does
not include.

{op.area_bands_table(f)}

{op.vertex_bands_table(f)}

The heaviest pieces:

{op.largest_table(f)}

## Quirks

- **Neighbouring pieces overlap**, exactly as in the water file. The producer:
  "{oc.OSMDATA_OVERLAP_WORDS[1:-1]}" Measured here, a piece reaches a median
  {f['margin'][0]}″ and at most {f['margin'][1]}″ past its own cell, about
  {f['margin'][2]} km at the equator. Of {f['overlap'][1]} points tested on a cell's
  eastern edge, {f['overlap'][0]} fall in more than one row (up to {f['overlap'][2]}).
  `SELECT DISTINCT` or `GROUP BY` your own key.
- **Most rows are tiny.** The median piece is {f['area_median']:,.4f} km²: rocks, skerries
  and islets. Anything that counts rows rather than area is counting islets.
- **Inland water is cut out, lakes are not polygons here.** The data is the coastline
  only, so a large lake appears as a hole in a land piece where OSM maps its shore as
  coastline and as plain land where it does not. Do not read a hole as "water".
- **The ice sheets are missing**, which is why the northern limit is {f['ymax']:.2f}° and
  why Antarctica's coast is the ice edge rather than rock.
- **The coastline can be broken upstream.** "{oc.OSMDATA_BROKEN_WORDS[1:-1]}"
- **There is no stable identifier.** `polygon_id` is this catalog's row number.
- **Not for navigation**, and not a survey product: OSM's coastline is volunteer-mapped,
  nominally at mean high water, with no stated positional accuracy.

## Fixing the data

A wrong coastline is an OSM edit: find it in the
[Geofabrik OSM Inspector coastline view]({oc.OSM_INSPECTOR}) and fix the
`natural=coastline` ways upstream. Problems with the assembly or the download go to the
[producer]({oc.OSMDATA}info/contact.html) or to
[osmcode/osmcoastline](https://github.com/osmcode/osmcoastline). Nothing is fixable in
this mirror.

## Further reading

- [Land polygons dataset page]({SPEC['page']}) — the producer's own description and every variant
- [Water polygons]({oc.POLYGON_SOURCES[WATER]['page']}) — the other side of the same rings
- [Coastline processing]({oc.OSMDATA}processing/coastline.html) and [OSMCoastline]({oc.OSMCOASTLINE})
- [`natural=coastline` in the OSM wiki]({oc.COASTLINE_WIKI})
- [osmdata.openstreetmap.de licence]({oc.OSMDATA_LICENSE_PAGE}) and [openstreetmap.org/copyright]({oc.COPYRIGHT})
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/coast-bathymetry.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    water_sub = (f"{mc.PUBLIC_BASE}/{mc.coll_path(WATER)}/{WATER}-subdivided.parquet")
    return f"""# Agent guide: OpenStreetMap land polygons

{f['rows']:,} MultiPolygon rows, all with geometry: the land side of the OSM coastline, cut
into 1-degree pieces. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type), WKB in
OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. ODbL: credit
{oc.ATTRIBUTION}, and a database you derive from this one is ODbL too.

| File | Size | Rows |
|---|---:|---:|
| [`{PARQUET.name}`]({url}) | {PARQUET.stat().st_size / 1e6:,.1f} MB | {f['rows']:,} |
| [`{SUBDIV.name}`]({sub}) | {SUBDIV.stat().st_size / 1e6:,.1f} MB | {f['sub']['pieces']:,} |
| `{PMTILES.name}` | {PMTILES.stat().st_size / 1e6:,.1f} MB | — |

## Keys

| Column | Use |
|---|---|
| `polygon_id` | This catalog's row number, 1 to {f['rows']:,}. Unique, never null, **stable within this release only**. |
| `chunk_x`, `chunk_y` | Source `x`, `y`: the integer lon/lat corner of the 1-degree cell. Not unique (up to {f['cell_rows_max']:,} rows per cell). The cheap way to read one cell. |
| nothing else | No name, no country, no ISO code. For those, join to a boundary collection. |

## Quirks a query will hit

- **This is the complement of [osm-water-polygons](../osm-water-polygons/README.md)**, from
  the same rings. Do not compute an at-sea flag from both and expect them to partition the
  world: inland water is in neither, and the overlapping cell margins put a sliver in both.
- **Duplicates near cell edges**: neighbouring pieces overlap by a median
  {f['margin'][0]}″ ({f['margin'][2]} km at the equator). {f['overlap'][0]} of
  {f['overlap'][1]} points tested on a cell edge matched more than one row (up to
  {f['overlap'][2]}). Aggregate per vessel, not per matching row.
- **Use `{SUBDIV.name}` for point-in-polygon.** The full file holds {f['vertex_sum']:,}
  vertices and up to {f['vertex_max']:,} in one row; the companion holds
  {f['sub']['pieces']:,} parts of at most {op.MAX_VERTICES} vertices with the same keys.
- **{f['rows']:,} rows, median area {f['area_median']:,.4f} km².** Most rows are islets;
  weight by `area_km2` if you are summarising.
- **Already split at +/-180** ({f['parts']:,} parts, {f['straddling']} straddling).
- **No temporal columns.** The release is the whole file's: `maritime:source_release` in
  collection.json.

## Recipes (every one run against this build)

Is a position on land? The inverse of the water test, and the reason this file exists:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (111000001, 4.90, 52.37),      -- central Amsterdam: on land
    (205521000, 3.05, 51.45),      -- off Zeebrugge: not on land
    (636092932, 55.10, 25.00))     -- Strait of Hormuz: not on land
SELECT v.mmsi,
       count(l.polygon_id) > 0 AS on_land,
       count(l.polygon_id)     AS matching_pieces
FROM vessels v
LEFT JOIN read_parquet('{sub}') l
  ON ST_Intersects(l.geometry, ST_Point(v.lon, v.lat))
GROUP BY v.mmsi
ORDER BY v.mmsi;
```

The honest three-way answer, land / sea / neither, which needs both collections and is the
reason the catalog publishes this one at all:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (111000001, 4.90, 52.37),      -- Amsterdam: land
    (205521000, 3.05, 51.45),      -- off Zeebrugge: sea
    (111000002, -87.60, 43.00))    -- Lake Michigan: neither
SELECT v.mmsi,
       EXISTS (SELECT 1 FROM read_parquet('{sub}') l
               WHERE ST_Intersects(l.geometry, ST_Point(v.lon, v.lat))) AS on_land,
       EXISTS (SELECT 1 FROM read_parquet('{water_sub}') w
               WHERE ST_Intersects(w.geometry, ST_Point(v.lon, v.lat))) AS at_sea
FROM vessels v
ORDER BY v.mmsi;
```

One cell, cheaply, through the bbox column:

```sql
SELECT polygon_id, chunk_x, chunk_y, round(area_km2, 3) AS area_km2, vertex_count
FROM read_parquet('{url}')
WHERE bbox.xmin < 4.5 AND bbox.xmax > 3.5
  AND bbox.ymin < 52.5 AND bbox.ymax > 51.5
ORDER BY area_km2 DESC
LIMIT 10;
```

The coastline as a line layer, per piece (its cell edges are in there too, and are not
coast — see the water collection's agent guide for the caveat):

```sql
INSTALL spatial; LOAD spatial;
SELECT polygon_id, ST_NPoints(ST_Boundary(geometry)) AS boundary_vertices
FROM read_parquet('{url}')
WHERE chunk_x = 4 AND chunk_y = 51
ORDER BY boundary_vertices DESC
LIMIT 5;
```

Check the companion against the full file, which is how the build verifies it:

```sql
SELECT (SELECT count(DISTINCT polygon_id) FROM read_parquet('{sub}')) AS pieces_in_companion,
       (SELECT count(*) FROM read_parquet('{url}'))                   AS rows_in_full,
       (SELECT max(vertex_count) FROM read_parquet('{sub}'))          AS max_part_vertices;
```

## Related collections

- [osm-water-polygons](../osm-water-polygons/README.md) — the sea side of the same rings.
- [nasa-dist2coast](../nasa-dist2coast/README.md) — distance to the nearest coastline.
- [gebco-2025-grid](../gebco-2025-grid/README.md) — depth, and elevation on land.

{op.how_built(ID, SPEC['shp'], SPEC, f, tiles)}

{TILE_NOTE}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the zip")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    src = oc.fetch_polygons(ID, force=args.refresh)
    built = op.build_parquet(ID, src["shp"], PARQUET, SUBDIV, tmp=TMP)
    f = op.facts(ID, src["shp"], PARQUET, SUBDIV, built)
    f["stamp"] = src["stamp"]
    tiles = (build_tiles() if not (args.skip_tiles and PMTILES.exists())
             else {"command": "(skipped)", "zmin": 0, "zmax": int(MAX_ZOOM), "z0_bytes": 0,
                   "max_tile_bytes": 0})
    write_styles(f)
    extra_assets = {
        "data-subdivided": {
            "href": f"./{SUBDIV.name}",
            "type": "application/vnd.apache.parquet",
            "title": "Land polygons, subdivided for point-in-polygon joins",
            "description": SUBDIV_NOTE.format(mv=op.MAX_VERTICES, pieces=f["sub"]["pieces"],
                                              mean=f["sub"]["mean_vertices"],
                                              max=f"{f['sub']['max_vertices']:,}"),
            "roles": ["data"],
            "file:size": SUBDIV.stat().st_size,
            "file:checksum": checksum(SUBDIV),
            "table:primary_geometry": "geometry",
            "table:row_count": f["sub"]["pieces"],
        },
    }
    write_collection(
        collection_id=ID,
        title="OpenStreetMap land polygons (continents and islands)",
        description=description(f),
        keywords=["coastline", "land", "land-water mask", "islands", "continents",
                  "OpenStreetMap", "OSMCoastline", "ODbL", "polygons", "global"],
        bbox=f["bbox"], temporal=("2026-12-03T01:51:02Z", None),
        row_count=f["rows"], columns=columns(f), data_path=PARQUET,
        data_title="OpenStreetMap land polygons, GeoParquet (full resolution)",
        pmtiles_path=PMTILES,
        pmtiles_title=f"OpenStreetMap land polygons, PMTiles (layer: {ID})",
        styles=STYLES, extra_assets=extra_assets,
        extra_links=[
            {"rel": "related",
             "href": mc.json_url(f"{mc.coll_path(WATER)}/collection.json"),
             "type": "application/json",
             "title": "OpenStreetMap water polygons (the sea side of the same rings)"},
            {"rel": "related",
             "href": mc.json_url(f"{mc.coll_path('nasa-dist2coast')}/collection.json"),
             "type": "application/json",
             "title": "Distance to the nearest coastline (NASA/PacIOOS)"},
        ],
        extra_fields={"maritime:subdivided_max_vertices": op.MAX_VERTICES,
                      "maritime:subdivided_pieces": f["sub"]["pieces"],
                      "maritime:source_last_modified": f["stamp"]},
    )
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {mc.browser_url(mc.coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
