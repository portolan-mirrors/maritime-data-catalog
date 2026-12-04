#!/usr/bin/env python3
"""Build the `ports/un-locode` collection end to end.

    python tools/collections/build_un-locode.py [--refresh] [--skip-tiles]

UN/LOCODE as points: the table that resolves the free-text destination an AIS
Message 5 carries (very often a bare LOCODE such as `NLRTM`) to a place on the
map. Built from the coordinates-improved community mirror
`cristan/improved-un-locodes`, because the official UN/LOCODE release has
coordinates for only about 80% of its locations and UNECE's own terms conflict
with themselves (see the README).

Writes:

  staging/publish/ports/un-locode/un-locode.parquet
  staging/publish/ports/un-locode/un-locode.pmtiles
  catalog/ports/un-locode/{collection.json,README.md,AGENTS.md,styles/*.json}

Every number in the docs is computed here.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from marcommon import (  # noqa: E402
    PUBLIC_BASE, browser_url, catalog_dir, coll_path, download, gpio_sort, log as _log,
    match, publish_dir, source_dir, step, style_doc, tmp_dir, tylertoo, write_collection,
    write_readme, write_style_files,
)

ID = "un-locode"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)

MIRROR = "https://github.com/cristan/improved-un-locodes"
RAW = "https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data"
MIRROR_README = f"{MIRROR}#readme"
MIRROR_ATTRIB = f"{MIRROR}/blob/main/ATTRIBUTION.txt"
MIRROR_DATAPKG = f"{MIRROR}/blob/main/datapackage.json"
MIRROR_LOCATIONS = f"{MIRROR}/blob/main/determining-locations.md"
MIRROR_GENSCRIPT = f"{MIRROR}/blob/main/scripts/analyze-and-improve/generate-improved-coordinates.js"
UNECE_PUBS = "https://unlocode.unece.org/publications"
UNECE_TERMS = "https://unlocode.unece.org/terms"
UNECE_MANUAL = "https://unece.org/trade/cefact/UNLOCODE-Download"
UNECE_ABOUT = "https://unece.org/trade/uncefact/unlocode"
ODBL = "https://opendatacommons.org/licenses/odbl/1-0/"
OSM_COPYRIGHT = "https://www.openstreetmap.org/copyright"
CCBY = "https://creativecommons.org/licenses/by/4.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
NOMINATIM = "https://nominatim.org/release-docs/latest/api/Overview/"
WIKIDATA = "https://www.wikidata.org/"
ISO_PAGE = "https://www.iso.org/iso-3166-country-codes.html"
ATTRIBUTION = ("UNECE UN/LOCODE (CC BY 4.0); coordinates (c) OpenStreetMap contributors (ODbL) via "
               "Nominatim; aliases and some coordinates from Wikidata (CC0); compiled by "
               "cristan/improved-un-locodes")

FILES = ["code-list-improved.csv", "parents.csv", "function-classifiers.csv",
         "status-indicators.csv", "subdivision-codes.csv", "country-codes.csv"]

# The eight positions of the UN/LOCODE Function classifier, read off the data (every
# position holds either '-' or one fixed character) and named from the mirror's own
# function-classifiers.csv, which carries UNECE's wording. Position 1 also takes '0'.
FUNCTION_POSITIONS = [
    (1, "1", "is_port", "maritime port"),
    (2, "2", "is_rail", "rail terminal"),
    (3, "3", "is_road", "road terminal"),
    (4, "4", "is_airport", "airport"),
    (5, "5", "is_postal", "postal exchange office"),
    (6, "6", "is_multimodal", "multimodal"),
    (7, "7", "is_fixed_transport", "fixed transport installation"),
    (8, "B", "is_border", "cross-border"),
]
# One ranked label per row for the default style: the first that applies wins, and the
# order puts the maritime reading first because that is what this catalog is for.
CLASS_ORDER = ["maritime port", "multimodal", "inland road or rail", "airport",
               "postal exchange office", "fixed transport installation", "cross-border",
               "not officially functional", "no function listed"]


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def fetch(force: bool) -> None:
    for name in FILES:
        p = download(f"{RAW}/{name}", SRC / name, force=force)
        log(f"{name}: {p.stat().st_size:,} bytes")


def iso3_map() -> list[tuple[str, str, str]]:
    """[(alpha_2, alpha_3, ISO 3166-1 name)] for every code the source uses.

    UN/LOCODE's country column is ISO 3166-1 alpha-2 with one addition of its own,
    `XZ` ("Installations in International Waters"), which has no ISO code at all; it
    simply gets no iso3. Nothing else is special-cased.
    """
    import csv
    import pycountry

    out = []
    with (SRC / "country-codes.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            c = pycountry.countries.get(alpha_2=row["CountryCode"])
            if c:
                out.append((c.alpha_2, c.alpha_3, c.name))
    return out


def build_parquet() -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute(f"""CREATE TEMP VIEW raw AS SELECT * FROM read_csv(
        '{(SRC / 'code-list-improved.csv').as_posix()}', header=true, sample_size=-1, all_varchar=true)""")
    for name, view in (("parents.csv", "parents"), ("function-classifiers.csv", "fnc"),
                       ("status-indicators.csv", "sts"), ("subdivision-codes.csv", "subs")):
        con.execute(f"""CREATE TEMP VIEW {view} AS SELECT * FROM read_csv(
            '{(SRC / name).as_posix()}', header=true, all_varchar=true)""")
    con.execute("CREATE TEMP TABLE iso (alpha2 VARCHAR, alpha3 VARCHAR, iso_name VARCHAR)")
    con.executemany("INSERT INTO iso VALUES (?, ?, ?)", iso3_map())

    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    # function_desc: the decoded classifier, in position order, joined with " + ".
    desc_parts = " || ".join(
        f"""CASE WHEN substr(r.Function, {pos}, 1) = '{ch}'
             THEN (SELECT ', ' || FunctionDescription FROM fnc WHERE FunctionCode = '{ch}') ELSE '' END"""
        for pos, ch, _, _ in FUNCTION_POSITIONS)
    flags = ",\n           ".join(
        f"substr(r.Function, {pos}, 1) = '{ch}' AS {col}" for pos, ch, col, _ in FUNCTION_POSITIONS)
    # function_class: first label in CLASS_ORDER that applies.
    fclass = """CASE
            WHEN substr(r.Function, 1, 1) = '1' THEN 'maritime port'
            WHEN substr(r.Function, 6, 1) = '6' THEN 'multimodal'
            WHEN substr(r.Function, 2, 1) = '2' OR substr(r.Function, 3, 1) = '3'
                 THEN 'inland road or rail'
            WHEN substr(r.Function, 4, 1) = '4' THEN 'airport'
            WHEN substr(r.Function, 5, 1) = '5' THEN 'postal exchange office'
            WHEN substr(r.Function, 7, 1) = '7' THEN 'fixed transport installation'
            WHEN substr(r.Function, 8, 1) = 'B' THEN 'cross-border'
            WHEN substr(r.Function, 1, 1) = '0' THEN 'not officially functional'
            ELSE 'no function listed' END"""
    # Both lookups have genuine duplicate keys in the source and would multiply rows:
    # parents.csv records more than one parent for 63 LOCODEs, and subdivision-codes.csv
    # carries two names for MA-KES. Collapse each to one row per key, keeping every value
    # the source holds rather than silently choosing: parents are comma-joined, and the
    # two subdivision names are joined with " / ". Deterministic, so a rebuild is stable.
    sql = f"""
    WITH top AS (SELECT Country FROM raw GROUP BY 1 ORDER BY count(*) DESC, Country LIMIT 12),
    parents1 AS (SELECT Unlocode, string_agg(Parent, ',' ORDER BY Parent) AS Parent
                 FROM parents GROUP BY 1),
    subs1 AS (SELECT SUCountry, SUCode,
                     string_agg(DISTINCT SUName, ' / ' ORDER BY SUName) AS SUName,
                     string_agg(DISTINCT SUType, ' / ' ORDER BY SUType) AS SUType
              FROM subs GROUP BY 1, 2)
    SELECT r.Country || r.Location AS locode,
           r.Country AS country,
           i.alpha3 AS iso3,
           i.iso_name AS country_name,
           r.Location AS location_code,
           r.Name AS name,
           r.NameWoDiacritics AS name_wo_diacritics,
           r.Subdivision AS subdivision,
           CASE WHEN r.Subdivision IS NOT NULL
                THEN r.Country || '-' || r.Subdivision END AS subdivision_iso_3166_2,
           s.SUName AS subdivision_name,
           s.SUType AS subdivision_type,
           r.Status AS status,
           st.STDescription AS status_desc,
           r.Function AS function,
           nullif(ltrim({desc_parts}, ', '), '') AS function_desc,
           {fclass} AS function_class,
           {flags},
           r.IATA AS iata,
           r.Remarks AS remarks,
           r.Change AS change,
           CASE r.Change WHEN '+' THEN 'newly added'
                         WHEN 'X' THEN 'to be removed'
                         WHEN '|' THEN 'changed'
                         WHEN '#' THEN 'name changed'
                         WHEN '=' THEN 'reference entry'
                         WHEN '!' THEN 'US location with a duplicate IATA code' END AS change_desc,
           r.Date AS date_yymm,
           CASE WHEN r.Date IS NOT NULL AND length(r.Date) = 4
                THEN CASE WHEN substr(r.Date, 1, 2) >= '70' THEN '19' ELSE '20' END
                     || substr(r.Date, 1, 2) || '-' || substr(r.Date, 3, 2) END AS listed_month,
           nullif(r.Coordinates, '') AS coordinates_ddmm,
           try_cast(split_part(r.CoordinatesDecimal, ',', 2) AS DOUBLE) AS longitude,
           try_cast(split_part(r.CoordinatesDecimal, ',', 1) AS DOUBLE) AS latitude,
           CASE WHEN r.Source = 'UN/LOCODE' THEN 'official'
                WHEN r.Source LIKE '%openstreetmap.org%' THEN 'openstreetmap'
                WHEN r.Source LIKE '%wikidata.org%' THEN 'wikidata'
                WHEN r.Source = 'N/A' OR r.Source IS NULL THEN 'none'
                ELSE 'other_locode' END AS coordinate_source,
           CASE WHEN r.Source LIKE 'http%' THEN r.Source END AS coordinate_source_url,
           CASE WHEN r.Source NOT LIKE 'http%' AND r.Source NOT IN ('UN/LOCODE', 'N/A')
                THEN r.Source END AS coordinate_source_locode,
           try_cast(r.Distance AS INTEGER) AS coordinate_disagreement_km,
           CASE WHEN try_cast(r.Distance AS INTEGER) IS NULL THEN r.Distance END AS coordinate_note,
           p.Parent AS parent_locode,
           CASE WHEN r.Country IN (SELECT Country FROM top) THEN r.Country
                ELSE 'other' END AS country_class,
           CASE WHEN r.CoordinatesDecimal IS NOT NULL AND r.CoordinatesDecimal <> ''
                THEN ST_AsWKB(ST_Point(
                       try_cast(split_part(r.CoordinatesDecimal, ',', 2) AS DOUBLE),
                       try_cast(split_part(r.CoordinatesDecimal, ',', 1) AS DOUBLE))) END AS geometry
    FROM raw r
    LEFT JOIN iso i ON i.alpha2 = r.Country
    LEFT JOIN sts st ON st.STStatus = r.Status
    LEFT JOIN subs1 s ON s.SUCountry = r.Country AND s.SUCode = r.Subdivision
    LEFT JOIN parents1 p ON p.Unlocode = r.Country || r.Location
    ORDER BY locode"""
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    n_tmp = con.execute(f"SELECT count(*) FROM '{tmp.as_posix()}'").fetchone()[0]
    if n_tmp != n_raw:
        raise SystemExit(f"row count changed in the join: {n_raw} in, {n_tmp} out")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET.as_posix()}'").fetchone()[0]
    log(f"rows in source CSV {n_raw}, written {n}, {PARQUET.stat().st_size:,} bytes")
    return {"rows_in": n_raw, "rows": n}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["locode", "country", "iso3", "name", "name_wo_diacritics", "location_code",
              "function", "function_desc", "function_class", "is_port", "is_airport",
              "status", "status_desc", "iata", "subdivision_name", "coordinate_source",
              "coordinate_disagreement_km", "country_class", "parent_locode"]


def build_tiles(f: dict) -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="UN/LOCODE locations",
                 description=(f"UN/LOCODE: {f['with_geom']:,} coded trade and transport locations with "
                              "coordinates, of which {ports:,} are maritime ports".format(ports=f["ports"])),
                 attribution=ATTRIBUTION, include=TILE_PROPS,
                 extra=["--min-zoom", "0"], max_zoom="auto:12")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, largest tile {t['max_tile_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
# Palette note: the sibling point collections in this catalog use purples (Natural
# Earth style heritage), reds and oranges. UN/LOCODE takes a green-to-magenta set so a
# card grid does not read as one dataset twice.
CLASS_COLORS = [("maritime port", "#00695c"), ("multimodal", "#1b7837"), ("inland road or rail", "#9e9d24"),
                ("airport", "#1565c0"), ("postal exchange office", "#6a1b9a"),
                ("fixed transport installation", "#ad1457"), ("cross-border", "#ef6c00"),
                ("not officially functional", "#78909c"), ("no function listed", "#bdbdbd")]
SOURCE_COLORS = [("official", "#00695c"), ("openstreetmap", "#7cb342"), ("wikidata", "#8e24aa"),
                 ("other_locode", "#ef6c00"), ("none", "#9e9e9e")]
STATUS_COLORS = [("AA", "#004d40"), ("AC", "#00695c"), ("AF", "#00897b"), ("AI", "#4db6ac"),
                 ("AM", "#80cbc4"), ("AQ", "#aed581"), ("AS", "#558b2f"), ("QQ", "#fdd835"),
                 ("RL", "#9e9e9e"), ("RN", "#1565c0"), ("RQ", "#5e35b1"), ("RR", "#6d4c41"),
                 ("UR", "#ad1457"), ("XX", "#c62828")]
DISAGREE_BANDS = [(1, "#99d8c9"), (5, "#66c2a4"), (20, "#41ae76"), (100, "#238b45"), (500, "#005824")]
COUNTRY_PALETTE = ["#00695c", "#1b7837", "#7cb342", "#c0ca33", "#f9a825", "#ef6c00",
                   "#c62828", "#ad1457", "#6a1b9a", "#4527a0", "#1565c0", "#00838f"]
RADIUS = ["interpolate", ["linear"], ["zoom"], 0, 0.9, 3, 1.6, 6, 2.6, 10, 4.2, 14, 7]
RADIUS_PORT = ["interpolate", ["linear"], ["zoom"],
               0, ["case", ["get", "is_port"], 1.4, 0.7],
               4, ["case", ["get", "is_port"], 3.2, 1.6],
               8, ["case", ["get", "is_port"], 6.0, 3.0],
               13, ["case", ["get", "is_port"], 9.0, 4.5]]


def circle(layer_id, color, *, radius=None, opacity=0.85, sort=None, flt=None):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or RADIUS,
                       "circle-opacity": opacity}}
    if sort:
        layer["layout"] = {"circle-sort-key": sort}
    if flt:
        layer["filter"] = flt
    return layer


STYLES = [
    {"file": "function.json", "default": True, "title": "What the location is for (function)",
     "description": "Colour by the first function the UN/LOCODE function classifier lists, maritime reading "
                    "first: dark teal maritime port, green multimodal, olive inland road or rail, blue airport, "
                    "purple postal exchange office, magenta fixed transport installation, orange cross-border, "
                    "slate 'not officially functional'. Ports are drawn larger and on top, because a port is what "
                    "an AIS destination usually means."},
    {"file": "coordinate-source.json", "default": False, "title": "Where the coordinate came from",
     "description": "Teal: UNECE's own coordinate was accepted. Light green: the coordinate is from "
                    "OpenStreetMap via Nominatim, because UNECE published none or published one that failed a "
                    "check. Purple: from Wikidata. Orange: another UN/LOCODE's coordinate was reused. Grey: no "
                    "coordinate at all (those rows carry no geometry and so do not appear). Read this before "
                    "trusting a position."},
    {"file": "coordinate-disagreement.json", "default": False,
     "title": "How far the sources disagree (km)",
     "description": "Pale to dark green steps by `coordinate_disagreement_km`, the rounded great-circle distance "
                    "between the coordinate published here and the alternative the mirror compared it against: "
                    "under 1 km, 1-4, 5-19, 20-99, 100-499, 500 km and more. Dark points are places where the two "
                    "sources name different spots on the earth; treat them as unresolved. Rows with no comparison "
                    "(no alternative source) are not coloured by this style."},
    {"file": "status.json", "default": False, "title": "UNECE approval status",
     "description": "Colour by UNECE's two-letter status indicator, decoded in `status_desc`: teals are the "
                    "approved forms (approved by a national agency, customs, a facilitation body, a "
                    "standardisation body, the UN/LOCODE maintenance agency, or adopted by IATA or ECLAC), grey "
                    "is 'recognised location' (the commonest value by far, name checked against a gazetteer, "
                    "nothing more), yellow 'not verified since date of entry', blue a national request, magenta a "
                    "user request not officially approved, red 'will be removed from the next issue'."},
    {"file": "country.json", "default": False, "title": "The twelve countries with the most entries",
     "description": "One colour for each of the twelve countries holding the most UN/LOCODE entries, and grey "
                    "for everywhere else. UN/LOCODE coverage is extremely uneven between countries, and this is "
                    "the fastest way to see it: the listed twelve hold most of the table."},
    {"file": "plain.json", "default": False, "title": "Every location, one colour",
     "description": "Every location as one small dark teal dot, no classification. Use it to read the shape of "
                    "the coverage itself, where UN/LOCODE is dense and where it is empty, without a colour "
                    "scheme competing for attention. A single-colour layer carries no legend by design."},
]


def write_styles(f: dict) -> None:
    present_classes = [(k, c) for k, c in CLASS_COLORS if k in f["class_counts"]]
    present_sources = [(k, c) for k, c in SOURCE_COLORS if k in f["source_counts"]]
    present_status = [(k, c) for k, c in STATUS_COLORS if k in f["status_counts"]]
    s = {}
    s["function.json"] = style_doc(ID, PMTILES.name, "UN/LOCODE by function", [
        circle("function", match("function_class", present_classes), radius=RADIUS_PORT,
               sort=["case", ["get", "is_port"], 3, ["get", "is_multimodal"], 2, 1])], ATTRIBUTION)
    s["coordinate-source.json"] = style_doc(ID, PMTILES.name, "UN/LOCODE by coordinate source", [
        circle("coordinate-source", match("coordinate_source", present_sources),
               sort=["match", ["get", "coordinate_source"], "official", 1, 3])], ATTRIBUTION)
    s["coordinate-disagreement.json"] = style_doc(
        ID, PMTILES.name, "UN/LOCODE by source disagreement", [
            circle("disagreement", step("coordinate_disagreement_km", "#e5f5f9", DISAGREE_BANDS),
                   sort=["get", "coordinate_disagreement_km"],
                   flt=["has", "coordinate_disagreement_km"])], ATTRIBUTION)
    s["status.json"] = style_doc(ID, PMTILES.name, "UN/LOCODE by UNECE status", [
        circle("status", match("status", present_status),
               sort=["match", ["get", "status"], "RL", 1, 3])], ATTRIBUTION)
    s["country.json"] = style_doc(ID, PMTILES.name, "UN/LOCODE by country (top twelve)", [
        circle("country", match("country_class", f["country_pairs"], "#cfd8dc"),
               sort=["match", ["get", "country_class"], "other", 1, 3])], ATTRIBUTION)
    s["plain.json"] = style_doc(ID, PMTILES.name, "UN/LOCODE, every location", [
        circle("plain", "#00695c", opacity=0.7)], ATTRIBUTION)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts
# ---------------------------------------------------------------------------
def facts() -> dict:
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    f: dict = {}
    f["n"] = q(f"SELECT count(*) FROM '{p}'")[0][0]
    f["with_geom"] = q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["no_geom"] = f["n"] - f["with_geom"]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["countries"] = q(f"SELECT count(DISTINCT country) FROM '{p}'")[0][0]
    f["iso3"] = q(f"SELECT count(DISTINCT iso3) FROM '{p}'")[0][0]
    f["no_iso3"] = q(f"SELECT count(*) FROM '{p}' WHERE iso3 IS NULL")[0][0]
    f["no_iso3_countries"] = q(f"SELECT DISTINCT country FROM '{p}' WHERE iso3 IS NULL ORDER BY 1")
    f["ports"] = q(f"SELECT count(*) FILTER (WHERE is_port) FROM '{p}'")[0][0]
    f["ports_geom"] = q(f"SELECT count(*) FILTER (WHERE is_port AND geometry IS NOT NULL) FROM '{p}'")[0][0]
    f["flags"] = {col: q(f"SELECT count(*) FILTER (WHERE {col}) FROM '{p}'")[0][0]
                  for _, _, col, _ in FUNCTION_POSITIONS}
    f["class_counts"] = dict(q(f"SELECT function_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["source_counts"] = dict(q(f"SELECT coordinate_source, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["status_counts"] = dict(q(f"SELECT coalesce(status, 'null'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["status_desc"] = dict(q(f"SELECT status, any_value(status_desc) FROM '{p}' WHERE status IS NOT NULL GROUP BY 1"))
    f["note_counts"] = dict(q(f"SELECT coalesce(coordinate_note, '(a number)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["disagree"] = q(f"""SELECT count(coordinate_disagreement_km), median(coordinate_disagreement_km),
                          quantile_cont(coordinate_disagreement_km, 0.9), max(coordinate_disagreement_km)
                          FROM '{p}'""")[0]
    f["disagree_bands"] = q(f"""SELECT CASE WHEN coordinate_disagreement_km < 1 THEN '0'
                                      WHEN coordinate_disagreement_km < 5 THEN '1-4'
                                      WHEN coordinate_disagreement_km < 20 THEN '5-19'
                                      WHEN coordinate_disagreement_km < 100 THEN '20-99'
                                      WHEN coordinate_disagreement_km < 500 THEN '100-499'
                                      ELSE '500+' END AS band, count(*)
                                FROM '{p}' WHERE coordinate_disagreement_km IS NOT NULL
                                GROUP BY 1 ORDER BY min(coordinate_disagreement_km)""")
    f["worst"] = q(f"""SELECT locode, name, country, coordinate_disagreement_km, coordinate_source
                       FROM '{p}' WHERE coordinate_disagreement_km IS NOT NULL
                       ORDER BY coordinate_disagreement_km DESC LIMIT 6""")
    f["by_country"] = q(f"SELECT country, any_value(country_name), count(*) FROM '{p}' GROUP BY 1 ORDER BY 3 DESC LIMIT 12")
    f["top12_share"] = q(f"""SELECT count(*) FROM '{p}' WHERE country IN
        (SELECT country FROM '{p}' GROUP BY 1 ORDER BY count(*) DESC LIMIT 12)""")[0][0]
    top = q(f"""SELECT country_class, count(*) FROM '{p}' WHERE country_class <> 'other'
                GROUP BY 1 ORDER BY 2 DESC, 1""")
    f["country_pairs"] = [(c, COUNTRY_PALETTE[i]) for i, (c, _) in enumerate(top)]
    f["class_other"] = q(f"SELECT count(*) FROM '{p}' WHERE country_class = 'other'")[0][0]
    f["parents"] = q(f"SELECT count(parent_locode) FROM '{p}'")[0][0]
    f["multi_parent"] = q(f"SELECT count(*) FROM '{p}' WHERE parent_locode LIKE '%,%'")[0][0]
    f["multi_subdiv"] = q(f"SELECT count(*) FROM '{p}' WHERE subdivision_name LIKE '% / %'")[0][0]
    f["iata"] = q(f"SELECT count(iata) FROM '{p}'")[0][0]
    f["subdiv"] = q(f"SELECT count(subdivision), count(subdivision_name) FROM '{p}'")[0]
    f["remarks"] = q(f"SELECT count(remarks) FROM '{p}'")[0][0]
    f["change_counts"] = dict(q(f"SELECT coalesce(change_desc, 'no change marker'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["dup_locode"] = q(f"SELECT count(*) FROM (SELECT locode FROM '{p}' GROUP BY 1 HAVING count(*) > 1)")[0][0]
    f["xz"] = q(f"SELECT count(*) FROM '{p}' WHERE country = 'XZ'")[0][0]
    f["xz_sample"] = q(f"SELECT locode, name, remarks FROM '{p}' WHERE country = 'XZ' ORDER BY locode LIMIT 5")
    f["month_range"] = q(f"SELECT min(listed_month), max(listed_month) FROM '{p}'")[0]
    f["no_date"] = q(f"SELECT count(*) FROM '{p}' WHERE date_yymm IS NULL")[0][0]
    f["ddmm_differs"] = q(f"""SELECT count(*) FROM '{p}'
        WHERE coordinate_source <> 'official' AND coordinates_ddmm IS NOT NULL""")[0][0]
    f["rotterdam"] = q(f"SELECT locode, name, longitude, latitude, function_desc FROM '{p}' WHERE locode = 'NLRTM'")[0]
    f["class_order"] = [c for c in CLASS_ORDER if c in f["class_counts"]]
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def function_code_descriptions() -> dict[str, str]:
    """{code: UNECE's own wording} from the mirror's function-classifiers.csv."""
    import csv

    with (SRC / "function-classifiers.csv").open(encoding="utf-8") as fh:
        return {r["FunctionCode"]: r["FunctionDescription"] for r in csv.DictReader(fh)}


# ---------------------------------------------------------------------------
# Part 5: columns and docs
# ---------------------------------------------------------------------------
def columns(f: dict) -> list[dict]:
    fn_rows = "; ".join(f"position {pos} = `{ch}` ({label}, {f['flags'][col]:,} rows)"
                        for pos, ch, col, label in FUNCTION_POSITIONS)
    statuses = "; ".join(f"`{k}` {f['status_desc'].get(k, 'not described in the code list')} ({v:,})"
                         for k, v in f["status_counts"].items())
    notes = "; ".join(f"`{k}` ({v:,})" for k, v in f["note_counts"].items())
    sources = "; ".join(f"`{k}` ({v:,})" for k, v in f["source_counts"].items())
    changes = "; ".join(f"{k} ({v:,})" for k, v in f["change_counts"].items())
    cols = [
        {"name": "locode", "type": "string", "description": (
            f"Derived. The full five-character UN/LOCODE, `country` concatenated with `location_code` and no "
            f"separator (`NLRTM`, `SGSIN`). This is the collection's key and the string an AIS Message 5 "
            f"destination field usually holds. Unique here: {f['dup_locode']:,} duplicated values. UNECE's own "
            f"release has no such column; it keys on the two source columns separately "
            f"([UN/LOCODE publications]({UNECE_PUBS}), [about UN/LOCODE]({UNECE_ABOUT})).")},
        {"name": "country", "type": "string", "description": (
            f"Source column `Country` ([field list]({MIRROR_DATAPKG})): \"ISO 3166 alpha-2 country code\", two "
            f"upper-case letters. {f['countries']:,} distinct values. UN/LOCODE adds one code of its own that "
            f"ISO 3166 does not define, `XZ` = \"Installations in International Waters\" "
            f"({f['xz']:,} rows, mostly named offshore oil and gas fields); see `iso3`.")},
        {"name": "iso3", "type": "string", "description": (
            f"Derived. ISO 3166-1 alpha-3 code for `country`, resolved through ISO 3166-1 "
            f"([ISO 3166]({ISO_PAGE})). {f['iso3']:,} distinct codes; null on {f['no_iso3']:,} rows, which are "
            f"exactly the rows whose `country` is "
            f"{', '.join('`' + c[0] + '`' for c in f['no_iso3_countries'])} and so has no ISO 3166-1 code. This is "
            f"the join key to every other collection in this catalog that names a country, including "
            f"[derived/mmsi-mid-flag-states](../../derived/mmsi-mid-flag-states/README.md).")},
        {"name": "country_name", "type": "string", "description": (
            f"Derived. The ISO 3166-1 English short name for `country` ([ISO 3166]({ISO_PAGE})). Null wherever "
            "`iso3` is null. This is ISO's wording, not UNECE's: UNECE's own country names are in the mirror's "
            f"[country-codes.csv]({RAW}/country-codes.csv).")},
        {"name": "location_code", "type": "string", "description": (
            f"Source column `Location` ([field list]({MIRROR_DATAPKG})): \"3-character location code (letters and "
            "digits 2-9). Combined with Country it forms the full 5-character UN/LOCODE.\" The digits 0 and 1 are "
            "excluded by UNECE to avoid confusion with the letters O and I.")},
        {"name": "name", "type": "string", "description": (
            f"Source column `Name` ([field list]({MIRROR_DATAPKG})): \"Official name of the location, may include "
            "diacritics.\" The place name as UNECE lists it, which is not always the name in use locally or in "
            f"shipping: see the mirror's [notes on identifying a location]({MIRROR_LOCATIONS}).")},
        {"name": "name_wo_diacritics", "type": "string", "description": (
            f"Source column `NameWoDiacritics` ([field list]({MIRROR_DATAPKG})): \"Name of the location with "
            "diacritics replaced by their ASCII equivalents.\" Use it for a case-insensitive text match against a "
            "free-text destination field, which rarely carries diacritics.")},
        {"name": "subdivision", "type": "string", "description": (
            f"Source column `Subdivision` ([field list]({MIRROR_DATAPKG})): \"ISO 3166-2 subdivision code for the "
            f"location.\" The subdivision part only, without the country prefix. Present on {f['subdiv'][0]:,} of "
            f"{f['n']:,} rows. UNECE's codes lag ISO 3166-2, so some do not resolve: see `subdivision_name`.")},
        {"name": "subdivision_iso_3166_2", "type": "string", "description": (
            "Derived. `country` and `subdivision` joined with a hyphen, which is the full ISO 3166-2 form "
            "(`NL-ZH`). Null where `subdivision` is null. Use this, not `subdivision`, to join to any other "
            "subdivision table.")},
        {"name": "subdivision_name", "type": "string", "description": (
            f"Derived. The subdivision's name, joined from the mirror's "
            f"[subdivision-codes.csv]({RAW}/subdivision-codes.csv) on country and subdivision code. Present on "
            f"{f['subdiv'][1]:,} of the {f['subdiv'][0]:,} rows that carry a code; the shortfall is UNECE "
            f"subdivision codes that are no longer in the subdivision list, a known problem the mirror describes "
            f"as \"a lot of subdivision codes are outdated\" ([notes]({MIRROR_LOCATIONS})). The source list holds "
            f"two names for one code (`MA-KES`); both are kept, joined with ` / `, on {f['multi_subdiv']:,} "
            "rows.")},
        {"name": "subdivision_type", "type": "string", "description": (
            f"Derived. What kind of subdivision it is (`Parish`, `Province`, `State`, ...), from the `SUType` "
            f"column of [subdivision-codes.csv]({RAW}/subdivision-codes.csv). Null wherever `subdivision_name` is.")},
        {"name": "status", "type": "string", "description": (
            f"Source column `Status` ([field list]({MIRROR_DATAPKG})): \"Approval/verification status of the "
            f"entry.\" Two characters, from UNECE's code list, which the mirror publishes as "
            f"[status-indicators.csv]({RAW}/status-indicators.csv). Values here, with UNECE's own wording and row "
            f"counts: {statuses}. This is a quality column, not a lifecycle column: `RL` means only that the name "
            f"was checked against a gazetteer, and it is the commonest value by far.")},
        {"name": "status_desc", "type": "string", "description": (
            f"Derived. UNECE's own description of `status`, joined from "
            f"[status-indicators.csv]({RAW}/status-indicators.csv). Null where `status` is null.")},
        {"name": "function", "type": "string", "description": (
            f"Source column `Function` ([field list]({MIRROR_DATAPKG})): \"8-character function classifier string "
            "indicating which transport functions the location serves. Each position corresponds to a function "
            "code defined in function-classifiers.csv; a digit means the function is present, a dash means "
            f"absent.\" Always eight characters here. The code list is the mirror's "
            f"[function-classifiers.csv]({RAW}/function-classifiers.csv), carrying UNECE's wording. What each "
            f"position holds in this release: {fn_rows}. Position 1 also takes `0`, "
            f"\"Not officially functional\" ({f['class_counts'].get('not officially functional', 0):,} rows). Two "
            f"codes in UNECE's list never occur in this release: `8` (inland water transport) and `A` (Special "
            f"Economic Zone). The mirror warns that functions are often incomplete, \"especially in the US\" "
            f"([notes]({MIRROR_LOCATIONS})), so a missing `1` is weak evidence that a place is not a port.")},
        {"name": "function_desc", "type": "string", "description": (
            f"Derived. Every function the classifier sets, decoded with UNECE's own wording from "
            f"[function-classifiers.csv]({RAW}/function-classifiers.csv) and joined with `, ` in position order "
            "(`Maritime transport (sea port or maritime port), Rail transport`). Null where the classifier sets "
            "nothing. Read this instead of parsing `function` by hand.")},
        {"name": "function_class", "type": "string", "description": (
            "Derived. One label per row for mapping and grouping: the first of "
            f"{', '.join('`' + c + '`' for c in f['class_order'])} that applies, in that order, which puts the "
            "maritime reading first because that is what this catalog is for. A location that is both a port and "
            "an airport is `maritime port` here; the boolean columns give every function set on a row.")},
    ]
    fdesc = function_code_descriptions()
    cols += [
        {"name": col, "type": "boolean", "description": (
            f"Derived. True where position {pos} of `function` is `{ch}`, that is where UNECE records the location "
            f"as a {label}: [code list]({RAW}/function-classifiers.csv) code `{ch}`, "
            f"\"{fdesc[ch]}\". True on {f['flags'][col]:,} of {f['n']:,} rows "
            f"({pct(f['flags'][col], f['n'])}).")}
        for pos, ch, col, label in FUNCTION_POSITIONS
    ]
    cols += [
        {"name": "iata", "type": "string", "description": (
            f"Source column `IATA` ([field list]({MIRROR_DATAPKG})): \"IATA airport code, present only when it "
            f"differs from the UN/LOCODE location code.\" Present on {f['iata']:,} rows. Where it is absent and "
            f"`is_airport` is true, the three characters of `location_code` are usually themselves the IATA code, "
            f"because UN/LOCODE began as the IATA list; the mirror's [notes]({MIRROR_LOCATIONS}) set out when to "
            f"trust that and when not to (some are retired IATA codes since reassigned elsewhere).")},
        {"name": "remarks", "type": "string", "description": (
            f"Source column `Remarks` ([field list]({MIRROR_DATAPKG})): \"Free-text remarks or notes about the "
            f"location entry.\" Present on {f['remarks']:,} rows. Content is not structured: it holds "
            f"cross-references (`cf US MBS Apt`), replacement instructions (`Use <locode>`) and, for the `XZ` "
            f"offshore entries, the country the installation sits off (`Country: NO`).")},
        {"name": "change", "type": "string", "description": (
            f"Source column `Change` ([field list]({MIRROR_DATAPKG})): \"+ (newly added); X (to be removed); | "
            "(changed); # (name changed); = (reference entry); ! (US location with duplicate IATA code)\". The "
            "marker is relative to the previous UNECE issue, so it says what changed in the last release, not "
            "what the entry is.")},
        {"name": "change_desc", "type": "string", "description": (
            f"Derived. `change` decoded with the mirror's own wording ([field list]({MIRROR_DATAPKG})). Null where "
            f"there is no marker. Distribution: {changes}.")},
        {"name": "date_yymm", "type": "string", "description": (
            f"Source column `Date` ([field list]({MIRROR_DATAPKG})): \"Edition date in YYMM format (2-digit year + "
            f"2-digit month, e.g. 0601 = June 2006, 1407 = July 2014). May be empty for some entries.\" Note that "
            f"the mirror's example reads 0601 as June 2006, i.e. YYMM, so the last two digits are the month. Null "
            f"on {f['no_date']:,} rows.")},
        {"name": "listed_month", "type": "string", "description": (
            f"Derived. `date_yymm` as `YYYY-MM`, expanding the two-digit year on the usual pivot (70 and above = "
            f"19xx, below 70 = 20xx). Range in this release: {f['month_range'][0]} to {f['month_range'][1]}. It is "
            f"the UNECE edition the entry was last touched in, not the date the place came into existence.")},
        {"name": "coordinates_ddmm", "type": "string", "description": (
            f"Source column `Coordinates` in the improved file. In UNECE's own release this field holds the "
            f"official position in `DDMM[N/S] DDDMM[W/E]` degrees-and-minutes form; the mirror rewrites it to the "
            f"coordinate it finally chose, in the same format, so on the {f['ddmm_differs']:,} rows where "
            f"`coordinate_source` is not `official` this value is a re-encoding of an OpenStreetMap, Wikidata or "
            f"borrowed coordinate, not UNECE's own published figure ([the script that writes it]({MIRROR_GENSCRIPT})). "
            f"It is kept because it is the form UNECE users recognise; for a position use `longitude` and "
            f"`latitude`, and for UNECE's original coordinate go to the mirror's "
            f"[code-list.csv]({RAW}/code-list.csv) or to [UNECE]({UNECE_PUBS}).")},
        {"name": "longitude", "type": "double", "description": (
            f"Derived. Decimal degrees east, OGC:CRS84, from the first half of the source column "
            f"`CoordinatesDecimal` (which is `lat,lon`, latitude first). Range in this release "
            f"{f['bbox'][0]:.4f} to {f['bbox'][2]:.4f}. Null on the {f['no_geom']:,} rows with no coordinate. Kept "
            "beside the geometry because a LOCODE lookup is usually a tabular join, not a spatial one.")},
        {"name": "latitude", "type": "double", "description": (
            f"Derived. Decimal degrees north, OGC:CRS84, from the second half of the source column "
            f"`CoordinatesDecimal`. Range in this release {f['bbox'][1]:.4f} to {f['bbox'][3]:.4f}. Null on the "
            f"{f['no_geom']:,} rows with no coordinate.")},
        {"name": "coordinate_source", "type": "string", "description": (
            f"Derived from the source column `Source`, which the mirror does not document; the meanings below are "
            f"read off [the script that writes it]({MIRROR_GENSCRIPT}). `official` = UNECE's own coordinate was "
            f"accepted; `openstreetmap` = the coordinate came from [Nominatim]({NOMINATIM}), so it is "
            f"[OpenStreetMap]({OSM_COPYRIGHT}) data under [ODbL]({ODBL}); `wikidata` = from "
            f"[Wikidata]({WIKIDATA}) under [CC0]({CC0}); `other_locode` = the coordinate of a different "
            f"UN/LOCODE entry was reused; `none` = no coordinate was found, and the row carries no geometry. "
            f"Counts: {sources}. **This is the column that decides the licence of a row's position; see the "
            "licence section of the README.**")},
        {"name": "coordinate_source_url", "type": "string", "description": (
            "Derived. The OpenStreetMap or Wikidata URL the coordinate came from, verbatim from the source column "
            "`Source` where it is a URL; null otherwise. It identifies the exact OSM node, way or relation, or "
            "the Wikidata item, so a reader can check the position and attribute it correctly.")},
        {"name": "coordinate_source_locode", "type": "string", "description": (
            "Derived. Where `coordinate_source` is `other_locode`, the five-character UN/LOCODE whose coordinate "
            "was reused; null otherwise. Those rows are not independent positions: two LOCODEs sit on one point.")},
        {"name": "coordinate_disagreement_km", "type": "int32", "description": (
            f"Derived from the source column `Distance`, undocumented by the mirror; read off "
            f"[the script]({MIRROR_GENSCRIPT}), it is the great-circle distance in kilometres, rounded to a whole "
            f"number, between the coordinate this row publishes and the alternative the mirror compared it "
            f"against (the Nominatim result when the official coordinate was kept, the official coordinate when a "
            f"replacement was used). Present on {f['disagree'][0]:,} rows; median {f['disagree'][1]:.0f} km, 90th "
            f"percentile {f['disagree'][2]:.0f} km, maximum {f['disagree'][3]:,} km. It measures disagreement "
            "between the two sources compared: a large value means they name different places, and does not say "
            "which one is right. Null where there was nothing to compare; see `coordinate_note`.")},
        {"name": "coordinate_note", "type": "string", "description": (
            f"Derived. Where the source column `Distance` holds a sentinel rather than a number, that sentinel "
            f"verbatim, so the reason no comparison exists is not lost: {notes}. Null where "
            f"`coordinate_disagreement_km` has a value.")},
        {"name": "parent_locode", "type": "string", "description": (
            f"Derived. The UN/LOCODE this one sits inside, joined on `locode` from the mirror's "
            f"[parents.csv]({RAW}/parents.csv), which exists because UN/LOCODE itself records no hierarchy: the "
            f"mirror's README gives `DEBHQ` (Bahrenfeld) having parent `DEHAM` (Hamburg) as the case it solves "
            f"([README]({MIRROR_README})). Present on {f['parents']:,} rows. Use it to collapse a city's many "
            f"terminal codes onto one place before counting. `parents.csv` records more than one parent for "
            f"{f['multi_parent']:,} LOCODEs; this column keeps all of them, comma-separated and sorted, rather "
            "than choosing one, so split on `,` before joining it back.")},
        {"name": "country_class", "type": "string", "description": (
            f"Derived. `country` for the twelve countries with the most entries in this release "
            f"({', '.join('`' + c + '`' for c, _ in f['country_pairs'])}), and the literal `other` for the "
            f"remaining {f['class_other']:,} rows. It exists only so one map style can show how uneven "
            "UN/LOCODE's country coverage is; it carries no meaning beyond this release's row counts, and the "
            "twelve can change when UNECE publishes.")},
        {"name": "geometry", "type": "geometry", "description": (
            f"Derived. Point (WKB, OGC:CRS84, longitude then latitude) built with `ST_Point` from the source "
            f"column `CoordinatesDecimal`. Null on {f['no_geom']:,} of {f['n']:,} rows "
            f"({pct(f['no_geom'], f['n'])}), the locations no source could place; those rows are kept, "
            f"per this catalog's rule that no source row is dropped, and they do not reach the tiles. The point is "
            "the location UNECE or the mirror identifies, usually a town or city centre rather than a berth, a "
            "terminal or a port entrance. Do not use it to decide whether a vessel is alongside.")},
        {"name": "bbox", "type": "struct", "description": (
            "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats "
            "the coordinates. Null where the geometry is null. A bbox filter on it lets a reader skip most row "
            "groups of the file.")},
    ]
    return cols


def description(f: dict) -> str:
    return (
        f"UN/LOCODE as points: {f['n']:,} United Nations Code for Trade and Transport Locations entries, "
        f"{f['with_geom']:,} of them ({pct(f['with_geom'], f['n'])}) with a coordinate, covering "
        f"{f['countries']:,} country codes, of which {f['ports']:,} are recorded as maritime ports. This is the "
        f"table that resolves an AIS Message 5 destination field, which very often holds nothing but a bare "
        f"LOCODE such as `NLRTM`, to a place on the map, and the crosswalk between port records that key on the "
        f"code. Built from the coordinates-improved community mirror "
        f"[cristan/improved-un-locodes]({MIRROR}) rather than from [UNECE's own release]({UNECE_PUBS}), because "
        f"the official list places only about 80% of its locations and some of those positions are wrong; the "
        f"price is a mixed licence, stated in full in the [README](README.md), and a `coordinate_source` column "
        f"on every row saying which licence applies to that row's position. UNECE's status and function "
        f"classifiers are decoded into companion `*_desc` columns from UNECE's own code lists. The point is a "
        f"town or city centre, not a berth or a port entrance. See the [agent guide](AGENTS.md) for the "
        f"destination-resolution recipe and its traps."
    )


def readme_body(f: dict, tiles: dict) -> str:
    classes = "\n".join(f"| {k} | {f['class_counts'][k]:,} |" for k in f["class_order"])
    srcs = "\n".join(f"| `{k}` | {v:,} | {pct(v, f['n'])} |" for k, v in f["source_counts"].items())
    bands = "\n".join(f"| {b} | {n:,} |" for b, n in f["disagree_bands"])
    worst = "\n".join(f"| `{lc}` | {nm} | {c} | {km:,} | `{s}` |" for lc, nm, c, km, s in f["worst"])
    ctry = "\n".join(f"| `{c}` | {nm or '(no ISO name)'} | {n:,} |" for c, nm, n in f["by_country"])
    fn = "\n".join(f"| {pos} | `{ch}` | {label} | {f['flags'][col]:,} |"
                   for pos, ch, col, label in FUNCTION_POSITIONS)
    xz = "; ".join(f"`{lc}` {nm}" + (f" ({rm})" if rm else "") for lc, nm, rm in f["xz_sample"])
    rtm = f["rotterdam"]
    return f"""
{description(f)}

## Licence: three licences in one table, and how to tell them apart

This collection is `share-alike` because some of its coordinates are OpenStreetMap data. The mirror states the
mix itself ([README]({MIRROR_README})), and it applies per column and, for the coordinates, per row:

| Part of the table | Licence | Holder |
|---|---|---|
| The code list: `locode`, `name`, `status`, `function`, `subdivision`, `iata`, `remarks`, `date_yymm` | [CC BY 4.0]({CCBY}) | UNECE (see the conflict below) |
| Coordinates where `coordinate_source = 'openstreetmap'` ({f['source_counts'].get('openstreetmap', 0):,} rows) | [ODbL 1.0]({ODBL}) | © [OpenStreetMap contributors]({OSM_COPYRIGHT}), via [Nominatim]({NOMINATIM}) |
| Coordinates where `coordinate_source = 'wikidata'` ({f['source_counts'].get('wikidata', 0):,} rows) | [CC0 1.0]({CC0}) | [Wikidata]({WIKIDATA}) |
| Everything else the mirror adds (`parents.csv`, the alias list) | [CC0 1.0]({CC0}) | the mirror; "No attribution to this repo is needed" |

Because the ODbL coordinates are mixed into the same file, **treat the whole file as ODbL unless the
`openstreetmap` rows are dropped**: a database derived from it must be released under the same terms. Filtering
`coordinate_source <> 'openstreetmap'` leaves {f['n'] - f['source_counts'].get('openstreetmap', 0):,} rows whose
positions carry no share-alike obligation, at the cost of the coverage the mirror exists to provide.

**UNECE's own terms contradict themselves, and the question is open.** The mirror's
[attribution file]({MIRROR_ATTRIB}) says so in UNECE's own words: the [site terms]({UNECE_TERMS}) "allow
personal, non-commercial use without any right to resell or redistribute or to create derivative works", while
"the footer of the same site says 'All UN/CEFACT standards are free to use under CC By 4.0 license'", and "we
could not establish which applies to the code list". This catalog has not resolved it either; the question is on
the maintainer's list in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md). Until
UNECE answers in writing, this collection is built from the mirror and classed `share-alike`, which is the
mirror's own published position rather than a reading of UNECE's terms by this catalog. Anyone needing certainty
about the code list itself should ask UNECE.

Neither UNECE nor the mirror endorses this republication.

## What a row is

One UN/LOCODE entry: a two-letter country code, a three-character location code, a name, and UNECE's classifiers
saying what the place does and how well the entry is verified. `NLRTM` is
{rtm[1]} at {rtm[2]:.4f}, {rtm[3]:.4f}, function `{rtm[4]}`.

UN/LOCODE is a location code used in trade documents. UNECE assigns codes to towns, villages, airports, rail
yards, postal exchange offices, border crossings and offshore installations, as well as to seaports. Of
{f['n']:,} rows, {f['ports']:,} ({pct(f['ports'], f['n'])}) carry the maritime-port function.
What a row is for, one label per row, maritime reading first:

| `function_class` | Rows |
|---|---:|
{classes}

The full eight-position classifier is kept in `function` and decoded in `function_desc`; a location can hold
several functions at once:

| Position | Code | Meaning | Rows |
|---|---|---|---:|
{fn}

UNECE's code list also defines `8` (inland water transport) and `A` (Special Economic Zone); neither occurs in
this release.

## Coverage, and where the coordinates come from

{f['with_geom']:,} of {f['n']:,} rows ({pct(f['with_geom'], f['n'])}) have a coordinate. Raising that share is
the reason the mirror exists; UNECE's own list places roughly 80% of its locations. The remaining {f['no_geom']:,} rows are kept with a
null geometry, because this catalog drops no source row, and they do not reach the tiles. Of the maritime ports,
{f['ports_geom']:,} of {f['ports']:,} are placed.

| `coordinate_source` | Rows | Share |
|---|---:|---:|
{srcs}

`coordinate_disagreement_km` records how far apart the two sources the mirror compared were, for the
{f['disagree'][0]:,} rows where a comparison was possible. It measures disagreement between sources: a big
number means the sources name different places, and it does not indicate that this one is wrong by that much.

| Disagreement (km) | Rows |
|---|---:|
{bands}

The worst disagreements are the rows to distrust first:

| `locode` | Name | Country | km | `coordinate_source` |
|---|---|---|---:|---|
{worst}

Country coverage is very uneven. The twelve largest hold {f['top12_share']:,} of {f['n']:,} rows
({pct(f['top12_share'], f['n'])}):

| `country` | Name | Rows |
|---|---|---:|
{ctry}

## Quirks

- A LOCODE marks a place, usually a town or city centre, rather than a berth. `NLRTM` is one point for the
  whole port of Rotterdam. Use it to resolve a declared destination; join to a port-area or anchorage collection
  in this group to decide whether a vessel is alongside.
- `coordinates_ddmm` holds the coordinate the mirror finally chose, in UNECE's degrees-and-minutes format, rather
  than UNECE's original value. On the {f['ddmm_differs']:,} rows whose coordinate is not `official` it re-encodes
  an OpenStreetMap or Wikidata position. UNECE's own value is in the mirror's [code-list.csv]({RAW}/code-list.csv).
- `status = 'RL'` means the name was checked against a gazetteer, nothing more. It is the commonest value
  ({f['status_counts'].get('RL', 0):,} rows) and does not indicate approval. The `A*` codes are the approved
  forms.
- Functions are often incomplete. The mirror's [notes]({MIRROR_LOCATIONS}) give Port Tampa (`USPOT`) as a place
  with "Port" in its name and only the rail function set, so a missing `1` is weak evidence that somewhere is
  not a port.
- `XZ` is UN/LOCODE's own code for "Installations in International Waters", {f['xz']:,} rows here, mostly named
  offshore oil and gas fields: {xz}. It has no ISO equivalent, so these rows carry no `iso3`, and `remarks` often
  names the country the field lies off.
- Several LOCODEs can share a point. Where `coordinate_source = 'other_locode'`
  ({f['source_counts'].get('other_locode', 0):,} rows) the mirror reused another entry's coordinate outright.
- Entries marked for removal are still included. `change_desc = 'to be removed'` and `status = 'XX'` mark entries
  UNECE intends to drop; the mirror deliberately keeps some deleted codes because they remain in use, so a
  destination string can legitimately hold a dead code.
- UNECE's subdivision codes lag ISO 3166-2, so `subdivision_name` resolves on {f['subdiv'][1]:,} of the
  {f['subdiv'][0]:,} rows that carry a code.

## Fixing the data

Corrections to the code list itself go to UNECE, which maintains UN/LOCODE with UN/CEFACT and publishes twice a
year; the [download and submission page]({UNECE_MANUAL}) is the route in, and a request normally comes through a
national body. Corrections to a coordinate belong either in
[OpenStreetMap]({OSM_COPYRIGHT}), where the mirror will pick them up on its next run, or in the mirror's
[issue tracker]({MIRROR}/issues) when the mirror has chosen the wrong place. Fixes reach this catalog when the
mirror rebuilds. Do not file data corrections against this mirror-of-a-mirror; file problems with the conversion,
the decoding or the documentation on the
[catalog issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [improved-un-locodes README]({MIRROR_README}): what the mirror changes and why, and its licence statement
- [improved-un-locodes ATTRIBUTION.txt]({MIRROR_ATTRIB}): the UNECE licence conflict in UNECE's own words
- [improved-un-locodes datapackage.json]({MIRROR_DATAPKG}): the field descriptions quoted in `table:columns`
- [Determining locations]({MIRROR_LOCATIONS}): the mirror's own account of how unreliable each UN/LOCODE field is
- [UN/LOCODE publications]({UNECE_PUBS}) and [UNECE's UN/LOCODE page]({UNECE_ABOUT})
- [ODbL 1.0]({ODBL}) and [the OpenStreetMap copyright page]({OSM_COPYRIGHT})
- This catalog's
  [ports and anchorages dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md)
  and [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 2
"""


def agents_md(f: dict, tiles: dict) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    mid = f"{PUBLIC_BASE}/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet"
    return f"""# Agent guide: UN/LOCODE

Points, one per UN/LOCODE entry: {f['n']:,} rows, {f['with_geom']:,} with geometry, {f['no_geom']:,} with a null
geometry (locations no source could place; kept, and absent from the tiles). {f['ports']:,} rows carry the
maritime-port function. GeoParquet 2.0, WKB point geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd. {PARQUET.stat().st_size:,} bytes.

Built from the coordinates-improved mirror [cristan/improved-un-locodes]({MIRROR}), which supplies coordinates
UNECE's own release omits. Licence is mixed and `share-alike`: the ODbL coordinates make the file ODbL unless
rows with `coordinate_source = 'openstreetmap'` are dropped. The README has the table.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `locode` | The five-character code, and the join key. Unique ({f['dup_locode']:,} duplicates). This is what an AIS destination field usually holds. |
| `iso3` | ISO 3166-1 alpha-3, for joins to every other collection here. Null on {f['no_iso3']:,} rows (`XZ`). |
| `country` | ISO 3166-1 alpha-2. Joins to `iso2` in [derived/mmsi-mid-flag-states](../../derived/mmsi-mid-flag-states/AGENTS.md). |
| `parent_locode` | Collapse a city's several terminal codes onto one place ({f['parents']:,} rows). |
| `iata` | IATA code where it differs from `location_code` ({f['iata']:,} rows). |

## Quirks a query will hit

- The geometry is a town or city centre, not a berth, terminal or port entrance. It should not be used to decide
  whether a vessel is in port; use it to resolve where a vessel says it is going.
- `geometry`, `longitude` and `latitude` are null on {f['no_geom']:,} rows. Add
  `WHERE geometry IS NOT NULL` to any spatial query, or they silently vanish from a join and quietly stay in a
  count.
- An AIS destination field is free text. A bare `NLRTM` resolves; `NL RTM`, `ROTTERDAM`, `>NLRTM`,
  `RTM VIA SUEZ` and `FOR ORDERS` do not. Normalise before joining, then fall back to `name_wo_diacritics`.
  There is a recipe for both below.
- `coordinates_ddmm` holds the mirror's own re-encoded choice, not UNECE's original coordinate, on the
  {f['ddmm_differs']:,} rows whose coordinate is not `official`.
- `coordinate_disagreement_km` is a disagreement between sources, not an error bar. Null on the rows where
  nothing could be compared; `coordinate_note` says why.
- `function` is positional, not a set of codes: position 1 is the maritime port flag. Use `is_port` and the other
  booleans, or `function_desc`, rather than searching the string, since `'1'` also matches nothing useful
  elsewhere in it.
- `status = 'RL'` ({f['status_counts'].get('RL', 0):,} rows) means the name was checked against a gazetteer; it
  does not mean the entry was approved.
- Latitude and longitude order: the geometry is (lon, lat), and DuckDB spatial's `ST_Distance_Sphere` wants
  (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Resolve AIS declared destinations, the join this collection exists for. Real destination strings are dirty, so
the cleanup `CASE` below matters as much as the join itself.

```sql
WITH ais(mmsi, destination) AS (
  VALUES ('244660000', 'NLRTM'), ('636019825', 'SGSIN'), ('211281610', '>DEHAM'),
         ('538004567', 'us hou'), ('229012345', 'FOR ORDERS')
), cleaned AS (
  SELECT mmsi, destination,
         upper(regexp_replace(destination, '[^A-Za-z0-9]', '', 'g')) AS code
  FROM ais
)
SELECT c.mmsi, c.destination, c.code,
       l.locode, l.name, l.country_name, l.is_port, l.longitude, l.latitude
FROM cleaned c
LEFT JOIN read_parquet('{url}') l ON l.locode = c.code
ORDER BY c.mmsi;
```

`FOR ORDERS` resolves to nothing, which is correct: it is not a destination.

Fall back to a name match when the code does not resolve, which recovers the `ROTTERDAM`-style strings:

```sql
WITH ais(destination) AS (VALUES ('ROTTERDAM'), ('SINGAPORE'), ('NLRTM'), ('ZZZZZ'))
SELECT a.destination,
       coalesce(byc.locode, byn.locode) AS locode,
       coalesce(byc.name, byn.name) AS name,
       CASE WHEN byc.locode IS NOT NULL THEN 'code' WHEN byn.locode IS NOT NULL THEN 'name' END AS matched_on
FROM ais a
LEFT JOIN read_parquet('{url}') byc
       ON byc.locode = upper(a.destination)
LEFT JOIN read_parquet('{url}') byn
       ON upper(byn.name_wo_diacritics) = upper(a.destination) AND byn.is_port
ORDER BY a.destination;
```

The name match is ambiguous by nature: several countries have a Rotterdam-like name, so this returns one of
possibly many and is a last resort, not a rule.

The maritime ports of one country, with their positions, as a destination gazetteer:

```sql
SELECT locode, name, subdivision_name, longitude, latitude, coordinate_source, status_desc
FROM read_parquet('{url}')
WHERE iso3 = 'NLD' AND is_port AND geometry IS NOT NULL
ORDER BY name;
```

Nearest coded location to a vessel position, useful for guessing an unstated destination. DuckDB spatial's
`ST_Distance_Sphere` takes (latitude, longitude), so flip the stored point:

```sql
INSTALL spatial; LOAD spatial;
SELECT locode, name, country_name, is_port,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(51.95, 4.14)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE geometry IS NOT NULL AND is_port
  AND bbox.xmin BETWEEN 3.0 AND 5.5 AND bbox.ymin BETWEEN 51.0 AND 53.0
ORDER BY km
LIMIT 5;
```

The share-alike-free subset, for when ODbL is a problem, and what dropping those rows costs:

```sql
SELECT coordinate_source, count(*) AS rows,
       count(*) FILTER (WHERE is_port) AS ports
FROM read_parquet('{url}')
WHERE coordinate_source <> 'openstreetmap'
GROUP BY 1
ORDER BY rows DESC;
```

The positions to distrust: where the two sources the mirror compared disagree by more than 100 km:

```sql
SELECT locode, name, country_name, coordinate_source, coordinate_disagreement_km
FROM read_parquet('{url}')
WHERE coordinate_disagreement_km > 100
ORDER BY coordinate_disagreement_km DESC
LIMIT 15;
```

Chain the catalog's two lookup tables: a vessel's broadcast flag state against the country of the LOCODE it
declares, which is the shape of a "domestic or international voyage?" query:

```sql
WITH ais(mmsi, destination) AS (
  VALUES ('244660000', 'NLRTM'), ('636019825', 'SGSIN'), ('211281610', 'DEHAM')
)
SELECT a.mmsi, m.iso3 AS flag_iso3, m.country_name AS flag,
       l.locode, l.name AS destination, l.iso3 AS destination_iso3,
       m.iso3 = l.iso3 AS domestic_voyage
FROM ais a
JOIN read_parquet('{mid}') m ON m.mid = substr(a.mmsi, 1, 3)
JOIN read_parquet('{url}') l ON l.locode = a.destination
ORDER BY a.mmsi;
```

## How this file was built

`tools/collections/build_{ID}.py` downloads {len(FILES)} CSVs from `{RAW}/`, joins the code list to the mirror's
function, status, subdivision and parent tables in DuckDB, decodes the eight-position function classifier into
`function_desc` and eight booleans, derives `coordinate_source` and `coordinate_disagreement_km` from the
undocumented `Source` and `Distance` columns (semantics read off
[the mirror's own script]({MIRROR_GENSCRIPT})), resolves ISO 3166-1 alpha-3 with `pycountry`, builds the point
with `ST_Point(lon, lat)` where a coordinate exists and leaves it null where none does, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The builder fails if the join changes
the row count. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; the largest z0 tile is {tiles['z0_bytes']:,} bytes and the largest
tile at any zoom is {tiles['max_tile_bytes']:,} bytes. Point thinning is set to 1 so the low zooms keep the global
distribution rather than tylertoo's default thinning, which drops most of a dense world layer.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the mirror CSVs")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    fetch(args.refresh)
    info = build_parquet()
    f = facts()
    tiles = (build_tiles(f) if not args.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 12, "z0_bytes": 0, "max_tile_bytes": 0})
    write_styles(f)
    write_collection(
        collection_id=ID, title="UN/LOCODE locations", description=description(f),
        keywords=["UN/LOCODE", "ports", "locations", "UNECE", "AIS destination", "trade",
                  "transport", "crosswalk", "reference", "OpenStreetMap"],
        bbox=f["bbox"], temporal=(f"{f['month_range'][0]}-01T00:00:00Z", None),
        row_count=f["n"], columns=columns(f), data_path=PARQUET,
        data_title="UN/LOCODE locations, GeoParquet (points; null geometry where no source places the location)",
        pmtiles_path=PMTILES,
        pmtiles_title="UN/LOCODE locations, PMTiles (layer: un-locode)",
        styles=STYLES,
        extra_fields={"maritime:rows_with_geometry": f["with_geom"],
                      "maritime:maritime_port_rows": f["ports"]},
    )
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done ({info['rows']:,} rows): {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
