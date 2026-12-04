# Agent guide: global shipping traffic density (World Bank / IMF)

Collection id `shipping-traffic/worldbank-shipping-traffic-density`. Six global single-band COGs. No table, no
join key, no geometry: you sample them at a coordinate.

## The two things to get right

1. **The AIS basis is January 2015 to February 2021.** Never present a figure
   from this collection as current traffic. Anything that changed routing after
   February 2021 is absent, and any derived product inherits the cut-off.
2. **A pixel is a relative intensity, not a rate and not a vessel count.** The
   producer calls it a count of AIS positions, but the magnitudes do not
   reconcile with a literal message tally (README quirk 2 shows the
   arithmetic), and no scale factor is recorded in the files. Compare cells and
   layers by ratio. Do not divide a value by anything and call the result
   traffic per day, and do not report an absolute total. The grid also mixes
   moving and stationary vessels, so anchorages score as high as lanes.

## The assets

| Asset key | File | Vessels | Max in one cell |
|---|---|---|---|
| `data` | `worldbank-ship-density-all.tif` | all vessel types combined | 65,468,393 |
| `commercial` | `worldbank-ship-density-commercial.tif` | commercial ships | 62,652,999 |
| `fishing` | `worldbank-ship-density-fishing.tif` | fishing vessels | 1,009,771 |
| `passenger` | `worldbank-ship-density-passenger.tif` | passenger ships | 112,280 |
| `oil-and-gas` | `worldbank-ship-density-oil-and-gas.tif` | oil and gas structures and units | 1,359,913 |
| `leisure` | `worldbank-ship-density-leisure.tif` | leisure vessels | 2,996,838 |

`data` is the all-vessels grid and is the one to reach for first. Every file
shares the same grid, so the six can be stacked cell for cell.

## Vessel groupings, in the producer's own words

From `readme_ddh.txt` in the World Bank download, "Types of ships in each
category". Note that `oil-and-gas` is **structures and drilling units**, not
tankers: tankers are in `commercial`.

| Asset key | AIS ship types |
|---|---|
| `data` | all ship types combined |
| `commercial` | BULK CARRIER, GENERAL CARGO, TUG, OFFSHORE SUPPLY SHIP, CONTAINER SHIP, OIL/CHEMICAL TANKER, OIL PRODUCTS TANKER, CRUDE OIL TANKER, LPG TANKER, VEHICLES CARRIER, RESEARCH/SURVEY VESSEL, REEFER, CHEMICAL TANKER, RO-RO CARGO, CREW BOAT, LNG TANKER, SUPPLY VESSEL, INLAND TANKER, LANDING CRAFT, HOPPER DREDGER, BUNKERING TANKER, PATROL VESSEL, MULTI PURPOSE OFFSHORE VESSEL, CEMENT CARRIER, PUSHER TUG, FIRE FIGHTING VESSEL, UTILITY VESSEL, SPECIAL VESSEL, ANCHOR HANDLING VESSEL, TANKER, CARGO/CONTAINERSHIP, TOWING VESSEL, ORE CARRIER, FISH CARRIER, ASPHALT/BITUMEN TANKER, DECK CARGO SHIP, PASSENGER/CARGO SHIP, LIVESTOCK CARRIER, SHUTTLE TANKER, RO-RO/CONTAINER CARRIER, WATER TANKER, ORE/OIL CARRIER, LIMESTONE CARRIER |
| `fishing` | FISHING VESSEL, TRAWLER |
| `passenger` | PASSENGER SHIP, RO-RO/PASSENGER SHIP |
| `oil-and-gas` | PLATFORM, FLOATING STORAGE/PRODUCTION, DRILLING JACK UP, DRILLING RIG, WELL STIMULATION VESSEL |
| `leisure` | YACHT, SAILING VESSEL |

## Grid facts (from `gdalinfo -json -stats` on the published COGs)

| Property | Value |
|---|---|
| CRS | EPSG:4326 (CRS84) |
| Size | 71,999 x 33,998 |
| Pixel size | 0.005 degrees (about 500 m at the equator) |
| Pixel type | Int32 |
| Nodata | 2,147,483,647 (signed 32-bit maximum; **not** zero) |
| Latitude coverage | about 85 N to 85 S, no further |
| Overviews | 7 levels |

## Sampling it: Python and rasterio

`src.sample` fetches only the internal tiles covering the points, so this costs
a few hundred kilobytes against the public URLs rather than gigabytes. Against
the local build, swap the base for `staging/publish/shipping-traffic/worldbank-shipping-traffic-density`.

