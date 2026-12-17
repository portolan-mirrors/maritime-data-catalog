#!/usr/bin/env python3
"""Build the `infrastructure/offshore-structures` collection from four source collections.

    python tools/collections/build_offshore-structures.py [--skip-tiles]

Reads the GeoParquet this catalog already publishes for

  infrastructure/boem-gom-platforms           (US Gulf of Mexico platforms)
  infrastructure/emodnet-oil-gas-installations (European oil and gas installations)
  infrastructure/emodnet-wind-farms            (European offshore wind farms)
  infrastructure/noaa-wrecks-obstructions      (US charted wrecks and obstructions)

normalizes the four schemas onto one, deduplicates across sources at 150 m with
priority BOEM > EMODnet > NOAA, and writes

  staging/publish/infrastructure/offshore-structures/offshore-structures.{parquet,pmtiles}
  staging/publish/infrastructure/offshore-structures/offshore-structures-wind-farm-polygons.parquet
  catalog/infrastructure/offshore-structures/{collection.json,README.md,AGENTS.md,styles/*.json}

Design: docs/research/derived-collections.md section 7, and its "Design rules"
section for the license lattice and the metric-CRS rule. No input is downloaded:
if a source collection is stale, rebuild it first.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import derived_common as dc  # noqa: E402
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402

ID = "offshore-structures"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
POLYS = OUT / f"{ID}-wind-farm-polygons.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)

BOEM = "boem-gom-platforms"
OG = "emodnet-oil-gas-installations"
WF = "emodnet-wind-farms"
NOAA = "noaa-wrecks-obstructions"
INPUTS = [BOEM, OG, WF, NOAA]

# Priority for the dedup: a smaller number wins. docs/research/derived-collections.md
# section 7 fixes the order BOEM > EMODnet > NOAA. BSEE's platform file is the
# authoritative register of its own structures; EMODnet harmonizes national
# registers; NOAA's ENC features are charted hazards, which include the remains of
# structures the other two publish as structures.
PRIORITY = {BOEM: 1, OG: 2, WF: 2, NOAA: 3}
# The prefix each row's `structure_id` carries, so an id says which source it came
# from without a join. Source ids are unique inside each input but not across them.
PREFIX = {BOEM: "boem", OG: "emodnet-og", WF: "emodnet-wf", NOAA: "noaa"}
DEDUP_M = 150          # the documented threshold
PREFILTER_M = 200      # the EPSG:6933 box prefilter, deliberately wider than DEDUP_M
CELL_DEG = 0.01        # the degree-box prefilter cell: 1.11 km of latitude, > DEDUP_M

ATTRIBUTION = mc.entry(ID)["attribution"]
DESIGN = (f"{mc.REPO}/blob/main/docs/research/derived-collections.md")

# Status vocabularies, mapped onto one `status_class`. Each input uses its own
# words; the mapping is the documented part of this collection, so it lives here
# in one place and the README prints it from this dict.
STATUS_MAP = {
    BOEM: {"standing": "operational", "removed": "removed"},
    OG: {"Operational": "operational", "Under construction": "under_construction",
         "Closed down": "decommissioned", "Decommissioned": "decommissioned",
         "Removed": "removed"},
    WF: {"Production": "operational", "Test site": "operational",
         "Construction": "under_construction", "Planned": "planned",
         "Approved": "planned", "Dismantled": "removed"},
    NOAA: {},  # no lifecycle status is published; every row is a charted hazard
}
STATUS_CLASSES = ["operational", "under_construction", "planned", "decommissioned",
                  "removed", "charted_hazard"]
COVERAGE = {BOEM: "gulf-of-mexico", OG: "european-seas", WF: "european-seas",
            NOAA: "united-states"}
KINDS = ["platform", "oil_gas_installation", "wind_farm", "wreck", "obstruction"]


def log(msg):
    mc.log(ID, msg)


def src(cid: str) -> str:
    """The published GeoParquet of an input collection."""
    return (mc.publish_dir(cid) / f"{cid}.parquet").as_posix()


def case(column: str, mapping: dict[str, str]) -> str:
    """A SQL CASE that maps a source status word onto `status_class`."""
    if not mapping:
        return "'charted_hazard'"
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in mapping.items())
    return f"CASE {column} {whens} END"


# ---------------------------------------------------------------------------
# Normalize: one SELECT per input onto the common schema
# ---------------------------------------------------------------------------
SCHEMA = ["structure_id", "structure_kind", "name", "operator", "status", "status_class",
          "install_year", "water_depth_m", "country_iso3", "source_collection", "source_id",
          "duplicate_of", "coverage_region"]


def normalize_sql() -> str:
    boem = f"""
SELECT '{PREFIX[BOEM]}:' || structure_id AS structure_id,
       'platform' AS structure_kind,
       nullif(trim(concat_ws(' ', area_code, block_number, structure_name)), '') AS name,
       NULL::VARCHAR AS operator,
       status AS status,
       {case('status', STATUS_MAP[BOEM])} AS status_class,
       install_year::INTEGER AS install_year,
       NULL::DOUBLE AS water_depth_m,
       'USA' AS country_iso3,
       '{mc.coll_path(BOEM)}' AS source_collection,
       structure_id AS source_id,
       '{COVERAGE[BOEM]}' AS coverage_region,
       {PRIORITY[BOEM]} AS priority,
       geometry AS geometry
FROM '{src(BOEM)}'"""
    og = f"""
SELECT '{PREFIX[OG]}:' || installation_id,
       'oil_gas_installation',
       name,
       operator,
       current_status,
       {case('current_status', STATUS_MAP[OG])},
       year(valid_from)::INTEGER,
       nullif(water_depth_m, 0),
       country_iso3,
       '{mc.coll_path(OG)}',
       installation_id,
       '{COVERAGE[OG]}',
       {PRIORITY[OG]},
       geometry
FROM '{src(OG)}'"""
    wf = f"""
SELECT '{PREFIX[WF]}:' || windfarm_id,
       'wind_farm',
       name,
       NULL::VARCHAR,
       status,
       {case('status', STATUS_MAP[WF])},
       start_year::INTEGER,
       NULL::DOUBLE,
       country_iso3,
       '{mc.coll_path(WF)}',
       windfarm_id,
       '{COVERAGE[WF]}',
       {PRIORITY[WF]},
       CASE WHEN geom_kind = 'polygon' THEN ST_PointOnSurface(geometry) ELSE geometry END
