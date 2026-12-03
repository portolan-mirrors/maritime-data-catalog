#!/usr/bin/env python3
"""Build the `ports/marinecadastre-pilot-boarding-areas` collection end to end.

    python tools/collections/build_marinecadastre-pilot-boarding-areas.py [--refresh] [--skip-tiles]

Downloads MarineCadastre.gov's PilotBoardingArea.zip (one GeoPackage, NAD83) into
sources/marinecadastre/, parses the distance and bearing out of the free-text description, and
writes

  staging/publish/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.{parquet,pmtiles}
  catalog/ports/marinecadastre-pilot-boarding-areas/{collection.json,README.md,AGENTS.md,styles/*.json}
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

ID = "marinecadastre-pilot-boarding-areas"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
ZIP = "PilotBoardingArea.zip"
LAYER = "PilotBoardingArea"
GEOM = "spatial"
ATTRIBUTION = "NOAA Office for Coastal Management, MarineCadastre.gov, Pilot Boarding Areas"
DATAGOV = "https://catalog.data.gov/dataset/pilot-boarding-areas"
APA = "https://www.americanpilots.org/"
CFR401 = "https://www.ecfr.gov/current/title-46/chapter-II/subchapter-B/part-401"


def log(msg):
    _log(ID, msg)


COLUMNS = [
    ("station_name", "string",
     f"Source column `stationName`. The pilot station or place the boarding area belongs to, for "
     f"example 'Adak Island' or 'Long Beach'. Populated on every row but **not unique**: seven "
     f"names carry more than one polygon (Saint Thomas Island has four), because a station can "
     f"have several boarding places for different approaches or vessel sizes. See the "
     f"[dataset page]({DATAGOV})."),
    ("description", "string",
     "Source column `description`. The free-text definition of where the pilot boards, in the "
     "words of the source document, for example '2.0 nm 092° true from Gannet Rocks Light "
     "51°52\\'N,176°33\\'W' or 'North of Cape Henry Light'. This is the authoritative statement; "
     "the polygon is a digitisation of it. Populated on every row. Some values contain a literal "
     "newline. The three columns below are parsed out of it by this catalog."),
    ("description_kind", "string",
     "Derived. How precisely the description pins the boarding place, from the shape of the text: "
     "`distance and bearing` when it begins with a distance in nautical miles *and* carries a "
     "'NNN° true' bearing, `distance only` when it begins with a distance but gives no bearing, "
     "and `relative to a feature` when it does neither ('North of Cape Henry Light'). Counts in "
     "the README."),
    ("offset_distance_nm", "double",
     "Derived. The leading distance in nautical miles from the description, for example 2.0 from "
     "'2.0 nm 092° true from Gannet Rocks Light'. Null when the description does not begin with a "
     "distance. It is the offset of the boarding place from the reference feature named in the "
     "text, not a size of the polygon."),
    ("offset_bearing_deg", "int32",
     "Derived. The true bearing in degrees from the description, for example 92 from '092° true'. "
     "Null when the description gives no bearing. 33 CFR 110.1(c) states that 'All bearings in the "
     "part are referred to true meridian'; these descriptions say 'true' explicitly."),
    ("has_cited_position", "boolean",
     "Derived. True when the description quotes a position in degrees and minutes (a substring "
     "like `51°52'N`), which is the strongest form of the definition. A reader checking the "
     "polygon against the source text should start with these rows."),
    *mcad.DERIVED_COLUMNS,
]

NM = "^ *([0-9]+(\\.[0-9]+)?) *nm"
BEARING = "([0-9]{1,3}) *° *true"
DMS = "[0-9]+°[0-9]+'"
DMS_SQL = DMS.replace("'", "''")  # a single quote inside a SQL string literal must be doubled

SELECT = {
    "station_name": 'nullif(trim("stationName"), \'\')',
    "description": 'nullif(trim("description"), \'\')',
    "offset_distance_nm": f"TRY_CAST(nullif(regexp_extract(\"description\", '{NM}', 1), '') AS DOUBLE)",
    "offset_bearing_deg": f"TRY_CAST(nullif(regexp_extract(\"description\", '{BEARING}', 1), '') AS INTEGER)",
    "has_cited_position": f"regexp_matches(\"description\", '{DMS_SQL}')",
    "description_kind": (
        f"CASE WHEN regexp_matches(\"description\", '{NM}') "
        f"AND regexp_matches(\"description\", '{BEARING}') THEN 'distance and bearing' "
        f"WHEN regexp_matches(\"description\", '{NM}') THEN 'distance only' "
        f"ELSE 'relative to a feature' END"),
}


def build_parquet() -> dict:
    gpkg = mcad.fetch_gpkg(ID, ZIP, force=ARGS.refresh)
    return mcad.build_parquet(ID, gpkg, layer=LAYER, geom_col=GEOM, select=SELECT,
                              columns=COLUMNS, parquet=PARQUET)


TILE_PROPS = ["station_name", "description", "description_kind", "offset_distance_nm",
              "offset_bearing_deg", "has_cited_position", "area_km2"]


def build_tiles() -> dict:
    return mcad.poly_tiles(
        ID, PARQUET, PMTILES, name="US pilot boarding areas",
        description="Pilot boarding areas in US waters, from MarineCadastre.gov",
        attribution=ATTRIBUTION, include=TILE_PROPS)


# --- Styles: amber / gold family (the `ports` group), one shade off the anchorage layer ----
KIND_COLORS = [("distance and bearing", "#7a4e0a"), ("distance only", "#d99b2b"),
               ("relative to a feature", "#ffd27a")]
# Four thresholds, not five: nothing in this layer is over 100 km², so a 100 km² band would be
# an empty legend entry.
AREA_BANDS = [(0.5, "#fff1cc"), (2, "#ffd27a"), (8, "#d99b2b"), (30, "#5e3a06")]
DIST_BANDS = [(1, "#fff1cc"), (2, "#ffd27a"), (4, "#d99b2b"), (8, "#7a4e0a")]
POSITION_COLORS = [(True, "#9c6f12"), (False, "#e9c98a")]


def write_styles(f) -> None:
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    present = {r[0] for r in f["by_kind"]}
    missing = [k for k, _ in KIND_COLORS if k not in present]
    if missing:
        raise SystemExit(f"{ID}: style match branches absent from the data: {missing}")
    s = {
        "area-size.json": doc(
            "US pilot boarding areas by area",
            P(ID, step("area_km2", "#fffaf0", AREA_BANDS), layer_id="area", opacity=0.85)),
        "description-kind.json": doc(
            "US pilot boarding areas by how the description defines them",
            P(ID, match("description_kind", KIND_COLORS, fallback="#bdbdbd"), layer_id="kind",
              opacity=0.85)),
        "offset-distance.json": doc(
            "US pilot boarding areas by the offset distance in the description",
            [*P(ID, step("offset_distance_nm", "#fff1cc", DIST_BANDS), layer_id="offset",
                opacity=0.85, flt=["has", "offset_distance_nm"]),
             *P(ID, "#9e9e9e", layer_id="no-offset", opacity=0.7,
                flt=["!", ["has", "offset_distance_nm"]])]),
        "cited-position.json": doc(
            "US pilot boarding areas by whether the description quotes a position",
            P(ID, match("has_cited_position", POSITION_COLORS, fallback="#bdbdbd"),
              layer_id="cited", opacity=0.85)),
        "monochrome.json": doc(
            "US pilot boarding areas, single colour",
            P(ID, "#d99b2b", layer_id="all", opacity=0.75)),
    }
    write_style_files(CDIR, s)


STYLES_META = [
    {"file": "area-size.json", "default": True, "title": "Area of the boarding area",
     "description": "Stepped amber by area in square kilometres: under 0.5, 0.5-2, 2-8, 8-30, "
                    "30-100 and over 100. Size is the clearest signal in a layer with only two "
                    "source attributes, and it separates a tight boarding circle from an "
                    "offshore boarding ground."},
    {"file": "description-kind.json", "default": False, "title": "How the description defines it",
     "description": "Dark amber where the source text gives a distance and a true bearing from a "
                    "named feature, mid amber where it gives a distance only, pale amber where it "
                    "only says 'north of' or 'in the vicinity of'. A map of how exactly the "
                    "boarding place is specified."},
    {"file": "offset-distance.json", "default": False, "title": "Offset distance in the description",
     "description": "Stepped amber by the distance in nautical miles the description puts between "
                    "the boarding place and its reference feature: under 1, 1-2, 2-4, 4-8 and "
                    "over 8 nm. Areas whose description gives no distance are grey."},
    {"file": "cited-position.json", "default": False, "title": "Description quotes a position",
     "description": "Darker amber where the description quotes a latitude and longitude in degrees "
                    "and minutes, pale where it names a feature without coordinates. The darker "
                    "polygons are the ones a reader can check against the source text."},
    {"file": "monochrome.json", "default": False, "title": "Single colour",
     "description": "Every polygon in one amber tone: a plain overlay to put under a track. No "
                    "legend, by design."},
]


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()
    f = mcad.common_facts(PARQUET)
    f["stations"] = q(f"SELECT count(DISTINCT station_name) FROM '{p}'")[0][0]
    f["dupes"] = q(f"""SELECT station_name, count(*) FROM '{p}' GROUP BY 1 HAVING count(*) > 1
                       ORDER BY 2 DESC, 1""")
    f["by_kind"] = q(f"""SELECT description_kind, count(*), round(median(area_km2), 2) FROM '{p}'
                         GROUP BY 1 ORDER BY 2 DESC""")
    f["offset"] = q(f"""SELECT count(offset_distance_nm), round(min(offset_distance_nm), 1),
                               round(median(offset_distance_nm), 1),
                               round(max(offset_distance_nm), 1) FROM '{p}'""")[0]
    f["bearing"] = q(f"SELECT count(offset_bearing_deg) FROM '{p}'")[0][0]
    f["cited"] = q(f"SELECT count(*) FILTER (WHERE has_cited_position) FROM '{p}'")[0][0]
    f["biggest"] = q(f"""SELECT station_name, round(area_km2, 1), description_kind,
                                replace(substr(description, 1, 60), chr(10), ' ')
                         FROM '{p}' ORDER BY area_km2 DESC LIMIT 8""")
    f["smallest"] = q(f"""SELECT station_name, round(area_km2, 4),
                                 replace(substr(description, 1, 60), chr(10), ' ')
                          FROM '{p}' ORDER BY area_km2 LIMIT 5""")
    f["newlines"] = q(f"SELECT count(*) FROM '{p}' WHERE description LIKE '%' || chr(10) || '%'"
                      )[0][0]
    return f


def description(f) -> str:
    t = entry(ID)
    return (
        f"{f['n']:,} pilot boarding areas in United States waters — the patches of water where a "
        f"pilot transfers to or from a ship — published by NOAA Office for Coastal Management on "
        f"[MarineCadastre.gov]({mcad.MC_DATA}) for {f['stations']:,} named pilot stations. Each row "
        f"carries the station name and the source document's own words for where the boarding "
        f"happens; this catalog parses the distance, the true bearing and the quoted position out "
        f"of that text into `offset_distance_nm`, `offset_bearing_deg` and `has_cited_position`. "
        f"For AIS work these polygons explain a signature that otherwise looks like trouble: a "
        f"deep-draft vessel slowing to a near-stop a few miles off the coast, then getting under "
        f"way again, is usually embarking a pilot, and a port call effectively begins here rather "
        f"than at the berth. US waters only, from Attu Island to the US Virgin Islands. Geometry is "
        f"CRS84, transformed from the source's NAD83. **For coastal and ocean planning, not for "
        f"navigation.** [MarineCadastre data registry]({mcad.MC_DATA}) · "
        f"[dataset page on data.gov]({DATAGOV}) · [license and disclaimer]({t['license_url']})."
    )


def readme_body(f, tiles) -> str:
    t = entry(ID)
    dupes = ", ".join(f"{n} ({c})" for n, c in f["dupes"])
    return f"""
{description(f)}

