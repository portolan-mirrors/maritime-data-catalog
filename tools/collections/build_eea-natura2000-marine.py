#!/usr/bin/env python3
"""Build the `protected-areas/eea-natura2000-marine` collection end to end.

    python tools/collections/build_eea-natura2000-marine.py [--refresh] [--skip-tiles]

The spatial data is the European Environment Agency's Natura 2000 end-2024 release. The EEA's
own download hosts (`sdi.eea.europa.eu`, `discomap.eea.europa.eu`) returned HTTP 503 across the
whole host on 2026-12-03 and again on 2026-12-04, so this builder reads the same release through
EMODnet Human Activities, which republishes it as a marine-and-coastal subset with the EEA's
marine-area percentage and Cogea's coastline calculation attached. The EMODnet metadata record
identifies the release as `EMODnet_HA_Environment_Natura2000_end2024_20260206`.

Writes

  staging/publish/protected-areas/eea-natura2000-marine/eea-natura2000-marine.{parquet,pmtiles}
  staging/publish/protected-areas/eea-natura2000-marine/eea-natura2000-marine-subdivided.parquet
  catalog/protected-areas/eea-natura2000-marine/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import emodnet_ha as eha  # noqa: E402
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402
import protectedareas as pa  # noqa: E402
from fisheries_subdivide import MAX_VERTICES  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, entry, log as _log, match, publish_dir, step,
    style_doc, write_style_files,
)

ID = "eea-natura2000-marine"
LAYER = "natura2000areas"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
SUBDIV = OUT / f"{ID}-subdivided.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)

RECORD_ID = "ac911c34-1692-4642-a031-87bcb5822158"
RECORD = f"https://emodnet.ec.europa.eu/geonetwork/emodnet/api/records/{RECORD_ID}"
RECORD_PAGE = ("https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/"
               + RECORD_ID)
RELEASE_ID = "EMODnet_HA_Environment_Natura2000_end2024_20260206"
EEA_NATURA = "https://www.eea.europa.eu/en/datahub"
EEA_LEGAL = "https://www.eea.europa.eu/en/legal-notice"
EEA_COASTLINE = "https://www.eea.europa.eu/data-and-maps/data/eea-coastline-for-analysis-2"
HABITATS = ("http://ec.europa.eu/environment/nature/legislation/habitatsdirective/"
            "index_en.htm")
BIRDS = "http://ec.europa.eu/environment/nature/legislation/birdsdirective/index_en.htm"
N2K = "https://ec.europa.eu/environment/nature/natura2000/index_en.htm"
VIEWER = "https://natura2000.eea.europa.eu/"
ATTRIBUTION = ("Natura 2000 spatial data: European Environment Agency (data reported by EU "
               "Member States to DG Environment). Marine and coastal subset and marine/coastal "
               "calculation: Cogea Srl for EMODnet Human Activities.")

# ISO 3166-1 alpha-2 to alpha-3 for the 22 EU Member States that have marine Natura 2000 sites
# in this release. Written out rather than looked up so the mapping is auditable; the source's
# `ms` column uses the ISO alpha-2 codes (Greece as GR, not the EU's EL).
ISO3 = {
    "BE": "BEL", "BG": "BGR", "CY": "CYP", "DE": "DEU", "DK": "DNK", "EE": "EST",
    "ES": "ESP", "FI": "FIN", "FR": "FRA", "GR": "GRC", "HR": "HRV", "IE": "IRL",
    "IT": "ITA", "LT": "LTU", "LV": "LVA", "MT": "MLT", "NL": "NLD", "PL": "POL",
    "PT": "PRT", "RO": "ROU", "SE": "SWE", "SI": "SVN",
}

DIRECTIVE_NAME = {
    HABITATS: "Habitats Directive 92/43/EEC",
    BIRDS: "Birds Directive 2009/147/EC",
    "http://ec.europa.eu/environment/nature/natura2000/sites/index_en.htm":
        "both directives (the site is designated under each)",
}


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------
COLUMNS = [
    ("site_code", "string",
     f"Source column `SITECODE`. The Natura 2000 site code reported by the Member State, for "
     f"example `SE0430147` or `ITA010001`: the two-letter country code and a national serial. "
     f"Unique across this release (verified at build time) and the key every other Natura 2000 "
     f"dataset joins on, including the EEA's own Standard Data Forms at "
     f"[the Natura 2000 viewer]({VIEWER})."),
    ("site_name", "string",
     "Source column `SITENAME`. The site's name in the Member State's own language and script, "
     "as reported, for example 'Jonstorp-Vegeåns mynning'. Not unique and not transliterated: "
     "use `site_code` as the key."),
    ("country", "string",
     "Source column `COUNTRY`. The Member State's name in English, as EMODnet spells it."),
    ("country_code", "string",
     "Source column `MS`. The Member State's ISO 3166-1 alpha-2 code (`SE`, `IT`, `GR`, ...). "
     "22 codes occur; counts are in the README. The United Kingdom is absent: it left the EU on "
     "2020-01-31 and, as the producer's own abstract puts it, \"ceased to be part of the EEA's "
     "institutional networks and governance\"."),
    ("iso3", "string",
     "Derived. The ISO 3166-1 alpha-3 code for `country_code`, from the table in this "
     "collection's builder, so the collection joins to the rest of this catalog and to an AIS "
     "flag state on one column name. The build fails if a country code is not in the table."),
    ("site_type", "string",
     f"Source column `SITETYPE`. The Natura 2000 site type as the EEA codes it: `A` a Special "
     f"Protection Area under the [Birds Directive]({BIRDS}), `B` a Site of Community Importance "
     f"or Special Area of Conservation under the [Habitats Directive]({HABITATS}), `C` a site "
     f"that is both. Decoded in `site_type_desc`. Counts are in the README."),
    ("site_type_desc", "string",
     "Source column `SITEDESC`: the producer's own decoding of `site_type`, one of "
     "`SPA (Special Protection Areas)`, `SCI (Special Conservation Interest)` or "
     "`Both SPA and SCI`. Carried through rather than re-worded, so the pair is the producer's "
     "own code list and not this catalog's reading of it."),
    ("directive_url", "string",
     f"Source column `DIRECTIVE`. The producer's link to the directive the site is designated "
     f"under, which is a third encoding of `site_type`. Decoded in `directive`. Note the URLs "
     f"are the producer's and are `http://`; the current pages are at "
     f"[Natura 2000]({N2K})."),
    ("directive", "string",
     f"Derived from `directive_url`, with the mapping written out in this collection's builder: "
     f"`Birds Directive 2009/147/EC`, `Habitats Directive 92/43/EEC`, or `both directives (the "
     f"site is designated under each)`. Use this rather than parsing the URL. The directive "
     f"texts are at [the Habitats Directive]({HABITATS}) and "
     f"[the Birds Directive]({BIRDS})."),
    ("source_area_ha", "double",
     "Source column `AREA_HA`. The site's total area in hectares as reported by the Member "
     "State, land and sea together. Kept beside the derived `area_km2` so a reader can compare "
     "the reported figure with a measurement of the published boundary; the README says how far "
     "apart they run."),
    ("marine_area_percent", "double",
     "Source column `MAR_PERC`. The share of the site that is marine, 0 to 100, as calculated "
     "by the EEA. This is the column that makes the collection a marine subset, and it is `0` on "
     "a large minority of rows: see `is_marine_or_coastal` and the README's \"What the marine "
     "filter is\" section. A site at `0` is included for its coastline proximity, without any "
     "marine area of its own."),
    ("is_marine_or_coastal", "boolean",
     f"Source column `COAST_MAR`, as a boolean. True on every row, because this layer is "
     f"the subset EMODnet selected with it. The producer's own definition, verbatim from the "
     f"lineage statement in the [EMODnet metadata record]({RECORD_PAGE}): \"Marine and coastal "
     f"areas are (i) the ones with a marine area percentage higher than 0 (as reported by the "
     f"EEA) and (ii) the ones that, ev[en if not identified as marine by the EEA], intersect the "
     f"coastline or that are within a distance of 1 km from the coastline (using a 1 km inner "
     f"buffer), as by Cogea's calculation. In both cases the COAST_MAR field value=1.\" The "
     f"coastline used is the [EEA coastline for analysis]({EEA_COASTLINE}). The column is kept "
     f"so the constant is visible in the data instead of only implied."),
    ("release_date", "date",
     "Source column `RELEASE_DA`. The date of the EEA release in which this site's record last "
     "changed: a per-site vintage, recorded separately from the vintage of the dataset as a "
     "whole. The range and the null count are in the README, and they are the honest answer to "
     "\"how current is this site\"."),
    ("date_spa", "date",
     f"Source column `DATE_SPA`. The date the site was classified as a Special Protection Area "
     f"under the [Birds Directive]({BIRDS}), where it has been. Null on the sites that are not "
     f"SPAs and on SPAs whose date the Member State has not reported."),
    ("date_sci", "date",
     f"Source column `DATE_SCI`. The date the site was confirmed as a Site of Community "
     f"Importance under the [Habitats Directive]({HABITATS}), where it has been."),
    ("date_sac", "date",
     "Source column `DATE_SAC`. The date the site was designated a Special Area of "
     "Conservation, the step after SCI, by which the Member State must have put conservation "
     "measures in place. A site with a `date_sci` but no `date_sac` has been recognised but not "
     "yet designated; the counts are in the README."),
    *pa.DERIVED_COLUMNS,
]

RENAME = {
    "sitecode": "site_code", "sitename": "site_name", "country": "country",
    "ms": "country_code", "sitetype": "site_type", "sitedesc": "site_type_desc",
    "directive": "directive_url", "area_ha": "source_area_ha",
    "mar_perc": "marine_area_percent", "coast_mar": "is_marine_or_coastal",
    "release_da": "release_date", "date_spa": "date_spa", "date_sci": "date_sci",
    "date_sac": "date_sac",
}
# Dropped on purpose: `shape_leng` and `shape_area` are the producer's planar measures in
# squared and linear degrees, which are not a length or an area anywhere on earth. They are
# replaced by `perimeter_km` and `area_km2`, measured here on the WGS 84 ellipsoid. The WFS
# feature id is a row identifier in the service, not in the data: `emodnet_ha.read_layer`
# already keeps it as `_fid` (dropped alongside `_layer` in `build_parquet`), and GDAL's
# GeoJSON driver separately promotes the same id into a plain `id` column, which is dropped
# here as a duplicate.
DROPPED = ["shape_leng", "shape_area", "id"]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build_parquet() -> dict:
    import geopandas as gpd
    import pandas as pd
    import shapely

    mc.download(eha.CAPABILITIES, mc.source_dir(ID) / "capabilities.xml", force=ARGS.refresh)
    mc.download(RECORD, mc.source_dir(ID) / "emodnet-metadata.xml", force=ARGS.refresh)
    g = eha.read_layer(ID, LAYER, force=ARGS.refresh)
    log(f"read {len(g)} marine and coastal Natura 2000 polygons")
    unexpected = [c for c in g.columns
                  if c != "geometry" and not c.startswith("_")
                  and c not in RENAME and c not in DROPPED]
    if unexpected:
        raise SystemExit(f"{ID}: the service returned undocumented columns {unexpected}")
    g = g.drop(columns=[c for c in DROPPED + ["_fid", "_layer"] if c in g.columns])
    g = g.rename(columns=RENAME)

    for c in ("site_code", "site_name", "country", "country_code", "site_type",
              "site_type_desc", "directive_url"):
        g[c] = g[c].map(lambda v: v.strip() if isinstance(v, str) else None)
        g[c] = g[c].replace("", None)
    unmapped = sorted({c for c in g.country_code.dropna() if c not in ISO3})
    if unmapped:
        raise SystemExit(f"{ID}: country codes with no ISO 3166-1 alpha-3 mapping: {unmapped}")
    g["iso3"] = g.country_code.map(ISO3)
    unmapped = sorted({d for d in g.directive_url.dropna() if d not in DIRECTIVE_NAME})
    if unmapped:
        raise SystemExit(f"{ID}: directive URLs with no mapping: {unmapped}")
    g["directive"] = g.directive_url.map(DIRECTIVE_NAME)
    for c in ("source_area_ha", "marine_area_percent"):
        g[c] = pd.to_numeric(g[c], errors="coerce").astype("Float64")
    g["is_marine_or_coastal"] = (pd.to_numeric(g.is_marine_or_coastal, errors="coerce") == 1)
    g["is_marine_or_coastal"] = g.is_marine_or_coastal.astype("boolean")
    for c in ("release_date", "date_spa", "date_sci", "date_sac"):
        g[c] = pd.to_datetime(g[c], errors="coerce", utc=True).dt.date

    if g.site_code.duplicated().any():
        dups = sorted(g.site_code[g.site_code.duplicated()].unique())
        raise SystemExit(f"{ID}: site_code is not unique: {dups[:10]}")

    g["geometry"] = [None if x is None else shapely.make_valid(x) for x in g.geometry]
    g, cut = pa.split_antimeridian(g)
    log(f"antimeridian: {cut} polygon(s) spanned more than 180 degrees and were cut")
    bad = sum(1 for x in g.geometry if x is not None and not x.is_valid)
    if bad:
        raise SystemExit(f"{ID}: {bad} invalid geometries after make_valid")

    g = pa.add_derived(g)
    g = gpd.GeoDataFrame(g[[n for n, _, _ in COLUMNS] + ["geometry"]],
                         geometry="geometry", crs=4326)
    out = pa.write_parquet(ID, g, COLUMNS, PARQUET)
    out["cut"] = cut
    eunat.check_columns(PARQUET, [n for n, _, _ in COLUMNS] + ["geometry", "bbox"])
    return out


SUBDIV_KEYS = ["site_code", "site_name", "country", "country_code", "iso3", "site_type",
               "site_type_desc", "directive", "marine_area_percent", "area_km2"]

TILE_PROPS = ["site_code", "site_name", "country", "country_code", "iso3", "site_type",
              "site_type_desc", "directive", "marine_area_percent", "source_area_ha",
              "area_km2"]


def build_tiles(f) -> dict:
    return pa.poly_tiles(
        ID, PARQUET, PMTILES,
        name="Marine and coastal Natura 2000 sites",
        description=(f"{f['n']:,} Natura 2000 sites with a marine area or within 1 km of the "
                     f"coast, from the EEA's end-2024 release as republished by EMODnet Human "
                     f"Activities"),
        attribution=ATTRIBUTION, include=TILE_PROPS)


# ---------------------------------------------------------------------------
# Styles: the bright emerald end of the protected-areas green family
# ---------------------------------------------------------------------------
# `noaa-mpa-inventory` holds the dark forest end of the same family, so these sit lighter and
# yellower and the two collections stay apart in a card grid.
TYPE_COLORS = [("A", "#5aa83a"), ("B", "#116b4a"), ("C", "#9fd468")]
DIRECTIVE_COLORS = [
    ("Birds Directive 2009/147/EC", "#5aa83a"),
    ("Habitats Directive 92/43/EEC", "#116b4a"),
    ("both directives (the site is designated under each)", "#9fd468"),
]
COUNTRY_COLORS = [("SE", "#0d4a2e"), ("IT", "#2f8f4e"), ("ES", "#8cc63f"), ("HR", "#4fae8a"),
                  ("FR", "#1b6b3a"), ("IE", "#78c98a"), ("FI", "#145f52"), ("GR", "#a8dd7b"),
                  ("DK", "#3d9a63"), ("DE", "#6f8f2a")]
MARINE_BANDS = [(1, "#eaf6e2"), (10, "#b9dfa0"), (50, "#78c98a"), (90, "#2f8f4e"),
                (100, "#0d4a2e")]
AREA_BANDS = [(1, "#eaf6e2"), (10, "#b9dfa0"), (100, "#78c98a"), (1000, "#2f8f4e"),
              (10000, "#0d4a2e")]


def write_styles() -> None:
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    def branches(column, pairs):
        pa.verify_match_branches(PARQUET, column, [k for k, _ in pairs])
        return pairs

    s = {
        "site-type.json": doc(
            "Marine Natura 2000 sites by site type",
            P(ID, match("site_type", branches("site_type", TYPE_COLORS)),
              layer_id="type", opacity=0.8)),
        "directive.json": doc(
            "Marine Natura 2000 sites by the directive they are designated under",
            P(ID, match("directive", branches("directive", DIRECTIVE_COLORS)),
              layer_id="directive", opacity=0.8)),
        "country.json": doc(
            "Marine Natura 2000 sites by Member State",
            P(ID, match("country_code", branches("country_code", COUNTRY_COLORS),
                        fallback="#b3b9ab"), layer_id="country", opacity=0.8)),
        "marine-share.json": doc(
            "Marine Natura 2000 sites by how much of the site is sea",
            P(ID, step("marine_area_percent", "#f4f0e2", MARINE_BANDS),
              layer_id="marine", opacity=0.8)),
        "area-size.json": doc(
            "Marine Natura 2000 sites by area",
            P(ID, step("area_km2", "#f7fbf2", AREA_BANDS), layer_id="area", opacity=0.8)),
        "monochrome.json": doc(
            "Marine Natura 2000 sites, single colour",
            P(ID, "#2f8f4e", layer_id="all", opacity=0.7)),
    }
    write_style_files(CDIR, s)


STYLES_META = [
    {"file": "site-type.json", "default": True, "title": "Natura 2000 site type",
     "description": "Colour by the EEA's `site_type` code: grass green for `A` (Special "
                    "Protection Areas, Birds Directive), deep green for `B` (Sites of Community "
                    "Importance and Special Areas of Conservation, Habitats Directive), light "
                    "green for `C` (both). The network's own structure, and the first thing to "
                    "know about a site."},
    {"file": "directive.json", "default": False, "title": "Directive",
     "description": "The same three classes, named by the legal directive instead of the code: "
                    "Birds Directive, Habitats Directive, or both. Use this legend when the "
                    "audience does not know the A/B/C codes."},
    {"file": "country.json", "default": False, "title": "Member State",
     "description": "The ten Member States with the most marine sites each take a swatch and "
                    "the other twelve share grey, so the legend stays readable. Shows how "
                    "unevenly the marine network is distributed: Sweden alone holds about a "
                    "fifth of the sites."},
    {"file": "marine-share.json", "default": False, "title": "Share of the site that is sea",
     "description": "Stepped green by `marine_area_percent`: 0 (a coastal site with no marine "
                    "area, included for its proximity to the coastline), then 1-9%, 10-49%, "
                    "50-89%, 90-99% and 100%. Worth reading before joining vessel positions: "
                    "the palest band is land."},
    {"file": "area-size.json", "default": False, "title": "Area of the site",
     "description": "Stepped green by geodesic area in square kilometres: under 1, 1-10, "
                    "10-100, 100-1,000, 1,000-10,000 and over 10,000. Separates a one-islet "
                    "bird site from the large offshore Habitats Directive sites in the Baltic "
                    "and the Bay of Biscay."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every site in one green: a plain overlay to put under a vessel track or a "
                    "traffic-density raster. No legend, by design."},
]


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------
def facts(sub: dict) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = pa.common_facts(PARQUET)
    f["sub"] = sub
    f["by_type"] = q(f"""SELECT site_type, any_value(site_type_desc), count(*),
                                round(sum(area_km2), 1), round(median(area_km2), 2)
                         FROM '{p}' GROUP BY 1 ORDER BY 3 DESC""")
    f["by_country"] = q(f"""SELECT country_code, any_value(country), any_value(iso3), count(*),
                                   round(sum(area_km2), 1),
                                   round(sum(area_km2 * marine_area_percent / 100), 1)
                            FROM '{p}' GROUP BY 1 ORDER BY 4 DESC""")
    f["by_marine"] = q(f"""SELECT CASE WHEN marine_area_percent = 0 THEN '0 (coastal only)'
                                       WHEN marine_area_percent < 10 THEN '1-9'
                                       WHEN marine_area_percent < 50 THEN '10-49'
                                       WHEN marine_area_percent < 90 THEN '50-89'
                                       WHEN marine_area_percent < 100 THEN '90-99'
                                       ELSE '100' END AS band,
                                  count(*), round(sum(area_km2), 1)
                           FROM '{p}' GROUP BY 1
                           ORDER BY min(marine_area_percent)""")
    f["biggest"] = q(f"""SELECT site_name, country_code, site_type, round(area_km2, 1),
                                marine_area_percent, vertex_count
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 8""")
    f["marine"] = q(f"""SELECT count(*) FILTER (WHERE marine_area_percent = 0),
                               count(*) FILTER (WHERE marine_area_percent = 100),
                               round(sum(area_km2 * marine_area_percent / 100), 1),
                               count(*) FILTER (WHERE is_marine_or_coastal)
                        FROM '{p}'""")[0]
    f["dates"] = q(f"""SELECT min(release_date), max(release_date), count(release_date),
                              count(date_spa), count(date_sci), count(date_sac),
                              count(*) FILTER (WHERE date_sci IS NOT NULL
                                                 AND date_sac IS NULL)
                       FROM '{p}'""")[0]
    f["spans"] = q(f"""SELECT min(date_spa), max(date_spa), min(date_sci), max(date_sci),
                              min(date_sac), max(date_sac) FROM '{p}'""")[0]
    f["release_bands"] = q(f"""SELECT coalesce(CAST(year(release_date) AS VARCHAR), '(null)'),
                                      count(*)
                               FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    f["area_gap"] = q(f"""SELECT round(max(abs(area_km2 - source_area_ha / 100)), 1),
                                 count(*) FILTER (WHERE abs(area_km2 - source_area_ha / 100)
                                                        > 0.05 * source_area_ha / 100)
                          FROM '{p}' WHERE source_area_ha > 0""")[0]
    f["heavy"] = q(f"""SELECT count(*) FILTER (WHERE vertex_count > 10000),
                              count(*) FILTER (WHERE vertex_count > 100000)
                       FROM '{p}'""")[0]
    f["countries"] = q(f"SELECT count(DISTINCT country_code) FROM '{p}'")[0][0]
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} [Natura 2000]({N2K}) sites with a marine area or lying within a kilometre "
        f"of the coast, across {f['countries']} EU Member States: the marine and coastal subset "
        f"of the European Environment Agency's end-2024 release. Natura 2000 is the EU's "
        f"protected-area network: Special Protection Areas designated under the "
        f"[Birds Directive]({BIRDS}) and Sites of Community Importance and Special Areas of "
        f"Conservation under the [Habitats Directive]({HABITATS}). Each row carries the site "
        f"code the rest of the Natura 2000 world joins on (`site_code`), the site type "
        f"(`site_type`, A/B/C, decoded), the Member State, the share of the site that is sea "
        f"(`marine_area_percent`) and the designation dates. The join this exists for is \"is "
        f"this vessel inside a European protected site, under which directive, and how much of "
        f"that site is actually sea\". {f['marine'][0]:,} sites have no marine area at all "
        f"and are included for their coastline proximity, so a match should be filtered on "
        f"`marine_area_percent` before it is treated as an at-sea event. The collection carries "
        f"no information on what any site permits, because Natura 2000 measures are national "
        f"and are not in this dataset. Geometry is CRS84, with a `{SUBDIV.name}` companion for "
        f"point-in-polygon joins. See the [agent guide](AGENTS.md) for the recipes and the "
        f"quirks. "
        f"[EMODnet metadata record]({RECORD_PAGE}) · [EEA Datahub]({EEA_NATURA}) · "
        f"[Natura 2000 viewer]({VIEWER}) · [licence]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    return f"""
{description(f)}

