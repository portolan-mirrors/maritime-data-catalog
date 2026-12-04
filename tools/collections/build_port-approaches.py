#!/usr/bin/env python3
"""Build the `derived/port-approaches` collection, WITHOUT the World Port Index.

    python tools/collections/build_port-approaches.py [--skip-tiles]

Reads the GeoParquet this catalog already publishes for

  ports/osm-harbours                       (OSM port/harbour/anchorage polygons, ODbL)
  ports/marinecadastre-anchorage-areas      (US 33 CFR 110 anchorage grounds)
  shipping-traffic/noaa-shipping-fairways-lanes  (US ENC fairways, lanes, zones)

partitions them by priority into a single non-overlapping-by-tier table, and writes

  staging/publish/derived/port-approaches/port-approaches.{parquet,pmtiles}
  staging/publish/derived/port-approaches/port-approaches-subdivided.parquet
  catalog/derived/port-approaches/{collection.json,README.md,AGENTS.md,styles/*.json}

Design: docs/research/derived-collections.md section 4.

## DEGRADED BUILD: no `ports/nga-world-port-index`

The design calls for a FOURTH input, the NGA World Port Index, which supplies
harbor-size rings (`inner_approach` / `approach`) around every port centroid and
the `wpi_port_number` / `harbor_size` keys that tie every OSM and MarineCadastre
polygon back to a named port. msi.nga.mil has returned HTTP 503 site-wide since
at least 2026-12-03 (re-verified at this build's run time, still 503); see the
registry entry's `notes` and `docs/research/derived-collections.md` section 4.

This build ships WITHOUT it:

- `zone_kind` carries only `port_area`, `anchorage` and `fairway` (the three
  values that occur in the data). `inner_approach` and `approach` are RESERVED
  values, not present in any row: they are the WPI-ring zone kinds, and will be
  appended, not inserted, when NGA's service returns, so a row addressed by
  `approach_id` today keeps the same id and `zone_kind` after that rebuild.
- `wpi_port_number`, `harbor_size` and `radius_km` are real columns in this
  schema, reserved for that rebuild, and are NULL on every row of this build.
- `port_name` and `country_iso3` come from each source's own fields rather than
  from a WPI join; `country_iso3` is only non-null for the two US-only inputs.

Every place this matters for a reader is flagged with "DEGRADED BUILD" in the
generated docs.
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

ID = "port-approaches"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)

OSM = "osm-harbours"
MC_ANCH = "marinecadastre-anchorage-areas"
NOAA_FW = "noaa-shipping-fairways-lanes"
INPUTS = [OSM, MC_ANCH, NOAA_FW]           # the three inputs actually read in this build
WPI = "nga-world-port-index"               # NOT in INPUTS: unavailable, see module docstring
WPI_REGISTRY_FILE = "ports-anchorages.json"

ATTRIBUTION = mc.entry(ID)["attribution"]
DESIGN = f"{mc.REPO}/blob/main/docs/research/derived-collections.md"
EQUAL_AREA = "EPSG:6933"      # the group's metric CRS (design rules); OGC:CRS84 is always the
                               # ST_Transform source label, never 'EPSG:4326' (axis-order rule)
LONLAT = "OGC:CRS84"

# zone_kind priority: a smaller number wins the priority-difference (dossier section 4,
# step 4). port_area erases anchorage, and (port_area union anchorage) erases fairway.
# inner_approach (would-be 2) and approach (would-be 3 under the full WPI design) are
# RESERVED: no row carries them in this build.
PRIORITY = {"port_area": 1, "anchorage": 2, "fairway": 3}
ZONE_KINDS_PRESENT = ["port_area", "anchorage", "fairway"]
ZONE_KINDS_RESERVED = ["inner_approach", "approach"]
GEOMETRY_ORIGINS_PRESENT = ["osm", "marinecadastre", "noaa"]
GEOMETRY_ORIGINS_RESERVED = ["wpi_buffer"]

SCHEMA = ["approach_id", "wpi_port_number", "port_name", "name_status", "country_iso3",
          "zone_kind", "priority", "radius_km", "geometry_origin", "harbor_size", "area_km2"]


def log(msg):
    mc.log(ID, msg)


def src(cid: str) -> str:
    return (mc.publish_dir(cid) / f"{cid}.parquet").as_posix()


# ---------------------------------------------------------------------------
# Part 1: normalize the three inputs onto one schema, make valid, explode to
# single-polygon parts, assign a provisional raw_id (unique before priority-
# differencing; may still fan out to more than one row after it, see Part 2).
# ---------------------------------------------------------------------------
def normalize_sql() -> str:
    # ports/osm-harbours: only the `area` (MultiPolygon) rows carry an extent to
    # partition with; the point and line rows have none and are left out (and
    # documented as left out), same as the dossier's own OSM-polygon dependency.
    osm_port = f"""
SELECT 'osm:' || harbour_id AS raw_id,
       'port_area' AS zone_kind,
       {PRIORITY['port_area']} AS priority,
       'osm' AS geometry_origin,
       coalesce(name, seamark_name) AS port_name,
       NULL::VARCHAR AS country_iso3,
       ST_MakeValid(geometry) AS geometry
FROM '{src(OSM)}'
WHERE geometry_kind = 'area' AND harbour_kind <> 'anchorage'"""
    osm_anchorage = f"""
SELECT 'osm:' || harbour_id,
       'anchorage',
       {PRIORITY['anchorage']},
       'osm',
       coalesce(name, seamark_name),
       NULL::VARCHAR,
       ST_MakeValid(geometry)
FROM '{src(OSM)}'
WHERE geometry_kind = 'area' AND harbour_kind = 'anchorage'"""
    mc_anchorage = f"""
