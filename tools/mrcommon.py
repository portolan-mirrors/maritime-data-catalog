"""Shared facts and build steps for the Marine Regions (VLIZ) maritime-zone collections.

Seven collections come out of one product family, the VLIZ Maritime Boundaries
Geodatabase, and share a schema, a licence, a disclaimer and a set of caveats. They
live here rather than being copied into seven builders, in the same way the sibling
catalog keeps `ao_national.py` and `nz_linz.py` beside its builders.

Builders that import this module:

    tools/collections/build_marineregions-eez.py
    tools/collections/build_marineregions-territorial-sea-12nm.py
    tools/collections/build_marineregions-contiguous-zone-24nm.py
    tools/collections/build_marineregions-internal-waters.py
    tools/collections/build_marineregions-archipelagic-waters.py
    tools/collections/build_marineregions-high-seas.py
    tools/collections/build_marineregions-eez-boundaries.py

===========================================================================
HELD_ASSETS: why these collections publish no data, and how to flip them
===========================================================================

Marine Regions is CC BY 4.0, which permits redistribution. But VLIZ's download
forms and its disclaimer both say, in VLIZ's own words:

    "We kindly request our users not to make our products available for download
     elsewhere and to always refer to marineregions.org for the most up-to-date
     products and services."

and the WFS GetCapabilities carries AccessConstraints "Please contact VLIZ if you
want to use a layer". The maintainer has **not yet** asked info@marineregions.org
whether this catalog may publish a derived, subdivided, re-keyed GeoParquet of these
layers (docs/HANDOFF.md, open decision 1). Until there is a written answer, the
builders do all the work and publish none of the bytes:

- every GeoParquet, `-subdivided` companion and PMTiles file **is** built into
  `staging/publish/maritime-zones/<id>/`, so a yes needs no rebuild;
- `catalog/maritime-zones/<id>/collection.json` carries **no `data` or `pmtiles`
  asset and no `data`/`visual`-role href**, only the metadata, the styles, a
  `source`-role link to VLIZ's own download page, the licence and the disclaimer;
- `tools/upload_data.py` therefore has nothing of theirs to upload, and
  `tests/test_boundary.py` sees no relative data href to check;
- the collection carries `maritime:data_held`, `maritime:data_held_note`,
  `maritime:held_row_count` and the keyword `data-held`. `tests/test_styles.py`
  reads that flag and falls back to the staged PMTiles and GeoParquet, so the
  legend checks still run against real data while the assets are absent.

To flip to full publication once VLIZ says yes:

1. set `PUBLISH_DATA = True` below;
2. in `tools/sources.d/marine-regions.json`, drop `"data_held": true` and the
   `data_held_note` from the seven entries (their `source_assets` keys are
   already `source-download` and `source-wfs`, which is what
   `marcommon.write_collection` requires: it refuses a registry source key that
   collides with a built asset key such as `data` or `pmtiles`);
3. rerun the seven builders, then `tools/make_catalog.py`, `tests/run_all.py`
   and `tools/upload_data.py --confirm`.

Nothing else in the builders changes: the parquet, the companions, the tiles, the
styles, the column documentation and the recipes are already the published form.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402

# The one switch described in HELD_ASSETS above.
PUBLISH_DATA = False

# --- Producer facts, every one attested on a page fetched 2026-12-03 ----------
WFS = "https://geo.vliz.be/geoserver/MarineRegions/wfs"
DOWNLOADS = "https://www.marineregions.org/downloads.php"
SOURCES_PAGE = "https://www.marineregions.org/sources.php"
DISCLAIMER = "https://www.marineregions.org/disclaimer.php"
METHODOLOGY = "https://marineregions.org/eezmethodology.php"
# VLIZ's data dictionary: one page for the polygon attributes, one for the 15 line types.
DICT_ATTR = "https://marineregions.org/eezattribute.php"
DICT_LINE = "https://marineregions.org/eezlinetype.php"
ISSUES = "https://github.com/vlizBE/marineregions-issues"
CONTACT = "info@marineregions.org"
GAZETTEER = "https://marineregions.org/mrgid/"
ATTRIBUTION = "Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/"

# VLIZ's own words, from the disclaimer page (DISCLAIMER) and from every
# download form (e.g. download_file.php?name=World_High_Seas_v2_20241010_gpkg.zip).
LICENSE_WORDS = ("“Marine Regions’ products have been licensed under CC-BY since Maritime "
                 "Boundaries version 11 (2019).” Each download form repeats: “This dataset is "
                 "licensed under a Creative Commons Attribution 4.0 International License. contact "
                 "us for other uses of the Licensed Material beyond license terms.”")
REHOSTING_WORDS = ("“We kindly request our users not to make our products available for download "
                   "elsewhere and to always refer to marineregions.org for the most up-to-date "
                   "products and services.”")
TERMS_WORDS = ("“Marine Regions is not meant to be used for legal, economical (in the sense of "
               "exploration of natural resources) or navigational purposes. It is developed solely "
               "for scientific, educational and research purposes.” VLIZ adds: “VLIZ expresses no "
               "opinion about the legal state neither of any country, territory or area nor "
               "concerning its delimitation, frontier or borders. The data has no legal value "
               "whatsoever.”")
WFS_ACCESS_WORDS = "“Please contact VLIZ if you want to use a layer”"
DB_CITATION = ("Flanders Marine Institute (2026): MarineRegions.org. Available online at "
               "www.marineregions.org. Consulted on 2026-12-03.")
EEZ_DEVIATION = ("“Please note that for the delineation of our EEZ, we include the archipelagic "
                 "waters, internal waters and territorial seas of each country. This is a deviation "
                 "from the UNCLOS EEZ definition.”")
# The precedence a reader must apply because of EEZ_DEVIATION: the zones nest, so a
# position inside internal waters is inside the territorial sea, the contiguous zone and
# the EEZ polygon as well. Label from the innermost match outwards.
PRECEDENCE = ("internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez "
              "→ high_seas")

# One entry per collection built from this family. `definition` and `abstract` are
# quoted verbatim: `definition` from the numbered product list on SOURCES_PAGE,
# `abstract` from the WFS GetCapabilities FeatureType Abstract.
LAYERS: dict[str, dict] = {
    "marineregions-eez": {
        "typename": "MarineRegions:eez",
        "wfs_title": "Exclusive Economic Zones (200 NM) (v12, world, 2023)",
        "product": "Maritime Boundaries Geodatabase: Maritime Boundaries and Exclusive Economic Zones (200NM), version 12",
        "zone_kind": "eez",
        "doi": "https://doi.org/10.14284/632",
        "definition": ("“This dataset builds on previous versions of the world’s EEZ. In version 9, "
                       "the 200 nautical miles outer limit was completely recalculated using a higher "
                       "resolution coastline as a normal baseline (ESRI Countries 2014) and straight "
                       "baselines, where available. This dataset consists of two shapefiles: polylines "
                       "that represent the maritime boundaries of the world’s countries, the other one "
                       "is a polygon layer representing the Exclusive Economic Zone of countries. This "
                       "dataset also contains digital information about treaties, joint regime, and "
                       "disputed boundaries.”"),
        "abstract": ("“An exclusive economic zone (EEZ) is a seazone extending from a state’s coast or "
                     "baseline over which the state has special rights over the exploration and use of "
                     "marine resources. Generally a state’s EEZ extends 200 nautical miles out from its "
                     "coast, except where resulting points would be closer to another country. This "
                     "dataset also contains delimitation of disputed areas and joint regimes.”"),
    },
    "marineregions-territorial-sea-12nm": {
        "typename": "MarineRegions:eez_12nm",
        "wfs_title": "Territorial Seas (12 NM) (v4, world, 2023)",
        "product": "Maritime Boundaries Geodatabase: Territorial Seas (12NM), version 4",
        "zone_kind": "territorial_sea",
        "doi": "https://doi.org/10.14284/633",
        "definition": ("“Area enclosed within the maritime delimitations of a coastal state extending "
                       "12 Nautical Miles seawards from the baselines (normal and straight where "
                       "available).”"),
        "abstract": ("“Territorial seas are a belt of coastal waters extending at most 12 nautical "
                     "miles (22.2 km; 13.8 mi) from the baseline (usually the mean low-water mark) of "
                     "a coastal state.”"),
    },
    "marineregions-contiguous-zone-24nm": {
        "typename": "MarineRegions:eez_24nm",
        "wfs_title": "Contiguous Zones (24 NM) (v4, world, 2023)",
        "product": "Maritime Boundaries Geodatabase: Contiguous Zones (24NM), version 4",
        "zone_kind": "contiguous_zone",
        "doi": "https://doi.org/10.14284/630",
        "definition": ("“Area enclosed within the maritime delimitations of a coastal state extending "
                       "24 Nautical Miles seawards from the baselines (normal and straight where "
                       "available) and excluding the 12 nautical miles zone.”"),
        "abstract": ("“The Contiguous Zone is a band of water extending from the outer edge of the "
                     "territorial sea to up to 24 nautical miles (44.4 km; 27.6 mi) from the "
                     "baseline.”"),
    },
    "marineregions-internal-waters": {
        "typename": "MarineRegions:eez_internal_waters",
        "wfs_title": "Internal Waters (v4, world, 2023)",
        "product": "Maritime Boundaries Geodatabase: Internal Waters, version 4",
        "zone_kind": "internal_waters",
        "doi": "https://doi.org/10.14284/631",
        "definition": ("“The area of the seas enclosed between the landward side of the Straight "
                       "baselines and the seaward side of the normal baselines (coastline).”"),
        "abstract": ("“Internal Waters are the waters on the landward side of the baseline of a "
                     "nation’s territorial waters, except in archipelagic states. It includes "
                     "waterways such as rivers and canals, and sometimes the water within small "
                     "bays.”"),
    },
    "marineregions-archipelagic-waters": {
        "typename": "MarineRegions:eez_archipelagic_waters",
        "wfs_title": "Archipelagic Waters (v4, world, 2023)",
        "product": "Maritime Boundaries Geodatabase: Archipelagic Waters, version 4",
        "zone_kind": "archipelagic_waters",
        "doi": "https://doi.org/10.14284/629",
        "definition": ("“The area of the seas enclosed between the landward side of the Archipelagic "
                       "baselines and the seaward side of the normal baselines (coastline).”"),
        "abstract": ("“Archipelagic Waters are waters falling within archipelagic baselines.”"),
    },
    "marineregions-high-seas": {
        "typename": "MarineRegions:high_seas",
        "wfs_title": "High Seas (v2, world, 2024)",
        "product": "Maritime Boundaries Geodatabase: High Seas, version 2",
        "zone_kind": "high_seas",
        "doi": "https://doi.org/10.14284/696",
        "definition": ("“The area of the seas that is not included in the exclusive economic zone, in "
                       "the territorial sea or in the internal waters of a State, or in the "
                       "archipelagic waters of an archipelagic State.”"),
        "abstract": ("“The United Nations Convention on the Law of the Sea describes the high seas as "
                     "‘all parts of the sea that are not included in the exclusive economic zone, in "
                     "the territorial sea or in the internal waters of a State, or in the archipelagic "
                     "waters of an archipelagic State.’”"),
    },
    "marineregions-eez-boundaries": {
        "typename": "MarineRegions:eez_boundaries",
        "wfs_title": "Maritime Boundaries (v12, world, 2023)",
        "product": "Maritime Boundaries Geodatabase: Maritime Boundaries and Exclusive Economic Zones (200NM), version 12",
        "zone_kind": "eez_boundary",
        "doi": "https://doi.org/10.14284/632",
        "definition": ("“Boundaries have been built using information about treaties between coastal "
                       "countries. When treaties are not available, median lines have been calculated. "
                       "This dataset also contains delimitation of disputed boundaries and joint "
                       "regimes.”"),
        "abstract": ("“Version 12 of the Maritime Boundaries from the VLIZ Maritime Boundaries "
                     "Geodatabase. Boundaries have been built using information about treaties between "
                     "coastal countries. When treaties are not available, median lines have been "
                     "calculated.”"),
    },
}

# Indigo / blue-violet family, one position per collection, per
# docs/research/styles-plan.md "Cross-catalog palette plan". Each tuple is
# (dark end, anchor, light end) and is used for the sequential and monochrome styles.
PALETTE = {
    "marineregions-eez": ("#2e2566", "#4b3f91", "#a79be0"),
    "marineregions-territorial-sea-12nm": ("#1f2a6b", "#3a51a8", "#9ab0e8"),
    "marineregions-contiguous-zone-24nm": ("#232c58", "#4a63b8", "#aebce9"),
    "marineregions-internal-waters": ("#3b2060", "#6b3f9e", "#c0a5e4"),
    "marineregions-archipelagic-waters": ("#4a1f5c", "#7e3a96", "#d2a6de"),
    "marineregions-high-seas": ("#1a1740", "#322c73", "#8f88c9"),
    "marineregions-eez-boundaries": ("#2a2168", "#5b4bb5", "#b2a8e6"),
}
DISPUTE_RED = "#c21f2e"  # the documented exception to "red = maritime-security"


def layer(cid: str) -> dict:
    return LAYERS[cid]


# VLIZ's line-type code list, quoted verbatim from DICT_LINE. All 15 occur in the
# boundary layer (checked at build time), and `line_type_desc` is decoded from this
# table, which is the cited code list docs/BUILDER_BRIEF.md asks for.
LINE_TYPES: dict[str, str] = {
    "Archipelagic baseline": "Baselines in Archipelagic Waters established by a state, sourced "
        "from the United Nations' DOALOS repository (see UNCLOS part IV, article 47).",
    "Normal baseline (official)": "The official normal baseline provided by a state (see UNCLOS "
        "part II, article 5).",
    "Straight baseline": "The straight baseline provided by a state, sourced from the United "
        "Nations' DOALOS repository (see UNCLOS part II, article 7).",
    "12 NM": "Outer limit of the 12 NM zone, as provided by an external source.",
    "200 NM": "Line calculated at a distance of 200 NM from straight, normal, or archipelagic "
        "baselines.",
    "Median line": "A line, known as the median line, is calculated as the boundary when "
        "boundaries are not defined by a treaty or agreement between coastal states. The median "
        "line connects points equidistant from the coastlines or baselines of both coastal states.",
    "Treaty": "A division line defined by a treaty or agreement between two or more coastal "
        "states, sourced from the United Nations' DOALOS repository.",
    "Court ruling": "A line representing a decision made by an international court or tribunal.",
    "Joint regime": "A line delineating joint regimes, geographical areas delimited by agreement "
        "between two or more coastal states with specific arrangements in relation to the "
        "exploration and exploitation of natural marine resources. Sourced from the United "
        "Nations' DOALOS repository.",
    "Unilateral claim (undisputed)": "An EEZ boundary defined by one state that is uncontested by "
        "another state.",
    "Unsettled (maritime)": "A line used in cases where the unsettled status is purely maritime in "
        "nature and (1) where a maritime boundary is being claimed by one state by means of a map "
        "or coordinates in an official document, but the matter is being contested by its "
        "neighbour/contradictory to claims made by its neighbours/unresolved in any other way, or "
        "(2) as the boundary between an overlapping claim and the high seas.",
    "Unsettled (land)": "A line used in cases where the unsettled status concerns sovereignty over "
        "land and (1) where a maritime boundary is being claimed by one state by means of a map or "
        "coordinates in an official document, but the matter is being contested by its "
        "neighbour/contradictory to claims made by its neighbours/unresolved in any other way, or "
        "(2) as the boundary between an overlapping claim and the high seas.",
    "Unsettled median line (maritime)": "A median line calculated by VLIZ in cases where the "
        "unsettled status is purely maritime in nature and no map or coordinates are provided.",
    "Unsettled median line (land)": "A median line calculated by VLIZ in cases where the unsettled "
        "status concerns sovereignty over land and no map or coordinates are provided.",
    "Connection line": "A line added to bridge gaps between different types of lines (e.g. a "
        "median line to a treaty line).",
}

# Derived grouping of the 15 line types into the five things a line can be. Not VLIZ's:
# documented as derived wherever it is used.
LINE_CLASSES: dict[str, str] = {
    "Archipelagic baseline": "baseline",
    "Normal baseline (official)": "baseline",
    "Straight baseline": "baseline",
    "12 NM": "outer limit",
    "200 NM": "outer limit",
    "Treaty": "agreed boundary",
    "Court ruling": "agreed boundary",
    "Joint regime": "agreed boundary",
    "Unilateral claim (undisputed)": "agreed boundary",
    "Median line": "calculated boundary",
    "Unsettled (maritime)": "unsettled",
    "Unsettled (land)": "unsettled",
    "Unsettled median line (maritime)": "unsettled",
    "Unsettled median line (land)": "unsettled",
    "Connection line": "connection",
}


def sql_case(column: str, mapping: dict[str, str], *, default: str = "NULL") -> str:
    """A CASE expression that decodes `column` through `mapping`."""
    whens = " ".join(f"WHEN {_q(k)} THEN {_q(v)}" for k, v in mapping.items())
    return f"CASE {column} {whens} ELSE {default} END"


def _q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


# --- Download ----------------------------------------------------------------
def source_root() -> Path:
    d = mc.SOURCES / "marine-regions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def wfs_url(typename: str) -> str:
    return (f"{WFS}?service=WFS&version=2.0.0&request=GetFeature"
            f"&typeNames={typename}&outputFormat=application/json&srsName=EPSG:4326")


def fetch(cid: str, *, force: bool = False) -> Path:
    """One GeoJSON file per layer, from the registration-free WFS.

    The `download_file.php` links on DOWNLOADS are form-gated: they return an HTML
    form asking for a name, an organisation, an e-mail address, a country, a user
    category and a purpose, so a build cannot fetch them without putting someone's
    personal details on the wire. The WFS serves the same layers with no
    registration, in EPSG:4326, longitudes in -180..180 (never the `_0_360`
    variant), which is what AGENTS.md requires.
    """
    t = layer(cid)["typename"]
    dest = source_root() / (t.split(":")[1] + ".json")
    mc.log(cid, f"fetch {t} -> {dest.name}")
    return mc.download(wfs_url(t), dest, force=force, timeout=3600)


def hits(typename: str) -> int:
    """numberMatched for a layer, straight from the service, for the docs."""
    import re
    p = source_root() / (typename.split(":")[1] + "_hits.xml")
    mc.download(f"{WFS}?service=WFS&version=2.0.0&request=GetFeature"
                f"&typeNames={typename}&resultType=hits", p, timeout=300)
    return int(re.search(r'numberMatched="(\d+)"', p.read_text()).group(1))


# --- DuckDB --------------------------------------------------------------------
# GDAL refuses a GeoJSON feature over 200 MB by default, and the Russian EEZ polygon
# (1.7 M vertices) is over it: "GeoJSON object too complex/large. You may define the
# OGR_GEOJSON_MAX_OBJ_SIZE configuration option". 0 removes the limit.
GDAL_ENV = {"OGR_GEOJSON_MAX_OBJ_SIZE": "0"}


def con():
    import os

    import duckdb
    os.environ.update(GDAL_ENV)
    c = duckdb.connect()
    c.execute("SET enable_progress_bar=false")
    c.execute("INSTALL spatial; LOAD spatial;")
    return c


def clean(expr: str = "geom") -> str:
    """SQL that makes one source geometry valid and keeps it polygonal.

    `ST_MakeValid` repairs the self-intersections VLIZ ships (4 EEZ rows, 7 territorial
    seas, 6 contiguous zones, 2 internal waters, 4 boundary lines, and the single
    high-seas row), but on a few rows it returns a GEOMETRYCOLLECTION: the repaired
    polygons plus zero-area line and point fragments left where a ring pinched. Those
    fragments are not polygons, cannot be subdivided (`ST_Subdivide` raises "Cannot
    subdivide GeometryCollection") and carry no area, so `ST_CollectionExtract(..., 3)`
    keeps the polygonal parts only. `ST_Multi` then makes every row a MultiPolygon, so
    the column has one geometry type.

    No antimeridian split is applied, and none is needed: VLIZ's -180..180 variant is
    already split there. Verified at build time — see `dateline_check`.
    """
    mv = f"ST_MakeValid({expr})"
    return (f"ST_Multi(CASE WHEN ST_GeometryType({mv}) = 'GEOMETRYCOLLECTION' "
            f"THEN ST_CollectionExtract({mv}, 3) ELSE {mv} END)")


def clean_lines(expr: str = "geom") -> str:
    """The `clean` of a line layer: valid, and MultiLineString throughout."""
    mv = f"ST_MakeValid({expr})"
    return (f"ST_Multi(CASE WHEN ST_GeometryType({mv}) = 'GEOMETRYCOLLECTION' "
            f"THEN ST_CollectionExtract({mv}, 2) ELSE {mv} END)")


def dateline_check(c, parquet: Path) -> dict:
    """Does any single geometry part straddle the antimeridian?

    AGENTS.md requires geometry split at the antimeridian. VLIZ publishes a `_0_360`
    variant and a standard one; this catalog reads the standard one, in which a zone
    that spans 180 degrees is already two parts, one each side. The test: dump every
    part and look for one whose own bounding box reaches below -170 and above +170 —
    that is a part wrapping the seam rather than stopping at it. The circumpolar
    high-seas parts legitimately span the full longitude range, so they are reported
    separately by latitude rather than counted as failures.
    """
    p = parquet.as_posix()
    rows, straddling, circumpolar = c.execute(f"""
        WITH parts AS (
            SELECT UNNEST(ST_Dump(geometry)).geom AS g
            FROM read_parquet('{p}') WHERE geometry IS NOT NULL)
        SELECT count(*),
               count(*) FILTER (WHERE ST_XMin(g) < -170 AND ST_XMax(g) > 170
                                AND ST_YMax(g) < 60 AND ST_YMin(g) > -60),
               count(*) FILTER (WHERE ST_XMin(g) < -170 AND ST_XMax(g) > 170
                                AND (ST_YMax(g) >= 60 OR ST_YMin(g) <= -60))
        FROM parts""").fetchone()
    return {"parts": rows, "straddling": straddling, "circumpolar": circumpolar}


def write_geoparquet(c, select_sql: str, out: Path, *, cid: str, tmp: Path) -> str:
    """Run `select_sql` (which must yield a WKB BLOB column named `geometry`) and
    write GeoParquet 2.0: Hilbert-sorted, bbox covering column, zstd.

    DuckDB writes the plain Parquet, then `gpio sort hilbert --geoparquet-version 2.0`
    is the last writer, because GDAL 3.10 cannot write the Parquet-native GEOMETRY
    logical type (docs/BUILDER_BRIEF.md "Data rules").
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    unsorted = tmp / (out.stem + "-unsorted.parquet")
    c.execute(f"COPY ({select_sql}) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    note = mc.gpio_sort(unsorted, out)
    unsorted.unlink()
    mc.log(cid, f"{out.name}: {out.stat().st_size:,} bytes | gpio check: {note}")
    return note


def subdivide(c, parquet: Path, out: Path, *, cid: str, tmp: Path, key_cols: list[str],
              max_vertices: int = 256) -> dict:
    """The `-subdivided` companion AGENTS.md "Built for the join" asks for.

    `ST_Subdivide(geom, max_vertices)` returns a collection of pieces; `ST_Dump`
    unnests it into one row per piece, which keeps every key column. A point-in-polygon
    join over millions of AIS positions reads one small piece instead of a 200k-vertex
    EEZ outline, and the bbox statistics of a 256-vertex piece actually prune.
    """
    cols = ", ".join(f'"{k}"' for k in key_cols)
    sql = (f"SELECT {cols}, ST_NPoints(part) AS vertex_count, ST_AsWKB(part) AS geometry FROM ("
           f"  SELECT {cols}, UNNEST(ST_Dump(ST_Subdivide(geom, {max_vertices}))).geom AS part"
           f"  FROM (SELECT {cols}, geometry AS geom FROM read_parquet('{parquet}'))"
           f") WHERE NOT ST_IsEmpty(part)")
    write_geoparquet(c, sql, out, cid=cid, tmp=tmp)
    n, mx, avg = c.execute(
        f"SELECT count(*), max(vertex_count), round(avg(vertex_count), 1) FROM read_parquet('{out}')"
    ).fetchone()
    mc.log(cid, f"{out.name}: {n:,} pieces, max {mx} vertices, mean {avg}")
    return {"pieces": n, "max_vertices": mx, "mean_vertices": avg,
            "bytes": out.stat().st_size, "max_vertices_requested": max_vertices}


def geom_report(c, parquet: Path) -> dict:
    """The geometry facts the README and AGENTS.md state, all computed here."""
    p = parquet.as_posix()
    row = c.execute(f"""
        SELECT count(*),
               count(*) FILTER (WHERE geometry IS NOT NULL),
               count(*) FILTER (WHERE NOT ST_IsValid(geometry)),
               min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax),
               count(*) FILTER (WHERE bbox.xmax - bbox.xmin > 350),
               sum(ST_NPoints(geometry)),
               max(ST_NPoints(geometry))
        FROM read_parquet('{p}')""").fetchone()
    return {"rows": row[0], "with_geom": row[1], "invalid": row[2],
            "bbox": [row[3], row[4], row[5], row[6]], "dateline": row[7],
            "vertices": row[8], "max_vertices": row[9]}


# --- Column documentation, shared by the five zone-polygon collections -----------
# Every description names the producer's own column and links VLIZ's attribute table
# (DICT_ATTR), which documents MRGID, GEONAME, POL_TYPE, TERRITORY*, MRGID_TER*,
# ISO_TER*, UN_TER*, SOVEREIGN*, MRGID_SOV* and ISO_SOV*. X_1, Y_1 and AREA_KM2 are
# *not* in that table: their descriptions say so and state what was measured here.
# `{...}` placeholders are filled from the built file by each builder's `fill()`.
def zone_columns(cid: str, *, second_third: bool = False) -> list[tuple[str, str, str]]:
    t = layer(cid)
    kind = t["zone_kind"]
    cols = [
        ("mrgid", "int32",
         f"Source column `MRGID` (identical to `MRGID_EEZ` in this layer on {{mrgid_eq}} of "
         f"{{rows}} rows). VLIZ's [attribute table]({DICT_ATTR}) calls it the “Marine Regions "
         "Geographic Identifier of the polygon feature. Unique, persistent and resolvable "
         "identifier used in the Marine Regions gazetteer.” It is the join key of this "
         f"collection and it resolves: `{GAZETTEER}<mrgid>`. Unique and never null here "
         "(checked at build time)."),
        ("geoname", "string",
         f"Source column `GEONAME`, “Name of the polygon feature” ([attribute table]({DICT_ATTR})), "
         f"for example {{geoname_example}}. Never null."),
        ("zone_kind", "string",
         f"Derived, constant `{kind}`. The vocabulary `derived/maritime-zones-lookup` uses, so "
         "this collection can be unioned with its siblings without re-deriving it. Precedence "
         f"when several match a position: {PRECEDENCE}."),
        ("pol_type", "string",
         f"Source column `POL_TYPE`, “Type of polygon area” ([attribute table]({DICT_ATTR})). "
         "Values in this file: {pol_types}."),
        ("territory1", "string",
         f"Source column `TERRITORY1`: “Specific land area which directly relates to the polygon. "
         "For example: for EEZs bordering a country, the territory is the country. For EEZs "
         "surrounding an island, the territory is the island itself (e.g. Portuguese Exclusive "
         f"Economic Zone (Madeira))” ([attribute table]({DICT_ATTR}))."),
        ("iso_ter1", "string",
         f"Source column `ISO_TER1`, “ISO3 code for the territory” ([attribute table]({DICT_ATTR})). "
         "Null on {iso_ter1_null} rows, where the territory has no ISO 3166-1 alpha-3 code of its "
         "own (disputed or jointly claimed areas, and some uninhabited features)."),
        ("mrgid_ter1", "int32",
         f"Source column `MRGID_TER1`, “MRGID for the territory”. Resolves at `{GAZETTEER}<mrgid>`."),
        ("un_ter1", "int32",
         "Source column `UN_TER1`, “UN code (M49 Country code) for the territory” "
         f"([attribute table]({DICT_ATTR})). The code list is "
         "[UN M49](https://unstats.un.org/unsd/methodology/m49/). VLIZ serves it as a float over "
         "WFS; stored here as an integer. Null on {un_ter1_null} rows."),
        ("sovereign1", "string",
         "Source column `SOVEREIGN1`: “State that has jurisdiction over the territory. For "
         f"example: for Madeira this is Portugal” ([attribute table]({DICT_ATTR}))."),
        ("iso_sov1", "string",
         f"Source column `ISO_SOV1`, “ISO3 code for the sovereign” ([attribute table]({DICT_ATTR})). "
         "Null on {iso_sov1_null} rows."),
        ("mrgid_sov1", "int32",
         "Source column `MRGID_SOV1`, “MRGID for the sovereign”."),
        ("un_sov1", "int32",
         "Source column `UN_SOV1`, “UN code (M49 Country code) for the sovereign”. Null on "
         "{un_sov1_null} rows."),
    ]
    if second_third:
        cols += [
            ("territory2", "string",
             "Source column `TERRITORY2`. VLIZ: “For joint regimes and overlapping claims, multiple "
             "states can claim a territory (and associated EEZ) or sea area. In this case, the "
             "different territories and their sovereign state are listed in the attribute table. "
             "For disputed islands/rocks, the territories refer to the islands/rocks/land that are "
             "claimed, so in this case the attribute values for TERRITORY1 and TERRITORY2 (and "
             f"TERRITORY3) will be identical” ([attribute table]({DICT_ATTR})). Non-null on "
             "{territory2_n} rows."),
            ("iso_ter2", "string", "Source column `ISO_TER2`. ISO3 code of the second territory."),
            ("mrgid_ter2", "int32", "Source column `MRGID_TER2`. MRGID of the second territory."),
            ("un_ter2", "int32", "Source column `UN_TER2`. UN M49 code of the second territory."),
            ("sovereign2", "string",
             "Source column `SOVEREIGN2`: the second state claiming this area. Non-null on "
             "{sovereign2_n} rows, every one of them a joint regime or an overlapping claim."),
            ("iso_sov2", "string", "Source column `ISO_SOV2`. ISO3 code of the second sovereign."),
            ("mrgid_sov2", "int32", "Source column `MRGID_SOV2`. MRGID of the second sovereign."),
            ("un_sov2", "int32", "Source column `UN_SOV2`. UN M49 code of the second sovereign."),
            ("territory3", "string",
             "Source column `TERRITORY3`. The third claimant's territory, where there is one. "
             "Non-null on {territory3_n} rows."),
            ("iso_ter3", "string", "Source column `ISO_TER3`. ISO3 code of the third territory."),
            ("mrgid_ter3", "int32", "Source column `MRGID_TER3`. MRGID of the third territory."),
            ("un_ter3", "int32", "Source column `UN_TER3`. UN M49 code of the third territory."),
            ("sovereign3", "string",
             "Source column `SOVEREIGN3`: the third state claiming this area. Non-null on "
             "{sovereign3_n} rows."),
            ("iso_sov3", "string", "Source column `ISO_SOV3`. ISO3 code of the third sovereign."),
            ("mrgid_sov3", "int32", "Source column `MRGID_SOV3`. MRGID of the third sovereign."),
            ("un_sov3", "int32", "Source column `UN_SOV3`. UN M49 code of the third sovereign."),
            ("claimant_count", "int32",
             "Derived by this catalog: how many of `sovereign1`, `sovereign2`, `sovereign3` are "
             "non-null, so a query can find multi-claimant areas without testing three columns. "
             "Values and counts: {claimant_counts}."),
        ]
    cols += [
        ("iso3", "string",
         "Derived by this catalog: a copy of `iso_ter1` under the name every collection in this "
         "catalog uses for the territory's ISO 3166-1 alpha-3 code (AGENTS.md “Built for the "
         "join”), so this table joins to the others and to an AIS flag state without the reader "
         "learning VLIZ's column names. Same nulls as `iso_ter1`."),
        ("sovereign_iso3", "string",
         "Derived by this catalog: a copy of `iso_sov1`, the sovereign state's ISO 3166-1 alpha-3 "
         "code, under the catalog-wide name."),
        ("territory_class", "string",
         "Derived by this catalog: `sovereign state` where `territory1` equals `sovereign1`, "
         "`dependency or territory` otherwise. A two-class reading of the same fact VLIZ encodes "
         "by repeating the name, and the column a map style can colour on. Counts: "
         "{territory_classes}."),
        ("sovereign_group", "string",
         "Derived by this catalog, for map legends only: `sovereign1` for the {group_n} sovereigns "
         "with the largest total `area_km2` in this file, `Other` for the rest. "
         "`sovereign1` itself has {sovereign_n} distinct values here, which would give an "
         "unreadable legend (docs/research/styles-plan.md “Legend mechanics”). Never use it for "
         "analysis; use `sovereign1` or `sovereign_iso3`."),
        ("mrgid_eez", "int32",
         "Source column `MRGID_EEZ`: the MRGID of the EEZ this zone belongs to. {mrgid_eez_note}"),
        ("area_km2", "int64",
         "Source column `AREA_KM2`, the area VLIZ publishes for the polygon, in square kilometres. "
         f"It is **not** described in VLIZ's [attribute table]({DICT_ATTR}), and VLIZ does not state "
         "the projection it was measured on. Measured independently here on a cylindrical "
         "equal-area projection, the two differ by {area_agreement}, so the published figure is "
         "sound for most rows and worth re-measuring if a particular one matters. Whole square "
         "kilometres, so a small polygon can round to 0. Range in this file: {area_range}."),
        ("vertex_count", "int32",
         "Derived by this catalog: `ST_NPoints` of the repaired geometry. {vertex_note} It is why "
         f"the `{cid}-subdivided` companion exists: a point-in-polygon join against a "
         "quarter-million-vertex outline reads the whole outline, and against the companion it "
         "reads one 256-vertex piece."),
        ("x_1", "double",
         f"Source column `X_1`, undocumented in VLIZ's [attribute table]({DICT_ATTR}). Checked at "
         "build time: on {inside_n} of {rows} rows the point (`x_1`, `y_1`) lies inside this row's "
         "own geometry, so it behaves as a label or representative point. Longitude in decimal "
         "degrees, CRS84."),
        ("y_1", "double", "Source column `Y_1`. Latitude of the same point, decimal degrees, CRS84."),
        ("geometry", "geometry",
         "The zone polygon, WKB MultiPolygon in OGC:CRS84, as VLIZ served it in EPSG:4326 from the "
         f"WFS layer `{t['typename']}`. Repaired with `ST_MakeValid` ({{invalid_n}} of {{rows}} rows "
         "needed it) and reduced to its polygonal parts; longitudes are in -180..180 and no part "
         "straddles the antimeridian ({straddling_n} found at build time)."),
        ("bbox", "struct",
         "Derived. The GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax), written by "
         "[gpio](https://github.com/developmentseed/geoparquet-io) so a reader can prune row groups "
         "with a 1.x-era bbox filter as well as from the GeoParquet 2.0 column statistics."),
    ]
    return cols


def zone_select(cid: str, geojson: Path, *, second_third: bool = False, group_n: int = 9) -> str:
    """The one SELECT that turns a Marine Regions zone layer into this catalog's columns."""
    kind = layer(cid)["zone_kind"]
    extra = ""
    if second_third:
        extra = """
            territory2, iso_ter2, mrgid_ter2::INTEGER AS mrgid_ter2, un_ter2::INTEGER AS un_ter2,
            sovereign2, iso_sov2, mrgid_sov2::INTEGER AS mrgid_sov2, un_sov2::INTEGER AS un_sov2,
            territory3, iso_ter3, mrgid_ter3::INTEGER AS mrgid_ter3, un_ter3::INTEGER AS un_ter3,
            sovereign3, iso_sov3, mrgid_sov3::INTEGER AS mrgid_sov3, un_sov3::INTEGER AS un_sov3,
            (CASE WHEN sovereign1 IS NOT NULL THEN 1 ELSE 0 END
             + CASE WHEN sovereign2 IS NOT NULL THEN 1 ELSE 0 END
             + CASE WHEN sovereign3 IS NOT NULL THEN 1 ELSE 0 END)::INTEGER AS claimant_count,"""
    return f"""
        WITH src AS (
            SELECT *, {clean()} AS g FROM ST_Read('{geojson.as_posix()}')
        ), big AS (
            SELECT sovereign1 FROM src GROUP BY 1 ORDER BY sum(area_km2) DESC LIMIT {group_n}
        )
        SELECT
            mrgid::INTEGER AS mrgid,
            geoname,
            '{kind}' AS zone_kind,
            pol_type,
            territory1, iso_ter1, mrgid_ter1::INTEGER AS mrgid_ter1, un_ter1::INTEGER AS un_ter1,
            sovereign1, iso_sov1, mrgid_sov1::INTEGER AS mrgid_sov1, un_sov1::INTEGER AS un_sov1,{extra}
            iso_ter1 AS iso3,
            iso_sov1 AS sovereign_iso3,
            CASE WHEN territory1 = sovereign1 THEN 'sovereign state'
                 ELSE 'dependency or territory' END AS territory_class,
            CASE WHEN sovereign1 IN (SELECT sovereign1 FROM big) THEN sovereign1
                 ELSE 'Other' END AS sovereign_group,
            mrgid_eez::INTEGER AS mrgid_eez,
            area_km2::BIGINT AS area_km2,
            ST_NPoints(g)::INTEGER AS vertex_count,
            x_1::DOUBLE AS x_1,
            y_1::DOUBLE AS y_1,
            ST_AsWKB(g) AS geometry
        FROM src
        ORDER BY mrgid"""


# Carried on every piece of a `-subdivided` companion. A join hits the companion, so
# anything a reader filters or labels on has to be here: the keys, the names, the ISO
# codes, and the two derived groupings the styles use (`territory_class` is what the
# documented "dependencies only" recipe filters on).
ZONE_KEY_COLS = ["mrgid", "geoname", "zone_kind", "pol_type", "territory1", "iso_ter1",
                 "sovereign1", "iso_sov1", "iso3", "sovereign_iso3", "territory_class",
                 "area_km2"]


def build_zone(cid: str, parquet: Path, subdivided: Path, *, tmp: Path, refresh: bool = False,
               second_third: bool = False, group_n: int = 9, max_vertices: int = 256) -> dict:
    """Fetch, clean, write GeoParquet 2.0, check the antimeridian, write the companion.

    The same five steps for every zone-polygon collection in this family. Each builder
    keeps its own columns, styles and documentation; only this plumbing is shared.
    """
    c = con()
    src = fetch(cid, force=refresh)
    parquet.parent.mkdir(parents=True, exist_ok=True)
    write_geoparquet(c, zone_select(cid, src, second_third=second_third, group_n=group_n),
                     parquet, cid=cid, tmp=tmp)
    dl = dateline_check(c, parquet)
    mc.log(cid, f"antimeridian: {dl['parts']:,} parts, {dl['straddling']} straddling, "
                f"{dl['circumpolar']} circumpolar")
    if dl["straddling"]:
        raise SystemExit(f"{cid}: {dl['straddling']} geometry part(s) straddle the antimeridian; "
                         "VLIZ's standard -180..180 variant was expected to be split there")
    sub = subdivide(c, parquet, subdivided, cid=cid, tmp=tmp, key_cols=ZONE_KEY_COLS,
                    max_vertices=max_vertices)
    return {"dateline": dl, "sub": sub, "geojson": src}


def zone_facts(c, parquet: Path, geojson: Path, *, second_third: bool = False) -> dict:
    """Every number the docs of a zone collection state, computed from the built file."""
    p = parquet.as_posix()
    q = lambda sql: c.execute(sql).fetchall()  # noqa: E731
    one = lambda sql: q(sql)[0]  # noqa: E731
    f = dict(zip(
        ("rows", "with_geom", "mrgid_eq", "iso_ter1_null", "iso_sov1_null", "un_ter1_null",
         "un_sov1_null", "sovereign_n", "group_n", "area_min", "area_max", "area_median",
         "area_sum", "vertex_sum", "vertex_max", "vertex_median"),
        one(f"""SELECT count(*), count(geometry), count(*) FILTER (WHERE mrgid = mrgid_eez),
                       count(*) FILTER (WHERE iso_ter1 IS NULL),
                       count(*) FILTER (WHERE iso_sov1 IS NULL),
                       count(*) FILTER (WHERE un_ter1 IS NULL),
                       count(*) FILTER (WHERE un_sov1 IS NULL),
                       count(DISTINCT sovereign1),
                       count(DISTINCT sovereign_group) - 1,
                       min(area_km2), max(area_km2), round(median(area_km2)), sum(area_km2),
                       sum(vertex_count), max(vertex_count), round(median(vertex_count))
                FROM read_parquet('{p}')""")))
    f["pol_types"] = q(f"SELECT pol_type, count(*) FROM read_parquet('{p}') GROUP BY 1 ORDER BY 2 DESC")
    f["territory_classes"] = q(f"SELECT territory_class, count(*) FROM read_parquet('{p}') "
                               "GROUP BY 1 ORDER BY 2 DESC")
    f["groups"] = q(f"SELECT sovereign_group, count(*), sum(area_km2) FROM read_parquet('{p}') "
                    "GROUP BY 1 ORDER BY 3 DESC")
    f["top_sovereign"] = q(f"SELECT sovereign1, count(*), sum(area_km2) FROM read_parquet('{p}') "
                           "GROUP BY 1 ORDER BY 3 DESC LIMIT 12")
    f["largest"] = q(f"SELECT geoname, mrgid, sovereign1, iso_ter1, area_km2, vertex_count "
                     f"FROM read_parquet('{p}') ORDER BY area_km2 DESC LIMIT 10")
    f["smallest"] = q(f"SELECT geoname, mrgid, sovereign1, area_km2 FROM read_parquet('{p}') "
                      "ORDER BY area_km2 LIMIT 5")
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                         f"FROM read_parquet('{p}')"))
    f["geoname_example"] = q(f"SELECT geoname FROM read_parquet('{p}') "
                             "WHERE geoname IS NOT NULL ORDER BY area_km2 DESC LIMIT 1")[0][0]
    f["mrgid_unique"] = one(f"SELECT count(*) - count(DISTINCT mrgid) FROM read_parquet('{p}')")[0]
    # Is (x_1, y_1) inside its own polygon? Derived check for the column description.
    f["inside_n"] = one(f"""SELECT count(*) FROM read_parquet('{p}')
        WHERE ST_Intersects(geometry, ST_Point(x_1, y_1))""")[0]
    # area_km2 against an equal-area measurement of the same geometry (cylindrical
    # equal-area, standard parallel 30). Reported as median / p90 / worst, because the
    # median alone rounds to zero: VLIZ's figures are good, with a few bad rows.
    med, p90, worst = one(f"""
        SELECT round(median(d) * 100, 3), round(quantile_cont(d, 0.9) * 100, 2),
               round(max(d) * 100, 1)
        FROM (SELECT abs(ST_Area(ST_Transform(geometry, 'OGC:CRS84',
                         '+proj=cea +lat_ts=30 +datum=WGS84 +units=m')) / 1e6 - area_km2)
                     / nullif(area_km2, 0) AS d
              FROM read_parquet('{p}'))""")
    f["area_diff"] = {"median": med, "p90": p90, "max": worst}
    f["area_agreement"] = (f"{med}% on the median row and {p90}% at the 90th percentile, "
                           f"with a worst row at {worst}%")
    # Validity of the source, which is what the geometry description reports.
    f["invalid_n"] = one(f"""SELECT count(*) FROM ST_Read('{geojson.as_posix()}')
        WHERE NOT ST_IsValid(geom)""")[0]
    f["source_rows"] = one(f"SELECT count(*) FROM ST_Read('{geojson.as_posix()}')")[0]
    if second_third:
        f.update(dict(zip(("territory2_n", "sovereign2_n", "territory3_n", "sovereign3_n"),
                          one(f"""SELECT count(territory2), count(sovereign2),
                                         count(territory3), count(sovereign3)
                                  FROM read_parquet('{p}')"""))))
        f["claimant_counts"] = q(f"SELECT claimant_count, count(*) FROM read_parquet('{p}') "
                                 "GROUP BY 1 ORDER BY 1")
    return f


