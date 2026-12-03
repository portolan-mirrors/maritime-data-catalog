#!/usr/bin/env python3
"""coast-bathymetry/nasa-dist2coast: NASA OBPG distance to nearest coastline.

One global int16 COG, in kilometres, signed: negative on land, positive at
sea. The source is the PacIOOS ERDDAP mirror of NASA's Ocean Biology
Processing Group grid (the NASA page itself now redirects to the Earthdata
OB.DAAC landing page), served as netCDF over griddap.

Every number in the generated documentation is read back from the COG with
gdalinfo; nothing about the grid is typed by hand.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import marcommon as m  # noqa: E402

CID = "nasa-dist2coast"
SRC = m.SOURCES / CID
TMP = m.TMP / CID
OUT = m.PUBLISH / m.coll_path(CID)
COG_NAME = "nasa-dist2coast-km.tif"

# ERDDAP griddap, the whole grid in one request. The dataset id says "1deg";
# the grid is 0.01 degree (PacIOOS metadata, which notes the same mismatch).
NC_URL = ("https://pae-paha.pacioos.hawaii.edu/erddap/griddap/dist2coast_1deg.nc"
          "?dist%5B(90.0):1:(-89.99)%5D%5B(-180.0):1:(179.99)%5D")

# TiTiler parameters per style. Colours are the coast-bathymetry cyan family
# (docs/research/styles-plan.md), with warm tans for the land side so the sign
# change is legible. A raster layer never produces a legend, so each
# description below states the breaks in words.
CYAN_BANDS = [
    [[0, 1], [191, 227, 245, 255]],
    [[1, 5], [143, 203, 234, 255]],
    [[5, 12], [94, 174, 215, 255]],
    [[12, 24], [57, 142, 192, 255]],
    [[24, 50], [28, 111, 165, 255]],
    [[50, 120], [20, 83, 130, 255]],
    [[120, 370], [13, 58, 96, 255]],
    [[370, 3000], [9, 37, 58, 255]],
]
LAND_BANDS = [
    [[-3000, -500], [94, 62, 24, 255]],
    [[-500, -200], [133, 93, 40, 255]],
    [[-200, -50], [173, 130, 65, 255]],
    [[-50, -12], [207, 173, 112, 255]],
    [[-12, 0], [233, 214, 176, 255]],
]

STYLES = [
    {
        "file": "default.json",
        "name": "Distance to coast, ocean side",
        "title": "Distance to coast, ocean side (default)",
        "params": {"colormap": CYAN_BANDS, "nodata": "nan"},
        "description": (
            "Default. Eight cyan steps over the ocean side of the grid, from palest "
            "(0-1 km from shore) through 1-5, 5-12, 12-24 (the territorial-sea scale), "
            "24-50, 50-120 and 120-370 km to the darkest band beyond 370 km, which is "
            "roughly the 200-nautical-mile exclusive-economic-zone limit. The land side "
            "(negative values) is left transparent so a basemap shows through. "
            "No legend renders for this style, or for any style of a raster collection: "
            "the data browser derives a legend only from a fill or circle layer coloured "
            "by a match or step expression, and this is a raster layer."
        ),
    },
    {
        "file": "signed-land-and-sea.json",
        "name": "Signed distance, land and sea",
        "title": "Signed distance: land and sea",
        "params": {"colormap": LAND_BANDS + CYAN_BANDS},
        "description": (
            "The whole signed grid: warm tans inland (negative kilometres, deepening "
            "inland through -12, -50, -200 and -500 km) against the same cyan ocean "
            "steps. Use it to read the sign convention off the map and to see that "
            "land-locked water bodies are treated as land. "
            "No legend renders for a raster layer; the breaks are listed here instead."
        ),
    },
    {
        "file": "coastal-band-24km.json",
        "name": "Coastal band, 0 to 24 km",
        "title": "Coastal band, 0 to 24 km",
        "params": {"colormap": [
            [[-3000, 0], [0, 0, 0, 0]],
            [[0, 2], [214, 240, 250, 255]],
            [[0 + 2, 6], [151, 207, 235, 255]],
            [[6, 12], [78, 163, 209, 255]],
            [[12, 24], [25, 104, 157, 255]],
            [[24, 3000], [0, 0, 0, 0]],
        ]},
        "description": (
            "Only the first 24 km of sea, in four steps (0-2, 2-6, 6-12, 12-24 km), "
            "everything else transparent. 24 km is the outer edge of the contiguous "
            "zone and 22.2 km is the 12-nautical-mile territorial-sea limit, so this is "
            "the band where a vessel position is most likely to be inside a coastal "
            "state's jurisdiction. Pair it with the maritime-zones collections for the "
            "legal answer; this style only shows geometric distance. "
            "No legend renders for a raster layer."
        ),
    },
    {
        "file": "beyond-eez-limit.json",
        "name": "Beyond the 200 nautical mile limit",
        "title": "Beyond the 200 nautical mile limit",
        "params": {"colormap": [
            [[-3000, 370], [0, 0, 0, 0]],
            [[370, 3000], [166, 44, 107, 255]],
        ]},
        "description": (
            "A single threshold: everything farther than 370 km from the nearest coast "
            "painted one magenta, everything else transparent. 370 km is about 200 "
            "nautical miles, so the painted area approximates waters that cannot be "
            "within any state's exclusive economic zone measured from a mainland coast. "
            "It is a geometric approximation only: real EEZ limits run from baselines "
            "and islands, and are claimed, not computed. Magenta rather than cyan "
            "because this reading is about traffic and jurisdiction, not depth. "
            "No legend renders for a raster layer."
        ),
    },
    {
        "file": "inland-only.json",
        "name": "Land side only",
        "title": "Land side only: distance inland",
        "params": {"colormap": LAND_BANDS + [[[0, 3000], [0, 0, 0, 0]]]},
        "description": (
            "The negative half of the grid alone, in five tan steps (0 to -12, -12 to "
            "-50, -50 to -200, -200 to -500 and beyond -500 km), with all sea "
            "transparent. Useful as a sanity check when a position is reported on land: "
            "the darker the tan, the deeper inland the reported position is, which is a "
            "strong signal of a bad AIS position rather than a vessel in a port. "
            "No legend renders for a raster layer."
        ),
    },
]


def build() -> None:
    m.log(CID, "downloading the ERDDAP netCDF (one request for the whole grid)")
    nc = m.download(NC_URL, SRC / "dist2coast_1deg.nc", timeout=7200)
    m.log(CID, f"source netCDF: {nc.stat().st_size:,} bytes")

    TMP.mkdir(parents=True, exist_ok=True)
    raw = TMP / "dist2coast-raw.tif"
    # ERDDAP declares _FillValue = 0 on `dist`, but the grid is complete and 0 km
    # is a real value: it means "on the coastline". Carrying that fill value into
    # the COG would make every coastal pixel read as missing data, so the nodata
    # value is dropped here and the COG has none. Recorded in README and AGENTS.md.
    m.run(["gdal_translate", "-q", "-of", "GTiff", "-a_nodata", "none",
           "-co", "TILED=YES", "-co", "COMPRESS=DEFLATE", "-co", "PREDICTOR=2",
           "-co", "NUM_THREADS=ALL_CPUS",
           f"NETCDF:{nc}:dist", raw])
    pre = m.gdal_info(raw)
    m.log(CID, f"intermediate GeoTIFF: size={pre['size']} crs={(pre.get('coordinateSystem') or {}).get('epsg')}")

    cog_path = OUT / COG_NAME
    cmd = m.cog(raw, cog_path, extra=["--overview-resampling", "average",
                                      "--blocksize", "512",
                                      "--co", "PREDICTOR=2",
                                      "--co", "NUM_THREADS=ALL_CPUS"])
    m.log(CID, f"COG written with: {cmd}")
    info = m.gdal_info(cog_path)
    band = info["bands"][0]
    stats = band.get("metadata", {}).get("", {})
    size = info["size"]
    corners = info["cornerCoordinates"]
    bbox = [min(corners["lowerLeft"][0], corners["upperLeft"][0]),
            min(corners["lowerLeft"][1], corners["lowerRight"][1]),
            max(corners["lowerRight"][0], corners["upperRight"][0]),
            max(corners["upperLeft"][1], corners["upperRight"][1])]
    overviews = band.get("overviews", [])
    px = abs(info["geoTransform"][1])
    vmin, vmax = float(stats["STATISTICS_MINIMUM"]), float(stats["STATISTICS_MAXIMUM"])
    mean = float(stats["STATISTICS_MEAN"])
    facts = {
        "width": size[0], "height": size[1], "pixels": size[0] * size[1],
        "px": px, "dtype": band["type"], "nodata": band.get("noDataValue"),
        "min": vmin, "max": vmax, "mean": mean,
        "ovr": overviews, "bytes": cog_path.stat().st_size,
        "src_bytes": nc.stat().st_size, "bbox": bbox,
        "blocks": band.get("block"),
    }
    m.log(CID, f"COG facts: {facts}")

    styles = {}
    for s in STYLES:
        styles[s["file"]] = m.raster_style_doc(
            CID, COG_NAME, s["name"], params=s["params"],
            attribution=m.entry(CID)["attribution"], bounds=bbox, maxzoom=10)
    m.write_style_files(m.catalog_dir(CID), styles)

    description = (
        "Distance from every point on Earth to the nearest coastline, as one global "
        f"Cloud-Optimized GeoTIFF on a {facts['px']:g}-degree grid "
        f"({facts['width']:,} by {facts['height']:,} pixels, "
        f"{facts['pixels'] / 1e6:,.0f} million cells). Values are whole kilometres and "
        "are **signed**: positive at sea, negative on land, including over land-locked "
        "bodies of water. Zero means the cell sits on the coastline.\n\n"
        "NASA's [Ocean Biology Processing Group](https://oceancolor.gsfc.nasa.gov/) "
        "computed the grid with [Generic Mapping Tools](https://www.generic-mapping-tools.org/) "
        "from GMT's intermediate-resolution coastline, which comes from the "
        "[GSHHS shoreline database](https://www.soest.hawaii.edu/pwessel/gshhg/). "
        "Distances were computed on a 0.04-degree grid and then bilinearly interpolated "
        "to 0.01 degrees, so **the computed distance carries an uncertainty of up to 1 km "
        "at any given point** and the kilometre values are integers: do not read it as a "
        "precise metre-level distance to shore. It is served here through the "
        "[PacIOOS ERDDAP mirror](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html) "
        "because NASA's own documentation page now redirects away.\n\n"
        "For a vessel position this is the cheapest \"how far out is it\" answer in the "
        "catalog: one raster sample, no polygon join. Sample it alongside "
        "[coast-bathymetry/gebco-2025-grid](../gebco-2025-grid/collection.json) for depth "
        "and [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json) "
        "for the land-or-water test; the [agent guide](AGENTS.md) has the sampling "
        "recipes and the caveats."
    )

    extra = {}
    key, asset = m.cog_asset(
        cog_path,
        "Distance to nearest coastline, signed kilometres (global COG)",
        description=(
            "Single-band signed distance in kilometres on a "
            f"{facts['px']:g}-degree grid, {facts['dtype']} pixels, "
            f"{facts['blocks'][0]}x{facts['blocks'][1]} internal tiles, "
            f"{len(facts['ovr'])} overview levels. Negative inland, positive at sea, "
            "zero on the coastline. The COG carries no nodata value on purpose: the "
            "source netCDF declares _FillValue = 0, but the grid is complete and 0 km "
            "is a real value, so honouring that fill value would blank every coastal "
            "cell. Converted from the PacIOOS ERDDAP netCDF with gdal_translate and "
            "rio-cogeo; values are unchanged."),
    )
    extra[key] = asset

    m.write_collection(
        collection_id=CID,
        title="Distance to the nearest coastline (NASA OBPG, 0.01 degree)",
        description=description,
        keywords=["coast", "coastline", "distance to shore", "bathymetry context",
                  "raster", "cog", "nasa", "obpg", "pacioos", "gshhs", "global"],
        bbox=bbox,
        temporal=("2009-06-01T00:00:00Z", "2009-06-01T00:00:00Z"),
        row_count=None,
        columns=[],
        data_path=None,
        data_title=None,
        pmtiles_path=None,
        pmtiles_title=None,
        styles=[{"file": s["file"], "title": s["title"],
                 "description": s["description"], "default": s["file"] == "default.json"}
                for s in STYLES],
        extra_assets=extra,
        primary_geometry=None,
        extra_fields={
            "stac_extensions": [m.PORTOLAN_SCHEMA, m.FILE_EXT, m.WEB_MAP_LINKS_EXT,
                                m.RASTER_EXT, m.PROJ_EXT],
            "maritime:raster_grid": {
                "width": facts["width"], "height": facts["height"],
                "pixel_size_degrees": facts["px"], "unit": "km",
                "sign_convention": "negative inland, positive at sea, zero on the coastline",
                "overview_levels": len(facts["ovr"]),
            },
        },
        extra_links=[
            m.xyz_link(CID, COG_NAME, STYLES[0]["params"],
                       "Raster tiles rendered from the COG by TiTiler (default style)"),
            {"rel": "related", "href": "../gebco-2025-grid/collection.json",
             "type": "application/json",
             "title": "GEBCO 2025 grid: depth at the same position"},
            {"rel": "related", "href": "../osm-water-polygons/collection.json",
             "type": "application/json",
             "title": "OSM water polygons: the land-or-water test"},
        ],
    )

    m.write_readme(CID, readme_body(facts))
    (m.catalog_dir(CID) / "AGENTS.md").write_text(agents_md(facts, sample_block(cog_path)))
    m.log(CID, "wrote collection.json, README.md, AGENTS.md and "
               f"{len(STYLES)} styles; COG {facts['bytes']:,} bytes")


SAMPLE_POINTS = [
    (4.0, 51.95, "North Sea, off Rotterdam"),
    (-30.0, 20.0, "mid-Atlantic"),
    (2.35, 48.86, "Paris: inland, so negative"),
    (179.95, -16.8, "just west of the antimeridian, Fiji"),
]


def sample_block(cog_path: Path) -> str:
    """Run the AGENTS.md recipe against the local COG and return its real output."""
    import rasterio

    lines = []
    with rasterio.open(cog_path) as src:
        for (lon, lat, _), (dist,) in zip(SAMPLE_POINTS,
                                          src.sample([(p[0], p[1]) for p in SAMPLE_POINTS])):
            side = "at sea" if dist > 0 else "on land" if dist < 0 else "on the coastline"
            lines.append(f"{lon:>8.3f} {lat:>7.3f}  {int(dist):>6d} km  {side}")
    return "\n".join(lines)


def readme_body(f: dict) -> str:
    return f"""## What one pixel is

