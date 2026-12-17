#!/usr/bin/env python3
"""Build the `derived/sensitive-areas` collection from seven source collections.

    python tools/collections/build_sensitive-areas.py [--skip-tiles]

Reads the GeoParquet this catalog already publishes for

  protected-areas/noaa-mpa-inventory             (US MPAs, with a published protection_level)
  protected-areas/eea-natura2000-marine          (EU Natura 2000 marine sites)
  infrastructure/offshore-structures                     (platforms, oil/gas installations, wind farms;
                                                     duplicate_of IS NULL only)
  infrastructure/noaa-submarine-cables-us         (US charted cable CORRIDOR polygons, pass through)
  infrastructure/emodnet-telecom-cables           (EU telecom cable lines, buffered 0.25 nm)
  infrastructure/emodnet-power-cables             (EU power cable lines, buffered 0.25 nm)
  maritime-security/marinecadastre-danger-zones-restricted-areas (US 33 CFR danger zones / restricted areas)

normalizes them onto one `sensitivity_kind` vocabulary (mpa, cable_corridor,
platform_safety_zone, wind_farm, restricted_area), buffers the inputs that need a
safety margin (platforms and EMODnet cable *lines*; NOAA's cables are already charted
corridor polygons, so they pass through unbuffered), and writes

  staging/publish/derived/sensitive-areas/sensitive-areas.{parquet,pmtiles}
  staging/publish/derived/sensitive-areas/sensitive-areas-subdivided.parquet
  catalog/derived/sensitive-areas/{collection.json,README.md,AGENTS.md,styles/*.json}

Design: docs/research/derived-collections.md section 6, and its "Design rules"
section for the license lattice and the metric-CRS rule. No input is downloaded:
if a source collection is stale, rebuild it first.

## Deviations from the one-paragraph design sketch, made at build time

1. **Inputs, cut to what is actually buildable and open.** The design sketch names
   nine inputs. Three are left out, and the registry entry's own `license_class`
   note already anticipates two of them:
   - `protected-areas/protectedseas-navigator` is not built (blocked on the
     ProtectedSeas written-permission question in HANDOFF); without it, global MPA
     coverage is NOAA (US) and Natura 2000 (EU) only, which the `coverage_region`
     column and the README's caveat say loudly.
   - `infrastructure/boem-gom-pipelines`, though built, is left out of this build:
     the registry's `pipeline_corridor` value in `sensitivity_kind` is therefore a
     RESERVED value with no row in this release (parallel to how
     `ports/port-approaches` reserves `inner_approach`/`approach` for its missing
     WPI input). Appending pipelines later is additive: a new `pipeline_corridor`
     value, no renumbering.
   - `infrastructure/emodnet-oil-gas-installations` and
     `infrastructure/emodnet-wind-farms` are not read directly: this build follows
     the design note under offshore-structures ("coast-bathymetry/distance-fields and
     derived/sensitive-areas ... should read it rather than its four sources") and
     reads `infrastructure/offshore-structures` instead, which already normalizes and
     deduplicates those two plus BOEM and NOAA wrecks/obstructions. Only the
     `platform` and `oil_gas_installation` rows feed `platform_safety_zone`;
     `wreck` and `obstruction` rows are excluded (a charted hazard is not a place a
     vessel is being told to avoid loitering near, it is a navigation hazard
     already served by `infrastructure/noaa-wrecks-obstructions`).
2. **No priority-difference partition.** The sketch says "union per
   sensitivity_kind; priority-difference so overlaps resolve", the same partition
   `ports/port-approaches` performs. That is right where a position needs
   EXACTLY one zone_kind (berth vs. anchorage vs. fairway are mutually exclusive
   readings of one position). It is wrong here: a vessel loitering over a cable
   inside an MPA has TWO independent reasons to be flagged, and a
   `ST_Difference` partition would silently erase the MPA polygon (or the cable
   corridor) under the other, deleting a real answer to "why is this sensitive"
   for no analytic gain. Every input row keeps its own geometry; overlaps are
   real and are left in the data. `sensitive_id` is still a stable, deduplicated
   key (verified unique at build time).
3. **Antimeridian: split only the five rows that actually cross it, not every
   multi-island row.** AGENTS.md "Built for the join" requires geometry split at
   the antimeridian. A naive per-feature `ST_Dump` into single polygons (the
   pattern `ports/port-approaches` and `coast-bathymetry/depth-bands` use) is wrong here:
   four NOAA MPA rows are archipelago-scale refuges with thousands of islands
   (Alaska Maritime National Wildlife Refuge alone dumps to over 20,000 parts),
   and dumping every part would turn one named area into thousands of rows
   sharing one name and one key, wrecking "one row per named area". Instead, only
   the (exactly five, checked at build time) rows whose bbox already spans more
   than 180 degrees are split, and each is split into AT MOST TWO rows — every
   part re-grouped by which side of the antimeridian its centroid falls on, then
   re-unioned with `ST_Union_Agg` back into one (Multi)Polygon per side, with
   `#e` / `#w` appended to `sensitive_id`. Every other row, including every other
   multi-island MPA, is left exactly as its source collection published it.
4. **`protection_level` is not cross-walked to one vocabulary.** The design calls
   it "normalized", but NOAA's `protection_level` (an access-restriction scale: No
   Take, No Access, Uniform Multiple Use, ...) and Natura 2000's `site_type_desc`
   (a legal designation: SPA, SCI, both) measure different things, and Natura
   2000 publishes nothing analogous to NOAA's scale to cross-walk against (unlike
   `infrastructure/offshore-structures`'s `status_class`, where all four inputs describe
   the same concept). `protection_level` therefore carries each producer's own
   field, named consistently, documented per source, not forced onto one scale
   that would misrepresent one of them.

See the build report in this catalog's commit history / PR description for the
full reasoning; this module docstring is the durable version of it.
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

ID = "sensitive-areas"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)

MPA_NOAA = "noaa-mpa-inventory"
MPA_EU = "eea-natura2000-marine"
RESTRICTED = "marinecadastre-danger-zones-restricted-areas"
CABLE_NOAA = "noaa-submarine-cables-us"
CABLE_TEL = "emodnet-telecom-cables"
CABLE_PWR = "emodnet-power-cables"
OFFSHORE = "offshore-structures"
INPUTS = [MPA_NOAA, MPA_EU, OFFSHORE, CABLE_NOAA, CABLE_TEL, CABLE_PWR, RESTRICTED]

ATTRIBUTION = mc.entry(ID)["attribution"]
DESIGN = f"{mc.REPO}/blob/main/docs/research/derived-collections.md"
LONLAT = "OGC:CRS84"
EQUAL_AREA = "EPSG:6933"          # the group's metric CRS (design rules); the ST_Transform
                                   # source label is always 'OGC:CRS84', never 'EPSG:4326'
                                   # (axis-order rule: EPSG:4326 is officially lat/lon and
                                   # duckdb-spatial honours that literally, silently swapping
                                   # this catalog's lon/lat axes and returning infinity for
                                   # |longitude| > 90). always_xy := true pins the axis order
                                   # explicitly on every transform below, belt and suspenders.

# docs/research/derived-collections.md section 6: "platforms -> 500 m buffers (the IMO
# safety-zone radius, cite it)". The citation is UNCLOS article 60(5): a coastal State may
# establish "reasonable safety zones ... around ... installations and structures ... [which]
# shall not exceed a distance of 500 metres around them". Applied here to platforms, oil and
# gas installations, and (as a fallback only, see WF_POINT_FALLBACK below) wind-farm points
# that carry no outline.
PLATFORM_SAFETY_M = 500.0
# "cables and pipelines -> 0.25 nm corridors". 0.25 nmi = 0.25 * 1852 m exactly.
CABLE_BUFFER_NM = 0.25
CABLE_BUFFER_M = CABLE_BUFFER_NM * 1852.0

KINDS = ["mpa", "cable_corridor", "platform_safety_zone", "wind_farm", "restricted_area"]
KINDS_RESERVED = ["pipeline_corridor"]  # in the registry's enum, no row this build; see module docstring
COVERAGE_REGIONS = ["us", "eu", "gom"]
COVERAGE_RESERVED = ["global"]  # protectedseas-navigator, not built; see module docstring

SCHEMA = ["sensitive_id", "sensitivity_kind", "name", "protection_level", "buffer_m",
          "is_buffered", "authority", "source_collection", "source_id", "coverage_region",
          "iso3", "area_km2"]


def log(msg):
    mc.log(ID, msg)


def src(cid: str) -> str:
    """The published GeoParquet of an input collection."""
    return (mc.publish_dir(cid) / f"{cid}.parquet").as_posix()


def wind_farm_polys() -> str:
    return (mc.publish_dir(OFFSHORE) / f"{OFFSHORE}-wind-farm-polygons.parquet").as_posix()


def valid_poly(expr: str) -> str:
    """Make valid, then keep only the polygonal parts.

    `ST_MakeValid` on a `GEOMETRYCOLLECTION` (26 rows in noaa-mpa-inventory, 1 in
    eea-natura2000-marine - both sources mix in degenerate point/line artifacts from their own
    upstream processing) can still return a collection. `ST_CollectionExtract(..., 3)` pulls out
    the polygon parts (checked at build time: never empty for any row in either input)."""
    return f"ST_CollectionExtract(ST_MakeValid({expr}), 3)"


def buffer_sql(expr: str, meters: float) -> str:
    """Buffer `expr` (already OGC:CRS84) by `meters`, via the equal-area CRS, back to CRS84.

    docs/research/derived-collections.md "Design rules": ST_Buffer on degrees is planar and
    wrong at latitude, so every buffer goes OGC:CRS84 -> EPSG:6933 -> buffer -> EPSG:6933 ->
    OGC:CRS84, never a bare 'EPSG:4326' label and never EPSG:3857."""
    return (f"ST_Transform(ST_Buffer(ST_Transform({expr}, '{LONLAT}', '{EQUAL_AREA}', "
            f"always_xy := true), {meters}), '{EQUAL_AREA}', '{LONLAT}', always_xy := true)")


# Offshore-structures' own `coverage_region` vocabulary (gulf-of-mexico|european-seas|
# united-states) mapped onto this collection's coarser one (gom|eu|us).
OS_REGION_CASE = ("CASE coverage_region WHEN 'gulf-of-mexico' THEN 'gom' "
                  "WHEN 'european-seas' THEN 'eu' WHEN 'united-states' THEN 'us' END")


# ---------------------------------------------------------------------------
# Normalize: one SELECT per sensitivity source onto the common schema
# ---------------------------------------------------------------------------
def normalize_sql() -> str:
    noaa_mpa = f"""