def counts_phrase(pairs) -> str:
    return ", ".join(f"`{k}` {v:,}" for k, v in pairs)


def rows_carry(n: int) -> str:
    """"1 row carries" or "7 rows carry". Several of these counts are 1 in this family."""
    return f"{n:,} row carries" if n == 1 else f"{n:,} rows carry"


def zone_column_docs(cid: str, f: dict, *, second_third: bool = False, **extra) -> list[dict]:
    """`table:columns` for a zone collection: the shared text with this file's numbers in it."""
    rep = {
        "rows": f"{f['rows']:,}",
        "mrgid_eq": f"{f['mrgid_eq']:,}",
        "geoname_example": f"“{f['geoname_example']}”",
        "pol_types": counts_phrase(f["pol_types"]),
        "iso_ter1_null": f"{f['iso_ter1_null']:,}",
        "iso_sov1_null": f"{f['iso_sov1_null']:,}",
        "un_ter1_null": f"{f['un_ter1_null']:,}",
        "un_sov1_null": f"{f['un_sov1_null']:,}",
        "territory_classes": counts_phrase(f["territory_classes"]),
        "sovereign_n": f"{f['sovereign_n']:,}",
        "group_n": f"{f['group_n']:,}",
        "area_agreement": f["area_agreement"],
        "area_range": f"{f['area_min']:,} to {f['area_max']:,} km², median {f['area_median']:,.0f}",
        "vertex_note": (f"{f['vertex_sum']:,} vertices in all, median {f['vertex_median']:,.0f}, "
                        f"largest row {f['vertex_max']:,}."),
        "inside_n": f"{f['inside_n']:,}",
        "invalid_n": f"{f['invalid_n']:,}",
        "straddling_n": f"{f.get('straddling', 0):,}",
    }
    if second_third:
        rep.update({
            "territory2_n": f"{f['territory2_n']:,}", "sovereign2_n": f"{f['sovereign2_n']:,}",
            "territory3_n": f"{f['territory3_n']:,}", "sovereign3_n": f"{f['sovereign3_n']:,}",
            "claimant_counts": counts_phrase(f["claimant_counts"]),
        })
    rep.update(extra)
    out = []
    for name, typ, desc in zone_columns(cid, second_third=second_third):
        for k, v in rep.items():
            desc = desc.replace("{" + k + "}", str(v))
        if "{" in desc and "}" in desc:
            raise SystemExit(f"{cid}: unfilled placeholder in `{name}`: {desc[:200]}")
        out.append({"name": name, "type": typ, "description": desc})
    return out


