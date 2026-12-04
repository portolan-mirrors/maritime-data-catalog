#!/usr/bin/env python3
"""Build the `infrastructure/emodnet-power-cables` collection end to end.

    python tools/collections/build_emodnet-power-cables.py [--refresh] [--skip-tiles]

Downloads the three national power-cable layers of the EMODnet Human Activities WFS into
sources/emodnet-power-cables/, harmonizes them into one table, and writes

  staging/publish/infrastructure/emodnet-power-cables/emodnet-power-cables.{parquet,pmtiles}
  staging/publish/infrastructure/emodnet-power-cables/emodnet-power-cables-endpoints.{parquet,pmtiles}
  catalog/infrastructure/emodnet-power-cables/{collection.json,README.md,AGENTS.md,styles/*.json}

As with the telecom cables, the endpoint point layer exists so the styles can carry a legend:
the Portolan browser derives one only from a fill or circle layer, never from a line.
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

ID = "emodnet-power-cables"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
EP_PARQUET = OUT / f"{ID}-endpoints.parquet"
EP_PMTILES = OUT / f"{ID}-endpoints.pmtiles"
EP_LAYER = f"{ID}-endpoints"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
ATTRIBUTION = ("EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, "
               "FR Shom, NO NVE), CC BY 4.0")
RECORD = "https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc"
DATASET = "EMODnet_HA_Cables_Power_20261102"
S57 = ("[IHO S-57 Appendix A](https://iho.int/en/s-57-appendix-a-use-of-the-object-catalogue) "
       "defines an attribute with the same acronym")

PROVIDERS = {
    "pcablesbshcontis": dict(
        provider="DE BSH-CONTIS", iso3="DEU", name="name_", type_raw="featurespe",
        source_class="featuretyp", status_raw="status", feature_id="uuid"),
    "pcablesshom": dict(
        provider="FR SHOM", iso3="FRA", type_raw="catcbl", status_raw="status",
        feature_id="inspireid"),
    "pcablesnve": dict(
        provider="NO NVE", iso3="NOR", name="navn", owner="eier", voltage="spenning_k",
        grid_level="nettnivaa", source_class="objekttype", feature_id="lokalid",
        commissioned="driftsatta"),
}
LAYERS = list(PROVIDERS)

# NVE publishes the Norwegian grid-level names. This is a translation by this catalog, not a
# code list the EMODnet output carries. `Reginalnett` is NVE's own misspelling of
# Regionalnett and is kept so the value matches the source.
GRID_LEVEL_DESC = {
    "Sentralnett": "transmission grid",
    "Reginalnett": "regional grid",
    "Distribusjonsnett": "distribution grid",
}


def log(msg):
    mc.log(ID, msg)


COLUMNS = [
    ("cable_id", "string",
     "Derived. The WFS feature id, `<layer>.<n>`, for example `pcablesnve.1`. Unique in this "
     "release, and the join key to the endpoint table. The providers renumber their features when "
     "EMODnet rebuilds the layer, so do not use it as a key across releases."),
    ("source_layer", "string",
     "Derived. The WFS layer the row came from: `emodnet:pcablesbshcontis`, "
     f"`emodnet:pcablesshom` or `emodnet:pcablesnve`. All three belong to the one dataset "
     f"`{DATASET}`."),
    ("provider", "string",
     "Derived. The provider label from the service's own layer title, so `Power Cables - NO NVE` "
     "gives `NO NVE`. It is the unit of coverage and of attribute quality: only NVE publishes "
     "voltage, owner and grid level."),
    ("provider_country_iso3", "string",
     "Derived. ISO 3166-1 alpha-3 code of the provider's country. It is the country of the agency "
     "that published the route, not of the water the cable lies in."),
    ("name", "string",
     "Source column, named differently by provider: `name_` for BSH, `navn` for NVE. The cable's "
     "name, which for NVE is usually the two places it links, as in `HUSNES-STORD`. Shom publishes "
     "no name at all."),
    ("owner", "string",
     "Source column `eier`, from the NVE layer only: the Norwegian grid company that owns the "
     "cable, in upper case, as in `STATNETT SF`. Null for the German and French rows."),
    ("voltage_kv", "double",
     "Source column `spenning_k`, from the NVE layer only: the cable's nominal voltage in "
     "kilovolts. A value of 0 means NVE stated none, so filter `voltage_kv > 0` before you band or "
     "average it. Null for the German and French rows, which publish no voltage."),
    ("grid_level", "string",
     "Source column `nettnivaa`, from the NVE layer only: the Norwegian grid level, "
     "`Sentralnett`, `Reginalnett` (NVE's own spelling of Regionalnett) or `Distribusjonsnett`. "
     "Null for every other provider."),
    ("grid_level_desc", "string",
     "Derived. An English reading of `grid_level`: transmission grid, regional grid or distribution "
     "grid. The EMODnet output carries no English code list, so this is a translation by this "
     "catalog, not a decode of a published one. The mapping is in [AGENTS.md](AGENTS.md)."),
    ("type_raw", "string",
     "Source column holding the provider's own cable type, as published and not decoded: BSH "
     "`featurespe` (`SingleConductorHVCable`, `Unclassified`, `Unknown`), Shom `catcbl` as text "
     f"(`1` throughout, an integer code with no code list in the EMODnet output; {S57}, `CATCBL`, "
     "whose value 1 reads as a power line, which fits, but Shom does not state that it follows "
     "that catalogue, so this catalog does not decode it). Null for the NVE rows."),
    ("source_class", "string",
     "Source column naming the feature class: BSH `featuretyp` (`High_Voltage_Cables`), NVE "
     "`objekttype` (`EL_Sjøkabel`, Norwegian for an electrical sea cable). Null for the Shom rows."),
    ("status_raw", "string",
     "Source column `status`, as the provider publishes it and not harmonized: BSH `inUse`, "
     "`Planned`, `Approved`, `UnderConstruction`, `OutOfUse`, `Unknown`; Shom a bare integer code "
     f"on one row and null on the rest ({S57}, `STATUS`, but Shom does not state that it follows "
     "it). NVE publishes no status column at all."),
    ("status_class", "string",
     "Derived. `status_raw` grouped into one vocabulary: in use, not in use, planned, approved, "
     "under construction, unknown, \"coded, not documented\" for a bare integer code, and \"not "
     "stated\" where the provider publishes no status. The full mapping is in "
     "[AGENTS.md](AGENTS.md). Every NVE row is \"not stated\", so most of the collection is."),
    ("commissioned_year", "int32",
     "Derived from source column `driftsatta`, from the NVE layer only: the year the cable entered "
     "service. NVE writes 0 where it has no year, and this catalog turns that 0 into null rather "
     "than year zero. Null for every other provider."),
    ("length_km", "double",
     "Derived. Length of the route in kilometres, measured on the WGS 84 ellipsoid with "
     "`pyproj.Geod.geometry_length`. It is the length of the published polyline, so a coarse route "
     "reads shorter than the cable really is."),
    ("n_parts", "int32",
     "Derived. The number of line parts in the MultiLineString. More than one means the provider "
     "published the route in disconnected pieces."),
    ("n_vertices", "int32",
     "Derived. The number of coordinates in the route, which is the best available measure of how "
     "finely the provider surveyed it. A two-vertex route is a straight line between two points."),
    ("source_feature_id", "string",
     "Source column holding the provider's own identifier, as text: BSH `uuid`, Shom `inspireid` "
     "(an INSPIRE identifier such as `FR 0000084688 00001`), NVE `lokalid` (a SOSI local "
     "identifier). Present on every row in this release."),
]
TILE_PROPS = ["cable_id", "provider", "provider_country_iso3", "name", "owner", "voltage_kv",
              "grid_level", "grid_level_desc", "status_raw", "status_class", "commissioned_year",
              "length_km", "n_vertices"]
EP_COLUMNS = ["cable_id", "source_layer", "provider", "provider_country_iso3", "name",
              "status_class", "voltage_kv", "grid_level_desc", "length_km", "endpoint_role"]


def _as_text(series):
    """A source column as text, without a float's trailing `.0`."""
    import pandas as pd

    out = []
    for v in series:
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            out.append(None)
        elif isinstance(v, float) and v.is_integer():
            out.append(str(int(v)))
        else:
            out.append(str(v))
    return pd.Series(out, dtype="string")


