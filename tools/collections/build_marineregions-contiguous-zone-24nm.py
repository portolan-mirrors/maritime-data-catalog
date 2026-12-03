#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-contiguous-zone-24nm` collection end to end.

    python3 tools/collections/build_marineregions-contiguous-zone-24nm.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:eez_24nm` (Contiguous Zones,
24 NM, version 4, 2023) into sources/marine-regions/eez_24nm.json and writes the
GeoParquet, its subdivided companion and PMTiles into staging/publish/, plus the
collection metadata, README, agent guide and styles into catalog/.

**The staged files are not published** (HELD_ASSETS in tools/mrcommon.py;
docs/HANDOFF.md open decision 1).

The one thing to know about this layer: VLIZ draws the contiguous zone *excluding* the
12 NM territorial sea, so each polygon is a ring, not a disc. A position 6 NM from shore
is not in it.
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
from marcommon import match, step, style_doc, write_style_files  # noqa: E402

ID = "marineregions-contiguous-zone-24nm"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = mr.PALETTE[ID]
ATTRIBUTION = mr.ATTRIBUTION
RELATED = ["marineregions-eez", "marineregions-territorial-sea-12nm",
           "marineregions-internal-waters", "marineregions-archipelagic-waters",
           "marineregions-eez-boundaries"]

# Branch values verified against the built file before the styles were written:
#   pol_type       -> '24NM' on every row (constant)
#   area_km2 bands -> 95 / 104 / 19 / 2 rows; no row reaches 2 million km2
#   vertex bands   -> 88 / 103 / 25 / 4 rows
GROUP_RAMP = ["#1a2049", "#262f66", "#334084", "#4a63b8", "#5e76c6",
              "#7489d2", "#8c9fdd", "#aebce9", "#c7d2f1", "#848ca6"]
CLASS_COLORS = [("sovereign state", "#334084"), ("dependency or territory", "#9aabe0")]
AREA_BANDS = [(10_000, "#2a3470"), (100_000, "#4a63b8"), (500_000, "#aebce9")]
VERTEX_BANDS = [(2_000, "#4a63b8"), (20_000, "#8396d8"), (100_000, "#c7d2f1")]

STYLES = [
    {"file": "sovereign.json", "default": True,
     "title": "Sovereign state (nine largest, rest grouped)",
     "description": "One blue step per sovereign state for the nine with the most contiguous-zone "
                    "area in this file, grey-blue for the rest. The legend comes from the derived "
                    "`sovereign_group` column because `SOVEREIGN1` has too many values to read; "
                    "analyse on `sovereign1`."},
    {"file": "territory-class.json", "default": False,
     "title": "Sovereign state or dependency",
     "description": "Dark blue where the zone belongs to a state in its own right, light blue "
                    "where it belongs to a dependency or overseas territory. Derived by comparing "
                    "VLIZ's `TERRITORY1` with `SOVEREIGN1`: customs and immigration enforcement "
                    "in a dependency's contiguous zone is exercised by the sovereign named in "
                    "`sovereign1`."},
    {"file": "area.json", "default": False, "title": "Ring area (km²)",
     "description": "Four dark-to-light bands on VLIZ's `AREA_KM2`: under 10 000 km², "
                    "10 000-99 999, 100 000-499 999, and 500 000 km² and over. Because the zone "
                    "is drawn as a ring from 12 to 24 NM, the area tracks coastline length, not "
                    "the size of any state's waters."},
    {"file": "outline-complexity.json", "default": False,
     "title": "Outline complexity (vertices per zone)",
     "description": "Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, "
                    "20 000-99 999, and 100 000 or more. A ring has an inner and an outer edge, so "
                    "these polygons carry roughly twice the detail of a solid zone of the same "
                    "width, which is why the subdivided companion exists."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every contiguous zone in one low-opacity blue with a crisp outline, for use "
                    "as a backdrop under vessel tracks. The ring shape is clearest in this style. "
                    "No legend, by design."},
]

TILE_PROPS = ["mrgid", "geoname", "zone_kind", "pol_type", "territory1", "iso_ter1", "iso3",
              "sovereign1", "iso_sov1", "sovereign_iso3", "sovereign_group", "territory_class",
              "mrgid_eez", "area_km2", "vertex_count"]


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID,
                    name="Contiguous Zones (24 NM), Marine Regions v4",
                    description="Contiguous-zone polygons of the world, version 4, from the VLIZ "
                                "Maritime Boundaries Geodatabase; drawn as rings from 12 to 24 NM",
                    attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="8",
                    extra=["--min-zoom", "0"], memory="3000MB")
    mc.log(ID, f"pmtiles {PMTILES.stat().st_size:,} bytes {mr.tile_note(t)}")
    return t


def write_styles(f) -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    P = eunat.poly_layers
    groups = [g for g, _, _ in f["groups"]]
    s = {
        "sovereign.json": doc("Contiguous zones by sovereign state",
                              P(ID, match("sovereign_group", list(zip(groups, GROUP_RAMP)),
                                          fallback=LIGHT), layer_id="sovereign", opacity=0.8)),
        "territory-class.json": doc("Contiguous zones: state or dependency",
                                    P(ID, match("territory_class", CLASS_COLORS),
                                      layer_id="class", opacity=0.8)),
        "area.json": doc("Contiguous zones by area",
                         P(ID, step("area_km2", DARK, AREA_BANDS), layer_id="area", opacity=0.85)),
        "outline-complexity.json": doc("Contiguous zones by outline complexity",
                                       P(ID, step("vertex_count", "#161c40", VERTEX_BANDS),
                                         layer_id="vertices", opacity=0.85)),
        "monochrome.json": doc("Contiguous zones, plain overlay",
                               P(ID, ANCHOR, layer_id="plain", opacity=0.35,
                                 line_width=["interpolate", ["linear"], ["zoom"], 0, 0.5, 6, 1.0,
                                             12, 1.8])),
    }
    write_style_files(CDIR, s)
    mc.log(ID, f"{len(s)} styles; sovereign legend has {len(groups)} classes")


def facts(built) -> dict:
    c = mr.con()
    f = mr.zone_facts(c, PARQUET, built["geojson"])
    f.update({"straddling": built["dateline"]["straddling"], "parts": built["dateline"]["parts"],
              "circumpolar": built["dateline"]["circumpolar"], "sub": built["sub"]})
    f["hits"] = mr.hits(mr.layer(ID)["typename"])
    # Named next to this count in the docs, so take it from the WFS, not from a
    # vague comparison: the two layers are built together and differ by a few rows.
    f["ts_hits"] = mr.hits(mr.layer("marineregions-territorial-sea-12nm")["typename"])
    f["eez_rows"] = c.execute(
        f"SELECT count(*) FROM read_parquet('{PARQUET.as_posix()}') WHERE mrgid_eez IS NOT NULL"
    ).fetchone()[0]
    f["rings"] = c.execute(
        f"""SELECT count(*) FROM read_parquet('{PARQUET.as_posix()}')
            WHERE ST_NumGeometries(geometry) > 0
              AND ST_Area(geometry) < ST_Area(ST_ConvexHull(geometry)) * 0.9""").fetchone()[0]
    return f


def description(f) -> str:
    return (
        f"{mr.held_sentence()}\n\n"
        f"The {f['rows']:,} contiguous zones of the world, version 4 of the "
        f"[Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries Geodatabase, published by the "
        "[Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). The contiguous zone "
        "is the band in which a coastal state may act to prevent and punish infringement of its "
        "customs, fiscal, immigration and sanitary laws (UNCLOS article 33), which makes it the "
        "zone that matters for smuggling, sanctions and quarantine questions about a vessel "
        f"position. Keyed on [MRGID]({mr.GAZETTEER}).\n\n"
        "**Read the geometry carefully: these are rings, not discs.** VLIZ defines the layer as "
        f"{mr.layer(ID)['definition']} The 12 NM territorial sea is cut out, so a position 6 "
        "nautical miles from the coast is *not* inside any polygon here; it is in the "
        "[territorial sea collection](../marineregions-territorial-sea-12nm/README.md) instead. "
        f"{f['rings']:,} of the {f['rows']:,} rows have a hole or a concavity large enough to "
        "show it. The outer-limit sibling layers do not behave this way, which is the single "
        "likeliest source of a wrong answer when these six collections are used together.\n\n"
        f"{f['rows']:,} zones against {f['ts_hits']:,} territorial seas: not every "
        "coastal state claims a contiguous zone, and VLIZ draws one only where there is a claim. "
        "An absence here is an absence of claim, not an absence of data. Join keys, caveats and "
        f"tested DuckDB recipes are in the [agent guide](AGENTS.md). {mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    big = "\n".join(f"| {a} | {b} | {c or ''} | {d or ''} | {e:,} | {g:,} |"
                    for a, b, c, d, e, g in f["largest"])
    sov = "\n".join(f"| {a} | {b:,} | {c:,} |" for a, b, c in f["top_sovereign"])
    cls = eunat.md_table([(k, v) for k, v in f["territory_classes"]], ("`territory_class`", "Rows"))
    return f"""
{mr.held_block(ID)}

## What a row is

One contiguous zone, drawn as the band between 12 and 24 nautical miles from the
baseline. {f['rows']:,} rows, all {f['with_geom']:,} with geometry, all tiled; `mrgid` is
unique and never null. The WFS reported `numberMatched` = {f['hits']:,} for layer
`{mr.layer(ID)['typename']}` and {f['source_rows']:,} features were read, so nothing was
dropped.

VLIZ's definition, which contains the trap:

> {mr.layer(ID)['definition']}

and the layer abstract:

> {mr.layer(ID)['abstract']}

`pol_type` is constant: every row carries `{f['pol_types'][0][0]}`.

### The ring

Because the 12 NM zone is excluded, a contiguous-zone polygon has a hole in it wherever
the coast is open water, and a crescent shape wherever it is not.
{f['rings']:,} of {f['rows']:,} rows are measurably non-convex for that reason. Two
consequences for a join:

- **A near-shore position does not match.** Anything inside 12 NM is in the
  [territorial sea](../marineregions-territorial-sea-12nm/README.md), not here. Testing
  only this collection for "within 24 NM of the coast" gives the wrong answer for every
  position inside 12 NM.
- **"Within 24 NM" needs both collections.** Union this one with the territorial sea, or
  use the precedence chain below.

{mr.zone_siblings_md(ID)}

`mrgid_eez` is the MRGID of the EEZ polygon this ring sits inside — populated on
{f['eez_rows']:,} of {f['rows']:,} rows — so the sovereign context is a key join, not a
second spatial one.

## Coverage

{f['rows']:,} zones, held by {f['sovereign_n']:,} distinct `sovereign1` values,
{f['area_sum']:,} km² in total by VLIZ's `AREA_KM2`, from {f['area_min']:,} to
{f['area_max']:,} km² (median {f['area_median']:,.0f}). {mr.rows_carry(f['iso_ter1_null'])}
no `ISO_TER1` code.

{cls}

Largest zones:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
{big}

By sovereign state, largest total area first:

| `sovereign1` | Zones | km² |
|---|---:|---:|
{sov}

## Quirks

- **The polygons are rings.** See above. This is the quirk that will bite.
- **Not every state claims one.** {f['rows']:,} rows here against
  {f['ts_hits']:,} in the territorial-sea layer. A missing state has made no claim VLIZ
  records.
- **It nests inside the EEZ polygon**, which includes it: {mr.EEZ_DEVIATION}
- **{f['invalid_n']} of {f['source_rows']:,} source rows are not valid geometry.**
  `ST_MakeValid` repaired each one and only the polygonal parts were kept.
- **Geometry is split at the antimeridian already** — {f['parts']:,} polygon parts, of
  which {f['straddling']} straddle it. This catalog reads VLIZ's standard -180..180
  variant.
- **`AREA_KM2` is VLIZ's figure**, not measured here; an equal-area measurement of the
  same geometry differs by {f['area_agreement']}.
- **Not for navigation or for law.** VLIZ: {mr.TERMS_WORDS}

{mr.fix_upstream()}

## Further reading

{mr.further_reading(ID)}
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    ts_url = (f"{mc.PUBLIC_BASE}/{mc.coll_path('marineregions-territorial-sea-12nm')}/"
              "marineregions-territorial-sea-12nm-subdivided.parquet")
    files = [(PARQUET.name, PARQUET.stat().st_size, f["rows"]),
             (SUBDIV.name, SUBDIV.stat().st_size, f["sub"]["pieces"]),
             (PMTILES.name, PMTILES.stat().st_size, None)]
    return f"""# Agent guide: Contiguous zones, 24 NM (Marine Regions v4)

{f['rows']:,} MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `mrgid` | The zone's Marine Regions identifier. Unique, never null, resolvable at `{mr.GAZETTEER}<mrgid>`. |
| `mrgid_eez` | MRGID of the containing EEZ; join to `marineregions-eez.mrgid`. Populated on {f['eez_rows']:,} of {f['rows']:,} rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on {f['iso_ter1_null']:,} rows. |

## Quirks a query will hit

- **These polygons are rings: the 12 NM zone is cut out.** A position inside 12 NM does
  not match. {f['rings']:,} of {f['rows']:,} rows are measurably non-convex. For "within
  24 NM of the coast" you must union this collection with
  `marineregions-territorial-sea-12nm`.
- **It also nests inside the EEZ polygon.** {mr.EEZ_DEVIATION} Resolve with the
  precedence {mr.PRECEDENCE}.
- **Use the subdivided companion for point-in-polygon joins.** The full file holds
  {f['vertex_sum']:,} vertices, up to {f['vertex_max']:,} in one row; `{SUBDIV.name}` holds
  {f['sub']['pieces']:,} pieces of at most {f['sub']['max_vertices_requested']} vertices
  with the same keys, repeated per piece — `DISTINCT` or `GROUP BY` after joining.
- **`pol_type` is constant** (`{f['pol_types'][0][0]}`): do not filter on it.
- **`sovereign_group` is for legends only** ({f['group_n']} sovereigns plus `Other`).

## Recipes (every one run against this build)

Which vessels are in a contiguous zone, where customs and immigration law reaches:

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 2.40, 51.60),     -- off the Belgian/Dutch coast
    (636092932, 57.60, 25.60),    -- Gulf of Oman approaches
    (240000000, 23.90, 35.10),    -- south of Crete
    (367000000, -75.20, 35.10))   -- off Cape Hatteras
SELECT v.mmsi, z.geoname, z.sovereign1, z.sovereign_iso3, z.mrgid
FROM vessels v
JOIN read_parquet('{sub_url}') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

"Within 24 NM of the coast" done properly, as the union of the two inner zones:

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES (205521000, 3.15, 51.38)),
     inner_zones AS (
       SELECT geometry, geoname, sovereign_iso3, 'territorial_sea' AS kind
       FROM read_parquet('{ts_url}')
       UNION ALL
       SELECT geometry, geoname, sovereign_iso3, 'contiguous_zone' AS kind
       FROM read_parquet('{sub_url}'))
SELECT v.mmsi, z.kind, z.geoname, z.sovereign_iso3
FROM vessels v JOIN inner_zones z ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat));
```