# --- The held-publication notices ------------------------------------------------
def held_sentence() -> str:
    """One sentence for the STAC description. Kept short: the reader needs it first."""
    if PUBLISH_DATA:
        return ""
    return ("**Metadata only, for now: the GeoParquet, the subdivided companion and the "
            "PMTiles are built but not published.** Marine Regions is CC BY 4.0, which permits "
            "redistribution, but VLIZ asks users not to make its products downloadable "
            "elsewhere, and this catalog has not yet asked VLIZ whether it may publish a "
            f"subdivided, re-keyed derivative. Until there is an answer from {CONTACT}, download "
            f"the data from [Marine Regions]({DOWNLOADS}).")


def held_block(cid: str) -> str:
    """The README section. Says what exists, where, and what unblocks it."""
    if PUBLISH_DATA:
        return ""
    t = layer(cid)
    return f"""
## Why there is no download here

> **The data for this collection is built and held, not published.** This page carries
> the metadata, the column documentation, the map styles and the tested queries; it
> carries no GeoParquet and no PMTiles asset.

Marine Regions is [CC BY 4.0]({mc.entry(cid)['license_url']}), which permits
redistribution. But VLIZ asks, on the [disclaimer page]({DISCLAIMER}) and on every
download form, that users not redistribute:

> {REHOSTING_WORDS}

and the [WFS]({WFS}?service=WFS&version=2.0.0&request=GetCapabilities) carries
`AccessConstraints` {WFS_ACCESS_WORDS}. The request is not a licence condition — VLIZ
states that where its own provisions and the CC licence diverge, "the CC-license
provisions prevail" — but it is explicit, and this catalog honours it until VLIZ has
been asked.

So `tools/collections/build_{cid}.py` runs end to end and writes
`{cid}.parquet`, `{cid}-subdivided.parquet` and `{cid}.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from {CONTACT} to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of {t['product']}, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page]({DOWNLOADS}) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS]({WFS}) layer `{t['typename']}` — ask VLIZ first, per its
access constraint.
"""


