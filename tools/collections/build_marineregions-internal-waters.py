#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-internal-waters` collection end to end.

    python3 tools/collections/build_marineregions-internal-waters.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:eez_internal_waters` (Internal
Waters, version 4, 2023) into sources/marine-regions/eez_internal_waters.json and writes
the GeoParquet, its subdivided companion and PMTiles into staging/publish/, plus the
collection metadata, README, agent guide and styles into catalog/.

**The staged files are not published** (HELD_ASSETS in tools/mrcommon.py;
docs/HANDOFF.md open decision 1).

Internal waters are the innermost zone and the strongest jurisdiction in the family:
inside them a vessel is under national law with no general right of innocent passage.
They exist in this dataset only where a state has declared straight or archipelagic
baselines, so the layer covers a minority of coastal states, not all of them.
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

ID = "marineregions-internal-waters"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = mr.PALETTE[ID]
ATTRIBUTION = mr.ATTRIBUTION
RELATED = ["marineregions-eez", "marineregions-territorial-sea-12nm",
           "marineregions-contiguous-zone-24nm", "marineregions-archipelagic-waters",
           "marineregions-eez-boundaries"]

# Branch values verified against the built file before the styles were written:
#   pol_type       -> 'Internal waters' on every row (constant)
#   area_km2 bands -> 56 / 45 / 10 / 1 / 1 rows (all five populated)
#   vertex bands   -> 30 / 51 / 18 / 14 rows
GROUP_RAMP = ["#2b1649", "#3b2060", "#4d2a7c", "#6b3f9e", "#7f55ad",
              "#9570bd", "#a98bcd", "#c0a5e4", "#d6c6ef", "#8a7d9c"]
CLASS_COLORS = [("sovereign state", "#4d2a7c"), ("dependency or territory", "#b094d9")]
AREA_BANDS = [(10_000, "#3b2060"), (100_000, "#6b3f9e"), (500_000, "#a98bcd"),
              (2_000_000, "#d9cdee")]
VERTEX_BANDS = [(2_000, "#6b3f9e"), (20_000, "#9b7ac2"), (100_000, "#cbb6e6")]

STYLES = [
    {"file": "sovereign.json", "default": True,
     "title": "Sovereign state (nine largest, rest grouped)",
     "description": "One violet step per sovereign state for the nine with the most internal-water "
                    "area in this file, muted lilac for the rest. Canada and Russia dominate: "
                    "straight baselines across an archipelago or a fjord coast enclose enormous "
                    "areas. The legend uses the derived `sovereign_group`; analyse on "
                    "`sovereign1`."},
    {"file": "territory-class.json", "default": False,
     "title": "Sovereign state or dependency",
     "description": "Dark violet where the internal waters belong to a state in its own right, "
                    "light violet where they belong to a dependency or overseas territory. "
                    "Derived by comparing VLIZ's `TERRITORY1` with `SOVEREIGN1`."},
    {"file": "area.json", "default": False, "title": "Enclosed area (km²)",
     "description": "Five dark-to-light violet bands on VLIZ's `AREA_KM2`: under 10 000 km², "
                    "10 000-99 999, 100 000-499 999, 500 000-1 999 999, and 2 million km² and "
                    "over. The top band holds the Canadian Arctic archipelago alone, which is the "
                    "single most consequential straight-baseline claim in the dataset."},
    {"file": "outline-complexity.json", "default": False,
     "title": "Outline complexity (vertices per zone)",
     "description": "Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, "
                    "20 000-99 999, and 100 000 or more. Internal waters follow a fjord, delta or "
                    "island coastline on one side and a straight baseline on the other, so they "
                    "are the most detailed polygons in the family relative to their area."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every internal-waters polygon in one low-opacity violet with a crisp outline, "
                    "for use as a backdrop under vessel tracks or a port collection. No legend, by "
                    "design."},
]

TILE_PROPS = ["mrgid", "geoname", "zone_kind", "pol_type", "territory1", "iso_ter1", "iso3",
              "sovereign1", "iso_sov1", "sovereign_iso3", "sovereign_group", "territory_class",
              "mrgid_eez", "area_km2", "vertex_count"]


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID,
                    name="Internal Waters, Marine Regions v4",
                    description="Internal-waters polygons of the world, version 4, from the VLIZ "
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
        "sovereign.json": doc("Internal waters by sovereign state",
                              P(ID, match("sovereign_group", list(zip(groups, GROUP_RAMP)),
                                          fallback=LIGHT), layer_id="sovereign", opacity=0.8)),
        "territory-class.json": doc("Internal waters: state or dependency",
                                    P(ID, match("territory_class", CLASS_COLORS),
                                      layer_id="class", opacity=0.8)),
        "area.json": doc("Internal waters by enclosed area",
                         P(ID, step("area_km2", DARK, AREA_BANDS), layer_id="area", opacity=0.85)),
        "outline-complexity.json": doc("Internal waters by outline complexity",
                                       P(ID, step("vertex_count", "#2b1649", VERTEX_BANDS),
                                         layer_id="vertices", opacity=0.85)),
        "monochrome.json": doc("Internal waters, plain overlay",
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
    f["zero_area"] = c.execute(
        f"SELECT count(*) FROM read_parquet('{PARQUET.as_posix()}') WHERE area_km2 = 0"
    ).fetchone()[0]
    f["multi_row_sov"] = c.execute(
        f"""SELECT sovereign1, count(*) FROM read_parquet('{PARQUET.as_posix()}')
            GROUP BY 1 HAVING count(*) > 1 ORDER BY 2 DESC""").fetchall()
    return f


def description(f) -> str:
    return (
        f"{mr.held_sentence()}\n\n"
        f"The {f['rows']:,} internal-water areas of the world, version 4 of the "
        f"[Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries Geodatabase, published by the "
        "[Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). VLIZ defines them as "
        f"{mr.layer(ID)['definition']} In other words: the water a state encloses when it draws "
        "straight baselines across a bay, a fjord mouth, a delta or an island fringe instead of "
        "following the low-water line.\n\n"
        "This is the innermost zone and the strongest jurisdiction in the family. A vessel in "
        "internal waters is under national law in full, with no general right of innocent "
        "passage, so for a vessel position this collection answers a sharper question than the "
        "[territorial sea](../marineregions-territorial-sea-12nm/README.md) does — and because "
        f"{mr.EEZ_DEVIATION}, a position here also matches the territorial sea and the "
        "[EEZ](../marineregions-eez/README.md) polygons. Label from the innermost match outwards "
        f"({mr.PRECEDENCE}).\n\n"
        f"Only {f['sovereign_n']:,} sovereign states appear, not every coastal state: internal "
        "waters exist in this dataset where a state has declared straight or archipelagic "
        "baselines, so an absent coastline means no such declaration was available to VLIZ, not "
        f"that the state has no internal waters in law. Areas run from {f['area_min']:,} to "
        f"{f['area_max']:,} km² — the largest single row is the Canadian Arctic archipelago, the "
        "most contested straight-baseline claim in the data. Join keys, caveats and tested DuckDB "
        f"recipes are in the [agent guide](AGENTS.md). {mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    big = "\n".join(f"| {a} | {b} | {c or ''} | {d or ''} | {e:,} | {g:,} |"
                    for a, b, c, d, e, g in f["largest"])
    sov = "\n".join(f"| {a} | {b:,} | {c:,} |" for a, b, c in f["top_sovereign"])
    cls = eunat.md_table([(k, v) for k, v in f["territory_classes"]], ("`territory_class`", "Rows"))
    multi = ", ".join(f"{s} ({n})" for s, n in f["multi_row_sov"]) or "none"
    return f"""
{mr.held_block(ID)}

## What a row is

One internal-waters polygon: the water between a state's straight baseline and its
coastline. {f['rows']:,} rows, all {f['with_geom']:,} with geometry, all tiled; `mrgid` is
unique and never null. The WFS reported `numberMatched` = {f['hits']:,} for layer
`{mr.layer(ID)['typename']}` and {f['source_rows']:,} features were read, so nothing was
dropped.

VLIZ's definition:

> {mr.layer(ID)['definition']}

and the layer abstract:

> {mr.layer(ID)['abstract']}

`pol_type` is constant: every row carries `{f['pol_types'][0][0]}`.

A state can appear more than once, because VLIZ keys the polygon on the territory rather
than on the state: {multi}.

{mr.zone_siblings_md(ID)}

`mrgid_eez` is the MRGID of the EEZ polygon these waters sit inside — populated on
{f['eez_rows']:,} of {f['rows']:,} rows.

## Coverage, and what absence means

{f['rows']:,} polygons, held by {f['sovereign_n']:,} distinct `sovereign1` values,
{f['area_sum']:,} km² in
total by VLIZ's `AREA_KM2`, from {f['area_min']:,} to {f['area_max']:,} km²
(median {f['area_median']:,.0f}). {mr.rows_carry(f['zero_area'])} `AREA_KM2` = 0, which is
rounding to the nearest whole square kilometre, not an empty polygon.

Internal waters appear here only where VLIZ had a straight-baseline or archipelagic
declaration, mostly from the United Nations
[DOALOS](https://www.un.org/depts/los/index.htm) repository, per the
[methodology]({mr.METHODOLOGY}). So:

- **An absent coast is an absent declaration**, not an absent legal concept. Every state
  has internal waters landward of its normal baseline in law; this layer only maps the
  water that straight baselines enclose *seaward* of the coastline.
- **The claim, not its acceptance.** Several of the largest polygons here rest on
  baselines that other states formally protest. VLIZ states that it "expresses no opinion
  about the legal state neither of any country, territory or area nor concerning its
  delimitation, frontier or borders" and that the data "has no legal value whatsoever".

{mr.rows_carry(f['iso_ter1_null'])} no `ISO_TER1` code.

{cls}

Largest polygons:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
{big}

By sovereign state, largest total area first:

| `sovereign1` | Polygons | km² |
|---|---:|---:|
{sov}

## Quirks

- **Partial coverage by design.** See above. Do not read "not in internal waters" as "on
  the high side of a baseline".
- **It nests inside the territorial sea and the EEZ polygons.** {mr.EEZ_DEVIATION}
- **The most detailed geometry in the family for its area:** {f['vertex_sum']:,} vertices
  over {f['rows']:,} rows, up to {f['vertex_max']:,} in one. Use the subdivided companion
  for point-in-polygon work.
- **{f['invalid_n']} of {f['source_rows']:,} source rows are not valid geometry.**
  `ST_MakeValid` repaired each one and only the polygonal parts were kept.
- **Geometry is split at the antimeridian already** — {f['parts']:,} polygon parts, of
  which {f['straddling']} straddle it.
- **`AREA_KM2` is VLIZ's figure**, not measured here; an equal-area measurement of the
  same geometry differs by {f['area_agreement']}, and
  {mr.rows_carry(f['zero_area'])} a value that rounds to 0.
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
    return f"""# Agent guide: Internal waters (Marine Regions v4)

{f['rows']:,} MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `mrgid` | The polygon's Marine Regions identifier. Unique, never null, resolvable at `{mr.GAZETTEER}<mrgid>`. |
| `mrgid_eez` | MRGID of the containing EEZ; join to `marineregions-eez.mrgid`. Populated on {f['eez_rows']:,} of {f['rows']:,} rows. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of territory and sovereign. `iso3` is null on {f['iso_ter1_null']:,} rows. |

## Quirks a query will hit

- **Coverage is partial and that is meaningful.** {f['sovereign_n']:,} sovereign states
  only. A position that matches nothing here is not necessarily outside anyone's internal
  waters; it is outside the straight-baseline enclosures VLIZ holds.
- **This is the innermost zone: a match here also matches the territorial sea and the
  EEZ polygon.** {mr.EEZ_DEVIATION} Use the precedence {mr.PRECEDENCE} and take the
  innermost.
- **Use the subdivided companion for point-in-polygon joins.** {f['vertex_sum']:,}
  vertices in the full file, up to {f['vertex_max']:,} in one row; `{SUBDIV.name}` holds
  {f['sub']['pieces']:,} pieces of at most {f['sub']['max_vertices_requested']} vertices
  with the same keys, repeated per piece — `DISTINCT` or `GROUP BY` after joining.
- **`area_km2` is 0 on {f['zero_area']:,} of {f['rows']:,} rows** (rounding, not
  emptiness). Use
  `ST_Area` on an equal-area projection if you need a real number.
- **`pol_type` is constant** (`{f['pol_types'][0][0]}`): do not filter on it.
- **One sovereign, several rows**, keyed on territory: {", ".join(f"{s} ({n})" for s, n in f['multi_row_sov']) or "no repeats in this release"}.

## Recipes (every one run against this build)

Is this vessel in somebody's internal waters, where innocent passage does not apply?

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (316000000, -95.00, 73.50),   -- Canadian Arctic archipelago
    (257000000, 5.60, 61.90),     -- a Norwegian fjord mouth
    (273000000, 37.00, 44.60),    -- Sea of Azov approaches
    (525000000, 112.00, -5.60))   -- Java Sea
SELECT v.mmsi, w.geoname, w.sovereign1, w.sovereign_iso3, w.area_km2, w.mrgid
FROM vessels v
JOIN read_parquet('{sub_url}') w
  ON ST_Intersects(w.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

The largest straight-baseline enclosures, with a measured area beside VLIZ's:

```sql
SELECT geoname, sovereign1, area_km2 AS vliz_km2,
       round(ST_Area(ST_Transform(geometry, 'OGC:CRS84',
             '+proj=cea +lat_ts=30 +datum=WGS84 +units=m')) / 1e6) AS measured_km2