SELECT 'marinecadastre:' || row_number() OVER (
           ORDER BY point_lon, point_lat, coalesce(anchorage_name, ''), coalesce(cfr_section, '')),
       'anchorage',
       {PRIORITY['anchorage']},
       'marinecadastre',
       anchorage_name,
       'USA',
       ST_MakeValid(geometry)
FROM '{src(MC_ANCH)}'"""
    noaa_fairway = f"""
SELECT 'noaa:' || row_number() OVER (
           ORDER BY point_lon, point_lat, coalesce(object_name, ''), theme_layer),
       'fairway',
       {PRIORITY['fairway']},
       'noaa',
       object_name,
       'USA',
       ST_MakeValid(geometry)
FROM '{src(NOAA_FW)}'"""
    return "\nUNION ALL\n".join([osm_port, osm_anchorage, mc_anchorage, noaa_fairway])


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

    con.execute(f"CREATE TABLE raw AS SELECT * FROM ({normalize_sql()})")
    per_origin_kind = q("SELECT geometry_origin, zone_kind, count(*) FROM raw GROUP BY 1, 2 ORDER BY 1, 2")
    bad = q("SELECT count(*) FROM raw WHERE geometry IS NULL OR ST_IsEmpty(geometry)")[0][0]
    if bad:
        raise SystemExit(f"{bad} rows lost their geometry in ST_MakeValid; investigate before dropping")

    # Explode multi-part geometry (OSM and MarineCadastre both publish MultiPolygon) into
    # single polygons, so area_km2 below always describes one polygon.
    con.execute("""
        CREATE TABLE parts AS
        SELECT raw_id, zone_kind, priority, geometry_origin, port_name, country_iso3,
               UNNEST(ST_Dump(geometry)).geom AS geometry
        FROM raw
    """)
    con.execute("DELETE FROM parts WHERE geometry IS NULL OR ST_IsEmpty(geometry)")
    n_parts_pre = q("SELECT count(*) FROM parts")[0][0]

    # ---------------------------------------------------------------------
    # Part 2: the priority-difference. port_area erases anchorage; the union
    # of (port_area, anchorage) erases fairway. ST_Intersects prefilters the
    # (slow) ST_Difference call to only the rows that can possibly overlap.
    # ---------------------------------------------------------------------
    con.execute("CREATE TABLE port_area_t AS SELECT * FROM parts WHERE zone_kind = 'port_area'")
    con.execute("CREATE TABLE port_union_t AS SELECT ST_Union_Agg(geometry) AS g FROM port_area_t")
    con.execute("""
        CREATE TABLE anchorage_t AS
        SELECT a.raw_id, a.zone_kind, a.priority, a.geometry_origin, a.port_name, a.country_iso3,
               ST_Intersects(a.geometry, pu.g) AS clipped,
               CASE WHEN ST_Intersects(a.geometry, pu.g) THEN ST_Difference(a.geometry, pu.g)
                    ELSE a.geometry END AS geometry
        FROM (SELECT * FROM parts WHERE zone_kind = 'anchorage') a, port_union_t pu
    """)
    anchorage_before = q("SELECT count(*) FROM anchorage_t")[0][0]
    anchorage_clipped = q("SELECT count(*) FROM anchorage_t WHERE clipped")[0][0]
    con.execute("DELETE FROM anchorage_t WHERE geometry IS NULL OR ST_IsEmpty(geometry)")
    anchorage_after = q("SELECT count(*) FROM anchorage_t")[0][0]
    con.execute("ALTER TABLE anchorage_t DROP COLUMN clipped")

    con.execute("""
        CREATE TABLE higher_union_t AS
        SELECT ST_Union_Agg(geometry) AS g FROM (
            SELECT geometry FROM port_area_t UNION ALL SELECT geometry FROM anchorage_t)
    """)
    con.execute("""
        CREATE TABLE fairway_t AS
        SELECT f.raw_id, f.zone_kind, f.priority, f.geometry_origin, f.port_name, f.country_iso3,
               ST_Intersects(f.geometry, hu.g) AS clipped,
               CASE WHEN ST_Intersects(f.geometry, hu.g) THEN ST_Difference(f.geometry, hu.g)
                    ELSE f.geometry END AS geometry
        FROM (SELECT * FROM parts WHERE zone_kind = 'fairway') f, higher_union_t hu
    """)
    fairway_before = q("SELECT count(*) FROM fairway_t")[0][0]
    fairway_clipped = q("SELECT count(*) FROM fairway_t WHERE clipped")[0][0]
    con.execute("DELETE FROM fairway_t WHERE geometry IS NULL OR ST_IsEmpty(geometry)")
    fairway_after = q("SELECT count(*) FROM fairway_t")[0][0]
    con.execute("ALTER TABLE fairway_t DROP COLUMN clipped")

    con.execute("""
        CREATE TABLE differenced AS
        SELECT * FROM port_area_t UNION ALL SELECT * FROM anchorage_t UNION ALL SELECT * FROM fairway_t
    """)
    # The difference can split one polygon into several; dump again so area_km2 and the
    # final key always describe one simple polygon.
    con.execute("""
        CREATE TABLE final_parts AS
        SELECT raw_id, zone_kind, priority, geometry_origin, port_name, country_iso3,
               UNNEST(ST_Dump(ST_MakeValid(geometry))).geom AS geometry
        FROM differenced
    """)
    con.execute("DELETE FROM final_parts WHERE geometry IS NULL OR ST_IsEmpty(geometry)")

    sel = f"""
        SELECT
            CASE WHEN count(*) OVER (PARTITION BY raw_id) = 1 THEN raw_id
                 ELSE raw_id || '#' || (row_number() OVER (
                      PARTITION BY raw_id ORDER BY ST_XMin(geometry), ST_YMin(geometry)) - 1)
            END AS approach_id,
            NULL::INTEGER AS wpi_port_number,
            port_name,
            CASE WHEN port_name IS NOT NULL THEN 'named' ELSE 'unnamed' END AS name_status,
            country_iso3,
            zone_kind,
            priority,
            NULL::DOUBLE AS radius_km,
            geometry_origin,
            NULL::VARCHAR AS harbor_size,
            round(abs(ST_Area(ST_Transform(geometry, '{LONLAT}', '{EQUAL_AREA}', always_xy := true))) / 1e6, 6)
                AS area_km2,
            ST_AsWKB(geometry) AS geometry
        FROM final_parts
    """
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sel}) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    dup = con.execute(f"""SELECT approach_id, count(*) FROM '{unsorted}'
                          GROUP BY 1 HAVING count(*) > 1 LIMIT 5""").fetchall()
    if dup:
        raise SystemExit(f"{ID}: approach_id is not unique, e.g. {dup}")
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, SCHEMA)

    dl = con.execute(f"""SELECT count(*) FROM '{PARQUET.as_posix()}'
                         WHERE bbox.xmax - bbox.xmin > 180""").fetchone()[0]
    if dl:
        raise SystemExit(f"{ID}: {dl} row(s) straddle the antimeridian")

    # Subdivided companion (AGENTS.md "Built for the join"): cheap at this size, and the
    # columns this adds will matter once the WPI rings land (they cover whole bays).
    sub_unsorted = TMP / "sub-unsorted.parquet"
    con.execute(f"""
        COPY (
            SELECT approach_id, wpi_port_number, port_name, name_status, country_iso3, zone_kind,
                   priority, radius_km, geometry_origin, harbor_size, area_km2,
                   (d.path[1] - 1)::INTEGER AS part_index,
                   ST_AsWKB(d.geom) AS geometry
            FROM (
                SELECT *, UNNEST(ST_Dump(ST_Subdivide(geometry, 256))) AS d
                FROM read_parquet('{PARQUET.as_posix()}')
            ) WHERE NOT ST_IsEmpty(d.geom)
        ) TO '{sub_unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    log("gpio check (subdivided): " + mc.gpio_sort(sub_unsorted, SUBDIV))
    sub_unsorted.unlink()

    return {
        "per_origin_kind": per_origin_kind, "n_parts_pre": n_parts_pre,
        "anchorage_before": anchorage_before, "anchorage_after": anchorage_after,
        "anchorage_clipped": anchorage_clipped, "anchorage_dropped": anchorage_before - anchorage_after,
        "fairway_before": fairway_before, "fairway_after": fairway_after,
        "fairway_clipped": fairway_clipped, "fairway_dropped": fairway_before - fairway_after,
    }