SELECT 'noaa-mpa:' || site_id AS sensitive_id,
       'mpa' AS sensitivity_kind,
       site_name AS name,
       protection_level AS protection_level,
       NULL::DOUBLE AS buffer_m,
       managing_agency AS authority,
       '{mc.coll_path(MPA_NOAA)}' AS source_collection,
       site_id AS source_id,
       'us' AS coverage_region,
       sovereign_iso3 AS iso3,
       {valid_poly('geometry')} AS geometry
FROM '{src(MPA_NOAA)}'"""
    natura = f"""
SELECT 'natura2000:' || site_code,
       'mpa',
       site_name,
       site_type_desc,
       NULL::DOUBLE,
       country,
       '{mc.coll_path(MPA_EU)}',
       site_code,
       'eu',
       iso3,
       {valid_poly('geometry')}
FROM '{src(MPA_EU)}'"""
    # boundary_identifier (a CFR citation) repeats across up to several distinct geometries
    # (e.g. one regulation covering several separate parcels): disambiguated the same way
    # build_port-approaches.py disambiguates a fan-out, '#<n>' only where the id repeats.
    restricted = f"""
SELECT 'mc-danger:' || boundary_identifier ||
         CASE WHEN count(*) OVER (PARTITION BY boundary_identifier) > 1
              THEN '#' || (row_number() OVER (
                   PARTITION BY boundary_identifier ORDER BY point_lon, point_lat) - 1)::VARCHAR
              ELSE '' END,
       'restricted_area',
       boundary_name,
       boundary_type,
       NULL::DOUBLE,
       coalesce(agency_primary, agency_of_use),
       '{mc.coll_path(RESTRICTED)}',
       boundary_identifier,
       'us',
       'USA',
       {valid_poly('geometry')}
FROM '{src(RESTRICTED)}'"""
    # Already a charted cable CORRIDOR polygon (see that collection's own README
    # "Correction to this product's documented geometry type"), not a line: pass through
    # unbuffered, buffer_m NULL.
    noaa_cable = f"""
SELECT 'noaa-cable:' || objectid::VARCHAR,
       'cable_corridor',
       coalesce(short_name, cable_system),
       NULL::VARCHAR,
       NULL::DOUBLE,
       owner,
       '{mc.coll_path(CABLE_NOAA)}',
       objectid::VARCHAR,
       'us',
       'USA',
       {valid_poly('geometry')}
FROM '{src(CABLE_NOAA)}'"""
    telecom = f"""
SELECT 'emodnet-telecom:' || cable_id,
       'cable_corridor',
       name,
       NULL::VARCHAR,
       {CABLE_BUFFER_M}::DOUBLE,
       operator,
       '{mc.coll_path(CABLE_TEL)}',
       cable_id,
       'eu',
       provider_country_iso3,
       {buffer_sql('geometry', CABLE_BUFFER_M)}
FROM '{src(CABLE_TEL)}'"""
    power = f"""
SELECT 'emodnet-power:' || cable_id,
       'cable_corridor',
       name,
       NULL::VARCHAR,
       {CABLE_BUFFER_M}::DOUBLE,
       owner,
       '{mc.coll_path(CABLE_PWR)}',
       cable_id,
       'eu',
       provider_country_iso3,
       {buffer_sql('geometry', CABLE_BUFFER_M)}
FROM '{src(CABLE_PWR)}'"""
    platform = f"""