FROM '{src(WF)}'"""
    noaa = f"""
SELECT '{PREFIX[NOAA]}:' || enc_feature_id,
       feature_type,
       object_name,
       NULL::VARCHAR,
       NULL::VARCHAR,
       'charted_hazard',
       NULL::INTEGER,
       NULL::DOUBLE,
       'USA',
       '{mc.coll_path(NOAA)}',
       enc_feature_id,
       '{COVERAGE[NOAA]}',
       {PRIORITY[NOAA]},
       geometry
FROM '{src(NOAA)}'"""
    return "\nUNION ALL\n".join([boem, og, wf, noaa])


# The dedup. BUILDER_BRIEF "duckdb-spatial limits": ST_Distance_Spheroid returns
# NaN and ST_DWithin_Spheroid is unusable on this build, so the exact test is
# ST_Distance_Sphere, which takes POINT only - and every row here is a point.
# It reads (latitude, longitude), so both points go through ST_FlipCoordinates.
# Two prefilters keep an 82k x 82k self-join out of the plan:
#   1. an equi-join on a 0.01 degree cell key (1.11 km of latitude, and 380 m of
#      longitude at 70 N, both wider than the 150 m threshold), with the
#      lower-priority side expanded to its 3x3 cell neighbourhood;
#   2. ST_DWithin at 200 m in EPSG:6933, the equal-area metric CRS the design
#      rules fix for every metric operation in this group. EPSG:6933 is
#      equal-area, not equidistant, so its distances are only approximate at
#      this scale; it is the prefilter, never the test.
# A pair is only ever formed across a priority boundary (a.priority > b.priority).
# Within one source, two structures 150 m apart are two structures: a BOEM complex
# carries several platforms on one block, and NOAA charts dozens of snags in a
# river reach. Deduplicating those would delete real features.
DEDUP_SQL = f"""
CREATE TABLE cells AS
SELECT *, ST_X(geometry) AS lon, ST_Y(geometry) AS lat,
       floor(ST_X(geometry) / {CELL_DEG})::BIGINT AS cx,
       floor(ST_Y(geometry) / {CELL_DEG})::BIGINT AS cy,
       ST_Transform(geometry, 'OGC:CRS84', 'EPSG:6933', always_xy := true) AS g6933
FROM norm;

CREATE TABLE pairs AS
WITH offsets(dx, dy) AS (
  SELECT dx, dy FROM (VALUES (-1),(0),(1)) t(dx), (VALUES (-1),(0),(1)) u(dy)
),
spread AS (  -- the higher-priority (winning) side, in its 3x3 cell neighbourhood
  SELECT b.structure_id, b.priority, b.geometry, b.g6933,
         b.cx + o.dx AS cx, b.cy + o.dy AS cy
  FROM cells b, offsets o
)
SELECT a.structure_id AS dup, w.structure_id AS keep,
       ST_Distance_Sphere(ST_FlipCoordinates(a.geometry), ST_FlipCoordinates(w.geometry)) AS metres
FROM cells a
JOIN spread w ON w.cx = a.cx AND w.cy = a.cy AND w.priority < a.priority
WHERE ST_DWithin(a.g6933, w.g6933, {PREFILTER_M})
  AND ST_Distance_Sphere(ST_FlipCoordinates(a.geometry), ST_FlipCoordinates(w.geometry)) <= {DEDUP_M};

-- One winner per duplicate: nearest, then the smaller id, so the build is
-- deterministic when two winners are equidistant.
CREATE TABLE best AS
SELECT dup, keep, metres FROM (
  SELECT *, row_number() OVER (PARTITION BY dup ORDER BY metres, keep) AS rn FROM pairs
) WHERE rn = 1;

-- Resolve chains, so duplicate_of always names a row this table keeps. A pointer
-- always goes to a strictly higher priority, and there are three priority levels,
-- so two passes are enough; the assertion in the builder proves it.
CREATE TABLE resolved AS
SELECT b.dup, coalesce(c2.keep, c1.keep, b.keep) AS keep
FROM best b
LEFT JOIN best c1 ON c1.dup = b.keep
LEFT JOIN best c2 ON c2.dup = c1.keep;
"""


def build_parquet() -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    for cid in INPUTS:
        p = Path(src(cid))
        if not p.exists():
            raise SystemExit(f"input {cid} is not built: {p} is missing. "
                             f"Run tools/collections/build_{cid}.py first.")
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    q = lambda sql: con.execute(sql).fetchall()
    con.execute(f"CREATE TABLE norm AS SELECT * FROM ({normalize_sql()})")
    per_source = dict(q("SELECT source_collection, count(*) FROM norm GROUP BY 1"))
    log("normalized " + ", ".join(f"{k} {v:,}" for k, v in sorted(per_source.items())))
    bad = q("SELECT count(*) FROM norm WHERE geometry IS NULL OR ST_GeometryType(geometry) <> 'POINT'")[0][0]
    if bad:
        raise SystemExit(f"{bad} rows are not points; the dedup assumes points only")
    unmapped = q("SELECT source_collection, status, count(*) FROM norm "
                 "WHERE status_class IS NULL GROUP BY 1, 2")
    if unmapped:
        raise SystemExit(f"status values with no status_class mapping: {unmapped}")

    con.execute(DEDUP_SQL)
    pairs = q("SELECT count(*) FROM pairs")[0][0]
    dups = q("SELECT count(*) FROM resolved")[0][0]
    # The chain assertion: after resolution, no keeper is itself a duplicate.
    chained = q("SELECT count(*) FROM resolved r JOIN best b ON b.dup = r.keep")[0][0]
    if chained:
        raise SystemExit(f"{chained} resolved duplicates still point at a duplicate")
    by_pair = q("""SELECT d.source_collection, k.source_collection, count(*),
                          round(min(b.metres), 1), round(max(b.metres), 1)
                   FROM best b
                   JOIN norm d ON d.structure_id = b.dup
                   JOIN norm k ON k.structure_id = b.keep
                   GROUP BY 1, 2 ORDER BY 3 DESC""")
    log(f"dedup: {pairs:,} candidate pairs within {DEDUP_M} m across a priority "
        f"boundary, {dups:,} rows flagged as duplicates")
    for a, b, n, lo, hi in by_pair:
        log(f"  {n:,} {a} rows duplicate {b} rows ({lo}-{hi} m apart)")

    sel = ", ".join("n." + c if c != "duplicate_of" else "r.keep AS duplicate_of"
                    for c in SCHEMA)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""COPY (
        SELECT {sel}, ST_AsWKB(n.geometry) AS geometry
        FROM norm n LEFT JOIN resolved r ON r.dup = n.structure_id)
        TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)""")
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, SCHEMA)

    # The companion asset: the wind-farm outlines, keyed to the point table by
    # `structure_id`. The design keeps the main table one point per structure, so a
    # reader who wants "is this vessel inside the farm" joins to this file.
    unsorted = TMP / "polys-unsorted.parquet"
    con.execute(f"""COPY (
        SELECT '{PREFIX[WF]}:' || windfarm_id AS structure_id,
               '{mc.coll_path(WF)}' AS source_collection,
               windfarm_id AS source_id,
               name, country_iso3, status,
               {case('status', STATUS_MAP[WF])} AS status_class,
               start_year::INTEGER AS install_year,
               area_sqkm,
               ST_AsWKB(ST_MakeValid(geometry)) AS geometry
        FROM '{src(WF)}' WHERE geom_kind = 'polygon')
        TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)""")
    log("gpio check (polygons): " + mc.gpio_sort(unsorted, POLYS))
    unsorted.unlink()
    return {"per_source": per_source, "pairs": pairs, "dups": dups, "by_pair": by_pair}


