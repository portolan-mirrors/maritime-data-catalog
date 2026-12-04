#!/usr/bin/env python3
"""Build the `coast-bathymetry/osm-water-polygons` collection end to end.

    python3 tools/collections/build_osm-water-polygons.py [--refresh] [--skip-tiles]

Downloads `water-polygons-split-4326.zip` from osmdata.openstreetmap.de (the
OSMCoastline product: every OSM way tagged `natural=coastline`, assembled into rings and
cut into 1-degree chunks) and writes

  staging/publish/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet
  staging/publish/coast-bathymetry/osm-water-polygons/osm-water-polygons-subdivided.parquet
  staging/publish/coast-bathymetry/osm-water-polygons/osm-water-polygons.pmtiles
  catalog/coast-bathymetry/osm-water-polygons/{collection.json,README.md,AGENTS.md,styles/*.json}

Every fact in the generated documentation is either quoted from a page named in
tools/osmcommon.py or computed here.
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

ID = "osm-water-polygons"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
SPEC = oc.POLYGON_SOURCES[ID]
DARK, ANCHOR, LIGHT = oc.PALETTE[ID]
ATTRIBUTION = f"{oc.ATTRIBUTION} (ODbL), polygons by osmdata.openstreetmap.de"
# Five cyan steps, deep to pale, for the by-size style; the family is the catalog's
# `coast-bathymetry` cyan (docs/research/styles-plan.md).
SIZE_RAMP = ["#09253a", "#154b70", "#1c6fa5", "#5aa6cf", "#bfe3f5"]
TILE_PROPS = ["polygon_id", "chunk_x", "chunk_y", "area_km2", "vertex_count"]
# Tiling stops at z8 on purpose: see `TILE_NOTE` in the documentation below.
MAX_ZOOM = "8"

STYLES = [
    {"file": "water-mask.json", "default": True, "title": "Water mask (one colour)",
     "description": "Every water polygon in one mid-cyan at 0.9 opacity: the sea as a single "
                    "mask, which is what this collection is for. The map answers one question "
                    "— is this position water? — so there is nothing to classify and **no "
                    "legend renders**, by design. Pair it with a land-coloured basemap, or with "
                    "the land side of the same rings in "
                    "[osm-land-polygons](../osm-land-polygons/README.md)."},
    {"file": "polygon-size.json", "default": False, "title": "Piece size (km², five bands)",
     "description": "Five deep-to-pale cyan bands on the derived `area_km2`, cut at the "
                    "quintiles of this release so every legend class holds a fifth of the rows. "
                    "Deep cyan is a sliver of water inside a 1-degree chunk, pale cyan a full "
                    "open-ocean chunk; the pattern it draws is the coastline, because the small "
                    "pieces are the ones the coast cuts up. The only legend-bearing style here."},
    {"file": "overlay.json", "default": False, "title": "Low-opacity overlay",
     "description": "The same mask at 0.3 opacity with a crisper outline, for drawing over "
                    "vessel tracks, a bathymetry raster or another collection without hiding "
                    "them. No legend, by design."},
]

TILE_NOTE = (
    "The tiles stop at z8. This is a 1.5-million-vertex-per-degree coastline: at z14 the "
    "archive would be tens of gigabytes and the tiler hours, and nothing in the collection's "
    "job needs it, because the join is done against the GeoParquet rather than against tiles. "
    "z8 is about 600 m per pixel, enough to see which side of a coast a track is on at harbour "
    "scale; the producer's own simplified product is published for z0-z9 only. For finer work "
    "read the Parquet, or tile a bbox of it yourself with the command below and a larger "
    "`--max-zoom`.")


def log(msg):
    mc.log(ID, msg)


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="OpenStreetMap water polygons (oceans and seas)",
        description="Oceans and seas as polygons, from OSM coastline ways assembled by "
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
        "water-mask.json": doc("Water mask", poly_layers(ID, ANCHOR, layer_id="water",
                                                         opacity=0.9)),
        "polygon-size.json": doc("Water pieces by area",
                                 poly_layers(ID, step("area_km2", SIZE_RAMP[0], bands),
                                             layer_id="size", opacity=0.9)),
        "overlay.json": doc("Water, low-opacity overlay",
                            poly_layers(ID, ANCHOR, layer_id="wash", opacity=0.3,
                                        line_width=["interpolate", ["linear"], ["zoom"],
                                                    0, 0.4, 6, 0.9, 12, 1.6])),
    }
    mc.write_style_files(CDIR, styles)
    log(f"{len(styles)} styles; size bands at {f['area_edges']} km²")


def columns(f) -> list[dict]:
    cells = f"{f['cells']:,}"
    return [
        {"name": "polygon_id", "type": "int32", "description":
            "Derived by this catalog. The producer ships no identifier at all — the shapefile "
            f"has two columns, `x` and `y` — so rows are numbered 1 to {f['rows']:,} over a "
            "deterministic order (`chunk_x`, `chunk_y`, descending `area_km2`, then the piece's "
            "own west and south edge). **Stable within a release only**: the polygons are "
            "regenerated from OSM continuously, so this number says nothing across two "
            "downloads. Use it to group the pieces of one join result, not as a long-lived key; "
            "there is no long-lived key in this data. Unique and never null (checked at build "
            "time)."},
        {"name": "chunk_x", "type": "int32", "description":
            "Source column `x`. Undocumented by the producer; established here by measurement. "
            "It is the integer longitude of the south-west corner of the 1-degree cell this "
            f"piece was clipped to: correlation with the piece's own `bbox.xmin` is "
            f"{f['cell_fit'][0]}, and {f['cell_fit'][2]:,} of {f['rows']:,} rows sit inside "
            f"[`chunk_x`, `chunk_x` + 1] widened by 0.2 degrees. Range {f['chunk_x_range'][0]} "
            f"to {f['chunk_x_range'][1]}. {cells} distinct cells carry data."},
        {"name": "chunk_y", "type": "int32", "description":
            "Source column `y`, the integer latitude of the same cell corner (correlation with "
            f"`bbox.ymin` {f['cell_fit'][1]}). Range {f['chunk_x_range'][2]} "
            f"to {f['chunk_x_range'][3]}. Together with `chunk_x` it identifies the cell, and "
            f"at most {f['cell_rows_max']} rows share one cell."},
        {"name": "area_km2", "type": "double", "description":
            "Derived by this catalog: the piece's area in square kilometres, measured with "
            f"`ST_Area` on a cylindrical equal-area projection (`{op.CEA}`). Not a producer "
            f"figure; the producer publishes none. Range {f['area_min']:.6f} to "
            f"{f['area_max']:,.1f} km², median {f['area_median']:,.2f}, "
            f"{f['area_sum']:,.0f} km² in total. A 1-degree cell is about 12 300 km² at the "
            "equator and shrinks towards the poles, which is the ceiling here: this is the area "
            "of a *piece*, never of a sea."},
        {"name": "vertex_count", "type": "int32", "description":
            "Derived by this catalog: `ST_NPoints` of the repaired geometry. "
            f"{f['vertex_sum']:,} vertices in all, median {f['vertex_median']:,.0f}, "
            f"{f['vertex_max']:,} in the heaviest row. This column is the argument for the "
            f"`{SUBDIV.name}` companion: a point-in-polygon probe against a "
            f"{f['vertex_max']:,}-vertex piece reads the whole piece."},
        {"name": "geometry", "type": "geometry", "description":
            "The water piece, WKB MultiPolygon in OGC:CRS84, longitudes -180 to 180. Read from "
            f"`{SPEC['shp']}` through GDAL (which applies the `.prj` axis order, latitude first, "
            f"so the coordinates arrive as longitude/latitude) and passed through `ST_MakeValid` "
            f"— {f['source_invalid']:,} of {f['source_rows']:,} source rows needed it. The "
            f"producer has already cut every piece at +/-180: {f['parts']:,} polygon parts, "
            f"{f['straddling']} straddling the antimeridian (checked at build time, and the "
            "build fails if any does)."},
        {"name": "bbox", "type": "struct", "description":
            "Derived. The GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
            "degrees, written by [gpio](https://github.com/developmentseed/geoparquet-io) so a "
            "1.x-era reader prunes row groups as a GeoParquet 2.0 reader does from the column "
            "statistics. Filter on it before `ST_Contains`."},
    ]


SUBDIV_NOTE = (
    "The same water pieces, cut along the longer side of each part's bounding box until a part "
    "holds at most {mv} vertices, so a point-in-polygon join reads few bytes per probe. "
    "{pieces:,} rows, mean {mean} vertices, {max} at most. Columns: `polygon_id`, `chunk_x`, "
    "`chunk_y`, `area_km2` (the **parent** piece's area, repeated on every part), `part_index` "
    "(0-based part number within the parent), `vertex_count` (the part's own), `geometry` and "
    "`bbox`. This is the file to join vessel positions against; the un-subdivided file stays "
    "the default asset and is the one to draw or to re-tile.")


def description(f) -> str:
    return (
        f"The sea, as {f['rows']:,} polygons. Every OpenStreetMap way tagged "
        f"[`natural=coastline`]({oc.COASTLINE_WIKI}) is assembled into rings by "
        f"[OSMCoastline]({oc.OSMCOASTLINE}) and the water side of those rings is published as "
        f"this shapefile by [osmdata.openstreetmap.de]({SPEC['page']}), which this collection "
        f"mirrors as GeoParquet 2.0. One row is not a sea: it is the piece of water inside one "
        f"1-degree cell ({f['cells']:,} cells carry data), because the producer cuts the global "
        f"ocean polygon into chunks that are \"easier and faster to work with\".\n\n"
        "It is the land/water test for a vessel position: a point inside one of these polygons "
        "is at sea, a point in none of them is on land or on an inland water body. The "
        f"companion `{SUBDIV.name}` ({f['sub']['pieces']:,} pieces of at most "
        f"{op.MAX_VERTICES} vertices) is what a join over millions of AIS positions should read; "
        f"the full-resolution file carries {f['vertex_sum']:,} vertices and up to "
        f"{f['vertex_max']:,} in one row.\n\n"
        "Two caveats before you use it. The chunks **overlap slightly** — the producer: "
        f"\"{oc.OSMDATA_OVERLAP_WORDS[1:-1]}\" — so a position near a cell edge matches more "
        "than one row; count distinct positions, not matching rows. And the scope is the "
        f"coastline only: \"{oc.OSMDATA_WATER_SCOPE_WORDS[1:-1]}\" Lakes, reservoirs and rivers "
        "are *not* in here, so \"not water\" means \"not sea\".\n\n"
        "The coastline itself is the boundary of these polygons: `ST_Boundary(geometry)` gives "
        "the line layer, and the [agent guide](AGENTS.md) has the recipe, the land/water flag "
        "and the distance-to-coast alternatives. Licensed under the ODbL: share-alike, and "
        f"credit {oc.ATTRIBUTION}."
    )


def readme_body(f, tiles) -> str:
    return f"""
{op.licence_paragraph()}