def held_agents_block(cid: str, files: list[tuple[str, int, int | None]]) -> str:
    """The AGENTS.md counterpart: what an agent can and cannot fetch today."""
    if PUBLISH_DATA:
        return ""
    rows = "\n".join(f"| `{n}` | {b / 1e6:,.1f} MB | " + (f"{r:,}" if r is not None else "—") + " |"
                     for n, b, r in files)
    return f"""
## Read this first: the data is held, not published

This collection publishes **no data asset**. The files below exist in the build tree
(`staging/publish/{mc.coll_path(cid)}/`) and are ready to publish, but VLIZ asks that
its products not be made downloadable elsewhere and has not yet been asked about a
derivative, so nothing was uploaded (see [README](README.md) and
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1).

| Built file | Size | Rows |
|---|---:|---:|
{rows}

Consequence for an agent: the `{mc.PUBLIC_BASE}/{mc.coll_path(cid)}/...` URLs in the
recipes below **404 today**. They are the paths the data will have, and the recipes are
run at build time against the local staging copy, which is why they are known to work.
To run them now, clone the repository and run
`python3 tools/collections/build_{cid}.py`, then replace the URL prefix with your
`staging/publish` path. To get the data from the producer instead, use the
[Marine Regions downloads page]({DOWNLOADS}) or the WFS layer `{layer(cid)['typename']}`.
"""