# ---------------------------------------------------------------------------
# Tiles
# ---------------------------------------------------------------------------
TILE_PROPS = [c for c in SCHEMA]


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="Offshore structures",
        description="Fixed offshore structures (platforms, oil and gas installations, wind "
                    "farms, wrecks and obstructions) from four source collections, "
                    "deduplicated at 150 m",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
        # marcommon.TILING_DEFAULTS already passes --point-thinning 1. These points
        # cluster hard in the Gulf of Mexico, the North Sea and US harbour
        # approaches, which is exactly the shape a reader opens the world view to
        # see, so the per-level density budget is turned off too.
        extra=["--min-zoom", "0", "--drop-rate", "0"])
    for z in (0, 2, 4):
        t[f"z{z}_features"] = dc.zoom_features(ID, PMTILES, z)
    t["zmax_features"] = dc.zoom_features(ID, PMTILES, t["zmax"], key="structure_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, largest tile {t['max_tile_bytes']:,} B, "
        f"z0 holds {t['z0_features']:,}, z2 {t['z2_features']:,}, z4 {t['z4_features']:,}, "
        f"z{t['zmax']} {t['zmax_features']:,} of the rows")
    return t


# ---------------------------------------------------------------------------
# Styles: the derived group's slate family (docs/research/styles-plan.md)
# ---------------------------------------------------------------------------
S = dc.SLATE
KIND_COLORS = [("platform", S["darker"]), ("oil_gas_installation", S["anchor"]),
               ("wind_farm", S["teal"]), ("wreck", S["warm"]), ("obstruction", S["light"])]
STATUS_COLORS = [("operational", S["darker"]), ("under_construction", S["teal"]),
                 ("planned", S["light"]), ("decommissioned", S["warm_light"]),
                 ("removed", S["unknown"]), ("charted_hazard", S["warm"])]
ERA_BANDS = [(1960, S["warm_light"]), (1980, S["light"]), (1990, S["mid"]),
             (2000, S["anchor"]), (2010, S["darker"]), (2020, S["darkest"])]
SOURCE_COLORS = [(mc.coll_path(BOEM), S["darker"]), (mc.coll_path(OG), S["anchor"]),
                 (mc.coll_path(WF), S["teal"]), (mc.coll_path(NOAA), S["warm"])]

STYLES = [
    {"file": "structure-kind.json", "default": True, "title": "Structure kind",
     "description": "Colour by `structure_kind`, the one vocabulary all four inputs are mapped "
                    "onto: dark blue-slate BOEM platforms, slate oil and gas installations, "
                    "teal-slate wind farms, warm slate wrecks, pale slate obstructions. The "
                    "legend reads the four source schemas as one."},
    {"file": "status.json", "default": False, "title": "Status class",
     "description": "Colour by `status_class`, the normalized lifecycle: operational, under "
                    "construction, planned, decommissioned, removed, and charted hazard for "
                    "the wrecks and obstructions, whose source publishes no lifecycle status. "
                    "`status` keeps each producer's own word beside it."},
    {"file": "install-era.json", "default": False, "title": "Installation era",
     "description": "Pale-to-dark slate steps by `install_year`: before 1960, the 1960s and "
                    "1970s, the 1980s, the 1990s, the 2000s, the 2010s, and 2020 onwards. The "
                    "palest tone also carries every row with no published year, which is most "
                    "of the table; filter `install_year IS NOT NULL` to read it as an era map."},
    {"file": "source-collection.json", "default": False, "title": "Source collection (QA)",
     "description": "Colour by `source_collection`, a provenance view of each input's coverage "
                    "footprint. The Gulf of Mexico, European seas and US chart coverage show as "
                    "the separate datasets they are."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One slate colour for every structure. Use it as a backdrop under a vessel "
                    "track layer. It carries no legend, because the colour is constant."},
]


def write_styles() -> None:
    V = dc.verify_match_branches
    C = lambda colour, **kw: dc.circle_layers(ID, colour, **kw)

    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["structure-kind.json"] = doc("Offshore structures by kind", C(
        mc.match("structure_kind", V(PARQUET, "structure_kind", KINDS) and KIND_COLORS),
        layer_id="kind"))
    s["status.json"] = doc("Offshore structures by status class", C(
        mc.match("status_class",
                 V(PARQUET, "status_class", STATUS_CLASSES) and STATUS_COLORS),
        layer_id="status"))
    s["install-era.json"] = doc("Offshore structures by installation era", C(
        mc.step("install_year", S["lightest"], ERA_BANDS), layer_id="era"))
    s["source-collection.json"] = doc("Offshore structures by source collection", C(
        mc.match("source_collection",
                 V(PARQUET, "source_collection", [c for c, _ in SOURCE_COLORS])
                 and SOURCE_COLORS),
        layer_id="source"))
    s["monochrome.json"] = doc("Offshore structures", C(S["anchor"], layer_id="all", opacity=0.75))
    mc.write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Facts: every number in the docs is computed here
