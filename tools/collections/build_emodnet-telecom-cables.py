#!/usr/bin/env python3
"""Build the `infrastructure/emodnet-telecom-cables` collection end to end.

    python tools/collections/build_emodnet-telecom-cables.py [--refresh] [--skip-tiles]

Downloads the six national telecommunication-cable layers of the EMODnet Human Activities
WFS into sources/emodnet-telecom-cables/, harmonizes them into one table, and writes

  staging/publish/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.{parquet,pmtiles}
  staging/publish/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables-endpoints.{parquet,pmtiles}
  catalog/infrastructure/emodnet-telecom-cables/{collection.json,README.md,AGENTS.md,styles/*.json}

The endpoint layer exists because the Portolan browser derives a legend only from a fill or
circle layer. A line-only collection would carry none, so every style here draws the cable
lines and the route endpoints together and takes its legend from the points.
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

ID = "emodnet-telecom-cables"
OUT = mc.publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
EP_PARQUET = OUT / f"{ID}-endpoints.parquet"
EP_PMTILES = OUT / f"{ID}-endpoints.pmtiles"
EP_LAYER = f"{ID}-endpoints"
CDIR = mc.catalog_dir(ID)
TMP = mc.tmp_dir(ID)
ATTRIBUTION = ("EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, "
               "ES CICA, FR Shom, FR SIGCables / Orange, MT IOI-MOC, UK OGA), CC BY 4.0")
RECORD = "https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de"
DATASET = "EMODnet_HA_Cables_Telecommunication_20261102"

# One entry per WFS layer: the provider label the service's own layer title uses, the
# provider's country, and how its columns map onto the harmonized table.
PROVIDERS = {
    "bshcontiscables": dict(
        provider="DE BSH-CONTIS", iso3="DEU", name="name_", type_raw="featurespe",
        source_class="featuretyp", status_raw="status", feature_id="uuid"),
    "cicacables": dict(
        provider="ES CICA", iso3="ESP", name="name", source_length="length"),
    "shomcables": dict(
        provider="FR SHOM", iso3="FRA", type_raw="catcbl", status_raw="status",
        feature_id="inspireid"),
    "sigcables": dict(
        provider="FR SIGCables", iso3="FRA", name="name", status_raw="status",
        feature_id="sgc_id", source_length="length", install="inst_year", dismantle="dism_year"),
    "maltacables": dict(
        provider="MT IOI-MOC", iso3="MLT", name="name"),
    "ukfibrecables": dict(
        provider="UK OGA", iso3="GBR", name="pipe_name", description="desc_", type_raw="fluid",
        status_raw="status", operator="operator", feature_id="id", install="year",
        dismantle="end_date"),
}
LAYERS = list(PROVIDERS)


def log(msg):
    mc.log(ID, msg)


S57 = ("[IHO S-57 Appendix A](https://iho.int/en/s-57-appendix-a-use-of-the-object-catalogue) "
       "defines an attribute with the same acronym")

COLUMNS = [
    ("cable_id", "string",
     "Derived. The WFS feature id, `<layer>.<n>`, for example `shomcables.1`. Unique in this "
     "release. The providers renumber their features when EMODnet rebuilds the layer, so do not "
     "use it as a key across releases."),
    ("source_layer", "string",
     "Derived. The WFS layer the row came from, one of `emodnet:bshcontiscables`, "
     "`emodnet:cicacables`, `emodnet:shomcables`, `emodnet:sigcables`, `emodnet:maltacables`, "
     f"`emodnet:ukfibrecables`. All six belong to the one dataset `{DATASET}`."),
    ("provider", "string",
     "Derived. The provider label from the service's own layer title, for example "
     "`Telecommunication Cables - DE BSH-CONTIS` gives `DE BSH-CONTIS`. It is the unit of coverage "
     "and of attribute quality: each provider publishes a different set of attributes."),
    ("provider_country_iso3", "string",
     "Derived. ISO 3166-1 alpha-3 code of the provider's country. It is the country of the agency "
     "that published the route, not of the water the cable lies in: Shom's extract reaches French "
     "overseas territories in the Pacific and the Indian Ocean."),
    ("name", "string",
     "Source column, named differently by provider: `name_` for BSH, `name` for CICA, SIGCables "
     "and Malta, `pipe_name` for the UK. The cable's name where the provider gives one. Shom "
     "publishes no name at all. CICA publishes a category instead of a name, the Spanish for "
     "\"abandoned telephone cables\" or \"operational telephone cables\"."),
    ("description", "string",
     "Source column `desc_`, from the UK OGA layer only. Free text saying what the cable connects, "
     "for example `EIDER PLATFORM TO OTTER TEMPLATE POWER CABLE P1`. Null for every other provider."),
    ("operator", "string",
     "Source column `operator`, from the UK OGA layer only, where it names the field operator "
     "rather than a telecom carrier. Null for every other provider."),
    ("type_raw", "string",
     "Source column holding the provider's own cable type, as published and not decoded: BSH "
     "`featurespe` (`FiberOpticDataCable`, `CoaxDataCable`, `Unknown`), UK `fluid` (`FIBRE`), Shom "
     f"`catcbl` as text (`0` or `4`, an integer code with no code list in the EMODnet output; {S57}, "
     "`CATCBL`, but neither value reads as a telecom cable under it, so this catalog does not "
     "decode it). Null for CICA, SIGCables and Malta."),
    ("source_class", "string",
     "Source column `featuretyp`, from the BSH layer only: `Data Cables`. BSH uses it to separate "
     "its telecom cables from its power cables, which are a different WFS layer and a different "
     "collection here."),
    ("status_raw", "string",
     "Source column `status`, as the provider publishes it and not harmonized: BSH `inUse`, "
     "`OutOfUse`, `Approved`, `Unknown`; UK `ACTIVE`, `PRECOMMISSION`, `ABANDONED`; Shom and "
     f"SIGCables bare integer codes with no code list in the EMODnet output ({S57}, `STATUS`, but "
     "neither provider states that it follows it). Null for CICA and Malta, which publish no status."),
    ("status_class", "string",
     "Derived. `status_raw` grouped into one vocabulary: in use, not in use, approved, not yet "
     "commissioned, unknown, \"coded, not documented\" for the bare integer codes, and \"not "
     "stated\" where the provider publishes no status. The full mapping is in [AGENTS.md](AGENTS.md)."),
    ("install_year", "int32",
     "Derived. The year the cable was installed, read from SIGCables `inst_year` (a `DD/MM/YYYY` "
     "string) and the UK layer's `year`. Null for the four providers that publish no date, so most "
     "rows are null."),
    ("dismantle_year", "int32",
     "Derived. The year the cable was dismantled, read from SIGCables `dism_year` (a `DD/MM/YYYY` "
     "string, blank where the cable is still there) and the UK layer's `end_date`. Null on nearly "
     "every row."),
    ("source_length_raw", "string",
     "Source column `length`, from CICA and SIGCables only, kept as published text. Neither "
     "provider states a unit, and the two sets of values are not on the same scale, so this catalog "
     "does not convert it. Use the derived `length_km` instead."),
    ("length_km", "double",
     "Derived. Length of the route in kilometres, measured on the WGS 84 ellipsoid with "
     "`pyproj.Geod.geometry_length`. It is the length of the published polyline, so a coarse route "
     "reads shorter than the cable really is."),
    ("n_parts", "int32",
     "Derived. The number of line parts in the MultiLineString. More than one means the provider "
     "published the route in disconnected pieces."),
    ("n_vertices", "int32",
     "Derived. The number of coordinates in the route. It is the best available measure of how "
     "finely a provider surveyed a cable: a two-vertex route is a straight line between two points, "
     "not a survey."),
    ("source_feature_id", "string",
     "Source column holding the provider's own identifier, as text: BSH `uuid`, Shom `inspireid` "
     "(an INSPIRE identifier such as `FR 0000165900 00001`), SIGCables `sgc_id`, UK `id`. Null for "
     "CICA and Malta, which publish none."),
]
TILE_PROPS = ["cable_id", "provider", "provider_country_iso3", "name", "description", "operator",
              "type_raw", "status_raw", "status_class", "install_year", "length_km", "n_vertices"]
EP_COLUMNS = ["cable_id", "source_layer", "provider", "provider_country_iso3", "name",
              "status_class", "length_km", "endpoint_role"]


def build_parquet() -> dict:
    import duckdb
    import geopandas as gpd
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    counts = {}
    for layer, spec in PROVIDERS.items():
        g = eh.read_layer(ID, layer, force=ARGS.refresh)
        counts[spec["provider"]] = len(g)
        out = gpd.GeoDataFrame({"geometry": g.geometry}, geometry="geometry", crs=4326)
        out["cable_id"] = g["_fid"]
        out["source_layer"] = g["_layer"]
        out["provider"] = spec["provider"]
        out["provider_country_iso3"] = spec["iso3"]
        for col in ("name", "description", "operator", "type_raw", "source_class", "status_raw",
                    "source_feature_id"):
            src = spec.get("feature_id" if col == "source_feature_id" else col)
            out[col] = _as_text(g[src]) if src else pd.Series([None] * len(g), dtype="string")
        out["source_length_raw"] = (_as_text(g[spec["source_length"]]) if
                                    spec.get("source_length") else
                                    pd.Series([None] * len(g), dtype="string"))
        out["install_year"] = _year(g[spec["install"]]) if spec.get("install") else pd.Series(
            [pd.NA] * len(g), dtype="Int32")
        out["dismantle_year"] = _year(g[spec["dismantle"]]) if spec.get("dismantle") else pd.Series(
            [pd.NA] * len(g), dtype="Int32")
        rows.append(out)
    g = gpd.GeoDataFrame(pd.concat(rows, ignore_index=True), geometry="geometry", crs=4326)
    log(f"read {len(g)} cables from {len(PROVIDERS)} layers: "
        + ", ".join(f"{k} {v}" for k, v in counts.items()))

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
    return {"counts": counts, "endpoints": len(ep)}


def _as_text(series):
    """A source column as text, without a float's trailing `.0`.

    Shom publishes its `catcbl` and the UK its `id` as numbers. Keeping them as the integers
    the provider shows on its own portal makes the column readable and keeps a join working.
    """
    import pandas as pd

    out = []
    for v in series:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            out.append(None)
        elif isinstance(v, float) and v.is_integer():
            out.append(str(int(v)))
        else:
            out.append(str(v))
    return pd.Series(out, dtype="string")


def _year(series):
    """A four-digit year from a `DD/MM/YYYY` string, an ISO timestamp, or a bare year."""
    import pandas as pd

    out = []
    for v in series:
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            out.append(pd.NA)
            continue
        if hasattr(v, "year"):          # pyogrio parses some date columns for us
            out.append(int(v.year))
            continue
        s = str(v).strip()
        if "/" in s:
            out.append(int(s.split("/")[-1]))
        elif len(s) >= 4 and s[:4].isdigit():
            out.append(int(s[:4]))
        else:
            out.append(pd.NA)
    return pd.Series(out, dtype="Int32")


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
        PARQUET, PMTILES, layer=ID, name="EMODnet telecommunication cables (actual routes)",
        description="Subsea telecommunication cable routes in European waters from EMODnet Human "
                    "Activities (Cogea Srl and six national providers)",
        attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
        # --line-visibility 0 keeps every route that the tile grid can hold. A cable shorter
        # than a z0 pixel (about 156 km on the ground) still cannot be drawn there, which is
        # why this collection also tiles the route endpoints.
        extra=["--min-zoom", "0", "--line-visibility", "0"])
    t["z0_features"] = eh.zoom_features(ID, PMTILES, 0)
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, z0 holds {t['z0_features']:,} line features")
    ep = mc.tylertoo(
        EP_PARQUET, EP_PMTILES, layer=EP_LAYER,
        name="EMODnet telecommunication cables, route endpoints",
        description="First and last vertex of every published telecom cable route, the companion "
                    "point layer the cable styles take their legend from",
        attribution=ATTRIBUTION, include=EP_COLUMNS, max_zoom="12",
        extra=["--min-zoom", "0", "--drop-rate", "0", "--point-thinning", "0.1"])
    ep["z0_features"] = eh.zoom_features(ID, EP_PMTILES, 0)
    log(f"endpoint pmtiles {EP_PMTILES.stat().st_size:,} bytes z{ep['zmin']}-{ep['zmax']}, "
        f"z0 holds {ep['z0_features']:,} of the endpoints")
    t["endpoints"] = ep
    return t


# --- Styles ------------------------------------------------------------------
# Rust family (`infrastructure`). This collection takes the mid rust of the family;
# emodnet-power-cables takes the dark brown end, emodnet-wind-farms the warm orange and
# emodnet-oil-gas-installations the brown-red.
PROVIDER_COLORS = {"DE BSH-CONTIS": "#8f3a14", "ES CICA": "#cf6b23", "FR SHOM": "#40241a",
                   "FR SIGCables": "#dd9459", "MT IOI-MOC": "#b8902f", "UK OGA": "#7a2f3a"}
LENGTH_BANDS = [(10, "#e8b98f"), (50, "#dd9459"), (200, "#cf6b23"), (1000, "#a33a0f")]
DETAIL_BANDS = [(10, "#e8b98f"), (50, "#dd9459"), (200, "#cf6b23"), (1000, "#40241a")]
MONO = "#b2491f"

STYLES = [
    {"file": "status.json", "default": True, "title": "Cable status",
     "description": "Colour by `status_class`, this catalog's grouping of each provider's own "
                    "status words: rust in use, grey-brown not in use, light rust approved, ochre "
                    "not yet commissioned, pale grey unknown, dark brown \"coded, not documented\" "
                    "where the provider publishes a bare integer, pale warm grey not stated. The "
                    "legend comes from the route endpoints, because a line layer carries none."},
    {"file": "provider.json", "default": False, "title": "National provider",
     "description": "Colour by `provider`, the agency that published the route: BSH-CONTIS for "
                    "Germany, CICA for Spain, Shom and Orange SIGCables for France, IOI-MOC for "
                    "Malta, the UK OGA for the United Kingdom. This is the honest map of the "
                    "collection's coverage. The legend comes from the route endpoints."},
    {"file": "length.json", "default": False, "title": "Route length",
     "description": "Light-to-dark rust steps by `length_km`: under 10 km, 10 to 49, 50 to 199, "
                    "200 to 999, and 1,000 km or more. Short routes are usually a platform or "
                    "landfall link, long ones a trunk cable. The legend comes from the route "
                    "endpoints."},
    {"file": "detail.json", "default": False, "title": "Survey detail (vertices per route)",
     "description": "Light-to-dark steps by `n_vertices`, the number of coordinates in the "
                    "published route: under 10, 10 to 49, 50 to 199, 200 to 999, and 1,000 or more. "
                    "It is the only measure of positional care any provider offers. A pale route "
                    "with under 10 vertices is a sketch, not a survey. The legend comes from the "
                    "route endpoints."},
    {"file": "monochrome.json", "default": False, "title": "Plain overlay",
     "description": "One rust colour for every cable and endpoint. Use it as a backdrop under a "
                    "vessel-track or anchoring layer. It carries no legend, because the colour is "
                    "constant."},
]


def write_styles(f) -> None:
    def style(name, colour, **kw):
        return eh.cable_style(ID, name, EP_PMTILES.name, colour, ATTRIBUTION, **kw)

    classes = [c for c, _ in f["by_status"]]
    status_pairs = [(c, eh.STATUS_COLORS[c]) for c in classes]
    provider_pairs = [(p, PROVIDER_COLORS[p]) for p, _ in f["by_provider_n"]]
    s = {
        "status.json": style("EMODnet telecom cables by status",
                             mc.match("status_class", status_pairs)),
        "provider.json": style("EMODnet telecom cables by national provider",
                               mc.match("provider", provider_pairs)),
        "length.json": style("EMODnet telecom cables by route length",
                             mc.step("length_km", "#f2d3bb", LENGTH_BANDS)),
        "detail.json": style("EMODnet telecom cables by survey detail",
                             mc.step("n_vertices", "#f2d3bb", DETAIL_BANDS)),
        "monochrome.json": style("EMODnet telecom cables", MONO, opacity=0.8),
    }
    mc.write_style_files(CDIR, s)
    for branch in [c for c, _ in status_pairs] + [p for p, _ in provider_pairs]:
        if branch not in set(classes) | {p for p, _ in f["by_provider_n"]}:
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
    f["by_type"] = q(f"SELECT coalesce(type_raw,'(null)'), count(*) FROM '{p}' "
                     "GROUP BY 1 ORDER BY 2 DESC")
    f["fill"] = q(f"""SELECT count(name), count(description), count(operator), count(type_raw),
                             count(status_raw), count(install_year), count(dismantle_year),
                             count(source_length_raw), count(source_feature_id)
                      FROM '{p}'""")[0]
    f["length"] = q(f"SELECT round(min(length_km),3), round(max(length_km),1), "
                    f"round(median(length_km),1), round(sum(length_km),0) FROM '{p}'")[0]
    f["verts"] = q(f"SELECT min(n_vertices), max(n_vertices), round(median(n_vertices)), "
                   f"count(*) FILTER (WHERE n_vertices = 2) FROM '{p}'")[0]
    f["parts"] = q(f"SELECT count(*) FILTER (WHERE n_parts > 1), max(n_parts) FROM '{p}'")[0]
    f["degenerate"] = q(f"SELECT count(*) FROM '{p}' WHERE length_km < 0.001")[0][0]
    f["years"] = q(f"SELECT min(install_year), max(install_year) FROM '{p}'")[0]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) "
                       f"FROM '{p}'")[0])
    f["longest"] = q(f"""SELECT coalesce(name,'(no name)'), provider, status_class,
                                round(length_km,1), n_vertices
                         FROM '{p}' ORDER BY length_km DESC LIMIT 8""")
    return f


def description(f) -> str:
    return (
        f"{f['n']:,} subsea telecommunication cable routes in European waters, from the "
        f"[EMODnet Human Activities]({eh.PORTAL}) dataset `{DATASET}` aggregated by Cogea Srl. "
        f"These are **actual surveyed routes**, not the schematic great-circle arcs a global cable "
        f"map draws, so they are the right layer for asking whether a vessel is anchoring or "
        f"trawling over a cable. Coverage is a union of six national providers and nothing else: "
        f"{', '.join(f'{p} ({n:,})' for p, n, _, _ in f['by_provider'])}. The routes total "
        f"{f['length'][3]:,.0f} km. Dutch cables were removed from the dataset by Rijkswaterstaat "
        f"for security reasons and are not here. Attribute detail changes by provider, and two "
        f"providers publish a bare integer status code with no code list, which this mirror leaves "
        f"undecoded. A companion point layer holds the first and last vertex of every route, so the "
        f"map styles can carry a legend. See the [dataset record]({RECORD}) for the producer's own "
        f"description and the [agent guide](AGENTS.md) for the nearest-cable query and the caveats. "
        f"License: [Creative Commons CC-BY 4.0]({eh.LICENSE_URL}).")


def readme_body(f, tiles) -> str:
    prov = eunat.md_table(
        [(p, n, f"{km:,.1f}", f"{int(v):,}") for p, n, km, v in f["by_provider"]],
        ("`provider`", "Cables", "Total km", "Median vertices"))
    status = eunat.md_table([(s, n, eunat.pct(n, f["n"])) for s, n in f["by_status"]],
                            ("`status_class`", "Rows", "Share"))
    raw = eunat.md_table([(p, f"`{s}`", n) for p, s, n in f["by_status_raw"]],
                         ("`provider`", "`status_raw`", "Rows"))
    types = eunat.md_table([(f"`{t}`", n) for t, n in f["by_type"]], ("`type_raw`", "Rows"))
    longest = eunat.md_table(f["longest"],
                             ("Name", "Provider", "Status", "km", "Vertices"))
    fill = f["fill"]
    ep = tiles["endpoints"]
    return f"""
{description(f)}

