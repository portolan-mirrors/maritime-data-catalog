#!/usr/bin/env python3
"""Build the `shipping-traffic/noaa-shipping-fairways-lanes` collection end to end.

    python tools/collections/build_noaa-shipping-fairways-lanes.py [--refresh] [--skip-tiles]

Downloads NOAA ENC Direct's shippinglanes.zip (one shapefile, WGS84) into
sources/noaa-shipping-fairways-lanes/, decodes the S-57 object class each polygon carries, and
writes

  staging/publish/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.{parquet,pmtiles}
  catalog/shipping-traffic/noaa-shipping-fairways-lanes/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "collections"))
import eunat  # noqa: E402
import marinecadastre as mcad  # noqa: E402
from marcommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, entry, log as _log, match, publish_dir, step,
    style_doc, write_style_files,
)

ID = "noaa-shipping-fairways-lanes"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
ZIP = "shippinglanes.zip"
LAYER = "shippinglanes"
GEOM = "geom"
ATTRIBUTION = "NOAA Office of Coast Survey, Shipping Fairways, Lanes, and Zones for US waters"
INPORT = "https://www.fisheries.noaa.gov/inport/item/39986"
REST = ("https://encdirect.noaa.gov/arcgis/rest/services/NavigationChartData/"
        "MarineTransportation/MapServer")
S57_PDF = "https://iho.int/uploads/user/pubs/standards/s-57/31Main.pdf"
S57_LINK = f"[IHO S-57 Appendix A, Object Catalogue]({S57_PDF})"
COLREG_10 = "https://www.ecfr.gov/current/title-33/section-83.10"
CFR166 = "https://www.ecfr.gov/current/title-33/chapter-I/subchapter-L/part-166"

# S-57 object classes present in this file, from the S-57 object catalogue (code, acronym, name).
# Verified against GDAL's machine-readable copy of S-57 Appendix A (share/gdal/s57objectclasses.csv)
# on 2026-12-03; the code numbers are the IHO publication's own.
OBJECT_CLASSES = {
    41: ("DWRTPT", "Deep water route part"),
    51: ("FAIRWY", "Fairway"),
    96: ("PRCARE", "Precautionary area"),
    109: ("RECTRC", "Recommended track"),
    112: ("RESARE", "Restricted area"),
    148: ("TSSLPT", "Traffic Separation Scheme lane part"),
    150: ("TSEZNE", "Traffic Separation Zone"),
    152: ("TWRTPT", "Two-way route part"),
}

# How each NOAA theme layer constrains a vessel, as a four-way grouping of the eight theme
# layers. The grouping is this catalog's, from the definitions NOAA gives in the InPort abstract
# and from the S-57 class of each row; the theme layer itself is unchanged in `theme_layer`.
RESTRICTION_CLASS = {
    "Traffic Separation Schemes/Traffic Lanes": "directional traffic lane",
    "Traffic Separation Schemes": "traffic separation zone",
    "Precautionary Areas": "navigate with caution",
    "Shipping Fairways Lanes and Zones": "fairway: structures prohibited",
    "Recommended Routes": "recommended route",
    "Area to be Avoided": "avoid or keep out",
    "Particularly Sensitive Sea Area": "environmentally sensitive",
    "Speed Restrictions/Right Whales": "speed restriction",
}


def log(msg):
    _log(ID, msg)


COLUMNS = [
    ("theme_layer", "string",
     f"Source column `THEMELAYER`. NOAA's own name for the kind of zone, and the most useful "
     f"single classification in the layer: `Traffic Separation Schemes/Traffic Lanes`, "
     f"`Traffic Separation Schemes`, `Precautionary Areas`, `Area to be Avoided`, "
     f"`Shipping Fairways Lanes and Zones`, `Speed Restrictions/Right Whales`, "
     f"`Recommended Routes` or `Particularly Sensitive Sea Area`. Populated on every row; counts "
     f"in the README. NOAA defines each of these in the abstract of its "
     f"[InPort record]({INPORT})."),
    ("restriction_class", "string",
     "Derived. The eight theme layers grouped into what each one asks of a vessel: "
     "`directional traffic lane`, `traffic separation zone`, `navigate with caution`, "
     "`fairway: structures prohibited`, `recommended route`, `avoid or keep out`, "
     "`environmentally sensitive`, `speed restriction`. This grouping is this catalog's, built "
     "from the definitions NOAA gives in its abstract; `theme_layer` carries the producer's own "
     "word unchanged."),
    ("objl", "int32",
     f"Source column `OBJL` (as text in the shapefile, parsed to an integer here). The numeric "
     f"S-57 object class of the charted feature. Eight values occur: "
     + ", ".join(f"{c} {a}" for c, (a, _) in OBJECT_CLASSES.items())
     + f". Code list: {S57_LINK} (chapter 1)."),
    ("objl_acronym", "string",
     f"Derived. The six-letter S-57 acronym for `objl`, for example `TSSLPT`. This is the token "
     f"used in ENC files and in {S57_LINK}, so it is what to search for in the standard."),
    ("objl_desc", "string",
     "Derived. The S-57 object class name for `objl`, for example 'Traffic Separation Scheme lane "
     "part'. Note that one class covers several theme layers: `112 RESARE` (restricted area) is "
     "used for areas to be avoided, right-whale speed restrictions and particularly sensitive "
     "sea areas alike, which is why `theme_layer` is the better column to group on."),
    ("object_name", "string",
     "Source column `OBJNAM`. The name of the feature where the chart carries one, for example "
     "'Atka Area to be Avoided'. Mostly empty (the fill rate is in the README) because a "
     "traffic lane is not usually named."),
    ("information", "string",
     "Source column `INFORM`. The chart note attached to the feature, which is where the actual "
     "rule lives: 'All ships 400 gross tonnage and upwards solely in transit should avoid the "
     "area', or a bare citation such as 'MSC IMO SN.1/Circ. 263'. Populated on under half the "
     "rows; read it before acting on a polygon."),
    ("cites_imo", "boolean",
     "Derived. True when `information` or `object_name` mentions IMO, which marks the features "
     "whose rule comes from an IMO instrument (an adopted routeing measure or circular) rather "
     "than from US regulation alone. A false value does not mean the feature is not IMO-adopted; "
     "it means the note does not say so."),
    *mcad.DERIVED_COLUMNS,
]

SELECT = {
    "theme_layer": 'nullif(trim("THEMELAYER"), \'\')',
    "objl": 'TRY_CAST(nullif(trim("OBJL"), \'\') AS INTEGER)',
    "object_name": 'nullif(trim("OBJNAM"), \'\')',
    "information": 'nullif(trim("INFORM"), \'\')',
    "cites_imo": ("(coalesce(\"INFORM\", '') || ' ' || coalesce(\"OBJNAM\", '')) ILIKE '%IMO%'"),
}


def build_parquet() -> dict:
    shp = mcad.fetch_zip(ID, ZIP, suffix=".shp", force=ARGS.refresh)
    select = dict(SELECT)
    objl = SELECT["objl"]
    select["objl_acronym"] = ("CASE " + " ".join(
        f"WHEN {objl} = {c} THEN '{a}'" for c, (a, _) in OBJECT_CLASSES.items()) + " ELSE NULL END")
    select["objl_desc"] = ("CASE " + " ".join(
        f"WHEN {objl} = {c} THEN '{n}'" for c, (_, n) in OBJECT_CLASSES.items()) + " ELSE NULL END")
    select["restriction_class"] = ("CASE trim(\"THEMELAYER\") " + " ".join(
        f"WHEN '{k}' THEN '{v}'" for k, v in RESTRICTION_CLASS.items()) + " ELSE NULL END")
    # The shapefile is already EPSG:4326 (its .prj says WGS 84), so no transform.
    return mcad.build_parquet(ID, shp, layer=LAYER, geom_col=GEOM, select=select,
                              columns=COLUMNS, parquet=PARQUET, src_crs=None)


TILE_PROPS = ["theme_layer", "restriction_class", "objl", "objl_acronym", "objl_desc",
              "object_name", "information", "cites_imo", "area_km2"]


def build_tiles() -> dict:
    # No --collapse here: unlike the anchorage and danger-zone polygons, a traffic separation
    # scheme or an area to be avoided is tens to hundreds of kilometres across and draws as a
    # real shape at low zoom.
    import marcommon as mc
    t = mc.tylertoo(PARQUET, PMTILES, layer=ID, name="US shipping fairways, lanes and zones",
                    description="Traffic separation schemes, fairways, precautionary areas, "
                                "areas to be avoided and speed restrictions in US waters",
                    attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
                    extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, "
        f"z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


# --- Styles: magenta / fuchsia family (the `shipping-traffic` group anchor is #a62c6b) ------
THEME_COLORS = [("Traffic Separation Schemes/Traffic Lanes", "#a62c6b"),
                ("Traffic Separation Schemes", "#5e1640"),
                ("Precautionary Areas", "#d45a97"),
                ("Area to be Avoided", "#8c2f3f"),
                ("Shipping Fairways Lanes and Zones", "#c74da0"),
                ("Speed Restrictions/Right Whales", "#6b4fa0"),
                ("Recommended Routes", "#e58fc0"),
                ("Particularly Sensitive Sea Area", "#2f7f6f")]
RESTRICTION_COLORS = [("directional traffic lane", "#a62c6b"),
                      ("traffic separation zone", "#5e1640"),
                      ("navigate with caution", "#d45a97"),
                      ("fairway: structures prohibited", "#c74da0"),
                      ("recommended route", "#e58fc0"),
                      ("avoid or keep out", "#8c2f3f"),
                      ("environmentally sensitive", "#2f7f6f"),
                      ("speed restriction", "#6b4fa0")]
CLASS_COLORS = [("TSSLPT", "#a62c6b"), ("TSEZNE", "#5e1640"), ("PRCARE", "#d45a97"),
                ("RESARE", "#8c2f3f"), ("FAIRWY", "#c74da0"), ("TWRTPT", "#e58fc0"),
                ("DWRTPT", "#7a3b8f"), ("RECTRC", "#f0b6d6")]
AREA_BANDS = [(1, "#fde3ef"), (10, "#e58fc0"), (100, "#d45a97"), (1000, "#a62c6b"),
              (10000, "#5e1640")]
IMO_COLORS = [(True, "#a62c6b"), (False, "#e3b7cf")]


def write_styles(f) -> None:
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    for label, colors, rows in (("theme_layer", THEME_COLORS, f["by_theme"]),
                                ("restriction_class", RESTRICTION_COLORS, f["by_restriction"]),
                                ("objl_acronym", CLASS_COLORS, f["by_class"])):
        present = {r[0] for r in rows}
        missing = [k for k, _ in colors if k not in present]
        if missing:
            raise SystemExit(f"{ID}: {label} style match branches absent from the data: {missing}")
    s = {
        "theme-layer.json": doc(
            "US shipping fairways and lanes by NOAA theme layer",
            P(ID, match("theme_layer", THEME_COLORS, fallback="#bdbdbd"), layer_id="theme",
              opacity=0.8)),
        "restriction.json": doc(
            "US shipping fairways and lanes by what the zone asks of a vessel",
            P(ID, match("restriction_class", RESTRICTION_COLORS, fallback="#bdbdbd"),
              layer_id="restriction", opacity=0.8)),
        "s57-class.json": doc(
            "US shipping fairways and lanes by S-57 object class",
            P(ID, match("objl_acronym", CLASS_COLORS, fallback="#bdbdbd"), layer_id="class",
              opacity=0.8)),
        "area-size.json": doc(
            "US shipping fairways and lanes by area",
            P(ID, step("area_km2", "#fff0f7", AREA_BANDS), layer_id="area", opacity=0.8)),
        "imo-cited.json": doc(
            "US shipping fairways and lanes by whether the note cites IMO",
            P(ID, match("cites_imo", IMO_COLORS, fallback="#bdbdbd"), layer_id="imo",
              opacity=0.8)),
        "monochrome.json": doc(
            "US shipping fairways and lanes, single colour",
            P(ID, "#a62c6b", layer_id="all", opacity=0.7)),
    }
    write_style_files(CDIR, s)


STYLES_META = [
    {"file": "theme-layer.json", "default": True, "title": "NOAA theme layer",
     "description": "Colour by the producer's own `theme_layer`: magenta traffic lanes, dark "
                    "magenta separation zones, pink precautionary areas, fuchsia fairways, pale "
                    "pink recommended routes, dark red areas to be avoided, violet right-whale "
                    "speed restrictions, teal particularly sensitive sea areas. Eight categories, "
                    "every one present in the data."},
    {"file": "restriction.json", "default": False, "title": "What the zone asks of a vessel",
     "description": "The same eight categories relabelled by the obligation they carry (keep "
                    "out, slow down, navigate with caution, follow the lane) rather than by the "
                    "chart layer they came from. Use this one when reading the map as rules."},
    {"file": "s57-class.json", "default": False, "title": "S-57 object class",
     "description": "Colour by the chart object class (`TSSLPT`, `TSEZNE`, `PRCARE`, `RESARE`, "
                    "`FAIRWY`, `TWRTPT`, `DWRTPT`, `RECTRC`). Coarser than the theme layer, "
                    "because one RESARE covers areas to be avoided, speed restrictions and "
                    "sensitive sea areas, but it is the vocabulary the ENC itself uses."},
    {"file": "area-size.json", "default": False, "title": "Area of the zone",
     "description": "Stepped magenta by area in square kilometres: under 1, 1-10, 10-100, "
                    "100-1,000, 1,000-10,000 and over 10,000. Separates the short lane segments "
                    "from the ocean-scale areas to be avoided."},
    {"file": "imo-cited.json", "default": False, "title": "Chart note cites IMO",
     "description": "Magenta where the chart note or the feature name mentions IMO (an adopted "
                    "routeing measure or a circular), pale where it does not. A false value means "
                    "the note is silent; the measure can still be IMO-adopted."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every polygon in one magenta tone: a plain overlay to put under a track or a "
                    "traffic-density raster. No legend, by design."},
]


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = mcad.common_facts(PARQUET)
    f["by_theme"] = q(f"""SELECT theme_layer, count(*), round(sum(area_km2), 1),
                                 round(median(area_km2), 2),
                                 count(*) FILTER (WHERE information IS NOT NULL)
                          FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_restriction"] = q(f"""SELECT restriction_class, count(*), round(sum(area_km2), 1)
                                FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["by_class"] = q(f"""SELECT objl_acronym, any_value(objl), any_value(objl_desc), count(*),
                                 count(DISTINCT theme_layer)
                          FROM '{p}' GROUP BY 1 ORDER BY 4 DESC""")
    f["fill"] = q(f"""SELECT count(object_name), count(information),
                             count(*) FILTER (WHERE cites_imo) FROM '{p}'""")[0]
    f["biggest"] = q(f"""SELECT coalesce(object_name, '(unnamed)'), theme_layer,
                                round(area_km2, 1), vertex_count
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 8""")
    f["notes"] = q(f"""SELECT DISTINCT substr(information, 1, 90) FROM '{p}'
                       WHERE information IS NOT NULL ORDER BY 1 LIMIT 6""")
    f["pacific"] = q(f"""SELECT count(*) FILTER (WHERE bbox.xmin < -179.9),
                                count(*) FILTER (WHERE bbox.xmax > 179.9) FROM '{p}'""")[0]
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} polygons of the regulated and recommended traffic structure of United States "
        f"waters, from [NOAA Office of Coast Survey](https://nauticalcharts.noaa.gov/)'s "
        f"[Shipping Fairways, Lanes, and Zones]({INPORT}) layer: traffic separation scheme lanes "
        f"and separation zones, shipping safety fairways, precautionary areas, recommended "
        f"routes, areas to be avoided, the seasonal North Atlantic right whale speed restriction "
        f"zones, and particularly sensitive sea areas. This is the only open traffic-separation "
        f"dataset in the catalog with chart-grade geometry, which is why a vessel track can bend "
        f"in open water where nothing else is visible nearby. Each row carries NOAA's "
        f"`theme_layer`, the S-57 object class decoded from the chart ({S57_LINK}), and the chart "
        f"note that holds the actual rule. US waters only; the global companion "
        f"`shipping-traffic/osm-traffic-separation` is patchy by comparison. The shapefile was "
        f"last modified 2020-11-09 while the [InPort record]({INPORT}) claims weekly maintenance, "
        f"so see the vintage note in the README. Geometry is CRS84 as published. **Intended for "
        f"coastal and ocean use planning. Not for navigation.** "
        f"[InPort metadata record]({INPORT}) · [ArcGIS REST service]({REST}) · "
        f"[license and use constraints]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    t = entry(ID)
    notes = "\n".join(f"- *{n[0].strip()}…*" for n in f["notes"])
    return f"""
{description(f)}

## What a row is

One polygon per charted zone. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the
tiles, covering {f['area'][3]:,.1f} km² in total (zones overlap, so that is not a map area), from
{f['area'][0]} km² to {f['area'][2]:,.1f} km² (median {f['area'][1]} km²).
The layer is {f['verts'][3]:,} vertices in total; the largest polygon has {f['verts'][0]:,} and
{f['verts'][2]} rows exceed 2,000, so a point-in-polygon join over millions of vessel positions
needs no `*-subdivided` companion and none is published. {f['parts'][1]:,} rows are multi-part.

Everything here is a polygon: the source shapefile holds no lines, despite the layer's name, so
every style in this collection carries a real legend. (The catalog's styles plan expected a mixed
polygon-and-line layer; it is not one.)

## What is in the data

By NOAA's own theme layer:

{mcad.table(f['by_theme'], ('`theme_layer`', 'Polygons', 'Total km²', 'Median km²',
                            'With a chart note'))}

Grouped by what the zone asks of a vessel (`restriction_class`, this catalog's grouping of the
same eight values):

{mcad.table(f['by_restriction'], ('`restriction_class`', 'Polygons', 'Total km²'))}

By S-57 object class. Note the last column: `RESARE` alone spans three different theme layers,
which is why `theme_layer` is the column to group on:

{mcad.table(f['by_class'], ('`objl_acronym`', '`objl`', '`objl_desc`', 'Polygons',
                            'Theme layers'))}

NOAA's abstract defines the kinds: "Traffic lanes define specific traffic flow, while traffic
separation zones assist opposing streams of marine traffic. Precautionary areas represent areas
where ships must navigate with caution, and shipping safety fairways designate where artificial
structures are prohibited. Recommended Routes are predetermined routes for shipping adopted for
reasons of safety. Along certain zones of the East Coast of the United States, ships are required
to reduce speeds to 10 knots or less over ground during seasonal periods within designated
endangered species areas, such as the North Atlantic Right Whales. Particularly Sensitive Sea
Areas need special protection because of their vulnerability to damage by international maritime
activities. Areas to be avoided are within defined limits where navigation is particularly
hazardous or it is exceptionally important to avoid casualties and should be avoided by all ships
or certain classes of ships." ([InPort record 39986]({INPORT}))

## The rule is in the chart note

`information` is populated on {f['fill'][1]:,} of {f['n']:,} rows
({mcad.pct(f['fill'][1], f['n'])}) and `object_name` on only {f['fill'][0]:,}
({mcad.pct(f['fill'][0], f['n'])}); {f['fill'][2]:,} rows mention IMO. Sample notes:

{notes}

A polygon with no note is still a charted zone, but this file does not say what it requires. The
rules themselves are in the regulations and the IMO instruments the notes cite: US shipping
safety fairways in [33 CFR part 166]({CFR166}), and the duty to use a traffic separation scheme
properly in [COLREGS rule 10, 33 CFR 83.10]({COLREG_10}).

The largest zones:

{mcad.table(f['biggest'], ('`object_name`', '`theme_layer`', 'km²', 'Vertices'))}

## Coverage and vintage

US waters, including Alaska and the Pacific territories. The bounding box is
{f['bbox'][0]:.3f}, {f['bbox'][1]:.3f} to {f['bbox'][2]:.3f}, {f['bbox'][3]:.3f}: it touches both
±180°, because {f['pacific'][0]} polygons reach the western edge and {f['pacific'][1]} the
eastern. No single polygon spans more than 180° of longitude, so the Aleutian zones are already
cut at the antimeridian in the source and a naive bounding-box filter still behaves.

The shapefile's vintage conflicts with the metadata record. The file at
`encdirect.noaa.gov/theme_layers/data/shipping_lanes/shippinglanes.zip` has
`Last-Modified: 2020-11-09` (checked 2026-12-03) and its DBF carries
`DBF_DATE_LAST_UPDATE=2020-11-08`, while the [InPort record]({INPORT}) gives a maintenance
frequency of weekly, a publication date of 2015-12-04 and a record updated 2026-03-04. Treat the
file as a 2020 snapshot. The [ArcGIS REST service]({REST}) that InPort also lists is the place to
look for anything newer; this collection takes the file because it is a stable, citable download,
and a reader who needs the current picture should query the service.

Routeing measures change: IMO adopts new schemes and amends existing ones at MSC sessions, and
the right-whale speed-restriction zones are seasonal. A 2020 snapshot will be missing recent
measures, and nothing in the file dates an individual polygon.

## Accuracy and fitness

NOAA's use constraint is explicit: "These data are intended for coastal and ocean use planning.
Not for navigation." ([InPort record]({INPORT})); access constraints are "None". The geometry is
chart-derived and the shapefile declares WGS 84, so it is published here unprojected, with
`ST_MakeValid` applied and nothing else changed.

## Where to fix the data

Report errors to NOAA Office of Coast Survey; this mirror cannot correct the source data. The
contact on the [InPort record]({INPORT}) is Patrick Keown
([patrick.keown@noaa.gov](mailto:patrick.keown@noaa.gov)), or use the
[Coast Survey inquiry form](https://www.nauticalcharts.noaa.gov/customer-service/assist/).

## Further reading

- [InPort metadata record 39986]({INPORT}) for the abstract, constraints and the REST links
- [ArcGIS REST service]({REST}), the fresher form of the same layer
- {S57_LINK} for the object classes
- [33 CFR part 166, Shipping Safety Fairways]({CFR166}) and
  [COLREGS rule 10, traffic separation schemes]({COLREG_10})
- This catalog's [traffic and infrastructure dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "NOAA/MarineCadastre shipping fairways, lanes, zones (US TSS)"
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: US shipping fairways, lanes and zones (NOAA)

Polygons, one per charted zone ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled).
GeoParquet 2.0, WKB Polygon in OGC:CRS84 (the source shapefile is already WGS 84; no
reprojection), a `bbox` covering column, Hilbert-sorted, zstd. US Government work, public domain;
for planning, **not for navigation**.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| none | The source has no identifier column at all. There is no stable key; `OBJL`, `THEMELAYER`, `INFORM` and `OBJNAM` are the only source columns. |
| `theme_layer` | The classification to group and filter on ({len(f['by_theme'])} values, all populated). |
| `objl_acronym` | The S-57 class token (`TSSLPT`, `RESARE`, …) for cross-referencing an ENC. |

Where a key is needed, hash `theme_layer || coalesce(object_name,'') || coalesce(information,'') ||
ST_AsText(geometry)`; it will not survive a source re-release.

## Quirks a query will hit

- No ids, no dates. Nothing identifies or dates an individual polygon.
- The rule is in `information`, which is null on {f['n'] - f['fill'][1]:,} rows, and
  `object_name` is null on {f['n'] - f['fill'][0]:,}.
- `objl` is stored as text in the shapefile; it is parsed to an integer here.
- One S-57 class covers several theme layers (`RESARE` covers areas to be avoided, right-whale
  speed restrictions and particularly sensitive sea areas), so group on `theme_layer`.
- Zones overlap each other by design: a lane sits inside a precautionary area, so a vessel
  position commonly matches several rows. Sum of `area_km2` is not a map area.
- The file is a 2020 snapshot of a layer InPort says is maintained weekly. Recent IMO routeing
  measures will be missing.
- Right-whale speed restrictions are seasonal and this file says nothing about when they
  apply; a hit is not a violation.
- The extent touches both ±180° but no polygon crosses the antimeridian.
- DuckDB coordinate-order trap: `ST_Contains` and `ST_Intersects` take this file's
  (longitude, latitude) geometry as published, but `ST_Area_Spheroid`, `ST_Distance_Sphere` and
  `ST_DWithin_Spheroid` read coordinates as (latitude, longitude) and need `ST_FlipCoordinates`,
  or points built in (lat, lon) order. `area_km2` and `perimeter_km` already account for it.

## Recipes (run against this release)

The join this collection exists for: which traffic zones is this vessel in, and what do they ask
of it?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, sog_knots, lon, lat) AS (
  VALUES (366123456, 12.0, -122.7272, 37.4839),  -- San Francisco TSS, western approach lane
         (338111222, 14.5, -122.6950, 37.4801),  -- the separation zone beside it
         (367999888, 9.0, -89.6088, 29.2406)     -- Mississippi River fairway, Gulf of Mexico
)
SELECT a.mmsi, a.sog_knots, z.theme_layer, z.restriction_class, z.objl_acronym,
       coalesce(z.object_name, '(unnamed)') AS name,
       substr(coalesce(z.information, ''), 1, 70) AS chart_note
FROM ais a
JOIN read_parquet('{url}') z
  ON ST_Intersects(z.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi, z.area_km2;
```

Vessels over 10 knots inside a right-whale speed-restriction zone: the check the zones exist
for, remembering that the restriction is seasonal and this file carries no dates:

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, sog_knots, lon, lat) AS (
  VALUES (366123456, 14.2, -81.0000, 30.7000),
         (338111222, 8.0, -81.0000, 30.7000)
)
SELECT a.mmsi, a.sog_knots, z.theme_layer, substr(z.information, 1, 80) AS chart_note
FROM ais a
JOIN read_parquet('{url}') z
  ON ST_Intersects(z.geometry, ST_Point(a.lon, a.lat))
WHERE z.theme_layer = 'Speed Restrictions/Right Whales' AND a.sog_knots > 10;
```

The traffic structure of one approach, largest zone first:

```sql
INSTALL spatial; LOAD spatial;
SELECT theme_layer, restriction_class, objl_acronym, round(area_km2, 2) AS km2
FROM read_parquet('{url}')
WHERE ST_Intersects(geometry,
                    ST_MakeEnvelope(-123.0, 37.3, -122.2, 38.0))
ORDER BY area_km2 DESC LIMIT 10;
```

Everything whose chart note cites an IMO instrument:

```sql
SELECT theme_layer, coalesce(object_name, '(unnamed)') AS name,
       substr(information, 1, 90) AS chart_note, round(area_km2, 1) AS km2
FROM read_parquet('{url}')
WHERE cites_imo
ORDER BY area_km2 DESC LIMIT 10;
```

## Related collections in this catalog

- `shipping-traffic/osm-traffic-separation`: the global, patchier companion.
- `shipping-traffic/worldbank-shipping-traffic-density`: where ships actually went, as a raster.
- `ports/marinecadastre-anchorage-areas`: fairway anchorages sit alongside these fairways.
- `maritime-security/marinecadastre-danger-zones-restricted-areas`: fairways are routed around
  military areas.
- `derived/traffic-corridors`: the planned synthesis of the traffic layers.

## How this file was built

`tools/collections/build_noaa-shipping-fairways-lanes.py`:

1. Downloads `{ZIP}` with `marcommon.download` and extracts the shapefile
   (`tools/collections/marinecadastre.py: fetch_zip`).
2. Reads layer `{LAYER}` in DuckDB, runs `ST_MakeValid` (no reprojection: the `.prj` is WGS 84),
   decodes `OBJL` from the S-57 object catalogue, groups the theme layers into
   `restriction_class`, and computes the geodesic size and centroid columns.
3. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*

Tiles (no `--collapse`: these zones are tens to hundreds of kilometres across and draw as real
shapes at low zoom):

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
    tiles = dict(build_parquet())
    tiles.update(build_tiles() if not ARGS.skip_tiles else {"command": "(skipped)"})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [
        {"name": "geometry", "type": "geometry",
         "description": "Derived. Polygon (WKB) in OGC:CRS84. The source shapefile declares WGS 84 "
                        "in its `.prj`, so no reprojection is applied; `ST_MakeValid` is."},
        mcad.BBOX_COLUMN,
    ]
    mcad.finish(
        ID, title="Shipping fairways, lanes and zones in US waters (NOAA)",
        description=description(f),
        keywords=["traffic separation schemes", "shipping fairways", "precautionary areas",
                  "areas to be avoided", "speed restrictions", "right whales", "S-57",
                  "NOAA", "Office of Coast Survey", "United States", "polygons"],
        columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET,
        pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
        temporal=("2020-11-09T00:00:00Z", None), row_count=f["n"],
        data_title="US shipping fairways, lanes and zones, GeoParquet (polygons)",
        pmtiles_title=f"US shipping fairways, lanes and zones, PMTiles (layer: {ID})")
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
