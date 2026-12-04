#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-high-seas` collection end to end.

    python3 tools/collections/build_marineregions-high-seas.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:high_seas` (High Seas, version 2,
2024) into sources/marine-regions/high_seas.json and writes the GeoParquet, its
subdivided companion and PMTiles into staging/publish/, plus the collection metadata,
README, agent guide and styles into catalog/.

**The staged files are not published** (HELD_ASSETS in tools/mrcommon.py;
docs/HANDOFF.md open decision 1).

This layer is one row: a single global MultiPolygon that is the complement of every EEZ.
That shape governs everything about the collection — three honest styles instead of five,
no categorical legend, and a subdivided companion that matters more here than anywhere
else in the family, because a naive point-in-polygon probe reads a half-million-vertex
geometry.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402
import mrcommon as mr  # noqa: E402
from marcommon import style_doc, write_style_files  # noqa: E402

ID = "marineregions-high-seas"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = mr.PALETTE[ID]
ATTRIBUTION = mr.ATTRIBUTION
RELATED = ["marineregions-eez", "marineregions-territorial-sea-12nm",
           "marineregions-contiguous-zone-24nm", "marineregions-internal-waters",
           "marineregions-archipelagic-waters", "marineregions-eez-boundaries"]

COLUMNS = [
    ("mrgid", "int32",
     "Source column `MRGID`, the Marine Regions Geographic Identifier of the polygon: "
     f"“Unique, persistent and resolvable identifier used in the Marine Regions gazetteer” "
     f"([attribute table]({mr.DICT_ATTR})). One value in this file, {{mrgid}}, which resolves at "
     f"`{mr.GAZETTEER}{{mrgid}}`. The join key, and with a single row also the whole table of keys."),
    ("name", "string",
     "Source column `NAME`. The only value in this file is {name}. VLIZ's polygon layers use "
     "`GEONAME` for this; the high-seas layer uses `NAME`, and the name is kept as the producer "
     "spells it."),
    ("zone_kind", "string",
     "Derived, constant `high_seas`. The vocabulary `derived/maritime-zones-lookup` uses, so this "
     f"row can be unioned with its five sibling collections. Precedence: {mr.PRECEDENCE}; a "
     "position matching any other zone is not high seas, whatever this polygon says at its edge."),
    ("source", "string",
     "Source column `SOURCE`: the URL VLIZ gives for the method used to build the polygon. The "
     "only value in this file is {source}."),
    ("area_km2", "int64",
     "Source column `AREA_KM2`, the area VLIZ publishes, in square kilometres: {area}. Not "
     f"described in VLIZ's [attribute table]({mr.DICT_ATTR}), and VLIZ does not state the "
     "projection used. For scale, this is about {area_pct}% of the Earth's ocean surface by the "
     "commonly cited figure of 361 million km²."),
    ("part_count", "int32",
     "Derived by this catalog: `ST_NumGeometries` of the repaired geometry, {parts}. The high seas "
     "are not contiguous: the polygon is one Pacific-Atlantic-Indian body, an Arctic body, and a "
     "set of enclaves (the doughnut holes left where EEZs do not meet, such as the Banana Hole "
     "and the Peanut Hole), all carried in one row."),
    ("vertex_count", "int32",
     "Derived by this catalog: `ST_NPoints` of the repaired geometry, {vertices}, in a single row. "
     f"This is why the `{ID}-subdivided` companion exists: a point-in-polygon probe against this "
     "row reads every vertex, and against the companion it reads one 256-vertex piece."),
    ("geometry", "geometry",
     "The high-seas polygon, WKB MultiPolygon in OGC:CRS84, as VLIZ served it in EPSG:4326 from "
     f"the WFS layer `{mr.layer(ID)['typename']}`. The source row is not valid "
     "(`ST_IsValid` is false: ring self-touches at the seams between {parts} parts); it is "
     "repaired with `ST_MakeValid` and reduced to its polygonal parts, which leaves "
     "{vertices} of {source_vertices} vertices and the same planar area. Longitudes are in "
     "-180..180, and no part straddles the antimeridian (the build counted {straddling}); "
     "{circumpolar} parts do span the full longitude range, because they encircle a pole."),
    ("bbox", "struct",
     "Derived. The GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax). With one "
     "global row it covers the world and prunes nothing: use the subdivided companion, whose "
     "pieces have useful bounding boxes."),
]

# Three styles, not five, and the reason is in every description: one row means no
# `match` or `step` can separate anything, so no legend can exist
# (docs/research/styles-plan.md, "Legend mechanics").
STYLES = [
    {"file": "monochrome.json", "default": True, "title": "The high seas",
     "description": "The one feature in deep indigo at moderate opacity, with a thin outline. "
                    "This collection holds a single global polygon, so no `match` or `step` style "
                    "is possible and the data browser can derive no legend: there is exactly one "
                    "class. Read it as “where no state's EEZ reaches”."},
    {"file": "wash.json", "default": False, "title": "Low-opacity wash",
     "description": "The same feature at low opacity and with no outline, for laying under vessel "
                    "tracks, traffic density or another collection without hiding them. The "
                    "enclaves surrounded by EEZ (the Banana Hole, the Peanut Hole, the Donut Hole "
                    "in the Bering Sea) are easiest to pick out in this style. No legend, as "
                    "above."},
    {"file": "edge.json", "default": False, "title": "Edge of national jurisdiction",
     "description": "Almost no fill and a bright, heavy outline, which turns the collection into a "
                    "map of the outer limit of every EEZ in the world seen from the other side. "
                    "Pair it with the EEZ collection's own styles. No legend, as above."},
]

TILE_PROPS = ["mrgid", "name", "zone_kind", "area_km2", "part_count", "vertex_count"]


def build_parquet() -> dict:
    c = mr.con()
    src = mr.fetch(ID, force=ARGS.refresh)
    OUT.mkdir(parents=True, exist_ok=True)
    sql = f"""
        SELECT mrgid::INTEGER AS mrgid,
               name,
               'high_seas' AS zone_kind,
               source,
               area_km2::BIGINT AS area_km2,
               ST_NumGeometries(g)::INTEGER AS part_count,
               ST_NPoints(g)::INTEGER AS vertex_count,
               ST_AsWKB(g) AS geometry
        FROM (SELECT *, {mr.clean()} AS g FROM ST_Read('{src.as_posix()}'))"""
    mr.write_geoparquet(c, sql, PARQUET, cid=ID, tmp=TMP)
    dl = mr.dateline_check(c, PARQUET)
    mc.log(ID, f"antimeridian: {dl['parts']:,} parts, {dl['straddling']} straddling, "
               f"{dl['circumpolar']} circumpolar (circumpolar parts legitimately span -180..180)")
    sub = mr.subdivide(c, PARQUET, SUBDIV, cid=ID, tmp=TMP,
                       key_cols=["mrgid", "name", "zone_kind", "area_km2"])
    eunat.check_columns(PARQUET, [n for n, _, _ in COLUMNS if n not in ("geometry", "bbox")])
    return {"dateline": dl, "sub": sub, "geojson": src}


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID, name="High Seas, Marine Regions v2",
                    description="The high seas: the single global polygon of water outside every "
                                "EEZ, version 2 of the VLIZ Maritime Boundaries Geodatabase",
                    attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="8",
                    extra=["--min-zoom", "0"], memory="3000MB")
    mc.log(ID, f"pmtiles {PMTILES.stat().st_size:,} bytes {mr.tile_note(t)}")
    return t


def write_styles() -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    P = eunat.poly_layers
    s = {
        "monochrome.json": doc("The high seas", P(ID, ANCHOR, layer_id="high-seas", opacity=0.55)),
        "wash.json": doc("The high seas, low-opacity wash",
                         [{"id": "wash", "type": "fill", "source": ID, "source-layer": ID,
                           "paint": {"fill-color": LIGHT, "fill-opacity": 0.22}}]),
        "edge.json": doc("Edge of national jurisdiction", [
            {"id": "faint", "type": "fill", "source": ID, "source-layer": ID,
             "paint": {"fill-color": DARK, "fill-opacity": 0.08}},
            {"id": "edge", "type": "line", "source": ID, "source-layer": ID,
             "paint": {"line-color": "#a79be0",
                       "line-width": ["interpolate", ["linear"], ["zoom"], 0, 0.8, 4, 1.6,
                                      8, 2.6, 12, 3.4]}}]),
    }
    write_style_files(CDIR, s)
    mc.log(ID, f"{len(s)} styles (three: one row cannot carry a categorical legend)")


def facts(built) -> dict:
    c = mr.con()
    p = PARQUET.as_posix()
    row = c.execute(f"""SELECT mrgid, name, source, area_km2, part_count, vertex_count,
                               bbox.xmin, bbox.ymin, bbox.xmax, bbox.ymax
                        FROM read_parquet('{p}')""").fetchone()
    f = {"mrgid": row[0], "name": row[1], "source": row[2], "area": row[3], "parts": row[4],
         "vertices": row[5], "bbox": list(row[6:10]), "rows": 1, "with_geom": 1}
    f["sub"] = built["sub"]
    f["straddling"] = built["dateline"]["straddling"]
    f["circumpolar"] = built["dateline"]["circumpolar"]
    f["hits"] = mr.hits(mr.layer(ID)["typename"])
    f["source_vertices"], f["source_valid"] = c.execute(
        f"""SELECT ST_NPoints(geom), ST_IsValid(geom)
            FROM ST_Read('{built["geojson"].as_posix()}')""").fetchone()
    f["area_pct"] = round(100 * f["area"] / 361_000_000, 1)
    f["biggest_parts"] = c.execute(f"""
        SELECT round(ST_XMin(g), 1), round(ST_XMax(g), 1), round(ST_YMin(g), 1),
               round(ST_YMax(g), 1), ST_NPoints(g)
        FROM (SELECT UNNEST(ST_Dump(geometry)).geom AS g FROM read_parquet('{p}'))
        ORDER BY ST_Area(g) DESC LIMIT 6""").fetchall()
    f["measured"] = c.execute(f"""
        SELECT round(ST_Area(ST_Transform(geometry, 'OGC:CRS84',
               '+proj=cea +lat_ts=30 +datum=WGS84 +units=m')) / 1e6)
        FROM read_parquet('{p}')""").fetchone()[0]
    return f


def description(f) -> str:
    return (
        f"{mr.held_sentence()}\n\n"
        "The high seas: the water that belongs to no state, as a single global polygon. Version 2 "
        f"of the [Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries Geodatabase, published by "
        "the [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). VLIZ defines it "
        f"as {mr.layer(ID)['definition']} UNCLOS puts it as "
        "“all parts of the sea that are not included in the exclusive economic zone, in the "
        "territorial sea or in the internal waters of a State, or in the archipelagic waters of "
        "an archipelagic State”.\n\n"
        f"This is one row: `MRGID` {f['mrgid']}, `name` “{f['name']}”, "
        f"{f['area']:,} km², about {f['area_pct']}% of the ocean, held as a MultiPolygon of "
        f"{f['parts']:,} parts and {f['vertices']:,} vertices. The parts are the great "
        "Pacific-Atlantic-Indian body, an Arctic body, and the enclaves that remain where "
        "neighbouring EEZs fail to meet: the Banana Hole in the Norwegian Sea, the Peanut Hole in "
        "the Sea of Okhotsk, the Donut Hole in the Bering Sea and a dozen smaller ones. These "
        "enclaves are small and easy to miss at world-map scale, but they are where this "
        "collection matters most for a join.\n\n"
        "For a vessel position this is the complement of the five national-zone collections, so "
        "the cheapest correct test is “did the point match nothing else?” rather than a join "
        f"against this polygon. VLIZ's EEZ polygons include the inner zones "
        f"({mr.EEZ_DEVIATION}), so the EEZ layer alone is enough to decide. Because the row is a "
        f"single half-million-vertex geometry, a `-subdivided` companion of "
        f"{f['sub']['pieces']:,} pieces is built beside it, and it is the file to join against. "
        f"Join keys, caveats and tested DuckDB recipes are in the [agent guide](AGENTS.md). "
        f"{mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    parts = "\n".join(f"| {a} to {b} | {c} to {d} | {e:,} |" for a, b, c, d, e in f["biggest_parts"])
    return f"""
{mr.held_block(ID)}

## What a row is

This layer holds one row: the whole high seas, as one MultiPolygon. The WFS reported
`numberMatched` = {f['hits']:,} for layer `{mr.layer(ID)['typename']}` at build time, and
one feature was read, so nothing was dropped: this layer genuinely holds a single
feature, unlike its five siblings.

| Column | Value |
|---|---|
| `mrgid` | [{f['mrgid']}]({mr.GAZETTEER}{f['mrgid']}) |
| `name` | {f['name']} |
| `source` | [{f['source']}]({f['source']}) |
| `area_km2` | {f['area']:,} |
| `part_count` | {f['parts']:,} |
| `vertex_count` | {f['vertices']:,} |

[VLIZ](https://www.marineregions.org/)'s definition:

> {mr.layer(ID)['definition']}

and the layer abstract:

> {mr.layer(ID)['abstract']}

The [methodology page]({mr.METHODOLOGY}) adds one thing the sources page does not: the
High Seas and Extended Continental Shelves layers "are based on version 11 of the
Maritime Boundaries dataset", while the EEZ, territorial sea, contiguous zone, internal
waters and archipelagic waters in this catalog are version 12. So this polygon is the
complement of a slightly older set of EEZs than the ones in
[marineregions-eez](../marineregions-eez/README.md), and a position within a few hundred
metres of an EEZ outer limit can in principle match both or neither.

## The parts, and the enclaves

The high seas are not contiguous. {f['parts']:,} parts, the largest six by area:

| Longitude | Latitude | Vertices |
|---|---|---:|
{parts}

The first two span the full longitude range because they encircle a pole (the main body
reaches the Antarctic coast, and the Arctic body reaches the North Pole), not because
they straddle the antimeridian. The build checked every part and found
{f['straddling']} straddling it: where the high seas meet ±180° the polygon is already
cut there, because this catalog reads VLIZ's standard -180..180 variant and never the
`_0_360` one.

The small parts are the high-seas enclaves: water outside every EEZ but surrounded
by it. They are where flag-state-only jurisdiction applies in the middle of otherwise
national seas, and they are the reason this collection is worth joining to at all.

{mr.zone_siblings_md(ID)}

## Coverage and accuracy

`AREA_KM2` is {f['area']:,} km², about {f['area_pct']}% of the ocean by the commonly cited
361 million km² figure. Measured here on a cylindrical equal-area projection, the same
geometry comes to {f['measured']:,} km².

The source row is not valid geometry (`ST_IsValid` is false: ring self-touches where
parts meet). `ST_MakeValid` repaired it, the result was reduced to its polygonal parts,
and {f['vertices']:,} of the source's {f['source_vertices']:,} vertices survive with the
planar area unchanged.

## Quirks

- Every style is monochrome and no legend can be derived, since this collection holds
  one row; see [Map styles](#map-styles) below, and the three descriptions, which say so.
- This polygon is built from version 11 EEZs, as noted above; the siblings here are
  version 12.
- Join against the subdivided companion, not this file: the one
  {f['vertices']:,}-vertex geometry defeats bbox pruning entirely, while the companion has
  {f['sub']['pieces']:,} pieces of at most {f['sub']['max_vertices_requested']} vertices.
- Better still, an anti-join against [marineregions-eez](../marineregions-eez/README.md)
  is cheaper than joining this file directly, since "High seas" is the complement of the
  EEZ layer. Its answer also agrees with that collection exactly, because it uses the
  same v12 polygons this one does not. The [agent guide](AGENTS.md) gives both forms.
- The polygon includes the Southern Ocean to the Antarctic coast, where no EEZ is
  claimed under the Antarctic Treaty System, and the central Arctic Ocean.
- **Not for navigation or for law.** VLIZ: {mr.TERMS_WORDS}

{mr.fix_upstream()}

## Further reading

{mr.further_reading(ID)}
- [UNCLOS Part VII, High Seas](https://www.un.org/depts/los/convention_agreements/texts/unclos/part7.htm)
- [The BBNJ Agreement](https://www.un.org/bbnjagreement/en), the 2023 treaty on marine
  biodiversity of areas beyond national jurisdiction, which is the law that applies in
  this polygon
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    eez_url = (f"{mc.PUBLIC_BASE}/{mc.coll_path('marineregions-eez')}/"
               "marineregions-eez-subdivided.parquet")
    files = [(PARQUET.name, PARQUET.stat().st_size, 1),
             (SUBDIV.name, SUBDIV.stat().st_size, f["sub"]["pieces"]),
             (PMTILES.name, PMTILES.stat().st_size, None)]
    return f"""# Agent guide: High seas (Marine Regions v2)

This collection holds one row, a MultiPolygon of {f['parts']:,} parts and
{f['vertices']:,} vertices. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type), WKB
in OGC:CRS84, a `bbox` covering column, zstd. CC BY 4.0: attribute
[VLIZ](https://www.marineregions.org/).
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `mrgid` | {f['mrgid']}, the only value. Resolvable at `{mr.GAZETTEER}{f['mrgid']}`. |
| `zone_kind` | Constant `high_seas`, the vocabulary `derived/maritime-zones-lookup` uses. |

There is nothing else to key on: this collection carries no country, no sovereign and no
ISO code, because the high seas have none.

## Quirks a query will hit

- This collection holds one row of {f['vertices']:,} vertices. `read_parquet` plus
  `ST_Intersects` against this file reads the entire geometry for every probe. Use
  `{SUBDIV.name}` ({f['sub']['pieces']:,} pieces of at most
  {f['sub']['max_vertices_requested']} vertices) or, better, the anti-join below.
- The row's bbox is the world, so a bbox filter prunes nothing here.
- This polygon is the complement of version 11 EEZs, while
  `marineregions-eez` is version 12 ([methodology]({mr.METHODOLOGY})). Near an outer
  limit the two can disagree by a sliver. Prefer the anti-join when the answer must be
  consistent with the EEZ collection.
- The high seas are not contiguous: {f['parts']:,} parts, including enclaves fully
  surrounded by EEZ. Do not assume a single outer ring.
- No categorical column exists, so no `match` or `step` style and no legend. The
  three shipped styles differ only in opacity and stroke, and say so.

## Recipes (every one run against this build)

The cheap, version-consistent test: a position is on the high seas when it matches no
EEZ. This is the recommended form.

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (636092932, -30.00, 20.00),    -- mid-Atlantic
    (205521000, 3.05, 51.45),      -- Belgian EEZ, so not high seas
    (273000000, 149.49, 53.21),    -- the Peanut Hole, an enclave in the Sea of Okhotsk
    (257000000, 2.00, 68.00))      -- the Banana Hole, an enclave in the Norwegian Sea
SELECT v.mmsi, v.lon, v.lat,
       count(z.mrgid) = 0 AS on_high_seas,
       coalesce(string_agg(DISTINCT z.sovereign1, ', '), '(none)') AS eez_of
FROM vessels v
LEFT JOIN read_parquet('{eez_url}') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
GROUP BY 1, 2, 3 ORDER BY 1;
```