## What a row is

One row per cable feature in one of EMODnet's six national telecom-cable WFS layers. The geometry
is a MultiLineString: the route as the national provider surveyed or digitized it. All
{f['geom']:,} rows carry geometry, and the z0 line tile holds {tiles['z0_features']:,} of them.

{prov}

Each provider is a separate upstream dataset with its own attributes, its own vintage and its own
vocabulary. `provider` is therefore the first column to group by, and the table above is also the
honest statement of what this collection covers.

## Coverage and what is missing

- **Six countries, not Europe.** Germany, Spain, France, Malta and the United Kingdom only. There
  is no cable where no provider published one, so a gap on the map is a gap in the dataset.
- **The Netherlands is gone on purpose.** The record states that this version "excludes submarine
  cables in Dutch waters, which have been removed from public dissemination by Rijkswaterstaat for
  security reasons related to the protection of critical infrastructure".
- **France reaches far outside Europe.** The Shom and SIGCables extracts include French overseas
  territories, so `provider_country_iso3` = `FRA` rows appear in the Pacific, the Caribbean and the
  Indian Ocean. The collection bbox is global because of them.
- **The UK layer is not only telecom.** Its `fluid` value is `FIBRE` throughout, but several
  `pipe_name` values read `... POWER CABLE ...` or `... UMBILICAL`, so the UK rows are platform
  service cables more than carrier trunk cables.
