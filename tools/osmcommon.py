"""Shared facts and build steps for the OpenStreetMap-derived collections.

Three collections come out of OSM, by two different routes, and share a licence, an
attribution requirement and a set of caveats:

    coast-bathymetry/osm-water-polygons   osmdata.openstreetmap.de shapefile
    coast-bathymetry/osm-land-polygons    osmdata.openstreetmap.de shapefile
    ports/osm-harbours                    Overpass API, by tag

**This file replaced an Overture-slice placeholder on 2026-12-04.** The placeholder
assumed every OSM feature here would come from an Overture base-theme partition
(`fetch(name)` extracting `theme=base/type=water`), which fits none of the three:

- the water and land polygons are not raw OSM features at all. They are the output of
  [OSMCoastline](https://osmcode.org/osmcoastline/) over every way tagged
  `natural=coastline`, assembled into polygons, repaired and cut into overlapping
  chunks, and published as shapefiles by `osmdata.openstreetmap.de`. Overture carries
  no equivalent product, and rebuilding one from Overture's water polygons would be a
  different dataset with different errors;
- the harbour tag set (`industrial=port`, `harbour=yes`, `landuse=harbour`,
  `seamark:type=harbour|harbour_basin|anchorage`, `leisure=marina`) is about 75 000
  features worldwide. Overture's base theme keeps `natural=coastline`-class water and
  a thin infrastructure slice; the `seamark:*` keys that carry the nautical meaning
  here are not in its schema, and the OSM `source_tags` map is not populated for these
  features. A planet PBF would answer it, at an 80 GB download; the Overpass API
  answers the same question in about 500 MB because every one of these tags is rare.

So the cheapest correct path is: shapefiles from the producer for the polygons, one
Overpass query per tag for the harbours, and GDAL's OSM driver (which assembles
multipolygon relations properly) to read the Overpass XML. Both routes are documented
in the collections' AGENTS.md "How this file was built".
"""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402

# --- OpenStreetMap, the database -------------------------------------------------
COPYRIGHT = "https://www.openstreetmap.org/copyright"
ODBL = "https://opendatacommons.org/licenses/odbl/1-0/"
OSMF = "https://osmfoundation.org/"
# Quoted verbatim from COPYRIGHT (fetched 2026-12-04).
ODBL_WORDS = ("“OpenStreetMap® is open data, licensed under the Open Data Commons Open Database "
              "License (ODbL) by the OpenStreetMap Foundation (OSMF).”")
ATTRIBUTION_WORDS = ("OSM's own attribution guidance: credit “© OpenStreetMap contributors”, and "
                     "make clear that the data is available under the Open Database License.")
ATTRIBUTION = "© OpenStreetMap contributors"
WIKI = "https://wiki.openstreetmap.org/wiki/"
TAGINFO = "https://taginfo.openstreetmap.org/"


def wiki(page: str) -> str:
    return WIKI + page.replace(" ", "_")


# --- osmdata.openstreetmap.de, the coastline-polygon producer ---------------------
OSMDATA = "https://osmdata.openstreetmap.de/"
OSMDATA_LICENSE_PAGE = OSMDATA + "info/license.html"
OSMCOASTLINE = "https://osmcode.org/osmcoastline/"
OSM_INSPECTOR = "https://tools.geofabrik.de/osmi/?view=coastline"
COASTLINE_WIKI = wiki("Tag:natural=coastline")

# Every quotation below was read on the page named beside it, 2026-12-04.
OSMDATA_LICENSE_WORDS = ("“Data is copyright OpenStreetMap contributors and available under the "
                         "ODbL.”")
OSMDATA_LICENSE_PAGE_WORDS = (
    "“As required by this license all files containing data directly based on the original "
    "OpenStreetMap data are available under the same license as the original OpenStreetMap data, "
    "the Open Database License (ODbL).”")
OSMDATA_CREDIT_WORDS = ("“If you are using this data we'd be happy if you mention this site or "
                        "link to it. But you are not required to do so.”")