# --- The builder tail ---------------------------------------------------------------
def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, bbox: list[float],
           temporal: tuple[str, str | None], row_count: int, parquet: Path, pmtiles: Path,
           extra_fields: dict | None = None, extra_links: list[dict] | None = None,
           related: list[str] | None = None,
           companion: tuple[Path, str, str, int] | None = None) -> None:
    """Write collection.json, README.md and AGENTS.md.

    Not `eunat.finish`: that one always attaches the GeoParquet and PMTiles as assets
    and renders a thumbnail from the staged data. While PUBLISH_DATA is False this
    passes `data_path=None` and `pmtiles_path=None`, so the collection carries the
    styles and the metadata and nothing a reader could download from this catalog.
    """
    links = list(extra_links or [])
    links.append({"rel": "license", "href": DISCLAIMER, "type": "text/html",
                  "title": "Marine Regions licence, terms of use and citation (VLIZ disclaimer)"})
    # The DOI `cite-as` link comes from the registry entry's own `links`, so it is not
    # repeated here.
    for other in related or []:
        links.append({"rel": "related", "href": mc.json_url(f"{mc.coll_path(other)}/collection.json"),
                      "type": "application/json", "title": mc.entry(other)["source_name"]})
    fields = {"maritime:source_layer": layer(cid)["typename"], **(extra_fields or {})}
    if not PUBLISH_DATA:
        fields["maritime:data_held"] = True
        fields["maritime:data_held_note"] = (
            "Built but not published: VLIZ asks that Marine Regions products not be made "
            f"downloadable elsewhere, and permission for a derivative has not been requested yet "
            f"({CONTACT}). See the README and docs/HANDOFF.md open decision 1.")
        fields["maritime:held_row_count"] = row_count
    kw = list(keywords)
    if not PUBLISH_DATA and "data-held" not in kw:
        kw.append("data-held")
    extra_assets = None
    if companion and PUBLISH_DATA:
        path, title, desc, rows = companion
        key, asset = mc.data_asset(path, title, row_count=rows, description=desc,
                                   key="subdivided")
        extra_assets = {key: asset}
    mc.write_collection(
        collection_id=cid, title=title, description=description, keywords=kw, bbox=bbox,
        temporal=temporal, row_count=row_count if PUBLISH_DATA else None, columns=columns,
        data_path=parquet if PUBLISH_DATA else None,
        data_title=f"{title}, GeoParquet" if PUBLISH_DATA else None,
        pmtiles_path=pmtiles if PUBLISH_DATA else None,
        pmtiles_title=f"{title}, PMTiles (layer: {cid})" if PUBLISH_DATA else None,
        styles=styles_meta, extra_links=links, extra_fields=fields, extra_assets=extra_assets,
        primary_geometry="geometry" if PUBLISH_DATA else None)
    mc.write_readme(cid, load_spatial(readme))
    (mc.catalog_dir(cid) / "AGENTS.md").write_text(load_spatial(agents))
    mc.log(cid, f"done: {mc.browser_url(mc.coll_path(cid) + '/collection.json')}")


