#!/usr/bin/env python3
"""Build the `maritime-zones/marineregions-eez` collection end to end.

    python3 tools/collections/build_marineregions-eez.py [--refresh]

Reads the VLIZ Marine Regions WFS layer `MarineRegions:eez` (Exclusive Economic Zones,
200 NM, version 12, 2023) into sources/marine-regions/eez.json and writes

  staging/publish/maritime-zones/marineregions-eez/
      marineregions-eez.parquet
      marineregions-eez-subdivided.parquet
      marineregions-eez.pmtiles
  catalog/maritime-zones/marineregions-eez/{collection.json,README.md,AGENTS.md,styles/*.json}

**The three files in staging/ are not published.** VLIZ asks that its products not be
made downloadable elsewhere and has not yet been asked about a derivative, so
collection.json carries no data asset. See the HELD_ASSETS block at the top of
tools/mrcommon.py and docs/HANDOFF.md open decision 1.

Column meanings come from VLIZ's own attribute table
(https://marineregions.org/eezattribute.php); every number in the documentation is
computed here.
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

ID = "marineregions-eez"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = mr.PALETTE[ID]
ATTRIBUTION = mr.ATTRIBUTION
RELATED = ["marineregions-territorial-sea-12nm", "marineregions-contiguous-zone-24nm",
           "marineregions-internal-waters", "marineregions-archipelagic-waters",
           "marineregions-high-seas", "marineregions-eez-boundaries"]

# Verified against the built file before these styles were written:
#   SELECT pol_type, count(*) FROM read_parquet(...) GROUP BY 1
#   -> 200NM 229, Overlapping claim 35, Joint regime 21
POL_COLORS = [("200NM", ANCHOR), ("Overlapping claim", mr.DISPUTE_RED),
              ("Joint regime", "#c98a1d")]
# Settled vs contested, the two-class reading. Both branches occur (229 / 56).
CONTEST_COLORS = [("200NM", ANCHOR), ("Overlapping claim", mr.DISPUTE_RED),
                  ("Joint regime", mr.DISPUTE_RED)]
# Ten steps from deep indigo to pale violet, for the capped sovereign legend. Assigned
# in descending total-area order, so the mapping is stable across rebuilds.
GROUP_RAMP = ["#241a52", "#352a74", "#453891", "#5648a8", "#6a5cbb",
              "#7f72c8", "#9389d4", "#a79be0", "#bcb2ea", "#8e7ab0"]
AREA_BANDS = [(10_000, "#3b2f7d"), (100_000, "#5a4bab"), (500_000, "#8e80cf"),
              (2_000_000, "#c2b8ec")]
VERTEX_BANDS = [(2_000, "#4b3f91"), (20_000, "#7a6cc0"), (100_000, "#b3a7e2")]

STYLES = [
    {"file": "polygon-type.json", "default": True, "title": "Type of claim (POL_TYPE)",
     "description": "Indigo for a settled 200 NM zone, crimson for an overlapping claim, amber for "
                    "a joint regime. VLIZ's own `POL_TYPE`, and the first thing to read: an "
                    "overlapping claim means two or more states claim the same water, so a vessel "
                    "position there matches more than one row."},
    {"file": "contested.json", "default": False, "title": "Settled or contested",
     "description": "The same column read as two classes: indigo where one state's 200 NM claim "
                    "stands alone, crimson where the area is an overlapping claim or a joint "
                    "regime. Crimson is reserved catalog-wide for maritime security; it is "
                    "borrowed here because a contested boundary is the one thing on this map a "
                    "reader must not miss."},
    {"file": "sovereign.json", "default": False, "title": "Sovereign state (nine largest, rest grouped)",
     "description": "One indigo step per sovereign for the nine states with the most EEZ area in "
                    "this file, pale violet for everything else. `SOVEREIGN1` has about 150 "
                    "distinct values, which would make a legend no one can read, so this styles "
                    "the derived `sovereign_group` column instead. Use `sovereign1` for analysis."},
    {"file": "area.json", "default": False, "title": "Zone area (km²)",
     "description": "Five dark-to-light indigo bands on VLIZ's `AREA_KM2`: under 10 000 km², "
                    "10 000-99 999, 100 000-499 999, 500 000-1 999 999, and 2 million km² and "
                    "over. Shows how much of the world's EEZ area sits in a handful of Pacific "
                    "and Southern Ocean zones."},
    {"file": "outline-complexity.json", "default": False,
     "title": "Outline complexity (vertices per zone)",
     "description": "Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, "
                    "20 000-99 999, and 100 000 or more. A quality-control read, and the argument "
                    "for the subdivided companion file: the heaviest outlines here carry hundreds "
                    "of thousands of vertices."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every zone in one low-opacity indigo with a crisper outline, for use as a "
                    "backdrop under vessel tracks or another collection. No legend, by design."},
]

TILE_PROPS = ["mrgid", "geoname", "zone_kind", "pol_type", "territory1", "iso_ter1", "iso3",
              "sovereign1", "iso_sov1", "sovereign_iso3", "sovereign_group", "territory_class",
              "claimant_count", "area_km2", "vertex_count"]


def log(msg):
    mc.log(ID, msg)


def build_parquet() -> dict:
    c = mr.con()
    src = mr.fetch(ID, force=ARGS.refresh)
    OUT.mkdir(parents=True, exist_ok=True)
    mr.write_geoparquet(c, mr.zone_select(ID, src, second_third=True), PARQUET, cid=ID, tmp=TMP)
    dl = mr.dateline_check(c, PARQUET)
    log(f"antimeridian: {dl['parts']:,} parts, {dl['straddling']} straddling, "
        f"{dl['circumpolar']} circumpolar")
    if dl["straddling"]:
        raise SystemExit(f"{ID}: {dl['straddling']} geometry part(s) straddle the antimeridian; "
                         "the source was expected to be split there")
    sub = mr.subdivide(c, PARQUET, SUBDIV, cid=ID, tmp=TMP,
                       key_cols=["mrgid", "geoname", "zone_kind", "pol_type", "territory1",
                                 "iso_ter1", "sovereign1", "iso_sov1", "iso3", "sovereign_iso3",
                                 "area_km2"])
    eunat.check_columns(PARQUET, [n for n, _, _ in mr.zone_columns(ID, second_third=True)
                                  if n not in ("geometry", "bbox")])
    return {"dateline": dl, "sub": sub}


def build_tiles() -> dict:
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID,
                    name="Exclusive Economic Zones (200 NM), Marine Regions v12",
                    description="EEZ polygons of the world, version 12, from the VLIZ Maritime "
                                "Boundaries Geodatabase",
                    attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="8",
                    extra=["--min-zoom", "0"], memory="3000MB")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes {mr.tile_note(t)}")
    return t


def write_styles(f) -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    P = eunat.poly_layers
    groups = [g for g, _, _ in f["groups"]]
    group_colors = list(zip(groups, GROUP_RAMP[:len(groups)]))
    s = {
        "polygon-type.json": doc("EEZ by type of claim", P(ID, match("pol_type", POL_COLORS),
                                                           layer_id="pol-type", opacity=0.8)),
        "contested.json": doc("EEZ, settled or contested",
                              P(ID, match("pol_type", CONTEST_COLORS), layer_id="contested",
                                opacity=0.8)),
        "sovereign.json": doc("EEZ by sovereign state",
                              P(ID, match("sovereign_group", group_colors, fallback=LIGHT),
                                layer_id="sovereign", opacity=0.8)),
        "area.json": doc("EEZ by area", P(ID, step("area_km2", DARK, AREA_BANDS),
                                          layer_id="area", opacity=0.85)),
        "outline-complexity.json": doc("EEZ by outline complexity",
                                       P(ID, step("vertex_count", "#2b2358", VERTEX_BANDS),
                                         layer_id="vertices", opacity=0.85)),
        "monochrome.json": doc("EEZ, plain overlay",
                               P(ID, ANCHOR, layer_id="plain", opacity=0.35,
                                 line_width=["interpolate", ["linear"], ["zoom"], 0, 0.5, 6, 1.0,
                                             12, 1.8])),
    }
    write_style_files(CDIR, s)
    log(f"{len(s)} styles; sovereign legend has {len(group_colors)} classes")


def facts(built) -> dict:
    c = mr.con()
    f = mr.zone_facts(c, PARQUET, mr.source_root() / "eez.json", second_third=True)
    f["straddling"] = built["dateline"]["straddling"]
    f["parts"] = built["dateline"]["parts"]
    f["circumpolar"] = built["dateline"]["circumpolar"]
    f["sub"] = built["sub"]
    f["hits"] = mr.hits(mr.layer(ID)["typename"])
    f["multi"] = c.execute(
        f"SELECT count(*), max(claimant_count) FROM read_parquet('{PARQUET.as_posix()}') "
        "WHERE claimant_count > 1").fetchone()
    f["disputed"] = c.execute(
        f"""SELECT geoname, sovereign1, sovereign2, sovereign3, area_km2
            FROM read_parquet('{PARQUET.as_posix()}')
            WHERE pol_type <> '200NM' ORDER BY area_km2 DESC LIMIT 10""").fetchall()
    return f


def description(f) -> str:
    held = mr.held_sentence()
    return (
        f"{held}\n\n"
        f"The {f['rows']:,} Exclusive Economic Zone polygons of the world, version 12 of the "
        f"[Marine Regions]({mr.DOWNLOADS}) Maritime Boundaries Geodatabase, published by the "
        "[Flanders Marine Institute (VLIZ)](https://www.marineregions.org/). One row is one zone, "
        f"keyed on its [MRGID]({mr.GAZETTEER}) and named in `geoname`; "
        f"{dict(f['pol_types']).get('200NM', 0):,} are ordinary 200 nautical mile claims, "
        f"{dict(f['pol_types']).get('Overlapping claim', 0):,} are overlapping claims and "
        f"{dict(f['pol_types']).get('Joint regime', 0):,} are joint regimes, so a vessel position "
        "in a contested area matches several rows and the reader has to decide which label to "
        "keep.\n\n"
        f"VLIZ computes these zones from baselines rather than from a treaty text: {mr.EEZ_DEVIATION} "
        f"Zones therefore nest, and a label should be taken from the innermost match outwards "
        f"({mr.PRECEDENCE}) using this catalog's "
        "[territorial sea](../marineregions-territorial-sea-12nm/README.md), "
        "[contiguous zone](../marineregions-contiguous-zone-24nm/README.md), "
        "[internal waters](../marineregions-internal-waters/README.md) and "
        "[archipelagic waters](../marineregions-archipelagic-waters/README.md) collections. The "
        "lines between the polygons are "
        "[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md); everything "
        "outside every zone is [marineregions-high-seas](../marineregions-high-seas/README.md).\n\n"
        f"These are the catalog's largest polygons: {f['vertex_sum']:,} vertices in all and "
        f"{f['vertex_max']:,} in the heaviest row, which is why a `-subdivided` companion of "
        f"{f['sub']['pieces']:,} pieces of at most {f['sub']['max_vertices_requested']} vertices is "
        "built alongside the full-resolution file. Join keys, caveats and tested DuckDB recipes "
        "are in the [agent guide](AGENTS.md). "
        f"{mr.TERMS_WORDS}"
    )


def readme_body(f, tiles) -> str:
    pol = eunat.md_table([(k, v) for k, v in f["pol_types"]], ("`pol_type`", "Rows"))
    big = "\n".join(f"| {a} | {b} | {c or ''} | {d or ''} | {e:,} | {g:,} |"
                    for a, b, c, d, e, g in f["largest"])
    disputed = "\n".join(f"| {a} | {b or ''} | {c or ''} | {d or ''} | {e:,} |"
                         for a, b, c, d, e in f["disputed"])
    sov = "\n".join(f"| {a} | {b:,} | {c:,} |" for a, b, c in f["top_sovereign"])
    return f"""
{mr.held_block(ID)}

