#!/usr/bin/env python3
"""Build the `infrastructure/noaa-wrecks-obstructions` collection end to end.

    python tools/collections/build_noaa-wrecks-obstructions.py [--refresh] [--skip-tiles] [--fetch-only]

Downloads the charted wreck and obstruction *points* of every NOAA ENC usage band from
NOAA Office of Coast Survey's ENC Direct to GIS ArcGIS REST service into
sources/noaa-wrecks-obstructions/, decodes the S-57 coded attributes and writes

  staging/publish/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.{parquet,pmtiles}
  catalog/infrastructure/noaa-wrecks-obstructions/{collection.json,README.md,AGENTS.md,styles/*.json}

Why ENC Direct and not AWOIS: the Office of Coast Survey's own
https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html page says "OCS is no
longer updating the data and information contained in the AWOIS application, and has
therefore retired the AWOIS service. Instead, we direct users to our ENC Direct to GIS
application." (read 2026-12-03).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, entry, gpio_sort, log as _log, match,
    publish_dir, source_dir, step, style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "noaa-wrecks-obstructions"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)

REST = "https://encdirect.noaa.gov/arcgis/rest/services/encdirect"
PAGE = 1000
ATTRIBUTION = "NOAA Office of Coast Survey, ENC Direct to GIS (US Government work, public domain)"
S57_PDF = "https://iho.int/uploads/user/pubs/standards/s-57/31Main.pdf"
S57_LINK = f"[IHO S-57 Appendix A, Object Catalogue]({S57_PDF})"
ENC_HELP = "https://nauticalcharts.noaa.gov/learn/encdirect/"
INPORT = "https://www.fisheries.noaa.gov/inport/item/70439"

# Usage band -> (service name, obstruction point layer id, wreck point layer id).
# Layer ids read from each MapServer's own `?f=json` on 2026-12-03; they differ per band.
BANDS = {
    "overview": ("enc_overview", 21, 24),
    "general": ("enc_general", 26, 29),
    "coastal": ("enc_coastal", 30, 33),
    "approach": ("enc_approach", 36, 39),
    "harbour": ("enc_harbour", 33, 36),
    "berthing": ("enc_berthing", 19, 21),
}
# The S-57 "usage band" of an ENC is its intended scale range; band 1 is the smallest scale.
BAND_NUMBER = {"overview": 1, "general": 2, "coastal": 3, "approach": 4, "harbour": 5, "berthing": 6}


def log(msg):
    _log(ID, msg)


# --- S-57 code lists -------------------------------------------------------------
# Read from the machine-readable copy of IHO S-57 Edition 3.1 Appendix A that ships with
# GDAL (share/gdal/s57attributes.csv, s57expectedinput.csv, s57objectclasses.csv). The
# authoritative text is the IHO publication itself; the code numbers are identical.
GDAL_S57 = Path("/Users/cholmes/miniforge3/envs/g/share/gdal")
S57_ATTR_CODES = {"CATWRK": 71, "CATOBS": 42, "WATLEV": 187, "QUASOU": 125, "TECSOU": 156,
                  "EXPSOU": 93, "CONRAD": 82, "CONVIS": 83, "CONDTN": 81, "VERDAT": 185}

# Transcribed from s57expectedinput.csv (IHO S-57 Appendix A) so the builder does not depend
# on a GDAL data directory being present. Verified against that file on 2026-12-03.
S57_LISTS: dict[str, dict[int, str]] = {
    "CATWRK": {1: "non-dangerous wreck", 2: "dangerous wreck", 3: "distributed remains of wreck",
               4: "wreck showing mast/masts", 5: "wreck showing any portion of hull or superstructure"},
    "CATOBS": {1: "snag / stump", 2: "wellhead", 3: "diffuser", 4: "crib", 5: "fish haven",
               6: "foul area", 7: "foul ground", 8: "ice boom", 9: "ground tackle"},
    "WATLEV": {1: "partly submerged at high water", 2: "always dry",
               3: "always under water/submerged", 4: "covers and uncovers", 5: "awash",
               6: "subject to inundation or flooding"},
    "QUASOU": {1: "depth known", 2: "depth unknown", 3: "doubtful sounding",
               4: "unreliable sounding", 5: "no bottom found at value shown",
               6: "least depth known", 7: "least depth unknown, safe clearance at value shown",
               8: "value reported (not surveyed)", 9: "value reported (not confirmed)",
               10: "maintained depth", 11: "not regularly maintained"},
    "TECSOU": {1: "found by echo-sounder", 2: "found by side scan sonar", 3: "found by multi-beam",
               4: "found by diver", 5: "found by lead-line", 6: "swept by wire-drag",
               7: "found by laser", 8: "swept by vertical acoustic system",
               9: "found by electromagnetic sensor", 10: "photogrammetry", 11: "satellite imagery",
               12: "found by levelling", 13: "swept by side-scan sonar", 14: "computer generated"},
    "EXPSOU": {1: "within the range of depth of the surrounding depth area",
               2: "shoaler than range of depth of the surrounding depth area",
               3: "deeper than range of depth of the surrounding depth area"},
    "CONRAD": {1: "radar conspicuous", 2: "not radar conspicuous",
               3: "radar conspicuous (has radar reflector)"},
    "CONVIS": {1: "visual conspicuous", 2: "not visual conspicuous"},
    "CONDTN": {1: "under construction", 2: "ruined", 3: "under reclamation", 4: "wingless",
               5: "planned construction"},
    "VERDAT": {1: "Mean low water springs", 2: "Mean lower low water springs", 3: "Mean sea level",
               4: "Lowest low water", 5: "Mean low water", 6: "Lowest low water springs",
               7: "Approximate mean low water springs", 8: "Indian spring low water",
               9: "Low water springs", 10: "Approximate lowest astronomical tide",
               11: "Nearly lowest low water", 12: "Mean lower low water", 13: "Low water",
               14: "Approximate mean low water", 15: "Approximate mean lower low water",
               16: "Mean high water", 17: "Mean high water springs", 18: "High water",
               19: "Approximate mean sea level", 20: "High water springs",
               21: "Mean higher high water", 22: "Equinoctial spring low water",
               23: "Lowest astronomical tide", 24: "Local datum",
               25: "International Great Lakes Datum 1985", 26: "Mean water level",
               27: "Lower low water large tide", 28: "Higher high water large tide",
               29: "Nearly highest high water", 30: "Highest astronomical tide"},
}
OBJECT_CLASSES = {86: "OBSTRN (Obstruction)", 159: "WRECKS (Wreck)"}


def verify_code_lists() -> str:
    """Cross-check S57_LISTS against GDAL's copy of S-57 Appendix A when it is present."""
    f = GDAL_S57 / "s57expectedinput.csv"
    if not f.exists():
        return f"not checked: {f} absent"
    rows = list(csv.DictReader(f.open(encoding="latin-1")))
    bad = []
    for acronym, code in S57_ATTR_CODES.items():
        got = {int(r["ID"]): r["Meaning"] for r in rows if r["Code"] == str(code)}
        mine = S57_LISTS[acronym]
        if set(got) != set(mine):
            bad.append(f"{acronym}: ids {sorted(set(got) ^ set(mine))}")
    return "S-57 code ids match GDAL's Appendix A copy" if not bad else "MISMATCH " + "; ".join(bad)