_SQL_FENCE = re.compile(r"```sql\n(.*?)```", re.S)


def load_spatial(text: str) -> str:
    """Prepend `INSTALL spatial; LOAD spatial;` to every SQL fence that needs it.

    A reader pastes one fence into a fresh DuckDB, and tests/test_queries.py runs each
    fence in a fresh connection, so a spatial recipe that does not load the extension
    fails for both. This is done once here instead of in every recipe, so the recipes
    stay readable in the builder source.
    """
    def fix(m: re.Match) -> str:
        body = m.group(1)
        if "ST_" not in body and "st_" not in body:
            return m.group(0)
        if "LOAD spatial" in body:
            return m.group(0)
        return "```sql\nINSTALL spatial; LOAD spatial;\n" + body + "```"
    return _SQL_FENCE.sub(fix, text)


def further_reading(cid: str, *, line_types: bool = False) -> str:
    rows = [
        f"- [Marine Regions downloads]({DOWNLOADS}) — the producer's own files, and the form",
        f"- [Maritime Boundaries methodology]({METHODOLOGY}) — baselines, median lines, "
        "connection lines, and how each zone is computed",
        f"- [Attribute table]({DICT_ATTR}) — the data dictionary every column description cites",
        f"- [Licence, terms of use and citation]({DISCLAIMER})",
        "- [MRGID in the Marine Regions gazetteer](https://www.marineregions.org/mrgid.php)",
        "- [UNCLOS, the full text](https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_e.pdf)",
        "- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/marine-regions.md)",
    ]
    if line_types:
        rows.insert(3, f"- [Line types]({DICT_LINE}) — all 15 values of `line_type`, defined by VLIZ")
    return "\n".join(rows)