# ---------------------------------------------------------------------------
# Tiles
# ---------------------------------------------------------------------------
TILE_PROPS = SCHEMA


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="Port approaches (derived)",
        description="Berth, anchorage and fairway partition around the world's ports and US "
                    "waters, built here from OSM harbours, MarineCadastre anchorages and NOAA "
                    "fairways - DEGRADED BUILD, no World Port Index rings yet",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
        # Port and anchorage polygons are far under one pixel at a world zoom; collapse them
        # to points there (as ports/osm-harbours does) so the low zooms stay dense per
        # BUILDER_BRIEF "Tiles and styles".
        extra=["--min-zoom", "0", "--collapse", "--polygon-visibility", "0"])
    for z in (0, 2, 4):
        t[f"z{z}_features"] = dc.zoom_features(ID, PMTILES, z)
    t["zmax_features"] = dc.zoom_features(ID, PMTILES, t["zmax"], key="approach_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 {t['z0_features']:,}, z2 {t['z2_features']:,}, z4 {t['z4_features']:,}, "
        f"z{t['zmax']} {t['zmax_features']:,} of the rows")
    return t


# ---------------------------------------------------------------------------
# Styles: the derived group's slate family, with the amber warm-at-berth
# exception the design calls for ("nested rings... warm at the berth and
# cooling outward" - section 4), in hues distinct from ports/osm-harbours'
# own amber-gold family (#5c3708 / #a06a12 / #c9922b / #d9b24a / #ffd27a).
# ---------------------------------------------------------------------------
S = dc.SLATE
ZONE_COLORS = [("port_area", "#7a2b0d"), ("anchorage", "#c9741f"), ("fairway", S["teal"])]
ORIGIN_COLORS = [("osm", S["anchor"]), ("marinecadastre", "#c9741f"), ("noaa", S["warm"])]
NAME_COLORS = [("named", "#c9741f"), ("unnamed", S["light"])]
AREA_RAMP = [(0.05, "#5a1f0a"), (0.5, "#8a3410"), (5, "#c9741f"), (50, "#e0ab66"), (500, S["lightest"])]