def build_parquet() -> None:
    import geopandas as gpd
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    rows, counts = [], {}
    for layer, spec in PROVIDERS.items():
        g = eh.read_layer(ID, layer, force=ARGS.refresh)
        counts[spec["provider"]] = len(g)
        out = gpd.GeoDataFrame({"geometry": g.geometry}, geometry="geometry", crs=4326)
        out["cable_id"] = g["_fid"]
        out["source_layer"] = g["_layer"]
        out["provider"] = spec["provider"]
        out["provider_country_iso3"] = spec["iso3"]
        for col, key in (("name", "name"), ("owner", "owner"), ("grid_level", "grid_level"),
                         ("type_raw", "type_raw"), ("source_class", "source_class"),
                         ("status_raw", "status_raw"), ("source_feature_id", "feature_id")):
            src = spec.get(key)
            out[col] = _as_text(g[src]) if src else pd.Series([None] * len(g), dtype="string")
        out["voltage_kv"] = (pd.to_numeric(g[spec["voltage"]], errors="coerce")
                             if spec.get("voltage") else pd.Series([float("nan")] * len(g)))
        if spec.get("commissioned"):
            yrs = pd.to_numeric(g[spec["commissioned"]], errors="coerce")
            out["commissioned_year"] = yrs.where(yrs > 0).astype("Int32")
        else:
            out["commissioned_year"] = pd.Series([pd.NA] * len(g), dtype="Int32")
        rows.append(out)
    g = gpd.GeoDataFrame(pd.concat(rows, ignore_index=True), geometry="geometry", crs=4326)
    log(f"read {len(g)} cables from {len(PROVIDERS)} layers: "
        + ", ".join(f"{k} {v}" for k, v in counts.items()))

    unknown = sorted(set(g["grid_level"].dropna()) - set(GRID_LEVEL_DESC))
    if unknown:
        raise SystemExit(f"unmapped grid_level values {unknown}: extend GRID_LEVEL_DESC")
    g["grid_level_desc"] = [None if v is None or pd.isna(v) else GRID_LEVEL_DESC[v]
                            for v in g["grid_level"]]
    g["status_class"] = [eh.status_class(s) for s in g["status_raw"]]
    g["length_km"] = [eh.geodesic_km(x) for x in g.geometry]
    g["n_parts"] = [eh.part_count(x) for x in g.geometry]
    g["n_vertices"] = [eh.vertex_count(x) for x in g.geometry]
    _write(g, [c for c, _, _ in COLUMNS], PARQUET)
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])

    ep = eh.route_endpoints(g, EP_COLUMNS[:-1])
    log(f"endpoints: {len(ep)} points from {len(g)} cables")
    _write(ep, EP_COLUMNS, EP_PARQUET)
    eunat.check_columns(EP_PARQUET, EP_COLUMNS)