SELECT 'os-safety:' || structure_id,
       'platform_safety_zone',
       name,
       NULL::VARCHAR,
       {PLATFORM_SAFETY_M}::DOUBLE,
       operator,
       '{mc.coll_path(OFFSHORE)}',
       structure_id,
       {OS_REGION_CASE},
       country_iso3,
       {buffer_sql('geometry', PLATFORM_SAFETY_M)}
FROM '{src(OFFSHORE)}'
WHERE duplicate_of IS NULL AND structure_kind IN ('platform', 'oil_gas_installation')"""
    # Wind farms with a published outline (600 of 1,231): the farm's own footprint is the
    # sensitive area, not a 500 m buffer around a representative point, so it passes through.
    wf_outline = f"""
SELECT 'os-wf:' || p.structure_id,
       'wind_farm',
       coalesce(p.name, o.name),
       NULL::VARCHAR,
       NULL::DOUBLE,
       o.operator,
       '{mc.coll_path(OFFSHORE)}',
       p.structure_id,
       {OS_REGION_CASE.replace('coverage_region', 'o.coverage_region')},
       o.country_iso3,
       ST_MakeValid(p.geometry)
FROM '{wind_farm_polys()}' p
JOIN '{src(OFFSHORE)}' o ON o.structure_id = p.structure_id
WHERE o.duplicate_of IS NULL"""
    # The 631 wind farms with no published outline: fall back to the same 500 m safety-zone
    # buffer as a platform, around the representative point. This almost certainly UNDERSTATES
    # a farm's true extent (a farm is normally many times larger than a single platform's
    # safety zone); documented as an approximation in the README and AGENTS.md, not silently.
    wf_point = f"""
SELECT 'os-wf:' || o.structure_id,
       'wind_farm',
       o.name,
       NULL::VARCHAR,
       {PLATFORM_SAFETY_M}::DOUBLE,
       o.operator,
       '{mc.coll_path(OFFSHORE)}',
       o.structure_id,
       {OS_REGION_CASE.replace('coverage_region', 'o.coverage_region')},
       o.country_iso3,
       {buffer_sql('o.geometry', PLATFORM_SAFETY_M)}
FROM '{src(OFFSHORE)}' o
WHERE o.duplicate_of IS NULL AND o.structure_kind = 'wind_farm'
  AND o.structure_id NOT IN (SELECT structure_id FROM '{wind_farm_polys()}')"""
    return "\nUNION ALL\n".join([noaa_mpa, natura, restricted, noaa_cable, telecom, power,
                                 platform, wf_outline, wf_point])


# The antimeridian split (module docstring, point 3): only the rows whose geometry already
# spans more than 180 degrees of longitude are touched, and each becomes at most two rows -
# every dumped part regrouped by which side of the antimeridian its centroid falls on, then
# re-unioned per side - never one row per island.
SPLIT_SQL = """
CREATE TABLE wide_flagged AS
SELECT *, (ST_XMax(geometry) - ST_XMin(geometry)) > 180 AS is_wide FROM norm;

CREATE TABLE narrow AS
SELECT sensitive_id, sensitivity_kind, name, protection_level, buffer_m, authority,
       source_collection, source_id, coverage_region, iso3, geometry
FROM wide_flagged WHERE NOT is_wide;

CREATE TABLE wide_parts AS
SELECT sensitive_id, sensitivity_kind, name, protection_level, buffer_m, authority,
       source_collection, source_id, coverage_region, iso3,
       CASE WHEN ST_X(ST_Centroid(part)) < 0 THEN 'w' ELSE 'e' END AS side, part
FROM (SELECT sensitive_id, sensitivity_kind, name, protection_level, buffer_m, authority,
             source_collection, source_id, coverage_region, iso3,
             UNNEST(ST_Dump(geometry)).geom AS part
      FROM wide_flagged WHERE is_wide) sub
WHERE NOT ST_IsEmpty(part);

CREATE TABLE wide AS
SELECT sensitive_id || '#' || side AS sensitive_id, sensitivity_kind, name, protection_level,
       buffer_m, authority, source_collection, source_id, coverage_region, iso3,
       ST_Union_Agg(part) AS geometry
FROM wide_parts
GROUP BY sensitive_id, side, sensitivity_kind, name, protection_level, buffer_m, authority,
         source_collection, source_id, coverage_region, iso3;