The direct join, against the subdivided companion:

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES (636092932, -30.00, 20.00))
SELECT v.mmsi, h.name, h.zone_kind, h.mrgid
FROM vessels v
JOIN read_parquet('{sub_url}') h
  ON ST_Intersects(h.geometry, ST_Point(v.lon, v.lat));
```

The whole collection, which is one row:

```sql
SELECT mrgid, name, zone_kind, area_km2, part_count, vertex_count
FROM read_parquet('{url}');
```

The enclaves, smallest first, are the parts of the high seas worth knowing about:

```sql
SELECT round(ST_XMin(g), 2) AS xmin, round(ST_XMax(g), 2) AS xmax,
       round(ST_YMin(g), 2) AS ymin, round(ST_YMax(g), 2) AS ymax,
       ST_NPoints(g) AS vertices,
       round(ST_Area(ST_Transform(g, 'OGC:CRS84',
             '+proj=cea +lat_ts=30 +datum=WGS84 +units=m')) / 1e6) AS km2
FROM (SELECT UNNEST(ST_Dump(geometry)).geom AS g FROM read_parquet('{url}'))
ORDER BY km2 LIMIT 12;
```

## How this file was built

`tools/collections/build_marineregions-high-seas.py` fetches the WFS layer
`{mr.layer(ID)['typename']}` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`), repairs the invalid source geometry with `ST_MakeValid` and keeps
the polygonal parts, derives `zone_kind`, `part_count` and `vertex_count`, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer (GDAL 3.10 cannot write the Parquet-native geometry type). The
companion is `ST_Subdivide(geometry, {f['sub']['max_vertices_requested']})` dumped to one
row per piece. Tiles:

```
{tiles['command']}
```

Tile stats: {mr.tile_note(tiles)}.
"""


def fill(text: str, f: dict) -> str:
    rep = {"{mrgid}": str(f["mrgid"]), "{name}": f"“{f['name']}”",
           "{source}": f"`{f['source']}`", "{area}": f"{f['area']:,}",
           "{area_pct}": str(f["area_pct"]), "{parts}": f"{f['parts']:,}",
           "{vertices}": f"{f['vertices']:,}",
           "{source_vertices}": f"{f['source_vertices']:,}",
           "{circumpolar}": str(f["circumpolar"]), "{straddling}": str(f["straddling"])}
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the WFS layer")
    ARGS = ap.parse_args()
    built = build_parquet()
    tiles = build_tiles()
    f = facts(built)
    write_styles()
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    for col in cols:
        if "{" in col["description"] and "}" in col["description"]:
            raise SystemExit(f"{ID}: unfilled placeholder in `{col['name']}`")
    mr.finish(
        ID, title="High Seas, Marine Regions v2", description=description(f),
        keywords=["maritime zones", "high seas", "areas beyond national jurisdiction", "ABNJ",
                  "UNCLOS", "law of the sea", "BBNJ", "Marine Regions", "VLIZ", "MRGID",
                  "polygons", "global"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        bbox=f["bbox"], temporal=("2024-10-10T00:00:00Z", "2024-10-10T00:00:00Z"),
        row_count=1, parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "High seas, subdivided for point-in-polygon joins",
                   f"The one global polygon cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, so a spatial join can prune.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "high_seas",
                      "maritime:subdivided_pieces": f["sub"]["pieces"],
                      "maritime:geometry_note": (
                          f"One row: a MultiPolygon of {f['parts']} parts and "
                          f"{f['vertices']} vertices. Built from version 11 EEZs, while the "
                          "sibling zone collections are version 12.")})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
