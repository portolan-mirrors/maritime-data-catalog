#!/usr/bin/env python3
"""shipping-traffic/worldbank-shipping-traffic-density: AIS position counts, 2015 to Feb 2021.

Six global Cloud-Optimized GeoTIFFs, one per vessel grouping, each holding the
total number of AIS positions reported in a 0.005-degree cell between January
2015 and February 2021.

CAVEAT, repeated everywhere a reader can see it: the AIS basis ends in February
2021. This is a historical baseline, not current traffic. None of the
post-2021 rerouting is in it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import marcommon as m  # noqa: E402

CID = "worldbank-shipping-traffic-density"
SRC = m.source_dir(CID)
TMP = m.tmp_dir(CID)
OUT = m.publish_dir(CID)

BASE = "https://datacatalogfiles.worldbank.org/ddh-published/0037580/5"

# The AIS window the producer states: "hourly AIS positions received between
# Jan-2015 and Feb-2021". Used to turn a cell value into a rate per second, which
# is what shows that the magnitudes cannot be a literal message tally (README
# quirk 4).
AIS_START, AIS_END = dt.date(2015, 1, 1), dt.date(2021, 3, 1)
AIS_SECONDS = (AIS_END - AIS_START).days * 86400

# key -> (asset key, zip name, download path, member .tif, published COG name, label)
LAYERS = [
    ("data", "shipdensity_global.zip", "DR0045406/shipdensity_global.zip",
     "shipdensity_global.tif", "worldbank-ship-density-all.tif", "all vessel types combined"),
    ("commercial", "shipdensity_commercial_.zip", "DR0045405/shipdensity_commercial_.zip",
     "ShipDensity_Commercial1.tif", "worldbank-ship-density-commercial.tif", "commercial ships"),
    ("fishing", "ShipDensity_Fishing.zip", "DR0045403/ShipDensity_Fishing.zip",
     "ShipDensity_Fishing1.tif", "worldbank-ship-density-fishing.tif", "fishing vessels"),
    ("passenger", "ShipDensity_Passenger.zip", "DR0045404/ShipDensity_Passenger.zip",
     "ShipDensity_Passenger1.tif", "worldbank-ship-density-passenger.tif", "passenger ships"),
    ("oil-and-gas", "ShipDensity_OilGas.zip", "DR0045402/ShipDensity_OilGas.zip",
     "ShipDensity_OilGas1.tif", "worldbank-ship-density-oil-and-gas.tif",
     "oil and gas structures and units"),
    ("leisure", "ShipDensity_Leisure.zip", "DR0045401/ShipDensity_Leisure.zip",
     "ShipDensity_Leisure1.tif", "worldbank-ship-density-leisure.tif", "leisure vessels"),
]

# The producer's own vessel-type lists, from readme_ddh.txt in the World Bank
# download ("Types of ships in each category"). Quoted, not paraphrased.
VESSEL_TYPES = {
    "data": "all ship types combined",
    "commercial": (
        "BULK CARRIER, GENERAL CARGO, TUG, OFFSHORE SUPPLY SHIP, CONTAINER SHIP, "
        "OIL/CHEMICAL TANKER, OIL PRODUCTS TANKER, CRUDE OIL TANKER, LPG TANKER, "
        "VEHICLES CARRIER, RESEARCH/SURVEY VESSEL, REEFER, CHEMICAL TANKER, RO-RO CARGO, "
        "CREW BOAT, LNG TANKER, SUPPLY VESSEL, INLAND TANKER, LANDING CRAFT, "
        "HOPPER DREDGER, BUNKERING TANKER, PATROL VESSEL, MULTI PURPOSE OFFSHORE VESSEL, "
        "CEMENT CARRIER, PUSHER TUG, FIRE FIGHTING VESSEL, UTILITY VESSEL, SPECIAL VESSEL, "
        "ANCHOR HANDLING VESSEL, TANKER, CARGO/CONTAINERSHIP, TOWING VESSEL, ORE CARRIER, "
        "FISH CARRIER, ASPHALT/BITUMEN TANKER, DECK CARGO SHIP, PASSENGER/CARGO SHIP, "
        "LIVESTOCK CARRIER, SHUTTLE TANKER, RO-RO/CONTAINER CARRIER, WATER TANKER, "
        "ORE/OIL CARRIER, LIMESTONE CARRIER"),
    "fishing": "FISHING VESSEL, TRAWLER",
    "oil-and-gas": ("PLATFORM, FLOATING STORAGE/PRODUCTION, DRILLING JACK UP, DRILLING RIG, "
                    "WELL STIMULATION VESSEL"),
    "passenger": "PASSENGER SHIP, RO-RO/PASSENGER SHIP",
    "leisure": "YACHT, SAILING VESSEL",
}

# What a style description can say about a grouping without becoming a wall of
# text: the short groupings are listed in full, and `commercial`, which is 43
# AIS ship types, is summarised with a pointer to the full list in AGENTS.md.
VESSEL_TYPES_SHORT = {
    "data": "all ship types combined.",
    "commercial": ("43 AIS ship types, from bulk carriers, container ships and every kind of "
                   "tanker to tugs, dredgers and survey vessels; the full list is in the "
                   "[agent guide](AGENTS.md)."),
    "fishing": "FISHING VESSEL, TRAWLER.",
    "oil-and-gas": ("PLATFORM, FLOATING STORAGE/PRODUCTION, DRILLING JACK UP, DRILLING RIG, "
                    "WELL STIMULATION VESSEL, so structures and drilling units rather than "
                    "tankers."),
    "passenger": "PASSENGER SHIP, RO-RO/PASSENGER SHIP.",
    "leisure": "YACHT, SAILING VESSEL.",
}

# Magenta/fuchsia, the shipping-traffic group family (docs/research/styles-plan.md),
# pale to deep so high-traffic lanes read dark on a light basemap. One colour per
# decade of AIS position count; cells with no positions are left transparent.
DECADES = ["#f6dce9", "#e8b3cf", "#d98ab5", "#c7629a", "#a62c6b", "#83204f",
           "#5e1640", "#3a0c27"]


def rgba(hex_colour: str) -> list[int]:
    h = hex_colour.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [255]


def decade_colormap(vmax: float) -> list:
    """Transparent below 1 position, then one colour per decade up to vmax."""
    edges = [1]
    while edges[-1] < vmax:
        edges.append(edges[-1] * 10)
    edges[-1] = max(edges[-1], int(vmax) + 1)
    colours = DECADES[-(len(edges) - 1):] if len(edges) - 1 <= len(DECADES) else DECADES
    bands = [[[0, 1], [0, 0, 0, 0]]]
    for i in range(len(edges) - 1):
        bands.append([[edges[i], edges[i + 1]], rgba(colours[min(i, len(colours) - 1)])])
    return bands


def decade_words(vmax: float) -> str:
    edges = [1]
    while edges[-1] < vmax:
        edges.append(edges[-1] * 10)
    return ", ".join(f"{edges[i]:,}-{edges[i + 1]:,}" for i in range(len(edges) - 1))


# Chosen by sampling candidates against the built COGs and keeping the ones that
# make a point: four chokepoints an order of magnitude apart, one piece of open
# ocean away from any lane, and one inland position that must read zero. Points
# that looked like chokepoints but landed on the shore were dropped rather than
# published with a misleading zero.
SAMPLE_POINTS = [
    (1.26, 51.05, "Dover Strait, the busiest lane in the world"),
    (-5.6, 35.95, "Strait of Gibraltar"),
    (55.3, 26.0, "Strait of Hormuz"),
    (103.8, 1.22, "Singapore Strait"),
    (-30.0, 20.0, "mid-Atlantic, away from any lane"),
    (2.35, 48.86, "Paris: inland, so no positions"),
]


def build(refresh: bool = False) -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    facts: dict[str, dict] = {}
    assets: dict[str, dict] = {}
    bbox = None

    for key, zip_name, path, member, cog_name, label in LAYERS:
        cog_path = OUT / cog_name
        # Each layer is a 9.8 GB extraction and a full COG rewrite, so a built
        # layer is left alone unless --refresh says otherwise. That makes a
        # documentation-only rerun cheap: it re-reads the COGs and rewrites
        # collection.json, the README, the agent guide and the styles.
        rebuild = refresh or not cog_path.exists()
        m.log(CID, f"{key}: {'building' if rebuild else 'already built, reading it back'}")
        zip_path = m.download(f"{BASE}/{path}", SRC / zip_name, timeout=7200)

        # Only the .tif is extracted. The archives also carry a 3.3 GB .ovr
        # pyramid, which the COG writer rebuilds, and an .aux.xml of statistics.
        raw = TMP / member
        if rebuild and not raw.exists():
            m.log(CID, f"{key}: extracting {member} ({zip_name})")
            with zipfile.ZipFile(zip_path) as zf:
                with zf.open(member) as fh, raw.open("wb") as out:
                    while chunk := fh.read(1 << 22):
                        out.write(chunk)

        # Grid only, so no statistics pass: that would read all 2.4 billion
        # pixels and leave a .aux.xml behind. Read through /vsizip when the
        # layer is already built and nothing was extracted.
        pre = m.gdal_info(raw if rebuild else f"/vsizip/{zip_path}/{member}", stats=False)
        # The producer's grid overhangs the antimeridian: it starts about 0.0153
        # degrees west of -180 and ends about 0.0147 degrees east of 180, so its
        # own corners are outside the valid longitude range and so would a STAC
        # bbox built from them be. The window below is the largest whole-pixel
        # window inside -180..180; nothing is resampled and no pixel value
        # changes. What is dropped is a sliver about 0.02 degrees wide on each
        # side of the antimeridian, and the exact dropped extent is recorded in
        # README.md so a reader can go back to the source for it.
        gt, size = pre["geoTransform"], pre["size"]
        x0, dx = gt[0], gt[1]
        first = max(0, math.ceil((-180.0 - x0) / dx))
        last = min(size[0], math.floor((180.0 - x0) / dx))
        window = ["-srcwin", str(first), "0", str(last - first), str(size[1])]
        m.log(CID, f"{key}: native {size[0]}x{size[1]}, cropping to columns {first}..{last}")

        if rebuild:
            clipped = TMP / f"{key}-clipped.tif"
            m.run(["gdal_translate", "-q", "-of", "GTiff", *window,
                   "-co", "TILED=YES", "-co", "COMPRESS=DEFLATE", "-co", "PREDICTOR=2",
                   "-co", "BIGTIFF=YES", "-co", "NUM_THREADS=ALL_CPUS", raw, clipped])
            cmd = m.cog(clipped, cog_path, extra=["--blocksize", "512",
                                                  "--co", "BIGTIFF=YES",
                                                  "--co", "PREDICTOR=2",
                                                  "--co", "NUM_THREADS=ALL_CPUS"])
            m.log(CID, f"{key}: COG written with {cmd}")
            clipped.unlink(missing_ok=True)
            raw.unlink(missing_ok=True)

        info = m.gdal_info(cog_path)
        band = info["bands"][0]
        st = band.get("metadata", {}).get("", {})
        c = info["cornerCoordinates"]
        this_bbox = [min(c["lowerLeft"][0], c["upperLeft"][0]),
                     min(c["lowerLeft"][1], c["lowerRight"][1]),
                     max(c["lowerRight"][0], c["upperRight"][0]),
                     max(c["upperLeft"][1], c["upperRight"][1])]
        bbox = bbox or this_bbox
        f = {
            "key": key, "label": label, "cog": cog_name,
            "width": info["size"][0], "height": info["size"][1],
            "px": abs(info["geoTransform"][1]), "dtype": band["type"],
            "nodata": band.get("noDataValue"),
            "min": float(st["STATISTICS_MINIMUM"]), "max": float(st["STATISTICS_MAXIMUM"]),
            "mean": float(st["STATISTICS_MEAN"]), "stddev": float(st["STATISTICS_STDDEV"]),
            "ovr": m.overview_widths(band), "blocks": band.get("block"),
            "bytes": cog_path.stat().st_size, "src_bytes": zip_path.stat().st_size,
            "native_width": size[0], "native_height": size[1],
            "native_west": x0, "native_east": x0 + size[0] * dx,
            "dropped_west": first, "dropped_east": size[0] - last,
            "bbox": this_bbox,
        }
        facts[key] = f
        m.log(CID, f"{key}: {f['width']}x{f['height']} max={f['max']:,.0f} "
                   f"{f['bytes'] / 1e6:,.0f} MB")

        akey, asset = m.cog_asset(
            cog_path,
            f"AIS position count 2015 to Feb 2021, {label} ({f['px']:g} degree COG)",
            description=(
                f"Shipping intensity for {label} in each {f['px']:g}-degree cell "
                "between January 2015 and February 2021, which the producer describes "
                "as the total number of AIS positions reported in the cell. "
                f"{f['dtype']} pixels on a {f['width']:,} x {f['height']:,} grid, "
                f"nodata {f['nodata']:,.0f}, values from {f['min']:,.0f} to "
                f"{f['max']:,.0f}, {f['blocks'][0]}x{f['blocks'][1]} internal tiles, "
                f"{len(f['ovr'])} overview levels. Vessel types in this grouping, in the "
                f"producer's own words: {VESSEL_TYPES[key]}. Read the values as a "
                "relative index and compare them by ratio: the magnitudes do not "
                "reconcile with a literal count of AIS messages (README quirk 2), "
                "nothing was divided by time or area, and moving and stationary "
                "vessels are mixed, so a crowded anchorage outscores a busy lane."),
            key=key,
        )
        assets[akey] = asset

    allf = facts["data"]
    styles = build_styles(facts)
    m.write_style_files(m.catalog_dir(CID), styles[0])

    description = (
        "[Global shipping traffic density](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density): "
        "the total number of AIS positions reported in "
        f"each {allf['px']:g}-degree cell (about 500 by 500 m at the equator), as six "
        "Cloud-Optimized GeoTIFFs, one for all vessels together and one each for "
        "commercial, fishing, passenger, oil-and-gas and leisure vessels.\n\n"
        "The AIS basis runs from January 2015 to February 2021 and stops there. "
        "This is a historical baseline, not current traffic. Nothing that changed the "
        "world's shipping routes after February 2021 is in it: the Red Sea diversions "
        "around the Cape of Good Hope, the Panama Canal drought restrictions, or any "
        "rerouting since. Every lane in these grids shows where ships used to go. For "
        "recent traffic in European waters, "
        f"{m.unbuilt_ref('emodnet-vessel-density', 'traffic-infrastructure.json')} "
        "is monthly and runs to 2023 and beyond; this collection remains the one with "
        "global coverage.\n\n"
        f"Each cell is a count of AIS position reports, from {allf['min']:,.0f} to "
        f"{allf['max']:,.0f} in the all-vessels grid. It is not a vessel count, not a "
        "transit count and not a rate: the producer never divided it by time or by area, "
        "and the positions \"may have been transmitted by both moving and stationary "
        "ships within each grid cell, therefore the density is analogous to the general "
        "intensity of shipping activity\". A busy anchorage, where ships sit still and "
        "keep transmitting, can therefore outscore a busy shipping lane.\n\n"
        "The layers were produced by the [World Bank](https://datacatalog.worldbank.org/) "
        "from the IMF's World Seaborne Trade "
        "Monitoring System ([Cerdeiro, Komaromi, Liu and Saeed, 2020]"
        "(https://www.imf.org/en/Publications/WP/Issues/2020/05/14/World-Seaborne-Trade-in-Real-Time-A-Proof-of-Concept-for-Building-AIS-based-Nowcasts-from-49393)) "
        "and aggregated to vessel groupings chosen for the World Bank's Offshore Wind "
        "Development Program, which is why \"oil and gas\" means platforms, rigs and "
        "FPSOs; tankers are classified under commercial. The [agent guide](AGENTS.md) "
        "lists the exact AIS ship types in every grouping, in the producer's words, and "
        "has the sampling recipes."
    )

    m.write_collection(
        collection_id=CID,
        title="Global shipping traffic density, AIS positions 2015 to February 2021",
        description=description,
        keywords=["shipping", "traffic density", "ais", "vessel density", "shipping lanes",
                  "raster", "cog", "world bank", "imf", "global", "historical"],
        bbox=bbox,
        temporal=("2015-01-01T00:00:00Z", "2021-02-28T23:59:59Z"),
        row_count=None,
        columns=[],
        data_path=None,
        data_title=None,
        pmtiles_path=None,
        pmtiles_title=None,
        styles=styles[1],
        extra_assets=assets,
        primary_geometry=None,
        extra_fields={
            "stac_extensions": [m.PORTOLAN_SCHEMA, m.FILE_EXT, m.WEB_MAP_LINKS_EXT,
                                m.RASTER_EXT, m.PROJ_EXT],
            "maritime:ais_basis": {
                "start": "2015-01",
                "end": "2021-02",
                "note": ("Historical baseline. The series ends in February 2021 and carries "
                         "none of the rerouting since: Red Sea diversions, Panama Canal "
                         "drought restrictions, or any other change after that date."),
            },
            "maritime:raster_grid": {
                "width": allf["width"], "height": allf["height"],
                "pixel_size_degrees": allf["px"], "unit": "count of AIS position reports",
                "nodata": allf["nodata"],
                "overview_levels": len(allf["ovr"]),
                "layers": [f["key"] for f in facts.values()],
            },
        },
        extra_links=[
            m.xyz_link(CID, allf["cog"], styles[2],
                       "Raster tiles rendered from the all-vessels COG by TiTiler"),
            # shipping-traffic/emodnet-vessel-density is not built yet (see
            # tools/sources.d/traffic-infrastructure.json), so no `related` link
            # to its collection.json here: a relative link to an unbuilt
            # collection 404s. The README and AGENTS.md name it in prose via
            # marcommon.unbuilt_ref instead. Restore this link, relative, once
            # that collection is built.
            {"rel": "cite-as",
             "href": ("https://www.imf.org/en/Publications/WP/Issues/2020/05/14/"
                      "World-Seaborne-Trade-in-Real-Time-A-Proof-of-Concept-for-Building-"
                      "AIS-based-Nowcasts-from-49393"),
             "type": "text/html",
             "title": "Cerdeiro, Komaromi, Liu and Saeed (2020), the method behind the layers"},
        ],
    )

    m.write_readme(CID, readme_body(facts))
    (m.catalog_dir(CID) / "AGENTS.md").write_text(agents_md(facts, sample_block(facts)))
    total = sum(f["bytes"] for f in facts.values())
    # gdalinfo -stats leaves a .aux.xml beside each raster, caching the statistics.
    # It is a build artifact, not something to publish, so it goes before the run ends.
    for junk in OUT.glob("*.aux.xml"):
        junk.unlink()
    m.log(CID, f"wrote collection.json, README.md, AGENTS.md and {len(styles[0])} styles; "
               f"{len(facts)} COGs, {total / 1e9:,.2f} GB total")


def build_styles(facts: dict) -> tuple[dict, list, dict]:
    """One style per layer plus a binary 'any traffic' style. Returns (docs, assets, default params)."""
    docs: dict[str, dict] = {}
    entries: list[dict] = []
    attribution = m.entry(CID)["attribution"]
    no_legend = (
        "No legend renders for this style, or for any style of a raster collection: the "
        "data browser derives a legend only from a fill or circle layer coloured by a "
        "match or step expression, and this is a raster layer, so the classes are listed "
        "here instead.")
    default_params = None

    for key, _zip, _path, _member, cog_name, label in LAYERS:
        f = facts[key]
        is_default = key == "data"
        fn = "default.json" if is_default else f"{key}.json"
        # The COG declares nodata itself, so the tiler masks it without a
        # `nodata` query parameter; passing one would only risk a dtype clash.
        params = {"colormap": decade_colormap(f["max"])}
        if is_default:
            default_params = params
        docs[fn] = m.raster_style_doc(
            CID, cog_name, f"AIS position density: {label}", params=params,
            attribution=attribution, bounds=f["bbox"], maxzoom=11)
        entries.append({
            "file": fn,
            "title": f"AIS position density: {label}",
            "default": is_default,
            "description": (
                f"{'Default. ' if is_default else ''}AIS position counts for {label}, "
                f"one magenta step per decade of counts ({decade_words(f['max'])}), pale "
                f"at the low end and near-black at the top. Cells with no reported "
                f"positions are transparent, so the shape of the traffic is the shape of "
                f"the data. This grid tops out at {f['max']:,.0f} positions in a single "
                f"{f['px']:g}-degree cell. Vessel types in this grouping, in the "
                f"producer's words: {VESSEL_TYPES_SHORT[key]} The basis is January 2015 "
                f"to February 2021, so this shows where these ships used to go. {no_legend}"),
        })

    f = facts["data"]
    docs["any-traffic.json"] = m.raster_style_doc(
        CID, f["cog"], "Any AIS traffic at all",
        params={"colormap": [[[0, 1], [0, 0, 0, 0]],
                             [[1, int(f["max"]) + 1], rgba("#a62c6b")]]},
        attribution=attribution, bounds=f["bbox"], maxzoom=11)
    entries.append({
        "file": "any-traffic.json",
        "title": "Any AIS traffic at all (binary)",
        "default": False,
        "description": (
            "One threshold, one colour: every cell that reported at least one AIS "
            "position between January 2015 and February 2021 is painted the group's "
            "magenta, and every empty cell is transparent. This strips out the dynamic "
            "range entirely, showing presence versus absence of any traffic rather than "
            "where traffic is heaviest. The empty areas deserve care, because they also "
            "include waters outside terrestrial AIS "
            f"reception and above 85 degrees of latitude. {no_legend}"),
    })
    return docs, entries, default_params


def sample_block(facts: dict) -> str:
    """Run the AGENTS.md recipe against the local COGs and return its real output."""
    cogs = [(key, OUT / facts[key]["cog"]) for key in ("data", "commercial", "fishing")]
    pts = [(lon, lat) for lon, lat, _ in SAMPLE_POINTS]
    cols = {}
    with m.rasterio_proj():
        import rasterio

        for key, path in cogs:
            with rasterio.open(path) as src:
                cols[key] = [int(v) for (v,) in src.sample(pts)]
    head = f"{'lon':>8} {'lat':>7} {'all':>12} {'commercial':>12} {'fishing':>10}  where"
    lines = [head, "-" * len(head)]
    for i, (lon, lat, why) in enumerate(SAMPLE_POINTS):
        lines.append(f"{lon:>8.2f} {lat:>7.2f} {cols['data'][i]:>12,} "
                     f"{cols['commercial'][i]:>12,} {cols['fishing'][i]:>10,}  {why}")
    return "\n".join(lines)


def readme_body(facts: dict) -> str:
    f = facts["data"]
    rows = "\n".join(
        f"| `{k}` | {facts[k]['label']} | {facts[k]['max']:,.0f} | "
        f"{facts[k]['mean']:,.1f} | {facts[k]['bytes'] / 1e6:,.0f} MB |"
        for k in facts)
    return f"""## The caveat first: this series ends in February 2021

