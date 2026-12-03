#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-territorial-sea-12nm` collection end to end.

    python3 tools/collections/build_marineregions-territorial-sea-12nm.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:eez_12nm` (Territorial Seas,
12 NM, version 4, 2023) into sources/marine-regions/eez_12nm.json and writes the
GeoParquet, its subdivided companion and PMTiles into staging/publish/, plus the
collection metadata, README, agent guide and styles into catalog/.

**The staged files are not published.** VLIZ asks that its products not be made
downloadable elsewhere; see the HELD_ASSETS block in tools/mrcommon.py and
docs/HANDOFF.md open decision 1.

Of the six nested-zone collections this is the one that matters most legally: inside the
territorial sea the coastal state exercises full sovereignty, subject only to innocent
passage.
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

ID = "marineregions-territorial-sea-12nm"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = mr.PALETTE[ID]
ATTRIBUTION = mr.ATTRIBUTION
RELATED = ["marineregions-eez", "marineregions-contiguous-zone-24nm",
           "marineregions-internal-waters", "marineregions-archipelagic-waters",
           "marineregions-eez-boundaries"]

# Branch values verified against the built file before the styles were written:
#   pol_type       -> '12NM' on every row (constant; no legend worth having)
#   territory_class-> 'sovereign state' and 'dependency or territory' both occur
#   area_km2 bands -> 108 / 100 / 20 / 2 rows; no row reaches 2 million km2
GROUP_RAMP = ["#161f52", "#22306f", "#2d3f8c", "#3a51a8", "#4e65bb",
              "#6479c9", "#7b90d6", "#9ab0e8", "#b6c6ef", "#7e86a8"]
CLASS_COLORS = [("sovereign state", "#2d3f8c"), ("dependency or territory", "#8aa0dd")]
AREA_BANDS = [(10_000, "#2a3a85"), (100_000, "#4e65bb"), (500_000, "#9fb3e6")]
VERTEX_BANDS = [(2_000, "#3a51a8"), (20_000, "#7389cf"), (100_000, "#b6c6ef")]

STYLES = [
    {"file": "sovereign.json", "default": True,
     "title": "Sovereign state (nine largest, rest grouped)",
     "description": "One blue-indigo step per sovereign state for the nine with the most "
                    "territorial-sea area in this file, slate for the rest. `SOVEREIGN1` has about "
                    "160 distinct values here, so the legend is built from the derived "
                    "`sovereign_group` column; analyse on `sovereign1`."},
    {"file": "territory-class.json", "default": False,
     "title": "Sovereign state or dependency",
     "description": "Dark blue where the territorial sea belongs to a state in its own right, "
                    "light blue where it belongs to a dependency, overseas territory or island "
                    "group governed by another state. Derived by comparing VLIZ's `TERRITORY1` "
                    "with `SOVEREIGN1`, and a quick read of how much coastal jurisdiction is held "
                    "at a distance."},
    {"file": "area.json", "default": False, "title": "Zone area (km²)",
     "description": "Four dark-to-light bands on VLIZ's `AREA_KM2`: under 10 000 km², "
                    "10 000-99 999, 100 000-499 999, and 500 000 km² and over. A 12 NM belt is "
                    "the same width everywhere, so this is really a map of coastline length and "
                    "island count, not of entitlement."},
    {"file": "outline-complexity.json", "default": False,
     "title": "Outline complexity (vertices per zone)",
     "description": "Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, "
                    "20 000-99 999, and 100 000 or more. Fjords, reefs and archipelagos make a "
                    "12 NM belt far heavier than its area suggests, which is why the subdivided "
                    "companion file exists."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every territorial sea in one low-opacity blue-indigo with a crisp outline, "
                    "for use as a backdrop under vessel tracks or another collection. No legend, "
                    "by design."},
]

TILE_PROPS = ["mrgid", "geoname", "zone_kind", "pol_type", "territory1", "iso_ter1", "iso3",
              "sovereign1", "iso_sov1", "sovereign_iso3", "sovereign_group", "territory_class",
              "mrgid_eez", "area_km2", "vertex_count"]


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID,
                    name="Territorial Seas (12 NM), Marine Regions v4",
                    description="Territorial sea polygons of the world, version 4, from the VLIZ "
                                "Maritime Boundaries Geodatabase",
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
        "sovereign.json": doc("Territorial seas by sovereign state",
                              P(ID, match("sovereign_group", list(zip(groups, GROUP_RAMP)),
                                          fallback=LIGHT), layer_id="sovereign", opacity=0.8)),
        "territory-class.json": doc("Territorial seas: state or dependency",
                                    P(ID, match("territory_class", CLASS_COLORS),
                                      layer_id="class", opacity=0.8)),
        "area.json": doc("Territorial seas by area",
                         P(ID, step("area_km2", DARK, AREA_BANDS), layer_id="area", opacity=0.85)),
        "outline-complexity.json": doc("Territorial seas by outline complexity",
                                       P(ID, step("vertex_count", "#121a40", VERTEX_BANDS),
                                         layer_id="vertices", opacity=0.85)),
        "monochrome.json": doc("Territorial seas, plain overlay",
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
    f["same_as_eez"] = f["mrgid_eq"]
    return f


def description(f) -> str:
    return (
        f"{mr.held_sentence()}\n\n"
        f"The {f['rows']:,} territorial seas of the world: the 12 nautical mile belt measured from "
        f"the baseline, version 4 of the [Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries "
        "Geodatabase, published by the "
        "[Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). One row is one "
        f"state's or territory's belt, keyed on its [MRGID]({mr.GAZETTEER}). VLIZ defines it as "
        f"{mr.layer(ID)['definition']}\n\n"
        "This is the zone with the strongest legal consequences for a vessel: inside it the "
        "coastal state exercises sovereignty, subject to the right of innocent passage, so a "
        "position here is under national law in a way that a position in the "
        "[EEZ](../marineregions-eez/README.md) is not. The zones nest — "
        f"{mr.EEZ_DEVIATION} — so a position matching this collection also matches the EEZ and, "
        "where there is one, the [contiguous zone](../marineregions-contiguous-zone-24nm/README.md), "
        "[internal waters](../marineregions-internal-waters/README.md) or "
        "[archipelagic waters](../marineregions-archipelagic-waters/README.md) polygon. Label from "
        f"the innermost match outwards ({mr.PRECEDENCE}).\n\n"
        f"{f['vertex_sum']:,} vertices in all and {f['vertex_max']:,} in the heaviest row — a "
        "12 NM belt traced around fjords, reefs and archipelagos is far more detailed than its "
        f"area suggests — so a `-subdivided` companion of {f['sub']['pieces']:,} pieces is built "
        "beside the full-resolution file for point-in-polygon work. Join keys, caveats and tested "
        f"DuckDB recipes are in the [agent guide](AGENTS.md). {mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    big = "\n".join(f"| {a} | {b} | {c or ''} | {d or ''} | {e:,} | {g:,} |"
                    for a, b, c, d, e, g in f["largest"])
    small = "\n".join(f"| {a} | {b} | {c or ''} | {d:,} |" for a, b, c, d in f["smallest"])
    sov = "\n".join(f"| {a} | {b:,} | {c:,} |" for a, b, c in f["top_sovereign"])
    cls = eunat.md_table([(k, v) for k, v in f["territory_classes"]], ("`territory_class`", "Rows"))
    return f"""
{mr.held_block(ID)}

## What a row is

One territorial sea as VLIZ delineates it: the belt from the baseline out to 12 nautical
miles, clipped against the neighbours' belts. {f['rows']:,} rows, all {f['with_geom']:,}
with geometry, all tiled; `mrgid` is unique and never null. The WFS reported
`numberMatched` = {f['hits']:,} for layer `{mr.layer(ID)['typename']}` and
{f['source_rows']:,} features were read, so nothing was dropped.

VLIZ's definition:

> {mr.layer(ID)['definition']}

and the layer abstract:

> {mr.layer(ID)['abstract']}

`pol_type` is the constant {mr.layer(ID)['product'].split(':')[-1].strip()} marker:
every row carries `{f['pol_types'][0][0]}`. Unlike the
[EEZ collection](../marineregions-eez/README.md) there are no overlapping-claim or
joint-regime rows here, so a position normally matches exactly one territorial sea.

{mr.zone_siblings_md(ID)}

`mrgid_eez` is the hinge: it is the MRGID of the EEZ polygon this belt sits inside, so
`JOIN marineregions-eez ON mrgid_eez = mrgid` gives the sovereign context without a
second spatial join. It is populated on {f['eez_rows']:,} of {f['rows']:,} rows, and it
equals this row's own `mrgid` on only {f['same_as_eez']:,} of them.

## Coverage

{f['rows']:,} belts, held by {f['sovereign_n']:,} distinct `sovereign1` values,
{f['area_sum']:,} km² in total by VLIZ's `AREA_KM2`, from {f['area_min']:,} to
{f['area_max']:,} km² (median {f['area_median']:,.0f}). {mr.rows_carry(f['iso_ter1_null'])}
no `ISO_TER1` code.

{cls}

Largest belts:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
{big}

Smallest:

| `geoname` | MRGID | `sovereign1` | km² |
|---|---:|---|---:|
{small}

By sovereign state, largest total area first:

| `sovereign1` | Belts | km² |
|---|---:|---:|
{sov}

## Quirks

- **It nests inside the EEZ polygon.** See above; this is the single most common mistake
  a reader makes with this family.
- **A 12 NM belt is not 12 NM wide everywhere.** Where neighbours are closer than 24 NM
  apart the belts are cut at the median line or the treaty line; where a state claims
  straight baselines the belt starts from those, not from the coast. The
  [methodology]({mr.METHODOLOGY}) explains both.
- **Width claims differ from the model.** VLIZ draws 12 NM for every coastal state. A
  handful of states claim a different breadth in national law; this layer does not record
  that, and VLIZ states the data "has no legal value whatsoever".
- **{f['invalid_n']} of {f['source_rows']:,} source rows are not valid geometry.**
  `ST_MakeValid` repaired each one and the polygonal parts were kept.
- **Geometry is split at the antimeridian already** — {f['parts']:,} polygon parts, of
  which {f['straddling']} straddle it. This catalog reads VLIZ's standard -180..180
  variant, never the `_0_360` one.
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
    return f"""# Agent guide: Territorial seas, 12 NM (Marine Regions v4)

{f['rows']:,} MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `mrgid` | The belt's Marine Regions identifier. Unique, never null, resolvable at `{mr.GAZETTEER}<mrgid>`. |
| `mrgid_eez` | MRGID of the EEZ polygon containing this belt; join to `marineregions-eez.mrgid`. Populated on {f['eez_rows']:,} of {f['rows']:,} rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on {f['iso_ter1_null']:,} rows. |

## Quirks a query will hit

- **This polygon is also inside the EEZ polygon.** {mr.EEZ_DEVIATION} Resolve with the
  precedence {mr.PRECEDENCE} across the sibling collections.
- **Use the subdivided companion for point-in-polygon joins.** The full file holds
  {f['vertex_sum']:,} vertices and up to {f['vertex_max']:,} in one row;
  `{SUBDIV.name}` holds {f['sub']['pieces']:,} pieces of at most
  {f['sub']['max_vertices_requested']} vertices carrying the same keys. The companion
  repeats a belt's keys once per piece, so `DISTINCT` or `GROUP BY` after joining.
- **`pol_type` is constant** (`{f['pol_types'][0][0]}`). Do not build a filter on it.
- **`sovereign_group` is for legends only** — {f['group_n']} sovereigns plus `Other`.
  Analyse on `sovereign1` or `sovereign_iso3`.
- **No overlapping claims in this layer**, unlike the EEZ layer, so one position normally
  yields one row. Adjacent belts do share boundary lines, so a position exactly on a
  boundary can match two.

## Recipes (every one run against this build)

Is this vessel inside somebody's territorial sea, and whose?

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.15, 51.38),     -- Belgian territorial sea, off Zeebrugge
    (636092932, 56.30, 26.45),    -- Strait of Hormuz
    (431000000, 139.75, 35.30),   -- Tokyo Bay approaches
    (232000000, -1.20, 50.70))    -- the Solent
SELECT v.mmsi, t.geoname, t.sovereign1, t.sovereign_iso3, t.territory_class, t.mrgid
FROM vessels v
JOIN read_parquet('{sub_url}') t
  ON ST_Intersects(t.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Territorial sea plus the EEZ it belongs to, in one pass, by key rather than by geometry:

```sql
SELECT t.geoname AS territorial_sea, t.area_km2 AS ts_km2, t.mrgid_eez
FROM read_parquet('{url}') t
WHERE t.sovereign_iso3 = 'NOR'
ORDER BY t.area_km2 DESC;
```

Which states hold the most territorial sea through dependencies rather than directly:

```sql
SELECT sovereign1, territory_class, count(*) AS belts, sum(area_km2) AS km2
FROM read_parquet('{url}')
GROUP BY 1, 2
HAVING territory_class = 'dependency or territory'
ORDER BY km2 DESC LIMIT 10;
```

The heaviest outlines, which is the case for the companion file:

```sql
SELECT geoname, sovereign1, area_km2, vertex_count,
       round(vertex_count / nullif(area_km2, 0), 2) AS vertices_per_km2
FROM read_parquet('{url}')
ORDER BY vertex_count DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_marineregions-territorial-sea-12nm.py` fetches the WFS layer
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
        ID, f, mrgid_eez_note=(f"Populated on {f['eez_rows']:,} of {f['rows']:,} rows, and equal "
                               f"to this row's own `mrgid` on only {f['same_as_eez']:,} of them, so "
                               "it is a genuine foreign key: join it to "
                               "`maritime-zones/marineregions-eez.mrgid` for the sovereign context "
                               "without a second spatial join."))
    mr.finish(
        ID, title="Territorial Seas (12 NM), Marine Regions v4", description=description(f),
        keywords=["maritime zones", "territorial sea", "12 nautical miles", "UNCLOS",
                  "law of the sea", "innocent passage", "maritime boundaries", "sovereignty",
                  "Marine Regions", "VLIZ", "MRGID", "polygons", "global"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        bbox=f["bbox"], temporal=("2023-10-25T00:00:00Z", "2023-10-25T00:00:00Z"),
        row_count=f["rows"], parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "Territorial seas, subdivided for point-in-polygon joins",
                   f"The same belts cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, keys repeated per piece.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "territorial_sea",
                      "maritime:subdivided_pieces": f["sub"]["pieces"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