def _write(gdf, columns: list[str], dest: Path) -> None:
    """Stage, make valid, then finish through gpio so the file is GeoParquet 2.0."""
    import duckdb

    stage = TMP / f"stage-{dest.stem}.parquet"
    gdf[columns + ["geometry"]].to_parquet(stage, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    sel = ", ".join(f'"{c}"' for c in columns)
    unsorted = TMP / f"unsorted-{dest.stem}.parquet"
    con.execute(f"""COPY (SELECT {sel}, ST_AsWKB(ST_MakeValid(geometry)) AS geometry
                          FROM read_parquet('{stage}'))
                    TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)""")
    log(f"gpio check {dest.name}: " + mc.gpio_sort(unsorted, dest))
    unsorted.unlink()
    stage.unlink()


def build_tiles() -> dict:
    t = mc.tylertoo(
        PARQUET, PMTILES, layer=ID, name="EMODnet subsea power cables (actual routes)",
        description="Subsea power cable routes in European waters from EMODnet Human Activities "
                    "(Cogea Srl, with BSH, Shom and NVE)",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
        # A cable shorter than a z0 pixel (about 156 km on the ground) cannot be drawn at
        # that zoom whatever the flags say, which is why the endpoint layer exists.
        extra=["--min-zoom", "0", "--line-visibility", "0"])
    t["z0_features"] = eh.zoom_features(ID, PMTILES, 0)
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, z0 holds {t['z0_features']:,} line features")
    ep = mc.tylertoo(
        EP_PARQUET, EP_PMTILES, layer=EP_LAYER,
        name="EMODnet subsea power cables, route endpoints",
        description="First and last vertex of every published power cable route, the companion "
                    "point layer the cable styles take their legend from",
        attribution=ATTRIBUTION, include=EP_COLUMNS, max_zoom="12",
        extra=["--min-zoom", "0", "--drop-rate", "0", "--point-thinning", "0.1"])
    ep["z0_features"] = eh.zoom_features(ID, EP_PMTILES, 0)
    log(f"endpoint pmtiles {EP_PMTILES.stat().st_size:,} bytes z{ep['zmin']}-{ep['zmax']}, "
        f"z0 holds {ep['z0_features']:,} of the endpoints")
    t["endpoints"] = ep
    return t


# --- Styles ------------------------------------------------------------------
# Rust family (`infrastructure`). This collection takes the dark brown end, so it reads apart
# from emodnet-telecom-cables (mid rust) when both are open at once.
PROVIDER_COLORS = {"DE BSH-CONTIS": "#8f3a14", "FR SHOM": "#40241a", "NO NVE": "#cf6b23"}
VOLTAGE_BANDS = [(11, "#e8b98f"), (22, "#dd9459"), (66, "#cf6b23"), (132, "#a33a0f"),
                 (300, "#40241a")]
GRID_COLORS = [("transmission grid", "#40241a"), ("regional grid", "#a33a0f"),
               ("distribution grid", "#e09a5e")]
LENGTH_BANDS = [(5, "#e8b98f"), (20, "#dd9459"), (100, "#cf6b23"), (200, "#40241a")]
MONO = "#7a3a1a"

STYLES = [
    {"file": "voltage.json", "default": True, "title": "Voltage (kV)",
     "description": "Light-to-dark rust steps by `voltage_kv`: under 11 kV, 11 to 21, 22 to 65, "
                    "66 to 131, 132 to 299, and 300 kV or more. Only the Norwegian provider "
                    "publishes a voltage, so the German and French rows fall to pale grey. The "
                    "legend comes from the route endpoints, because a line layer carries none."},
    {"file": "grid-level.json", "default": False, "title": "Grid level",
     "description": "Colour by `grid_level_desc`, this catalog's English reading of NVE's "
                    "`nettnivaa`: near-black transmission grid, rust regional grid, light rust "
                    "distribution grid. Only the Norwegian rows carry it; every other row falls to "
                    "pale grey. The legend comes from the route endpoints."},
    {"file": "status.json", "default": False, "title": "Cable status",
     "description": "Colour by `status_class`, this catalog's grouping of each provider's own "
                    "status words: rust in use, grey-brown not in use, pale sand planned, light "
                    "rust approved, mid rust under construction, pale grey unknown, dark brown "
                    "\"coded, not documented\", pale warm grey not stated. Most rows are not "
                    "stated, because NVE publishes no status. The legend comes from the route "
                    "endpoints."},
    {"file": "provider.json", "default": False, "title": "National provider",
     "description": "Colour by `provider`: rust BSH-CONTIS for Germany, near-black Shom for France, "
                    "mid orange NVE for Norway. This is the honest map of the collection's "
                    "coverage. The legend comes from the route endpoints."},
    {"file": "length.json", "default": False, "title": "Route length",
     "description": "Light-to-dark rust steps by `length_km`: under 5 km, 5 to 19, 20 to 99, "
                    "100 to 199, and 200 km or more. Most Norwegian rows are short fjord and island "
                    "links; the long ones are interconnectors. The legend comes from the route "
                    "endpoints."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One dark rust colour for every cable and endpoint. Use it as a backdrop under "
                    "a vessel-track or anchoring layer. It carries no legend, because the colour is "
                    "constant."},
]


def write_styles(f) -> None:
    def style(name, colour, **kw):
        return eh.cable_style(ID, name, EP_PMTILES.name, colour, ATTRIBUTION, **kw)

    classes = [c for c, _ in f["by_status"]]
    status_pairs = [(c, eh.STATUS_COLORS[c]) for c in classes]
    provider_pairs = [(p, PROVIDER_COLORS[p]) for p, _ in f["by_provider_n"]]
    grid_present = {g for g, _, _ in f["by_grid"]}
    grid_pairs = [(g, c) for g, c in GRID_COLORS if g in grid_present]
    s = {
        "voltage.json": style("EMODnet power cables by voltage",
                              mc.step("voltage_kv", "#f2d3bb", VOLTAGE_BANDS)),
        "grid-level.json": style("EMODnet power cables by grid level",
                                 mc.match("grid_level_desc", grid_pairs, fallback="#c7bfb6")),
        "status.json": style("EMODnet power cables by status",
                             mc.match("status_class", status_pairs)),
        "provider.json": style("EMODnet power cables by national provider",
                               mc.match("provider", provider_pairs)),
        "length.json": style("EMODnet power cables by route length",
                             mc.step("length_km", "#f2d3bb", LENGTH_BANDS)),
        "monochrome.json": style("EMODnet power cables", MONO, opacity=0.8),
    }
    mc.write_style_files(CDIR, s)
    present = set(classes) | {p for p, _ in f["by_provider_n"]} | grid_present
    for branch in ([c for c, _ in status_pairs] + [p for p, _ in provider_pairs]
                   + [g for g, _ in grid_pairs]):
        if branch not in present:
            raise SystemExit(f"style branch {branch!r} does not occur in the data")


# --- Facts -------------------------------------------------------------------
def facts() -> dict:
    import duckdb

    con = duckdb.connect()
    p, e = PARQUET.as_posix(), EP_PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = {"n": q(f"SELECT count(*) FROM '{p}'")[0][0],
         "geom": q(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0],
         "endpoints": q(f"SELECT count(*) FROM '{e}'")[0][0]}
    f["by_provider"] = q(f"""SELECT provider, count(*), round(sum(length_km),1),
                                    round(median(n_vertices))
                             FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_provider_n"] = [(p_, n) for p_, n, _, _ in f["by_provider"]]
    f["by_status"] = q(f"SELECT status_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_status_raw"] = q(f"SELECT provider, coalesce(status_raw,'(null)'), count(*) FROM '{p}' "
                           "GROUP BY 1,2 ORDER BY 1,3 DESC")
    f["by_grid"] = q(f"""SELECT grid_level_desc, count(*), round(sum(length_km),1)
                         FROM '{p}' WHERE grid_level_desc IS NOT NULL
                         GROUP BY 1 ORDER BY 2 DESC""")
    f["by_type"] = q(f"SELECT coalesce(type_raw,'(null)'), count(*) FROM '{p}' "
                     "GROUP BY 1 ORDER BY 2 DESC")
    f["fill"] = q(f"""SELECT count(name), count(owner), count(voltage_kv), count(grid_level),
                             count(status_raw), count(commissioned_year), count(type_raw),
                             count(source_feature_id)
                      FROM '{p}'""")[0]
    f["volt"] = q(f"""SELECT count(*) FILTER (WHERE voltage_kv = 0),
                             round(min(voltage_kv) FILTER (WHERE voltage_kv > 0), 1),
                             round(max(voltage_kv), 1),
                             round(median(voltage_kv) FILTER (WHERE voltage_kv > 0), 1)
                      FROM '{p}'""")[0]
    f["length"] = q(f"SELECT round(min(length_km),3), round(max(length_km),1), "
                    f"round(median(length_km),1), round(sum(length_km),0) FROM '{p}'")[0]
    f["verts"] = q(f"SELECT min(n_vertices), max(n_vertices), round(median(n_vertices)), "
                   f"count(*) FILTER (WHERE n_vertices = 2) FROM '{p}'")[0]
    f["parts"] = q(f"SELECT count(*) FILTER (WHERE n_parts > 1), max(n_parts) FROM '{p}'")[0]
    f["years"] = q(f"SELECT min(commissioned_year), max(commissioned_year) FROM '{p}'")[0]
    f["owners"] = q(f"SELECT count(DISTINCT owner) FROM '{p}'")[0][0]
    f["top_owners"] = q(f"""SELECT owner, count(*), round(sum(length_km),1)
                            FROM '{p}' WHERE owner IS NOT NULL
                            GROUP BY 1 ORDER BY 2 DESC LIMIT 6""")
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    f["longest"] = q(f"""SELECT coalesce(name,'(no name)'), provider, coalesce(voltage_kv, 0),
                                round(length_km,1), n_vertices
                         FROM '{p}' ORDER BY length_km DESC LIMIT 8""")
    return f


def description(f) -> str:
    return (
        f"{f['n']:,} subsea power cable routes in European waters, from the "
        f"[EMODnet Human Activities]({eh.PORTAL}) dataset `{DATASET}` aggregated by Cogea Srl. "
        f"These are **actual surveyed routes**, so they are the layer for asking whether a vessel "
        f"is anchoring or trawling over a power cable. Coverage is a union of three national "
        f"providers and nothing else: "
        f"{', '.join(f'{p} ({n:,})' for p, n, _, _ in f['by_provider'])}. The routes total "
        f"{f['length'][3]:,.0f} km, and most of them are short Norwegian fjord and island links "
        f"rather than interconnectors. Dutch cables were removed from the dataset by Rijkswaterstaat "
        f"for security reasons and are not here. Only the Norwegian provider publishes a voltage, an "
        f"owner and a grid level, and none of the three publishes a positional accuracy. A companion "
        f"point layer holds the first and last vertex of every route, so the map styles can carry a "
        f"legend. See the [dataset record]({RECORD}) for the producer's own description and the "
        f"[agent guide](AGENTS.md) for the nearest-cable query and the caveats. "
        f"License: [Creative Commons CC-BY 4.0]({eh.LICENSE_URL}).")


def readme_body(f, tiles) -> str:
    prov = eunat.md_table(
        [(p, n, f"{km:,.1f}", f"{int(v):,}") for p, n, km, v in f["by_provider"]],
        ("`provider`", "Cables", "Total km", "Median vertices"))
    status = eunat.md_table([(s, n, eunat.pct(n, f["n"])) for s, n in f["by_status"]],
                            ("`status_class`", "Rows", "Share"))
    raw = eunat.md_table([(p, f"`{s}`", n) for p, s, n in f["by_status_raw"]],
                         ("`provider`", "`status_raw`", "Rows"))
    grid = eunat.md_table([(g, n, f"{km:,.1f}") for g, n, km in f["by_grid"]],
                          ("`grid_level_desc`", "Cables", "Total km"))
    types = eunat.md_table([(f"`{t}`", n) for t, n in f["by_type"]], ("`type_raw`", "Rows"))
    owners = eunat.md_table([(o, n, f"{km:,.1f}") for o, n, km in f["top_owners"]],
                            ("`owner`", "Cables", "Total km"))
    longest = eunat.md_table([(n, p, f"{v:,.0f}" if v else "", f"{km:,.1f}", vx)
                              for n, p, v, km, vx in f["longest"]],
                             ("Name", "Provider", "kV", "km", "Vertices"))
    fill = f["fill"]
    ep = tiles["endpoints"]
    return f"""
{description(f)}

## What a row is

One row per cable feature in one of EMODnet's three national power-cable WFS layers. The geometry
is a MultiLineString: the route as the national provider surveyed or digitized it. All
{f['geom']:,} rows carry geometry, and the z0 line tile holds {tiles['z0_features']:,} of them.

{prov}

NVE publishes four fifths of the rows, so the collection is mostly a map of the Norwegian subsea
grid. Group by `provider` before you compare anything.

## Coverage and what is missing

- **Three countries, not Europe.** Germany, France and Norway only. A gap on the map is a gap in
  the dataset, not open water.
- **The Netherlands is gone on purpose.** The record states that this version "excludes submarine
  cables in Dutch waters, which have been removed from public dissemination by Rijkswaterstaat for
  security reasons related to the protection of critical infrastructure".
- **France reaches outside Europe.** The Shom extract includes French overseas territories, so some
  `FRA` rows sit in the Pacific and the Indian Ocean and the collection bbox is wide because of
  them.
- **Attribute detail is Norwegian.** `voltage_kv` is on {fill[2]:,} rows, `owner` on {fill[1]:,} and
  `grid_level` on {fill[3]:,}, all from NVE. `status_raw` is on {fill[4]:,} rows, all but one of
  them from BSH, the last from Shom.

Attribute fill rates, counted in this release: `name` {fill[0]:,}, `owner` {fill[1]:,},
`voltage_kv` {fill[2]:,}, `grid_level` {fill[3]:,}, `status_raw` {fill[4]:,},
`commissioned_year` {fill[5]:,}, `type_raw` {fill[6]:,}, `source_feature_id` {fill[7]:,}, out of
{f['n']:,} rows.

## Voltage, grid level and owner

Voltage runs from {f['volt'][1]:,.1f} to {f['volt'][2]:,.1f} kV among the rows that state one
(median {f['volt'][3]:,.1f}). {f['volt'][0]:,} NVE rows carry 0, which means NVE stated no voltage.

{grid}

{f['owners']:,} Norwegian grid companies own cables here. The six with the most:

{owners}

`commissioned_year` runs from {f['years'][0]} to {f['years'][1]} on the {fill[5]:,} rows that state
one.

## Status

{status}

`status_raw` keeps each provider's own word or code:

{raw}

Shom publishes a bare integer on one row and nothing on the rest. The EMODnet output carries no
code list, so this catalog groups it as "coded, not documented" rather than guessing. NVE publishes
no status at all, which is why most rows read "not stated". Do not read "not stated" as "in use".

{types}

## Route geometry and its precision

Route lengths run from {f['length'][0]:,.3f} to {f['length'][1]:,.1f} km
(median {f['length'][2]:,.1f}), {f['length'][3]:,.0f} km in total. Vertex counts run from
{f['verts'][0]:,} to {f['verts'][1]:,} (median {f['verts'][2]:,.0f}), and {f['verts'][3]:,} routes
have only two vertices, which means a straight line between two points rather than a survey.
{f['parts'][0]:,} routes are published in more than one disconnected part, up to
{f['parts'][1]:,} parts.

The eight longest routes:

{longest}

## The companion endpoint layer

The Portolan data browser builds a map legend only from a fill or a circle layer, so a line-only
collection cannot carry one. This collection therefore also publishes
`{EP_PARQUET.name}` and `{EP_PMTILES.name}`: {f['endpoints']:,} points, two per cable, the first
and the last vertex of the published route. Every style here draws the lines and these points
together and takes its legend from the points.

Read them as route ends, not as landing points. A national extract often stops at the edge of the
provider's own area rather than at the shore, so an endpoint is where the published polyline ends.
`endpoint_role` says which end it is.

| File | Size |
|---|---:|
| [`{EP_PARQUET.name}`]({mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{EP_PARQUET.name}) | {EP_PARQUET.stat().st_size / 1e6:.1f} MB |
| [`{EP_PMTILES.name}`]({mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{EP_PMTILES.name}) | {EP_PMTILES.stat().st_size / 1e6:.1f} MB |

The z0 endpoint tile holds {ep['z0_features']:,} of the {f['endpoints']:,} points.

## Unfit uses

- **Not a navigation or a works product.** Do not use these routes to plan an anchoring position, a
  dredge or a cable crossing. Many routes are coarse and no provider publishes a positional
  accuracy. Ask the cable owner and read the national charts.
- **Do not count cables.** One physical circuit can appear as several rows, and a cable crossing a
  border stops at the edge of each provider's extract.
- **Do not treat voltage as complete.** It exists only for Norway, and 0 means "not stated".

## Fixing the data

The national providers own the data. The record says "Validation and quality assurance remain up to
the primary sources. Cogea simply retrieved the information available online or submitted by data
sources". Report an error through the [EMODnet Human Activities portal]({eh.PORTAL}), not against
this mirror.

## Further reading

- [EMODnet dataset record for power cables]({RECORD}) (the producer's metadata, lineage and license)
- [EMODnet Human Activities portal]({eh.PORTAL})
- [WFS GetCapabilities]({eh.CAPABILITIES}) and one of the downloads this build uses:
  [`emodnet:pcablesnve` as GeoJSON]({eh.layer_url('pcablesnve')})
- [Creative Commons CC BY 4.0]({eh.LICENSE_URL})
- The telecom companion in this catalog: `infrastructure/emodnet-telecom-cables`, built from the
  same service and the same license
- This catalog's research dossier:
  [docs/research/cables.md]({mc.REPO}/blob/main/docs/research/cables.md), section "EMODnet Human
  Activities cables (Europe)"
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    ep_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{EP_PARQUET.name}"
    status_map = "\n".join(f"| `{k}` | {v} |" for k, v in sorted(eh.STATUS_CLASS.items()))
    grid_map = "\n".join(f"| `{k}` | {v} |" for k, v in sorted(GRID_LEVEL_DESC.items()))
    return f"""# Agent guide: EMODnet subsea power cables (actual routes)

{f['n']:,} MultiLineString rows, one per cable feature, from three national providers in one table.
GeoParquet 2.0, WKB geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
CC BY 4.0, so attribute "{ATTRIBUTION}".

- Lines: `{url}`
- Route endpoints, {f['endpoints']:,} points, two per cable: `{ep_url}`

## Keys

| Column | Use |
|---|---|
| `cable_id` | Unique in this release, and the join key between the line table and the endpoint table. The WFS feature id, which the providers renumber on rebuild. |
| `source_feature_id` | The provider's own id, on every row: a BSH UUID, a Shom INSPIRE identifier, or an NVE SOSI local identifier. |
| `provider` | The unit of coverage and of attribute quality. Only NVE publishes voltage, owner and grid level. |
| `provider_country_iso3` | The publishing agency's country, not the country of the water. |

## Quirks a query will hit

- `voltage_kv`, `owner`, `grid_level` and `commissioned_year` come from NVE only.
- `voltage_kv` = 0 on {f['volt'][0]:,} rows and means "not stated". Filter `voltage_kv > 0`.
- `status_class` is "not stated" on {dict(f['by_status']).get(eh.UNSTATED, 0):,} rows, because NVE
  publishes no status. Do not read that as "in use".
- `name` is null on {f['n'] - f['fill'][0]:,} rows, and Shom publishes no name at all.
- `length_km` is derived from the published polyline. {f['verts'][3]:,} routes have two vertices, so
  their length is a straight-line distance.
- The bbox is wide, because the Shom extract reaches the French overseas territories. Filter on
  `provider` or a bbox for European waters only.
- Dutch cables are absent by the producer's decision.

## `status_class` mapping

Derived by this catalog from `status_raw`. A value not in this table, such as Shom's `4`, becomes
`{eh.CODED}`. A null or blank becomes `{eh.UNSTATED}`.

| `status_raw` | `status_class` |
|---|---|
{status_map}

## `grid_level_desc` mapping

A translation of NVE's Norwegian terms by this catalog, not a decode of a published code list.
`Reginalnett` is NVE's own spelling.

| `grid_level` | `grid_level_desc` |
|---|---|
{grid_map}

## Recipes (tested against this release)

**Nearest power cable to a vessel position.** A point is never inside a line, so ask for a
distance. `ST_Distance_Sphere` takes two points, so project both geometries to ETRS89-LAEA
(EPSG:3035), where `ST_Distance` returns metres. That projection is correct for European waters,
which is where nearly all of this dataset lives:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(5.70, 59.89) AS g)         -- Hardangerfjord approaches
SELECT c.cable_id, c.name, c.provider, c.voltage_kv, round(c.length_km, 1) AS length_km,
       round(ST_Distance(ST_Transform(c.geometry, 'OGC:CRS84', 'EPSG:3035', always_xy := true),
                         ST_Transform(pos.g, 'OGC:CRS84', 'EPSG:3035', always_xy := true))) AS metres
FROM read_parquet('{url}') c, pos
WHERE ST_DWithin(c.geometry, pos.g, 0.5)                -- degrees: a cheap pre-filter
ORDER BY metres
LIMIT 5;
```

**The same question without a projection**, anywhere on Earth. It measures to the nearest vertex of
the route rather than to the nearest point on it, so it reads a little long:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(5.70, 59.89) AS g),
     v AS (SELECT cable_id, name, provider,
                  unnest(ST_Dump(ST_Points(geometry))) AS pt
           FROM read_parquet('{url}')
           WHERE ST_DWithin(geometry, (SELECT g FROM pos), 0.5))
SELECT cable_id, name, provider,
       round(min(ST_Distance_Sphere(pt.geom, (SELECT g FROM pos)))) AS metres_to_nearest_vertex
FROM v GROUP BY 1, 2, 3 ORDER BY metres_to_nearest_vertex LIMIT 5;
```

**How many power cables lie within 5 km of each of several vessel positions?**

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (257123456, 5.70, 59.89),    -- Norwegian fjord
         (211234567, 11.05, 54.03),   -- Baltic, near the Baltic Cable
         (538001234, -25.0, 45.0)     -- mid Atlantic, outside the coverage
)
SELECT v.mmsi, count(c.cable_id) AS cables_within_5km,
       max(c.voltage_kv) AS highest_kv,
       min(coalesce(c.name, c.provider)) AS example
FROM vessels v
LEFT JOIN read_parquet('{url}') c
  ON ST_DWithin(ST_Transform(c.geometry, 'OGC:CRS84', 'EPSG:3035', always_xy := true),
                ST_Transform(ST_Point(v.lon, v.lat), 'OGC:CRS84', 'EPSG:3035', always_xy := true), 5000)
GROUP BY 1 ORDER BY 1;
```

**Cable kilometres by grid level, for the Norwegian rows:**

```sql
SELECT grid_level_desc, count(*) AS cables, round(sum(length_km), 1) AS km,
       round(median(voltage_kv), 1) AS median_kv
FROM read_parquet('{url}')
WHERE grid_level_desc IS NOT NULL
GROUP BY 1 ORDER BY km DESC;
```

**Join the endpoint table back to the lines:**

```sql
SELECT e.endpoint_role, count(*) AS points, round(avg(c.length_km), 1) AS mean_cable_km
FROM read_parquet('{ep_url}') e
JOIN read_parquet('{url}') c USING (cable_id)
GROUP BY 1 ORDER BY 1;
```

## How this file was built

`tools/collections/build_emodnet-power-cables.py` downloads the three layers from the EMODnet
Human Activities WFS as GeoJSON in EPSG:4326, checks `numberMatched` against `numberReturned` for
each, maps each provider's columns onto one harmonized set, derives `status_class`,
`grid_level_desc`, `length_km`, `n_parts` and `n_vertices`, turns NVE's `driftsatta` = 0 into a
null year, runs `ST_MakeValid`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 2.0
--compression zstd`. Every longitude is inside -180..180 and no feature spans more than 180 degrees
of longitude, so nothing crosses the antimeridian. The endpoint table is built from the first and
last vertex of each route. Tiles:

```
{tiles['command']}
```

```
{tiles['endpoints']['command']}
```

The endpoint layer is tiled with `--drop-rate 0 --point-thinning 0.1`, which keeps the coarse zooms
dense: its z0 tile holds {tiles['endpoints']['z0_features']:,} of the {f['endpoints']:,} points.
A cable shorter than a z0 pixel, about 156 km on the ground, cannot be drawn at that zoom at all,
which is why the point layer carries the world view.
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
                   "endpoints": {"command": "(skipped)", "z0_features": 0}})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "MultiLineString (WKB, OGC:CRS84), the cable route as the WFS served it in "
                        "EPSG:4326, passed through `ST_MakeValid`."},
        {"name": "bbox", "type": "struct",
         "description": "Derived. GeoParquet bounding-box covering column (xmin, ymin, xmax, ymax)."},
    ]
    ep_key, ep_asset = mc.data_asset(
        EP_PARQUET, "Route endpoints, GeoParquet (points)", row_count=f["endpoints"],
        description="Two points per cable: the first and the last vertex of the published route. "
                    "Join to the line table on `cable_id`. These are route ends, not "
                    "producer-published landing points.",
        key="data-endpoints")
    extra_assets = {
        ep_key: ep_asset,
        "pmtiles-endpoints": {
            "href": f"./{EP_PMTILES.name}", "type": "application/vnd.pmtiles",
            "title": f"Route endpoints, PMTiles (layer: {EP_LAYER})",
            "description": "The companion point layer every style in this collection draws, so the "
                           "map can carry a legend that a line layer cannot.",
            "roles": ["visual"],
            "file:size": EP_PMTILES.stat().st_size, "file:checksum": mc.checksum(EP_PMTILES),
            "pmtiles:layers": list(mc.pmtiles_layers(EP_PMTILES)),
        },
    }
    eh.finish(
        ID, title="Subsea power cables in European waters (EMODnet Human Activities)",
        description=description(f),
        keywords=["submarine cables", "power cables", "interconnectors", "subsea cables",
                  "offshore infrastructure", "EMODnet", "Europe", "actual routes"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=("2015-01-15T00:00:00Z", "2026-11-02T00:00:00Z"), row_count=f["n"],
        data_title="EMODnet subsea power cable routes, GeoParquet (lines)",
        pmtiles_title=f"EMODnet subsea power cable routes, PMTiles (layer: {ID})",
        extra_assets=extra_assets, extra_fields={"maritime:source_dataset": DATASET})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
