#!/usr/bin/env python3
"""Build the `ports/osm-harbours` collection end to end.

    python3 tools/collections/build_osm-harbours.py [--refresh] [--skip-tiles]

Seven global Overpass queries, one per tag in `osmcommon.HARBOUR_TAGS`, read through
GDAL's OSM driver (which assembles multipolygon relations), deduplicated by OSM id and
written as one mixed point-and-polygon table:

  staging/publish/ports/osm-harbours/osm-harbours.parquet
  staging/publish/ports/osm-harbours/osm-harbours.pmtiles
  catalog/ports/osm-harbours/{collection.json,README.md,AGENTS.md,styles/*.json}

The tag set, each tag's OSM-wiki definition and taginfo count, the tags considered and
rejected, and the S-57 CATHAF/CATACH code lists the category columns are decoded from are
all in tools/osmcommon.py. Every number in the generated documentation is computed here.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import marcommon as mc  # noqa: E402
import osmcommon as oc  # noqa: E402
from eunat import md_table, poly_layers  # noqa: E402
from marcommon import match, step, style_doc, write_collection, write_readme  # noqa: E402

ID = "osm-harbours"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
DARK, ANCHOR, LIGHT = oc.PALETTE[ID]
ATTRIBUTION = f"{oc.ATTRIBUTION} (ODbL)"
CEA = "+proj=cea +lat_ts=30 +datum=WGS84 +units=m"

# The amber family, at the dark/brown position so the collection stays distinct from
# ports/nga-world-port-index's mid gold in a card grid (docs/research/styles-plan.md).
KIND_COLORS = [("port", "#5c3708"), ("harbour", "#a06a12"), ("harbour_basin", "#c9922b"),
               ("anchorage", "#d9b24a"), ("marina", "#ffd27a")]
TAG_COLORS = [("industrial=port", "#4a2c06"), ("landuse=harbour", "#6d410c"),
              ("seamark:type=harbour", "#a06a12"), ("harbour=yes", "#c08626"),
              ("seamark:type=harbour_basin", "#d4a03c"), ("seamark:type=anchorage", "#e4bf62"),
              ("leisure=marina", "#ffd27a")]
GEOM_COLORS = [("area", "#7a4e0a"), ("point", "#d9a53c"), ("line", "#8c6f3f")]
NAME_COLORS = [("named", "#8a5a0e"), ("unnamed", "#e8c57e")]
CATEGORY_RAMP = ["#4a2c06", "#6d410c", "#8a5a0e", "#a06a12", "#b8832a", "#c9922b",
                 "#d9b24a", "#e8c57e", "#ffd27a"]
AREA_RAMP = ["#5c3708", "#8a5a0e", "#b8832a", "#d9b24a", "#ffd27a"]
CATEGORY_CAP = 8        # legend classes before "other category" / "not stated"

TILE_PROPS = ["harbour_id", "osm_type", "osm_id", "name", "harbour_kind", "primary_tag",
              "source_tags", "geometry_kind", "name_status", "harbour_category",
              "harbour_category_primary", "harbour_category_group", "harbour_category_desc",
              "anchorage_category", "anchorage_category_desc", "operator", "area_km2",
              "vertex_count"]
MAX_ZOOM = "12"

STYLES = [
    {"file": "harbour-kind.json", "default": True, "title": "What kind of harbour (5 classes)",
     "description": "The default. Dark amber for a commercial port area (`industrial=port` or "
                    "`landuse=harbour`), mid amber for a harbour (`seamark:type=harbour` or "
                    "`harbour=yes`), gold for a harbour basin, light gold for a charted "
                    "anchorage, pale gold for a leisure marina. `harbour_kind` is derived: it "
                    "collapses the seven OSM tags this collection is built from into the five "
                    "things a row can be, most specific commercial reading first. Read it first, "
                    "because the marinas outnumber everything else and are usually not what a "
                    "commercial-shipping question is about."},
    {"file": "harbour-category.json", "default": False,
     "title": "Charted harbour category (CATHAF)",
     "description": "The nautical-chart category from `seamark:harbour:category`, decoded "
                    "against the S-57 CATHAF list on the OSM wiki's "
                    f"[Seamarks/Harbours]({oc.CATHAF_PAGE}) page: marina, fishing, ferry, "
                    "container, cargo, tanker and so on, capped at the "
                    f"{CATEGORY_CAP} most common with \"other category\" and \"not stated\" "
                    "classes so the legend stays readable. This is the only column that says "
                    "what a port actually handles, and most rows do not carry it — the "
                    "\"not stated\" class is the honest majority."},
    {"file": "source-tag.json", "default": False, "title": "Which OSM tag put it here",
     "description": "One amber step per tag in the seven-tag query set, assigned by the same "
                    "precedence as `harbour_kind`, so a feature tagged twice is drawn as its "
                    "most specific tag. A provenance read: it shows that the seamark tagging "
                    "and the land-use tagging cover different parts of the world, and which "
                    "regions have which."},
    {"file": "geometry-kind.json", "default": False, "title": "Areas, points and lines",
     "description": "Dark amber where the harbour is mapped as an area, gold where it is a "
                    "single node, dull amber for the handful mapped as an open way. It matters "
                    "for the join: only the areas support a point-in-polygon \"is this vessel "
                    "inside the port\" test, and the points need a distance threshold instead."},
    {"file": "area-size.json", "default": False, "title": "Mapped area (km², five bands)",
     "description": "Five dark-to-pale amber bands on the derived `area_km2`, cut at the "
                    "quintiles of the mapped areas in this release. Points and lines have no "
                    "area and fall to the base colour. The spread is four orders of magnitude: "
                    "a pontoon marina against a whole industrial estuary, both tagged the same "
                    "way."},
    {"file": "name-presence.json", "default": False, "title": "Named or unnamed",
     "description": "Amber where the feature carries a `name` or a `seamark:name`, pale where "
                    "it carries neither. A completeness read rather than a geographic one: an "
                    "unnamed harbour polygon is still a usable port-area boundary, but it "
                    "cannot be matched to the World Port Index or to a vessel's reported "
                    "destination by name."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "Every feature in one low-opacity amber with a crisper outline, for use as "
                    "a backdrop under vessel tracks or another collection. No legend, by design."},
]

LAYERS = {"points": "point", "lines": "line", "multipolygons": "area",
          "multilinestrings": "line", "other_relations": "collection"}


def log(msg):
    mc.log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: read the seven extracts
# ---------------------------------------------------------------------------
def read_sql(conf: str) -> str:
    """One UNION ALL over (seven tag extracts) x (five OSM-driver layers).

    Each branch filters on the tag that was queried, because Overpass's `(._;>;)`
    recursion also returns the member nodes and ways of every matching relation, and a
    member that happens to carry tags of its own is reported by the driver as well.
    """
    parts = []
    for tag in oc.HARBOUR_TAGS:
        src = (mc.source_dir(ID) / (tag["name"] + ".osm")).as_posix()
        kcol = oc.col(tag["key"])
        for lyr, kind in LAYERS.items():
            osm_type = ("'node'" if lyr == "points" else
                        "'way'" if lyr == "lines" else
                        "CASE WHEN osm_way_id IS NOT NULL THEN 'way' ELSE 'relation' END"
                        if lyr == "multipolygons" else "'relation'")
            oid = "coalesce(osm_way_id, osm_id)" if lyr == "multipolygons" else "osm_id"
            parts.append(f"""
                SELECT {osm_type} AS osm_type, {oid}::BIGINT AS osm_id,
                       '{kind}' AS raw_kind, '{tag['name']}' AS src_tag,
                       name, name_en, harbour, industrial, landuse, leisure, seamark_type,
                       seamark_name, seamark_harbour_category, seamark_anchorage_category,
                       operator, website, wikidata, other_tags,
                       osm_version::INTEGER AS osm_version, osm_timestamp, geom
                FROM ST_Read('{src}', layer='{lyr}',
                             open_options=['CONFIG_FILE={conf}'])
                WHERE "{kcol}" = '{tag['value']}'""")
    return "\nUNION ALL".join(parts)


KIND_SQL = """CASE
    WHEN industrial = 'port' OR landuse = 'harbour'   THEN 'port'
    WHEN seamark_type = 'harbour_basin'               THEN 'harbour_basin'
    WHEN seamark_type = 'harbour' OR harbour = 'yes'  THEN 'harbour'
    WHEN seamark_type = 'anchorage'                   THEN 'anchorage'
    WHEN leisure = 'marina'                           THEN 'marina'