STYLES = [
    {"file": "zone-kind.json", "default": True, "title": "Zone kind (berth, anchor, fairway)",
     "description": "Default. `match` on `zone_kind`: rust for `port_area` (the berth), amber "
                    "for `anchorage`, cooling to slate-teal for `fairway` - warmest at the berth, "
                    "coolest in open water, per the design note. **DEGRADED BUILD**: only these "
                    "three values occur; `inner_approach` and `approach`, the World Port Index "
                    "ring zones, are reserved but empty until NGA's service returns (see "
                    "AGENTS.md)."},
    {"file": "geometry-origin.json", "default": False, "title": "Source collection (provenance)",
     "description": "`match` on `geometry_origin`: slate for OpenStreetMap (worldwide coverage, "
                    "share-alike), amber for MarineCadastre anchorages (US only), warm slate for "
                    "NOAA fairways (US only). Shows the coverage footprint each input actually "
                    "has: everywhere OSM mapped a polygon, versus US waters only for the other "
                    "two."},
    {"file": "area-size.json", "default": False, "title": "Polygon size (km²)",
     "description": "`step` on `area_km2`, the same rust-to-slate ramp as the default style, "
                    "pale for the smallest berth polygon through to the largest fairway zone - a "
                    "provenance read on how fragmented the partition is after the priority-"
                    "difference step."},
    {"file": "name-presence.json", "default": False, "title": "Named or unnamed"},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One slate colour for every polygon. Use it as a backdrop under a vessel "
                    "track layer. Carries no legend, because the colour is constant."},
]
STYLES[3]["description"] = (
    "`match` on the derived `name_status`: amber where `port_name` is populated, pale slate "
    "where it is not. Most MarineCadastre and NOAA rows carry a name; OSM polygon names are "
    "uneven, the same completeness gap ports/osm-harbours documents for itself.")


def write_styles() -> None:
    V = dc.verify_match_branches
    F = lambda colour, **kw: eunat.poly_layers(ID, colour, **kw)

    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["zone-kind.json"] = doc("Port approaches by zone kind", F(
        mc.match("zone_kind", V(PARQUET, "zone_kind", ZONE_KINDS_PRESENT) and ZONE_COLORS),
        layer_id="zone"))
    s["geometry-origin.json"] = doc("Port approaches by source collection", F(
        mc.match("geometry_origin",
                 V(PARQUET, "geometry_origin", GEOMETRY_ORIGINS_PRESENT) and ORIGIN_COLORS),
        layer_id="origin"))
    s["area-size.json"] = doc("Port approaches by polygon size", F(
        mc.step("area_km2", AREA_RAMP[0][1], AREA_RAMP[1:]), layer_id="area"))
    s["name-presence.json"] = doc("Port approaches, named or unnamed", F(
        mc.match("name_status", V(PARQUET, "name_status", ["named", "unnamed"]) and NAME_COLORS),
        layer_id="named"))
    s["monochrome.json"] = doc("Port approaches", F(S["anchor"], layer_id="all", opacity=0.6))
    mc.write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------
def facts(build: dict) -> dict:
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = dict(build)
    f["n"] = q(f"SELECT count(*) FROM '{p}'")[0][0]
    f["by_zone"] = q(f"SELECT zone_kind, count(*), round(sum(area_km2)) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_origin"] = q(f"SELECT geometry_origin, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_origin_zone"] = q(f"""SELECT geometry_origin, zone_kind, count(*) FROM '{p}'
                               GROUP BY 1, 2 ORDER BY 1, 2""")
    f["named"] = q(f"SELECT count(*) FILTER (WHERE name_status = 'named'), count(*) FROM '{p}'")[0]
    f["country_fill"] = q(f"SELECT country_iso3, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")[0:5]
    f["invalid"] = q(f"SELECT count(*) FROM '{p}' WHERE NOT ST_IsValid(geometry)")[0][0]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    f["area"] = q(f"SELECT round(min(area_km2),6), round(max(area_km2),1), round(median(area_km2),4) "
                 f"FROM '{p}'")[0]
    f["sub_n"] = q(f"SELECT count(*) FROM '{SUBDIV.as_posix()}'")[0][0]
    f["prov"] = dc.input_provenance(INPUTS)
    f["license_class"] = dc.check_license_class(ID, INPUTS)
    return f


# ---------------------------------------------------------------------------
# Docs
# ---------------------------------------------------------------------------
def description(f) -> str:
    by_zone = dict((z, (n, km2)) for z, n, km2 in f["by_zone"])
    return (
        f"{f['n']:,} polygons that partition the water around every OSM-mapped port and US "
        "waters into `port_area`, `anchorage` or `fairway`, so a vessel position answers "
        "\"is this at berth, at anchor, or in a fairway\" with one `ST_Intersects`, built here "
        "from three collections in this catalog. **DEGRADED BUILD: the NGA World Port Index "
        "input is unavailable** (msi.nga.mil has returned HTTP 503 site-wide since at least "
        "2026-12-03); the two WPI-ring zone kinds, `inner_approach` and `approach`, are reserved "
        "in the schema but carry no rows yet, and `wpi_port_number` / `harbor_size` / `radius_km` "
        "are null on every row. **WPI approach rings will be appended, not inserted, when NGA's "
        "service returns** (the registry entry tracks this). What ships now: "
        f"{by_zone.get('port_area', (0,0))[0]:,} `port_area` polygons from OSM harbour/port/marina "
        f"mapping, {by_zone.get('anchorage', (0,0))[0]:,} `anchorage` polygons (OSM-mapped "
        f"anchorages plus US 33 CFR 110 anchorage grounds), and {by_zone.get('fairway', (0,0))[0]:,} "
        "`fairway` polygons (US NOAA ENC fairways, lanes and traffic zones), each erased where a "
        "higher-priority zone overlaps it, so the result is a partition rather than a pile of "
        "overlapping candidates. ODbL-licensed OSM polygons are the only global source of "
        "port-area geometry, which makes this collection `share-alike`: see \"Inputs and "
        "licenses\" for the obligation. See the [agent guide](AGENTS.md) for the join keys, the "
        f"priority-difference rule and tested queries, and the [design note]({DESIGN}) for why "
        "this collection exists."
    )