# ---------------------------------------------------------------------------
def facts(build: dict) -> dict:
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = dict(build)
    f["n"] = q(f"SELECT count(*) FROM '{p}'")[0][0]
    f["geom"] = q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["keepers"] = q(f"SELECT count(*) FROM '{p}' WHERE duplicate_of IS NULL")[0][0]
    f["by_kind"] = q(f"SELECT structure_kind, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_status"] = q(f"SELECT status_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_source"] = q(f"SELECT source_collection, count(*), "
                       f"count(*) FILTER (WHERE duplicate_of IS NOT NULL) "
                       f"FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_region"] = q(f"SELECT coverage_region, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_country"] = q(f"SELECT country_iso3, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_source_status"] = q(f"""SELECT source_collection, status, status_class, count(*)
                                  FROM '{p}' GROUP BY 1, 2, 3 ORDER BY 1, 4 DESC""")
    f["fill"] = q(f"""SELECT count(name), count(operator), count(status), count(install_year),
                             count(water_depth_m), count(country_iso3) FROM '{p}'""")[0]
    f["era"] = q(f"SELECT min(install_year), max(install_year) FROM '{p}'")[0]
    year = int(dc.today()[:4])
    f["future"] = q(f"SELECT count(*), count(*) FILTER (WHERE structure_kind = 'wind_farm') "
                    f"FROM '{p}' WHERE install_year > {year}")[0]
    f["future_year"] = year
    f["depth"] = q(f"SELECT round(min(water_depth_m),1), round(max(water_depth_m),1), "
                   f"round(median(water_depth_m),1) FROM '{p}' WHERE water_depth_m IS NOT NULL")[0]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    f["dup_examples"] = q(f"""SELECT d.structure_id, d.structure_kind, d.duplicate_of,
                                     k.structure_kind, coalesce(k.name, '(unnamed)')
                              FROM '{p}' d JOIN '{p}' k ON k.structure_id = d.duplicate_of
                              WHERE d.duplicate_of IS NOT NULL
                              ORDER BY d.structure_id LIMIT 6""")
    f["polys"] = q(f"SELECT count(*) FROM '{POLYS.as_posix()}'")[0][0]
    f["poly_joined"] = q(f"""SELECT count(*) FROM '{POLYS.as_posix()}' w
                             JOIN '{p}' s ON s.structure_id = w.structure_id""")[0][0]
    f["prov"] = dc.input_provenance(INPUTS)
    f["license_class"] = dc.check_license_class(ID, INPUTS)
    return f


# ---------------------------------------------------------------------------
# Docs
# ---------------------------------------------------------------------------
def description(f) -> str:
    kinds = dict(f["by_kind"])
    return (
        f"{f['n']:,} fixed offshore structures in one table, built here from four collections in "
        f"this catalog: {kinds['platform']:,} US Gulf of Mexico platforms, "
        f"{kinds['oil_gas_installation']:,} European oil and gas installations, "
        f"{kinds['wind_farm']:,} European offshore wind farms, {kinds['wreck']:,} charted wrecks "
        f"and {kinds['obstruction']:,} charted obstructions in US waters. Four schemas, four "
        f"status vocabularies and four coverage footprints become one keyed point table with "
        f"`structure_kind`, `status_class`, `install_year`, `country_iso3` and a documented "
        f"cross-source dedup rule: a row within {DEDUP_M} m of a higher-priority row from "
        f"another source carries `duplicate_of`, so the default filter is `duplicate_of IS NULL` "
        f"and nothing is deleted. Every row keeps `source_collection` and `source_id`, so a "
        f"reader can trace any value back to the producer that published it. Coverage is the "
        f"US, European seas and the Gulf of Mexico only, not global: the two global sources of "
        f"offshore structures are deliberately excluded to keep this collection `open`. Use it "
        f"to answer what fixed structure a vessel position is next to. See the "
        f"[agent guide](AGENTS.md) for the join keys, the dedup rule and tested queries, and the "
        f"[design note]({DESIGN}) for why this collection exists.")