OSMDATA_DERIVATION_WORDS = (
    "“The data has been derived from OpenStreetMap ways tagged with natural=coastline. Ways are "
    "assembled into polygons and then split. Some errors in the OSM data are repaired in the "
    "process.”")
OSMDATA_OVERLAP_WORDS = ("“Where polygons have been split they overlap slightly to help avoiding "
                         "rendering artefacts at the seams.”")
OSMDATA_WATER_SCOPE_WORDS = (
    "“This dataset only contains bodies of water bordered by ways tagged natural=coastline, it "
    "does not contain lakes, reservoirs, etc. tagged with natural=water etc.”")
OSMDATA_BROKEN_WORDS = (
    "“The coastline in OpenStreetMap is often broken. The update process will try to repair it, "
    "but this does not always work. If the OSM data can't be repaired automatically, the data "
    "here will not be updated.”")
OSMDATA_COASTLINE_RULE_WORDS = (
    "“Those ways need to connect end-to-end to form an unbroken line around every island and "
    "every continent. And the land always has to be on the left side, the water on the right side "
    "of those ways.”")

# One entry per shapefile product this catalog mirrors.
POLYGON_SOURCES: dict[str, dict[str, str]] = {
    "osm-water-polygons": {
        "zip": OSMDATA + "download/water-polygons-split-4326.zip",
        "page": OSMDATA + "data/water-polygons.html",
        "shp": "water_polygons.shp",
        "what": "Polygons for oceans and seas",          # the page's own first line
        "variant": "WGS84, large polygons are split",
    },
    "osm-land-polygons": {
        "zip": OSMDATA + "download/land-polygons-split-4326.zip",
        "page": OSMDATA + "data/land-polygons.html",
        "shp": "land_polygons.shp",
        "what": "Polygons for all land areas in the world, ie. continents and islands",
        "variant": "WGS84, large polygons are split, “use for larger scales”",
    },
}


def fetch_polygons(cid: str, *, force: bool = False) -> dict:
    """Download and unpack one osmdata.openstreetmap.de shapefile product.

    Returns the shapefile path, the HTTP `Last-Modified` of the zip (which is the only
    release stamp the producer publishes: no page or file carries a version string) and
    the names inside the zip, so a builder can list what came with it.
    """
    spec = POLYGON_SOURCES[cid]
    src = mc.source_dir(cid)
    zp = src / spec["zip"].rsplit("/", 1)[-1]
    mc.download(spec["zip"], zp, force=force, timeout=3600)
    stamp = last_modified(spec["zip"], src / (zp.stem + ".head"), force=force)
    out = src / zp.stem
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zp) as zf:
        names = zf.namelist()
        for n in names:
            if n.startswith("/") or ".." in n:
                raise SystemExit(f"{cid}: unexpected path in zip: {n}")
            zf.extract(n, out)
    shp = next(p for p in out.rglob(spec["shp"]))
    mc.log(cid, f"{zp.name}: {zp.stat().st_size:,} bytes, Last-Modified {stamp}; "
                f"{len(names)} files in the zip")
    return {"shp": shp, "zip": zp, "stamp": stamp, "names": sorted(names),
            "dir": shp.parent, "bytes": zp.stat().st_size}


def last_modified(url: str, dest: Path, *, force: bool = False) -> str | None:
    """The `Last-Modified` header of a URL, cached beside the download."""
    if force or not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        mc.run(["curl", "-sSfI", "-m", "120", "-A", "portolan-mirrors-maritime-data", "-o",
                str(dest), url])
    m = re.search(r"(?im)^last-modified:\s*(.+?)\s*$", dest.read_text(errors="replace"))
    return m.group(1) if m else None


