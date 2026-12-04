#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-archipelagic-waters` collection end to end.

    python3 tools/collections/build_marineregions-archipelagic-waters.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:eez_archipelagic_waters`
(Archipelagic Waters, version 4, 2023) into
sources/marine-regions/eez_archipelagic_waters.json and writes the GeoParquet, its
subdivided companion and PMTiles into staging/publish/, plus the collection metadata,
README, agent guide and styles into catalog/.

**The staged files are not published** (HELD_ASSETS in tools/mrcommon.py;
docs/HANDOFF.md open decision 1).

The smallest collection in the family by row count and one of the heaviest by vertex
count: a couple of dozen archipelagic states, each tracing a baseline around an entire
island group.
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

ID = "marineregions-archipelagic-waters"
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
           "marineregions-eez-boundaries"]

# Branch values verified against the built file before the styles were written:
#   pol_type       -> 'Archipelagic waters' on every row (constant)
#   area_km2 bands -> 9 / 7 / 4 / 2 / 1 rows (all five populated)
#   vertex bands   -> 8 / 8 / 5 / 2 rows
GROUP_RAMP = ["#3a1548", "#4a1f5c", "#5d2a73", "#7e3a96", "#9450a8",
              "#a868b8", "#bb84c9", "#d2a6de", "#e3c6ea", "#95829b"]
CLASS_COLORS = [("sovereign state", "#5d2a73"), ("dependency or territory", "#c493d6")]
AREA_BANDS = [(10_000, "#4a1f5c"), (100_000, "#7e3a96"), (500_000, "#bb84c9"),
              (2_000_000, "#e8d4ef")]
VERTEX_BANDS = [(2_000, "#7e3a96"), (20_000, "#ab6ebe"), (100_000, "#dcb8e5")]

STYLES = [
    {"file": "sovereign.json", "default": True, "title": "Archipelagic state",
     "description": "One magenta-violet step per state for the nine with the most archipelagic "
                    "water in this file, muted mauve for the rest. With about two dozen rows this "
                    "is close to a complete list of the world's archipelagic states, and "
                    "Indonesia alone holds more than half the area."},
    {"file": "territory-class.json", "default": False,
     "title": "Archipelagic state or dependency",
     "description": "Dark violet where the archipelago is a state in its own right, light violet "
                    "where it is a dependency or overseas island group governed from elsewhere. "
                    "Derived by comparing VLIZ's `TERRITORY1` with `SOVEREIGN1`; only a couple of "
                    "rows fall in the second class."},
    {"file": "area.json", "default": False, "title": "Enclosed area (km²)",
     "description": "Five dark-to-light bands on VLIZ's `AREA_KM2`: under 10 000 km², "
                    "10 000-99 999, 100 000-499 999, 500 000-1 999 999, and 2 million km² and "
                    "over. The top band is Indonesia on its own; the smallest rows are single "
                    "island groups."},
    {"file": "outline-complexity.json", "default": False,
     "title": "Outline complexity (vertices per polygon)",
     "description": "Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, "
                    "20 000-99 999, and 100 000 or more. An archipelagic polygon has a straight "
                    "outer baseline and a landward edge that traces every island in the group, so "
                    "a handful of rows here carry over a million vertices between them."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every archipelagic-waters polygon in one low-opacity violet with a crisp "
                    "outline, for use as a backdrop under vessel tracks. No legend, by design."},
]

TILE_PROPS = ["mrgid", "geoname", "zone_kind", "pol_type", "territory1", "iso_ter1", "iso3",
              "sovereign1", "iso_sov1", "sovereign_iso3", "sovereign_group", "territory_class",
              "mrgid_eez", "area_km2", "vertex_count"]


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID,
                    name="Archipelagic Waters, Marine Regions v4",
                    description="Archipelagic-waters polygons, version 4, from the VLIZ Maritime "
                                "Boundaries Geodatabase",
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
        "sovereign.json": doc("Archipelagic waters by state",
                              P(ID, match("sovereign_group", list(zip(groups, GROUP_RAMP)),
                                          fallback=LIGHT), layer_id="sovereign", opacity=0.8)),
        "territory-class.json": doc("Archipelagic waters: state or dependency",
                                    P(ID, match("territory_class", CLASS_COLORS),
                                      layer_id="class", opacity=0.8)),
        "area.json": doc("Archipelagic waters by enclosed area",
                         P(ID, step("area_km2", DARK, AREA_BANDS), layer_id="area", opacity=0.85)),
        "outline-complexity.json": doc("Archipelagic waters by outline complexity",
                                       P(ID, step("vertex_count", "#2f1039", VERTEX_BANDS),
                                         layer_id="vertices", opacity=0.85)),
        "monochrome.json": doc("Archipelagic waters, plain overlay",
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
    f["eez_rows"] = c.execute(
        f"SELECT count(*) FROM read_parquet('{PARQUET.as_posix()}') WHERE mrgid_eez IS NOT NULL"
    ).fetchone()[0]
    f["all_rows"] = c.execute(
        f"""SELECT geoname, sovereign1, iso_ter1, area_km2, vertex_count
            FROM read_parquet('{PARQUET.as_posix()}') ORDER BY area_km2 DESC""").fetchall()
    f["top_share"] = c.execute(
        f"""SELECT round(100.0 * max(area_km2) / sum(area_km2), 1)
            FROM read_parquet('{PARQUET.as_posix()}')""").fetchone()[0]
    return f


def description(f) -> str:
    return (
        f"{mr.held_sentence()}\n\n"
        f"The {f['rows']:,} archipelagic-water areas of the world, version 4 of the "
        f"[Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries Geodatabase, published by the "
        "[Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). UNCLOS Part IV lets "
        "a state made up of islands draw a baseline around the whole group; the water inside, "
        "landward of that baseline and seaward of the coastlines, is its archipelagic waters. "
        f"VLIZ defines the layer as {mr.layer(ID)['definition']}\n\n"
        "For a vessel position this is a jurisdiction that sits between internal waters and the "
        "territorial sea: the archipelagic state has sovereignty, and other states keep a right "
        "of archipelagic sea lanes passage through it. The collection is small and nearly "
        f"complete: {f['rows']:,} rows covering {f['sovereign_n']:,} states, close to the full "
        "list of declared archipelagic states, with the largest single row holding "
        f"{f['top_share']}% of the total area.\n\n"
        f"The polygons are few but heavy, with {f['vertex_sum']:,} vertices over {f['rows']:,} "
        f"rows and up to {f['vertex_max']:,} in one, because the landward edge traces every "
        f"island in the group. A `-subdivided` companion of {f['sub']['pieces']:,} pieces is "
        f"built beside the full-resolution file. These zones nest: {mr.EEZ_DEVIATION} Label from the innermost "
        f"match outwards ({mr.PRECEDENCE}) using the "
        "[internal waters](../marineregions-internal-waters/README.md), "
        "[territorial sea](../marineregions-territorial-sea-12nm/README.md), "
        "[contiguous zone](../marineregions-contiguous-zone-24nm/README.md) and "
        "[EEZ](../marineregions-eez/README.md) collections. Join keys, caveats and tested DuckDB "
        f"recipes are in the [agent guide](AGENTS.md). {mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    rows = "\n".join(f"| {a} | {b} | {c or ''} | {d:,} | {e:,} |" for a, b, c, d, e in f["all_rows"])
    cls = eunat.md_table([(k, v) for k, v in f["territory_classes"]], ("`territory_class`", "Rows"))
    return f"""
{mr.held_block(ID)}

## What a row is

One archipelagic-waters polygon: the water enclosed between an archipelagic baseline and
the coastlines of the islands inside it. {f['rows']:,} rows, all {f['with_geom']:,} with
geometry, all tiled; `mrgid` is unique and never null. The WFS reported `numberMatched` =
{f['hits']:,} for layer `{mr.layer(ID)['typename']}` and {f['source_rows']:,} features
were read, so nothing was dropped.

[VLIZ](https://www.marineregions.org/)'s definition:

> {mr.layer(ID)['definition']}

and the layer abstract:

> {mr.layer(ID)['abstract']}

`pol_type` is constant: every row carries `{f['pol_types'][0][0]}`. Archipelagic baselines
themselves are in the
[boundary collection](../marineregions-eez-boundaries/README.md) under
`line_type = 'Archipelagic baseline'`, defined by VLIZ as baselines "established by a
state, sourced from the United Nations' [DOALOS](https://www.un.org/depts/los/index.htm)
repository (see UNCLOS part IV, article 47)".

## Every row in the collection

Small enough to print in full, largest first:

| `geoname` | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---|---|---:|---:|
{rows}

{cls}

{mr.zone_siblings_md(ID)}

`mrgid_eez` is the MRGID of the EEZ polygon these waters sit inside, populated on
{f['eez_rows']:,} of {f['rows']:,} rows.

## Coverage

{f['sovereign_n']:,} sovereign states, {f['rows']:,} polygons, {f['area_sum']:,} km² in
total by VLIZ's `AREA_KM2`, from {f['area_min']:,} to {f['area_max']:,} km²
(median {f['area_median']:,.0f}). The largest row alone is {f['top_share']}% of the total.
{mr.rows_carry(f['iso_ter1_null'])} no `ISO_TER1` code.

This is near-complete for declared archipelagic states, because the declarations are
lodged with the United Nations
[DOALOS](https://www.un.org/depts/los/index.htm) repository and VLIZ works from that list
(see the [methodology]({mr.METHODOLOGY})). A state that has islands but has not declared
archipelagic baselines does not appear, and should not.

## Quirks

- **Few rows, enormous geometry.** {f['vertex_sum']:,} vertices over {f['rows']:,} rows.
  Use the subdivided companion for point-in-polygon work; a naive join against the full
  file reads megabytes per probe.
- **It nests inside the territorial sea and the EEZ polygons.**
  {mr.EEZ_DEVIATION} Archipelagic waters and
  [internal waters](../marineregions-internal-waters/README.md) can also overlap, since a
  state may declare both; take the innermost match.
- **Passage rights differ from internal waters.** Archipelagic sea lanes passage applies
  here; it does not in internal waters. The geometry does not identify which lanes apply:
  no open global archipelagic-sea-lane layer is in this catalog.
- **{f['invalid_n']} of {f['source_rows']:,} source rows are not valid geometry** (and
  `ST_MakeValid` repaired any that were).
- **Geometry is split at the antimeridian already**, with {f['parts']:,} polygon parts, of
  which {f['straddling']} straddle it; Fiji and Kiribati are the rows that need it.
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
    files = [(PARQUET.name, PARQUET.stat().st_size, f["rows"]),
             (SUBDIV.name, SUBDIV.stat().st_size, f["sub"]["pieces"]),
             (PMTILES.name, PMTILES.stat().st_size, None)]
    return f"""# Agent guide: Archipelagic waters (Marine Regions v4)

{f['rows']:,} MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute [VLIZ](https://www.marineregions.org/).
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `mrgid` | The polygon's Marine Regions identifier. Unique, never null, resolvable at `{mr.GAZETTEER}<mrgid>`. |
| `mrgid_eez` | MRGID of the containing EEZ; join to `marineregions-eez.mrgid`. Populated on {f['eez_rows']:,} of {f['rows']:,} rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on {f['iso_ter1_null']:,} rows. |

## Quirks a query will hit

- **{f['rows']:,} rows, {f['vertex_sum']:,} vertices.** The row count tempts a naive
  spatial join; don't. `{SUBDIV.name}` holds {f['sub']['pieces']:,} pieces of at most
  {f['sub']['max_vertices_requested']} vertices with the same keys, repeated per piece;
  `DISTINCT` or `GROUP BY` the key after joining.
- **A match here is also a match in the territorial sea and EEZ polygons**, and possibly
  in internal waters. {mr.EEZ_DEVIATION} Use the precedence {mr.PRECEDENCE}.
- **`pol_type` is constant** (`{f['pol_types'][0][0]}`): do not filter on it.
- **`sovereign_group` is for legends only** ({f['group_n']} states plus `Other`); analyse
  on `sovereign1` or `sovereign_iso3`.
- Fiji's and Kiribati's polygons are split at ±180°, so a row's own bbox spans the world.
  Filter on parts, not on the row bbox, if that matters.

## Recipes (every one run against this build)

Is this vessel inside archipelagic waters, and whose?

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (525000000, 117.00, -3.50),    -- Makassar Strait, Indonesia
    (548000000, 122.50, 11.50),    -- Visayan Sea, Philippines
    (520000000, 178.20, -17.60),   -- inside the Fijian baseline
    (311000000, -77.50, 24.40))    -- Bahamas
SELECT v.mmsi, a.geoname, a.sovereign1, a.sovereign_iso3, a.mrgid
FROM vessels v
JOIN read_parquet('{sub_url}') a
  ON ST_Intersects(a.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The whole collection, which is short enough to read:

```sql
SELECT geoname, sovereign1, sovereign_iso3, area_km2, vertex_count, mrgid
FROM read_parquet('{url}')
ORDER BY area_km2 DESC;
```

How concentrated the area is:

```sql
SELECT sovereign1, sum(area_km2) AS km2,
       round(100.0 * sum(area_km2) / (SELECT sum(area_km2) FROM read_parquet('{url}')), 1) AS pct
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY km2 DESC LIMIT 8;
```

The archipelagic baselines that bound these polygons, from the boundary collection:

```sql
SELECT line_name, line_type, round(length_km, 1) AS length_km, sovereign1
FROM read_parquet('{mc.PUBLIC_BASE}/{mc.coll_path('marineregions-eez-boundaries')}/marineregions-eez-boundaries.parquet')
WHERE line_type = 'Archipelagic baseline'
ORDER BY length_km DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_marineregions-archipelagic-waters.py` fetches the WFS layer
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
                               "from this row's `mrgid`: join it to "
                               "`maritime-zones/marineregions-eez.mrgid` for the sovereign context "
                               "without a second spatial join."))
    mr.finish(
        ID, title="Archipelagic Waters, Marine Regions v4", description=description(f),
        keywords=["maritime zones", "archipelagic waters", "archipelagic baselines",
                  "UNCLOS Part IV", "law of the sea", "maritime boundaries", "Marine Regions",
                  "VLIZ", "MRGID", "polygons", "global"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        bbox=f["bbox"], temporal=("2023-10-25T00:00:00Z", "2023-10-25T00:00:00Z"),
        row_count=f["rows"], parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "Archipelagic waters, subdivided for point-in-polygon joins",
                   f"The same polygons cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, keys repeated per piece.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "archipelagic_waters",
                      "maritime:subdivided_pieces": f["sub"]["pieces"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
