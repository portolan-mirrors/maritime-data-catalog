# Agent guide: port approaches (derived)

29,793 rows, one per partitioned zone polygon, built here from `ports/osm-harbours`,
`ports/marinecadastre-anchorage-areas` and `shipping-traffic/noaa-shipping-fairways-lanes`.
GeoParquet 2.0, polygon geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
`license_class` `share-alike` (share-alike: OSM is ODbL), computed from the inputs;
attribute "Derived by the Portolan maritime-data-catalog from the NGA World Port Index, NOAA MarineCadastre, NOAA fairways and OpenStreetMap (ODbL); see the inputs table in the collection README.".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/port-approaches.parquet`
Subdivided companion (join-friendly parts, ~256 vertices each, 34,205 rows): `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/port-approaches-subdivided.parquet`

**DEGRADED BUILD, read this first**: the World Port Index input, `ports/nga-world-port-index` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/ports-anchorages.json)), is unavailable
(msi.nga.mil HTTP 503 site-wide). `zone_kind` only ever holds `port_area`, `anchorage` or
`fairway` in this build; `inner_approach` and `approach` are reserved values that occur in zero
rows. `wpi_port_number`, `harbor_size` and `radius_km` are null on every row. A future rebuild
appends WPI-ring rows rather than replacing any row here, so `approach_id` values already
published are stable across that rebuild.

## Keys

| Column | Use |
|---|---|
| `approach_id` | Unique across the table. `osm:<harbour_id>` is stable (OSM element ids persist); `marinecadastre:<n>` and `noaa:<n>` are build-order surrogates, stable only as far as a rebuild preserves input ordering. A `#<part>` suffix appears when the priority-difference split one source polygon into more than one output row. |
| `zone_kind` | `port_area`, `anchorage`, `fairway` present; `inner_approach`, `approach` reserved (zero rows). The one-`ST_Intersects` answer to "at berth, at anchor, or in a fairway". |
| `priority` | `1` port_area > `2` anchorage > `3` fairway. The order the priority-difference applied; matches `zone_kind` one-to-one. |
| `geometry_origin` | `osm`, `marinecadastre`, `noaa` present; `wpi_buffer` reserved. Which input a row came from; `osm` is worldwide, the other two are US-only. |
| `port_name` | The row's own source name (OSM `name`/`seamark:name`, the CFR 110 anchorage name, or the NOAA ENC object name). Not an authoritative port name: that join needs WPI, which this build does not have. |
| `country_iso3` | `USA` on every `marinecadastre`/`noaa` row, null on every `osm` row (OSM publishes no reliable country code on most harbour polygons). |
| `area_km2` | Derived, measured in EPSG:6933 after the priority-difference, so it reflects the partitioned (not the original) extent. |
| `wpi_port_number`, `harbor_size`, `radius_km` | Reserved, null on every row. Will be populated when the World Port Index input is added. |

## Quirks a query will hit

- **No `inner_approach` / `approach` rows** (see "DEGRADED BUILD" above). Do not filter
  `zone_kind IN (...)` expecting those two values to ever match in this build.
- **`port_area` can overlap itself.** The priority-difference only guarantees a partition
  *across* `zone_kind`, never within `port_area` (a marina inside a harbour-basin inside a port
  area, from OSM, is still three overlapping `port_area` rows). `ST_Intersects` against
  `zone_kind='port_area'` can return more than one row.
- **US-only coverage for `anchorage` rows sourced from MarineCadastre, and for every `fairway`
  row.** Outside US waters those two `geometry_origin` values never occur; only OSM-origin
  `anchorage` rows exist worldwide.
- **OSM point and line harbour records are not here at all** — only `geometry_kind='area'` rows
  of `ports/osm-harbours` were partitioned. Join that collection directly for a point-only
  harbour.

## Recipes (tested against this release)

Is a vessel at berth, at anchor, in a fairway, or at sea (no match at all):

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (367123456, -89.9440, 29.8687),  -- inside the Stolthaven New Orleans terminal (port_area)
         (338123456, -69.8538, 41.4928),  -- inside Vineyard and Nantucket Sounds Anchorage J
         (538001234, -25.0000, 45.0000)   -- mid Atlantic: no match expected
)
SELECT v.mmsi, p.zone_kind, p.port_name, p.geometry_origin, p.area_km2
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/port-approaches.parquet') p
  ON ST_Intersects(p.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi;
```

Port dwell / anchorage occupancy by zone kind over a bounding box, using the subdivided companion
so a large fairway polygon is not read as one giant geometry:

```sql
INSTALL spatial; LOAD spatial;
SELECT zone_kind, count(DISTINCT approach_id) AS zones, round(sum(area_km2), 1) AS total_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/port-approaches-subdivided.parquet')
WHERE ST_Intersects(geometry, ST_MakeEnvelope(-91.5, 28.5, -88.5, 30.5))  -- Mississippi delta
GROUP BY 1 ORDER BY 2 DESC;
```

Named versus unnamed port-area polygons (OSM coverage completeness):

```sql
SELECT geometry_origin, name_status, count(*) AS zones
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/port-approaches/port-approaches.parquet')
WHERE zone_kind = 'port_area'
GROUP BY 1, 2 ORDER BY 1, 2;
```

## Related collections

- [`ports/osm-harbours`](../../ports/osm-harbours/AGENTS.md), [`ports/marinecadastre-anchorage-areas`](../../ports/marinecadastre-anchorage-areas/AGENTS.md) and
  [`shipping-traffic/noaa-shipping-fairways-lanes`](../../shipping-traffic/noaa-shipping-fairways-lanes/AGENTS.md) — the three inputs. Each keeps columns this table drops,
  and the OSM point/line harbour rows this table cannot partition.
- `derived/sensitive-areas` and `derived/distance-fields` do not yet read this collection; a
  future revision of each should, per the design note, once the WPI gap is closed.

## How this file was built

`tools/collections/build_port-approaches.py` reads the three inputs' published GeoParquet from
`staging/publish/`, normalizes them onto one schema in DuckDB, explodes multi-part geometry with
`ST_Dump`, runs the priority-difference (`port_area` > `anchorage` > `fairway`, `ST_Difference`
prefiltered by `ST_Intersects`), dumps again, computes `area_km2` in EPSG:6933, and writes
GeoParquet 2.0 with `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.
The license class is computed by `tools/derived_common.py` from the three inputs actually read
(not the fourth, unavailable one) and checked against the registry entry. Tiles:

```
tylertoo tiles port-approaches.parquet port-approaches.pmtiles --layer-name port-approaches --max-zoom 12 --name "Port approaches (derived)" --description "Berth, anchorage and fairway partition around the world's ports and US waters, built here from OSM harbours, MarineCadastre anchorages and NOAA fairways - DEGRADED BUILD, no World Port Index rings yet" --attribution "Derived by the Portolan maritime-data-catalog from the NGA World Port Index, NOAA MarineCadastre, NOAA fairways and OpenStreetMap (ODbL); see the inputs table in the collection README." --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --collapse --polygon-visibility 0 --include-property approach_id --include-property wpi_port_number --include-property port_name --include-property name_status --include-property country_iso3 --include-property zone_kind --include-property priority --include-property radius_km --include-property geometry_origin --include-property harbor_size --include-property area_km2
```

Largest tile 422,044 bytes, z0 tile 422,044 bytes, zooms
z0-z12. z0 holds 14,096 of the 29,793 rows, z2
32,040, z4 32,775, z12 carries
29,743 distinct `approach_id` values — the coarse zooms are kept dense on
purpose, per BUILDER_BRIEF, so the world view reads as a necklace of port dots rather than an
empty ocean.
