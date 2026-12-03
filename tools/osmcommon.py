"""OpenStreetMap maritime features via the Overture base theme.

Copied from the sibling global-airports-catalog, where fetch() extracted the one
Overture slice that catalog needed (`subtype = 'airport'`). Maritime features are
spread over several Overture theme/type pairs, so the slice is named per extract
here instead of hard-coded, and `EXTRACTS` is the one place a builder states it.

**The filters below are placeholders.** The exact Overture types, subtypes,
classes and OSM keys each collection needs are for the builder of that collection
to establish from the OSM wiki and the Overture schema, to cite in
`docs/research/`, and to record here. Nothing in this file has been verified
against an Overture release yet, and no builder should trust an entry it did not
check. Keep the structure; replace the values.

fetch(name) extracts one named slice, once, to
sources/overture/<name>_<release>.parquet. connect(name) returns DuckDB with a
view `osm` over it.
"""
from __future__ import annotations

import duckdb

from marcommon import SOURCES, entry, log

# One entry per extract a builder needs. `theme` and `type` are the Overture
# partition keys; `where` is the SQL predicate that narrows the partition to the
# features the collection publishes; `registry_id` names the collection whose
# registry entry carries the `overture_release` this extract is pinned to.
#
# PLACEHOLDERS, in the shape the builders will fill in:
EXTRACTS: dict[str, dict[str, str]] = {
    # "harbours": {
    #     "theme": "base", "type": "water",
    #     "where": "subtype = 'harbor'",            # verify against the release
    #     "registry_id": "osm-harbours",
    # },
    # "water_polygons": {
    #     "theme": "base", "type": "water",
    #     "where": "subtype IN ('ocean', 'sea')",   # verify against the release
    #     "registry_id": "osm-water-polygons",
    # },
}

# Tag value groupings a builder decodes a coded column from. Each list must be
# traceable to the OSM wiki page for its key before it is used; these are empty
# until a builder fills one in and cites it.
TAG_GROUPS: dict[str, list[str]] = {
    # "seamark_type_port": [...],      # OSM wiki Key:seamark:type
    # "man_made_coastal": [...],       # OSM wiki Key:man_made
}


def spec(name: str) -> dict[str, str]:
    try:
        return EXTRACTS[name]
    except KeyError:
        raise SystemExit(
            f"no Overture extract named {name!r} in tools/osmcommon.py EXTRACTS. "
            "Add it, with the theme, type and predicate cited in docs/research/."
        ) from None


def release(name: str) -> str:
    """The pinned Overture release, from the registry entry of the collection that uses it."""
    return entry(spec(name)["registry_id"])["overture_release"]


def cache_path(name: str):
    return SOURCES / "overture" / f"{name}_{release(name)}.parquet"


def fetch(name: str) -> str:
    """Extract one slice of one Overture release to the source cache. Returns the release."""
    s = spec(name)
    p = cache_path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        log("osm", f"extracting {s['where']} from Overture {release(name)} "
                   f"theme={s['theme']} type={s['type']} (S3, anonymous)")
        con = duckdb.connect()
        con.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';"
                    "SET memory_limit='4GB'")
        src = (f"s3://overturemaps-us-west-2/release/{release(name)}"
               f"/theme={s['theme']}/type={s['type']}/*")
        tmp = p.with_suffix(".part.parquet")
        con.execute(f"""COPY (SELECT * FROM read_parquet('{src}', hive_partitioning=1)
                        WHERE {s['where']}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)""")
        tmp.rename(p)
    return release(name)


# The columns every maritime OSM builder starts from: Overture's own identity and
# name columns, the OSM id behind them, and the raw `source_tags` map. A builder
# adds the `source_tags['<key>']` projections its own collection documents, which
# is where the maritime keys (seamark:*, harbour, man_made, route, wetland) belong.
FLAT = """
CREATE OR REPLACE TEMP VIEW osm AS
SELECT
  id,
  CASE left(sources[1].record_id, 1) WHEN 'n' THEN 'node' WHEN 'w' THEN 'way' WHEN 'r' THEN 'relation' END AS osm_type,
  try_cast(regexp_extract(sources[1].record_id, '^[nwr](\\d+)', 1) AS BIGINT) AS osm_id,
  try_cast(regexp_extract(sources[1].record_id, '@(\\d+)$', 1) AS INTEGER) AS osm_version,
  try_cast(sources[1].update_time AS TIMESTAMP) AS osm_updated,
  subtype,
  class,
  names."primary" AS name,
  names.common['en'] AS name_en,
  wikidata,
  source_tags,
  geometry
FROM read_parquet('{path}')
"""


def connect(name: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute("SET memory_limit='4GB'")
    con.execute(FLAT.replace("{path}", cache_path(name).as_posix()))
    return con


OSM_URL_SQL = "'https://www.openstreetmap.org/' || osm_type || '/' || osm_id"