# --- The harbour tag set -----------------------------------------------------------
# Each entry: the tag, the OSM wiki page that defines it, the wiki's own one-line
# definition (quoted verbatim, fetched 2026-12-04 via `?action=raw` from the page's
# ValueDescription/KeyDescription template), the taginfo element count on 2026-12-04,
# and `kind`, this catalog's derived five-class grouping of the seven tags.
#
# taginfo counts: https://taginfo.openstreetmap.org/api/4/tag/stats?key=<k>&value=<v>
HARBOUR_TAGS: list[dict] = [
    {"key": "industrial", "value": "port", "name": "industrial-port", "kind": "port",
     "wiki": wiki("Tag:industrial=port"),
     "definition": "“Port area handling commercial traffic”",
     "taginfo": {"all": 5513, "nodes": 105, "ways": 4580, "relations": 828},
     "note": "The wiki marks it area-only (`onArea=yes`, `onNode=no`), and taginfo agrees: "
             "4,580 ways and 828 relations against 105 nodes."},
    {"key": "harbour", "value": "yes", "name": "harbour-yes", "kind": "harbour",
     "wiki": wiki("Key:harbour"),
     "definition": "“General harbour tag”",
     "taginfo": {"all": 5247, "nodes": 3644, "ways": 1339, "relations": 264},
     "note": "The generic key, used on both a node (the harbour's position) and an area."},
    {"key": "landuse", "value": "harbour", "name": "landuse-harbour", "kind": "port",
     "wiki": wiki("Tag:landuse=harbour"),
     "definition": "“The harbour land, consisting of queys, wharfs, piers, warehouses, storage "
                   "areas, stockpiles, service roads, railway tracks, and much more. Often behind "
                   "a fence with its own access control.”",
     "taginfo": {"all": 2559, "nodes": 35, "ways": 2334, "relations": 190},
     "note": "This is the land-use tag that is actually used. `landuse=port`, which the research "
             "dossier named, has 2 uses worldwide and is not queried."},
    {"key": "seamark:type", "value": "harbour", "name": "seamark-harbour", "kind": "harbour",
     "wiki": wiki("Tag:seamark:type=harbour"),
     "definition": "“A harbour installation with a service or commercial operation of public "
                   "interest.”",
     "taginfo": {"all": 25533, "nodes": 11433, "ways": 12959, "relations": 1141},
     "note": "The nautical-chart tag, from the OpenSeaMap seamark scheme "
             f"([Seamarks/Harbours]({wiki('Seamarks/Harbours')})). The largest single source of "
             "harbour features here after marinas."},
    {"key": "seamark:type", "value": "harbour_basin", "name": "seamark-harbour-basin", "kind": "harbour_basin",
     "wiki": wiki("Seamarks/Harbours"),
     "definition": "no wiki page of its own; listed in the Seamarks/Harbours tag table",
     "taginfo": {"all": 263, "nodes": 11, "ways": 133, "relations": 119},
     "note": "An enclosed basin inside a harbour. Kept because it is the only tag that marks the "
             "water a vessel actually berths in rather than the harbour as a whole."},
    {"key": "seamark:type", "value": "anchorage", "name": "seamark-anchorage", "kind": "anchorage",
     "wiki": wiki("Tag:seamark:type=anchorage"),
     "definition": "“An area in which vessels anchor or may anchor.”",
     "taginfo": {"all": 4704, "nodes": 2545, "ways": 2099, "relations": 60},
     "note": "The only worldwide anchorage polygons in open data. Sparse next to Global Fishing "
             "Watch's AIS-derived anchorages (non-commercial) and to the US-only "
             "`ports/marinecadastre-anchorage-areas`."},
    {"key": "leisure", "value": "marina", "name": "leisure-marina", "kind": "marina",
     "wiki": wiki("Tag:leisure=marina"),
     "definition": "“A facility for mooring leisure yachts and motor boats.”",
     "taginfo": {"all": 32062, "nodes": 15037, "ways": 15720, "relations": 1305},
     "note": "The largest group, and the one a reader working on commercial shipping will want to "
             "filter out: `harbour_kind <> 'marina'`."},
]