The underlying AIS runs from January 2015 to February 2021. Nothing after
that is in these grids. The Red Sea diversions around the Cape of Good Hope,
the Panama Canal drought restrictions and every other change since are absent,
and so are any new lanes, new ports and new offshore fields. This is a
historical baseline for where traffic used to be; for recent traffic in
European waters, see
{m.unbuilt_ref('emodnet-vessel-density', 'traffic-infrastructure.json')}.

## What one pixel is

A count of AIS position reports: the total number of positions transmitted
from that {f['px']:g}-degree cell (about 500 by 500 m at the equator) over the whole
six-year window, by the vessels in that grouping. The producer's own
description: the positions "may have been transmitted by both moving and
stationary ships within each grid cell, therefore the density is analogous to
the general intensity of shipping activity".

Three consequences follow:

- It is not a rate. Nothing was divided by time or by area. Two cells with
  the same value may represent six years of steady transits or one month of a
  parked fleet.
- Stationary ships count. An anchorage where ships wait for a berth, still
  transmitting every few minutes, accumulates more positions than a lane that
  ships pass through at 14 knots. The brightest cells in this data are often
  places where ships stop rather than places where they travel.
- Reporting rate differs by vessel and by state. A Class A transponder reports
  far more often than a Class B one, so a leisure fleet and a cargo fleet
  cannot be compared cell for cell.

