#!/usr/bin/env python3
"""Build the `infrastructure/emodnet-oil-gas-installations` collection end to end.

    python tools/collections/build_emodnet-oil-gas-installations.py [--refresh] [--skip-tiles]

Downloads the EMODnet Human Activities WFS layer `emodnet:platforms`, which the service
titles "Offshore Installations", into sources/emodnet-oil-gas-installations/ and writes

  staging/publish/infrastructure/emodnet-oil-gas-installations/<id>.{parquet,pmtiles}
  catalog/infrastructure/emodnet-oil-gas-installations/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import emodnet_ha as eh  # noqa: E402
import eunat  # noqa: E402
import marcommon as mc  # noqa: E402

ID = "emodnet-oil-gas-installations"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
LAYER = "platforms"
ATTRIBUTION = ("EMODnet Human Activities, Cogea Srl and national sources (OSPAR, NPD, NSTA, TNO, "
               "DEA, MISE, CHA, HELCOM, MarineTraffic), CC BY 4.0")
RECORD = "https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ddbe3597-4e3f-4e74-8d31-947c4efef2e9"
DATASET = "EMODnet_HA_OG_OffshoreInstallations_20240216"
REC = (f"the [EMODnet metadata record]({RECORD}), which lists the attributes as \"ID, name, "
       "country, location block, operator, production start year, primary production, current "
       "status, category and function of the installation, sub-structure and topside weights "
       "(tonnes), water depth (metres), distance to coast (metres) and notes\"")

# Derived grouping of the source `category` column into eight classes a legend can hold.
# The source mixes two vocabularies: OSPAR-style title case ("Fixed steel") from most
# providers, and upper case ("PLATFORM", "BUOY") from one. The mapping is listed in the
# README and the agent guide so a reader can disagree with it.
STRUCTURE_CLASS = {
    "Fixed steel": "fixed platform",
    "Gravity-based concrete": "fixed platform",
    "PLATFORM": "platform, kind not stated",
    "Floating steel": "floating platform",
    "Floating concrete": "floating platform",
    "FPSO": "floating platform",
    "FSO": "floating platform",
    "Subsea steel": "subsea",
    "BUOY": "buoy or mooring",
    "MONITOR BUOY": "buoy or mooring",
    "SBM": "buoy or mooring",
    "TERMINAL": "terminal",
    "Other": "other",
    "Others": "other",
    "OTHER SURFACE": "other",
}
NOT_STATED = "not stated"


def log(msg):
    mc.log(ID, msg)


COLUMNS = [
    ("installation_id", "string",
     "Derived. The WFS feature id, `platforms.<n>`. Unique in this release, but EMODnet renumbers "
     "features when it rebuilds the layer, so do not use it as a key across releases."),
    ("platform_id", "string",
     f"Source column `platformid`, the \"ID\" of {REC}. The id the national source uses, so its form "
     "changes by country: `DK35` for Denmark, a UUID fragment for some providers, a well or "
     "installation code for others. Not unique and not always present."),
    ("name", "string",
     "Source column `name`. The installation's name as the national source publishes it. Never null "
     "in this release, and nearly unique."),
    ("country", "string",
     "Source column `country`. The country whose shelf holds the installation, in English, as "
     "EMODnet spells it. The spelling `Lybia` is the source's own."),
    ("country_iso3", "string",
     "Derived. ISO 3166-1 alpha-3 code for `country`, from the table in `tools/emodnet_ha.py`. Joins "
     "to the AIS flag state and to the other collections in this catalog."),
    ("current_status", "string",
     "Source column `current_status`, \"current status\" in the record. Operational, Under "
     "construction, Closed down, Decommissioned or Removed. EMODnet does not define the difference "
     "between Closed down, Decommissioned and Removed; the three come from different national "
     "vocabularies that its harmonization kept. Never null."),
    ("category", "string",
     "Source column `category`, the \"category of the installation\" in the record: the structure "
     "type. Two vocabularies are mixed, OSPAR-style title case (`Fixed steel`, `Subsea steel`, "
     "`Floating steel`, `Gravity-based concrete`, `FPSO`, `FSO`, `SBM`, `Other`) and one provider's "
     "upper case (`PLATFORM`, `BUOY`, `TERMINAL`, `MONITOR BUOY`, `OTHER SURFACE`). Null where the "
     "source did not state it."),
    ("structure_class", "string",
     "Derived. `category` grouped into fixed platform, floating platform, subsea, "
     "\"platform, kind not stated\", \"buoy or mooring\", terminal, other and \"not stated\", so one "
     "legend can hold it. The full mapping is in [AGENTS.md](AGENTS.md); `category` keeps the "
     "producer's own words."),
    ("function", "string",
     "Source column `function`, the \"function of the installation\" in the record: what the "
     "installation does, for example `Subsea`, `Production`, `Above water production`, "
     "`WELLHEAD STEEL`. Free text with hundreds of distinct values, because EMODnet's harmonization "
     "did not reduce it to a code list. Null where the source did not state it."),
    ("operator", "string",
     "Source column `operator`. The company that operates the installation, in the national "
     "source's own spelling, so one company can appear under several names."),
    ("location_blocks", "string",
     "Source column `location_blocks`, \"location block\" in the record: the licence block or "
     "quadrant, for example `NO_31/2` or `5504/11`. Prefixed with the country for Norway only. "
     "Mostly null."),
    ("primary_production", "string",
     "Source column `primary_production`, \"primary production\" in the record: `Natural Gas`, "
     "`Crude Oil` or `Condensate`. Null for about half the rows, including every subsea structure "
     "whose source gave no product."),
    ("weight_sub_t", "double",
     "Source column `weight_sub`, the \"sub-structure weight (tonnes)\" in the record: the mass of "
     "the jacket or hull below the topsides, in tonnes. Sparse, and published mainly by the OSPAR "
     "sources, which collect it for decommissioning."),
    ("weight_top_t", "double",
     "Source column `weight_top`, the \"topside weight (tonnes)\" in the record: the mass of the "
     "deck structures in tonnes. Sparse, from the same sources as `weight_sub_t`."),
    ("valid_from", "date",
     "Derived from source column `valid_from`, which the WFS serves as an 8-digit `YYYYMMDD` string. "
     "The date the record became valid, which for most rows is the installation date or the start of "
     "production. Many values are the first of January, which is a year stated as a date, not a day. "
     "Null where the source gave none."),
    ("water_depth_m", "double",
     "Source column `water_depth`, \"water depth (metres)\" in the record: depth at the installation "
     "in metres. Never null, but a third of the rows carry 0, which reads as \"not stated\" rather "
     "than a depth of zero: filter `water_depth_m > 0` before you use it."),
    ("coast_dist_m", "double",
     "Source column `coast_dist`, \"distance to coast (metres)\" in the record. EMODnet computes it "
     "against the EEA coastline shapefile, \"using the original data map projections, where "
     f"available. In the other cases it was used the UTM WGS84 Zone projected coordinate system "
     f"where data fall in\" ([record]({RECORD}))."),
    ("remarks", "string",
     "Source column `remarks`, the \"notes\" of the record. Free text from the national source, often "
     "the well or template type, for example `SINGLE WELL TEMPLATE; OIL PRODUCER`."),
]
TILE_PROPS = ["installation_id", "platform_id", "name", "country", "country_iso3",
              "current_status", "category", "structure_class", "function", "operator",
              "primary_production", "water_depth_m", "coast_dist_m"]


def build_parquet() -> None:
    import duckdb
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    g = eh.read_layer(ID, LAYER, force=ARGS.refresh)
    log(f"read {len(g)} features")
    g["installation_id"] = g["_fid"]
    g["country_iso3"] = g["country"].map(eh.ISO3)
    missing = sorted(set(g.loc[g.country_iso3.isna(), "country"].dropna()))
    if missing:
        raise SystemExit(f"no ISO3 for {missing}: extend emodnet_ha.ISO3")
    unknown = sorted(set(g["category"].dropna()) - set(STRUCTURE_CLASS))
    if unknown:
        raise SystemExit(f"unmapped category values {unknown}: extend STRUCTURE_CLASS")
    g["structure_class"] = [NOT_STATED if c is None or pd.isna(c) else STRUCTURE_CLASS[c]
                            for c in g["category"]]
    g["valid_from"] = pd.to_datetime(g["valid_from"], format="%Y%m%d", errors="coerce").dt.date
    g = g.rename(columns={"platformid": "platform_id", "weight_sub": "weight_sub_t",
                          "weight_top": "weight_top_t", "water_depth": "water_depth_m",
                          "coast_dist": "coast_dist_m"})
    # Two attributes the record lists are empty in every row of this release. They are
    # reported in the README and left out of the table rather than shipped as null columns.
    for col in ("production_start", "valid_to"):
        filled = int(g[col].notna().sum())
        if filled:
            raise SystemExit(f"{col} now has {filled} values: add it to COLUMNS")

    stage = TMP / "stage.parquet"
    g[[c for c, _, _ in COLUMNS] + ["geometry"]].to_parquet(stage, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    sel = ", ".join(f'"{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"""COPY (SELECT {sel}, ST_AsWKB(ST_MakeValid(geometry)) AS geometry
                          FROM read_parquet('{stage}'))
                    TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)""")
    log("gpio check: " + mc.gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    stage.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="EMODnet offshore oil and gas installations",
        description="Offshore oil and gas installations in European seas from EMODnet Human "
                    "Activities (Cogea Srl)",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
        # Installations cluster hard in the North Sea, which is what the default density
        # budget thins away. --drop-rate 0 with a small thinning cell keeps the world view
        # showing the clusters.
        extra=["--min-zoom", "0", "--drop-rate", "0", "--point-thinning", "0.1"])
    t["z0_features"] = eh.zoom_features(ID, PMTILES, 0)
    t["zmax_features"] = eh.zoom_features(ID, PMTILES, t["zmax"], key="installation_id")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, z0 holds {t['z0_features']:,} features, "
        f"z{t['zmax']} holds {t['zmax_features']:,} of the rows")
    return t


# --- Styles ------------------------------------------------------------------
# Rust family (`infrastructure`, anchor #b2491f per docs/research/styles-plan.md). This
# collection takes the dark brown-red end of the family, so it stays apart from
# emodnet-wind-farms (warm orange) in a card grid.
STRUCTURE_COLORS = [("fixed platform", "#8f3a14"), ("platform, kind not stated", "#cf6b23"),
                    ("floating platform", "#f0a868"), ("subsea", "#40241a"),
                    ("buoy or mooring", "#b8902f"), ("terminal", "#7a2f3a"),
                    ("other", "#8a7f72"), (NOT_STATED, "#c7bfb6")]
STATUS_COLORS = [("Operational", "#8f3a14"), ("Under construction", "#cf6b23"),
                 ("Closed down", "#b8902f"), ("Decommissioned", "#40241a"),
                 ("Removed", "#c7bfb6")]
PRODUCTION_COLORS = [("Natural Gas", "#cf6b23"), ("Crude Oil", "#40241a"),
                     ("Condensate", "#b8902f")]
COUNTRY_RAMP = ["#40241a", "#8f3a14", "#cf6b23", "#f0a868", "#b8902f", "#7a2f3a", "#5c4033",
                "#d99a6c"]
MONO = "#8f3a14"
RADIUS = ["interpolate", ["linear"], ["zoom"], 0, 1.6, 4, 2.4, 8, 3.6, 12, 5.5]

STYLES = [
    {"file": "structure.json", "default": True, "title": "Structure class",
     "description": "Colour by `structure_class`, this catalog's grouping of EMODnet's `category`: "
                    "rust fixed platform, mid orange platform of unstated kind, light orange "
                    "floating platform, near-black subsea structure, ochre buoy or mooring, brick "
                    "red terminal, warm grey other, pale grey not stated. A third of the rows are "
                    "subsea structures, so the near-black class is the one to look for."},
    {"file": "status.json", "default": False, "title": "Current status",
     "description": "Colour by `current_status`: rust Operational, mid orange Under construction, "
                    "ochre Closed down, near-black Decommissioned, pale grey Removed. The three "
                    "end-of-life values come from different national vocabularies and are not "
                    "ranked."},
    {"file": "country.json", "default": False, "title": "Country",
     "description": "Colour by `country`, for the eight countries with the most installations; "
                    "every other country is a single grey 'other' branch. Norway and the United "
                    "Kingdom together hold most of the rows."},
    {"file": "production.json", "default": False, "title": "Primary production",
     "description": "Colour by `primary_production`: mid orange Natural Gas, near-black Crude Oil, "
                    "ochre Condensate. About half the rows publish no product and fall to pale "
                    "grey, so read the grey as unknown, not as dry."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One rust colour for every installation. Use it as a backdrop under a vessel "
                    "track or a density raster. It carries no legend, because the colour is "
                    "constant."},
]


def circle_layers(colour, layer_id: str, opacity: float = 0.85) -> list[dict]:
    """One circle layer. The Portolan browser builds a legend from `circle-color`."""
    return [{"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": colour, "circle-radius": RADIUS,
                       "circle-opacity": opacity}}]


def country_pairs(f) -> list[tuple[str, str]]:
    return list(zip([c for c, _ in f["by_country"][:8]], COUNTRY_RAMP))


def write_styles(f) -> None:
    def doc(name, layers):
        return mc.style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    pairs = country_pairs(f)
    s = {
        "structure.json": doc("EMODnet offshore installations by structure class", circle_layers(
            mc.match("structure_class", STRUCTURE_COLORS), "structure")),
        "status.json": doc("EMODnet offshore installations by status", circle_layers(
            mc.match("current_status", STATUS_COLORS), "status")),
        "country.json": doc("EMODnet offshore installations by country", circle_layers(
            mc.match("country", pairs, fallback="#a8a29b"), "country")),
        "production.json": doc("EMODnet offshore installations by primary production", circle_layers(
            mc.match("primary_production", PRODUCTION_COLORS, fallback="#c7bfb6"), "production")),
        "monochrome.json": doc("EMODnet offshore installations", circle_layers(
            MONO, "installations", opacity=0.75)),
    }
    mc.write_style_files(CDIR, s)
    present = ({k for k, _ in f["by_structure"]} | {k for k, _ in f["by_status"]} |
               {k for k, _ in f["by_country"]} | {k for k, _ in f["by_production"]})
    for branch in ([k for k, _ in STRUCTURE_COLORS] + [k for k, _ in STATUS_COLORS] +
                   [k for k, _ in pairs] + [k for k, _ in PRODUCTION_COLORS]):
        if branch not in present:
            raise SystemExit(f"style branch {branch!r} does not occur in the data")


# --- Facts -------------------------------------------------------------------
def facts() -> dict:
    import duckdb

    con = duckdb.connect()
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = {"n": q(f"SELECT count(*) FROM '{p}'")[0][0],
         "geom": q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]}
    f["by_country"] = q(f"SELECT country, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["by_status"] = q(f"SELECT current_status, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_structure"] = q(f"SELECT structure_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_category"] = q(f"SELECT coalesce(category,'(null)'), count(*) FROM '{p}' "
                         "GROUP BY 1 ORDER BY 2 DESC")
    f["by_production"] = q(f"SELECT primary_production, count(*) FROM '{p}' "
                           "WHERE primary_production IS NOT NULL GROUP BY 1 ORDER BY 2 DESC")
    f["no_production"] = q(f"SELECT count(*) FROM '{p}' WHERE primary_production IS NULL")[0][0]
    f["fill"] = q(f"""SELECT count(platform_id), count(category), count(function), count(operator),
                             count(location_blocks), count(weight_sub_t), count(weight_top_t),
                             count(valid_from), count(remarks)
                      FROM '{p}'""")[0]
    f["ids"] = q(f"SELECT count(DISTINCT platform_id), count(DISTINCT name) FROM '{p}'")[0]
    f["depth"] = q(f"""SELECT count(*) FILTER (WHERE water_depth_m = 0),
                              round(min(water_depth_m) FILTER (WHERE water_depth_m > 0), 1),
                              round(max(water_depth_m), 1),
                              round(median(water_depth_m) FILTER (WHERE water_depth_m > 0), 1)
                       FROM '{p}'""")[0]
    f["dist"] = q(f"SELECT round(min(coast_dist_m)), round(max(coast_dist_m)/1000,1), "
                  f"round(median(coast_dist_m)/1000,1) FROM '{p}'")[0]
    f["valid"] = q(f"SELECT min(valid_from), max(valid_from) FROM '{p}'")[0]
    f["n_function"] = q(f"SELECT count(DISTINCT function) FROM '{p}'")[0][0]
    f["n_operator"] = q(f"SELECT count(DISTINCT operator) FROM '{p}'")[0][0]
    f["top_operators"] = q(f"SELECT operator, count(*) FROM '{p}' WHERE operator IS NOT NULL "
                           "GROUP BY 1 ORDER BY 2 DESC LIMIT 6")
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    return f


def description(f) -> str:
    return (
        f"{f['n']:,} offshore oil and gas installations in European seas, from the "
        f"[EMODnet Human Activities]({eh.PORTAL}) dataset `{DATASET}` harmonized by Cogea Srl from "
        f"national regulators and the OSPAR Commission. One point per installation: fixed and "
        f"floating platforms, subsea templates and manifolds, terminals and mooring buoys, with "
        f"`current_status`, `operator`, `primary_production`, water depth and distance to coast. "
        f"{dict(f['by_status']).get('Operational', 0):,} rows are Operational. Coverage is European "
        f"only, over {len(f['by_country'])} countries, and it is strongest in the North Sea and the "
        f"Norwegian shelf. Use it to answer whether a vessel position is near an offshore "
        f"installation, and to label the kind of installation. See the [dataset record]({RECORD}) "
        f"for the producer's own description and attribute list, and the [agent guide](AGENTS.md) "
        f"for join keys, caveats and tested queries. "
        f"License: [Creative Commons CC-BY 4.0]({eh.LICENSE_URL}).")


def readme_body(f, tiles) -> str:
    mapping = eunat.md_table(
        [(cat, STRUCTURE_CLASS[cat], dict(f["by_category"]).get(cat, 0))
         for cat in sorted(STRUCTURE_CLASS, key=lambda c: -dict(f["by_category"]).get(c, 0))]
        + [("(null)", NOT_STATED, dict(f["by_category"]).get("(null)", 0))],
        ("Source `category`", "`structure_class`", "Rows"))
    status_tbl = eunat.md_table([(s, n, eunat.pct(n, f["n"])) for s, n in f["by_status"]],
                                ("`current_status`", "Rows", "Share"))
    country_tbl = eunat.md_table(f["by_country"], ("`country`", "Rows"))
    prod_tbl = eunat.md_table(list(f["by_production"]) + [("(none published)", f["no_production"])],
                              ("`primary_production`", "Rows"))
    ops = eunat.md_table(f["top_operators"], ("`operator`", "Rows"))
    fill = f["fill"]
    return f"""
{description(f)}