# Tags considered and deliberately left out, with the reason and the taginfo count that
# settled it. Stated in the collection README so the scope is legible.
HARBOUR_TAGS_EXCLUDED: list[dict] = [
    {"tag": "seamark:type=mooring", "count": 76314,
     "why": "74,539 of 76,314 are nodes: individual mooring buoys and bollards, not harbours. "
            "Including them would quadruple the collection with furniture."},
    {"tag": "man_made=pier", "count": 759810,
     "why": "A pier is a structure inside a harbour, mapped 760,000 times worldwide, mostly as "
            "small ways. Out of scope for an 'is this vessel in a port' join."},
    {"tag": "amenity=ferry_terminal", "count": 37665,
     "why": "A terminal building or stop, not a harbour area; many are on lakes and rivers."},
    {"tag": "waterway=dock", "count": 7152,
     "why": "The dock structure (a gated basin), overlapping `seamark:type=harbour_basin` where "
            "it matters at sea and otherwise inland."},
    {"tag": "landuse=port", "count": 2,
     "why": "2 uses worldwide; `industrial=port` and `landuse=harbour` are the tags in use."},
    {"tag": "harbour=marina / harbour=fishing", "count": 75,
     "why": "9 and 66 uses; `leisure=marina` and `seamark:harbour:category=fishing` carry the "
            "same meaning at scale, and both are queried."},
]

# This catalog's five-class grouping of the seven tags, for the default style and for a
# reader who wants one column rather than seven flags. Derived, not an OSM tag.
HARBOUR_KINDS = {
    "port": "A commercial port area: `industrial=port` or `landuse=harbour`.",
    "harbour": "A harbour: `seamark:type=harbour` or the generic `harbour=yes`.",
    "harbour_basin": "An enclosed basin inside a harbour: `seamark:type=harbour_basin`.",
    "anchorage": "A charted anchorage: `seamark:type=anchorage`.",
    "marina": "A leisure marina: `leisure=marina`.",
}
# Precedence when a feature carries more than one of the seven tags: the most specific
# commercial reading wins, so a container terminal mapped as both `industrial=port` and
# `seamark:type=harbour` is a `port`.
HARBOUR_KIND_ORDER = ["port", "harbour_basin", "harbour", "anchorage", "marina"]

# --- Cited code lists (the TAG_GROUPS this file is required to cite) ---------------
# CATHAF, the S-57 harbour-facility category, as the OSM wiki's Seamarks/Harbours page
# tabulates it: value, wiki's own definition. Decoded into `harbour_category_desc`.
CATHAF: dict[str, str] = {
    "roro": "RoRo-terminal: a terminal for roll-on roll-off ferries.",
    "ferry": "Ferry terminal: a terminal for passenger and vehicle ferries.",
    "fishing": "Fishing harbour: a harbour with facilities for fishing boats.",
    "marina": "Yacht harbour/marina: a harbour with facilities for small boats and yachts.",
    "marina_no_facilities": "Yacht berths without facilities: a harbour for small boats and "
                            "yachts without any facilities.",
    "naval": "Naval base: a centre of operations for naval vessels.",
    "tanker": "Tanker terminal: a terminal for the bulk handling of liquid cargoes.",
    "passenger": "Passenger terminal: a terminal for the loading and unloading of passengers.",
    "shipyard": "Shipyard: a place where ships are built or repaired.",
    "container": "Container terminal: a terminal for container ships.",
    "bulk": "Bulk terminal: a terminal for the handling of bulk materials such as iron ore, "
            "coal, etc.",
    "syncrolift": "Syncrolift: a platform powered by synchronous electric motors used to lift "
                  "vessels (larger than boats) in and out of the water.",
    "straddle_carrier": "Straddle carrier: a wheeled vehicle designed to lift and carry "
                        "containers or vessels within its own framework.",
    "lay_up": "Lay up vessels berth: a berth where lay up vessels are stationed.",
    "timber": "Wood products terminal: a terminal for handling wood products.",
    "service_repair": "Service and repair: a place where mechanical services or repairs can be "
                      "undertaken to engines or other vessel equipment.",
    "quarantine": "Quarantine station: a medical control center located in an isolated spot "
                  "ashore where patients with contagious diseases from vessel in quarantine are "
                  "taken.",
    "seaplane": "Seaplane terminal: a terminal for seaplanes.",
    "cargo": "General cargo terminal: a terminal for handling general cargo.",
    "offshore_support": "Offshore industry support base: a base which provides support and load "
                        "out facilities for offshore industry.",
    "port_support": "Local authority/port service support base: a place where vessels from "
                    "different authorities or port service vessels are stationed.",
}