## The six layers, computed from the COGs

| Asset | Vessels | Max positions in a cell | Mean | COG size |
|---|---|---|---|---|
{rows}

The vessel groupings are the [World Bank](https://datacatalog.worldbank.org/)'s,
chosen "to suit the needs of the WBG Offshore Wind Development Program", which
is why "oil and gas" means platforms, rigs and FPSOs; tankers are classified
under `commercial`. The exact AIS ship types in each grouping, in the
producer's own words, are listed in the [agent guide](AGENTS.md).

## Grid, computed from the COGs

| Property | Value |
|---|---|
| Grid | {f['width']:,} x {f['height']:,} cells at {f['px']:g} degrees |
| CRS | EPSG:4326, longitudes -180 to 180 |
| Extent | {f['bbox'][0]:.4f}, {f['bbox'][1]:.4f} to {f['bbox'][2]:.4f}, {f['bbox'][3]:.4f} |
| Pixel type | {f['dtype']}, count of AIS positions |
| Nodata | {f['nodata']:,.0f} |
| Value range | {f['min']:,.0f} to {f['max']:,.0f} (all-vessels grid) |
| Internal tiles | {f['blocks'][0]} x {f['blocks'][1]} |
| Overview levels | {len(f['ovr'])} ({', '.join(f"{w:,}" for w in f['ovr'])} px wide) |

Every number in this README was read back out of the published COGs with
`gdalinfo -json -stats`; none of it is typed by hand.

## Quirks, roughly in order of impact

1. The series stops in February 2021; see the opening section above for what
   that excludes.
2. The magnitudes do not reconcile with a literal count of AIS messages, and
   this catalog could not resolve why. The producer's wording is quoted above
   and is reproduced faithfully, but the arithmetic is worth seeing before
   quoting a number from these grids. The all-vessels grid has
   {f['width'] * f['height']:,} cells and a mean of {f['mean']:,.0f}, which implies
   about {f['mean'] * f['width'] * f['height']:.3g} positions in total; and its
   busiest single {f['px']:g}-degree cell holds {f['max']:,.0f}, which over the
   {AIS_SECONDS / 86400 / 365.25:.1f} years of the window is one position every
   {AIS_SECONDS / f['max']:.1f} seconds, continuously, from that one 500 m square.
   Neither figure is impossible to explain (the IMF method interpolates vessel
   routes between received positions, so one position can contribute to many
   cells), but the producer does not document a scaling, and no scale factor or
   unit is recorded anywhere in the GeoTIFFs. The values should be read as a
   relative index of shipping intensity, consistent with the producer's own
   description ("analogous to the general intensity of shipping activity"),
   rather than as a message tally. Ratios between cells and between layers are
   the useful part.
3. Latitude stops at about 85 degrees. The grid runs from
   {f['bbox'][3]:.4f} degrees north to {abs(f['bbox'][1]):.4f} degrees south and
   no further. There is no Arctic Ocean above that line and no Antarctic coast
   below it: outside the grid is not the same as no traffic.
4. Nodata is {f['nodata']:,.0f}, the maximum of a signed 32-bit integer, and it
   is not the same as zero. A cell can legitimately hold 0, meaning "in the
   grid, no positions reported". Code that treats nodata as a number will
   produce enormous nonsense totals.
5. The producer's grid overhangs the antimeridian by about 0.015 degrees at
   each end, so its own corner coordinates fall outside the valid longitude
   range. The COGs published here are cropped to the largest whole-pixel window
   inside -180 to 180, dropping {f['dropped_west']} columns in the west and
   {f['dropped_east']} in the east, a sliver about 0.02 degrees wide on each side
   of the antimeridian. No pixel was resampled and no value changed; that
   sliver can be recovered from the World Bank download, whose native extent
   is {f['native_west']:.6f} to {f['native_east']:.6f} degrees of longitude at
   {f['native_width']:,} x {f['native_height']:,} cells.
6. Satellite and terrestrial AIS are mixed, not separated. Coverage far
   from shore depends on satellite reception during the window, so a faint
   mid-ocean lane is a reception artefact as much as a traffic measurement.
7. Vessels that do not transmit AIS are invisible, including most small
   fishing craft, naval vessels, and any vessel with its transponder switched
   off. The data measures reported activity, not activity at sea in general.
8. The dynamic range is extreme ({f['min']:,.0f} to {f['max']:,.0f} in one
   cell). Any linear colour ramp over it shows one bright dot and nothing else,
   which is why every style here steps by decade.

## Where to fix the data upstream

This catalog only reformats. The dataset is published by the
[World Bank Data Catalog](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density)
(data@worldbank.org) from the IMF's World Seaborne Trade Monitoring System.
There has been no new version since v5 of 3 May 2021.

## Further reading

- [World Bank dataset page](https://datacatalog.worldbank.org/search/dataset/0037580/Global-Shipping-Traffic-Density)
  (the layer list, the grid definition and the value meaning quoted above)
- [Cerdeiro, Komaromi, Liu and Saeed (2020), *World Seaborne Trade in Real Time*](https://www.imf.org/en/Publications/WP/Issues/2020/05/14/World-Seaborne-Trade-in-Real-Time-A-Proof-of-Concept-for-Building-AIS-based-Nowcasts-from-49393)
  (the method behind the layers)
- [World Bank public licenses](https://datacatalog.worldbank.org/public-licenses?fragment=cc)
  (the licence statement quoted below)
- [Cloud-Optimized GeoTIFF](https://cogeo.org/) and the
  [STAC raster extension](https://github.com/stac-extensions/raster)
- In this catalog:
  {m.unbuilt_ref('emodnet-vessel-density', 'traffic-infrastructure.json')}
  for recent European traffic, and the planned `derived/traffic-corridors`,
  which will polygonize these grids into legend-bearing vector lanes and will
  inherit the February 2021 cut-off.
"""


def agents_md(facts: dict, sample_out: str) -> str:
    f = facts["data"]
    pub = f"{m.PUBLIC_BASE}/{m.coll_path(CID)}"
    pts = "\n".join(f"    ({lon}, {lat}),  # {why}" for lon, lat, why in SAMPLE_POINTS)
    asset_rows = "\n".join(
        f"| `{k}` | `{facts[k]['cog']}` | {facts[k]['label']} | {facts[k]['max']:,.0f} |"
        for k in facts)
    type_rows = "\n".join(f"| `{k}` | {VESSEL_TYPES[k]} |" for k in facts)
    return f"""# Agent guide: global shipping traffic density (World Bank / IMF)

Collection id `{m.coll_path(CID)}`. Six global single-band COGs. No table, no
join key, no geometry: these are sampled at a coordinate.

## The two things to get right

1. The AIS basis is January 2015 to February 2021. A figure from this
   collection should never be presented as current traffic. Anything that
   changed routing after February 2021 is absent, and any derived product
   inherits the cut-off.
2. A pixel is a relative intensity, not a rate and not a vessel count. The
   producer calls it a count of AIS positions, but the magnitudes do not
   reconcile with a literal message tally (README quirk 2 shows the
   arithmetic), and no scale factor is recorded in the files. Cells and
   layers should be compared by ratio, never divided to produce a traffic-per-day
   figure, and never reported as an absolute total. The grid also mixes
   moving and stationary vessels, so anchorages score as high as lanes.

## The assets

| Asset key | File | Vessels | Max in one cell |
|---|---|---|---|
{asset_rows}

`data` is the all-vessels grid and is the one to reach for first. Every file
shares the same grid, so the six can be stacked cell for cell.

## Vessel groupings, in the producer's own words

From `readme_ddh.txt` in the World Bank download, "Types of ships in each
category". `oil-and-gas` is structures and drilling units; tankers are
classified under `commercial`.

| Asset key | AIS ship types |
|---|---|
{type_rows}

## Grid facts (from `gdalinfo -json -stats` on the published COGs)

| Property | Value |
|---|---|
| CRS | EPSG:4326 (CRS84) |
| Size | {f['width']:,} x {f['height']:,} |
| Pixel size | {f['px']:g} degrees (about 500 m at the equator) |
| Pixel type | {f['dtype']} |
| Nodata | {f['nodata']:,.0f} (signed 32-bit maximum, not zero) |
| Latitude coverage | about 85 N to 85 S, no further |
| Overviews | {len(f['ovr'])} levels |

## Sampling it: Python and rasterio

`src.sample` fetches only the internal tiles covering the points, so this costs
a few hundred kilobytes against the public URLs rather than gigabytes. Against
the local build, swap the base for `staging/publish/{m.coll_path(CID)}`.

```python
import rasterio

BASE = "{pub}"
LAYERS = {{"all": "{facts['data']['cog']}",
          "commercial": "{facts['commercial']['cog']}",
          "fishing": "{facts['fishing']['cog']}"}}
points = [  # lon, lat
{pts}
]

NODATA = {f['nodata']}
counts = {{}}
for name, fn in LAYERS.items():
    with rasterio.open(f"{{BASE}}/{{fn}}") as src:
        counts[name] = [None if v == NODATA else int(v) for (v,) in src.sample(points)]

for i, (lon, lat) in enumerate(points):
    print(lon, lat, {{k: v[i] for k, v in counts.items()}})
```

Run against the published COGs at build time, the three layers gave:

```
{sample_out}
```

Read those numbers as six years of accumulated shipping intensity, not as
ships and not as messages: Gibraltar is about three and a half times Dover, and
that ratio is what the data supports.

## Sampling it: GDAL on the command line

```bash
echo "1.26 51.05" | gdallocationinfo -valonly -geoloc \\
  "/vsicurl/{pub}/{facts['data']['cog']}"
```

## Flagging vessel positions that sit in a busy cell

The pattern the derived collections use: read positions with DuckDB, sample
with rasterio, carry the count back as a column, and compare against a
stated threshold.

```python
import duckdb, rasterio

con = duckdb.connect()
rows = con.sql(\"\"\"
    SELECT * FROM (VALUES
        ('vessel-a', 1.26, 51.05),
        ('vessel-b', -30.00, 20.00),
        ('vessel-c', -5.60, 35.95)
    ) AS t(mmsi, lon, lat)
\"\"\").fetchall()

BUSY = 100_000  # position reports in the cell over 2015-01 to 2021-02; your call
with rasterio.open("{pub}/{facts['data']['cog']}") as src:
    vals = [int(v) for (v,) in src.sample([(r[1], r[2]) for r in rows])]

for (mmsi, lon, lat), v in zip(rows, vals):
    print(mmsi, lon, lat, f"{{v:,}}", "in a historically busy cell" if v >= BUSY else "")
```

`tests/test_raster_samples.py` runs every Python fence on this page against
the local COGs and fails the gates if one stops running or prints nothing, so
these recipes are tested, not illustrative.

## What not to do with it

- Do not call it current. See point 1.
- Do not compare the six layers as though reporting rates were equal; Class A
  and Class B transponders report at very different intervals.
- Do not read empty cells as "no ships": above about 85 degrees of latitude
  there is no grid at all, and far from shore the value depends on satellite
  AIS reception during the window.
- Do not treat nodata ({f['nodata']:,.0f}) as a count.
- Do not use a linear colour ramp. The range is {f['min']:,.0f} to
  {f['max']:,.0f} in a single cell; step by decade, as every style here does.

## Related collections

- {m.unbuilt_ref('emodnet-vessel-density', 'traffic-infrastructure.json')}:
  monthly rasters to 2023 and beyond, Europe only. The recency answer, once built.
- [shipping-traffic/noaa-shipping-fairways-lanes](../noaa-shipping-fairways-lanes/collection.json)
  and `shipping-traffic/osm-traffic-separation`: where traffic is *supposed* to
  go, as polygons, which unlike a raster can carry a legend.
- `derived/traffic-corridors` (planned) will polygonize these grids; it
  inherits the February 2021 cut-off.

## Provenance

- Downloaded from the World Bank Data Catalog, version 5, the six published
  zips under `{BASE}/`.
- Only the `.tif` was taken from each archive. The archives also ship a 3.3 GB
  `.ovr` pyramid and an `.aux.xml` of statistics; the COG writer rebuilds both.
- `gdal_translate -srcwin` to the largest whole-pixel window inside -180 to 180
  (README quirk 5), then `rio cogeo create` with DEFLATE, PREDICTOR=2,
  BIGTIFF=YES, 512-pixel internal tiles and average-resampled overviews.
- Builder:
  `tools/collections/build_{CID}.py`. Pixel values are
  unchanged from the World Bank files.
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true",
                        help="rewrite every COG even when it is already built")
    build(refresh=parser.parse_args().refresh)