END"""
TAG_SQL = """CASE
    WHEN industrial = 'port'            THEN 'industrial=port'
    WHEN landuse = 'harbour'            THEN 'landuse=harbour'
    WHEN seamark_type = 'harbour_basin' THEN 'seamark:type=harbour_basin'
    WHEN seamark_type = 'harbour'       THEN 'seamark:type=harbour'
    WHEN harbour = 'yes'                THEN 'harbour=yes'
    WHEN seamark_type = 'anchorage'     THEN 'seamark:type=anchorage'
    WHEN leisure = 'marina'             THEN 'leisure=marina'
END"""
# Every tag of the query set the feature carries, in the set's own order, as a
# semicolon-separated string: the provenance of the row in one column.
TAGS_SQL = """array_to_string(list_filter([
    CASE WHEN industrial = 'port'            THEN 'industrial=port' END,
    CASE WHEN landuse = 'harbour'            THEN 'landuse=harbour' END,
    CASE WHEN harbour = 'yes'                THEN 'harbour=yes' END,
    CASE WHEN seamark_type = 'harbour'       THEN 'seamark:type=harbour' END,
    CASE WHEN seamark_type = 'harbour_basin' THEN 'seamark:type=harbour_basin' END,
    CASE WHEN seamark_type = 'anchorage'     THEN 'seamark:type=anchorage' END,
    CASE WHEN leisure = 'marina'             THEN 'leisure=marina' END],
    x -> x IS NOT NULL), '; ')"""


def _decode(column: str, mapping: dict[str, str]) -> str:
    """Decode a possibly multi-valued seamark category into its cited definitions.

    The wiki says the value "should be a semicolon-separated list of applicable
    categories", and the data also holds comma-separated and space-padded variants, so
    split on both and trim. Values outside the code list decode to NULL rather than to a
    guess, and `*_uncoded` counts them in the documentation.
    """
    whens = " ".join(
        "WHEN " + repr(k).replace('"', "'") + " THEN " + ("'" + v.replace("'", "''") + "'")
        for k, v in mapping.items())
    return f"""array_to_string(list_filter(list_transform(
        str_split_regex(lower(trim({column})), '\\s*[;,]\\s*'),
        v -> CASE v {whens} END), x -> x IS NOT NULL), ' | ')"""


def _primary(column: str) -> str:
    return f"nullif(trim(str_split_regex(lower(trim({column})), '\\s*[;,]\\s*')[1]), '')"


def build_parquet() -> dict:
    conf = oc.osmconf_path(ID).as_posix()
    c = oc.con()
    c.execute("CREATE TEMP TABLE raw AS " + read_sql(conf))
    raw_rows, features = c.execute(
        "SELECT count(*), count(DISTINCT (osm_type, osm_id)) FROM raw").fetchone()
    log(f"{raw_rows:,} tag matches over the seven extracts, {features:,} distinct features")
    # One row per OSM feature. A feature carrying several of the seven tags is returned by
    # several extracts with identical attributes, so any of its copies will do; the order
    # is fixed so a rebuild is reproducible.
    c.execute("""CREATE TEMP TABLE dedup AS
                 SELECT * FROM raw
                 QUALIFY row_number() OVER (PARTITION BY osm_type, osm_id
                                            ORDER BY src_tag, raw_kind) = 1""")
    # GDAL reports a `type=site` relation in `other_relations` as a GeometryCollection.
    # Most hold a polygon member, kept via `ST_CollectionExtract(..., 3)` rather than
    # being dropped; a few are a `type=site` grouping only nodes and open ways (an
    # entrance, a buoy, a quay edge) with no polygon member at all, and
    # `ST_CollectionExtract(..., 3)` on those is legitimately empty. `_raw_kind` survives
    # the clean step (unlike the final `raw_kind`) so those two cases can be told apart
    # below rather than guessed at.
    c.execute(f"""CREATE TEMP TABLE clean AS
        SELECT * EXCLUDE (geom, raw_kind), raw_kind AS _raw_kind,
               CASE WHEN raw_kind IN ('area', 'collection') THEN 'area' ELSE raw_kind END
                   AS geometry_kind,
               CASE WHEN raw_kind = 'area' THEN {oc.clean()}
                    WHEN raw_kind = 'collection' THEN {oc.clean()}
                    ELSE geom END AS g
        FROM dedup""")
    empty = c.execute("SELECT count(*) FROM clean WHERE g IS NULL OR ST_IsEmpty(g)").fetchone()[0]
    empty_relations = c.execute("""SELECT count(*) FROM clean
        WHERE (g IS NULL OR ST_IsEmpty(g)) AND _raw_kind = 'collection'""").fetchone()[0]
    if empty != empty_relations:
        raise SystemExit(
            f"{ID}: {empty} row(s) lost their geometry in cleaning, only {empty_relations} "
            "of them a `type=site` relation with no polygon member; the rest need "
            "investigating rather than dropping")
    if empty:
        log(f"{empty} `type=site` relation(s) hold no polygon member (only nodes and open "
            "ways, e.g. a slipway entrance or a mooring buoy grouped by `type=site`), so "
            "ST_CollectionExtract(..., 3) is legitimately empty; dropped rather than kept "
            "as a row with no geometry")
        c.execute("DELETE FROM clean WHERE g IS NULL OR ST_IsEmpty(g)")
    # How many of the surviving features came out of the `other_relations` layer (a
    # `type=site` relation GDAL reports as a GeometryCollection) and kept a polygon member.
    site_relations = c.execute(
        "SELECT count(*) FROM clean WHERE _raw_kind = 'collection'").fetchone()[0]
    sql = f"""
        SELECT
            osm_type || '/' || osm_id         AS harbour_id,
            osm_type,
            osm_id,
            'https://www.openstreetmap.org/' || osm_type || '/' || osm_id AS osm_url,
            osm_version,
            osm_timestamp,
            geometry_kind,
            {KIND_SQL}                        AS harbour_kind,
            {TAG_SQL}                         AS primary_tag,
            {TAGS_SQL}                        AS source_tags,
            name,
            name_en,
            seamark_name,
            CASE WHEN coalesce(name, seamark_name) IS NOT NULL THEN 'named' ELSE 'unnamed' END
                                              AS name_status,
            industrial,
            landuse,
            harbour,
            leisure,
            seamark_type,
            seamark_harbour_category          AS harbour_category,
            {_primary('seamark_harbour_category')} AS harbour_category_primary,
            nullif({_decode('seamark_harbour_category', oc.CATHAF)}, '')
                                              AS harbour_category_desc,
            seamark_anchorage_category        AS anchorage_category,
            nullif({_decode('seamark_anchorage_category', oc.CATACH)}, '')
                                              AS anchorage_category_desc,
            operator,
            website,
            wikidata,
            other_tags,
            CASE WHEN geometry_kind = 'area'
                 THEN round(abs(ST_Area(ST_Transform(g, 'OGC:CRS84', '{CEA}'))) / 1e6, 6) END
                                              AS area_km2,
            ST_NPoints(g)::INTEGER            AS vertex_count,
            round(ST_X(ST_PointOnSurface(g)), 7) AS rep_lon,
            round(ST_Y(ST_PointOnSurface(g)), 7) AS rep_lat,
            ST_AsWKB(g)                       AS geometry
        FROM clean
    """
    # `harbour_category_group` needs the global frequencies, so it is a second pass over
    # the same projection rather than another CASE in it.
    c.execute(f"CREATE TEMP TABLE flat AS {sql}")
    top = [r[0] for r in c.execute(f"""
        SELECT harbour_category_primary FROM flat
        WHERE harbour_category_primary IN ({", ".join(repr(k) for k in oc.CATHAF)})
        GROUP BY 1 ORDER BY count(*) DESC LIMIT {CATEGORY_CAP}""").fetchall()]
    group_sql = ("CASE WHEN harbour_category_primary IS NULL THEN 'not stated' "
                 + " ".join(f"WHEN harbour_category_primary = {v!r} THEN {v!r}" for v in top)
                 + " ELSE 'other category' END")
    final = (f"SELECT * REPLACE (geometry AS geometry), {group_sql} AS harbour_category_group "
             "FROM flat")
    # Column order: put the derived legend column beside the other category columns.
    cols = [r[0] for r in c.execute("DESCRIBE SELECT * FROM flat").fetchall()]
    order = []
    for col in cols:
        order.append(col)
        if col == "harbour_category_desc":
            order.append("harbour_category_group")
    final = f"SELECT {', '.join(order)} FROM ({final})"
    oc.write_geoparquet(c, final, PARQUET, cid=ID, tmp=TMP)
    dl = oc.dateline_check(c, PARQUET)
    log(f"antimeridian: {dl['parts']:,} parts, {dl['straddling']} straddling")
    if dl["straddling"]:
        raise SystemExit(f"{ID}: {dl['straddling']} part(s) straddle the antimeridian")
    return {"raw_rows": raw_rows, "features": features, "dateline": dl, "top_categories": top,
            "site_relations": site_relations, "empty_relations": empty}


# ---------------------------------------------------------------------------
# Part 2: facts
# ---------------------------------------------------------------------------
def facts(built: dict) -> dict:
    c = oc.con()
    p = PARQUET.as_posix()
    q = lambda sql: c.execute(sql).fetchall()      # noqa: E731
    one = lambda sql: q(sql)[0]                    # noqa: E731
    f = dict(built)
    f.update(dict(zip(
        ("rows", "with_geom", "invalid", "xmin", "ymin", "xmax", "ymax", "named", "name_en",
         "seamark_named", "operator", "website", "wikidata", "other_tags", "cathaf",
         "catach", "vertex_max", "vertex_median", "area_rows", "area_min", "area_max",
         "area_median", "area_sum", "oldest", "newest"),
        one(f"""SELECT count(*), count(geometry),
                       count(*) FILTER (WHERE NOT ST_IsValid(geometry)),
                       min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax),
                       count(*) FILTER (WHERE name IS NOT NULL), count(name_en),
                       count(seamark_name), count(operator), count(website), count(wikidata),
                       count(other_tags), count(harbour_category), count(anchorage_category),
                       max(vertex_count), round(median(vertex_count)),
                       count(area_km2), min(area_km2), max(area_km2), median(area_km2),
                       sum(area_km2), min(osm_timestamp), max(osm_timestamp)
                FROM read_parquet('{p}')"""))))
    f["bbox"] = [f["xmin"], f["ymin"], f["xmax"], f["ymax"]]
    f["kinds"] = q(f"SELECT harbour_kind, count(*) FROM read_parquet('{p}') "
                   "GROUP BY 1 ORDER BY 2 DESC")
    f["tags"] = q(f"SELECT primary_tag, count(*) FROM read_parquet('{p}') "
                  "GROUP BY 1 ORDER BY 2 DESC")
    f["geoms"] = q(f"SELECT geometry_kind, count(*) FROM read_parquet('{p}') "
                   "GROUP BY 1 ORDER BY 2 DESC")
    f["names"] = q(f"SELECT name_status, count(*) FROM read_parquet('{p}') "
                   "GROUP BY 1 ORDER BY 2 DESC")
    f["groups"] = q(f"SELECT harbour_category_group, count(*) FROM read_parquet('{p}') "
                    "GROUP BY 1 ORDER BY count(*) DESC")
    f["tag_counts"] = q(f"""SELECT len(str_split(source_tags, '; ')) AS tags, count(*)
                            FROM read_parquet('{p}') GROUP BY 1 ORDER BY 1""")
    f["multi_tag"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
                             WHERE source_tags LIKE '%; %'""")[0]
    f["cathaf_values"] = q(f"""SELECT harbour_category_primary, count(*)
                               FROM read_parquet('{p}') WHERE harbour_category IS NOT NULL
                               GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
    f["cathaf_uncoded"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
        WHERE harbour_category IS NOT NULL AND harbour_category_desc IS NULL""")[0]
    f["catach_values"] = q(f"""SELECT anchorage_category_primary_x, count(*) FROM (
            SELECT lower(trim(str_split_regex(anchorage_category, '\\s*[;,]\\s*')[1]))
                   AS anchorage_category_primary_x
            FROM read_parquet('{p}') WHERE anchorage_category IS NOT NULL)
        GROUP BY 1 ORDER BY 2 DESC LIMIT 10""")
    f["catach_uncoded"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
        WHERE anchorage_category IS NOT NULL AND anchorage_category_desc IS NULL""")[0]
    f["largest"] = q(f"""SELECT coalesce(name, seamark_name, '(unnamed)'), harbour_kind,
                                round(area_km2, 1), vertex_count, osm_url
                         FROM read_parquet('{p}') WHERE area_km2 IS NOT NULL
                         ORDER BY area_km2 DESC LIMIT 10""")
    f["countries_hint"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
        WHERE other_tags LIKE '%addr:country%'""")[0]
    f["osm_types"] = q(f"SELECT osm_type, count(*) FROM read_parquet('{p}') "
                       "GROUP BY 1 ORDER BY 2 DESC")
    f["version_max"], f["version_median"] = one(
        f"SELECT max(osm_version), round(median(osm_version)) FROM read_parquet('{p}')")
    # Each queried tag's own value, counted verbatim on the column it was read into
    # (not on `primary_tag`, which already resolved precedence): `industrial` is only
    # ever queried for `port`, `landuse` only for `harbour`, but `harbour` and `leisure`
    # can carry other values incidentally when a feature arrived via a different tag of
    # the seven and happens to also carry one of these keys.
    f["tag_raw"] = [
        ("industrial", one(f"SELECT count(*) FROM read_parquet('{p}') "
                           "WHERE industrial = 'port'")[0]),
        ("landuse", one(f"SELECT count(*) FROM read_parquet('{p}') "
                        "WHERE landuse = 'harbour'")[0]),
        ("harbour", one(f"SELECT count(*) FROM read_parquet('{p}') "
                        "WHERE harbour = 'yes'")[0]),
        ("leisure", one(f"SELECT count(*) FROM read_parquet('{p}') "
                        "WHERE leisure = 'marina'")[0]),
    ]
    f["harbour_other"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
        WHERE harbour IS NOT NULL AND harbour <> 'yes'""")[0]
    f["seamark_types"] = q(f"""SELECT seamark_type, count(*) FROM read_parquet('{p}')
        WHERE seamark_type IS NOT NULL GROUP BY 1 ORDER BY 2 DESC""")
    f["seamark_only"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
        WHERE seamark_name IS NOT NULL AND name IS NULL""")[0]
    edges = one(f"""SELECT quantile_cont(area_km2, [0.2, 0.4, 0.6, 0.8])
                    FROM read_parquet('{p}') WHERE area_km2 IS NOT NULL""")[0]
    sig = []
    for e in edges:
        r = float(f"{e:.3g}")
        if not sig or r > sig[-1]:
            sig.append(r)
    f["area_edges"] = sig
    f["release"] = max(oc.osm_base(mc.source_dir(ID) / (t["name"] + ".osm"))
                       for t in oc.HARBOUR_TAGS)
    f["release_min"] = min(oc.osm_base(mc.source_dir(ID) / (t["name"] + ".osm"))
                           for t in oc.HARBOUR_TAGS)
    return f