```python
import rasterio

BASE = "https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density"
LAYERS = {"all": "worldbank-ship-density-all.tif",
          "commercial": "worldbank-ship-density-commercial.tif",
          "fishing": "worldbank-ship-density-fishing.tif"}
points = [  # lon, lat
    (1.26, 51.05),  # Dover Strait, the busiest lane in the world
    (-5.6, 35.95),  # Strait of Gibraltar
    (55.3, 26.0),  # Strait of Hormuz
    (103.8, 1.22),  # Singapore Strait
    (-30.0, 20.0),  # mid-Atlantic, away from any lane
    (2.35, 48.86),  # Paris: inland, so no positions
]

NODATA = 2147483647.0
counts = {}
for name, fn in LAYERS.items():
    with rasterio.open(f"{BASE}/{fn}") as src:
        counts[name] = [None if v == NODATA else int(v) for (v,) in src.sample(points)]

for i, (lon, lat) in enumerate(points):
    print(lon, lat, {k: v[i] for k, v in counts.items()})
```

Run against the published COGs at build time, the three layers gave:

```
     lon     lat          all   commercial    fishing  where
------------------------------------------------------------
    1.26   51.05    9,792,861    9,792,860          1  Dover Strait, the busiest lane in the world
   -5.60   35.95   34,880,695   33,676,812          0  Strait of Gibraltar
   55.30   26.00   19,134,298   19,134,298          0  Strait of Hormuz
  103.80    1.22   13,204,644   12,776,814          3  Singapore Strait
  -30.00   20.00            0            0          0  mid-Atlantic, away from any lane
    2.35   48.86            0            0          0  Paris: inland, so no positions
```

Read those numbers as six years of accumulated shipping intensity, not as
ships and not as messages: Gibraltar is about three and a half times Dover, and
that ratio is what the data supports.

## Sampling it: GDAL on the command line

```bash
echo "1.26 51.05" | gdallocationinfo -valonly -geoloc \
  "/vsicurl/https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-all.tif"
```

## Flagging vessel positions that sit in a busy cell

The pattern the derived collections use: read positions with DuckDB, sample
with rasterio, carry the count back as a column, and compare against a
threshold you choose and state.

```python
import duckdb, rasterio

con = duckdb.connect()
rows = con.sql("""
    SELECT * FROM (VALUES
        ('vessel-a', 1.26, 51.05),
        ('vessel-b', -30.00, 20.00),
        ('vessel-c', -5.60, 35.95)
    ) AS t(mmsi, lon, lat)
""").fetchall()

BUSY = 100_000  # position reports in the cell over 2015-01 to 2021-02; your call
with rasterio.open("https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-all.tif") as src:
    vals = [int(v) for (v,) in src.sample([(r[1], r[2]) for r in rows])]

for (mmsi, lon, lat), v in zip(rows, vals):
    print(mmsi, lon, lat, f"{v:,}", "in a historically busy cell" if v >= BUSY else "")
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
- Do not treat nodata (2,147,483,647) as a count.
- Do not use a linear colour ramp. The range is 0 to
  65,468,393 in a single cell; step by decade, as every style here does.

## Related collections

- `shipping-traffic/emodnet-vessel-density` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/traffic-infrastructure.json)):
  monthly rasters to 2023 and beyond, Europe only. The recency answer, once built.
- [shipping-traffic/noaa-shipping-fairways-lanes](../noaa-shipping-fairways-lanes/collection.json)
  and `shipping-traffic/osm-traffic-separation`: where traffic is *supposed* to
  go, as polygons, which unlike a raster can carry a legend.
- `derived/traffic-corridors` (planned) will polygonize these grids; it
  inherits the February 2021 cut-off.

## Provenance

- Downloaded from the World Bank Data Catalog, version 5, the six published
  zips under `https://datacatalogfiles.worldbank.org/ddh-published/0037580/5/`.
- Only the `.tif` was taken from each archive. The archives also ship a 3.3 GB
  `.ovr` pyramid and an `.aux.xml` of statistics; the COG writer rebuilds both.
- `gdal_translate -srcwin` to the largest whole-pixel window inside -180 to 180
  (README quirk 5), then `rio cogeo create` with DEFLATE, PREDICTOR=2,
  BIGTIFF=YES, 512-pixel internal tiles and average-resampled overviews.
- Builder:
  `tools/collections/build_worldbank-shipping-traffic-density.py`. Pixel values are
  unchanged from the World Bank files.