## What a row is

One row per feature of the WFS layer `emodnet:platforms`, which the service titles "Offshore
Installations". A row is one installation: a platform, a subsea structure, a terminal or a mooring
buoy. All {f['geom']:,} rows carry a point geometry, {tiles['zmax_features']:,} of them reach the
finest tile zoom z{tiles['zmax']}, and the z0 tile holds {tiles['z0_features']:,}.

`name` has {f['ids'][1]:,} distinct values over {f['n']:,} rows, so a few names repeat.
`platform_id` is the national source's own id and is present on {fill[0]:,} rows with
{f['ids'][0]:,} distinct values. Neither is a safe key on its own; see
[AGENTS.md](AGENTS.md).

## Coverage and completeness

{country_tbl}

The record names the national sources behind each country: OSPAR for Germany, Ireland and Atlantic
Spain, the Italian Ministry of Economic Development for Italy, the Danish Energy Agency for
Denmark, TNO for the Netherlands, the Croatian Hydrocarbon Agency for Croatia, the Norwegian
Petroleum Directorate for Norway, the Oil and Gas Authority for the United Kingdom, MarineTraffic
and HELCOM for Polish and Russian installations in the Baltic, and MarineTraffic for Bulgarian,
Russian and Ukrainian installations in the Black Sea and Spanish installations in the
Mediterranean. Coverage therefore varies in kind as well as in density: a MarineTraffic-sourced
country has far less attribute detail than a regulator-sourced one.