- **For a global picture**, use the TeleGeography collections in this catalog's `infrastructure`
  group. Those are schematic routes with worldwide coverage; this one is actual routes with
  European coverage.

Attribute fill rates, counted in this release: `name` {fill[0]:,}, `description` {fill[1]:,},
`operator` {fill[2]:,}, `type_raw` {fill[3]:,}, `status_raw` {fill[4]:,},
`install_year` {fill[5]:,}, `dismantle_year` {fill[6]:,}, `source_length_raw` {fill[7]:,},
`source_feature_id` {fill[8]:,}, out of {f['n']:,} rows.

## Status

{status}

`status_raw` keeps each provider's own word or code:

{raw}

Shom and SIGCables publish bare integers. The EMODnet output carries no code list for them, and
neither provider states that it follows a published one, so this catalog groups them as "coded, not
documented" rather than guessing. [IHO S-57 Appendix A](https://iho.int/en/s-57-appendix-a-use-of-the-object-catalogue)
defines `STATUS` and `CATCBL` attributes with the same acronyms, and Shom is a hydrographic office,
but the values present do not read sensibly as telecom cables under that catalogue, so the mapping
stays unmade. If you know the code list, please
[open an issue]({mc.REPO}/issues).

{types}

## Route geometry and its precision

Route lengths run from {f['length'][0]:,.3f} to {f['length'][1]:,.1f} km
(median {f['length'][2]:,.1f}), {f['length'][3]:,.0f} km in total. Vertex counts run from
{f['verts'][0]:,} to {f['verts'][1]:,} (median {f['verts'][2]:,.0f}), and {f['verts'][3]:,} routes
have only two vertices, which means a straight line between two points rather than a survey.
{f['parts'][0]:,} routes are published in more than one disconnected part, up to
{f['parts'][1]:,} parts. {f['degenerate']:,} route has a length of zero, because its two vertices
sit on the same coordinate.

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
`endpoint_role` says which end it is. For real landing points, use the TeleGeography landing-points
collection in this catalog.