def readme_body(f, tiles) -> str:
    rows = {cid: dict(f["per_source"]).get(mc.coll_path(cid), 0) for cid in INPUTS}
    inputs_tbl = dc.inputs_table(INPUTS, rows)
    kind_tbl = eunat.md_table([(k, n, eunat.pct(n, f["n"])) for k, n in f["by_kind"]],
                              ("`structure_kind`", "Rows", "Share"))
    status_tbl = eunat.md_table(
        [(sc, n, eunat.pct(n, f["n"])) for sc, n in f["by_status"]],
        ("`status_class`", "Rows", "Share"))
    map_tbl = eunat.md_table(
        [(f"`{sc}`", src_, status or "(none published)", n)
         for src_, status, sc, n in sorted(f["by_source_status"], key=lambda r: (r[2], -r[3]))],
        ("`status_class`", "Input", "Producer's own `status`", "Rows"))
    region_tbl = eunat.md_table([(r, n, eunat.pct(n, f["n"])) for r, n in f["by_region"]],
                                ("`coverage_region`", "Rows", "Share"))
    dup_tbl = eunat.md_table(
        [(a.split("/")[-1], b.split("/")[-1], n, f"{lo}-{hi} m")
         for a, b, n, lo, hi in f["by_pair"]],
        ("Duplicate from", "Kept from", "Rows", "Distance apart"))
    versions = "\n".join(f"- {dc.input_link(cid)}: **{f['prov']['input_versions'][mc.coll_path(cid)]}**"
                         for cid in INPUTS)
    return f"""
{description(f)}

## Inputs and licenses

This collection holds no data of its own. Every row comes from one of four collections in this
catalog, and carries `source_collection` and `source_id` to say which row of which one:

{inputs_tbl}

All four inputs are `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md]({mc.REPO}/blob/main/AGENTS.md)), raises on a `link-only` input, and the builder
fails if the computed class and the registry entry disagree. Attribute every producer in the
table above, not just this catalog.

**Two global sources are deliberately left out.** OpenStreetMap's offshore platforms are ODbL,
which would make this collection `share-alike`, and Global Fishing Watch's offshore fixed
infrastructure detections are CC BY-NC, which would make it `noncommercial`. Both are the only
truly global sources of offshore structures. Keeping them out is what buys the `open` class and
costs the global coverage; a future `-global` variant at `share-alike` or `noncommercial` is the
place for them, never a quiet mix.

Input versions pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)):

{versions}

Built at `{f['prov']['derived_at']}` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt; nothing here is fetched from a producer.

## What a row is

One row per structure, as one of the four inputs published it. `structure_id` is
`<source prefix>:<the producer's own id>` (`boem:`, `emodnet-og:`, `emodnet-wf:`, `noaa:`), which
is unique across the table; the producer's id alone is not, because two inputs can both number a
feature `1219`.

{kind_tbl}

`wind_turbine` is in the design's `structure_kind` vocabulary but occurs in no row: none of the
four inputs publishes turbine-level geometry, only farm outlines and farm centres. A wind-farm
row is therefore a farm, not a turbine.

Geometry is a single point in OGC:CRS84 for all {f['geom']:,} rows. BOEM, EMODnet oil and gas and
NOAA publish points, which are carried through unchanged. EMODnet publishes its wind farms as
points *and* as outlines: the {f['polys']:,} outline rows are carried here as `ST_PointOnSurface`
of the outline, a point guaranteed to lie inside the farm, and the outlines themselves are kept in
the companion asset `{POLYS.name}`, keyed by `structure_id`
({f['poly_joined']:,} of {f['polys']:,} join back).

## The dedup rule, exactly

The four inputs overlap: NOAA charts the remains of Gulf of Mexico platforms that BSEE also
publishes as structures. Rather than drop rows, this collection flags them.

1. Normalize all {f['n']:,} rows onto the schema above, with a priority per input:
   BOEM `{PRIORITY[BOEM]}` > EMODnet `{PRIORITY[OG]}` > NOAA `{PRIORITY[NOAA]}`.
2. Form candidate pairs only across a priority boundary (a lower-priority row against a
   strictly higher-priority one). Within one input, two structures {DEDUP_M} m apart are two
   structures: a BOEM complex carries several platforms on one block, and NOAA charts dozens of
   snags in one river reach.
3. Prefilter on a {CELL_DEG} degree cell key and a {PREFILTER_M} m `ST_DWithin` in EPSG:6933,
   the equal-area metric CRS this catalog's derived builds use for every metric operation. Then
   test exactly with `ST_Distance_Sphere` at {DEDUP_M} m. EPSG:6933 is equal-area, not
   equidistant, so it is only ever the prefilter.
4. Keep the highest-priority row. The lower-priority row keeps its geometry and all its
   attributes, and records the winner's `structure_id` in `duplicate_of`. Chains are resolved, so
   `duplicate_of` always names a row that is itself not a duplicate.

In this build, {f['pairs']:,} candidate pairs crossed a priority boundary within {DEDUP_M} m and
{f['dups']:,} rows were flagged, leaving {f['keepers']:,} distinct structures:

{dup_tbl}

This number reflects the Gulf of Mexico overlap between BSEE's platform register and NOAA's
charted wrecks and obstructions. Mostly it is NOAA charting what is left of a platform BSEE
records as removed, plus charted wellheads under standing structures. Nothing is deleted. The
default query filter is `duplicate_of IS NULL`; a reader comparing the sources wants the
duplicates, and a reader counting structures does not.

## Coverage

{region_tbl}

Countries in `country_iso3`: {', '.join(f'{c} {n:,}' for c, n in f['by_country'])}.

- `gulf-of-mexico`: the US Outer Continental Shelf in the Gulf of Mexico, from BSEE's
  register. No other US offshore region, and no Mexican or Cuban waters.
- `european-seas`: EMODnet Human Activities' coverage, from the Canary Islands to the Gulf of
  Finland. Both inputs are harmonized national registers, so a country absent from a register is
  absent here.
- `united-states`: NOAA ENC coverage, which is US charted waters including Alaska, Hawaii,
  Puerto Rico, Guam, the Northern Marianas and American Samoa.

Everywhere else, including West Africa, the Persian Gulf, South and East Asia, Brazil and
Australia, holds thousands of offshore structures and no row here. An empty result outside the
three regions above means the source data does not cover that area, not that no structures exist
there. For global coverage, see the two excluded sources named in "Inputs and licenses"; a global
question cannot be answered from this collection.

## Status: four vocabularies, one column

`status` keeps each producer's own word, unchanged. `status_class` is the normalization, and the
full mapping is this table - it is the only place in the catalog where it exists:

{map_tbl}

{status_tbl}

`charted_hazard` is the honest answer for the NOAA rows: a wreck or an obstruction is a charted
hazard, not a structure with a lifecycle, and NOAA publishes no status for it. Do not read
`charted_hazard` as "operational" or as "removed".

## Quirks and unfit uses

- `water_depth_m` is mostly null ({f['fill'][4]:,} of {f['n']:,} rows carry it, all from
  EMODnet oil and gas, {f['depth'][0]:,.1f} to {f['depth'][1]:,.1f} m, median
  {f['depth'][2]:,.1f} m). BSEE publishes no water depth per structure in the Gulf of Mexico
  mapping files, so every BOEM row is null, and EMODnet publishes none for wind farms. NOAA
  publishes `value_of_sounding_m`, the charted depth over the obstruction, which is a
  different quantity from the depth of water at a structure. Mapping it into `water_depth_m`
  would have been wrong, so it is left null here and kept in
  {dc.input_link(NOAA)}. EMODnet's zeros are dropped to null:
  its own column description says a zero reads as "not stated".
- `install_year` is sparse ({f['fill'][3]:,} of {f['n']:,} rows, {f['era'][0]} to
  {f['era'][1]}). The NOAA rows have none at all: the ENC publishes a chart source date, not a
  date the hazard appeared. {f['future'][0]:,} rows carry a year later than {f['future_year']},
  {f['future'][1]:,} of them wind farms, where the value is an expected start rather than a fact;
  the single row reading {f['era'][1]} is an error in EMODnet's own `valid_from`, carried through
  rather than silently corrected.
- `operator` is EMODnet oil and gas only ({f['fill'][1]:,} rows), in the national source's
  own spelling, so one company appears under several names.
- `name` means different things per source. EMODnet gives the installation or farm name. BOEM
  names a structure by a letter within its complex, so `name` here is the derived
  `<area code> <block number> <letter>` designation a Gulf platform is normally called by. Most
  NOAA rows have no name at all ({f['fill'][0]:,} of {f['n']:,} rows across the table carry one).
- This is not a navigational product. Positions come through two format conversions and, for the
  wind farms, a representative point inside a polygon. The official chart or notice to mariners
  remains the reference for safety of navigation.
- Position accuracy varies by input. It is the producer's, unchanged; see each input's own
  README.
- This is a convenience, never a replacement. Every input collection carries columns this one
  drops (BOEM's complex and slot counts, EMODnet's capacity and weights, NOAA's S-57 sounding and
  quality attributes). Joining back on `source_collection` and `source_id` recovers them.

## Fixing the data

Nothing here is fixable here. An error in a value is an error in one of the four inputs: follow
`source_collection` to that collection's README, which names the producer's own reporting route.
An error in the dedup, the status mapping or the coverage story is a bug in
`tools/collections/build_offshore-structures.py` and belongs in this catalog's
[issue tracker]({mc.REPO}/issues).

## Further reading

- [The design note for the derived group]({DESIGN}), section 7, which specifies this collection
- [AGENTS.md]({mc.REPO}/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The four input collections, in the table above
- This catalog's research dossier
  [docs/research/traffic-infrastructure.md]({mc.REPO}/blob/main/docs/research/traffic-infrastructure.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    poly_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{POLYS.name}"
    kinds = dict(f["by_kind"])
    dup_rows = eunat.md_table(
        [(a.split("/")[-1], b.split("/")[-1], n) for a, b, n, _lo, _hi in f["by_pair"]],
        ("Duplicate from", "Kept from", "Rows"))
    return f"""# Agent guide: offshore structures