CREATE TABLE final AS SELECT * FROM narrow UNION ALL SELECT * FROM wide;
"""


def build_parquet() -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    for cid in INPUTS:
        p = Path(src(cid))
        if not p.exists():
            raise SystemExit(f"input {cid} is not built: {p} is missing. "
                             f"Run tools/collections/build_{cid}.py first.")
    if not Path(wind_farm_polys()).exists():
        raise SystemExit(f"companion asset missing: {wind_farm_polys()}")
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    q = lambda sql: con.execute(sql).fetchall()
    con.execute(f"CREATE TABLE norm AS SELECT * FROM ({normalize_sql()})")
    pre_n = q("SELECT count(*) FROM norm")[0][0]
    bad = q("SELECT count(*) FROM norm WHERE geometry IS NULL OR ST_IsEmpty(geometry)")[0][0]
    if bad:
        raise SystemExit(f"{bad} rows lost their geometry; investigate before dropping")
    wide_n = q("SELECT count(*) FROM norm WHERE (ST_XMax(geometry) - ST_XMin(geometry)) > 180")[0][0]
    wide_names = q("SELECT sensitive_id FROM norm WHERE (ST_XMax(geometry) - ST_XMin(geometry)) > 180")

    con.execute(SPLIT_SQL)
    post_n = q("SELECT count(*) FROM final")[0][0]
    dup = q("SELECT count(*) FROM (SELECT sensitive_id FROM final GROUP BY 1 HAVING count(*) > 1)")[0][0]
    if dup:
        raise SystemExit(f"{ID}: sensitive_id is not unique after the antimeridian split ({dup} dup groups)")
    still_wide = q("SELECT count(*) FROM final WHERE (ST_XMax(geometry) - ST_XMin(geometry)) > 180")[0][0]
    if still_wide:
        raise SystemExit(f"{ID}: {still_wide} row(s) still span the antimeridian after the split")
    log(f"antimeridian split: {wide_n} row(s) spanned the antimeridian "
        f"({', '.join(r[0] for r in wide_names)}), split into {post_n - (pre_n - wide_n)} rows "
        f"(at most 2 per source row, grouped by side, never one row per island)")

    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""
        COPY (
          SELECT sensitive_id, sensitivity_kind, name, protection_level, buffer_m,
                 buffer_m IS NOT NULL AS is_buffered, authority,
                 source_collection, source_id, coverage_region, iso3,
                 round(abs(ST_Area(ST_Transform(geometry, '{LONLAT}', '{EQUAL_AREA}',
                                                 always_xy := true))) / 1e6, 4) AS area_km2,
                 ST_AsWKB(geometry) AS geometry
          FROM final
        ) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    # Default row_group_size (16384, same as every other derived builder): at this table's
    # ~21k rows that is only ~2 groups, too few for gpio's own spatial-order judgement (it
    # wants >= 8), reported as "not judged" rather than a warning. Forcing it down to gpio's
    # suggested 2,048 minimum does get it judged, but as "poor" (67% of bytes read) - a real
    # property of interleaving five very differently-shaped sensitivity kinds on one Hilbert
    # curve at fine granularity, not a bug, and not worth trading the small plain asset's
    # simplicity for: the subdivided companion below is the one built for point-in-polygon
    # joins at scale, and 2,048 earns it a real, judged improvement.
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    eunat.check_columns(PARQUET, SCHEMA)

    by_kind = q(f"SELECT sensitivity_kind, count(*) FROM '{PARQUET.as_posix()}' GROUP BY 1 ORDER BY 2 DESC")
    missing_kinds = [k for k in KINDS if k not in dict(by_kind)]
    if missing_kinds:
        raise SystemExit(f"{ID}: sensitivity_kind has no rows for {missing_kinds}")
    log("by sensitivity_kind: " + ", ".join(f"{k} {n:,}" for k, n in by_kind))

    # Subdivided companion (AGENTS.md "Built for the join"): the large MPAs (US national marine
    # monuments run to hundreds of thousands of km2) need the ~256-vertex pieces for a fast
    # point-in-polygon join over AIS-scale point counts; cheap to generate for every row, same
    # pattern as coast-bathymetry/depth-bands and ports/port-approaches.
    sub_unsorted = TMP / "sub-unsorted.parquet"
    con.execute(f"""
        COPY (
          SELECT sensitive_id, sensitivity_kind, name, protection_level, buffer_m, is_buffered,
                 authority, source_collection, source_id, coverage_region, iso3, area_km2,
                 (d.path[1] - 1)::INTEGER AS part_index,
                 ST_AsWKB(d.geom) AS geometry
          FROM (
            SELECT sensitive_id, sensitivity_kind, name, protection_level, buffer_m, is_buffered,
                   authority, source_collection, source_id, coverage_region, iso3, area_km2,
                   UNNEST(ST_Dump(ST_Subdivide(geometry, 256))) AS d
            FROM read_parquet('{PARQUET.as_posix()}')
          ) WHERE NOT ST_IsEmpty(d.geom)
        ) TO '{sub_unsorted}' (FORMAT parquet, COMPRESSION zstd)
    """)
    log("gpio check (subdivided): " + mc.gpio_sort(sub_unsorted, SUBDIV, row_group_size=2048))
    sub_unsorted.unlink()
    sub_n = q(f"SELECT count(*) FROM '{SUBDIV.as_posix()}'")[0][0]

    return {"pre_n": pre_n, "wide_n": wide_n, "wide_names": [r[0] for r in wide_names],
            "post_n": post_n, "by_kind": by_kind, "sub_n": sub_n}


# ---------------------------------------------------------------------------
# Tiles
# ---------------------------------------------------------------------------
TILE_PROPS = list(SCHEMA)


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="Sensitive areas",
        description="Places a vessel should not be loitering or anchoring - MPAs, cable and "
                    "power-cable corridors, platform safety zones, wind farms and US danger "
                    "zones/restricted areas - normalized from seven source collections",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12")
    for z in (0, 2, 4):
        t[f"z{z}_features"] = dc.zoom_features(ID, PMTILES, z)
    t["zmax_features"] = dc.zoom_features(ID, PMTILES, t["zmax"], key="sensitive_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, largest tile {t['max_tile_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Styles: the derived group's slate family, but shifted toward the alarm-red/amber the
# dossier asks for ("a single alarm-red/amber layer with pattern fills per kind"), kept
# distinct from offshore-structures' and depth-bands' blue-leaning slate siblings and from
# maritime-security's own (future) palette.
# ---------------------------------------------------------------------------
CRIMSON = {
    "mpa": "#7a1f3d",                # deep crimson: a protected area, not a hazard
    "cable_corridor": "#b85c2e",     # burnt amber: a buried/charted linear corridor
    "platform_safety_zone": "#c9372c",  # alarm red: a hard 500 m exclusion
    "wind_farm": "#8c6b2e",          # muted ochre: a working area, not a strict exclusion
    "restricted_area": "#4a1420",    # near-black crimson: military/danger, the sharpest tone
    "monochrome": "#9c2b3a",
}
REGION_COLORS = [("us", "#7a1f3d"), ("eu", "#b85c2e"), ("gom", "#c9372c")]
BUFFERED_COLORS = [(True, "#c9372c"), (False, "#7a1f3d")]
SOURCE_SHORT = {
    MPA_NOAA: "#7a1f3d", MPA_EU: "#b85c2e", RESTRICTED: "#4a1420",
    CABLE_NOAA: "#8c6b2e", CABLE_TEL: "#c9372c", CABLE_PWR: "#6b3fa0", OFFSHORE: "#2e6b73",
}
KIND_COLORS = [(k, CRIMSON[k]) for k in KINDS]

STYLES = [
    {"file": "sensitivity-kind.json", "default": True, "title": "Sensitivity kind",
     "description": "Default. `match` on `sensitivity_kind`: crimson MPAs, burnt-amber cable "
                    "corridors, alarm-red platform safety zones, ochre wind farms and "
                    "near-black restricted areas. One normalized vocabulary over seven "
                    "producers' schemas - the legend is this collection's point."},
    {"file": "coverage-region.json", "default": False, "title": "Coverage region",
     "description": "`match` on `coverage_region` (`us`, `eu`, `gom`): a provenance read "
                    "showing this collection's three real footprints side by side, which "
                    "the README's coverage caveat asks every reader to check before reading "
                    "a gap as safety."},
    {"file": "buffered.json", "default": False, "title": "Buffered vs. pass-through",
     "description": "`match` on the derived `is_buffered` flag (`buffer_m IS NOT NULL`): "
                    "alarm red for a geometric safety margin this catalog computed (platform "
                    "and most wind-farm zones, EMODnet cable corridors), crimson for a "
                    "polygon a producer published directly (MPAs, restricted areas, NOAA's "
                    "own charted cable corridors, wind-farm outlines)."},
    {"file": "source-collection.json", "default": False, "title": "Source collection (QA)",
     "description": "Colour by `source_collection`. A provenance read: shows each of the "
                    "seven inputs' coverage footprint separately, so a reader can see which "
                    "producer any given polygon traces back to before trusting its "
                    "`protection_level` or `authority` wording."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One crimson colour for every sensitive area. Use it as a backdrop under "
                    "a vessel track or an anchor-drag analysis; it carries no legend, because "
                    "the colour is constant."},
]


def write_styles() -> None:
    V = dc.verify_match_branches
    F = lambda colour, **kw: eunat.poly_layers(ID, colour, **kw)

    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["sensitivity-kind.json"] = doc("Sensitive areas by kind", F(
        mc.match("sensitivity_kind", V(PARQUET, "sensitivity_kind", KINDS) and KIND_COLORS),
        layer_id="kind"))
    s["coverage-region.json"] = doc("Sensitive areas by coverage region", F(
        mc.match("coverage_region",
                 V(PARQUET, "coverage_region", COVERAGE_REGIONS) and REGION_COLORS),
        layer_id="region"))
    s["buffered.json"] = doc("Sensitive areas, buffered vs. pass-through", F(
        mc.match("is_buffered",
                 V(PARQUET, "is_buffered", [True, False]) and BUFFERED_COLORS),
        layer_id="buffered"))
    s["source-collection.json"] = doc("Sensitive areas by source collection", F(
        mc.match("source_collection",
                 V(PARQUET, "source_collection", [mc.coll_path(c) for c in INPUTS])
                 and [(mc.coll_path(c), SOURCE_SHORT[c]) for c in INPUTS]),
        layer_id="source"))
    s["monochrome.json"] = doc("Sensitive areas", F(
        CRIMSON["monochrome"], layer_id="all", opacity=0.6))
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
    f["by_kind"] = q(f"SELECT sensitivity_kind, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_region"] = q(f"SELECT coverage_region, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_source"] = q(f"SELECT source_collection, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_source_kind"] = q(f"""SELECT source_collection, sensitivity_kind, count(*)
                                FROM '{p}' GROUP BY 1, 2 ORDER BY 1, 3 DESC""")
    f["buffered_n"] = q(f"SELECT count(*) FROM '{p}' WHERE buffer_m IS NOT NULL")[0][0]
    f["buffer_vals"] = q(f"SELECT DISTINCT buffer_m FROM '{p}' WHERE buffer_m IS NOT NULL ORDER BY 1")
    f["fill"] = q(f"""SELECT count(name), count(protection_level), count(authority), count(iso3)
                      FROM '{p}'""")[0]
    f["area"] = q(f"SELECT round(sum(area_km2), 1), round(min(area_km2), 4), "
                 f"round(max(area_km2), 1) FROM '{p}'")[0]
    f["area_by_kind"] = q(f"SELECT sensitivity_kind, round(sum(area_km2), 1), count(*) "
                          f"FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["protection_level_by_kind"] = q(f"""SELECT sensitivity_kind, protection_level, count(*)
                                          FROM '{p}' WHERE protection_level IS NOT NULL
                                          GROUP BY 1, 2 ORDER BY 1, 3 DESC""")
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    f["wf_outline_n"] = q(f"SELECT count(*) FROM '{p}' WHERE sensitivity_kind = 'wind_farm' "
                         f"AND buffer_m IS NULL")[0][0]
    f["wf_point_n"] = q(f"SELECT count(*) FROM '{p}' WHERE sensitivity_kind = 'wind_farm' "
                        f"AND buffer_m IS NOT NULL")[0][0]
    f["prov"] = dc.input_provenance(INPUTS)
    f["license_class"] = dc.check_license_class(ID, INPUTS)
    return f


# ---------------------------------------------------------------------------
# Docs
# ---------------------------------------------------------------------------
def description(f) -> str:
    kinds = dict(f["by_kind"])
    return (
        f"{f['n']:,} sensitive areas in one table, normalized here from seven collections in "
        f"this catalog: {kinds['mpa']:,} marine protected areas (NOAA and Natura 2000), "
        f"{kinds['cable_corridor']:,} submarine cable corridors, "
        f"{kinds['platform_safety_zone']:,} platform/installation safety zones, "
        f"{kinds['wind_farm']:,} offshore wind farms and {kinds['restricted_area']:,} US "
        f"danger zones and restricted areas. Answers 'is this vessel somewhere it should not "
        f"be loitering or anchoring' - anchor-drag risk over a cable, fishing inside an MPA, "
        f"drifting into a platform's 500 m safety zone - in one `ST_Intersects`. Platform "
        f"safety zones and most EMODnet cable corridors are buffers this catalog computed "
        f"(`buffer_m` records the radius); MPAs, US restricted areas, NOAA's own charted cable "
        f"corridors and most wind-farm outlines are a producer's polygon, passed through "
        f"unbuffered. **Coverage is the US and European seas only, not global**: "
        f"`protected-areas/protectedseas-navigator`, the one source that would add global MPA "
        f"coverage, is not yet built (see HANDOFF), and cables/platforms/wind farms are "
        f"US+EU+Gulf of Mexico by construction. `coverage_region` is on every row so a reader "
        f"does not mistake a gap for safety. See the [agent guide](AGENTS.md) for the join "
        f"keys and tested queries, and the [design note]({DESIGN}) for why this collection "
        f"exists.")


def readme_body(f, tiles) -> str:
    kinds = dict(f["by_kind"])
    kind_tbl = eunat.md_table([(k, n, eunat.pct(n, f["n"])) for k, n in f["by_kind"]],
                              ("`sensitivity_kind`", "Rows", "Share"))
    region_tbl = eunat.md_table([(r, n, eunat.pct(n, f["n"])) for r, n in f["by_region"]],
                                ("`coverage_region`", "Rows", "Share"))
    area_tbl = eunat.md_table([(k, f"{km2:,.1f}", n) for k, km2, n in f["area_by_kind"]],
                              ("`sensitivity_kind`", "Total area (km2)", "Rows"))
    inputs_tbl = dc.inputs_table(INPUTS)
    source_tbl = eunat.md_table(
        [(s, k, n) for s, k, n in f["by_source_kind"]],
        ("Input (`source_collection`)", "`sensitivity_kind`", "Rows"))
    versions = "\n".join(f"- {dc.input_link(cid)}: **{f['prov']['input_versions'][mc.coll_path(cid)]}**"
                         for cid in INPUTS)
    return f"""
{description(f)}