# --- Download ------------------------------------------------------------------------
def layer_ids(service: str, layer: int) -> tuple[str, int]:
    """(object-id field name, feature count) for one layer.

    The object-id field is NOT called `OBJECTID` in every band: the approach and overview
    services call it `APPROACH.OBSTRN_POINT.FID` and the like, and passing the wrong name to
    `orderByFields` makes the service answer HTTP 200 with
    `{"error":{"code":400,"message":"Invalid or missing input parameters."}}`. Ordering is not
    optional either: ArcGIS leaves `resultOffset` paging undefined without it, so pages could
    overlap or skip. Hence one `returnIdsOnly` call per layer, which gives both facts at once.
    """
    url = (f"{REST}/{service}/MapServer/{layer}/query?where=1%3D1&returnIdsOnly=true&f=json")
    p = download(url, TMP / f"ids_{service}_{layer}.json", force=True)
    d = json.loads(p.read_text())
    return d["objectIdFieldName"], len(d.get("objectIds") or [])


def _check_page(path: Path) -> Path:
    """A page that is an ArcGIS error document is deleted and the build stops."""
    head = path.read_bytes()[:400]
    if b'"error"' in head and b'"features"' not in head:
        path.unlink()
        raise SystemExit(f"{ID}: {path.name} came back as an ArcGIS error document "
                         f"(deleted so a re-run refetches it): {head[:200]!r}")
    return path


def fetch_layer(band: str, kind: str, service: str, layer: int, *, force: bool) -> list[Path]:
    oid, n = layer_ids(service, layer)
    files = []
    for i, off in enumerate(range(0, n, PAGE)):
        q = urllib.parse.urlencode({
            "where": "1=1", "outFields": "*", "f": "geojson", "outSR": "4326",
            "orderByFields": oid, "resultOffset": off, "resultRecordCount": PAGE})
        files.append(_check_page(download(
            f"{REST}/{service}/MapServer/{layer}/query?{q}",
            source_dir(ID) / f"{band}_{kind}_{i:03d}.geojson", force=force)))
    log(f"{band} {kind}: {n:,} features in {len(files)} page(s), object id field {oid}")
    return files


def fetch_all(*, force: bool) -> dict[tuple[str, str], list[Path]]:
    out = {}
    for band, (service, obstr, wreck) in BANDS.items():
        out[(band, "obstruction")] = fetch_layer(band, "obstruction", service, obstr, force=force)
        out[(band, "wreck")] = fetch_layer(band, "wreck", service, wreck, force=force)
    return out