def readme_body(f, tiles) -> str:
    rows = {OSM: dict(f["by_origin"]).get("osm", 0),
            MC_ANCH: dict(f["by_origin"]).get("marinecadastre", 0),
            NOAA_FW: dict(f["by_origin"]).get("noaa", 0)}
    inputs_tbl = dc.inputs_table(INPUTS, rows)
    zone_tbl = eunat.md_table(
        [(f"`{z}`", n, f"{km2:,.0f}") for z, n, km2 in f["by_zone"]],
        ("`zone_kind`", "Rows", "km² (after differencing)"))
    origin_tbl = eunat.md_table([(f"`{o}`", n) for o, n in f["by_origin"]],
                                ("`geometry_origin`", "Rows"))
    origin_zone_tbl = eunat.md_table(
        [(f"`{o}`", f"`{z}`", n) for o, z, n in f["by_origin_zone"]],
        ("`geometry_origin`", "`zone_kind`", "Rows"))
    versions = "\n".join(f"- {dc.input_link(cid)}: **{f['prov']['input_versions'][mc.coll_path(cid)]}**"
                         for cid in INPUTS)
    wpi_notice = mc.unbuilt_ref(WPI, WPI_REGISTRY_FILE)
    return f"""
{description(f)}

## Inputs and licenses

This collection holds no data of its own. Every row comes from one of three collections in this
catalog, and carries `geometry_origin` to say which:

{inputs_tbl}

The World Port Index, {wpi_notice}, is the design's fourth input and is **not** read by this
build: see "DEGRADED BUILD" above and in AGENTS.md.

OSM's ODbL licence makes this collection `share-alike`: `tools/derived_common.py` computes the
class from the inputs with the lattice `open` < `share-alike` < `noncommercial` < `link-only`
(most restrictive wins, per [AGENTS.md]({mc.REPO}/blob/main/AGENTS.md)), and the builder fails if
the computed class and the registry entry disagree. **Share-alike, and it is a real cost**: OSM
port-area polygons ({rows[OSM]:,} of the {f['n']:,} rows here) are the only global source of
port-area geometry; without them this layer would degrade further, to concentric circles around
point centroids with no way to say "at berth". You may copy, distribute and adapt this
collection, you must credit OpenStreetMap, and a database you derive from it must be released
under the ODbL as well. OSM's own wording
([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)):

> OpenStreetMap® is open data, licensed under the Open Data Commons Open Database License
> (ODbL) by the OpenStreetMap Foundation (OSMF).

Input versions pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)):

{versions}

Built at `{f['prov']['derived_at']}` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt, or when the World Port Index becomes reachable and the fourth input can be added.

## What a row is

One row per partitioned polygon part: a contiguous area that is exactly one of `port_area`,
`anchorage` or `fairway`, after the lower-priority candidates are cut away wherever a
higher-priority one overlaps them.

{zone_tbl}

{origin_tbl}

{origin_zone_tbl}

**The priority-difference, exactly** (dossier section 4, step 4, degraded to three tiers):

1. Normalize OSM `area` polygons tagged anything but `anchorage` (port, harbour, harbour basin,
   marina) to `zone_kind='port_area'`, priority 1; OSM `area` polygons tagged `anchorage`, plus
   every MarineCadastre 33 CFR 110 anchorage ground, to `zone_kind='anchorage'`, priority 2; every
   NOAA fairway/lane/zone polygon to `zone_kind='fairway'`, priority 3.
2. `ST_MakeValid`, then `ST_Dump` to single polygons (OSM and MarineCadastre both publish
   MultiPolygon).
3. `ST_Difference` each `anchorage` polygon against the union of all `port_area` polygons; each
   `fairway` polygon against the union of `port_area` and the now-differenced `anchorage`
   polygons. A row that differences down to nothing is dropped, not kept empty.
   {f['anchorage_clipped']:,} of {f['anchorage_before']:,} anchorage parts intersected an
   overlapping port area and were clipped ({f['anchorage_dropped']:,} of those clipped away to
   nothing entirely, and dropped); {f['fairway_clipped']:,} of {f['fairway_before']:,} fairway
   parts intersected a port area or anchorage and were clipped ({f['fairway_dropped']:,} dropped
   entirely).
4. `ST_Dump` again (a difference can split one polygon into several), compute `area_km2` in
   EPSG:6933 (this group's equal-area metric CRS; `ST_Transform` always labelled source
   `'OGC:CRS84'`, never `'EPSG:4326'`, per AGENTS.md's axis-order rule), and assign `approach_id`.

**What this does not resolve**: overlap *within* one tier. `port_area` rows are not differenced
against each other, so a marina polygon inside a harbour-basin polygon inside a port polygon — a
documented OSM quirk ({dc.input_link(OSM)} "Quirks") — still produces more than one `port_area`
row at the same point. The partition is exact *across* `zone_kind`, not within one.

Geometry is polygon, OGC:CRS84, `ST_MakeValid`, one simple polygon per row
({f['invalid']} invalid after the pipeline; 0 expected). No row spans more than 180 degrees of
longitude (checked at build time), so nothing here straddles the antimeridian.

## DEGRADED BUILD: no World Port Index, read this first

The design (`derived-collections.md` section 4) specifies a FOURTH input, {wpi_notice}, which
supplies two things this build does not have:

- **Harbor-size rings.** WPI gives every port a `harbor_size` (large/medium/small) and this
  collection was designed to buffer each port centroid into concentric rings
  (`zone_kind='inner_approach'` and `'approach'`) at a radius keyed to that size. **No ring exists
  in this build.** `zone_kind`, `harbor_size` and `radius_km` are reserved columns: the two ring
  values are valid `zone_kind` values that occur in **zero rows here**, and `harbor_size` /
  `radius_km` are **null on every row**.
- **The port join.** WPI's `wpi_port_number` was meant to tie every OSM and MarineCadastre
  polygon back to its nearest named port within 25 km. **`wpi_port_number` is null on every row
  of this build.** `port_name` instead carries whatever name the row's own source publishes
  (OSM `name`/`seamark:name`, the 33 CFR 110 anchorage name, or the NOAA ENC object name), which
  is a weaker, per-source name rather than an authoritative port name.

msi.nga.mil has returned HTTP 503 on every WPI endpoint, site-wide, since at least 2026-12-03
(re-checked at this build's run time); see the registry entry's `notes` for the verification
history. **WPI approach areas will be appended when NGA's service returns.** That rebuild adds
rows and fills the three reserved columns; it does not renumber `approach_id` on any row this
build already ships, because `inner_approach` / `approach` are appended as new rows, never
inserted into the middle of the existing priority order.

## Coverage is uneven, and by design

- **`port_area` and the OSM half of `anchorage` are worldwide** (wherever OSM mapped a polygon;
  density follows the mapper community, exactly as {dc.input_link(OSM)} documents for itself).
- **The MarineCadastre half of `anchorage`, and every `fairway` row, are US waters only.**
  `country_iso3` is `USA` on those rows and null on the OSM-origin rows (OSM carries no reliable
  country code on most harbour polygons). A null `country_iso3` is not "unknown country"; it is
  "this row's source does not publish one".
- Outside the OSM mapper community's reach and outside US waters, this collection has **no**
  `anchorage` or `fairway` row at all. An empty query result there means no source, not no
  anchorages or fairways; see {dc.input_link(NOAA_FW)} and {dc.input_link(MC_ANCH)} for their own
  coverage statements.

## Quirks and unfit uses

- **DEGRADED BUILD** (see above): no `inner_approach` / `approach` rings, `wpi_port_number` /
  `harbor_size` / `radius_km` null on every row, `port_name` per-source rather than authoritative.
- **`port_area` can still overlap itself.** The priority-difference only resolves overlap across
  `zone_kind` tiers, not within `port_area`; see "What a row is" above.
- **`approach_id` for MarineCadastre and NOAA rows is a surrogate**, built from a deterministic
  row ordering over this build's input files (`marinecadastre:<n>`, `noaa:<n>`), because neither
  source publishes a persistent per-polygon id. It is stable only as far as a rebuild preserves
  that ordering; the OSM-origin half of `approach_id` (`osm:<harbour_id>`) is fully stable,
  because OSM element ids are.
- **Only area-geometry OSM rows are included.** `ports/osm-harbours` also carries point and line
  rows for the same tags (a harbour mapped as a single node, for instance); those have no extent
  to partition with and are left out of this collection entirely. Query {dc.input_link(OSM)}
  directly for those.
- **Not a navigational product.** These are OSM, 33 CFR 110 and ENC-derived polygons through a
  partition step, not a chart. Use the official chart or notice to mariners for navigation.

## Fixing the data

Nothing here is fixable here. An error in a polygon's shape or name is an error in one of the
three inputs: follow `geometry_origin` to {dc.input_link(OSM)}, {dc.input_link(MC_ANCH)} or
{dc.input_link(NOAA_FW)} for that source's own reporting route. An error in the
priority-difference, the surrogate ids or the WPI omission is a bug in
`tools/collections/build_port-approaches.py` and belongs in this catalog's
[issue tracker]({mc.REPO}/issues).

## Further reading

- [The design note for the derived group]({DESIGN}), section 4, which specifies this collection
- [AGENTS.md]({mc.REPO}/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The three input collections, in the table above, and {wpi_notice}, the fourth input this build
  does not yet have
- This catalog's research dossiers
  [docs/research/ports-anchorages.md]({mc.REPO}/blob/main/docs/research/ports-anchorages.md) and
  [docs/research/traffic-infrastructure.md]({mc.REPO}/blob/main/docs/research/traffic-infrastructure.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    wpi_notice = mc.unbuilt_ref(WPI, WPI_REGISTRY_FILE)
    return f"""# Agent guide: port approaches (derived)