## What a row is

One row per Natura 2000 site in the marine and coastal subset: one site code, one boundary, one
set of reported attributes. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the
tiles. They cover {f['area'][3]:,.1f} km² in total, from {f['area'][0]} km² to
{f['area'][2]:,.1f} km² (median {f['area'][1]} km²), of which about {f['marine'][2]:,.1f} km² is
sea by the EEA's own `marine_area_percent`. {f['parts'][1]:,} rows are multi-part polygons, the
largest with {f['parts'][0]} parts.

The whole layer is {f['verts'][3]:,} vertices, because these are coastline-following boundaries:
{f['heavy'][0]:,} sites carry more than 10,000 and the heaviest {f['verts'][0]:,}. That is why
this collection publishes the `{SUBDIV.name}` companion described under Files: it cuts the
same polygons into {f['sub']['rows']:,} parts of at most {MAX_VERTICES} vertices, so a
point-in-polygon join reads kilobytes instead of megabytes.

## Where this release comes from, and why not from the EEA directly

The spatial data is the EEA's. This mirror reads it through [EMODnet Human
Activities](https://emodnet.ec.europa.eu/), which republishes the EEA release as a
marine-and-coastal subset with the EEA's marine-area percentage and its own coastline
calculation attached. The EMODnet metadata record identifies the release as `{RELEASE_ID}`,
the EEA's end-2024 release, processed by Cogea on 2026-02-06
([metadata record]({RECORD_PAGE})).

The EEA's own download hosts, `sdi.eea.europa.eu` and `discomap.eea.europa.eu`, returned
HTTP 503 with a "Temporary disruption
to European Environment Agency online services" page for every request on both 2026-12-03 and
2026-12-04, including the dataset's catalogue record and the `webdav/datastore/public` file paths.
The EEA's `www` host was up but its Datahub item pages read their metadata from the failing host.
When the EEA services return, this collection should be rebuilt from the EEA release directly and
the two row counts compared; until then the EMODnet republication is the only readable copy, and
it carries the marine filter this collection needs anyway.

EMODnet's abstract for the layer: "The dataset on Natura 2000 sites was created in 2014 by Cogea
for the European Marine Observation and Data Network. It is entirely based on spatial data from
the European Environmental Agency (EEA), plus selected EEA tabular data added as feature
attributes, as well as the Cogea's calculation of marine and coastal location of features."
([metadata record]({RECORD_PAGE}))

## What the marine filter is

This is the producer's own definition, quoted from the record's lineage statement: "Marine and
coastal areas are (i) the ones with a marine area percentage higher than 0 (as reported by the
EEA) and (ii) the ones that, ev[en if not identified as marine by the EEA], intersect the
coastline or that are within a distance of 1 km from the coastline (using a 1 km inner buffer),
as by Cogea's calculation. In both cases the COAST_MAR field value=1." The coastline is the
[EEA coastline for analysis]({EEA_COASTLINE}) for continental areas and Eurostat GISCO country
boundaries for the overseas entities.

`is_marine_or_coastal` is true on all {f['marine'][3]:,} rows, since it is the producer's own
selection filter. The informative column is `marine_area_percent`:

{pa.table(f['by_marine'], ('`marine_area_percent`', 'Sites', 'Total km²'))}

{f['marine'][0]:,} sites are at 0%: dunes, lagoon shores, coastal heath and cliff-top bird
sites that the EEA does not count as marine at all. {f['marine'][1]:,} sites are wholly marine.
This collection does not clip any site to the coastline, so a coastal site's polygon includes
its land.

## What is in the data

By site type, which is also the directive the site is designated under:

{pa.table(f['by_type'], ('`site_type`', '`site_type_desc`', 'Sites', 'Total km²', 'Median km²'))}

By Member State. The "marine km²" column is the area weighted by `marine_area_percent`, so it is
an estimate from the producer's percentage rather than a measured sea area:

{pa.table(f['by_country'], ('`country_code`', 'Country', '`iso3`', 'Sites', 'Total km²',
                            'Marine km² (est.)'))}

The largest sites:

{pa.table(f['biggest'], ('`site_name`', 'MS', 'Type', 'km²', '% marine', 'Vertices'))}

## Vintage recorded per site

`release_date` records the EEA release in which each site's record last changed. Because it is
recorded per site, this collection has many vintages, one per site, instead of a single release
date for the whole dataset. The recorded dates run
{f['dates'][0]:%Y-%m-%d} to {f['dates'][1]:%Y-%m-%d} over {f['dates'][2]:,} sites, with
{f['n'] - f['dates'][2]:,} sites carrying no release date at all:

{pa.table(f['release_bands'], ('Year of `release_date`', 'Sites'))}

A 2012 release date means the Member State has not revised that site's record since 2012. It
says nothing about the current accuracy of the boundary or attributes. The EEA's own cadence,
verbatim from the record: "Member States update Natura 2000 spatial data continuously. The EEA
integrates and validates the data, producing one release almost once a year."

Designation dates: {f['dates'][3]:,} sites carry a `date_spa`
({f['spans'][0]:%Y-%m-%d} to {f['spans'][1]:%Y-%m-%d}), {f['dates'][4]:,} a `date_sci`
({f['spans'][2]:%Y-%m-%d} to {f['spans'][3]:%Y-%m-%d}) and {f['dates'][5]:,} a `date_sac`
({f['spans'][4]:%Y-%m-%d} to {f['spans'][5]:%Y-%m-%d}). {f['dates'][6]:,} sites have a
`date_sci` but no `date_sac`: recognised as of Community importance but not yet designated a
Special Area of Conservation, which is the step at which the Member State must have conservation
measures in place.

## Quirks and caveats

- No United Kingdom. The UK left the EU on 2020-01-31 and its sites are not in the EEA
  network any more. UK marine protected areas require a national source; this collection stops
  at the Channel.
- No rules, anywhere in this dataset. Natura 2000 does not itself prohibit fishing,
  anchoring or transit; each Member State implements conservation measures site by site, and
  none of them are in this data. A vessel inside one of these polygons is inside a designated
  site. Whether that site carries any restriction is decided by national conservation measures,
  which are not part of this dataset. For a dataset that does carry regulations, see the
  related collections below.
- Coastal sites include their land, as noted above. A join should filter on
  `marine_area_percent > 0` at minimum.
- The reported area and the measured area differ. `source_area_ha / 100` is the Member
  State's reported figure in km² and `area_km2` is measured here from the published boundary.
  They disagree by up to {f['area_gap'][0]:,} km², and {f['area_gap'][1]:,} sites differ by more
  than 5%; reported areas are often from an earlier boundary version.
- `site_name` is in the Member State's own language and script and is not transliterated.
- Three columns say the same thing in three vocabularies: `site_type` (A/B/C),
  `site_type_desc` (the producer's words) and `directive`/`directive_url`. They agree on every
  row in this release, which the build checks.
- Null geometry: none. Invalid geometry: none after `shapely.make_valid`. No site spans more
  than 180 degrees of longitude.
- The producer's `shape_leng` and `shape_area` columns are not published here: they are planar
  measures in degrees, which are not a length or an area. Use `perimeter_km` and `area_km2`.

## Where to fix the data

A wrong boundary or a wrong attribute belongs with the Member State that reported it, through
the EEA: [eea.enquiries@eea.europa.eu](mailto:eea.enquiries@eea.europa.eu), or DG Environment at
[nature@ec.europa.eu](mailto:nature@ec.europa.eu). A problem with the marine subsetting or with
EMODnet's republication belongs with EMODnet Human Activities via the
[metadata record]({RECORD_PAGE}). Neither producer endorses this mirror.

## Further reading

- [Natura 2000]({N2K}): the network, at DG Environment
- [Natura 2000 viewer]({VIEWER}): the EEA's own map, and the Standard Data Form for each
  `site_code`
- [Habitats Directive 92/43/EEC]({HABITATS}) and [Birds Directive 2009/147/EC]({BIRDS})
- [EMODnet Human Activities metadata record]({RECORD_PAGE}): the abstract, lineage and licence
  this collection quotes
- [EEA Datahub]({EEA_NATURA}) and [EEA legal notice]({EEA_LEGAL})
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/protected-areas.md),
  section "Natura 2000 (EEA), marine sites"
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    sub = f"{PUBLIC_BASE}/{coll_path(ID)}/{SUBDIV.name}"
    return f"""# Agent guide: marine and coastal Natura 2000 sites

Polygons, one per Natura 2000 site in the marine and coastal subset ({f['n']:,} rows, all with
geometry, all tiled). GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84, a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0; attribute both the EEA and EMODnet (see the README).

Data: `{url}`
Subdivided companion ({f['sub']['rows']:,} parts, at most {MAX_VERTICES} vertices each): `{sub}`

## Keys

| Column | Use |
|---|---|
| `site_code` | The Natura 2000 site code (`SE0430147`). Unique over all {f['n']:,} rows: the primary key, and the key the EEA's Standard Data Forms, the Natura 2000 viewer and every national dataset use. |
| `country_code` / `iso3` | ISO 3166-1 alpha-2 and alpha-3 of the Member State. {f['countries']} states; no `GBR`. |
| `site_type` | `A` SPA, `B` SCI/SAC, `C` both. `site_type_desc` and `directive` are the same fact in words. |

## Which file to read

Use the subdivided companion for point-in-polygon work: {f['heavy'][0]:,} sites carry more than
10,000 vertices and the heaviest {f['verts'][0]:,}, because these boundaries follow a coastline.
The companion's parts hold at most {MAX_VERTICES} vertices in 2,048-row row groups, so a bbox
filter skips almost all of the file. Use the default file for one row per site, the full
attribute set, or the exact boundary.

## Quirks a query will hit

- {f['marine'][0]:,} of {f['n']:,} sites have `marine_area_percent = 0`. They are included in
  the layer because they touch or lie within 1 km of the coastline. Filtering with
  `WHERE marine_area_percent > 0` excludes them.
- `is_marine_or_coastal` is true on every row. It is the producer's selection flag, so it
  discriminates nothing here and should not be read as an "is marine" flag.
- Nothing here says what is allowed. Natura 2000 conservation measures are national and are
  not in this dataset, so a match does not imply a fishing or transit restriction.
- Sites overlap: an SPA and an SCI covering the same water are two rows, and a `C` site is a
  third pattern again, so a query typically returns several rows per position.
- Coastal sites include their land. A position on a beach can match.
- `release_date` is per site, {f['dates'][0]:%Y-%m-%d} to {f['dates'][1]:%Y-%m-%d}, and null on
  {f['n'] - f['dates'][2]:,} rows. It records when that specific site's record last changed; the
  dataset as a whole has no single vintage.
- `source_area_ha` is the Member State's reported area and disagrees with the measured
  `area_km2` by up to {f['area_gap'][0]:,} km² on {f['area_gap'][1]:,} sites.
- `site_name` is in the national language and script (Greek, Swedish, Croatian ...). Matching
  across datasets should use `site_code`.
- Null geometry: none. No polygon crosses the antimeridian.
- DuckDB measure trap: the planar predicates (`ST_Contains`, `ST_Intersects`) take this
  file's geometry as published, (longitude, latitude). The spheroid measures
  (`ST_Area_Spheroid`, `ST_Perimeter_Spheroid`) read coordinates as (latitude, longitude) and
  need `ST_FlipCoordinates`. `area_km2` and `perimeter_km` in this file were computed with
  `pyproj.Geod` and are already correct; the trap applies to any additional measurement computed
  directly from the geometry.

## Recipes (run against this release)

The join this collection exists for: which marine Natura 2000 site is this vessel in? Read the
subdivided companion, keep only sites with sea in them, and de-duplicate on `site_code`.

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, lon, lat) AS (
  VALUES (265111222, 12.760182, 56.229512),  -- Kattegat, inside Jonstorp-Vegeåns mynning (SE)
         (247333444, 12.672729, 44.807015),  -- northern Adriatic, Delta del Po (IT3270025)
         (224555666, -1.90, 43.38)           -- Bay of Biscay, off the Basque coast
)
SELECT a.mmsi, p.site_code, any_value(p.site_name) AS site_name,
       any_value(p.site_type_desc) AS site_type, any_value(p.country_code) AS ms,
       any_value(p.marine_area_percent) AS pct_marine
FROM ais a
JOIN read_parquet('{sub}') p
  ON ST_Contains(p.geometry, ST_Point(a.lon, a.lat))
WHERE p.marine_area_percent > 0
GROUP BY a.mmsi, p.site_code
ORDER BY a.mmsi, p.site_code;
```

The same question against the un-subdivided file, for the full attribute row:

```sql
LOAD spatial;
SELECT site_code, site_name, country, site_type_desc, directive, marine_area_percent,
       release_date, date_sac, round(area_km2, 2) AS km2
FROM read_parquet('{url}')
WHERE ST_Contains(geometry, ST_Point(12.760182, 56.229512))
ORDER BY area_km2;
```

How much marine protected area each Member State reports, from the producer's own percentage:

```sql
SELECT country_code, iso3, count(*) AS sites,
       round(sum(area_km2 * marine_area_percent / 100), 1) AS marine_km2_est
FROM read_parquet('{url}')
WHERE marine_area_percent > 0
GROUP BY 1, 2 ORDER BY marine_km2_est DESC LIMIT 12;
```

Sites recognised as of Community importance but not yet designated a Special Area of
Conservation, the gap where conservation measures may not be in place yet:

```sql
SELECT country_code, count(*) AS sites, round(sum(area_km2), 1) AS km2
FROM read_parquet('{url}')
WHERE date_sci IS NOT NULL AND date_sac IS NULL AND marine_area_percent > 0
GROUP BY 1 ORDER BY sites DESC LIMIT 10;
```

Wholly marine sites, largest first, the offshore part of the network:

```sql
SELECT site_code, site_name, country_code, site_type_desc, round(area_km2, 1) AS km2
FROM read_parquet('{url}')
WHERE marine_area_percent = 100
ORDER BY km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `protected-areas/noaa-mpa-inventory`: the US equivalent, and unlike this one it carries
  protection level and fishing restrictions per site.
- [Protected Planet](https://www.protectedplanet.net/): the global protected-area database. Its
  terms forbid mirroring, so the catalog does not carry it (issue #1). Natura 2000 sites appear there too, keyed differently.
- `protected-areas/protectedseas-navigator`: the global open MPA layer with regulation
  attributes, pending the producer's confirmation.
- `infrastructure/emodnet-wind-farms` and `infrastructure/emodnet-oil-gas-installations`: from
  the same EMODnet Human Activities service, and the usual reason to ask whether a site is
  protected.
- `maritime-zones/marineregions-eez`: whose waters the site sits in.

## How this file was built

`tools/collections/build_eea-natura2000-marine.py`:

1. Fetches `emodnet:{LAYER}` from the EMODnet Human Activities WFS as GeoJSON in EPSG:4326
   through `tools/emodnet_ha.py`, which fails unless the service's `numberMatched` equals the
   features returned ({f['n']:,}), and saves the service capabilities and the
   [metadata record]({RECORD_PAGE}) beside it.
2. Trims whitespace, renames to snake_case, maps `MS` to `iso3` and `DIRECTIVE` to `directive`
   from tables in the builder, and fails on any value not in them.
3. `shapely.make_valid`, then checks no ring spans more than 180 degrees of longitude
   ({f['cut']} cut in this release).
4. Measures `area_km2` and `perimeter_km` with `pyproj.Geod` on the WGS 84 ellipsoid and takes a
   representative point for `point_lon`/`point_lat`.
5. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*
6. Cuts the companion with `tools/collections/fisheries_subdivide.py`
   ({f['sub']['parents']:,} polygons to {f['sub']['rows']:,} parts, mean
   {f['sub']['mean_vertices']} vertices, largest {f['sub']['max_vertices']}).

Tiles (`--collapse` keeps the small islet sites visible at low zoom as points, which the styles'
circle layer draws):

```
{tiles['command']}
```
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    built = build_parquet()
    sub = pa.write_subdivided(ID, PARQUET, SUBDIV, SUBDIV_KEYS)
    f = facts(sub)
    f["cut"] = built["cut"]
    tiles = dict(built)
    tiles.update(build_tiles(f) if not ARGS.skip_tiles or not PMTILES.exists()
                 else {"command": "(skipped)"})
    write_styles()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry",
              "description": pa.GEOMETRY_COLUMN_CRS84}, pa.BBOX_COLUMN]
    pa.finish(
        ID, title="Marine and coastal Natura 2000 sites (EEA, end 2024)",
        description=description(f),
        keywords=["Natura 2000", "marine protected areas", "Birds Directive",
                  "Habitats Directive", "Special Protection Area",
                  "Special Area of Conservation", "European Union", "EEA", "polygons"],
        columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET,
        pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
        temporal=(f"{f['spans'][0]:%Y-%m-%d}T00:00:00Z", None), row_count=f["n"],
        data_title="Marine and coastal Natura 2000 sites, GeoParquet (polygons)",
        pmtiles_title=f"Marine and coastal Natura 2000 sites, PMTiles (layer: {ID})",
        extra_assets={"data-subdivided": pa.subdivided_asset(
            SUBDIV, "Marine Natura 2000 sites, subdivided for point-in-polygon joins", sub)},
        extra_fields={"maritime:subdivided_max_vertices": MAX_VERTICES,
                      "maritime:source_release_id": RELEASE_ID})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