# CATACH, the S-57 anchorage category, from the OSM wiki's Seamarks/Anchorages page.
# (That page's table header names the key `seamark:anchorage:category` while its value
# templates spell `seamark:type:category`; the key in use in the data is the former.)
CATACH: dict[str, str] = {
    "unrestricted": "Unrestricted anchorage: an area in which vessels anchor or may anchor.",
    "deep_water": "Deep water anchorage: an area in which vessels of deep draught anchor or may "
                  "anchor.",
    "tanker": "Tanker anchorage: an area in which tankers anchor or may anchor.",
    "explosives": "Explosives anchorage: an area set apart for anchored ships discharging or "
                  "receiving explosives.",
    "quarantine": "Quarantine anchorage: an area where a vessel anchors when satisfying "
                  "quarantine regulations.",
    "seaplane": "Sea-plane anchorage: an area in which sea-planes anchor or may anchor.",
    "small_craft": "Small craft anchorage: an area in which yachts and small boats anchor or may "
                   "anchor.",
    "small_craft_mooring": "Small craft mooring area: an area in which yachts and small boats "
                           "moor.",
    "24_hour": "Anchorage for periods up to 24 hours.",
    "pushing": "Anchorage for pushing-navigation vessels.",
    "limited_period": "Anchorage for a limited period of time: an area in which vessels may "
                      "anchor for a period of time not to exceed a specific limit.",
    "non_pushing": "Anchorage for other vessels than pushing-navigation vessels.",
    "dry_cargo": "Anchorage for dry cargo vessels.",
    "raft": "Anchorage for rafts.",
}

TAG_GROUPS: dict[str, dict[str, str]] = {
    # key -> {value: definition}, each list traceable to the wiki page named beside it.
    "seamark:harbour:category": CATHAF,    # wiki Seamarks/Harbours, "Harbour categories"
    "seamark:anchorage:category": CATACH,  # wiki Seamarks/Anchorages, "Anchorage categories"
}
CATHAF_PAGE = wiki("Seamarks/Harbours")
CATACH_PAGE = wiki("Seamarks/Anchorages")

# --- Overpass ----------------------------------------------------------------------
OVERPASS = "https://overpass-api.de/api/interpreter"
OVERPASS_ABOUT = "https://wiki.openstreetmap.org/wiki/Overpass_API"
OVERPASS_NOTE_WORDS = ("“The data included in this document is from www.openstreetmap.org. The "
                       "data is made available under ODbL.”")


def overpass_name(tag: dict) -> str:
    """The cache file name of one tag's extract, as `tag["name"]` fixes it."""
    return tag["name"]


def overpass_query(tag: dict) -> str:
    """One global query per tag. `(._;>;)` pulls in the member nodes and ways, so the
    XML is a complete OSM document GDAL's OSM driver can assemble relations from."""
    return (f'[out:xml][timeout:1800];\nnwr["{tag["key"]}"="{tag["value"]}"];\n'
            "(._;>;);\nout meta;\n")


def fetch_overpass(cid: str, tag: dict, *, force: bool = False) -> Path:
    """Fetch one tag's global extract as OSM XML, cached under sources/."""
    d = mc.source_dir(cid)
    out = d / (overpass_name(tag) + ".osm")
    if out.exists() and out.stat().st_size > 0 and not force:
        return out
    q = d / (overpass_name(tag) + ".overpassql")
    q.write_text(overpass_query(tag))
    part = out.with_suffix(".osm.part")
    mc.log(cid, f"overpass {tag['key']}={tag['value']} (expect ~{tag['taginfo']['all']:,} elements)")
    mc.run(["curl", "-sSf", "--retry", "2", "--retry-delay", "60", "-m", "2400",
            "-A", "portolan-mirrors-maritime-data "
                  "(+https://github.com/portolan-mirrors/maritime-data-catalog)",
            "--data-binary", f"@{q}", OVERPASS, "-o", str(part)])
    part.rename(out)
    return out