FROM read_parquet('{url}')
ORDER BY area_km2 DESC LIMIT 10;
```

Which states hold internal waters, and how much:

```sql
SELECT sovereign1, sovereign_iso3, count(*) AS polygons, sum(area_km2) AS km2
FROM read_parquet('{url}')
GROUP BY 1, 2 ORDER BY km2 DESC LIMIT 12;
```

Rows whose published area rounds to zero, the caveat above:

```sql
SELECT geoname, sovereign1, area_km2, vertex_count
FROM read_parquet('{url}')
WHERE area_km2 = 0
ORDER BY vertex_count DESC;
```

## How this file was built

`tools/collections/build_marineregions-internal-waters.py` fetches the WFS layer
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
        ID, title="Internal Waters, Marine Regions v4", description=description(f),
        keywords=["maritime zones", "internal waters", "straight baselines", "UNCLOS",
                  "law of the sea", "maritime boundaries", "sovereignty", "Marine Regions",
                  "VLIZ", "MRGID", "polygons", "global"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        bbox=f["bbox"], temporal=("2023-10-25T00:00:00Z", "2023-10-25T00:00:00Z"),
        row_count=f["rows"], parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "Internal waters, subdivided for point-in-polygon joins",
                   f"The same polygons cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, keys repeated per piece.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "internal_waters",
                      "maritime:subdivided_pieces": f["sub"]["pieces"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