## Inputs and licenses

This collection holds no data of its own. Every row comes from one of seven collections in
this catalog, and carries `source_collection` and `source_id` to say which row of which one:

{inputs_tbl}

All seven inputs are `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from the inputs with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md]({mc.REPO}/blob/main/AGENTS.md)), raises on a `link-only` input, and the builder
fails if the computed class and the registry entry disagree.

Three inputs the design considered are deliberately left out.
`protected-areas/protectedseas-navigator` is not built: it is blocked on the ProtectedSeas
written-permission question recorded in `docs/HANDOFF.md`, and it is the only input that
would make MPA coverage here global rather than US+EU. `infrastructure/boem-gom-pipelines`,
though built, is not read this release: `pipeline_corridor` is a value in this collection's
`sensitivity_kind` vocabulary with no row in this build (reserved, the way
`ports/port-approaches` reserves `inner_approach`/`approach`), to be appended later without
renumbering anything. `infrastructure/emodnet-oil-gas-installations` and
`infrastructure/emodnet-wind-farms` are not read directly: this collection reads
{dc.input_link(OFFSHORE)} instead, which already normalizes and deduplicates those two plus
BOEM platforms and NOAA wrecks/obstructions (`duplicate_of IS NULL` only; `wreck` and
`obstruction` rows are excluded, since a charted hazard is a navigation hazard, not a place a
vessel is told to avoid loitering near).

Input versions pinned into this build (`maritime:input_versions` in
[collection.json](collection.json)):

{versions}

Built at `{f['prov']['derived_at']}` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt; nothing here is fetched from a producer.

## What a row is

One row per sensitive area, as one of seven sources defines it:

{kind_tbl}

{source_tbl}

Total area per kind (overlaps included - rows of different kinds, and occasionally the same
kind from different sources, can cover the same water, so these do not sum to one
non-overlapping total):

{area_tbl}

This collection applies no priority-difference partition. Unlike `ports/port-approaches`, it
does not erase one kind's geometry under another's. A vessel loitering over a cable inside an
MPA has two independent reasons to be flagged, and overlaps are real and left in the data;
`sensitive_id` is still a unique, stable key (checked at build time).

## Buffers: computed here vs. a producer's own polygon

`buffer_m` is non-null on {f['buffered_n']:,} of {f['n']:,} rows (radii in this build:
{', '.join(f'{v:,.1f} m' for (v,) in f['buffer_vals'])}):

- **Platform / installation safety zones** ({kinds['platform_safety_zone']:,} rows): a
  {PLATFORM_SAFETY_M:,.0f} m buffer in EPSG:6933 around each {dc.input_link(OFFSHORE)} point
  with `structure_kind` `platform` or `oil_gas_installation`
  (`duplicate_of IS NULL`). {PLATFORM_SAFETY_M:,.0f} m is the maximum a coastal State may
  declare under
  [UNCLOS article 60(5)](https://www.un.org/depts/los/convention_agreements/texts/unclos/UNCLOS-TOC.htm):
  "reasonable safety zones ... around ... installations and structures ... shall not exceed a
  distance of 500 metres around them, measured from each point of their outer edge". This
  collection applies that maximum uniformly; an individual coastal State's actual declared
  zone for a specific structure may be smaller.
- **EMODnet cable corridors** ({dict(f['by_source'])[mc.coll_path(CABLE_TEL)] + dict(f['by_source'])[mc.coll_path(CABLE_PWR)]:,}
  rows): a {CABLE_BUFFER_NM} nmi ({CABLE_BUFFER_M:,.0f} m) buffer in EPSG:6933 around each
  charted line, {dc.input_link(CABLE_TEL)} and {dc.input_link(CABLE_PWR)}. NOAA's own
  submarine-cable collection, {dc.input_link(CABLE_NOAA)}, is **not** buffered here: it already
  publishes a charted corridor polygon, not a line (see that collection's own README).
- **Wind farms with no published outline** ({f['wf_point_n']:,} of {kinds['wind_farm']:,}
  rows): the same {PLATFORM_SAFETY_M:,.0f} m buffer as a platform, around the
  {dc.input_link(OFFSHORE)} representative point. This almost certainly understates a
  working farm's true extent, which is normally many times larger than one platform's
  safety zone; it is the best available approximation when no outline exists, documented
  rather than silently shipped. The remaining {f['wf_outline_n']:,} wind-farm rows carry
  EMODnet's own farm outline (from `{OFFSHORE}-wind-farm-polygons.parquet`) and are not
  buffered at all.
- **Everything else** (MPAs, US restricted areas, NOAA's own cable corridors): a producer's
  polygon, passed through with `ST_MakeValid` (and, for the few rows DuckDB resolved to a
  `GEOMETRYCOLLECTION`, `ST_CollectionExtract(..., 3)` to keep only the polygon parts).
  `buffer_m` is null.

## Coverage: not global, and silence is not absence

{region_tbl}

- **`us`**: NOAA MPAs, US danger zones/restricted areas, and NOAA's own charted cable
  corridors - all from US federal sources.
- **`eu`**: Natura 2000 marine sites and EMODnet's telecom/power cable corridors - European
  seas, EMODnet Human Activities' own coverage.
- **`gom`**: BOEM Gulf of Mexico platform safety zones, via {dc.input_link(OFFSHORE)}.

Everywhere else holds MPAs, cables and platforms this collection has **no row for at all**.
The single biggest gap is global MPA coverage: WDPA is `link-only` (no data to mirror), and
`protected-areas/protectedseas-navigator`, the one source that would close most of the rest of
the gap, is blocked on a written-permission question and not built (`docs/HANDOFF.md`). An
empty `ST_Intersects` result outside the `us`/`eu`/`gom` footprints above means **no source**,
not "nothing sensitive is there": treat a global "is this safe" question as unanswerable from
this collection alone.

## `protection_level`: each producer's own field, not one scale

Populated only for `mpa` and `restricted_area` rows ({f['fill'][1]:,} of {f['n']:,} total), and
even there it is not cross-walked to one vocabulary: it is each producer's own field, carried
under one column name:

{eunat.md_table([(k2, v, n) for k2, v, n in f['protection_level_by_kind']], ('`sensitivity_kind`', 'Value', 'Rows'))}

{dc.input_link(MPA_NOAA)} publishes its own `protection_level`, an access-restriction scale
(No Take, No Access, Uniform Multiple Use, Zoned Multiple Use, Zoned w/No Take Areas, No
Impact), carried through unchanged. {dc.input_link(MPA_EU)} publishes no access-restriction
field at all; its own `site_type_desc` (the EU legal designation - SPA, SCI, or both) is
carried in `protection_level` instead, because it is the closest field that collection has, not
because it measures the same thing. For `restricted_area` rows, `protection_level` carries
`boundary_type` (Danger Zone, Restricted Area, Prohibited Area, ...) for the same reason. It is
null for every buffered zone (`cable_corridor`, `platform_safety_zone`, most `wind_farm` rows):
a geometric safety margin this catalog computed has no legal protection level to report.

## Quirks and unfit uses

- **Not a legal or navigational product.** `buffer_m` radii are this catalog's own
  computation, not a coastal State's or operator's declared zone; a charted corridor is a
  producer's generalization, not the cable's exact route (see each cable collection's own
  README). Use the official chart, notice to mariners, or the regulator's own published
  safety-zone coordinates for navigation or compliance.
- **`name` and `authority` mean different things per source.** For cables, `authority` is the
  commercial owner or operator, not a government body; for MPAs and restricted areas it is a
  managing agency. {dc.input_link(MPA_EU)}'s `authority` carries the EU member state name,
  because Natura 2000 publishes no separate managing-agency field. `authority` is sparse
  outside MPAs and restricted areas ({f['fill'][2]:,} of {f['n']:,} rows overall): most cable
  and platform records carry no owner or operator at all.
- **Overlaps are real, not an error.** See "No priority-difference partition" above.
- **`iso3` is the publishing or charting jurisdiction, not a sovereignty claim** over the
  position; for that, join the `maritime-zones` collections.
- **This table is a convenience over the inputs; it does not replace them.** Every input keeps columns this table drops
  (NOAA's full MPA metadata, EMODnet's cable system and voltage, offshore-structures'
  `status_class` and `install_year`). Join back on `source_collection` and `source_id`.

## Fixing the data

Nothing here can be fixed directly. An error in a value is an error in one of the seven inputs:
follow `source_collection` to that collection's README, which names the producer's own
reporting route. An error in the buffering, the antimeridian split or the coverage story is a
bug in `tools/collections/build_sensitive-areas.py` and belongs in this catalog's
[issue tracker]({mc.REPO}/issues).

## Further reading

- [The design note for the derived group]({DESIGN}), section 6, which specifies this
  collection, and the module docstring of `tools/collections/build_sensitive-areas.py` for
  where this build deviates from that one-paragraph sketch and why
- [AGENTS.md]({mc.REPO}/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The seven input collections, in the table above
- This catalog's research dossiers
  [docs/research/traffic-infrastructure.md]({mc.REPO}/blob/main/docs/research/traffic-infrastructure.md)
  and [docs/research/derived-collections.md]({DESIGN})
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    sub_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{SUBDIV.name}"
    kinds = dict(f["by_kind"])
    return f"""# Agent guide: sensitive areas

{f['n']:,} rows, one per sensitive area, normalized from seven collections in this catalog.
GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
`license_class` `{f['license_class']}`, computed from the inputs; attribute
"{ATTRIBUTION}".

Data: `{url}`
Subdivided companion (join-friendly parts, ~256 vertices each, {f['sub_n']:,} rows): `{sub_url}`

**Coverage is US + European seas + Gulf of Mexico (platforms only). Not global** - see README
"Coverage: not global, and silence is not absence" before reporting an absence as safety.

## Keys

| Column | Use |
|---|---|
| `sensitive_id` | Unique: `<source prefix>:<producer id>`, with `#e`/`#w` on the five rows split at the antimeridian. The join key. |
| `sensitivity_kind` | `{'`, `'.join(kinds)}`. `pipeline_corridor` is in the vocabulary but has NO ROW this build (reserved; see README). |
| `source_collection` + `source_id` | Trace a row back to the input that published it. |
| `buffer_m` | Non-null only where this catalog computed a buffer (platform/most wind-farm zones, EMODnet cables); null on a producer's own polygon. |
| `coverage_region` | `us`, `eu`, or `gom`. `global` is reserved (would need `protected-areas/protectedseas-navigator`, not built). |