def osm_base(path: Path) -> str:
    """The `<meta osm_base="...">` timestamp Overpass stamps on its answer.

    This is the release of a harbour build: the moment of the OSM database the extract
    was cut from, to the second.
    """
    with path.open(errors="replace") as fh:
        head = fh.read(4096)
    m = re.search(r'osm_base="([^"]+)"', head)
    if not m:
        raise SystemExit(f"{path}: no osm_base in the Overpass answer")
    return m.group(1)


# GDAL's OSM driver decides what is a polygon from `closed_ways_are_polygons`, and
# reports only the keys named in `attributes` as columns. The shipped osmconf.ini lists
# neither `harbour`, `industrial` nor any `seamark:*` key, so a closed way tagged
# `seamark:type=harbour` would arrive as a LineString with no tag columns. This is the
# configuration the harbour builder passes as the OSM driver's CONFIG_FILE.
OSM_KEYS = ["name", "name:en", "harbour", "industrial", "landuse", "leisure", "seamark:type",
            "seamark:name", "seamark:harbour:category", "seamark:anchorage:category",
            "operator", "website", "wikidata", "ref", "type"]
OSMCONF = """# Written by tools/osmcommon.py for ports/osm-harbours. Do not edit by hand.
[general]
closed_ways_are_polygons=harbour,industrial,landuse,leisure,seamark:type,natural,amenity,man_made,waterway,place,boundary,building
attribute_name_laundering=yes
report_all_tags=yes

[points]
osm_id=yes
osm_version=yes
osm_timestamp=yes
attributes={keys}
other_tags=yes

[lines]
osm_id=yes
osm_version=yes
osm_timestamp=yes
attributes={keys}
other_tags=yes

[multipolygons]
osm_id=yes
osm_version=yes
osm_timestamp=yes
attributes={keys}
other_tags=yes

[multilinestrings]
osm_id=yes
osm_version=yes
osm_timestamp=yes
attributes={keys}
other_tags=yes

[other_relations]
osm_id=yes
osm_version=yes
osm_timestamp=yes
attributes={keys}
other_tags=yes
"""


def osmconf_path(cid: str) -> Path:
    """Write the OSM-driver configuration and return its path."""
    p = mc.tmp_dir(cid) / "osmconf.ini"
    p.write_text(OSMCONF.replace("{keys}", ",".join(OSM_KEYS)))
    return p


def col(key: str) -> str:
    """The column name GDAL gives an OSM key, with `attribute_name_laundering=yes`."""
    return key.replace(":", "_")


# --- DuckDB plumbing, shared by the three builders ---------------------------------
def con(memory: str = "6GB"):
    import duckdb

    c = duckdb.connect()
    c.execute("SET enable_progress_bar=false")
    c.execute(f"SET memory_limit='{memory}'")
    c.execute(f"SET temp_directory='{mc.TMP.as_posix()}'")
    c.execute("INSTALL spatial; LOAD spatial;")
    return c


def clean(expr: str = "geom") -> str:
    """Valid, polygonal, one geometry type: the `ST_MakeValid` dance every polygon
    source in this catalog goes through (see `mrcommon.clean` for the same text)."""
    mv = f"ST_MakeValid({expr})"
    return (f"ST_Multi(CASE WHEN ST_GeometryType({mv}) = 'GEOMETRYCOLLECTION' "
            f"THEN ST_CollectionExtract({mv}, 3) ELSE {mv} END)")