There is no coverage outside European seas. For the United States Gulf of Mexico, use the
BOEM and BSEE platform data in this catalog's `infrastructure` group instead.

Attribute fill rates, counted in this release: `platform_id` {fill[0]:,}, `category` {fill[1]:,},
`function` {fill[2]:,}, `operator` {fill[3]:,}, `location_blocks` {fill[4]:,},
`weight_sub_t` {fill[5]:,}, `weight_top_t` {fill[6]:,}, `valid_from` {fill[7]:,},
`remarks` {fill[8]:,}, out of {f['n']:,} rows. Two attributes the record lists, `production_start`
and `valid_to`, are empty in every row of this release, so this mirror leaves them out rather than
shipping two all-null columns.

## Status, structure and product

{status_tbl}

`category` holds two mixed vocabularies, so this catalog adds `structure_class` to group them.
The mapping, with the row count of each source value:

{mapping}

{prod_tbl}

`function` is free text with {f['n_function']:,} distinct values, and `operator` has
{f['n_operator']:,}, because EMODnet's harmonization reduced neither to a code list. The six
commonest operators:

{ops}

Water depth runs from {f['depth'][1]:,.1f} to {f['depth'][2]:,.1f} m among the rows that state one
(median {f['depth'][3]:,.1f} m). {f['depth'][0]:,} rows carry 0, which means the source gave no
depth. Distance to coast runs from {f['dist'][0]:,.0f} m to {f['dist'][1]:,.1f} km
(median {f['dist'][2]:,.1f} km). `valid_from` runs from {f['valid'][0]} to {f['valid'][1]}.