## What a row is

One row per boarding area polygon. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the
tiles, over {f['stations']:,} distinct `station_name` values. Areas run from {f['area'][0]} km² to
{f['area'][2]:,.1f} km² (median {f['area'][1]} km², total {f['area'][3]:,.1f} km²).
{f['parts'][1]:,} rows are multi-part. The layer is {f['verts'][3]:,} vertices in total, the
largest polygon {f['verts'][0]:,}, and {f['verts'][2]} rows exceed 2,000 vertices, so a
point-in-polygon join needs no `*-subdivided` companion and none is published.

The stations with more than one boarding area: {dupes}. A station has several when different
approaches, drafts or weather call for different boarding places, so `station_name` is not a key.

## The description is the real definition

The polygon is a digitisation; the authority is the sentence in `description`. How tightly those
sentences pin the place:

{mcad.table(f['by_kind'], ('`description_kind`', 'Polygons', 'Median km²'))}

- `offset_distance_nm` parsed on {f['offset'][0]:,} rows ({mcad.pct(f['offset'][0], f['n'])}),
  from {f['offset'][1]} to {f['offset'][3]} nm (median {f['offset'][2]} nm).
- `offset_bearing_deg` parsed on {f['bearing']:,} rows ({mcad.pct(f['bearing'], f['n'])}).
- {f['cited']:,} rows ({mcad.pct(f['cited'], f['n'])}) quote a latitude and longitude in the text.
- {f['newlines']:,} descriptions contain a literal newline, so trim before printing them in a
  table.