## What a row is

One Exclusive Economic Zone polygon as VLIZ delineates it. {f['rows']:,} rows, all
{f['with_geom']:,} with geometry, all {f['rows']:,} tiled; `mrgid` is unique and never
null. The WFS reported `numberMatched` = {f['hits']:,} for layer
`{mr.layer(ID)['typename']}` at build time, and {f['source_rows']:,} features were read,
so nothing was dropped.

VLIZ defines the product as:

> {mr.layer(ID)['definition']}

and the layer as:

> {mr.layer(ID)['abstract']}

### The deviation that matters most

> {mr.EEZ_DEVIATION}

So these polygons are **not** the UNCLOS EEZ. They run from the baseline out to 200 NM
and include the three zones VLIZ names — the archipelagic waters, the internal waters and
the territorial seas — which means the contiguous zone falls inside them as well, because
it lies between 12 and 24 NM. A position in a Norwegian fjord is inside the Norwegian
EEZ polygon *and* inside the internal-waters polygon. Apply precedence
({mr.PRECEDENCE}) rather than treating a match here as "in the EEZ, and nothing else";
the [agent guide](AGENTS.md) has the query.

## Types of claim

{pol}

{f['multi'][0]:,} rows name more than one claimant (`claimant_count` up to
{f['multi'][1]}): VLIZ fills `SOVEREIGN2` on {f['sovereign2_n']:,} rows and `SOVEREIGN3`
on {f['sovereign3_n']:,}. The largest contested areas:

| `geoname` | `sovereign1` | `sovereign2` | `sovereign3` | km² |
|---|---|---|---|---:|
{disputed}

A point-in-polygon join inside one of these areas returns every claimant's row. That is
the data being honest, not a defect: aggregate, or pick by a rule you can defend. VLIZ
states plainly that it "expresses no opinion about the legal state neither of any
country, territory or area nor concerning its delimitation, frontier or borders".

## Coverage

{f['sovereign_n']:,} distinct values of `sovereign1`, {f['rows']:,} zones,
{f['area_sum']:,} km² in total by VLIZ's own `AREA_KM2`. Areas run from
{f['area_min']:,} to {f['area_max']:,} km² (median {f['area_median']:,.0f}).
{f['iso_ter1_null']:,} rows have no `ISO_TER1` code and {f['un_ter1_null']:,} no UN M49
code, almost all of them contested or jointly claimed areas that no ISO list names.

Largest zones:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
{big}

By sovereign state, largest total area first:

| `sovereign1` | Zones | km² |
|---|---:|---:|
{sov}

## Quirks

- **Zones overlap, by construction.** See the deviation above and the contested areas
  table. Never assume one row per position.
- **The polygons are enormous.** {f['vertex_sum']:,} vertices, up to {f['vertex_max']:,}
  in a single row. The full-resolution file is the default; use
  `{SUBDIV.name}` ({f['sub']['pieces']:,} pieces, mean
  {f['sub']['mean_vertices']} vertices) for point-in-polygon work.