## Quirks and unfit uses

- **`water_depth_m` = 0 means "not stated".** {f['depth'][0]:,} rows carry it. Filter
  `water_depth_m > 0` before you average or band it.
- **Not a navigation product.** These are harmonized regulator extracts of varying vintage, not a
  survey. Do not use them for safety-zone or anti-collision work. Read the national notices to
  mariners for that.
- **One vintage for the whole layer.** The dataset was revised on 2024-02-16 and EMODnet refreshes
  it about once a year, so a recently installed platform may be missing and a recently removed one
  may still be present.
- **Mixed vocabularies.** `category`, `function`, `current_status` and `operator` keep each national
  source's own words. Group them before you count.
- **No stable id.** `installation_id` is the WFS feature id of this release.
- A handful of rows share a `name`, and `platform_id` is null on {f['n'] - fill[0]:,} rows.

## Fixing the data

EMODnet harmonizes data its national sources own. Its record says "Validation and quality assurance
remain up to primary data sources, while harmonization is carried out by Cogea". Report an error
through the [EMODnet Human Activities portal]({eh.PORTAL}), not against this mirror.

## Further reading

- [EMODnet dataset record for offshore installations]({RECORD}) (the producer's metadata, attribute
  list, lineage and license)
- [EMODnet Human Activities portal]({eh.PORTAL})
- [WFS GetCapabilities]({eh.CAPABILITIES}) and the download this build uses:
  [`emodnet:platforms` as GeoJSON]({eh.layer_url(LAYER)})