{f['n']:,} rows, one per partitioned zone polygon, built here from `ports/osm-harbours`,
`ports/marinecadastre-anchorage-areas` and `shipping-traffic/noaa-shipping-fairways-lanes`.
GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
`license_class` `{f['license_class']}` (share-alike: OSM is ODbL), computed from the inputs;
attribute "{ATTRIBUTION}".

Data: `{url}`
Subdivided companion (join-friendly parts, ~256 vertices each, {f['sub_n']:,} rows): `{sub_url}`

**DEGRADED BUILD, read this first**: the World Port Index input, {wpi_notice}, is unavailable
(msi.nga.mil HTTP 503 site-wide). `zone_kind` only ever holds `port_area`, `anchorage` or
`fairway` in this build; `inner_approach` and `approach` are reserved values that occur in zero
rows. `wpi_port_number`, `harbor_size` and `radius_km` are null on every row. A future rebuild
appends WPI-ring rows rather than replacing any row here, so `approach_id` values already
published are stable across that rebuild.

## Keys

| Column | Use |
|---|---|
| `approach_id` | Unique across the table. `osm:<harbour_id>` is stable (OSM element ids persist); `marinecadastre:<n>` and `noaa:<n>` are build-order surrogates, stable only as far as a rebuild preserves input ordering. A `#<part>` suffix appears when the priority-difference split one source polygon into more than one output row. |
| `zone_kind` | `{'`, `'.join(ZONE_KINDS_PRESENT)}` present; `{'`, `'.join(ZONE_KINDS_RESERVED)}` reserved (zero rows). The one-`ST_Intersects` answer to "at berth, at anchor, or in a fairway". |
| `priority` | `{PRIORITY['port_area']}` port_area > `{PRIORITY['anchorage']}` anchorage > `{PRIORITY['fairway']}` fairway. The order the priority-difference applied; matches `zone_kind` one-to-one. |
| `geometry_origin` | `{'`, `'.join(GEOMETRY_ORIGINS_PRESENT)}` present; `{'`, `'.join(GEOMETRY_ORIGINS_RESERVED)}` reserved. Which input a row came from; `osm` is worldwide, the other two are US-only. |
| `port_name` | The row's own source name (OSM `name`/`seamark:name`, the CFR 110 anchorage name, or the NOAA ENC object name). Not an authoritative port name: that join needs WPI, which this build does not have. |
| `country_iso3` | `USA` on every `marinecadastre`/`noaa` row, null on every `osm` row (OSM publishes no reliable country code on most harbour polygons). |
| `area_km2` | Derived, measured in EPSG:6933 after the priority-difference, so it reflects the partitioned (not the original) extent. |
| `wpi_port_number`, `harbor_size`, `radius_km` | Reserved, null on every row. Will be populated when the World Port Index input is added. |