def oid_column(path: Path) -> str:
    """The object-id column name in one downloaded page, from its own schema."""
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    cols = [r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM st_read('{path.as_posix()}')").fetchall()]
    for c in cols:
        if c == "OBJECTID" or c.upper().endswith(".FID") or c.upper() == "FID":
            return c
    raise SystemExit(f"{ID}: no object-id column in {path.name}; columns are {cols}")


# --- Columns ---------------------------------------------------------------------------
DICT = (f"Source attribute `%s` of the ENC [{{a}}]({ENC_HELP}) object; see "
        f"{S57_LINK} for its definition.")


def attr(src: str, text: str) -> str:
    return (f"Source column `{src}`, the S-57 attribute of the same name on the charted object. "
            f"{text} Attribute definition: {S57_LINK} (chapter 2); NOAA's own guide to the service "
            f"is [ENC Direct to GIS]({ENC_HELP}).")


def decoded(src: str, text: str) -> str:
    vals = ", ".join(f"{k} = {v}" for k, v in S57_LISTS[src].items())
    return (f"Derived. Plain-language meaning of `{src.lower()}`, decoded from the S-57 code list "
            f"{vals} ({S57_LINK}). {text}")


COLUMNS = [
    ("enc_feature_id", "string",
     "Derived. Stable key for a row: `<usage_band>-<feature_type>-<objectid>`, for example "
     "`harbour-wreck-76666`. The service's own `OBJECTID` is unique only within one layer of one "
     "usage band, so it cannot be the key on its own. Use this column to join, and read the note "
     "on duplicates between usage bands in the [agent guide](AGENTS.md)."),
    ("feature_type", "string",
     "Derived. `wreck` when the row came from the band's `Wreck_point` layer, `obstruction` when it "
     "came from `Obstruction_point`. The two layers carry different attributes, so this says which "
     "of `cat_wreck` and `cat_obstruction` can be populated."),
    ("usage_band", "string",
     "Derived. The S-57 usage band of the ENC the feature is charted on, from the ENC Direct "
     "service it was read from: `overview`, `general`, `coastal`, `approach`, `harbour` or "
     "`berthing`. A band is a scale range, not an area: the same physical wreck can be charted in "
     "several bands and then appears once per band here."),
    ("usage_band_number", "int32",
     "Derived. The usage band as the number S-57 gives it: 1 overview, 2 general, 3 coastal, "
     "4 approach, 5 harbour, 6 berthing. Larger means a larger-scale (more detailed) chart."),
    ("objectid", "int64",
     "Source column `OBJECTID`, the ArcGIS object id in the layer the row was read from. Unique "
     "within a usage band and feature type only; see `enc_feature_id`."),
    ("objl", "int32",
     "Source column `OBJL`, the numeric S-57 object class of the charted feature: 159 for WRECKS, "
     f"86 for OBSTRN. Code list: {S57_LINK} (chapter 1)."),
    ("objl_desc", "string",
     "Derived. `objl` decoded to the S-57 object class acronym and name: "
     + "; ".join(f"{k} = {v}" for k, v in OBJECT_CLASSES.items()) + "."),
    ("object_name", "string",
     attr("OBJNAM", "The individual name of the feature, for example a ship's name, where the "
                    "chart carries one. Mostly empty: see the fill rates in the README.")),
    ("cat_wreck", "string",
     attr("CATWRK", "Category of wreck, as the service renders it in words. The service truncates "
                    "the field at 30 characters, so values arrive clipped; `cat_wreck_desc` carries "
                    "the full S-57 wording. Null on obstruction rows.")),
    ("cat_wreck_desc", "string",
     "Derived. The full S-57 CATWRK wording matching the clipped `cat_wreck` string, from the code "
     "list 1 = non-dangerous wreck, 2 = dangerous wreck, 3 = distributed remains of wreck, "
     "4 = wreck showing mast/masts, 5 = wreck showing any portion of hull or superstructure "
     f"({S57_LINK}). Matched by prefix; a value the list does not cover is passed through unchanged."),
    ("cat_obstruction", "string",
     attr("CATOBS", "Category of obstruction, as the service renders it in words (clipped at 25 "
                    "characters). Null on wreck rows.")),
    ("cat_obstruction_desc", "string",
     "Derived. The full S-57 CATOBS wording matching the clipped `cat_obstruction` string, from the "
     "code list 1 = snag / stump, 2 = wellhead, 3 = diffuser, 4 = crib, 5 = fish haven, "
     "6 = foul area, 7 = foul ground, 8 = ice boom, 9 = ground tackle "
     f"({S57_LINK}). Matched by prefix; unmatched values are passed through unchanged."),
    ("water_level", "int32",
     attr("WATLEV", "Water level effect: the relationship of the feature to the water surface. "
                    "Integer S-57 code; decoded in `water_level_desc`.")),
    ("water_level_desc", "string",
     decoded("WATLEV", "This is the single most useful hazard field: `always under water/submerged` "
                       "is a hazard only to a deep-draft hull, `awash` and `partly submerged at "
                       "high water` are hazards to any hull.")),
    ("value_of_sounding_m", "double",
     attr("VALSOU", "Value of sounding: the charted depth over the feature, in metres, reduced to "
                    "the vertical datum in `vertical_datum`. Null where the chart gives no depth.")),
    ("quality_of_sounding", "string",
     attr("QUASOU", "Quality of sounding measurement, as a comma-separated list of S-57 codes (the "
                    "attribute is a list type, so a feature can carry several). Decoded in "
                    "`quality_of_sounding_desc`.")),
    ("quality_of_sounding_desc", "string",
     decoded("QUASOU", "Several codes are joined with '; '. Read this before trusting "
                       "`value_of_sounding_m`: `depth unknown` and `doubtful sounding` are common.")),
    ("technique_of_sounding", "string",
     attr("TECSOU", "Technique of sounding measurement, as a comma-separated list of S-57 codes. "
                    "Decoded in `technique_of_sounding_desc`.")),
    ("technique_of_sounding_desc", "string",
     decoded("TECSOU", "How the depth over the feature was found or swept. Several codes are "
                       "joined with '; '.")),
    ("exposition_of_sounding", "int32",
     attr("EXPSOU", "Exposition of sounding: whether the sounding is within, shoaler than or "
                    "deeper than the surrounding depth area. Decoded in "
                    "`exposition_of_sounding_desc`.")),
    ("exposition_of_sounding_desc", "string", decoded("EXPSOU", "")),
    ("sounding_accuracy_m", "double",
     attr("SOUACC", "Sounding accuracy: the best estimate of the accuracy of the depth in "
                    "`value_of_sounding_m`, in metres.")),
    ("vertical_accuracy_m", "double",
     attr("VERACC", "Vertical accuracy: the best estimate of the accuracy of a vertical "
                    "measurement, in metres.")),
    ("vertical_datum", "int32",
     attr("VERDAT", "Vertical datum the sounding is reduced to, as an S-57 code. Decoded in "
                    "`vertical_datum_desc`.")),
    ("vertical_datum_desc", "string",
     "Derived. `vertical_datum` decoded from the 30-value S-57 VERDAT code list "
     f"({S57_LINK}); for US charts the common values are 12 = Mean lower low water and "
     "25 = International Great Lakes Datum 1985."),
    ("vertical_length_m", "double",
     attr("VERLEN", "Vertical length: the length of the vertical extent of the feature, in metres.")),
    ("height_m", "double",
     attr("HEIGHT", "Height above the vertical datum, in metres, for a part of the feature that "
                    "stands above water.")),
    ("radar_conspicuous", "int32",
     attr("CONRAD", "Whether the feature returns a usable radar echo. Decoded in "
                    "`radar_conspicuous_desc`.")),
    ("radar_conspicuous_desc", "string", decoded("CONRAD", "")),
    ("visually_conspicuous", "int32",
     attr("CONVIS", "Whether the feature is visually conspicuous. Decoded in "
                    "`visually_conspicuous_desc`.")),
    ("visually_conspicuous_desc", "string", decoded("CONVIS", "")),
    ("condition", "int32",
     attr("CONDTN", "Condition of the feature (obstruction layers only). Decoded in "
                    "`condition_desc`.")),
    ("condition_desc", "string", decoded("CONDTN", "")),
    ("nature_of_surface", "string",
     attr("NATSUR", "Nature of surface: the predominant material of the sea bed at the feature "
                    "(obstruction layers only), as the service renders it. Left as published: it is "
                    "a list attribute whose values arrive already in words.")),
    ("nature_qualifying_terms", "string",
     attr("NATQUA", "Nature of surface qualifying terms, for example 'fine' or 'broken' "
                    "(obstruction layers only).")),
    ("nature_of_construction", "string",
     attr("NATCON", "Nature of construction: the material a man-made obstruction is built of "
                    "(obstruction layers only).")),
    ("product", "string",
     attr("PRODCT", "Product: what a feature such as a wellhead or diffuser carries (obstruction "
                    "layers only).")),
    ("information", "string",
     attr("INFORM", "Free text the cartographer attached to the feature. Often the wreck's name, a "
                    "survey reference or a warning.")),
    ("source_date", "string",
     attr("SORDAT", "Source date: the production date of the source the feature was charted from, "
                    "as the 8- or 6-digit S-57 date string the service returns (`YYYYMMDD` or "
                    "`YYYYMM`), not a parsed date. Use `source_year` to filter by age.")),
    ("source_year", "int32",
     "Derived. The first four digits of `source_date` as an integer, or null when `source_date` is "
     "empty or does not start with a plausible year. This is the age of the *charted information*, "
     "not of the wreck."),
    ("source_indication", "string",
     attr("SORIND", "Source indication: the S-57 citation of the source document, in the form "
                    "`country,authority,source type,source id`, for example "
                    "`US,US,graph,Chart 16446` (from a chart) or `US,US,reprt,L-1218/15` (from a "
                    "report).")),
    ("source_kind", "string",
     "Derived. The third comma-separated field of `source_indication`, which S-57 calls the source "
     "type: `graph` (a graphical source such as a chart), `reprt` (a report), `survy` (a survey), "
     "and so on. Null when `source_indication` is empty or has fewer than three fields."),
    ("scale_minimum", "int64",
     attr("SCAMIN", "Scale minimum: the smallest scale (largest denominator) at which the feature "
                    "should be drawn. Null means 'always draw'.")),
    ("enc_cell", "string",
     attr("DSNM", "Data set name: the ENC cell the feature is charted on, for example "
                  "`US5A1KFV.000`. The third character is the usage band digit, so it agrees with "
                  "`usage_band_number`.")),
]

SELECT = {
    "enc_feature_id": "usage_band || '-' || feature_type || '-' || CAST(\"OBJECTID\" AS VARCHAR)",
    "objectid": '"OBJECTID"',
    "objl": 'CAST("OBJL" AS INTEGER)',
    "objl_desc": "objl_desc",
    "object_name": 'nullif(trim("OBJNAM"), \'\')',
    "cat_wreck": 'nullif(trim("CATWRK"), \'\')',
    "cat_obstruction": 'nullif(trim("CATOBS"), \'\')',
    "water_level": 'CAST("WATLEV" AS INTEGER)',
    "value_of_sounding_m": '"VALSOU"',
    "quality_of_sounding": 'nullif(trim("QUASOU"), \'\')',
    "technique_of_sounding": 'nullif(trim("TECSOU"), \'\')',
    "exposition_of_sounding": 'CAST("EXPSOU" AS INTEGER)',
    "sounding_accuracy_m": '"SOUACC"',
    "vertical_accuracy_m": '"VERACC"',
    "vertical_datum": 'CAST("VERDAT" AS INTEGER)',
    "vertical_length_m": '"VERLEN"',
    "height_m": '"HEIGHT"',
    "radar_conspicuous": 'CAST("CONRAD" AS INTEGER)',
    "visually_conspicuous": 'CAST("CONVIS" AS INTEGER)',
    "condition": 'CAST("CONDTN" AS INTEGER)',
    "nature_of_surface": 'nullif(trim("NATSUR"), \'\')',
    "nature_qualifying_terms": 'nullif(trim("NATQUA"), \'\')',
    "nature_of_construction": 'nullif(trim("NATCON"), \'\')',
    "product": 'nullif(trim("PRODCT"), \'\')',
    "information": 'nullif(trim("INFORM"), \'\')',
    "source_date": 'nullif(trim("SORDAT"), \'\')',
    "source_year": ("CASE WHEN regexp_matches(trim(\"SORDAT\"), '^(18|19|20)[0-9]{2}') "
                    "THEN CAST(substr(trim(\"SORDAT\"), 1, 4) AS INTEGER) END"),
    "source_indication": 'nullif(trim("SORIND"), \'\')',
    "source_kind": ("CASE WHEN length(\"SORIND\") - length(replace(\"SORIND\", ',', '')) >= 2 "
                    "THEN nullif(trim(str_split(\"SORIND\", ',')[3]), '') END"),
    "scale_minimum": 'CAST("SCAMIN" AS BIGINT)',
    "enc_cell": 'nullif(trim("DSNM"), \'\')',
}


def build_parquet(files: dict) -> None:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")

    def decode_case(col: str, acronym: str) -> str:
        """SQL that turns a comma-separated list of S-57 codes into '; '-joined meanings."""
        whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in S57_LISTS[acronym].items())
        return (f"CASE WHEN {col} IS NULL THEN NULL ELSE list_aggregate(list_transform("
                f"str_split({col}, ','), x -> CASE trim(x) {whens} ELSE trim(x) END), "
                f"'string_agg', '; ') END")

    def prefix_case(col: str, acronym: str) -> str:
        whens = " ".join(f"WHEN starts_with('{v}', {col}) THEN '{v}'" for v in S57_LISTS[acronym].values())
        return f"CASE WHEN {col} IS NULL THEN NULL CASE_SPLIT {whens} ELSE {col} END".replace("CASE_SPLIT ", "")

    def int_case(col: str, acronym: str) -> str:
        whens = " ".join(f"WHEN {k} THEN '{v}'" for k, v in S57_LISTS[acronym].items())
        return f"CASE CAST({col} AS INTEGER) {whens} ELSE NULL END"

    # One SELECT per downloaded page, unioned by name. The object-id column is renamed to a
    # single spelling first, because the service names it differently per usage band.
    selects = []
    for (band, kind), paths in sorted(files.items()):
        if not paths:
            continue
        oid = oid_column(paths[0])
        for p in paths:
            selects.append(
                f"SELECT '{band}' AS usage_band, {BAND_NUMBER[band]} AS usage_band_number, "
                f"'{kind}' AS feature_type, \"{oid}\" AS \"OBJECTID\", "
                f"* EXCLUDE (\"{oid}\") FROM st_read('{p.as_posix()}')")
    union = "\nUNION ALL BY NAME\n".join(selects)
    con.execute(f"CREATE TABLE raw AS SELECT * FROM ({union})")
    n = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    log(f"read {n:,} features from {sum(len(v) for v in files.values())} pages")

    objl_desc = "CASE CAST(\"OBJL\" AS INTEGER) " + " ".join(
        f"WHEN {k} THEN '{v}'" for k, v in OBJECT_CLASSES.items()) + " ELSE NULL END"
    exprs = dict(SELECT)
    exprs["objl_desc"] = objl_desc
    exprs["cat_wreck_desc"] = prefix_case("nullif(trim(\"CATWRK\"), '')", "CATWRK")
    exprs["cat_obstruction_desc"] = prefix_case("nullif(trim(\"CATOBS\"), '')", "CATOBS")
    for src, dst in (("WATLEV", "water_level_desc"), ("EXPSOU", "exposition_of_sounding_desc"),
                     ("CONRAD", "radar_conspicuous_desc"), ("CONVIS", "visually_conspicuous_desc"),
                     ("CONDTN", "condition_desc"), ("VERDAT", "vertical_datum_desc")):
        exprs[dst] = int_case(f'"{src}"', src)
    for src, dst in (("QUASOU", "quality_of_sounding_desc"),
                     ("TECSOU", "technique_of_sounding_desc")):
        exprs[dst] = decode_case(f"nullif(trim(\"{src}\"), '')", src)

    sel = ", ".join(f'{exprs.get(c, c)} AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""COPY (
        SELECT {sel},
               ST_AsWKB(ST_MakeValid(ST_FlipCoordinates(ST_FlipCoordinates(geom)))) AS geometry
        FROM raw)
        TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)""")
    # Default row-group size. 8,192 would give nine row groups and let gpio judge spatial order
    # (it wants at least eight), but it also trips gpio's own 10,000-200,000 rows-per-group
    # recommendation. A clean spec check wins over a judged order on a 72k-row file.
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    documented = [c for c, _, _ in COLUMNS]
    cols = [r[0] for r in duckdb.connect().execute(f"DESCRIBE SELECT * FROM '{PARQUET}'").fetchall()]
    want = set(documented) | {"geometry", "bbox"}
    if set(cols) != want:
        raise SystemExit(f"column mismatch: undocumented {set(cols) - want}, missing {want - set(cols)}")


TILE_PROPS = ["enc_feature_id", "feature_type", "usage_band", "usage_band_number", "objl_desc",
              "object_name", "cat_wreck_desc", "cat_obstruction_desc", "water_level_desc",
              "value_of_sounding_m", "quality_of_sounding_desc", "source_year", "source_kind"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="NOAA charted wrecks and obstructions",
                 description="Charted wreck and obstruction points from NOAA ENC Direct to GIS, "
                             "all six S-57 usage bands",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:14",
                 extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


# --- Styles: rust / burnt-orange family (the `infrastructure` group) -------------------
RUST = {"deep": "#6e2a0f", "anchor": "#b2491f", "mid": "#d2722f", "light": "#e8a373",
        "pale": "#f6d5bd"}
TYPE_COLORS = [("wreck", "#9e2b0e"), ("obstruction", "#e0912f")]
BAND_COLORS = [("overview", "#f6d5bd"), ("general", "#e8a373"), ("coastal", "#d2722f"),
               ("approach", "#b2491f"), ("harbour", "#8a3614"), ("berthing", "#5a220c")]
STYLES: list[dict] = []


def write_styles(f) -> None:
    sid = ID

    def circles(colour, *, layer_id, flt=None, radius=None):
        lyr = {"id": layer_id, "type": "circle", "source": sid, "source-layer": sid,
               "paint": {"circle-color": colour,
                         "circle-radius": radius or ["interpolate", ["linear"], ["zoom"],
                                                     0, 1.4, 4, 2.0, 8, 3.0, 12, 4.5, 14, 6.0],
                         "circle-opacity": 0.85}}
        if flt:
            lyr["filter"] = flt
        return [lyr]

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s = {}
    s["feature-type.json"] = doc(
        "NOAA charted wrecks and obstructions by feature type",
        circles(match("feature_type", TYPE_COLORS), layer_id="feature-type"))
    s["water-level.json"] = doc(
        "NOAA charted wrecks and obstructions by water level effect",
        circles(match("water_level_desc", f["watlev_colors"]), layer_id="water-level"))
    s["usage-band.json"] = doc(
        "NOAA charted wrecks and obstructions by ENC usage band",
        circles(match("usage_band", BAND_COLORS), layer_id="usage-band"))
    s["sounding-depth.json"] = doc(
        "NOAA charted wrecks and obstructions by charted depth",
        circles(step("value_of_sounding_m", RUST["deep"], DEPTH_BANDS), layer_id="depth",
                flt=["has", "value_of_sounding_m"])
        + circles("#9aa0a6", layer_id="no-depth", flt=["!", ["has", "value_of_sounding_m"]]))
    s["source-age.json"] = doc(
        "NOAA charted wrecks and obstructions by age of the charted source",
        circles(step("source_year", RUST["deep"], AGE_BANDS), layer_id="source-age",
                flt=["has", "source_year"])
        + circles("#9aa0a6", layer_id="no-year", flt=["!", ["has", "source_year"]]))
    s["monochrome.json"] = doc(
        "NOAA charted wrecks and obstructions, single colour",
        circles(RUST["anchor"], layer_id="all",
                radius=["interpolate", ["linear"], ["zoom"], 0, 1.0, 6, 1.8, 12, 3.0, 14, 4.0]))
    write_style_files(CDIR, s)


DEPTH_BANDS = [(0, "#8a3614"), (5, "#b2491f"), (10, "#d2722f"), (20, "#e8a373"), (50, "#f6d5bd")]
AGE_BANDS = [(1900, "#f6d5bd"), (1950, "#e8a373"), (1980, "#d2722f"), (2000, "#b2491f"),
             (2015, "#6e2a0f")]


# --- Facts -----------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = {}
    f["n"] = q(f"SELECT count(*) FROM '{p}'")[0][0]
    f["geom"] = q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["by_type"] = dict(q(f"SELECT feature_type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_band"] = q(f"""SELECT usage_band, usage_band_number,
                                count(*) FILTER (WHERE feature_type='wreck'),
                                count(*) FILTER (WHERE feature_type='obstruction'), count(*)
                         FROM '{p}' GROUP BY 1, 2 ORDER BY 2""")
    f["watlev"] = q(f"""SELECT coalesce(water_level_desc, '(null)'), count(*) FROM '{p}'
                        GROUP BY 1 ORDER BY 2 DESC""")
    f["catwrk"] = q(f"""SELECT coalesce(cat_wreck_desc, '(null)'), count(*) FROM '{p}'
                        WHERE feature_type='wreck' GROUP BY 1 ORDER BY 2 DESC""")
    f["catobs"] = q(f"""SELECT coalesce(cat_obstruction_desc, '(null)'), count(*) FROM '{p}'
                        WHERE feature_type='obstruction' GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
    f["quasou"] = q(f"""SELECT coalesce(quality_of_sounding_desc, '(null)'), count(*) FROM '{p}'
                        GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    f["tecsou"] = q(f"""SELECT coalesce(technique_of_sounding_desc, '(null)'), count(*) FROM '{p}'
                        GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    f["source_kind"] = q(f"""SELECT coalesce(source_kind, '(null)'), count(*) FROM '{p}'
                             GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    f["depth"] = q(f"""SELECT count(value_of_sounding_m), round(min(value_of_sounding_m), 1),
                              round(median(value_of_sounding_m), 1),
                              round(max(value_of_sounding_m), 1) FROM '{p}'""")[0]
    f["years"] = q(f"SELECT min(source_year), max(source_year), count(source_year) FROM '{p}'")[0]
    f["named"] = q(f"SELECT count(object_name), count(information) FROM '{p}'")[0]
    f["bbox"] = list(q(f"""SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax)
                           FROM '{p}'""")[0])
    f["dupe_pos"] = q(f"""SELECT count(*) FROM (
        SELECT round(ST_X(geometry), 5) x, round(ST_Y(geometry), 5) y, feature_type
        FROM '{p}' GROUP BY 1, 2, 3 HAVING count(DISTINCT usage_band) > 1)""")[0][0]
    f["positions"] = q(f"""SELECT count(*) FROM (SELECT DISTINCT round(ST_X(geometry), 5),
                           round(ST_Y(geometry), 5), feature_type FROM '{p}')""")[0][0]
    f["watlev_colors"] = _watlev_colors([r[0] for r in f["watlev"] if r[0] != "(null)"])
    f["far"] = q(f"""SELECT count(*) FILTER (WHERE bbox.ymin < 15),
                            count(*) FILTER (WHERE bbox.xmin > 0) FROM '{p}'""")[0]
    f["deep_us"] = q(f"""SELECT count(*) FROM '{p}'
                         WHERE bbox.xmin BETWEEN -180 AND -50 OR bbox.xmin > 100""")[0][0]
    f["code_check"] = verify_code_lists()
    return f


WATLEV_PALETTE = {
    "always under water/submerged": "#6e2a0f",
    "covers and uncovers": "#b2491f",
    "awash": "#e0561f",
    "partly submerged at high water": "#e8a373",
    "always dry": "#f6d5bd",
    "subject to inundation or flooding": "#8a6a55",
}


def _watlev_colors(present: list[str]) -> list[tuple[str, str]]:
    """Only the WATLEV meanings that actually occur, in the palette's order."""
    return [(k, v) for k, v in WATLEV_PALETTE.items() if k in present]


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def table(rows, head):
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join("---:" if i else "---" for i in range(len(head))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(f"{c:,}" if isinstance(c, int) else str(c) for c in r) + " |")
    return "\n".join(out)


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} charted wreck and obstruction points in United States waters, read from "
        f"[NOAA Office of Coast Survey](https://nauticalcharts.noaa.gov/)'s "
        f"[ENC Direct to GIS]({ENC_HELP}) service: "
        f"{f['by_type'].get('wreck', 0):,} wrecks and {f['by_type'].get('obstruction', 0):,} "
        f"obstructions, taken from all six S-57 usage bands (overview to berthing) of the NOAA "
        f"Electronic Navigational Chart suite. Every S-57 attribute the service exposes is kept, "
        f"and the coded ones (category of wreck, water level effect, quality and technique of "
        f"sounding, vertical datum) are decoded into companion `*_desc` columns from "
        f"{S57_LINK}. A vessel track that slows, stops or diverts near a charted wreck is often "
        f"doing so because of it, which is why this collection exists as a hazard flag. "
        f"Not for navigation; use the official ENC. A usage band is a scale range, not an "
        f"area, so one physical wreck charted at several scales appears once per band: "
        f"[see the agent guide](AGENTS.md) for the dedupe recipe. "
        f"[{t['source_name']}]({t['source_page']}) · "
        f"[InPort metadata record]({INPORT}) · "
        f"[license and disclaimer]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    t = entry(ID)
    return f"""
{description(f)}

## What a row is

One row per charted wreck or obstruction point in one ENC usage band. The row carries the
S-57 attributes of the charted object: its category, its relationship to the water surface
(`water_level_desc`), the charted depth over it (`value_of_sounding_m`), how that depth was found
(`technique_of_sounding_desc`) and how much it can be trusted (`quality_of_sounding_desc`), and
the chart or report it came from (`source_indication`, `source_date`).

{f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the tiles.
{f['by_type'].get('wreck', 0):,} wrecks, {f['by_type'].get('obstruction', 0):,} obstructions.

## Coverage, and the usage-band duplication

ENC Direct serves one layer set per S-57 usage band. A band is a scale range, not a region,
so a wreck that matters at approach scale and at harbour scale is charted in both and therefore
appears twice here. This collection keeps every row, because dropping one loses the band-specific
attributes; the counts are:

{table(f['by_band'], ('Usage band', 'S-57 band', 'Wrecks', 'Obstructions', 'Rows'))}

Rounded to five decimal places of longitude and latitude, the {f['n']:,} rows sit on
{f['positions']:,} distinct positions, and {f['dupe_pos']:,} of those positions carry rows from
more than one band. The [agent guide](AGENTS.md) has a tested one-row-per-position query.

Coverage is everything NOAA charts, which is wider than "US waters". The bounding box is
{f['bbox'][0]:.3f}, {f['bbox'][1]:.3f} to {f['bbox'][2]:.3f}, {f['bbox'][3]:.3f}, and both
extremes are real data rather than bad coordinates:

- {f['far'][0]:,} rows are south of 15°N, almost all of them American Samoa (ENC cells
  `US4AS1LH`, `US5SP30M`).
- {f['far'][1]:,} rows are east of the prime meridian, in Guam, the Northern Marianas and the
  freely associated states.
- The southernmost row, at {f['bbox'][1]:.2f}°, is the wreck of the *Bahia Paraiso* off Anvers
  Island, Antarctica, charted on `US5AN01M`. NOAA charts the Antarctic Peninsula, so this is a
  genuine row.

The extent is wider than the contiguous US: a naive US bounding-box clip drops the territories.

## Position and depth quality

NOAA's own [InPort record]({INPORT}) says: "The exact position of many wrecks is difficult to
determine because of changes in the environment, varied survey methods, and human error."

- The S-57 attribute that would carry positional quality, `QUAPOS`, is not exposed by the
  ENC Direct feature layers used here, so this collection has no position-quality column. What it
  does carry is the quality of the *depth*: `quality_of_sounding_desc`, `technique_of_sounding_desc`,
  `sounding_accuracy_m` and `vertical_accuracy_m`.
- `value_of_sounding_m` is present on {f['depth'][0]:,} of {f['n']:,} rows
  ({pct(f['depth'][0], f['n'])}), from {f['depth'][1]} m to {f['depth'][3]} m
  (median {f['depth'][2]} m).
- `source_year` (the first four digits of `SORDAT`) is present on {f['years'][2]:,} rows and runs
  from {f['years'][0]} to {f['years'][1]}. That is the age of the charted *information*, not of
  the wreck.
- Most rows are unnamed: `object_name` is set on {f['named'][0]:,} rows and the free-text
  `information` field on {f['named'][1]:,}.

Quality of sounding, most common first:

{table(f['quasou'], ('`quality_of_sounding_desc`', 'Rows'))}

Technique of sounding, most common first:

{table(f['tecsou'], ('`technique_of_sounding_desc`', 'Rows'))}

Source type (`source_kind`, the third field of the S-57 `SORIND` citation):

{table(f['source_kind'], ('`source_kind`', 'Rows'))}

## What is in the data

Water level effect, which is the practical hazard reading:

{table(f['watlev'], ('`water_level_desc`', 'Rows'))}

Category of wreck (wreck rows only):

{table(f['catwrk'], ('`cat_wreck_desc`', 'Rows'))}

Category of obstruction (obstruction rows only, top values):

{table(f['catobs'], ('`cat_obstruction_desc`', 'Rows'))}

## Quirks

- The service truncates the text it renders for the list-valued string attributes: `CATWRK` is
  clipped at 30 characters and `CATOBS` at 25, so `cat_wreck` arrives as
  `wreck showing any portion of h`. The `*_desc` columns carry the full S-57 wording.
- `QUASOU` and `TECSOU` arrive as comma-separated numeric codes, not words, unlike `CATWRK`.
  They are decoded into `; `-joined meanings.
- This collection holds the point layers only. Each band also has `Wreck_area`,
  `Obstruction_area` and `Obstruction_line` layers, which are not included; see the agent guide.
- Not for navigation. The ENC itself is the only legal chart.

## Where to fix the data

Report a charted wreck or obstruction that is wrong to NOAA Office of Coast Survey, not to this
mirror: use the [Coast Survey inquiry and discrepancy report form](https://www.nauticalcharts.noaa.gov/customer-service/assist/)
or [ocs.feedback@noaa.gov](mailto:ocs.feedback@noaa.gov). Corrections reach this collection when
the builder is re-run.

## Further reading

- [ENC Direct to GIS]({ENC_HELP}), the service this collection reads
- [Wrecks and obstructions]({t['source_page']}) on the Office of Coast Survey site, which retires
  AWOIS and points at ENC Direct
- [InPort metadata record 70439]({INPORT}) for NOAA's own abstract and use constraints
- {S57_LINK}, the attribute and object-class definitions
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/other-candidates.md),
  section "NOAA Wrecks and Obstructions"
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: NOAA charted wrecks and obstructions (ENC Direct)

Points, one per charted wreck or obstruction per ENC usage band ({f['n']:,} rows,
{f['geom']:,} with geometry, all tiled). GeoParquet 2.0, WKB point in OGC:CRS84, a `bbox`
covering column, Hilbert-sorted, zstd. US Government work, public domain; not for navigation.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `enc_feature_id` | `<usage_band>-<feature_type>-<objectid>`. Unique in this file; the only safe key. |
| `objectid` | The service's `OBJECTID`. Unique only within one band and feature type. |
| `enc_cell` | The ENC cell (`DSNM`), e.g. `US5A1KFV.000`. Join to other ENC-derived data. |

There is no producer-wide stable wreck id: ENC objects are chart features, not database records.
Do not treat `objectid` as persistent across releases.

## Quirks a query will hit

- One physical wreck can be several rows. Usage bands are scale ranges, so the same feature is
  charted in more than one band. {f['positions']:,} distinct rounded positions carry the
  {f['n']:,} rows; {f['dupe_pos']:,} of them appear in more than one band. Deduplicate before
  counting wrecks (recipe below).
- `cat_wreck` and `cat_obstruction` arrive truncated by the service (30 and 25 characters).
  Use `cat_wreck_desc` / `cat_obstruction_desc`.
- `quality_of_sounding` and `technique_of_sounding` are comma-separated numeric S-57 codes;
  `*_desc` carries the decoded, `; `-joined meanings.
- No positional-quality column: the S-57 `QUAPOS` attribute is not exposed by these layers.
- `source_date` is an S-57 date string (`YYYYMMDD` or `YYYYMM`), not a date. Use `source_year`.
- Obstruction-only columns (`condition`, `nature_of_surface`, `nature_of_construction`,
  `nature_qualifying_terms`, `product`) are null on wreck rows, and `cat_wreck*` is null on
  obstruction rows.

## Recipes (run against this release)

Vessel points near a charted wreck or obstruction are the hazard flag this collection exists for.
A point layer needs a buffer, so this one takes everything within 2 km. Note the argument order:
`ST_DWithin_Spheroid` and `ST_Distance_Sphere` read coordinates as (latitude, longitude), so
the AIS point is built `ST_Point(lat, lon)` and the published geometry is flipped.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (366123456, -75.7600, 37.0100),   -- off Chincoteague, VA
         (311000123, -118.1900, 33.7150),  -- Long Beach outer harbour
         (538001234, -157.9950, 21.3550)   -- Pearl Harbor entrance
)
SELECT a.mmsi,
       w.enc_feature_id, w.feature_type, w.cat_wreck_desc, w.water_level_desc,
       w.value_of_sounding_m,
       round(ST_Distance_Sphere(ST_Point(a.lat, a.lon),
                                ST_FlipCoordinates(w.geometry))) AS metres
FROM ais a
JOIN read_parquet('{url}') w
  ON ST_DWithin_Spheroid(ST_Point(a.lat, a.lon), ST_FlipCoordinates(w.geometry), 2000)
ORDER BY a.mmsi, metres
LIMIT 10;
```

One row per physical feature: keep the largest-scale (highest-numbered) band at each position.

```sql
INSTALL spatial; LOAD spatial;
SELECT enc_feature_id, usage_band, feature_type, water_level_desc, value_of_sounding_m
FROM (
  SELECT *, row_number() OVER (
    PARTITION BY round(ST_X(geometry), 5), round(ST_Y(geometry), 5), feature_type
    ORDER BY usage_band_number DESC) AS rn
  FROM read_parquet('{url}')
) WHERE rn = 1
LIMIT 5;
```

Dangerous wrecks that are awash or submerged, worst first:

```sql
SELECT enc_feature_id, object_name, cat_wreck_desc, water_level_desc, value_of_sounding_m,
       quality_of_sounding_desc
FROM read_parquet('{url}')
WHERE feature_type = 'wreck'
  AND cat_wreck_desc = 'dangerous wreck'
  AND water_level_desc IN ('awash', 'always under water/submerged')
ORDER BY value_of_sounding_m NULLS LAST
LIMIT 10;
```

Counts by usage band and feature type, which is the table in the README:

```sql
SELECT usage_band, usage_band_number,
       count(*) FILTER (WHERE feature_type = 'wreck') AS wrecks,
       count(*) FILTER (WHERE feature_type = 'obstruction') AS obstructions,
       count(*) AS rows
FROM read_parquet('{url}')
GROUP BY 1, 2 ORDER BY 2;
```

## Related collections in this catalog

- `infrastructure/osm-offshore-platforms` and `infrastructure/boem-gom-platforms`: fixed
  structures, the other reason a track diverts.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: US military danger zones.
- `ports/marinecadastre-anchorage-areas`: anchorage grounds, where wrecks matter most.
- `infrastructure/offshore-structures`: the planned union of the structure layers.

## How this file was built

`tools/collections/build_noaa-wrecks-obstructions.py`:

1. For each of the six usage bands, reads the feature count of the band's `Obstruction_point` and
   `Wreck_point` layer from `{REST}/<service>/MapServer/<layer>/query?returnCountOnly=true`, then
   pages the layer in {PAGE:,}-feature GeoJSON requests (`outSR=4326`, ordered by `OBJECTID`)
   with `marcommon.download` into `sources/{ID}/`.
2. Unions the pages in DuckDB, decodes the S-57 coded attributes from the code lists transcribed
   in the builder (cross-checked against GDAL's copy of S-57 Appendix A at build time:
   *{f['code_check']}*), and runs `ST_MakeValid`.
3. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.

Tiles:

```
{tiles['command']}
```
"""