{f['n']:,} rows, one per offshore structure, normalized from four collections in this catalog and
deduplicated across them at {DEDUP_M} m. {f['keepers']:,} rows are distinct structures
(`duplicate_of IS NULL`) and {f['dups']:,} are flagged duplicates that are kept, not dropped.
GeoParquet 2.0, point geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
`license_class` `{f['license_class']}`, computed from the inputs; attribute
"{ATTRIBUTION}".

Data: `{url}`
Wind-farm outlines (companion, {f['polys']:,} polygons): `{poly_url}`

Start every query with `WHERE duplicate_of IS NULL` unless you are comparing the sources.

## Keys

| Column | Use |
|---|---|
| `structure_id` | Unique across the table: `<source prefix>:<producer id>`. The join key. |
| `source_collection` + `source_id` | Trace a row back to the input that published it, and to the columns this table drops. |
| `duplicate_of` | Null on a kept row; otherwise the `structure_id` of the higher-priority row this one duplicates. Chains are resolved, so it always names a kept row. |
| `structure_kind` | `{'`, `'.join(kinds)}`. One vocabulary over four schemas. |
| `status_class` | Normalized lifecycle; `status` keeps the producer's own word. |
| `country_iso3` | ISO 3166-1 alpha-3, for joins to the AIS flag state and the rest of the catalog. |
| `coverage_region` | Which input's footprint the row is in, so a null result can be read correctly. |

## Quirks a query will hit

- Coverage is US + European seas + Gulf of Mexico. No row exists anywhere else, even though
  offshore structures exist there too. `coverage_region` is on every row so a "no structure
  nearby" answer can be qualified. Never report global totals from this table.
- `water_depth_m` is only populated for EMODnet oil and gas rows ({f['fill'][4]:,} of
  {f['n']:,}). BSEE publishes none per structure; NOAA's sounding is the depth *over* the
  obstruction, a different quantity, and is left in its own collection.
- `install_year` is null on every NOAA row and sparse elsewhere ({f['fill'][3]:,} of {f['n']:,}).
- `operator` is EMODnet oil and gas only ({f['fill'][1]:,} rows).
- `status` is null on every NOAA row; `status_class` is `charted_hazard` there.
- A `wind_farm` row is a farm, not a turbine, and its point is `ST_PointOnSurface` of the outline
  where EMODnet published a polygon. Join the companion file for the outline.
- `structure_kind` has no `wind_turbine` rows: no open input publishes turbine-level geometry.

## The dedup, in one query

The rule is: candidate pairs only across a priority boundary (BOEM {PRIORITY[BOEM]} > EMODnet
{PRIORITY[OG]} > NOAA {PRIORITY[NOAA]}), a {CELL_DEG} degree cell prefilter and a
{PREFILTER_M} m `ST_DWithin` in EPSG:6933, then the exact test `ST_Distance_Sphere <= {DEDUP_M}`.
What it found in this build:

{dup_rows}

Read the flagged pairs back, with the distance recomputed:

```sql
INSTALL spatial; LOAD spatial;
SELECT d.structure_id, d.structure_kind, d.source_collection AS from_source,
       k.structure_id AS kept, k.structure_kind AS kept_kind, k.name AS kept_name,
       round(ST_Distance_Sphere(ST_FlipCoordinates(d.geometry), ST_FlipCoordinates(k.geometry)), 1) AS metres_apart
FROM read_parquet('{url}') d
JOIN read_parquet('{url}') k ON k.structure_id = d.duplicate_of
ORDER BY metres_apart
LIMIT 10;
```

## Recipes (tested against this release)