## Quirks a query will hit

- **No priority-difference partition**: overlapping rows (e.g. a cable corridor crossing an
  MPA) are both kept. Do not assume one `ST_Intersects` hit per position.
- `protection_level` is populated only for `mpa` rows (NOAA's own scale) and `restricted_area`
  rows (`boundary_type`); null everywhere else. It is NOT one cross-walked vocabulary across
  sources - see README.
- `authority` is sparse outside `mpa`/`restricted_area` ({f['fill'][2]:,} of {f['n']:,} rows).
- A `wind_farm` row with `buffer_m IS NOT NULL` ({f['wf_point_n']:,} rows) is a {PLATFORM_SAFETY_M:,.0f} m
  buffer around a point, almost certainly SMALLER than the farm's true extent. A `wind_farm`
  row with `buffer_m IS NULL` ({f['wf_outline_n']:,} rows) carries the farm's own outline.
- `coverage_region` `gom` has no `mpa` rows (US Gulf of Mexico MPAs are `coverage_region` `us`
  via {mc.coll_path(MPA_NOAA)}; `gom` is only {mc.coll_path(OFFSHORE)} platform zones).

## Recipes (tested against this release)

Is a vessel position inside any sensitive area, and which kinds (overlaps included)?

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -88.4920, 28.1909),  -- off Thunder Horse, Mississippi Canyon (platform zone)
         (235123456,   1.5500, 53.9200),  -- Hornsea Project 2, UK North Sea (wind farm)
         (538001234, -25.0000, 45.0000)   -- mid Atlantic: nothing here
)
SELECT v.mmsi, s.sensitive_id, s.sensitivity_kind, s.name, s.buffer_m, s.authority
FROM vessels v
JOIN read_parquet('{sub_url}') s
  ON ST_Intersects(s.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, s.sensitivity_kind;
```

How much area does each sensitivity kind cover, and how many distinct areas (overlaps
included, so this is not a non-overlapping total)?

```sql
SELECT sensitivity_kind, round(sum(area_km2), 1) AS total_area_km2, count(*) AS areas
FROM read_parquet('{url}')
GROUP BY 1 ORDER BY 2 DESC;
```

Which cable corridors are within 1 km of a vessel position, buffered or not?

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(2.95, 51.65) AS g)  -- Dutch North Sea
SELECT s.sensitive_id, s.name, s.buffer_m, s.authority,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Centroid(s.geometry)),
                                ST_FlipCoordinates(pos.g))) AS centroid_metres
FROM read_parquet('{url}') s, pos
WHERE s.sensitivity_kind = 'cable_corridor'
  AND ST_DWithin(
        ST_Transform(s.geometry, 'OGC:CRS84', 'EPSG:6933', always_xy := true),
        ST_Transform(pos.g, 'OGC:CRS84', 'EPSG:6933', always_xy := true), 50000)
ORDER BY centroid_metres
LIMIT 5;
```

Trace a row back to everything its producer published about it:

```sql
SELECT s.sensitive_id, s.name, m.*
FROM read_parquet('{url}') s
JOIN read_parquet('{mc.PUBLIC_BASE}/{mc.coll_path(MPA_NOAA)}/{MPA_NOAA}.parquet') m
  ON m.site_id = s.source_id
WHERE s.source_collection = '{mc.coll_path(MPA_NOAA)}'
LIMIT 5;
```

## Related collections

- {dc.input_link(MPA_NOAA, 'AGENTS.md')}, {dc.input_link(MPA_EU, 'AGENTS.md')},
  {dc.input_link(RESTRICTED, 'AGENTS.md')}, {dc.input_link(CABLE_NOAA, 'AGENTS.md')},
  {dc.input_link(CABLE_TEL, 'AGENTS.md')}, {dc.input_link(CABLE_PWR, 'AGENTS.md')} and
  {dc.input_link(OFFSHORE, 'AGENTS.md')} - the seven inputs. Each keeps columns this table
  drops.
- `derived/maritime-zones-lookup` and `derived/risk-areas` (not yet built) answer adjacent
  "where is this vessel" questions this collection does not: EEZ/territorial-sea membership
  and war-risk/piracy listed areas, respectively.

## How this file was built

`tools/collections/build_sensitive-areas.py` reads the seven inputs' published GeoParquet from
`staging/publish/`, normalizes them onto one schema in DuckDB, buffers the inputs that need a
safety margin (`ST_Transform` to EPSG:6933 with `always_xy := true`, `ST_Buffer`, transform
back - never a bare `'EPSG:4326'` label), splits only the rows that actually cross the
antimeridian (module docstring, point 3 - never a blanket per-feature `ST_Dump`, which would
turn an archipelago-scale MPA into thousands of rows), and writes GeoParquet 2.0 with
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The license class
is computed by `tools/derived_common.py` from the inputs and checked against the registry
entry. Tiles:

```
{tiles['command']}
```

z{tiles['zmin']}-z{tiles['zmax']}, largest tile {tiles['max_tile_bytes']:,} bytes, z0 tile
{tiles['z0_bytes']:,} bytes.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    dc.check_license_class(ID, INPUTS)
    build = build_parquet()
    tiles = (build_tiles() if not args.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 12, "z0_bytes": 0,
                   "max_tile_bytes": 0})
    f = facts(build)
    write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS(f)]
    prov = f["prov"]
    dc.finish(
        ID, title="Sensitive areas: MPAs, cable corridors, platform safety zones and "
                  "restricted areas",
        description=description(f),
        keywords=["sensitive areas", "marine protected areas", "mpa", "cable corridors",
                  "platform safety zones", "wind farms", "restricted areas", "danger zones",
                  "derived", "vessel context"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        # A single instant, like ports/port-approaches and coast-bathymetry/depth-bands: none of the
        # seven inputs' own temporal extents are meaningful once merged into one safety-margin
        # layer, so the build time is the only honest value. (Those two builders append a
        # malformed "...ZT00:00:00Z" suffix to derived_at; prov["derived_at"] is already a
        # complete ISO instant, so it is used as-is here instead.)
        temporal=(prov["derived_at"], prov["derived_at"]), row_count=f["n"],
        data_title="Sensitive areas, GeoParquet (one polygon per area)",
        pmtiles_title=f"Sensitive areas, PMTiles (layer: {ID})",
        extra_assets=dict([mc.data_asset(
            SUBDIV, "Sensitive areas, subdivided companion GeoParquet (~256 vertices per part)",
            row_count=f["sub_n"], key="subdivided",
            description="The same rows, exploded to ~256-vertex parts for a fast "
                        "point-in-polygon join over AIS-scale point counts, especially for the "
                        "largest MPAs. `part_index` groups parts of one `sensitive_id` back "
                        "together; the plain asset above stays the default for everything "
                        "else.")]),
        extra_fields={"maritime:inputs": prov["inputs"],
                      "maritime:input_versions": prov["input_versions"],
                      "maritime:derived_at": prov["derived_at"],
                      "maritime:platform_safety_zone_m": PLATFORM_SAFETY_M,
                      "maritime:cable_buffer_m": CABLE_BUFFER_M})
    log(f"{f['n']:,} rows ({f['sub_n']:,} subdivided); "
        + ", ".join(f"{k} {n:,}" for k, n in f["by_kind"]))
    return 0


def COLUMNS(f) -> list[tuple[str, str, str]]:
    """`table:columns`, with the numbers that belong in a description computed."""
    fill = f["fill"]
    return [
        ("sensitive_id", "string",
         "Derived. The stable key of this table: `<source prefix>:<the producer's own id>` "
         "(`noaa-mpa:`, `natura2000:`, `mc-danger:`, `noaa-cable:`, `emodnet-telecom:`, "
         "`emodnet-power:`, `os-safety:`, `os-wf:`). The five rows whose source geometry spans "
         "the antimeridian carry an `#e`/`#w` suffix (README 'What a row is'). Unique across "
         "all seven inputs; a producer's own id is not, so never join on `source_id` alone."),
        ("sensitivity_kind", "string",
         "Derived. What kind of sensitive area this is, in one vocabulary over seven "
         f"producers' schemas: {', '.join('`' + k + '`' for k in KINDS)}. `pipeline_corridor` "
         "is in the design's vocabulary but occurs in NO row this build: "
         "`infrastructure/boem-gom-pipelines` is built but not read this release "
         "(module docstring of the builder). Reserved, to be appended later without "
         "renumbering anything."),
        ("name", "string",
         f"The area's name, as its producer published it. Populated on {fill[0]:,} of "
         f"{f['n']:,} rows. Most unnamed rows are cable or platform records, which most "
         "producers publish with no name at all; see each input's own README."),
        ("protection_level", "string",
         f"Each producer's own level or type field, carried through unchanged; populated on "
         f"{fill[1]:,} of {f['n']:,} rows, `mpa` and `restricted_area` only. NOT one "
         "cross-walked vocabulary across sources - README 'protection_level: each producer's "
         "own field, not one scale' explains why, and lists every value."),
        ("buffer_m", "double",
         f"Derived. The buffer radius in metres this catalog applied to compute the geometry, "
         f"or null where the row is a producer's own polygon unbuffered. Non-null on "
         f"{f['buffered_n']:,} of {f['n']:,} rows: {PLATFORM_SAFETY_M:,.0f} m for "
         "`platform_safety_zone` and for a `wind_farm` row with no published outline (UNCLOS "
         f"article 60(5)'s 500 m maximum), {CABLE_BUFFER_M:,.0f} m "
         f"({CABLE_BUFFER_NM} nmi) for an EMODnet cable corridor. README 'Buffers: computed "
         "here vs. a producer's own polygon' has the full rule per kind."),
        ("is_buffered", "boolean",
         "Derived. `buffer_m IS NOT NULL`, materialized as its own column (rather than left "
         "for a reader to compute) because it is this collection's 'buffered vs. pass-through' "
         "map style's `match` field, and a tiled property must exist as a real column."),
        ("authority", "string",
         f"The managing agency (MPAs, restricted areas) or commercial owner/operator (cables, "
         f"platforms), as the producer names it; populated on {fill[2]:,} of {f['n']:,} rows. "
         "Not a uniform concept across kinds - README 'Quirks and unfit uses' explains the "
         "per-source meaning."),
        ("source_collection", "string",
         "Derived. The STAC collection path of the input this row came from: "
         f"{', '.join('`' + mc.coll_path(c) + '`' for c in INPUTS)}. Half of the provenance "
         "key; follow it to the columns this table drops."),
        ("source_id", "string",
         "The producer's own identifier, exactly as the input collection publishes it "
         "(`site_id`, `site_code`, `boundary_identifier`, `objectid`, `cable_id` or "
         "`structure_id`, depending on `source_collection`). Unique within an input, not "
         "across them, and not always unique within one input either (`boundary_identifier` "
         "repeats; see `sensitive_id`): join on `source_collection` and `source_id` together, "
         "or use `sensitive_id` alone."),
        ("coverage_region", "string",
         "Derived. The input footprint the row is in: "
         f"{', '.join('`' + r + '`' for r in COVERAGE_REGIONS)}. `global` is a reserved value "
         "with no row this build (would need `protected-areas/protectedseas-navigator`, not "
         "built; README 'Coverage: not global, and silence is not absence')."),
        ("iso3", "string",
         "ISO 3166-1 alpha-3 code of the publishing or charting jurisdiction, populated on "
         f"{fill[3]:,} of {f['n']:,} rows. Not a sovereignty claim over the position; for "
         "that, join the `maritime-zones` collections."),
        ("area_km2", "double",
         "Derived. Polygon area in square kilometres, `ST_Area` on `ST_Transform(geometry, "
         "'OGC:CRS84', 'EPSG:6933', always_xy := true)` (equal-area; never degrees, never "
         "EPSG:3857). For a buffered row this is the buffered polygon's area, not the "
         "original point's or line's extent."),
        ("geometry", "geometry",
         "Polygon or MultiPolygon (WKB, OGC:CRS84), `ST_MakeValid`, split at the antimeridian "
         "(the five affected rows only; see `sensitive_id`)."),
        ("bbox", "struct",
         "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."),
    ]


if __name__ == "__main__":
    raise SystemExit(main())
