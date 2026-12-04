#!/usr/bin/env python3
"""coast-bathymetry/gebco-2025-grid: the GEBCO_2025 global 15 arc-second grid.

One global int16 COG of elevation in metres, positive up: negative values are
depth below mean sea level, positive values are land and ice-surface height.
Built from GEBCO's own eight 90-by-90-degree GeoTIFF tiles on the CEDA archive,
not from a third-party mirror, so the bytes trace to the producer.

This COG is the input for the planned `coast-bathymetry/depth-bands` and
`coast-bathymetry/distance-fields` collections.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import marcommon as m  # noqa: E402

CID = "gebco-2025-grid"
SRC = m.source_dir(CID)
TMP = m.tmp_dir(CID)
OUT = m.publish_dir(CID)
COG_NAME = "gebco-2025-elevation.tif"

# GEBCO moved its downloads from BODC to the CEDA archive; the old
# bodc.ac.uk/data/open_download/gebco/gebco_2025/... paths now 404. GEBCO's
# GeoTIFF download is the ice-surface elevation grid as eight 90-by-90-degree
# tiles, offered both as one zip and as the loose tiles.
#
# The tiles are fetched one by one rather than through the zip because the zip
# stream from dap.ceda.ac.uk repeatedly died mid-transfer ("HTTP/2 stream was not
# closed cleanly: CANCEL"), while the loose tiles answer with accept-ranges and
# resume cleanly. Same bytes, and a failure costs one tile instead of 4 GB.
TILE_BASE = ("https://dap.ceda.ac.uk/bodc/gebco/global/gebco_2025/"
             "ice_surface_elevation/geotiff")
ZIP_URL = f"{TILE_BASE}/gebco_2025_geotiff.zip"
TILES = [f"gebco_2025_{ns}_{we}.tif"
         for ns in ("n90.0_s0.0", "n0.0_s-90.0")
         for we in ("w-180.0_e-90.0", "w-90.0_e0.0", "w0.0_e90.0", "w90.0_e180.0")]
DOI = "10.5285/37c52e96-24ea-67ce-e063-7086abc05f29"

# Ocean bands: the coast-bathymetry cyan sequential family, deep to shallow
# (docs/research/styles-plan.md). Land bands: neutral tans, then near-white for
# the ice sheets and the highest ground.
OCEAN = [
    [[-11500, -6000], [9, 37, 58, 255]],
    [[-6000, -4000], [13, 58, 96, 255]],
    [[-4000, -2000], [20, 83, 130, 255]],
    [[-2000, -1000], [28, 111, 165, 255]],
    [[-1000, -200], [57, 142, 192, 255]],
    [[-200, -50], [94, 174, 215, 255]],
    [[-50, -20], [143, 203, 234, 255]],
    [[-20, 0], [191, 227, 245, 255]],
]
LAND = [
    [[0, 200], [206, 199, 166, 255]],
    [[200, 1000], [186, 170, 128, 255]],
    [[1000, 2500], [158, 134, 95, 255]],
    [[2500, 4000], [196, 188, 180, 255]],
    [[4000, 9000], [238, 238, 240, 255]],
]
CLEAR_LAND = [[[0, 9000], [0, 0, 0, 0]]]
CLEAR_OCEAN = [[[-11500, 0], [0, 0, 0, 0]]]

STYLES = [
    {
        "file": "default.json",
        "name": "Hypsometric: depth and land height",
        "title": "Hypsometric depth and land height",
        "params": {"colormap": OCEAN + LAND},
        "description": (
            "Default. The classic depth map: eight cyan steps from the deepest trenches "
            "(below -6000 m) through -4000, -2000, -1000, -200, -50 and -20 m to the "
            "palest band for 0 to -20 m, with land in five neutral tans and near-whites "
            "above 0, 200, 1000, 2500 and 4000 m. Shallow water reads pale, so port "
            "approaches and banks stand out against the open ocean. "
            "No legend renders for this style, or for any style of a raster collection: "
            "the data browser derives a legend only from a fill or circle layer coloured "
            "by a match or step expression, and this is a raster layer, so the breaks are "
            "listed here instead."
        ),
    },
    {
        "file": "ocean-depth-only.json",
        "name": "Ocean depth only",
        "title": "Ocean depth only, land transparent",
        "params": {"colormap": OCEAN + CLEAR_LAND},
        "description": (
            "The same eight cyan depth steps, with every cell at or above 0 m left fully "
            "transparent. This is the style to put over a basemap: the land comes from the "
            "basemap and the ocean from GEBCO, so coastlines stay legible and vessel points "
            "drawn on top are not lost against a tan continent. "
            "No legend renders for a raster layer."
        ),
    },
    {
        "file": "shallow-water-risk.json",
        "name": "Shallow water risk",
        "title": "Shallow water risk: under 20 m",
        "params": {"colormap": [
            [[-11500, -200], [13, 58, 96, 255]],
            [[-200, -20], [57, 142, 192, 255]],
            [[-20, 0], [230, 150, 29, 255]],
        ] + CLEAR_LAND},
        "description": (
            "A hard cut at 20 m: everything shallower than 20 m in amber, the 20 to 200 m "
            "shelf in mid cyan, everything deeper in one dark cyan, land transparent. "
            "Amber is the grounding-and-anchoring band, where a deep-draught vessel has no "
            "business and an anchored one probably does. This style is a coarse warning "
            "flag: the grid is 15 arc-seconds (about 450 m at the equator) and interpolated "
            "from mixed-quality soundings, so it will miss individual shoals and wrecks. "
            "Never use it for navigation. "
            "No legend renders for a raster layer."
        ),
    },
    {
        "file": "seafloor-hillshade.json",
        "name": "Seafloor hillshade",
        "title": "Seafloor hillshade (terrain shape)",
        "params": {"algorithm": "hillshade"},
        "description": (
            "Greyscale hillshade computed from the elevation band by the tiler, with no "
            "colour ramp at all. Reading shape instead of value makes mid-ocean ridges, "
            "fracture zones, seamounts, trenches and the shelf break obvious, and it also "
            "makes the seams of the compilation obvious: smooth featureless patches are "
            "interpolated bathymetry where no survey exists, and the sharp-edged corridors "
            "are multibeam survey tracks. That contrast shows how much of the ocean floor "
            "has actually been measured, as against interpolated. "
            "No legend renders for a raster layer."
        ),
    },
    {
        "file": "land-and-ice-elevation.json",
        "name": "Land and ice-surface elevation",
        "title": "Land and ice-surface elevation only",
        "params": {"colormap": LAND + CLEAR_OCEAN},
        "description": (
            "Only the positive side of the grid, in five steps above 0, 200, 1000, 2500 and "
            "4000 m, with all water transparent. GEBCO is a terrain model of the whole "
            "planet, not only the sea floor, and this grid is the ice-surface variant, so "
            "Greenland and Antarctica show the top of the ice sheet rather than the rock "
            "beneath it. Use this style to confirm that a position reported on land really "
            "is on land, and how high up. "
            "No legend renders for a raster layer."
        ),
    },
]

SAMPLE_POINTS = [
    (4.0, 51.95, "North Sea off Rotterdam: shallow shelf"),
    (142.2, 11.35, "Challenger Deep, Mariana Trench"),
    (-30.0, 20.0, "mid-Atlantic, abyssal plain"),
    (2.35, 48.86, "Paris: land, so positive"),
    (179.95, -16.8, "just west of the antimeridian, Fiji"),
]


def sample_block(cog_path: Path) -> str:
    """Run the AGENTS.md recipe against the local COG and return its real output."""
    out = []
    with m.rasterio_proj():
        import rasterio

        with rasterio.open(cog_path) as src:
            for (lon, lat, why), (z,) in zip(
                    SAMPLE_POINTS, src.sample([(p[0], p[1]) for p in SAMPLE_POINTS])):
                kind = f"{abs(int(z)):,} m deep" if z < 0 else f"{int(z):,} m above sea level"
                out.append(f"{lon:>8.3f} {lat:>7.3f}  {int(z):>7d}  {kind:<24} {why}")
    return "\n".join(out)


def build(refresh: bool = False) -> None:
    m.log(CID, f"downloading {len(TILES)} GEBCO_2025 GeoTIFF tiles from the CEDA archive")
    tiles_dir = SRC / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    tiles = [m.download(f"{TILE_BASE}/{name}", tiles_dir / name, timeout=7200)
             for name in TILES]
    total = sum(t.stat().st_size for t in tiles)
    m.log(CID, f"{len(tiles)} tiles, {total:,} bytes: {', '.join(t.name for t in tiles)}")

    cog_path = OUT / COG_NAME
    # 86,400 x 43,200 int16 is 7.5 GB before compression, past the 4 GB classic
    # TIFF limit, so BIGTIFF is mandatory. PREDICTOR=2 (horizontal differencing)
    # suits a smooth integer elevation surface; average-resampled overviews keep a
    # zoomed-out view honest for a continuous field.
    # A built COG is left alone unless --refresh says otherwise, so a
    # documentation-only rerun is cheap: it re-reads the COG and rewrites
    # collection.json, the README, the agent guide and the styles.
    if refresh or not cog_path.exists():
        vrt = TMP / "gebco-2025.vrt"
        m.run(["gdalbuildvrt", "-q", "-overwrite", vrt, *tiles])
        cmd = m.cog(vrt, cog_path, extra=["--blocksize", "512",
                                          "--co", "BIGTIFF=YES",
                                          "--co", "PREDICTOR=2",
                                          "--co", "NUM_THREADS=ALL_CPUS"])
        m.log(CID, f"COG written with: {cmd}")
    else:
        m.log(CID, f"{cog_path.name} is already built; reading it back")

    info = m.gdal_info(cog_path)
    band = info["bands"][0]
    stats = band.get("metadata", {}).get("", {})
    size = info["size"]
    c = info["cornerCoordinates"]
    bbox = [min(c["lowerLeft"][0], c["upperLeft"][0]), min(c["lowerLeft"][1], c["lowerRight"][1]),
            max(c["lowerRight"][0], c["upperRight"][0]), max(c["upperLeft"][1], c["upperRight"][1])]
    facts = {
        "width": size[0], "height": size[1], "pixels": size[0] * size[1],
        "px": abs(info["geoTransform"][1]), "dtype": band["type"],
        "nodata": band.get("noDataValue"),
        "min": float(stats["STATISTICS_MINIMUM"]), "max": float(stats["STATISTICS_MAXIMUM"]),
        "mean": float(stats["STATISTICS_MEAN"]), "stddev": float(stats["STATISTICS_STDDEV"]),
        "ovr": m.overview_widths(band), "blocks": band.get("block"),
        "bytes": cog_path.stat().st_size, "src_bytes": total,
        "tiles": len(tiles), "bbox": bbox,
    }
    facts["arcsec"] = facts["px"] * 3600
    m.log(CID, f"COG facts: {facts}")

    styles = {s["file"]: m.raster_style_doc(
        CID, COG_NAME, s["name"], params=s["params"],
        attribution=m.entry(CID)["attribution"], bounds=bbox, maxzoom=10)
        for s in STYLES}
    m.write_style_files(m.catalog_dir(CID), styles)

    description = (
        f"The [GEBCO_2025 Grid](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid): "
        f"a continuous global terrain model at "
        f"{facts['arcsec']:.0f} arc-second intervals (about 450 m at the equator), "
        f"as one {facts['bytes'] / 1e9:,.2f} GB Cloud-Optimized GeoTIFF of "
        f"{facts['width']:,} by {facts['height']:,} cells "
        f"({facts['pixels'] / 1e9:,.2f} billion of them). Values are elevation in "
        "whole metres, positive up: negative is depth below mean sea level, positive "
        "is height of land or, over Greenland and Antarctica, of the ice surface. The "
        f"grid runs from {facts['min']:,.0f} m to {facts['max']:,.0f} m.\n\n"
        "GEBCO is compiled by the "
        "[GEBCO Bathymetric Compilation Group](https://www.gebco.net/) under the "
        "[Nippon Foundation-GEBCO Seabed 2030](https://seabed2030.org/) project, from "
        "multibeam and single-beam surveys, regional compilations and satellite-derived "
        "bathymetry. Only about a quarter "
        "of the sea floor has been measured at modern resolution; everywhere else the "
        "surface is predicted, and the companion "
        "[Type Identifier (TID) grid](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid) "
        "records which cells are measured and which are predicted. GEBCO's own disclaimer "
        "says the grid must not be used for navigation or for any purpose involving "
        "safety at sea.\n\n"
        "For a vessel position this answers \"how deep is the water here\" with one "
        "raster sample: shallow enough to anchor, deep enough for a laden tanker, or on "
        "land and therefore a bad position. Pair it with "
        "[coast-bathymetry/nasa-dist2coast](../nasa-dist2coast/collection.json) for "
        "distance from shore. The [agent guide](AGENTS.md) has the sampling recipes, the "
        "ice-surface caveat and the limits of a 15 arc-second grid in shallow water."
    )

    key, asset = m.cog_asset(
        cog_path,
        f"GEBCO_2025 elevation, {facts['arcsec']:.0f} arc-second global grid (COG)",
        description=(
            f"Single-band elevation in metres, positive up, {facts['dtype']} pixels on a "
            f"{facts['width']:,} x {facts['height']:,} grid at {facts['px']:.6f} degrees "
            f"({facts['arcsec']:.0f} arc-seconds), {facts['blocks'][0]}x{facts['blocks'][1]} "
            f"internal tiles and {len(facts['ovr'])} overview levels. Nodata is "
            f"{facts['nodata']:,.0f}, carried over from GEBCO's own tiles, but no cell "
            f"holds it: the minimum is {facts['min']:,.0f} m, so the grid is complete and "
            "every cell carries an elevation. This is the ice-surface "
            "variant, so the Greenland and Antarctic cells are the top of the ice sheet; "
            "GEBCO publishes a separate sub-ice topography grid, which this catalog does "
            f"not mirror. Mosaicked from GEBCO's {len(tiles)} published 90-by-90-degree "
            "GeoTIFF tiles with gdalbuildvrt and written as a COG with rio-cogeo; pixel "
            "values are unchanged."),
    )

    m.write_collection(
        collection_id=CID,
        title="GEBCO 2025 global bathymetry and elevation grid (15 arc-second)",
        description=description,
        keywords=["bathymetry", "depth", "elevation", "terrain", "seafloor", "gebco",
                  "seabed 2030", "raster", "cog", "global"],
        bbox=bbox,
        temporal=("2025-08-06T00:00:00Z", "2025-08-06T00:00:00Z"),
        row_count=None,
        columns=[],
        data_path=None,
        data_title=None,
        pmtiles_path=None,
        pmtiles_title=None,
        styles=[{"file": s["file"], "title": s["title"],
                 "description": s["description"], "default": s["file"] == "default.json"}
                for s in STYLES],
        extra_assets={key: asset},
        primary_geometry=None,
        extra_fields={
            "stac_extensions": [m.PORTOLAN_SCHEMA, m.FILE_EXT, m.WEB_MAP_LINKS_EXT,
                                m.RASTER_EXT, m.PROJ_EXT],
            "sci:doi": DOI,
            "sci:citation": m.entry(CID)["citation"],
            "maritime:raster_grid": {
                "width": facts["width"], "height": facts["height"],
                "pixel_size_degrees": facts["px"],
                "pixel_size_arcseconds": round(facts["arcsec"], 3),
                "unit": "m",
                "sign_convention": "elevation positive up; negative is depth below mean sea level",
                "variant": "ice surface elevation (not sub-ice topography)",
                "overview_levels": len(facts["ovr"]),
            },
        },
        extra_links=[
            m.xyz_link(CID, COG_NAME, STYLES[0]["params"],
                       "Raster tiles rendered from the COG by TiTiler (hypsometric default)"),
            {"rel": "cite-as", "href": f"https://doi.org/{DOI}", "type": "text/html",
             "title": "GEBCO_2025 Grid DOI"},
            {"rel": "related", "href": "../nasa-dist2coast/collection.json",
             "type": "application/json",
             "title": "Distance to the nearest coastline at the same position"},
        ],
    )

    m.write_readme(CID, readme_body(facts))
    (m.catalog_dir(CID) / "AGENTS.md").write_text(agents_md(facts, sample_block(cog_path)))
    # gdalinfo -stats leaves a .aux.xml beside each raster, caching the statistics.
    # It is a build artifact, not something to publish, so it goes before the run ends.
    for junk in OUT.glob("*.aux.xml"):
        junk.unlink()
    m.log(CID, f"wrote collection.json, README.md, AGENTS.md and {len(STYLES)} styles; "
               f"COG {facts['bytes']:,} bytes")


def readme_body(f: dict) -> str:
    return f"""## What one pixel is