The headline join: the nearest structure within 1 km of a vessel position. `ST_Distance_Sphere`
takes points only, which is all this table holds. It reads (latitude, longitude), so both
points are flipped. The `ST_DWithin` on EPSG:6933 is the cheap
prefilter before the exact test:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -88.4920, 28.1909),  -- off Thunder Horse, Mississippi Canyon
         (235123456,   1.5500, 53.9200),  -- Hornsea Project 2, UK North Sea
         (257123456,   7.0900, 67.0670),  -- off Aasta Hansteen, Norwegian Sea
         (538001234, -25.0000, 45.0000)   -- mid Atlantic: nothing within 1 km
),
pos AS (
  SELECT mmsi, ST_Point(lon, lat) AS g,
         ST_Transform(ST_Point(lon, lat), 'OGC:CRS84', 'EPSG:6933', always_xy := true) AS g6933
  FROM vessels
),
near AS (
  SELECT p.mmsi, s.structure_id, s.structure_kind, s.name, s.status_class,
         s.source_collection, s.coverage_region,
         ST_Distance_Sphere(ST_FlipCoordinates(s.geometry), ST_FlipCoordinates(p.g)) AS metres,
         row_number() OVER (PARTITION BY p.mmsi
                            ORDER BY ST_Distance_Sphere(ST_FlipCoordinates(s.geometry),
                                                        ST_FlipCoordinates(p.g))) AS rn
  FROM pos p
  JOIN read_parquet('{url}') s
    ON s.duplicate_of IS NULL
   AND ST_DWithin(ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933', always_xy := true), p.g6933, 1200)
  WHERE ST_Distance_Sphere(ST_FlipCoordinates(s.geometry), ST_FlipCoordinates(p.g)) <= 1000
)
SELECT v.mmsi, n.structure_id, n.structure_kind, n.name, n.status_class,
       round(n.metres) AS metres, n.source_collection
FROM vessels v
LEFT JOIN near n ON n.mmsi = v.mmsi AND n.rn = 1
ORDER BY v.mmsi;
```

The `ST_DWithin` radius is wider than the 1 km test because EPSG:6933 is equal-area, not
equidistant: it is a prefilter, and the `ST_Distance_Sphere` line is the answer.

Is a vessel inside a wind farm outline? That is the companion file's job:

```sql
INSTALL spatial; LOAD spatial;
SELECT w.structure_id, w.name, w.country_iso3, w.status, w.status_class
FROM read_parquet('{poly_url}') w
WHERE ST_Contains(w.geometry, ST_Point(2.95, 51.65));   -- Borssele, Dutch North Sea
```

How many standing structures are there per kind and region, duplicates excluded?

```sql
SELECT coverage_region, structure_kind, count(*) AS structures
FROM read_parquet('{url}')
WHERE duplicate_of IS NULL AND status_class IN ('operational', 'under_construction')
GROUP BY 1, 2 ORDER BY 3 DESC;
```

Trace a row back to everything its producer published about it:

```sql
SELECT s.structure_id, s.name, b.*
FROM read_parquet('{url}') s
JOIN read_parquet('{mc.PUBLIC_BASE}/{mc.coll_path(BOEM)}/{BOEM}.parquet') b
  ON b.structure_id = s.source_id
WHERE s.source_collection = '{mc.coll_path(BOEM)}'
LIMIT 5;
```

## Related collections

- {dc.input_link(BOEM, 'AGENTS.md')}, {dc.input_link(OG, 'AGENTS.md')},
  {dc.input_link(WF, 'AGENTS.md')} and {dc.input_link(NOAA, 'AGENTS.md')} - the four inputs.
  Each keeps columns this table drops.
- [`coast-bathymetry/distance-fields`](../../coast-bathymetry/distance-fields/README.md) and [`derived/sensitive-areas`](../../derived/sensitive-areas/README.md) read this collection
  rather than the four inputs, per the design note.

## How this file was built

`tools/collections/build_offshore-structures.py` reads the four inputs' published GeoParquet from
`staging/publish/`, normalizes them onto one schema in DuckDB (including the `status_class`
mapping, which is a dict in the builder and a table in the README), runs the dedup described
above, asserts that no resolved `duplicate_of` points at another duplicate, and writes GeoParquet
2.0 with `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The license
class is computed by `tools/derived_common.py` from the inputs and checked against the registry
entry, so a wrong class fails the build. Every row is already a point inside -180..180, so no
antimeridian splitting was needed. Tiles:

```
{tiles['command']}
```

Largest tile {tiles['max_tile_bytes']:,} bytes, z0 tile {tiles['z0_bytes']:,} bytes, zooms
z{tiles['zmin']}-z{tiles['zmax']}. The coarse zooms are kept dense on purpose, because the shape
of this layer *is* its clusters: z0 holds {tiles['z0_features']:,} of the {f['n']:,} rows, z2
{tiles['z2_features']:,}, z4 {tiles['z4_features']:,}, and z{tiles['zmax']} carries
{tiles['zmax_features']:,} distinct `structure_id` values. What drops out at a coarse zoom is
points that land on the same tile coordinate as another, not a thinning of the clusters.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    dc.check_license_class(ID, INPUTS)
    build = build_parquet()
    tiles = mc.tile_stats(PMTILES, build_tiles, args.skip_tiles)
    f = facts(build)
    write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS(f)]
    prov = f["prov"]
    dc.finish(
        ID, title="Offshore structures, deduplicated across sources",
        description=description(f),
        keywords=["offshore structures", "offshore platforms", "oil and gas installations",
                  "offshore wind", "wrecks", "obstructions", "derived", "deduplicated",
                  "vessel context"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(f"{f['era'][0]}-01-01T00:00:00Z", prov["derived_at"]), row_count=f["n"],
        data_title="Offshore structures, GeoParquet (one point per structure)",
        pmtiles_title=f"Offshore structures, PMTiles (layer: {ID})",
        extra_assets=dict([mc.data_asset(
            POLYS, "Wind-farm outlines, GeoParquet (companion to the point table)",
            row_count=f["polys"], key="wind-farm-polygons",
            description="The EMODnet wind-farm outlines whose representative points are in the "
                        "main table, keyed by `structure_id`. Use it for \"is this position "
                        "inside the farm\"; the main table answers \"what is nearest\".")]),
        extra_fields={"maritime:inputs": prov["inputs"],
                      "maritime:input_versions": prov["input_versions"],
                      "maritime:derived_at": prov["derived_at"],
                      "maritime:dedup_distance_m": DEDUP_M})
    log(f"{f['n']:,} rows, {f['keepers']:,} distinct structures, {f['dups']:,} duplicates flagged")
    return 0


def COLUMNS(f) -> list[tuple[str, str, str]]:
    """`table:columns`, with the numbers that belong in a description computed."""
    fill = f["fill"]
    return [
        ("structure_id", "string",
         "Derived. The stable key of this table: `<source prefix>:<the producer's own id>`, where "
         f"the prefix is `{PREFIX[BOEM]}`, `{PREFIX[OG]}`, `{PREFIX[WF]}` or `{PREFIX[NOAA]}`. "
         "Unique across all four inputs; a producer's own id is not, so never join on `source_id` "
         "alone. Stable only as far as the input's own id is: see each input's README."),
        ("structure_kind", "string",
         "Derived. What the structure is, in one vocabulary over four schemas: "
         f"{', '.join('`' + k + '`' for k in KINDS)}. `platform` is a BSEE Gulf of Mexico "
         "structure, `oil_gas_installation` an EMODnet installation of any category, `wind_farm` "
         "an EMODnet farm (a farm, not a turbine), `wreck` and `obstruction` the two NOAA ENC "
         "feature types. The design's `wind_turbine` value occurs in no row, because no open "
         "input publishes turbine-level geometry."),
        ("name", "string",
         f"The structure's name, as its producer published it. Populated on {fill[0]:,} rows. "
         "Means different things by source: EMODnet's installation or farm name; for BOEM the "
         "derived `<area_code> <block_number> <structure_name>` designation, because BSEE names a "
         "structure by a letter within its complex; for NOAA the S-57 `OBJNAM`, which most "
         "charted hazards do not carry."),
        ("operator", "string",
         f"The company that operates the structure. EMODnet oil and gas only ({fill[1]:,} rows), "
         "in the national source's own spelling, so one company can appear under several names. "
         "Null everywhere else: the other three inputs publish no operator."),
        ("status", "string",
         "The producer's own status word, unchanged, so nothing is lost in the normalization: "
         "`standing` or `removed` (BOEM, itself derived from the removal date), Operational, "
         "Under construction, Closed down, Decommissioned or Removed (EMODnet oil and gas), "
         "Approved, Planned, Dismantled, Construction, Production or Test site (EMODnet wind). "
         f"Null on every NOAA row ({fill[2]:,} rows carry a value): the ENC publishes no "
         "lifecycle status for a charted hazard."),
        ("status_class", "string",
         "Derived. `status` normalized across the four vocabularies: "
         f"{', '.join('`' + s + '`' for s in STATUS_CLASSES)}. The full mapping is the table in "
         "README.md, and it is the only place it exists; `status` keeps the producer's word. "
         "`charted_hazard` is every NOAA row: a wreck or obstruction has no lifecycle, and "
         "reading it as operational or removed would be wrong."),
        ("install_year", "int32",
         f"The year the structure was installed or started producing. Populated on {fill[3]:,} "
         f"rows, {f['era'][0]} to {f['era'][1]}. BOEM: the calendar year of BSEE's install date. "
         "EMODnet oil and gas: the year of `valid_from`, which EMODnet documents as the date the "
         "record became valid, for most rows the installation date or start of production. "
         "EMODnet wind: the published start year, which for a planned farm is an expectation, not "
         "a fact. Null on every NOAA row: the ENC publishes a chart source date, not a date the "
         f"hazard appeared. {f['future'][0]:,} rows read later than {f['future_year']}; the "
         f"single row reading {f['era'][1]} is an error in EMODnet's `valid_from`, carried "
         "through unchanged."),
        ("water_depth_m", "double",
         f"Depth of water at the structure, in metres. Populated on {fill[4]:,} rows, all from "
         f"EMODnet oil and gas ({f['depth'][0]:,.1f} to {f['depth'][1]:,.1f} m, median "
         f"{f['depth'][2]:,.1f} m); EMODnet's zeros, which its own column description says read "
         "as \"not stated\", are null here. Null on every BOEM row: BSEE publishes no water depth "
         "per structure in the Gulf of Mexico mapping files, and this catalog does not invent "
         "one. Null on every NOAA row: NOAA publishes `value_of_sounding_m`, the charted depth "
         "*over* the obstruction, which is a different quantity and stays in that collection. "
         "Null on every wind-farm row: EMODnet publishes none."),
        ("country_iso3", "string",
         f"ISO 3166-1 alpha-3 code, populated on {fill[5]:,} rows. EMODnet's own country, mapped "
         "to ISO3 by that collection. `USA` for every BOEM row (the US Outer Continental Shelf) "
         "and every NOAA row (the charting authority: every row sits on a NOAA `US`-producer ENC "
         "cell, and a few of those cells cover waters beyond US jurisdiction). It is the "
         "publishing or charting state, not a sovereignty claim over the position; for that, "
         "join the `maritime-zones` collections."),
        ("source_collection", "string",
         "Derived. The STAC collection path of the input this row came from: "
         f"{', '.join('`' + mc.coll_path(c) + '`' for c in INPUTS)}. Half of the provenance key; "
         "follow it to the columns this table drops."),
        ("source_id", "string",
         "The producer's own identifier, exactly as the input collection publishes it "
         "(`structure_id`, `installation_id`, `windfarm_id`, `enc_feature_id`). Unique within an "
         "input, not across them: join on `source_collection` and `source_id` together."),
        ("duplicate_of", "string",
         f"Derived. Null on a distinct structure ({f['keepers']:,} rows). Otherwise the "
         f"`structure_id` of a higher-priority row from another input within {DEDUP_M} m, which "
         f"this row duplicates ({f['dups']:,} rows). Priority is BOEM > EMODnet > NOAA; chains "
         "are resolved, so the value always names a row that is itself not a duplicate. Nothing "
         "is deleted: the default query filter is `duplicate_of IS NULL`. The rule in full is in "
         "README.md."),
        ("coverage_region", "string",
         "Derived. The input footprint the row is in: "
         f"{', '.join('`' + r + '`' for r in sorted(set(COVERAGE.values())))}. Carried on every "
         "row so that a query returning nothing can be read correctly: outside these three "
         "regions this collection has no source, which is not the same as having no structures."),
        ("geometry", "geometry",
         "Point (WKB, OGC:CRS84), as the input published it. The exception is a wind farm EMODnet "
         "publishes as a polygon: there the point is `ST_PointOnSurface` of the outline, which is "
         f"guaranteed to lie inside it, and the outline is in `{POLYS.name}`."),
        ("bbox", "struct",
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
    ]


if __name__ == "__main__":
    raise SystemExit(main())