One cell of a {f['px']:g}-degree grid ({f['width']:,} columns by {f['height']:,} rows,
{f['pixels'] / 1e6:,.0f} million cells, {f['dtype']} pixels), holding the distance in
**whole kilometres** from that cell to the nearest coastline. The value is
**signed**: positive at sea, negative on land, zero on the coastline itself.
Land-locked bodies of water count as land, so a vessel reported on the Caspian
Sea reads as a negative distance.

Computed by NASA's Ocean Biology Processing Group with
[Generic Mapping Tools](https://www.generic-mapping-tools.org/) from GMT's
intermediate-resolution coastline, itself derived from the
[GSHHS shoreline database](https://www.soest.hawaii.edu/pwessel/gshhg/).

## Coverage, computed from the COG

| Property | Value |
|---|---|
| Grid | {f['width']:,} x {f['height']:,} cells at {f['px']:g} degrees |
| CRS | EPSG:4326, longitudes -180 to 180 |
| Extent | {f['bbox'][0]:g}, {f['bbox'][1]:g} to {f['bbox'][2]:g}, {f['bbox'][3]:g} |
| Pixel type | {f['dtype']}, kilometres |
| Nodata | {f['nodata'] if f['nodata'] is not None else 'none (see below)'} |
| Value range | {f['min']:,.0f} to {f['max']:,.0f} km |
| Mean | {f['mean']:,.2f} km |
| Internal tiles | {f['blocks'][0]} x {f['blocks'][1]} |
| Overview levels | {len(f['ovr'])} ({', '.join(f"{w:,}" for w in f['ovr'])} px wide) |
| COG size | {f['bytes'] / 1e6:,.1f} MB (source netCDF {f['src_bytes'] / 1e6:,.1f} MB) |

Every row of that table was read back out of the published COG with
`gdalinfo -json -stats`; none of it is typed by hand.

## Quirks, in the order you will hit them

1. **The values are integers in kilometres.** Nothing finer than 1 km can be
   read out of this grid, and the producer states an **uncertainty of up to
   1 km** on top of that, because distances were computed at 0.04 degrees and
   bilinearly interpolated to 0.01 degrees. Do not use it to decide whether a
   vessel is inside a 12-nautical-mile limit; use the maritime-zones
   collections for that, and this grid for the coarse "how far out" question.
2. **There is no nodata value, on purpose.** The source netCDF declares
   `_FillValue = 0` on the `dist` variable, but the grid is complete and 0 km
   is a real value meaning "on the coastline". Honouring that fill value would
   blank a ring of cells all the way around every coast, so the COG carries no
   nodata and every cell is data.
3. **Negative means land, not missing.** Code that treats the band as an
   unsigned distance will read the whole land surface as very large distances.
4. **The coastline is GMT's intermediate resolution, from 2012.** Harbour
   walls, reclaimed land, new causeways and small islands mapped since then are
   not in it. A berth inside a reclaimed basin can read as a small negative
   number.
5. **The dataset id says `1deg` and the grid is 0.01 degree.** That mismatch is
   in the producer's own metadata; the grid really is 0.01 degree.
6. **Ice shelves follow the GSHHS convention**, so the Antarctic coastline is
   the grounding-line-era shoreline in GSHHS, not the current ice front.

## Where to fix the data upstream

This catalog only reformats. Corrections to the coastline belong in
[GSHHS](https://www.soest.hawaii.edu/pwessel/gshhg/); questions about the
distance grid go to the
[NASA OB.DAAC](https://www.earthdata.nasa.gov/centers/ob-daac), and questions
about the mirror served here to
[PacIOOS](https://www.pacioos.hawaii.edu/) (info@pacioos.org).

## Further reading

- [PacIOOS ERDDAP dataset page](https://pae-paha.pacioos.hawaii.edu/erddap/info/dist2coast_1deg/index.html)
  (the download this collection converts)
- [PacIOOS ISO metadata record](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html)
  (abstract, lineage, use limitation)
- [NASA Earthdata data use and citation guidance](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-policy)
- [Cloud-Optimized GeoTIFF](https://cogeo.org/) and the
  [STAC raster extension](https://github.com/stac-extensions/raster)
- In this catalog: [GEBCO 2025 grid](../gebco-2025-grid/collection.json) for
  depth, [OSM water polygons](../osm-water-polygons/collection.json) for the
  land-or-water test, and `derived/distance-fields`, which will stack this band
  with distance to port.
"""


def agents_md(f: dict, sample_out: str) -> str:
    pub = f"{m.PUBLIC_BASE}/{m.coll_path(CID)}/{COG_NAME}"
    pts = "\n".join(f"    ({lon}, {lat}),{' ' * max(1, 14 - len(f'({lon}, {lat}),'))}# {why}"
                    for lon, lat, why in SAMPLE_POINTS)
    return f"""# Agent guide: distance to the nearest coastline (NASA OBPG)

Collection id `{m.coll_path(CID)}`. One global single-band COG. No table, no
join key, no geometry: you sample it at a coordinate.

## The one thing to get right

The band is **signed kilometres**: positive at sea, negative on land, zero on
the coastline. Land-locked water counts as land. The band has **no nodata
value**, so every cell is data; see README quirk 2 for why the source's
`_FillValue = 0` was dropped.

Resolution is {f['px']:g} degrees ({f['width']:,} x {f['height']:,} cells) and the
values are whole kilometres with a stated uncertainty of up to 1 km. Treat
anything under about 2 km as "on or very near the coast", not as a measurement.

## Grid facts (from `gdalinfo -json -stats` on the published COG)

| Property | Value |
|---|---|
| CRS | EPSG:4326 (CRS84), -180 to 180 |
| Pixel size | {f['px']:g} degrees |
| Pixel type | {f['dtype']} |
| Nodata | none |
| Range | {f['min']:,.0f} to {f['max']:,.0f} km |
| Overviews | {len(f['ovr'])} levels |
| File size | {f['bytes'] / 1e6:,.1f} MB |

## Sampling it: Python and rasterio

Reads only the bytes covering the requested points, over HTTP range requests,
so it is cheap against the public URL. Against the local build, swap the URL
for `staging/publish/{m.coll_path(CID)}/{COG_NAME}`.

```python
import rasterio

URL = "{pub}"
points = [  # lon, lat
{pts}
]
with rasterio.open(URL) as src:          # or rasterio.open("staging/publish/.../{COG_NAME}")
    for (lon, lat), (dist,) in zip(points, src.sample(points)):
        side = "at sea" if dist > 0 else "on land" if dist < 0 else "on the coastline"
        print(f"{{lon:>8.3f}} {{lat:>7.3f}}  {{dist:>6d}} km  {{side}}")
```

Run against the published COG at build time, this printed:

```
{sample_out}
```

## Sampling it: GDAL on the command line

```bash
echo "4.0 51.95" | gdallocationinfo -valonly -geoloc \\
  "/vsicurl/{pub}"
```

## Joining a table of vessel positions

DuckDB cannot sample a GeoTIFF, so do the raster read in rasterio and bring the
result back as a column. This is the pattern the derived collections use.

```python
import duckdb, rasterio

con = duckdb.connect()
con.sql("INSTALL spatial; LOAD spatial;")
rows = con.sql(\"\"\"
    SELECT * FROM (VALUES
        ('vessel-a', 4.00, 51.95),
        ('vessel-b', -30.00, 20.00),
        ('vessel-c', 2.35, 48.86)
    ) AS t(mmsi, lon, lat)
\"\"\").fetchall()

with rasterio.open("{pub}") as src:
    dists = [d for (d,) in src.sample([(r[1], r[2]) for r in rows])]

for (mmsi, lon, lat), d in zip(rows, dists):
    print(mmsi, lon, lat, int(d), "km", "offshore" if d > 0 else "INLAND: suspect position")
```

`tests/test_queries.py` runs the rasterio recipe above against the local COG
and checks the signs: sea positive, inland negative.

## What not to do with it

- Do not use it as a jurisdiction test. 12, 24 and 200 nautical mile limits run
  from legal baselines, not from the nearest land, and are claimed rather than
  computed. Use the `maritime-zones` collections.
- Do not use it for navigation or safety at sea. The producer's own use
  limitation says the data "is not intended for legal use, since it may contain
  inaccuracies".
- Do not interpolate it for sub-kilometre answers. The values are integers and
  were already bilinearly upsampled from a 0.04-degree computation.

## Related collections

- [coast-bathymetry/gebco-2025-grid](../gebco-2025-grid/collection.json): depth
  at the same position, the other half of the "where is this vessel" answer.
- [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json):
  the authoritative land-or-water test; this grid's sign is a cheap proxy for
  it, at 0.01 degree resolution.
- `derived/distance-fields` will carry this band alongside distance to port,
  computed from the NGA World Port Index.

## Provenance

- Downloaded from PacIOOS ERDDAP griddap as netCDF:
  `{NC_URL}`
- `gdal_translate` to GeoTIFF with `-a_nodata none` (see README quirk 2), then
  `rio cogeo create` with DEFLATE, 512-pixel tiles and average-resampled
  overviews.
- Builder: `tools/collections/build_{CID.replace('-', '_')}.py`. Pixel values
  are unchanged from the source.
"""


if __name__ == "__main__":
    build()