# ---------------------------------------------------------------------------
# Part 3: tiles and styles
# ---------------------------------------------------------------------------
def build_tiles(f) -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="OpenStreetMap harbours, ports, anchorages and marinas",
        description=f"{f['rows']:,} OSM features tagged industrial=port, harbour=yes, "
                    "landuse=harbour, seamark:type=harbour|harbour_basin|anchorage or "
                    "leisure=marina; areas, points and a few lines",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom=MAX_ZOOM,
        # A harbour area is a few hundred metres across, far under a pixel at a world
        # zoom, so the polygons are collapsed to the point every style's circle layer
        # draws (marcommon.TILING_DEFAULTS, eunat.poly_layers).
        extra=["--min-zoom", "0", "--collapse", "--polygon-visibility", "0"],
        memory="3000MB")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes {oc.tile_note(t)}")
    return t


def write_styles(f) -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    groups = [g for g, _ in f["groups"]]
    group_colors = list(zip(groups, CATEGORY_RAMP[:len(groups)]))
    bands = list(zip(f["area_edges"], AREA_RAMP[1:]))
    styles = {
        "harbour-kind.json": doc("Harbours by kind",
                                 poly_layers(ID, match("harbour_kind", KIND_COLORS),
                                             layer_id="kind", opacity=0.85)),
        "harbour-category.json": doc("Harbours by charted category",
                                     poly_layers(ID, match("harbour_category_group",
                                                           group_colors, fallback=LIGHT),
                                                 layer_id="category", opacity=0.85)),
        "source-tag.json": doc("Harbours by source tag",
                               poly_layers(ID, match("primary_tag", TAG_COLORS),
                                           layer_id="tag", opacity=0.85)),
        "geometry-kind.json": doc("Harbours by geometry kind",
                                  poly_layers(ID, match("geometry_kind", GEOM_COLORS),
                                              layer_id="geom", opacity=0.85)),
        "area-size.json": doc("Harbour areas by size",
                              poly_layers(ID, step("area_km2", AREA_RAMP[0], bands),
                                          layer_id="size", opacity=0.85)),
        "name-presence.json": doc("Harbours, named or unnamed",
                                  poly_layers(ID, match("name_status", NAME_COLORS),
                                              layer_id="named", opacity=0.85)),
        "monochrome.json": doc("Harbours, plain overlay",
                               poly_layers(ID, ANCHOR, layer_id="plain", opacity=0.4,
                                           line_width=["interpolate", ["linear"], ["zoom"],
                                                       0, 0.5, 6, 1.0, 12, 1.8])),
    }
    mc.write_style_files(CDIR, styles)
    log(f"{len(styles)} styles; {len(group_colors)} category classes, "
        f"area bands at {f['area_edges']} km²")