def fix_upstream() -> str:
    return (f"""## Fixing the data

Corrections go to the producer, not to this catalog. VLIZ takes them at
[{CONTACT}](mailto:{CONTACT}) and on its public issue tracker,
[vlizBE/marineregions-issues]({ISSUES}). VLIZ also asks: "If Marine Regions' data is used
for a publication or product, we kindly request to inform us."
""")


def zone_siblings_md(cid: str) -> str:
    """The "which of these five do I want" paragraph, written from the reader's side."""
    names = {
        "marineregions-internal-waters": "[internal waters](../marineregions-internal-waters/README.md)",
        "marineregions-archipelagic-waters": "[archipelagic waters](../marineregions-archipelagic-waters/README.md)",
        "marineregions-territorial-sea-12nm": "[territorial sea, 12 NM](../marineregions-territorial-sea-12nm/README.md)",
        "marineregions-contiguous-zone-24nm": "[contiguous zone, 24 NM](../marineregions-contiguous-zone-24nm/README.md)",
        "marineregions-eez": "[EEZ, 200 NM](../marineregions-eez/README.md)",
        "marineregions-high-seas": "[high seas](../marineregions-high-seas/README.md)",
    }
    order = ["marineregions-internal-waters", "marineregions-archipelagic-waters",
             "marineregions-territorial-sea-12nm", "marineregions-contiguous-zone-24nm",
             "marineregions-eez", "marineregions-high-seas"]
    chain = " → ".join("**this collection**" if k == cid else names[k] for k in order)
    return (f"""## Where this sits among the six

Innermost to outermost: {chain}.

The zones **nest**: {EEZ_DEVIATION} A position in internal waters is therefore inside the
territorial sea, the contiguous zone and the EEZ polygon as well. Label from the
innermost match outwards ({PRECEDENCE}); do not treat a match in any one of these
collections as exclusive. The lines between the polygons are
[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md), and
[derived/maritime-zones-lookup](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)
is the flat precedence-resolved table this catalog will build from all six.
""")


def style_tail(cid: str) -> str:
    """One sentence every style description can end with, naming the family."""
    return f"Indigo family, {layer(cid)['wfs_title'].split('(')[0].strip().lower()} position."


def tile_note(stats: dict) -> str:
    return (f"z{stats['zmin']}-{stats['zmax']}, largest tile {stats['max_tile_bytes']:,} B, "
            f"z0 {stats['z0_bytes']:,} B")


def dump_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