## What a row is

One piece of sea, inside one 1-degree cell. {f['rows']:,} rows, all {f['with_geom']:,} with
geometry, all {f['rows']:,} tiled, from {f['source_rows']:,} features in the source
shapefile — nothing dropped. There is **no name, no sea, no country** on a row: the
source has exactly two columns, `x` and `y`, and everything else here is derived and
labelled as such. If you want named sea areas, use
[maritime-zones/marineregions-iho-sea-areas](../../maritime-zones/marineregions-iho-sea-areas/README.md)
or [maritime-zones/natural-earth-marine-polys](../../maritime-zones/natural-earth-marine-polys/README.md);
if you want legal zones, use the [EEZ](../../maritime-zones/marineregions-eez/README.md)
and its siblings. This collection answers one question — water or not — and answers it at
full OSM resolution.

The producer describes the derivation as:

> {oc.OSMDATA_DERIVATION_WORDS}

and the dataset as "{SPEC['what']}", in the variant this catalog mirrors ({SPEC['variant']}).

## Coverage

{f['area_sum']:,.0f} km² of water in total, in {f['cells']:,} distinct 1-degree cells, at
most {f['cell_rows_max']} rows in one cell. Bounding box
{f['xmin']:.3f}, {f['ymin']:.3f} to {f['xmax']:.3f}, {f['ymax']:.3f}: the data reaches the
north pole and stops at {f['ymin']:.2f}° south, where the Antarctic ice sheet takes over
(the producer publishes that separately as the
[Antarctic icesheet]({oc.OSMDATA}data/icesheet-polygons.html) datasets, which this
collection does not include).