# ---------------------------------------------------------------------------
# Part 4: documentation
# ---------------------------------------------------------------------------
def tag_table() -> str:
    rows = []
    for t in oc.HARBOUR_TAGS:
        c = t["taginfo"]
        rows.append(f"| [`{t['key']}={t['value']}`]({t['wiki']}) | {t['definition']} | "
                    f"{c['all']:,} | {c['nodes']:,} / {c['ways']:,} / {c['relations']:,} | "
                    f"`{t['kind']}` |")
    return ("| Tag | The OSM wiki's own definition | taginfo elements | nodes / ways / rel. | "
            "`harbour_kind` |\n|---|---|---:|---:|---|\n" + "\n".join(rows))


def excluded_table() -> str:
    rows = [f"| `{e['tag']}` | {e['count']:,} | {e['why']} |"
            for e in oc.HARBOUR_TAGS_EXCLUDED]
    return "| Tag | taginfo elements | Why not |\n|---|---:|---|\n" + "\n".join(rows)


def columns(f) -> list[dict]:
    kinds = ", ".join(f"`{k}` {n:,}" for k, n in f["kinds"])
    tags = ", ".join(f"`{t}` {n:,}" for t, n in f["tags"])
    geoms = ", ".join(f"`{g}` {n:,}" for g, n in f["geoms"])
    groups = ", ".join(f"`{g}` {n:,}" for g, n in f["groups"])
    return [
        {"name": "harbour_id", "type": "string", "description":
            "Derived by this catalog, and the key to join on: the OSM element type and id as "
            "`node/123`, `way/456` or `relation/789`. OSM element ids are stable over time (an "
            "element keeps its id until it is deleted), so unlike most derived keys in this "
            f"catalog this one survives a rebuild. Unique and never null across all {f['rows']:,} "
            "rows (checked at build time). Beware the one trap: a node id and a way id can be "
            "the same number, which is why the type is part of the key."},
        {"name": "osm_type", "type": "string", "description":
            "Derived from which OSM-driver layer the feature came out of: `node`, `way` or "
            f"`relation`. Counts: {', '.join(f'`{t}` {n:,}' for t, n in f['osm_types'])}."},
        {"name": "osm_id", "type": "int64", "description":
            "The OSM element id, from the element itself. Unique only within an `osm_type`; use "
            "`harbour_id` as the key. Resolvable at `https://www.openstreetmap.org/<type>/<id>`, "
            "which is what `osm_url` is."},
        {"name": "osm_url", "type": "string", "description":
            "Derived: the element's page on openstreetmap.org, where its full tag list, its "
            "history and its editors are. The place to go to fix a row."},
        {"name": "osm_version", "type": "int32", "description":
            "The element's OSM version number, from the Overpass `out meta` output: how many "
            f"times it has been edited. Range 1 to {f['version_max']}, median "
            f"{f['version_median']:.0f}. A version of 1 means nobody has touched the feature "
            "since it was created."},
        {"name": "osm_timestamp", "type": "timestamp", "description":
            "When the element was last edited, from Overpass `out meta`. Oldest "
            f"{f['oldest']:%Y-%m-%d}, newest {f['newest']:%Y-%m-%d}. This is per-feature "
            "currency, which a crowd-mapped dataset needs and few published port datasets have: "
            "use it to tell a port area edited last month from one last touched in 2009."},
        {"name": "geometry_kind", "type": "string", "description":
            f"Derived: {geoms}. `area` is a closed way or a multipolygon (or one of the "
            f"{f['site_relations']} `type=site` relations, whose polygon members are kept), "
            "`point` a node, `line` an open way wrongly carrying a harbour tag. **Only `area` "
            "rows support a point-in-polygon test**; the `point` rows need a distance threshold. "
            "See the [agent guide](AGENTS.md) for both recipes."},
        {"name": "harbour_kind", "type": "string", "description":
            "Derived by this catalog: the seven queried tags collapsed into the five things a "
            "row can be — `port` (`industrial=port` or `landuse=harbour`), `harbour_basin`, "
            "`harbour` (`seamark:type=harbour` or `harbour=yes`), `anchorage`, `marina` — "
            "taking the most specific commercial reading where a feature carries several. "
            f"Counts: {kinds}. The default map styles on it. Never null."},
        {"name": "primary_tag", "type": "string", "description":
            "Derived: the one tag of the seven-tag query set that `harbour_kind` was decided "
            f"from, spelled `key=value`. Counts: {tags}. Use `source_tags` to see all of a "
            "feature's tags from the set."},
        {"name": "source_tags", "type": "string", "description":
            "Derived: every tag of the query set this feature carries, semicolon-separated, in "
            f"the set's own order. {f['multi_tag']:,} of {f['rows']:,} rows carry more than one "
            "(a marina that is also a charted harbour is the common case), which is why the "
            f"seven extracts hold {f['raw_rows']:,} tag matches for the {f['features']:,} "
            f"deduplicated features ({f['empty_relations']} of which turned out to have no "
            f"polygon member and were dropped, leaving the {f['rows']:,} rows here). "
            "Filter with `LIKE '%seamark:type=anchorage%'` to get one tag's features back."},
        {"name": "name", "type": "string", "description":
            f"Source tag `name`, the feature's name in the local language. Non-null on "
            f"{f['named']:,} of {f['rows']:,} rows. No transliteration is applied, so the value "
            "can be in any script."},
        {"name": "name_en", "type": "string", "description":
            f"Source tag `name:en`. Non-null on {f['name_en']:,} rows only — do not rely on it."},
        {"name": "seamark_name", "type": "string", "description":
            "Source tag `seamark:name`, the name as it appears on a nautical chart, which can "
            f"differ from `name`. Non-null on {f['seamark_named']:,} rows, and on "
            f"{f['seamark_only']:,} of those it is the only name the feature has."},
        {"name": "name_status", "type": "string", "description":
            "Derived: `named` where `name` or `seamark_name` is set, `unnamed` otherwise. "
            f"Counts: {', '.join(f'`{s}` {n:,}' for s, n in f['names'])}. A completeness "
            "measure, and the column one style colours on: an unnamed polygon is still a usable "
            "port boundary but cannot be matched to the World Port Index by name."},
        {"name": "industrial", "type": "string", "description":
            "Source tag `industrial`, kept verbatim. `port` on the rows the "
            f"[`industrial=port`]({oc.HARBOUR_TAGS[0]['wiki']}) query returned "
            f"({dict(f['tag_raw'])['industrial'] :,} rows); null elsewhere. The wiki defines the "
            f"value as {oc.HARBOUR_TAGS[0]['definition']}"},
        {"name": "landuse", "type": "string", "description":
            "Source tag `landuse`, kept verbatim. `harbour` on the rows the "
            f"[`landuse=harbour`]({oc.HARBOUR_TAGS[2]['wiki']}) query returned "
            f"({dict(f['tag_raw'])['landuse']:,} rows). The wiki: "
            f"{oc.HARBOUR_TAGS[2]['definition']}"},
        {"name": "harbour", "type": "string", "description":
            f"Source tag [`harbour`]({oc.HARBOUR_TAGS[1]['wiki']}), kept verbatim — \"general "
            f"harbour tag\". `yes` on {dict(f['tag_raw'])['harbour']:,} rows. Other values "
            f"({f['harbour_other']}) appear where a feature was pulled in by a different tag; "
            "they were not queried for and are not complete."},
        {"name": "leisure", "type": "string", "description":
            f"Source tag `leisure`, kept verbatim. `marina` on {dict(f['tag_raw'])['leisure']:,} "
            f"rows — [the wiki]({oc.HARBOUR_TAGS[6]['wiki']}): "
            f"{oc.HARBOUR_TAGS[6]['definition']}"},
        {"name": "seamark_type", "type": "string", "description":
            f"Source tag [`seamark:type`]({oc.wiki('Key:seamark:type')}), kept verbatim: "
            "\"Defines the type of seamarks and other navigation aids for marine charts.\" This "
            "collection queried three of its values — `harbour`, `harbour_basin` and "
            f"`anchorage` — and their counts are "
            f"{', '.join(f'`{v}` {n:,}' for v, n in f['seamark_types'])}. Other values appear "
            "only where such a feature also carries one of the queried tags."},
        {"name": "harbour_category", "type": "string", "description":
            f"Source tag `seamark:harbour:category`, verbatim, on {f['cathaf']:,} rows. It is "
            "the S-57 CATHAF attribute, and [the wiki]"
            f"({oc.CATHAF_PAGE}) says \"The tag value should be a semicolon-separated list of "
            "applicable categories\", so a value can be `cargo;ferry`. Comma-separated and "
            "space-padded variants occur in the data as well."},
        {"name": "harbour_category_primary", "type": "string", "description":
            "Derived: the first value of `harbour_category`, lower-cased and trimmed, after "
            "splitting on `;` or `,`. The column to group on. Most common: "
            f"{', '.join(f'`{v}` {n:,}' for v, n in f['cathaf_values'][:6])}."},
        {"name": "harbour_category_desc", "type": "string", "description":
            "Derived by decoding **every** value of `harbour_category` against the S-57 CATHAF "
            f"code list published on the OSM wiki's [Seamarks/Harbours]({oc.CATHAF_PAGE}) page "
            "(the cited code list; `tools/osmcommon.py` `CATHAF` holds the copy used), joined "
            "with ` | `. A value outside the code list decodes to nothing rather than to a "
            f"guess: {f['cathaf_uncoded']:,} of {f['cathaf']:,} tagged rows carry only uncoded "
            "values (OSM free text such as `commercial` or `harbour`), and this column is null "
            "there while `harbour_category` keeps the raw string."},
        {"name": "harbour_category_group", "type": "string", "description":
            "Derived, for map legends only: `harbour_category_primary` for the "
            f"{CATEGORY_CAP} most common CATHAF values, `other category` for the rest of the "
            f"code list and for uncoded text, `not stated` where the tag is absent. Counts: "
            f"{groups}. Never use it for analysis; use `harbour_category_primary`."},
        {"name": "anchorage_category", "type": "string", "description":
            f"Source tag `seamark:anchorage:category`, verbatim, on {f['catach']:,} rows: the "
            "S-57 CATACH attribute, same semicolon-list convention. Most common: "
            f"{', '.join(f'`{v}` {n:,}' for v, n in f['catach_values'][:5])}."},
        {"name": "anchorage_category_desc", "type": "string", "description":
            "Derived by decoding every value of `anchorage_category` against the CATACH code "
            f"list on the OSM wiki's [Seamarks/Anchorages]({oc.CATACH_PAGE}) page. "
            f"{f['catach_uncoded']:,} of {f['catach']:,} tagged rows carry only values outside "
            "that list and are null here. Note the wiki's own inconsistency: its table header "
            "names the key `seamark:anchorage:category` while its value templates spell "
            "`seamark:type:category`; the key in the data is the former."},
        {"name": "operator", "type": "string", "description":
            f"Source tag `operator`, the port authority or company. Non-null on {f['operator']:,} "
            "rows. Free text, not a code, and not normalised: the same authority appears under "
            "several spellings."},
        {"name": "website", "type": "string", "description":
            f"Source tag `website`. Non-null on {f['website']:,} rows. Not checked for liveness "
            "by this catalog."},
        {"name": "wikidata", "type": "string", "description":
            f"Source tag `wikidata`, a Q-id. Non-null on {f['wikidata']:,} rows, and the one "
            "route out of this collection to an external identifier: resolve at "
            "`https://www.wikidata.org/wiki/<value>`."},
        {"name": "other_tags", "type": "string", "description":
            "Every other OSM tag on the element, as GDAL's hstore text "
            f"(`\"key\"=>\"value\",...`), on {f['other_tags']:,} rows. Kept because OSM's value "
            "is in the long tail: `berth`, `maxdraught`, `cargo`, `addr:country` (on "
            f"{f['countries_hint']:,} rows), `ref:*` identifiers and local scheme tags are all "
            "in here. Parse it with DuckDB `str_split` or `regexp_extract`; the [agent "
            "guide](AGENTS.md) has a recipe."},
        {"name": "area_km2", "type": "double", "description":
            "Derived by this catalog for `area` rows only, with `ST_Area` on a cylindrical "
            f"equal-area projection (`{CEA}`): the **mapped** area, which is whatever the "
            f"mapper drew, not an official port boundary. Non-null on {f['area_rows']:,} rows, "
            f"from {f['area_min']:.6f} to {f['area_max']:,.1f} km² (median "
            f"{f['area_median']:.4f}), {f['area_sum']:,.0f} km² in all. Null on the point and "
            "line rows."},
        {"name": "vertex_count", "type": "int32", "description":
            "Derived: `ST_NPoints` of the geometry. Median "
            f"{f['vertex_median']:.0f}, {f['vertex_max']:,} at most — small enough that this "
            "collection ships **no** `-subdivided` companion, unlike the EEZ and fishing-area "
            "collections. A point-in-polygon join reads these polygons directly."},
        {"name": "rep_lon", "type": "double", "description":
            "Derived: the longitude of `ST_PointOnSurface(geometry)`, a point guaranteed to lie "
            "inside the feature (and the node's own position for a point row). It is here so a "
            "nearest-harbour query can use `ST_Distance_Sphere`, which takes POINT arguments "
            "only in duckdb-spatial, without a per-row conversion. Decimal degrees, CRS84."},
        {"name": "rep_lat", "type": "double", "description":
            "Derived: the latitude of the same representative point."},
        {"name": "geometry", "type": "geometry", "description":
            "The feature's geometry, WKB in OGC:CRS84, longitudes -180 to 180. Mixed types by "
            f"design: MultiPolygon on the {dict(f['geoms'])['area']:,} `area` rows, Point on the "
            f"{dict(f['geoms'])['point']:,} `point` rows, LineString on "
            f"{dict(f['geoms'])['line']:,}. Built by GDAL's OSM driver from the Overpass XML "
            "(which assembles multipolygon relations from their member ways), then "
            "`ST_MakeValid` plus `ST_CollectionExtract(..., 3)` on the areal rows. No part "
            f"straddles the antimeridian ({f['dateline']['straddling']} found at build time)."},
        {"name": "bbox", "type": "struct", "description":
            "Derived. The GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) in "
            "degrees, written by [gpio](https://github.com/developmentseed/geoparquet-io). On a "
            "point row the four values are the point."},
    ]