STYLES_META = [
    {"file": "feature-type.json", "default": True, "title": "Wreck or obstruction",
     "description": "Dark red for wrecks, orange for obstructions: the two ENC object classes this "
                    "collection holds (S-57 WRECKS and OBSTRN)."},
    {"file": "water-level.json", "default": False, "title": "Water level effect",
     "description": "Colour by the S-57 WATLEV attribute, decoded: submerged features darkest, "
                    "always-dry ones palest. This is the practical hazard reading: an awash "
                    "wreck threatens any hull."},
    {"file": "usage-band.json", "default": False, "title": "ENC usage band",
     "description": "Pale to dark by the chart scale band the feature is charted in, overview "
                    "through berthing. Shows the scale duplication described in the README."},
    {"file": "sounding-depth.json", "default": False, "title": "Charted depth over the feature",
     "description": "Stepped colour by `value_of_sounding_m`: under 0 m (drying), 0-5, 5-10, "
                    "10-20, 20-50 and over 50 m. Rows with no charted depth are grey."},
    {"file": "source-age.json", "default": False, "title": "Age of the charted source",
     "description": "Stepped colour by `source_year`, the year of the chart or report the feature "
                    "was charted from: before 1900, 1900-1949, 1950-1979, 1980-1999, 2000-2014 "
                    "and 2015 or later. Rows with no source year are grey."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every point in one rust tone, small radius: a plain overlay for use under "
                    "another layer. No legend, by design."},
]


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ap.add_argument("--fetch-only", action="store_true")
    ap.add_argument("--skip-fetch", action="store_true")
    ARGS = ap.parse_args()
    if ARGS.skip_fetch:
        files = {(b, k): sorted(source_dir(ID).glob(f"{b}_{k}_*.geojson"))
                 for b in BANDS for k in ("obstruction", "wreck")}
    else:
        files = fetch_all(force=ARGS.refresh)
    if ARGS.fetch_only:
        return 0
    build_parquet(files)
    tiles = build_tiles() if not ARGS.skip_tiles else {"command": "(skipped)"}
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Derived. Point (WKB, OGC:CRS84) as the ENC Direct service returned it with "
                        "`outSR=4326`, passed through `ST_MakeValid`. Positions are charted "
                        "positions and can be approximate; see the README."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax) "
                        "in CRS84, so a reader can skip row groups on a spatial filter."},
    ]
    for attempt in range(1):
        mc.write_collection(
            collection_id=ID,
            title="Charted wrecks and obstructions in US waters (NOAA ENC Direct)",
            description=description(f),
            keywords=["wrecks", "obstructions", "hazards to navigation", "ENC", "S-57",
                      "NOAA", "Office of Coast Survey", "United States", "points"],
            bbox=f["bbox"],
            temporal=(f"{f['years'][0]}-01-01T00:00:00Z", f"{f['years'][1]}-12-31T23:59:59Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="Charted wrecks and obstructions, GeoParquet (points)",
            pmtiles_path=PMTILES if PMTILES.exists() else None,
            pmtiles_title=f"Charted wrecks and obstructions, PMTiles (layer: {ID})",
            styles=STYLES_META,
            extra_fields={"maritime:usage_bands": list(BANDS)})
    mc.write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    mc.log(ID, f"done: {mc.browser_url(coll_path(ID) + '/collection.json')}")
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