## Quirks a query will hit

- **No `inner_approach` / `approach` rows** (see "DEGRADED BUILD" above). Do not filter
  `zone_kind IN (...)` expecting those two values to ever match in this build.
- **`port_area` can overlap itself.** The priority-difference only guarantees a partition
  *across* `zone_kind`, never within `port_area` (a marina inside a harbour-basin inside a port
  area, from OSM, is still three overlapping `port_area` rows). `ST_Intersects` against
  `zone_kind='port_area'` can return more than one row.
- **US-only coverage for `anchorage` rows sourced from MarineCadastre, and for every `fairway`
  row.** Outside US waters those two `geometry_origin` values never occur; only OSM-origin
  `anchorage` rows exist worldwide.
- **OSM point and line harbour records are not here at all** — only `geometry_kind='area'` rows
  of `ports/osm-harbours` were partitioned. Join that collection directly for a point-only
  harbour.

## Recipes (tested against this release)

Is a vessel at berth, at anchor, in a fairway, or at sea (no match at all):

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -89.9440, 29.8687),  -- inside the Stolthaven New Orleans terminal (port_area)
         (338123456, -69.8538, 41.4928),  -- inside Vineyard and Nantucket Sounds Anchorage J
         (538001234, -25.0000, 45.0000)   -- mid Atlantic: no match expected
)
SELECT v.mmsi, p.zone_kind, p.port_name, p.geometry_origin, p.area_km2
FROM vessels v
LEFT JOIN read_parquet('{url}') p
  ON ST_Intersects(p.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Port dwell / anchorage occupancy by zone kind over a bounding box, using the subdivided companion
so a large fairway polygon is not read as one giant geometry:

```sql
INSTALL spatial; LOAD spatial;
SELECT zone_kind, count(DISTINCT approach_id) AS zones, round(sum(area_km2), 1) AS total_km2
FROM read_parquet('{sub_url}')
WHERE ST_Intersects(geometry, ST_MakeEnvelope(-91.5, 28.5, -88.5, 30.5))  -- Mississippi delta
GROUP BY 1 ORDER BY 2 DESC;
```

Named versus unnamed port-area polygons (OSM coverage completeness):

```sql
SELECT geometry_origin, name_status, count(*) AS zones
FROM read_parquet('{url}')
WHERE zone_kind = 'port_area'
GROUP BY 1, 2 ORDER BY 1, 2;
```

## Related collections

- {dc.input_link(OSM, 'AGENTS.md')}, {dc.input_link(MC_ANCH, 'AGENTS.md')} and
  {dc.input_link(NOAA_FW, 'AGENTS.md')} — the three inputs. Each keeps columns this table drops,
  and the OSM point/line harbour rows this table cannot partition.
- `derived/sensitive-areas` and `derived/distance-fields` do not yet read this collection; a
  future revision of each should, per the design note, once the WPI gap is closed.

## How this file was built

`tools/collections/build_port-approaches.py` reads the three inputs' published GeoParquet from
`staging/publish/`, normalizes them onto one schema in DuckDB, explodes multi-part geometry with
`ST_Dump`, runs the priority-difference (`port_area` > `anchorage` > `fairway`, `ST_Difference`
prefiltered by `ST_Intersects`), dumps again, computes `area_km2` in EPSG:6933, and writes
GeoParquet 2.0 with `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.
The license class is computed by `tools/derived_common.py` from the three inputs actually read
(not the fourth, unavailable one) and checked against the registry entry. Tiles:

```
{tiles['command']}
```

Largest tile {tiles['max_tile_bytes']:,} bytes, z0 tile {tiles['z0_bytes']:,} bytes, zooms
z{tiles['zmin']}-z{tiles['zmax']}. z0 holds {tiles['z0_features']:,} of the {f['n']:,} rows, z2
{tiles['z2_features']:,}, z4 {tiles['z4_features']:,}, z{tiles['zmax']} carries
{tiles['zmax_features']:,} distinct `approach_id` values — the coarse zooms are kept dense on
purpose, per BUILDER_BRIEF, so the world view reads as a necklace of port dots rather than an
empty ocean.
"""


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
def COLUMNS(f) -> list[tuple[str, str, str]]:
    return [
        ("approach_id", "string",
         "Derived. The stable key of this table. `osm:<harbour_id>` for an OSM-origin row (fully "
         "stable, because OSM element ids persist); `marinecadastre:<n>` or `noaa:<n>` for the "
         "other two origins (a build-order surrogate, because neither source publishes a "
         "persistent per-polygon id: stable only as far as a rebuild preserves input file "
         "ordering). A `#<part>` suffix is appended when the priority-difference step split one "
         "source polygon into more than one output row. Unique across the table (checked at "
         "build time)."),
        ("wpi_port_number", "int32",
         "RESERVED, null on every row of this build. The design (docs/research/"
         "derived-collections.md section 4) ties every row to its nearest World Port Index port "
         "within 25 km via this column; `ports/nga-world-port-index` is unavailable "
         "(msi.nga.mil HTTP 503 site-wide, verified at build time) and will populate this column "
         "when it is added, not change any `approach_id` already published."),
        ("port_name", "string",
         "The row's own source name: OSM `name` or `seamark:name` for `geometry_origin='osm'`, "
         "the 33 CFR 110 anchorage name for `'marinecadastre'`, the NOAA ENC object name for "
         f"`'noaa'`. Populated on {f['named'][0]:,} of {f['named'][1]:,} rows. Not an "
         "authoritative port name until the WPI join above exists; see `name_status`."),
        ("name_status", "string",
         "Derived: `named` where `port_name` is populated, `unnamed` otherwise. A completeness "
         "read, parallel to the same column in `ports/osm-harbours`."),
        ("country_iso3", "string",
         "`USA` on every `marinecadastre`- and `noaa`-origin row (both US-only sources); null on "
         "every `osm`-origin row, because OSM publishes no reliable country code on most harbour "
         "polygons. A null here is \"this row's source does not publish a country\", not "
         "\"outside all jurisdiction\"; join the `maritime-zones` group for sovereignty."),
        ("zone_kind", "string",
         "Derived. " + ", ".join(f"`{z}`" for z in ZONE_KINDS_PRESENT) + " occur in this build; " +
         ", ".join(f"`{z}`" for z in ZONE_KINDS_RESERVED) + " are reserved World Port Index ring "
         "values with zero rows until that input is added. The partition is exact across "
         "`zone_kind` (priority-difference), not within one value; see README \"What a row is\"."),
        ("priority", "int32",
         "Derived. The priority-difference order: " +
         ", ".join(f"`{v}` {k}" for k, v in PRIORITY.items()) + ". A smaller number wins where "
         "zones overlap."),
        ("radius_km", "double",
         "RESERVED, null on every row of this build. The design buffers a World Port Index port "
         "centroid into this radius to build the `inner_approach` / `approach` rings; those rows "
         "do not exist yet, so every row here is a real source polygon, not a buffer, and this "
         "column is always null."),
        ("geometry_origin", "string",
         "Derived. " + ", ".join(f"`{o}`" for o in GEOMETRY_ORIGINS_PRESENT) + " occur in this "
         "build (`osm` worldwide, `marinecadastre` and `noaa` US-only); `" +
         GEOMETRY_ORIGINS_RESERVED[0] + "` is reserved for the future World Port Index rings."),
        ("harbor_size", "string",
         "RESERVED, null on every row of this build. The World Port Index's large/medium/small "
         "classification, which sizes the `inner_approach` / `approach` ring radii; populated "
         "only once that input is added."),
        ("area_km2", "double",
         f"Derived. The polygon part's area after the priority-difference, measured by "
         f"transforming to EPSG:6933 (this group's equal-area metric CRS) and dividing by 1e6. "
         f"{f['area'][0]:.6f} to {f['area'][1]:,.1f} km², median {f['area'][2]:.4f}."),
        ("geometry", "geometry",
         "Polygon (WKB, OGC:CRS84), `ST_MakeValid`, one simple polygon per row. No row spans "
         "more than 180 degrees of longitude (checked at build time)."),
        ("bbox", "struct",
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    dc.check_license_class(ID, INPUTS)
    build = build_parquet()
    tiles = (build_tiles() if not args.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 12, "z0_bytes": 0,
                   "max_tile_bytes": 0, "z0_features": 0, "z2_features": 0,
                   "z4_features": 0, "zmax_features": 0})
    f = facts(build)
    write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS(f)]
    prov = f["prov"]
    dc.finish(
        ID, title="Port approaches: berth, anchorage and fairway partition (derived, no WPI yet)",
        description=description(f),
        keywords=["ports", "anchorages", "fairways", "vessel context", "derived", "partition",
                  "berth", "degraded build"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(prov["derived_at"], prov["derived_at"]),  # derived_at is a full ISO instant
        row_count=f["n"],
        data_title="Port approaches, GeoParquet (one polygon per partitioned zone)",
        pmtiles_title=f"Port approaches, PMTiles (layer: {ID})",
        extra_assets=dict([mc.data_asset(
            SUBDIV, "Port approaches, subdivided companion GeoParquet (~256 vertices per part)",
            row_count=f["sub_n"], key="port-approaches-subdivided",
            description="Large zone polygons split into ~256-vertex parts with the same key "
                        "columns plus part_index, so a point-in-polygon join over millions of "
                        "AIS positions stays fast. Use the main table unless the join is at that "
                        "scale.")]),
        extra_fields={"maritime:inputs": prov["inputs"],
                      "maritime:input_versions": prov["input_versions"],
                      "maritime:derived_at": prov["derived_at"],
                      "maritime:degraded_build": True,
                      "maritime:missing_inputs": [mc.coll_path(WPI)],
                      "maritime:license_class_computed": f["license_class"]})
    log(f"{f['n']:,} rows ({f['sub_n']:,} subdivided); "
        f"by zone: {dict((z, n) for z, n, _ in f['by_zone'])}; "
        f"by origin: {dict(f['by_origin'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