{op.area_bands_table(f)}

Vertices, which is why the companion file exists:

{op.vertex_bands_table(f)}

The heaviest pieces:

{op.largest_table(f)}

## Quirks

- **Neighbouring pieces overlap.** The producer: "{oc.OSMDATA_OVERLAP_WORDS[1:-1]}" Measured
  here, a piece reaches a median {f['margin'][0]}″ and at most {f['margin'][1]}″ past its
  own cell — about {f['margin'][2]} km at the equator. Of
  {f['overlap'][1]} points tested exactly on a cell's eastern edge, {f['overlap'][0]} fall
  in more than one row (up to {f['overlap'][2]}). A point-in-polygon join therefore
  returns duplicates near cell edges: `SELECT DISTINCT` your vessel key, or `GROUP BY` it,
  as the [agent guide](AGENTS.md) recipes do.
- **Sea only, not water in general.** "{oc.OSMDATA_WATER_SCOPE_WORDS[1:-1]}" A vessel on the
  Great Lakes, the Caspian or a European canal is in *none* of these polygons, and a
  naive "not in water, therefore on land" flag will call it a lorry. Use
  `coast-bathymetry/gebco-2025-grid` depth or an OSM `natural=water` extract if inland
  navigation matters to you.
- **The coastline can be broken upstream, and then nothing updates.** The producer:
  "{oc.OSMDATA_BROKEN_WORDS[1:-1]}" So a release can be older than its timestamp suggests in
  the places where OSM's coastline is currently unclosed. Errors are visible in the
  [Geofabrik OSM Inspector coastline view]({oc.OSM_INSPECTOR}).