| File | Size |
|---|---:|
| [`{EP_PARQUET.name}`]({mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{EP_PARQUET.name}) | {EP_PARQUET.stat().st_size / 1e6:.1f} MB |
| [`{EP_PMTILES.name}`]({mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{EP_PMTILES.name}) | {EP_PMTILES.stat().st_size / 1e6:.1f} MB |

The z0 endpoint tile holds {ep['z0_features']:,} of the {f['endpoints']:,} points.

## Unfit uses

- **Not a navigation or a works product.** Do not use these routes to plan an anchoring position, a
  dredge or a cable crossing. Vertex counts show that many routes are coarse, and no provider
  publishes a positional accuracy. Ask the cable owner and read the national charts.
- **Do not count cables.** One physical cable can appear as several rows in one provider and again
  in another, and a trunk cable crossing a border stops at the edge of each provider's extract.
- **Do not read a null status as in use.** {dict(f['by_status']).get(eh.UNSTATED, 0):,} rows state
  no status at all.

## Fixing the data

The national providers own the data. The record says "Validation and quality assurance remain up to
the primary sources. Cogea simply retrieved the information available online or submitted by data
sources". Report an error through the [EMODnet Human Activities portal]({eh.PORTAL}), not against
this mirror.

## Further reading

- [EMODnet dataset record for telecommunication cables]({RECORD}) (the producer's metadata, lineage
  and license)
- [EMODnet Human Activities portal]({eh.PORTAL})
- [WFS GetCapabilities]({eh.CAPABILITIES}) and one of the downloads this build uses:
  [`emodnet:shomcables` as GeoJSON]({eh.layer_url('shomcables')})
- [Creative Commons CC BY 4.0]({eh.LICENSE_URL})
- This catalog's research dossier:
  [docs/research/cables.md]({mc.REPO}/blob/main/docs/research/cables.md), section "EMODnet Human
  Activities cables (Europe)"
"""


def agents_md(f, tiles) -> str:
    url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{PARQUET.name}"
    ep_url = f"{mc.PUBLIC_BASE}/{mc.coll_path(ID)}/{EP_PARQUET.name}"
    mapping = "\n".join(f"| `{k}` | {v} |" for k, v in sorted(eh.STATUS_CLASS.items()))
    return f"""# Agent guide: EMODnet telecommunication cables (actual routes)

{f['n']:,} MultiLineString rows, one per cable feature, from six national providers in one table.
GeoParquet 2.0, WKB geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
CC BY 4.0, so attribute "{ATTRIBUTION}".

- Lines: `{url}`
- Route endpoints, {f['endpoints']:,} points, two per cable: `{ep_url}`

## Keys

| Column | Use |
|---|---|
| `cable_id` | Unique in this release, and the join key between the line table and the endpoint table. The WFS feature id, which the providers renumber on rebuild. |
| `source_feature_id` | The provider's own id, where it publishes one ({f['fill'][8]:,} rows). Shom's is an INSPIRE identifier. |
| `provider` | The unit of coverage and of attribute quality. Group by it before you compare anything. |
| `provider_country_iso3` | The publishing agency's country, not the country of the water. |

## Quirks a query will hit

- `name` is null on {f['n'] - f['fill'][0]:,} rows, and Shom publishes no name at all. CICA's
  `name` is a Spanish category string, not a cable name.
- `status_raw` mixes words and bare integer codes. Use `status_class`, and treat
  "coded, not documented" as unknown.
- `length_km` is derived from the published polyline. {f['verts'][3]:,} routes have two vertices, so
  their length is a straight-line distance.
- The bbox is global, because the French extracts reach the overseas territories. Filter on
  `provider` or a bbox if you want European waters only.
- Dutch cables are absent by the producer's decision.
- One physical cable can be several rows. Never count rows as cables.

## `status_class` mapping

Derived by this catalog from `status_raw`. A value not in this table, such as Shom's `4` or
SIGCables' `1`, becomes `{eh.CODED}`. A null or blank becomes `{eh.UNSTATED}`.

| `status_raw` | `status_class` |
|---|---|
{mapping}

## Recipes (tested against this release)

**Nearest cable to a vessel position.** This is the main join for a cable collection: a point is
never inside a line, so ask for a distance. `ST_Distance_Sphere` takes two points, so project both
geometries to ETRS89-LAEA (EPSG:3035), where `ST_Distance` returns metres. That projection is
correct for European waters, which is where this dataset lives; for the French overseas rows, use
the vertex query below instead:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(1.52, 51.08) AS g)         -- Dover Strait
SELECT c.cable_id, c.name, c.provider, c.status_class, round(c.length_km, 1) AS length_km,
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
WITH pos AS (SELECT ST_Point(1.52, 51.08) AS g),
     v AS (SELECT cable_id, name, provider,
                  unnest(ST_Dump(ST_Points(geometry))) AS pt
           FROM read_parquet('{url}')
           WHERE ST_DWithin(geometry, (SELECT g FROM pos), 0.5))
SELECT cable_id, name, provider,
       round(min(ST_Distance_Sphere(pt.geom, (SELECT g FROM pos)))) AS metres_to_nearest_vertex
FROM v GROUP BY 1, 2, 3 ORDER BY metres_to_nearest_vertex LIMIT 5;
```

**How many cables lie within 5 km of each of several vessel positions?**

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (244123456, 1.52, 51.08),    -- Dover Strait
         (211234567, 7.90, 54.10),    -- German Bight, nothing published near
         (538001234, -25.0, 45.0)     -- mid Atlantic, outside the coverage
)
SELECT v.mmsi, count(c.cable_id) AS cables_within_5km,
       min(coalesce(c.name, c.provider)) AS example
FROM vessels v
LEFT JOIN read_parquet('{url}') c
  ON ST_DWithin(ST_Transform(c.geometry, 'OGC:CRS84', 'EPSG:3035', always_xy := true),
                ST_Transform(ST_Point(v.lon, v.lat), 'OGC:CRS84', 'EPSG:3035', always_xy := true), 5000)
GROUP BY 1 ORDER BY 1;
```

**Cable kilometres by provider and status:**

```sql
SELECT provider, status_class, count(*) AS cables, round(sum(length_km), 1) AS km
FROM read_parquet('{url}')
GROUP BY 1, 2 ORDER BY km DESC LIMIT 12;
```

**Join the endpoint table back to the lines:**

```sql
SELECT e.endpoint_role, count(*) AS points, round(avg(c.length_km), 1) AS mean_cable_km
FROM read_parquet('{ep_url}') e
JOIN read_parquet('{url}') c USING (cable_id)
GROUP BY 1 ORDER BY 1;
```

## How this file was built

`tools/collections/build_emodnet-telecom-cables.py` downloads the six layers from the EMODnet
Human Activities WFS as GeoJSON in EPSG:4326, checks `numberMatched` against `numberReturned` for
each, maps each provider's columns onto one harmonized set, derives `status_class`, `length_km`,
`n_parts` and `n_vertices`, runs `ST_MakeValid`, then runs `gpio sort hilbert --add-bbox
--geoparquet-version 2.0 --compression zstd`. Every longitude is inside -180..180 and no feature
spans more than 180 degrees of longitude, so nothing crosses the antimeridian and no splitting was
needed. The endpoint table is built from the first and last vertex of each route. Tiles:

```
{tiles['command']}
```

```
{tiles['endpoints']['command']}
```

The endpoint layer is tiled with `--drop-rate 0 --point-thinning 0.1`, which keeps the coarse zooms
dense: its z0 tile holds {tiles['endpoints']['z0_features']:,} of the {f['endpoints']:,} points.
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
        ID, title="Subsea telecommunication cables in European waters (EMODnet Human Activities)",
        description=description(f),
        keywords=["submarine cables", "telecommunication cables", "fibre optic", "subsea cables",
                  "offshore infrastructure", "EMODnet", "Europe", "actual routes"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=("2015-01-15T00:00:00Z", "2026-11-02T00:00:00Z"), row_count=f["n"],
        data_title="EMODnet telecom cable routes, GeoParquet (lines)",
        pmtiles_title=f"EMODnet telecom cable routes, PMTiles (layer: {ID})",
        extra_assets=extra_assets, extra_fields={"maritime:source_dataset": DATASET})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