def description(f) -> str:
    return (
        f"{f['rows']:,} harbours, port areas, charted anchorages and marinas, extracted from "
        f"[OpenStreetMap]({oc.COPYRIGHT}) by tag. One row is one OSM element — "
        f"{dict(f['geoms'])['area']:,} areas, {dict(f['geoms'])['point']:,} points and "
        f"{dict(f['geoms'])['line']:,} lines — keyed on `harbour_id` (`way/456`, `node/123`, "
        "`relation/789`), which is stable because OSM element ids are.\n\n"
        "It is the only source of **port-area polygons worldwide**. The World Port Index, "
        f"{mc.unbuilt_ref('nga-world-port-index', 'ports-anchorages.json')}, gives you a point "
        "per port and nothing to be inside of; the "
        "[US anchorage areas](../marinecadastre-anchorage-areas/README.md) "
        "give you polygons in US waters only. Here, "
        f"{dict(f['kinds']).get('port', 0):,} rows are commercial port areas, "
        f"{dict(f['kinds']).get('harbour', 0):,} harbours, "
        f"{dict(f['kinds']).get('anchorage', 0):,} charted anchorages, "
        f"{dict(f['kinds']).get('harbour_basin', 0):,} harbour basins and "
        f"{dict(f['kinds']).get('marina', 0):,} leisure marinas — filter "
        "`harbour_kind <> 'marina'` if you are working on commercial shipping.\n\n"
        "The price of the coverage is evenness. These polygons are hand-drawn by volunteers, so "
        "a container terminal in Rotterdam and a fishing jetty in the Pacific are both one row "
        "with the same tag, drawn to different standards; the mapped area is whatever the mapper "
        f"drew, not an official port limit; and only {f['named']:,} rows carry a `name`. Each "
        "row carries its own `osm_timestamp` and `osm_version`, so you can see how stale it is, "
        "and `other_tags` keeps every OSM tag this catalog did not promote to a column.\n\n"
        f"The seven tags queried, with the OSM wiki's definition of each and the tags "
        "deliberately left out, are in the [README](README.md); the join recipes — inside a "
        "port area, nearest harbour within 5 km — are in the [agent guide](AGENTS.md). "
        f"Licensed under the ODbL: share-alike, and credit {oc.ATTRIBUTION}."
    )