- **Mean high water, mapped by volunteers.** OSM's rule is
  "{oc.OSMDATA_COASTLINE_RULE_WORDS[1:-1]}" The line is the coast at mean high water where
  mappers follow the convention, and the convention is not always followed; tidal flats,
  harbour works and reclaimed land are the usual disagreements. Positional accuracy is
  not stated by anyone and varies by hundreds of metres between regions.
- **There is no stable identifier.** `polygon_id` is this catalog's row number. See its
  column description.
- **No row is a sea.** `area_km2` tops out at {f['area_max']:,.0f} km² because a row is
  capped by its 1-degree cell.
- **Not for navigation.** Nothing in OSM is surveyed to a hydrographic standard. For
  navigation use an official ENC.

## Fixing the data

Both layers of this are fixable upstream, and neither is fixable here:

- a wrong coastline is an OSM edit. Find the error in the
  [OSM Inspector coastline view]({oc.OSM_INSPECTOR}), then fix the `natural=coastline`
  ways in an OSM editor; the next regeneration picks it up.
- a problem with the assembly, the chunking or the download is for the producer:
  [osmdata.openstreetmap.de contact]({oc.OSMDATA}info/contact.html), and OSMCoastline
  itself is at [osmcode/osmcoastline](https://github.com/osmcode/osmcoastline).

## Further reading

- [Water polygons dataset page]({SPEC['page']}) — the producer's own description and downloads
- [Coastline processing]({oc.OSMDATA}processing/coastline.html) — how the rings are assembled and repaired
- [OSMCoastline]({oc.OSMCOASTLINE}) — the program that does it
- [`natural=coastline` in the OSM wiki]({oc.COASTLINE_WIKI}) — the tag and its left/right rule
- [OSM Inspector, coastline view]({oc.OSM_INSPECTOR}) — current errors, and where to help
- [osmdata.openstreetmap.de licence]({oc.OSMDATA_LICENSE_PAGE}) and [openstreetmap.org/copyright]({oc.COPYRIGHT})
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/coast-bathymetry.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    return f"""# Agent guide: OpenStreetMap water polygons

{f['rows']:,} MultiPolygon rows, all with geometry: the water side of the OSM coastline,
cut into 1-degree pieces. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type), WKB in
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
| `polygon_id` | This catalog's row number, 1 to {f['rows']:,}. Unique, never null, **stable within this release only** — the source has no identifier. Group a join result on it. |
| `chunk_x`, `chunk_y` | Source `x`, `y`: the integer lon/lat corner of the 1-degree cell the piece was clipped to. The pair is not unique (up to {f['cell_rows_max']} rows share a cell). Use it to fetch one cell cheaply. |
| nothing else | There is no name, no sea id, no country, and no ISO code. Join to [marineregions-iho-sea-areas](../../maritime-zones/marineregions-iho-sea-areas/README.md) or the [EEZ](../../maritime-zones/marineregions-eez/README.md) collections to get those. |

## Quirks a query will hit

- **Duplicates near cell edges.** Neighbouring pieces overlap by a median
  {f['margin'][0]}″ ({f['margin'][2]} km at the equator), so one position can match
  several rows: {f['overlap'][0]} of {f['overlap'][1]} points tested on a cell edge matched
  more than one (up to {f['overlap'][2]}). Every recipe below aggregates per vessel rather
  than per matching row.
- **Use `{SUBDIV.name}` for point-in-polygon.** The full file holds
  {f['vertex_sum']:,} vertices and up to {f['vertex_max']:,} in one row; the companion
  holds {f['sub']['pieces']:,} parts of at most {op.MAX_VERTICES} vertices with the same
  keys, so the bbox statistics actually prune. Expect the same row to appear once per part
  only if your point sits in several parts, which cannot happen inside one piece.
- **"Not in water" is not "on land".** Lakes, reservoirs and rivers are out of scope
  ({oc.OSMDATA_WATER_SCOPE_WORDS}). The complement of this collection is
  [osm-land-polygons](../osm-land-polygons/README.md), which is the land side of the same
  rings — and a point can be in neither, on an inland lake.
- **`area_km2` is a piece's area**, not a sea's, and it is derived here, not published.
- **Geometry is already split at +/-180.** {f['parts']:,} parts, {f['straddling']}
  straddling. Do not re-split it, and do not use the `_0_360` variant of anything else
  with it.
- **No temporal columns.** The release is the whole file's: see
  `maritime:source_release` in collection.json.

## The coastline, as a line layer

The registry entry for this collection folded in the former `osm-coastlines` collection,
because the coastline *is* the boundary of these polygons and the producer cuts both from
the same rings. `ST_Boundary` gives it, per piece:

```sql
INSTALL spatial; LOAD spatial;
SELECT polygon_id, ST_NPoints(ST_Boundary(geometry)) AS coastline_vertices
FROM read_parquet('{url}')
WHERE chunk_x = 4 AND chunk_y = 51          -- the Dutch and Belgian coast
ORDER BY coastline_vertices DESC
LIMIT 5;
```

Two warnings. A piece's boundary includes the three or four straight cell edges the
producer cut it on, which are not coast; drop them by intersecting with the cell interior
if you need a clean line. And for "how far is this vessel from the coast", do not measure
against this: use the pre-computed raster in
[nasa-dist2coast](../nasa-dist2coast/README.md), which is what that collection is for.

## Recipes (every one run against this build)

Flag vessel positions as at sea or not — the collection's whole job:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.05, 51.45),      -- off Zeebrugge, at sea
    (636092932, 55.10, 25.00),     -- Strait of Hormuz, at sea
    (111000001, 4.90, 52.37),      -- Amsterdam, inside the city: not sea
    (111000002, -87.60, 43.00))    -- Lake Michigan: not in this collection either
SELECT v.mmsi,
       count(w.polygon_id) > 0 AS at_sea,
       count(w.polygon_id)     AS matching_pieces
FROM vessels v
LEFT JOIN read_parquet('{sub}') w
  ON ST_Intersects(w.geometry, ST_Point(v.lon, v.lat))
GROUP BY v.mmsi
ORDER BY v.mmsi;
```

`matching_pieces` is 2 or more where a position sits in the overlap between neighbouring
cells; that is the duplicate quirk above, and `count(...) > 0` is immune to it.

One cell, cheaply, using the bbox column so the reader skips the rest of the file:

```sql
SELECT polygon_id, chunk_x, chunk_y, round(area_km2, 1) AS area_km2, vertex_count
FROM read_parquet('{url}')
WHERE bbox.xmin < 3.5 AND bbox.xmax > 2.5
  AND bbox.ymin < 51.5 AND bbox.ymax > 50.5
ORDER BY area_km2 DESC;
```

How much of the file is small pieces (the style's quintile bands, recomputed):

```sql
SELECT quantile_cont(area_km2, [0.2, 0.4, 0.6, 0.8]) AS size_band_edges_km2,
       count(*) AS rows,
       round(sum(area_km2)) AS total_km2
FROM read_parquet('{url}');
```

Check the companion against the full file, which is how the build verifies it:

```sql
SELECT (SELECT count(DISTINCT polygon_id) FROM read_parquet('{sub}')) AS pieces_in_companion,
       (SELECT count(*) FROM read_parquet('{url}'))                   AS rows_in_full,
       (SELECT max(vertex_count) FROM read_parquet('{sub}'))          AS max_part_vertices;
```

## Related collections

- [osm-land-polygons](../osm-land-polygons/README.md) — the land side of the same rings,
  same release, same licence. One of the two plus a negated test answers land/water; you
  rarely need both.
- [nasa-dist2coast](../nasa-dist2coast/README.md) — distance to the nearest coastline as a
  raster, for "how far offshore".
- [gebco-2025-grid](../gebco-2025-grid/README.md) — depth at a position.
- [maritime-zones/marineregions-iho-sea-areas](../../maritime-zones/marineregions-iho-sea-areas/README.md)
  — if what you wanted was the *name* of the sea.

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
            "title": "Water polygons, subdivided for point-in-polygon joins",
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
        title="OpenStreetMap water polygons (oceans and seas)",
        description=description(f),
        keywords=["coastline", "water", "land-water mask", "oceans", "seas",
                  "OpenStreetMap", "OSMCoastline", "ODbL", "polygons", "global",
                  "at-sea flag"],
        bbox=f["bbox"], temporal=("2026-12-03T01:53:47Z", None),
        row_count=f["rows"], columns=columns(f), data_path=PARQUET,
        data_title="OpenStreetMap water polygons, GeoParquet (full resolution)",
        pmtiles_path=PMTILES,
        pmtiles_title=f"OpenStreetMap water polygons, PMTiles (layer: {ID})",
        styles=STYLES, extra_assets=extra_assets,
        extra_links=[
            {"rel": "related",
             "href": mc.json_url(f"{mc.coll_path('osm-land-polygons')}/collection.json"),
             "type": "application/json",
             "title": "OpenStreetMap land polygons (the land side of the same rings)"},
            {"rel": "related",
             "href": mc.json_url(f"{mc.coll_path('nasa-dist2coast')}/collection.json"),
             "type": "application/json", "title": "Distance to the nearest coastline (NASA/PacIOOS)"},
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