- **{f['invalid_n']} of {f['rows']:,} source rows are not valid geometry** (ring
  self-intersections). `ST_MakeValid` repaired every one; on the few rows where it
  returned a mixed collection, the zero-area line and point fragments were dropped and
  the total planar area was unchanged.
- **Geometry is split at the antimeridian already.** {f['parts']:,} polygon parts, of
  which {f['straddling']} straddle it: VLIZ's standard variant cuts Russia, the United
  States (Alaska and Hawaii), New Zealand, Fiji, Tuvalu and Kiribati at ±180°. This
  catalog reads that variant, never the `_0_360` one.
- **`AREA_KM2` is the producer's number**, not one measured here, and VLIZ does not say
  how it was computed; an equal-area measurement of the same geometry differs by
  {f['area_agreement']}.
- **Not for navigation or for law.** VLIZ: {mr.TERMS_WORDS}

## Fixing the data

Corrections go to the producer, not to this mirror: VLIZ takes them at
[{mr.CONTACT}](mailto:{mr.CONTACT}) and on its public issue tracker,
[vlizBE/marineregions-issues]({mr.ISSUES}).

## Further reading

- [Marine Regions downloads]({mr.DOWNLOADS}) — the producer's own files, and the form
- [Maritime Boundaries methodology]({mr.METHODOLOGY}) — baselines, median lines, connection lines
- [Attribute table]({mr.DICT_ATTR}) — the data dictionary every column description here cites
- [Line types]({mr.DICT_LINE}) — for the companion boundary collection
- [Licence, terms of use and citation]({mr.DISCLAIMER})
- [MRGID in the Marine Regions gazetteer](https://www.marineregions.org/mrgid.php)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/marine-regions.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    files = [(PARQUET.name, PARQUET.stat().st_size, f["rows"]),
             (SUBDIV.name, SUBDIV.stat().st_size, f["sub"]["pieces"]),
             (PMTILES.name, PMTILES.stat().st_size, None)]
    return f"""# Agent guide: Exclusive Economic Zones (Marine Regions v12)

{f['rows']:,} MultiPolygon rows, all with geometry. GeoParquet 2.0 (Parquet-native
`GEOMETRY` logical type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted,
zstd. CC BY 4.0: attribute VLIZ.
{mr.held_agents_block(ID, files)}

## Keys

| Column | Use |
|---|---|
| `mrgid` | The zone's Marine Regions identifier. Unique, never null, resolvable at `{mr.GAZETTEER}<mrgid>`. The key to join on. |
| `mrgid_eez` | Equal to `mrgid` on {f['mrgid_eq']:,} of {f['rows']:,} rows in this layer; it is the column the 12 NM, 24 NM, internal-waters and archipelagic-waters collections use to point *at* this one. |
| `iso3`, `sovereign_iso3` | ISO 3166-1 alpha-3 of the territory and of the sovereign state. `iso3` is null on {f['iso_ter1_null']:,} rows. |
| `mrgid_ter1`, `mrgid_sov1` | Gazetteer ids of the territory and the sovereign, for joining to other Marine Regions products. |

## Quirks a query will hit

- **A position can match several rows.** {dict(f['pol_types']).get('Overlapping claim', 0):,}
  overlapping claims and {dict(f['pol_types']).get('Joint regime', 0):,} joint regimes
  overlap their neighbours. `claimant_count > 1` on {f['multi'][0]:,} rows.
- **These polygons include the inner zones.** {mr.EEZ_DEVIATION} Use the precedence
  {mr.PRECEDENCE} across the sibling collections, not this one alone.
- **Use the subdivided companion for point-in-polygon joins.** The full file has
  {f['vertex_sum']:,} vertices; `{SUBDIV.name}` has {f['sub']['pieces']:,} pieces of at most
  {f['sub']['max_vertices_requested']} vertices with the same keys, so a bbox filter
  actually prunes. The companion repeats a zone's keys once per piece: `DISTINCT` or
  `GROUP BY` the key after a join.
- **`sovereign_group` is for legends only.** It collapses {f['sovereign_n']:,} sovereigns
  into {f['group_n']} plus `Other`. Analyse on `sovereign1` or `sovereign_iso3`.
- **`area_km2` is VLIZ's figure**, not measured here, and differs from an equal-area
  measurement by {f['area_agreement']}. Compute your own if it matters.
- Zones are split at ±180°, so `ST_XMin`/`ST_XMax` of a row such as Russia span the
  world; filter on parts, not on the row bbox, if that matters to you.

## Recipes (every one run against this build)

Label a vessel position with the zone it is in, the usual join:

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.05, 51.45),      -- off Zeebrugge
    (636092932, 55.10, 25.00),     -- Strait of Hormuz approaches
    (431000000, 141.50, 41.00),    -- off northern Honshu
    (503000000, 151.20, -34.00))   -- off Sydney
SELECT v.mmsi, z.geoname, z.pol_type, z.sovereign1, z.sovereign_iso3, z.mrgid
FROM vessels v
JOIN read_parquet('{sub_url}') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Positions inside a contested area, where more than one state claims the water:

```sql
WITH vessels(mmsi, lon, lat) AS (VALUES (412000000, 115.0, 12.0))
SELECT v.mmsi, count(*) AS claims,
       string_agg(DISTINCT z.sovereign1, ', ') AS claimed_by
FROM vessels v
JOIN read_parquet('{sub_url}') z
  ON ST_Intersects(z.geometry, ST_Point(v.lon, v.lat))
GROUP BY 1;
```

The zones of one sovereign state, largest first:

```sql
SELECT geoname, mrgid, pol_type, iso_ter1, area_km2
FROM read_parquet('{url}')
WHERE sovereign_iso3 = 'FRA'
ORDER BY area_km2 DESC;
```

How much of the world's EEZ area is contested:

```sql
SELECT pol_type, count(*) AS zones, sum(area_km2) AS km2,
       round(100.0 * sum(area_km2) / (SELECT sum(area_km2) FROM read_parquet('{url}')), 1) AS pct
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY km2 DESC;
```

Check the subdivided companion against the full file, which is how the build verifies it:

```sql
SELECT (SELECT count(DISTINCT mrgid) FROM read_parquet('{sub_url}')) AS zones_in_companion,
       (SELECT count(*) FROM read_parquet('{url}')) AS rows_in_full,
       (SELECT max(vertex_count) FROM read_parquet('{sub_url}')) AS max_piece_vertices;
```

## How this file was built

`tools/collections/build_marineregions-eez.py` fetches the WFS layer
`{mr.layer(ID)['typename']}` as GeoJSON (`outputFormat=application/json`,
`srsName=EPSG:4326`; `OGR_GEOJSON_MAX_OBJ_SIZE=0`, because the Russian EEZ feature is
over GDAL's default per-feature size limit), repairs geometry with `ST_MakeValid` and
keeps the polygonal parts, derives `zone_kind`, `iso3`, `sovereign_iso3`,
`territory_class`, `sovereign_group`, `claimant_count` and `vertex_count`, then runs

```
gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd
```

as the last writer, because GDAL 3.10 cannot write the Parquet-native geometry type. The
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
    built = build_parquet()
    tiles = build_tiles()
    f = facts(built)
    write_styles(f)
    cols = mr.zone_column_docs(
        ID, f, second_third=True,
        mrgid_eez_note=(f"In this layer it is the same value as `mrgid` on {f['mrgid_eq']:,} of "
                        f"{f['rows']:,} rows, because the polygon *is* the EEZ. It is the column "
                        "the territorial-sea, contiguous-zone, internal-waters and "
                        "archipelagic-waters collections use to point at this one."))
    mr.finish(
        ID, title="Exclusive Economic Zones (200 NM), Marine Regions v12",
        description=description(f),
        keywords=["maritime zones", "exclusive economic zone", "EEZ", "UNCLOS", "law of the sea",
                  "maritime boundaries", "sovereignty", "Marine Regions", "VLIZ", "MRGID",
                  "polygons", "global"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        bbox=f["bbox"], temporal=("2023-10-25T00:00:00Z", "2023-10-25T00:00:00Z"),
        row_count=f["rows"], parquet=PARQUET, pmtiles=PMTILES, related=RELATED,
        companion=(SUBDIV, "Exclusive Economic Zones, subdivided for point-in-polygon joins",
                   f"The same zones cut into {f['sub']['pieces']:,} pieces of at most "
                   f"{f['sub']['max_vertices_requested']} vertices, keys repeated per piece.",
                   f["sub"]["pieces"]),
        extra_fields={"maritime:zone_kind": "eez",
                      "maritime:subdivided_pieces": f["sub"]["pieces"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