The largest and smallest areas, with the start of their descriptions:

{mcad.table(f['biggest'], ('`station_name`', 'km²', 'Kind', 'Description (start)'))}

{mcad.table(f['smallest'], ('`station_name`', 'km²', 'Description (start)'))}

## Coverage and vintage

US waters only. The bounding box is {f['bbox'][0]:.3f}, {f['bbox'][1]:.3f} to
{f['bbox'][2]:.3f}, {f['bbox'][3]:.3f}, which spans the antimeridian because the layer reaches
both Attu Island (Alaska, east longitude) and Guam; no single polygon crosses it, so a naive
bounding-box filter over the Pacific still behaves.

The zip was last modified **2026-07-06** (checked 2026-12-03), which makes this the freshest of
the three MarineCadastre layers in this catalog. The layer carries no per-row date: there is no
column for when a boarding area was established or last revised, so a row cannot be aged.

Pilotage itself is regulated by the states for most waters and federally for the Great Lakes
([46 CFR part 401]({CFR401})); the pilot associations listed by the
[American Pilots' Association]({APA}) are the operational authority for where their pilots
actually board, and they can change a boarding place without this layer changing.

## Accuracy and fitness

MarineCadastre's use constraint for the layer is "For coastal and ocean planning"
([data.gov record]({DATAGOV})). **Do not navigate with it**, and do not treat a polygon edge as a
boundary with legal effect: unlike the anchorage and danger-zone layers in this catalog, a pilot
boarding area is an operational convention, not a regulation. Positions are published in NAD83
and converted here to CRS84, a shift of about a metre.

## Where to fix the data

Report an error to the producer, not to this mirror: NOAA Office for Coastal Management,
[coastal.info@noaa.gov](mailto:coastal.info@noaa.gov), through
[MarineCadastre.gov]({mcad.MC_DATA}). A boarding place that has moved is a matter for the pilot
association concerned.

## Further reading

- [Pilot Boarding Areas on data.gov]({DATAGOV})
- [MarineCadastre.gov data registry]({mcad.MC_DATA}) and [disclaimer]({mcad.DISCLAIMER})
- [American Pilots' Association]({APA}) for who pilots which waters
- [46 CFR part 401]({CFR401}), Great Lakes pilotage regulations
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 7, which proposed this collection
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: US pilot boarding areas (MarineCadastre)

Polygons, one per boarding area ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled).
GeoParquet 2.0, WKB MultiPolygon in OGC:CRS84 (transformed from the source's EPSG:4269), a `bbox`
covering column, Hilbert-sorted, zstd. US Government work, public domain; for planning, **not for
navigation**.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `station_name` | The pilot station. {f['stations']:,} distinct values over {f['n']:,} rows, so **not unique**; {len(f['dupes'])} names repeat. |
| `station_name` + `description` | Unique in this release, and the pair to join or group on. |

The source publishes no id column at all, and the GeoPackage's `OBJECTID` is a row number in that
file, so it is deliberately not republished. If you need a stable key across releases, hash
`station_name || description`.

## Quirks a query will hit

- No dates. Nothing in the layer says when a boarding area was established or revised.
- `description` is the authority and the polygon is a digitisation of it; {f['newlines']:,} values
  contain a literal newline.
- `offset_distance_nm` and `offset_bearing_deg` are parsed out of that text by this catalog and are
  null where the text does not give them ({f['n'] - f['offset'][0]:,} and
  {f['n'] - f['bearing']:,} rows respectively).
- The extent spans the antimeridian (Attu Island to Guam) but no polygon crosses it.
- Boarding areas can overlap an anchorage or a fairway, so a vessel position can match several
  collections at once. That is the point.
- **DuckDB coordinate-order trap.** The planar predicates (`ST_Contains`, `ST_Intersects`) take
  this file's (longitude, latitude) geometry as published, but DuckDB spatial's spheroid and sphere
  measures (`ST_Area_Spheroid`, `ST_Distance_Sphere`, `ST_DWithin_Spheroid`) read coordinates as
  (latitude, longitude) and need `ST_FlipCoordinates` on both arguments. `area_km2` and
  `perimeter_km` in this file already account for it.

## Recipes (run against this release)

The join this collection exists for: is this slow-moving vessel sitting in a pilot boarding area?

```sql
INSTALL spatial; LOAD spatial;
WITH ais(mmsi, sog_knots, lon, lat) AS (
  VALUES (366123456, 0.4, -73.8075, 40.4464),   -- New York pilot boarding area
         (538001234, 1.1, -118.1835, 33.6974),  -- Long Beach, CA
         (311000123, 0.2, -123.4000, 48.1567)   -- Port Angeles, WA
)
SELECT a.mmsi, a.sog_knots, p.station_name, p.description_kind,
       replace(p.description, chr(10), ' ') AS description
FROM ais a
JOIN read_parquet('{url}') p
  ON ST_Intersects(p.geometry, ST_Point(a.lon, a.lat))
ORDER BY a.mmsi;
```

Which boarding areas are nearest to a position, measured to the polygon centroid in metres.
`ST_Distance_Spheroid` takes points only, and reads them as (latitude, longitude), so this uses
the published `point_lat` / `point_lon` centroid columns in that order:

```sql
INSTALL spatial; LOAD spatial;
SELECT station_name, description_kind,
       round(ST_Distance_Spheroid(ST_Point(point_lat, point_lon),
                                  ST_Point(40.50, -74.05))) AS metres_to_centroid
FROM read_parquet('{url}')
ORDER BY metres_to_centroid LIMIT 5;
```

Stations with more than one boarding area, which is why `station_name` is not a key:

```sql
SELECT station_name, count(*) AS areas, round(sum(area_km2), 2) AS km2
FROM read_parquet('{url}')
GROUP BY 1 HAVING count(*) > 1
ORDER BY 2 DESC, 1;
```

Boarding areas whose description gives a distance and a true bearing, which are the ones that can
be checked against a chart:

```sql
SELECT station_name, offset_distance_nm, offset_bearing_deg,
       replace(description, chr(10), ' ') AS description
FROM read_parquet('{url}')
WHERE description_kind = 'distance and bearing'
ORDER BY offset_distance_nm DESC LIMIT 10;
```

## Related collections in this catalog

- `ports/marinecadastre-anchorage-areas`: where the ship waits before or after boarding.
- `ports/nga-world-port-index`: the port the pilot station serves.
- `shipping-traffic/noaa-shipping-fairways-lanes`: boarding areas usually sit at the seaward end
  of a fairway or inside a precautionary area.
- `derived/port-approaches`: the planned collection that will combine these.

## How this file was built

`tools/collections/build_marinecadastre-pilot-boarding-areas.py`:

1. Downloads `{ZIP}` with `marcommon.download` and extracts the single GeoPackage
   (`tools/collections/marinecadastre.py: fetch_gpkg`).
2. Reads layer `{LAYER}` in DuckDB, transforms EPSG:4269 to OGC:CRS84, runs `ST_MakeValid`,
   computes the geodesic size columns, and parses `description` with the regular expressions
   `{NM}`, `{BEARING}` and `{DMS}`.
3. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`:
   *{tiles.get('gpio', '')}*

Tiles (`--collapse` keeps these small polygons visible at low zoom as points, which the styles'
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
    tiles = dict(build_parquet())
    tiles.update(build_tiles() if not ARGS.skip_tiles else {"command": "(skipped)"})
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [mcad.GEOMETRY_COLUMN, mcad.BBOX_COLUMN]
    mcad.finish(
        ID, title="Pilot boarding areas in US waters (MarineCadastre)",
        description=description(f),
        keywords=["pilot boarding areas", "pilotage", "pilots", "MarineCadastre",
                  "NOAA Office for Coastal Management", "United States", "ports", "polygons"],
        columns=cols, styles_meta=STYLES_META, readme=readme_body(f, tiles),
        agents=agents_md(f, tiles), parquet=PARQUET,
        pmtiles=PMTILES if PMTILES.exists() else None, bbox=f["bbox"],
        temporal=("2026-07-06T00:00:00Z", None), row_count=f["n"],
        data_title="US pilot boarding areas, GeoParquet (polygons)",
        pmtiles_title=f"US pilot boarding areas, PMTiles (layer: {ID})")
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