def write_geoparquet(c, select_sql: str, out: Path, *, cid: str, tmp: Path,
                     row_group_size: int = 16384) -> str:
    """DuckDB writes plain Parquet; `gpio sort hilbert` is the last writer, because
    GDAL 3.10 cannot write the Parquet-native GEOMETRY logical type."""
    out.parent.mkdir(parents=True, exist_ok=True)
    unsorted = tmp / (out.stem + "-unsorted.parquet")
    c.execute(f"COPY ({select_sql}) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    note = mc.gpio_sort(unsorted, out, row_group_size=row_group_size)
    unsorted.unlink()
    mc.log(cid, f"{out.name}: {out.stat().st_size:,} bytes | gpio check: {note}")
    return note


def subdivide(c, parquet: Path, out: Path, *, cid: str, tmp: Path, key_cols: list[str],
              max_vertices: int = 256, row_group_size: int = 2048) -> dict:
    """The `*-subdivided` companion AGENTS.md "Built for the join" asks for.

    `ST_Subdivide` is available in duckdb-spatial 1.5.6 (checked at build time), so this
    is SQL rather than `tools/collections/fisheries_subdivide.py`: these files hold
    millions of rows and will not fit in a Python list of WKB.
    """
    cols = ", ".join(f'"{k}"' for k in key_cols)
    sql = (f"SELECT {cols}, (d.path[1] - 1)::INTEGER AS part_index, "
           "ST_NPoints(d.geom)::INTEGER AS vertex_count, ST_AsWKB(d.geom) AS geometry FROM ("
           f"  SELECT {cols}, UNNEST(ST_Dump(ST_Subdivide(geom, {max_vertices}))) AS d"
           f"  FROM (SELECT {cols}, geometry AS geom FROM read_parquet('{parquet.as_posix()}'))"
           ") WHERE NOT ST_IsEmpty(d.geom)")
    write_geoparquet(c, sql, out, cid=cid, tmp=tmp, row_group_size=row_group_size)
    n, mx, avg = c.execute(
        f"SELECT count(*), max(vertex_count), round(avg(vertex_count), 1) "
        f"FROM read_parquet('{out.as_posix()}')").fetchone()
    mc.log(cid, f"{out.name}: {n:,} pieces, max {mx} vertices, mean {avg}")
    return {"pieces": n, "max_vertices": mx, "mean_vertices": avg,
            "bytes": out.stat().st_size, "max_vertices_requested": max_vertices}


def dateline_check(c, parquet: Path) -> dict:
    """Does any single geometry part straddle the antimeridian? (AGENTS.md data rule.)

    Same test as `mrcommon.dateline_check`: a part whose own bounding box reaches below
    -170 and above +170 wraps the seam instead of stopping at it.
    """
    p = parquet.as_posix()
    parts, straddling, polar = c.execute(f"""
        WITH parts AS (
            SELECT UNNEST(ST_Dump(geometry)).geom AS g
            FROM read_parquet('{p}') WHERE geometry IS NOT NULL)
        SELECT count(*),
               count(*) FILTER (WHERE ST_XMin(g) < -170 AND ST_XMax(g) > 170
                                AND ST_YMax(g) < 60 AND ST_YMin(g) > -60),
               count(*) FILTER (WHERE ST_XMin(g) < -170 AND ST_XMax(g) > 170
                                AND (ST_YMax(g) >= 60 OR ST_YMin(g) <= -60))
        FROM parts""").fetchone()
    return {"parts": parts, "straddling": straddling, "circumpolar": polar}


def tile_note(stats: dict) -> str:
    return (f"z{stats['zmin']}-{stats['zmax']}, largest tile {stats['max_tile_bytes']:,} B, "
            f"z0 {stats['z0_bytes']:,} B")


# --- Palettes ----------------------------------------------------------------------
# docs/research/styles-plan.md "Cross-catalog palette plan": `coast-bathymetry` is a
# cyan sequential family and `ports` is amber/gold. Each collection takes a different
# position in its family so siblings stay apart in a card grid.
PALETTE = {
    # (dark, anchor, light). Water takes the deep end of the cyan family, land the pale
    # end with a brown-free warm-grey accent, so the two read as complements.
    "osm-water-polygons": ("#09253a", "#1c6fa5", "#bfe3f5"),
    "osm-land-polygons": ("#123b4d", "#3f8ca8", "#d6ecf3"),
    # Amber: the World Port Index sits at the family's mid gold (#c98a1d), so OSM
    # harbours take the darker, browner position to stay distinct beside it.
    "osm-harbours": ("#5c3708", "#a06a12", "#ffd27a"),
}