One cell of a {f['arcsec']:.0f} arc-second grid ({f['px']:.6f} degrees, about 450 m at
the equator and narrowing with latitude), holding elevation in whole metres,
positive up. Negative is depth below mean sea level; positive is the height of
land, or of the ice surface over Greenland and Antarctica. The grid is
pixel-centre registered and complete. [GEBCO](https://www.gebco.net/)'s tiles
declare a nodata value of
{f['nodata']:,.0f} and the COG keeps it, but no cell holds it: the minimum
elevation in the grid is {f['min']:,.0f} m, so every one of the
{f['pixels'] / 1e9:,.2f} billion cells carries a real elevation.

This is the ice-surface elevation variant of GEBCO_2025. GEBCO also
publishes a sub-ice topography and bathymetry grid showing bedrock beneath the
ice sheets, available from
[GEBCO directly](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid);
this catalog does not mirror it.

## Coverage, computed from the COG

| Property | Value |
|---|---|
| Grid | {f['width']:,} x {f['height']:,} cells at {f['px']:.6f} degrees ({f['arcsec']:.0f} arc-seconds) |
| Cells | {f['pixels']:,} |
| CRS | EPSG:4326, longitudes -180 to 180 |
| Extent | {f['bbox'][0]:g}, {f['bbox'][1]:g} to {f['bbox'][2]:g}, {f['bbox'][3]:g} |
| Pixel type | {f['dtype']}, metres, positive up |
| Nodata | {f['nodata']:,.0f} (declared by GEBCO's tiles, used by no cell) |
| Value range | {f['min']:,.0f} m to {f['max']:,.0f} m |
| Mean / standard deviation | {f['mean']:,.1f} m / {f['stddev']:,.1f} m |
| Internal tiles | {f['blocks'][0]} x {f['blocks'][1]} |
| Overview levels | {len(f['ovr'])} ({', '.join(f"{w:,}" for w in f['ovr'])} px wide) |
| COG size | {f['bytes'] / 1e9:,.2f} GB, mosaicked from {f['tiles']} source tiles ({f['src_bytes'] / 1e9:,.2f} GB of GeoTIFF) |

Every row of that table was read back out of the published COG with
`gdalinfo -json -stats`; none of it is typed by hand.

## Quirks, in the order they come up

1. **GEBCO's own disclaimer: the grid is supplied as is and must not be used
   for navigation or any purpose relating to safety at sea.** Around a quarter
   of the ocean floor has been measured at modern resolution; the rest is
   interpolated or satellite-predicted. The companion
   [TID grid](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)
   records the data type behind every cell, and is the way to tell measurement
   from prediction. This catalog does not mirror the TID grid yet.
2. 15 arc-seconds is coarse resolution for harbour-scale features. A cell is
   roughly 450 m across at the equator, so harbour basins, dredged channels,
   breakwaters and individual shoals fall below the grid. A depth reading
   inside a port is a neighbourhood average; it does not represent the depth
   at a specific berth.
3. Positive values include ice surface as well as land. Over Greenland and
   Antarctica they represent the ice surface, which can be thousands of
   metres above the sea floor beneath. See the variant note above.
4. The vertical datum is assumed to be mean sea level, per GEBCO's own
   documentation, with WGS84 as the horizontal datum. The grid carries no
   tidal or geoid correction, so a nominal 3 m depth value is not the same as
   a charted datum depth.
5. A cell's elevation crossing zero marks the grid's coastline, which differs
   from the OSM coastline and from any national shoreline. Use
   [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json)
   for a land-or-water test, and this grid for depth.
6. GEBCO moved its downloads to the
   [CEDA archive](https://data.ceda.ac.uk/bodc/gebco/global/gebco_2025); the
   older `bodc.ac.uk/data/open_download/...` paths return 404. The source asset
   links below point at CEDA.

## Where to fix the data upstream

Nothing is corrected here. Soundings and compilation errors belong to
[GEBCO and Seabed 2030](https://www.gebco.net/about-us/contact-us); national
hydrographic offices contribute the surveys, and the
[IHO Data Centre for Digital Bathymetry](https://www.ncei.noaa.gov/products/iho-data-center-digital-bathymetry)
is where new soundings are lodged.

## Further reading

- [GEBCO_2025 Grid product page](https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2025-grid)
  (grid definition, variants, terms)
- [GEBCO gridded bathymetry downloads](https://www.gebco.net/data-products/gridded-bathymetry-data)
  and the [user-defined area download app](https://download.gebco.net/)
- [Release note, 6 August 2025](https://www.gebco.net/news/release-gebco2025-grid)
- [Seabed 2030](https://seabed2030.org/), the project behind the compilation
- [Cloud-Optimized GeoTIFF](https://cogeo.org/) and the
  [STAC raster extension](https://github.com/stac-extensions/raster)
- In this catalog: [distance to the nearest coastline](../nasa-dist2coast/collection.json),
  and the planned `coast-bathymetry/depth-bands`, which will polygonize this grid into
  legend-bearing vector depth classes.
"""


def agents_md(f: dict, sample_out: str) -> str:
    pub = f"{m.PUBLIC_BASE}/{m.coll_path(CID)}/{COG_NAME}"
    pts = "\n".join(f"    ({lon}, {lat}),  # {why}" for lon, lat, why in SAMPLE_POINTS)
    return f"""# Agent guide: GEBCO 2025 global bathymetry and elevation grid

Collection id `{m.coll_path(CID)}`. One global single-band COG. No table, no
join key, no geometry: the collection is sampled at a coordinate.

## The one thing to get right

The band holds elevation in metres, positive up. Water is negative. Negate the
value to express depth as a positive number. A positive value means land or
ice surface, which for a vessel position means the position is wrong, the
vessel is in a basin too small for the grid, or it is on a lake.

The grid is {f['arcsec']:.0f} arc-seconds ({f['px']:.6f} degrees), so a sample is an
area average over roughly 450 x 450 m at the equator. Do not treat it as a
sounding, and never use it for navigation.

## Grid facts (from `gdalinfo -json -stats` on the published COG)

| Property | Value |
|---|---|
| CRS | EPSG:4326 (CRS84), -180 to 180 |
| Size | {f['width']:,} x {f['height']:,} ({f['pixels']:,} cells) |
| Pixel size | {f['px']:.6f} degrees ({f['arcsec']:.0f} arc-seconds) |
| Pixel type | {f['dtype']}, metres, positive up |
| Nodata | {f['nodata']:,.0f}, declared but unused; the grid is complete |
| Range | {f['min']:,.0f} to {f['max']:,.0f} m |
| Internal tiles | {f['blocks'][0]} x {f['blocks'][1]} |
| Overviews | {len(f['ovr'])} levels |
| File size | {f['bytes'] / 1e9:,.2f} GB |

## Sampling it: Python and rasterio

`src.sample` fetches only the internal tiles covering the points, over HTTP
range requests, so this costs a few hundred kilobytes against the public URL
rather than {f['bytes'] / 1e9:,.1f} GB. Against the local build, swap the URL for
`staging/publish/{m.coll_path(CID)}/{COG_NAME}`.

```python
import rasterio

URL = "{pub}"
points = [  # lon, lat
{pts}
]
with rasterio.open(URL) as src:
    for (lon, lat), (z,) in zip(points, src.sample(points)):
        state = f"{{abs(int(z)):,}} m deep" if z < 0 else f"{{int(z):,}} m above sea level"
        print(f"{{lon:>8.3f}} {{lat:>7.3f}} {{int(z):>7d}}  {{state}}")
```

Run against the published COG at build time, this printed:

```
{sample_out}
```

## Sampling it: GDAL on the command line

```bash
echo "142.2 11.35" | gdallocationinfo -valonly -geoloc \\
  "/vsicurl/{pub}"
```

## Classifying a vessel position by depth

The bands below are the ones the planned `coast-bathymetry/depth-bands` collection will
polygonize, so using them here keeps the two consistent.

```python
import rasterio

BANDS = [(0, "on land or ice"), (-20, "under 20 m: anchoring and grounding risk"),
         (-200, "20-200 m: continental shelf"), (-2000, "200-2000 m: slope"),
         (-12000, "deeper than 2000 m: open ocean")]

def depth_band(z):
    if z >= 0:
        return BANDS[0][1]
    for edge, label in BANDS[1:]:
        if z > edge:
            return label
    return BANDS[-1][1]

with rasterio.open("{pub}") as src:
    for (lon, lat), (z,) in zip([(4.0, 51.95), (142.2, 11.35)],
                                src.sample([(4.0, 51.95), (142.2, 11.35)])):
        print(lon, lat, int(z), depth_band(int(z)))
```

## Joining a table of vessel positions

DuckDB cannot sample a GeoTIFF. Read the positions with DuckDB, sample with
rasterio, and carry the depth back as a column.

```python
import duckdb, rasterio

con = duckdb.connect()
rows = con.sql(\"\"\"
    SELECT * FROM (VALUES
        ('vessel-a', 4.00, 51.95),
        ('vessel-b', 142.20, 11.35),
        ('vessel-c', 2.35, 48.86)
    ) AS t(mmsi, lon, lat)
\"\"\").fetchall()

with rasterio.open("{pub}") as src:
    depths = [int(z) for (z,) in src.sample([(r[1], r[2]) for r in rows])]

for (mmsi, lon, lat), z in zip(rows, depths):
    print(mmsi, lon, lat, z, "m", "ON LAND: suspect position" if z >= 0 else "")
```

`tests/test_raster_samples.py` runs every Python fence on this page against
the local COG and fails the gates if one stops running or prints nothing, so
these recipes reflect real, tested output.

## What not to do with it

- Never for navigation, passage planning or any safety-at-sea purpose. GEBCO
  issues that instruction itself.
- Do not read it as a charted depth: no tidal or datum reduction is applied.
- Do not infer "no data" from a smooth area. Smoothness means interpolated. No
  cell is nodata, so nothing in this grid marks a gap in measurement; the TID
  grid is the only way to tell measurement from prediction.
- Do not use positive values as a land mask near the ice sheets; see the
  ice-surface variant note in the README.

## Related collections

- [coast-bathymetry/nasa-dist2coast](../nasa-dist2coast/collection.json):
  distance from shore, the other cheap raster sample for a vessel position.
- [coast-bathymetry/osm-water-polygons](../osm-water-polygons/collection.json):
  the land-or-water test this grid should not be used for.
- [`coast-bathymetry/depth-bands`](../depth-bands/README.md) polygonizes this grid into vector depth
  classes, which, unlike a raster, can carry a legend in the data browser.

## Provenance

- Downloaded from the CEDA archive: the {f['tiles']} loose 90-by-90-degree
  GeoTIFF tiles of the ice-surface elevation variant, under
  `{TILE_BASE}/`.
  [GEBCO](https://www.gebco.net/) also offers them bundled as `{ZIP_URL}`; the builder fetches the loose
  tiles because that zip stream repeatedly died mid-transfer from this host,
  while the tiles answer with `accept-ranges` and resume.
- `gdalbuildvrt` over the tiles, then `rio cogeo create` with DEFLATE,
  PREDICTOR=2, BIGTIFF=YES, 512-pixel internal tiles and average-resampled
  overviews. {f['width']:,} x {f['height']:,} int16 is 7.5 GB uncompressed, past the
  classic TIFF 4 GB limit, hence BIGTIFF.
- DOI `{DOI}`. Builder:
  `tools/collections/build_{CID}.py`. Pixel values are
  unchanged from GEBCO's published tiles.
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true",
                        help="rewrite the COG even when it is already built")
    build(refresh=parser.parse_args().refresh)