- [Creative Commons CC BY 4.0]({eh.LICENSE_URL})
- This catalog's research dossier:
  [docs/research/traffic-infrastructure.md]({mc.REPO}/blob/main/docs/research/traffic-infrastructure.md),
  section "EMODnet Human Activities"
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    mapping = "\n".join(f"| `{k}` | {v} |" for k, v in sorted(STRUCTURE_CLASS.items()))
    return f"""# Agent guide: EMODnet offshore oil and gas installations

{f['n']:,} point rows, one per offshore installation on the European shelf. GeoParquet 2.0, WKB
point in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd. All {f['geom']:,} rows carry
geometry. CC BY 4.0, so attribute "{ATTRIBUTION}".

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `installation_id` | Unique in this release. The WFS feature id, which EMODnet renumbers on rebuild. |
| `platform_id` | The national source's own id. Null on some rows and not unique. Its form changes by country. |
| `name` + `country` | The most stable human key across releases. A few names repeat. |
| `country_iso3` | ISO 3166-1 alpha-3, for joins to the AIS flag state and the other collections here. |

## Quirks a query will hit

- `water_depth_m` = 0 on {f['depth'][0]:,} rows and means "not stated".
- `category`, `function` and `operator` mix national vocabularies. Use `structure_class` for a
  grouped read of `category`.
- `primary_production` is null on {f['no_production']:,} rows.
- `valid_from` is parsed from an 8-digit string. Many values are the first of January, which is a
  year written as a date.
- Europe only. A vessel elsewhere never matches, which is a coverage limit.
- `production_start` and `valid_to` are in EMODnet's attribute list but empty in every row, so this
  file does not carry them.

## `structure_class` mapping

Derived by this catalog from `category`. A null `category` becomes `{NOT_STATED}`.

| Source `category` | `structure_class` |
|---|---|
{mapping}

## Recipes (tested against this release)

Is a vessel position near an offshore installation? This is the main join. A 500 m radius is the
safety zone most European states declare around a platform:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (257123456, 1.8545, 61.2560),   -- beside Statfjord A, Norwegian shelf
         (244987654, 4.7488, 55.7155),   -- Danish Tyra field
         (538001234, -25.0, 45.0)        -- mid Atlantic, nothing near
)
SELECT v.mmsi, i.name, i.country_iso3, i.structure_class, i.current_status,
       round(ST_Distance_Sphere(i.geometry, ST_Point(v.lon, v.lat))) AS metres
FROM vessels v
LEFT JOIN read_parquet('{url}') i
  ON ST_DWithin_Spheroid(i.geometry, ST_Point(v.lon, v.lat), 500)
ORDER BY v.mmsi, metres;
```

Count the installations within 5 km of a position, by structure class:

```sql
INSTALL spatial; LOAD spatial;
SELECT structure_class, count(*) AS n
FROM read_parquet('{url}')
WHERE ST_DWithin_Spheroid(geometry, ST_Point(4.7488, 55.7155), 5000)
GROUP BY 1 ORDER BY n DESC;
```

Operational platforms by country and product:

```sql
SELECT country_iso3,
       count(*) FILTER (WHERE primary_production = 'Crude Oil') AS oil,
       count(*) FILTER (WHERE primary_production = 'Natural Gas') AS gas,
       count(*) AS operational
FROM read_parquet('{url}')
WHERE current_status = 'Operational'
GROUP BY 1 ORDER BY operational DESC LIMIT 10;
```

Deep-water installations, skipping the rows whose depth is not stated:

```sql
SELECT name, country_iso3, structure_class, water_depth_m
FROM read_parquet('{url}')
WHERE water_depth_m > 0
ORDER BY water_depth_m DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_emodnet-oil-gas-installations.py` downloads `emodnet:platforms` from the
EMODnet Human Activities WFS as GeoJSON in EPSG:4326, checks `numberMatched` against
`numberReturned`, adds `country_iso3` and `structure_class`, parses `valid_from` from `YYYYMMDD`,
runs `ST_MakeValid`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 2.0
--compression zstd`. Every longitude is inside -180..180 and nothing crosses the antimeridian.
Tiles:

```
{tiles['command']}
```

`--drop-rate 0 --point-thinning 0.1` keeps the coarse zooms dense, because the installations
cluster in the North Sea and the default density budget thins exactly that cluster. The z0 tile
holds {tiles['z0_features']:,} of the {f['n']:,} rows; the rest land on the same z0 tile coordinate
as another row.
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    build_parquet()
    tiles = (build_tiles() if not ARGS.skip_tiles or not PMTILES.exists()
             else {"command": "(skipped)", "zmin": 0, "zmax": 12, "z0_features": 0,
                   "zmax_features": 0})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Point (WKB, OGC:CRS84), as the WFS served it in EPSG:4326, passed through "
                        "`ST_MakeValid`."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."},
    ]
    eh.finish(
        ID, title="Offshore oil and gas installations in European seas (EMODnet Human Activities)",
        description=description(f),
        keywords=["offshore platforms", "oil and gas", "offshore installations", "subsea",
                  "offshore infrastructure", "EMODnet", "Europe", "OSPAR"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=("2015-08-14T00:00:00Z", "2024-02-16T00:00:00Z"), row_count=f["n"],
        data_title="EMODnet offshore oil and gas installations, GeoParquet (points)",
        pmtiles_title=f"EMODnet offshore installations, PMTiles (layer: {ID})",
        extra_fields={"maritime:source_dataset": DATASET})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