def readme_body(f, tiles) -> str:
    kinds = md_table([(f"`{k}`", n, oc.HARBOUR_KINDS[k]) for k, n in f["kinds"]],
                     ("`harbour_kind`", "Rows", "What it is"))
    geoms = md_table([(f"`{g}`", n) for g, n in f["geoms"]], ("`geometry_kind`", "Rows"))
    cats = md_table([(f"`{v}`", n, oc.CATHAF.get(v, "— not in the CATHAF code list"))
                     for v, n in f["cathaf_values"]],
                    ("`harbour_category_primary`", "Rows", "S-57 CATHAF definition (OSM wiki)"))
    anch = md_table([(f"`{v}`", n, oc.CATACH.get(v, "— not in the CATACH code list"))
                     for v, n in f["catach_values"]],
                    ("`anchorage_category` (first value)", "Rows", "S-57 CATACH definition"))
    largest = "\n".join(f"| [{n}]({u}) | `{k}` | {a:,.1f} | {v:,} |"
                        for n, k, a, v, u in f["largest"])
    return f"""
## Licence and attribution, first

This is OpenStreetMap data under the Open Database License, which is a **share-alike**
licence: you may copy, distribute and adapt it, you must credit OpenStreetMap, and a
database you derive from it must be released under the ODbL as well. OSM's own wording
([openstreetmap.org/copyright]({oc.COPYRIGHT})):

> {oc.ODBL_WORDS}

Credit **{oc.ATTRIBUTION}**. {oc.ATTRIBUTION_WORDS}

## What a row is

One OSM element carrying at least one of seven tags. {f['rows']:,} rows, all
{f['with_geom']:,} with geometry, all {f['rows']:,} tiled. The seven extracts returned
{f['raw_rows']:,} tag matches for {f['features']:,} distinct features: {f['multi_tag']:,}
features carry more than one of the tags, which accounts for most of the difference, and
{f['empty_relations']} `type=site` relations held no polygon member at all (only nodes and
open ways grouped by the relation) and were dropped, which accounts for the rest.

{kinds}

{geoms}

### The tag set, and why these seven

Every tag below was chosen from [taginfo]({oc.TAGINFO}) element counts and the OSM wiki's
own definition, both read on 2026-12-04. The wiki text is quoted verbatim; the counts are
taginfo's worldwide totals, which the extract reproduces to within a few features (the
database moves between the two reads).

{tag_table()}

Tags considered and left out, with the count that settled it:

{excluded_table()}

The research dossier named `landuse=port`; taginfo shows 2 uses of it worldwide, so
`industrial=port` and `landuse=harbour` were queried instead. That correction is recorded
in the registry entry's `notes`.

### How the data was fetched, and why not from a planet file

Each tag is rare enough that the whole world fits in one Overpass query: seven queries,
about 270 MB of OSM XML, about 14 minutes. The alternatives were a planet PBF (80 GB) or
Overture's base theme, which carries neither the `seamark:*` keys that hold the nautical
meaning nor OSM `source_tags` for these features. The queries are stored beside the
extracts as `.overpassql` files, and the exact form is in the
[agent guide](AGENTS.md).

## Coverage

Bounding box {f['xmin']:.3f}, {f['ymin']:.3f} to {f['xmax']:.3f}, {f['ymax']:.3f}: the
features are worldwide, but their **density is not** — OSM coverage follows its mapper
community, so northern Europe is mapped in far more detail than west Africa or the Pacific.
Treat a gap here as a gap in OSM, not as an absence of harbours.

Names, operators and external identifiers:

| Column | Non-null rows | Share |
|---|---:|---:|
| `name` | {f['named']:,} | {100 * f['named'] / f['rows']:.1f}% |
| `seamark_name` | {f['seamark_named']:,} | {100 * f['seamark_named'] / f['rows']:.1f}% |
| `name_en` | {f['name_en']:,} | {100 * f['name_en'] / f['rows']:.1f}% |
| `operator` | {f['operator']:,} | {100 * f['operator'] / f['rows']:.1f}% |
| `website` | {f['website']:,} | {100 * f['website'] / f['rows']:.1f}% |
| `wikidata` | {f['wikidata']:,} | {100 * f['wikidata'] / f['rows']:.1f}% |
| `harbour_category` | {f['cathaf']:,} | {100 * f['cathaf'] / f['rows']:.1f}% |
| `anchorage_category` | {f['catach']:,} | {100 * f['catach'] / f['rows']:.1f}% |

### Charted harbour categories (S-57 CATHAF)

The twelve most common first values of `seamark:harbour:category`, decoded from the code
list on the OSM wiki's [Seamarks/Harbours]({oc.CATHAF_PAGE}) page:

{cats}

{f['cathaf_uncoded']:,} of the {f['cathaf']:,} tagged rows carry only values outside that
code list (OSM free text such as `commercial`), and `harbour_category_desc` is null on
them rather than guessing.

### Anchorage categories (S-57 CATACH)

{anch}

{f['catach_uncoded']:,} of {f['catach']:,} rows carry only uncoded values.

### The largest mapped areas

| Name | `harbour_kind` | km² | Vertices |
|---|---|---:|---:|
{largest}

## Quirks

- **Marinas dominate the row count.** {dict(f['kinds']).get('marina', 0):,} of
  {f['rows']:,} rows are `leisure=marina`. Any count of "ports" that does not filter
  `harbour_kind` is a count of yacht moorings.
- **Mixed geometry, on purpose.** Only the {dict(f['geoms'])['area']:,} `area` rows can
  answer "is this vessel inside the port". The {dict(f['geoms'])['point']:,} `point` rows
  are a position with no extent, and the {dict(f['geoms'])['line']:,} `line` rows are
  mapping mistakes kept rather than dropped (an open way tagged as a harbour), so that the
  collection holds every element the tag query returned.
- **One feature, several tags.** {f['multi_tag']:,} rows carry more than one of the seven
  tags; `harbour_kind` and `primary_tag` pick one by a documented precedence
  (`{' > '.join(oc.HARBOUR_KIND_ORDER)}`), and `source_tags` keeps all of them. If you need
  "every marina", filter `source_tags LIKE '%leisure=marina%'`, not `harbour_kind`.
- **Features overlap each other.** A marina inside a harbour inside a port area is three
  rows and three polygons covering the same water, by design in OSM. A point-in-polygon
  join returns all three; decide which to keep, or keep the smallest.
- **The mapped area is not a legal port limit.** No OSM polygon here is an official
  harbour authority boundary. For a legal limit, consult the national hydrographic office.
- **Coverage follows the mapper community**, and {f['rows'] - f['named']:,} rows have no
  name at all.
- **Per-feature staleness is visible, and uneven**: `osm_timestamp` runs from
  {f['oldest']:%Y-%m-%d} to {f['newest']:%Y-%m-%d}.
- **Not for navigation.** OSM's seamark tagging is derived from charts by volunteers and is
  not a chart. Use an official ENC.

## Fixing the data

Every row has an `osm_url`. Open it, sign in to OpenStreetMap and fix the element: a wrong
category, a missing name or a misplaced polygon is a five-minute edit, and it reaches the
next build of this collection. Nothing is fixable in this mirror. For the seamark scheme
in particular, the OpenSeaMap wiki pages
([Seamarks/Harbours]({oc.CATHAF_PAGE}), [Seamarks/Anchorages]({oc.CATACH_PAGE})) document
what each tag and category means.

## Further reading

- [`industrial=port`]({oc.HARBOUR_TAGS[0]['wiki']}), [`harbour`]({oc.HARBOUR_TAGS[1]['wiki']}),
  [`landuse=harbour`]({oc.HARBOUR_TAGS[2]['wiki']}), [`seamark:type`]({oc.wiki('Key:seamark:type')}),
  [`leisure=marina`]({oc.HARBOUR_TAGS[6]['wiki']}) — the wiki pages every definition here is quoted from
- [Seamarks/Harbours]({oc.CATHAF_PAGE}) and [Seamarks/Anchorages]({oc.CATACH_PAGE}) — the CATHAF and CATACH code lists
- [taginfo]({oc.TAGINFO}) — live element counts for every tag in and out of the set
- [Overpass API]({oc.OVERPASS_ABOUT}) — the service the extracts came from
- [openstreetmap.org/copyright]({oc.COPYRIGHT}) — the licence and the attribution rules
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: OpenStreetMap harbours, ports, anchorages and marinas

{f['rows']:,} rows, all with geometry, **mixed geometry types**:
{dict(f['geoms'])['area']:,} MultiPolygon, {dict(f['geoms'])['point']:,} Point,
{dict(f['geoms'])['line']:,} LineString. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical
type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. ODbL: credit
{oc.ATTRIBUTION}, and a database you derive from this one is ODbL too.

| File | Size | Rows |
|---|---:|---:|
| [`{PARQUET.name}`]({url}) | {PARQUET.stat().st_size / 1e6:,.1f} MB | {f['rows']:,} |
| `{PMTILES.name}` | {PMTILES.stat().st_size / 1e6:,.1f} MB | — |

OSM database timestamp of this build (Overpass `osm_base`): **{f['release']}** (the seven
extracts were cut between {f['release_min']} and {f['release']}).

## Keys

| Column | Use |
|---|---|
| `harbour_id` | `node/123`, `way/456`, `relation/789`. The key: unique, never null, and stable across rebuilds because OSM element ids are stable. |
| `osm_type` + `osm_id` | The same key in two columns, for joining to other OSM-derived data. `osm_id` alone is **not** unique: a node and a way can share a number. |
| `wikidata` | On {f['wikidata']:,} rows: the one external identifier in here. |
| `name`, `seamark_name` | Free text, any script, non-null on {f['named']:,} and {f['seamark_named']:,} rows. Fuzzy-match to the World Port Index at your own risk. |

## Quirks a query will hit

- **Filter the marinas out, or in, deliberately.** {dict(f['kinds']).get('marina', 0):,} of
  {f['rows']:,} rows are `leisure=marina`.
- **Only `geometry_kind = 'area'` can contain a point.** The
  {dict(f['geoms'])['point']:,} point rows need a distance threshold; both recipes are
  below.
- **Overlapping features are normal**: a marina inside a harbour inside a port area is
  three rows. A point-in-polygon join returns all of them; `ORDER BY area_km2` and take the
  first if you want the most specific.
- **`source_tags`, not `harbour_kind`, is the complete tag list.** {f['multi_tag']:,} rows
  carry several of the seven tags; `harbour_kind` keeps one by precedence
  (`{' > '.join(oc.HARBOUR_KIND_ORDER)}`).
- **`harbour_category` is a semicolon list** (`cargo;ferry`), sometimes comma-separated.
  Use `harbour_category_primary` to group, `harbour_category_desc` for the decoded text,
  and remember {f['cathaf_uncoded']:,} tagged rows hold values outside the S-57 code list.
- **`harbour_category_group` is for legends only** ({len(f['groups'])} classes including
  `not stated`). Analyse on `harbour_category_primary`.
- **No `-subdivided` companion**, unlike the big-polygon collections: the heaviest row has
  {f['vertex_max']:,} vertices and the median {f['vertex_median']:.0f}, so a
  point-in-polygon join reads these directly.
- **`area_km2` is null on point and line rows**, and on area rows it is what the mapper
  drew, not an official limit.
- **duckdb-spatial has no usable spheroid distance** (see docs/BUILDER_BRIEF.md):
  `ST_Distance_Sphere` takes POINT only, which is what `rep_lon`/`rep_lat` are for.

## Recipes (every one run against this build)

Is a vessel position inside a mapped port area? The point-in-polygon join, most specific
match first:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (244660000, 4.0486, 51.9470),   -- Maasvlakte, Rotterdam
    (477000000, 114.1200, 22.3000), -- Kwai Tsing, Hong Kong approaches
    (205521000, 3.2000, 51.3400))   -- off Zeebrugge, outside any port polygon
SELECT v.mmsi, h.harbour_id, coalesce(h.name, h.seamark_name) AS harbour_name,
       h.harbour_kind, h.harbour_category_primary, round(h.area_km2, 3) AS area_km2
FROM vessels v
JOIN read_parquet('{url}') h
  ON h.geometry_kind = 'area'
 AND h.bbox.xmin <= v.lon AND h.bbox.xmax >= v.lon
 AND h.bbox.ymin <= v.lat AND h.bbox.ymax >= v.lat
 AND ST_Contains(h.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, h.area_km2;
```

The bbox predicates are not redundant: they let the reader skip row groups before any
`ST_Contains` runs.

Nearest harbour within 5 km of a position, including the point-only rows — the query to
use when a position is in no polygon:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.2000, 51.3400),   -- off Zeebrugge
    (244660000, 4.0486, 51.9470),   -- Maasvlakte
    (369000000, -122.3400, 47.6000))-- Elliott Bay, Seattle
SELECT mmsi, harbour_id, harbour_name, harbour_kind, km
FROM (
    SELECT v.mmsi, h.harbour_id,
           coalesce(h.name, h.seamark_name, '(unnamed)') AS harbour_name,
           h.harbour_kind,
           round(ST_Distance_Sphere(ST_Point(v.lon, v.lat),
                                    ST_Point(h.rep_lon, h.rep_lat)) / 1000, 3) AS km,
           row_number() OVER (PARTITION BY v.mmsi
                              ORDER BY ST_Distance_Sphere(ST_Point(v.lon, v.lat),
                                       ST_Point(h.rep_lon, h.rep_lat))) AS rn
    FROM vessels v
    JOIN read_parquet('{url}') h
      -- a degree box first: 0.07 degrees of latitude is about 7.8 km, and the longitude
      -- box widens with latitude. duckdb-spatial cannot do a spheroid DWithin.
      ON h.rep_lat BETWEEN v.lat - 0.07 AND v.lat + 0.07
     AND h.rep_lon BETWEEN v.lon - 0.07 / cos(radians(v.lat))
                       AND v.lon + 0.07 / cos(radians(v.lat))
)
WHERE rn = 1 AND km <= 5
ORDER BY mmsi;
```

Commercial ports only, by charted category, largest first:

```sql
SELECT harbour_id, coalesce(name, seamark_name, '(unnamed)') AS harbour_name,
       harbour_category_primary, harbour_category_desc, round(area_km2, 2) AS area_km2
FROM read_parquet('{url}')
WHERE harbour_kind = 'port'
  AND harbour_category_primary IN ('container', 'cargo', 'bulk', 'tanker', 'roro')
ORDER BY area_km2 DESC NULLS LAST
LIMIT 15;
```

Charted anchorages with their decoded category, which is the "is this vessel at anchor
somewhere official" layer:

```sql
SELECT harbour_id, coalesce(name, seamark_name, '(unnamed)') AS harbour_name,
       anchorage_category, anchorage_category_desc, geometry_kind,
       round(area_km2, 3) AS area_km2
FROM read_parquet('{url}')
WHERE source_tags LIKE '%seamark:type=anchorage%'
  AND anchorage_category_desc IS NOT NULL
ORDER BY area_km2 DESC NULLS LAST
LIMIT 10;
```

Dig into `other_tags`, where the long tail of OSM lives — here, maximum draught:

```sql
SELECT harbour_id, coalesce(name, seamark_name, '(unnamed)') AS harbour_name,
       regexp_extract(other_tags, '"(?:seamark:)?maxdraught"=>"([^"]*)"', 1) AS maxdraught
FROM read_parquet('{url}')
WHERE other_tags LIKE '%maxdraught%'
LIMIT 10;
```

How the tag set divides the collection, which is the provenance check:

```sql
SELECT primary_tag, harbour_kind, count(*) AS rows,
       count(*) FILTER (WHERE geometry_kind = 'area') AS areas,
       count(*) FILTER (WHERE source_tags LIKE '%; %') AS also_tagged_otherwise
FROM read_parquet('{url}')
GROUP BY 1, 2
ORDER BY rows DESC;
```

## Related collections

- {mc.unbuilt_ref('nga-world-port-index', 'ports-anchorages.json')} — 3,700-odd official port
  points with harbour size, type, shelter and depth. The authoritative list; no polygons.
  Match on name and position, not on an id: there is no shared key. Blocked on msi.nga.mil's
  site-wide HTTP 503; restore this as a relative link once it is built.
- [marinecadastre-anchorage-areas](../marinecadastre-anchorage-areas/README.md) — US
  regulatory anchorages (33 CFR 110) as polygons, far more reliable than OSM's anchorages
  inside US waters.
- [marinecadastre-pilot-boarding-areas](../marinecadastre-pilot-boarding-areas/README.md) —
  where a pilot boards, which is often where a port call starts.
- [imf-portwatch-ports](../imf-portwatch-ports/README.md) — port-level trade volumes
  (metadata only; the producer forbids redistribution).

## How this file was built

`tools/collections/build_osm-harbours.py`, with the tag set, the code lists and the
Overpass plumbing in `tools/osmcommon.py`:

1. seven global Overpass queries, one per tag, each of the form

   ```
   [out:xml][timeout:1800];
   nwr["seamark:type"="harbour"];
   (._;>;);
   out meta;
   ```

   The `(._;>;)` recursion pulls in the member nodes and ways, so the answer is a complete
   OSM document. The queries are cached beside their answers under
   `sources/osm-overpass/`.
2. each answer is read with GDAL's OSM driver through DuckDB `ST_Read`, with a generated
   `osmconf.ini` (`tools/osmcommon.py` `OSMCONF`) that adds `harbour`, `industrial`,
   `landuse`, `leisure` and the `seamark:*` keys to `closed_ways_are_polygons` and to the
   reported attributes — the shipped configuration lists none of them, so a closed way
   tagged `seamark:type=harbour` would otherwise arrive as an untagged LineString. All
   five driver layers are read (`points`, `lines`, `multipolygons`, `multilinestrings`,
   `other_relations`) and each is filtered on the tag that was queried, because the
   recursion also returns tagged member elements.
3. the {f['raw_rows']:,} tag matches are deduplicated to {f['features']:,} OSM features; the
   {f['site_relations']:,} `type=site` relations GDAL reports as GeometryCollections keep
   their polygon members via `ST_CollectionExtract(..., 3)` rather than being dropped, and
   {f['empty_relations']} more `type=site` relations with no polygon member at all (only
   nodes and open ways, e.g. a slipway entrance or a mooring buoy grouped into the
   relation) come out of that extraction legitimately empty and are dropped, which is why
   {f['features']:,} features become {f['rows']:,} rows.
4. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd` is the last
   writer, because GDAL 3.10 cannot write the Parquet-native geometry type.
5. tiles:

   ```
   {tiles['command']}
   ```

   Tile stats: {oc.tile_note(tiles)}. `--collapse --polygon-visibility 0` turns the
   sub-pixel harbour polygons into points at low zoom, which every style's circle layer
   draws, and `--point-thinning 1` keeps the coastal clusters a reader opens the world view
   to see.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-run the Overpass queries")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    for tag in oc.HARBOUR_TAGS:
        oc.fetch_overpass(ID, tag, force=args.refresh)
    built = build_parquet()
    f = facts(built)
    tiles = (build_tiles(f) if not (args.skip_tiles and PMTILES.exists())
             else {"command": "(skipped)", "zmin": 0, "zmax": int(MAX_ZOOM), "z0_bytes": 0,
                   "max_tile_bytes": 0})
    write_styles(f)
    write_collection(
        collection_id=ID,
        title="OpenStreetMap harbours, ports, anchorages and marinas",
        description=description(f),
        keywords=["ports", "harbours", "anchorages", "marinas", "port areas", "seamarks",
                  "OpenStreetMap", "ODbL", "polygons", "points", "global"],
        bbox=f["bbox"], temporal=(f["oldest"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  f["newest"].strftime("%Y-%m-%dT%H:%M:%SZ")),
        row_count=f["rows"], columns=columns(f), data_path=PARQUET,
        data_title="OSM harbours, ports, anchorages and marinas, GeoParquet (areas and points)",
        pmtiles_path=PMTILES,
        pmtiles_title=f"OSM harbours, PMTiles (layer: {ID})",
        styles=STYLES,
        extra_links=[
            {"rel": "related",
             "href": mc.json_url(f"{mc.coll_path(r)}/collection.json"),
             "type": "application/json", "title": mc.entry(r)["source_name"]}
            for r in ("nga-world-port-index", "marinecadastre-anchorage-areas")
            if _exists(r)
        ],
        extra_fields={"maritime:osm_base": f["release"],
                      "maritime:tag_set": [f"{t['key']}={t['value']}" for t in oc.HARBOUR_TAGS],
                      "maritime:tag_matches": f["raw_rows"]},
    )
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {mc.browser_url(mc.coll_path(ID) + '/collection.json')}")
    return 0


def _exists(cid: str) -> bool:
    # A `related` STAC link needs a real collection.json to resolve; a registry
    # entry alone (built: false, e.g. nga-world-port-index, blocked on
    # msi.nga.mil's site-wide HTTP 503) is not enough. Add it back to the
    # extra_links loop above once its builder runs.
    try:
        t = mc.entry(cid)
    except KeyError:
        return False
    return bool(t.get("built"))


if __name__ == "__main__":
    raise SystemExit(main())