States with a contiguous zone, by total area:

```sql
SELECT sovereign1, count(*) AS zones, sum(area_km2) AS km2
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY km2 DESC LIMIT 10;
```

How ring-shaped the polygons are, which is the derived check behind the caveat above:

```sql
SELECT geoname, area_km2,
       round(ST_Area(geometry) / nullif(ST_Area(ST_ConvexHull(geometry)), 0), 3) AS fill_ratio
FROM read_parquet('{url}')
ORDER BY fill_ratio LIMIT 10;
```

## How this file was built

`tools/collections/build_marineregions-contiguous-zone-24nm.py` fetches the WFS layer
`{mr.layer(ID)['typename']}` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`, `OGR_GEOJSON_MAX_OBJ_SIZE=0`), repairs geometry with `ST_MakeValid`
and keeps the polygonal parts, derives `zone_kind`, `iso3`, `sovereign_iso3`,
`territory_class`, `sovereign_group` and `vertex_count`, then runs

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


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the WFS layer")
    ARGS = ap.parse_args()
    built = mr.build_zone(ID, PARQUET, SUBDIV, tmp=TMP, refresh=ARGS.refresh)
    eunat.check_columns(PARQUET, [n for n, _, _ in mr.zone_columns(ID)
                                  if n not in ("geometry", "bbox")])
    tiles = build_tiles()
    f = facts(built)
    write_styles(f)
    cols = mr.zone_column_docs(
        ID, f, mrgid_eez_note=(f"Populated on {f['eez_rows']:,} of {f['rows']:,} rows and distinct "
                               "from this row's `mrgid`, so it is a genuine foreign key: join it to "
                               "`maritime-zones/marineregions-eez.mrgid` for the sovereign context "
                               "without a second spatial join."))
    mr.finish(
        ID, title="Contiguous Zones (24 NM), Marine Regions v4", description=description(f),
        keywords=["maritime zones", "contiguous zone", "24 nautical miles", "UNCLOS article 33",
                  "law of the sea", "customs", "immigration", "maritime boundaries",
                  "Marine Regions", "VLIZ", "MRGID", "polygons", "global"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        bbox=f["bbox"], temporal=("2023-10-25T00:00:00Z", "2023-10-25T00:00:00Z"),
        row_count=f["rows"], parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "Contiguous zones, subdivided for point-in-polygon joins",
                   f"The same rings cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, keys repeated per piece.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "contiguous_zone",
                      "maritime:subdivided_pieces": f["sub"]["pieces"],
                      "maritime:geometry_note": "Rings: the 12 NM territorial sea is excluded."})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
