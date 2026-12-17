# Agent guide: EMODnet subsea power cables (actual routes)

1,149 MultiLineString rows, one per cable feature, from three national providers in one table.
GeoParquet 2.0, WKB geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
CC BY 4.0, so attribute "EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, FR Shom, NO NVE), CC BY 4.0".

- Lines: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet`
- Route endpoints, 2,298 points, two per cable: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables-endpoints.parquet`

## Keys

| Column | Use |
|---|---|
| `cable_id` | Unique in this release, and the join key between the line table and the endpoint table. The WFS feature id, which the providers renumber on rebuild. |
| `source_feature_id` | The provider's own id, on every row: a BSH UUID, a Shom INSPIRE identifier, or an NVE SOSI local identifier. |
| `provider` | The unit of coverage and of attribute quality. Only NVE publishes voltage, owner and grid level. |
| `provider_country_iso3` | The publishing agency's country, not the country of the water. |

## Quirks a query will hit

- `voltage_kv`, `owner`, `grid_level` and `commissioned_year` come from NVE only.
- `voltage_kv` = 0 on 14 rows and means "not stated". Filter `voltage_kv > 0`.
- `status_class` is "not stated" on 1,059 rows, because NVE
  publishes no status. Do not read that as "in use".
- `name` is null on 232 rows, and Shom publishes no name at all.
- `length_km` is derived from the published polyline. 149 routes have two vertices, so
  their length is a straight-line distance.
- The bbox is wide, because the Shom extract reaches the French overseas territories. Filter on
  `provider` or a bbox for European waters only.
- Dutch cables are absent by the producer's decision.

## `status_class` mapping

Derived by this catalog from `status_raw`. A value not in this table, such as Shom's `4`, becomes
`coded, not documented`. A null or blank becomes `not stated`.

| `status_raw` | `status_class` |
|---|---|
| `ABANDONED` | not in use |
| `ACTIVE` | in use |
| `Approved` | approved |
| `OutOfUse` | not in use |
| `PRECOMMISSION` | not yet commissioned |
| `Planned` | planned |
| `UnderConstruction` | under construction |
| `Unknown` | unknown |
| `inUse` | in use |

## `grid_level_desc` mapping

A translation of NVE's Norwegian terms by this catalog, not a decode of a published code list.
`Reginalnett` is NVE's own spelling.

| `grid_level` | `grid_level_desc` |
|---|---|
| `Distribusjonsnett` | distribution grid |
| `Reginalnett` | regional grid |
| `Sentralnett` | transmission grid |

## Recipes (tested against this release)

Nearest power cable to a vessel position. A point is never inside a line, so ask for a
distance. `ST_Distance_Sphere` takes two points, so project both geometries to ETRS89-LAEA
(EPSG:3035), where `ST_Distance` returns metres. That projection is correct for European waters,
which is where nearly all of this dataset lives:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(5.70, 59.89) AS g)         -- Hardangerfjord approaches
SELECT c.cable_id, c.name, c.provider, c.voltage_kv, round(c.length_km, 1) AS length_km,
       round(ST_Distance(ST_Transform(c.geometry, 'OGC:CRS84', 'EPSG:3035', always_xy := true),
                         ST_Transform(pos.g, 'OGC:CRS84', 'EPSG:3035', always_xy := true))) AS metres
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet') c, pos
WHERE ST_DWithin(c.geometry, pos.g, 0.5)                -- degrees: a cheap pre-filter
ORDER BY metres
LIMIT 5;
```

The same question without a projection, anywhere on Earth. It measures to the nearest vertex of
the route rather than to the nearest point on it, so it reads a little long:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(5.70, 59.89) AS g),
     v AS (SELECT cable_id, name, provider,
                  unnest(ST_Dump(ST_Points(geometry))) AS pt
           FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet')
           WHERE ST_DWithin(geometry, (SELECT g FROM pos), 0.5))
SELECT cable_id, name, provider,
       round(min(ST_Distance_Sphere(ST_FlipCoordinates(pt.geom),
                                     ST_FlipCoordinates((SELECT g FROM pos))))) AS metres_to_nearest_vertex
FROM v GROUP BY 1, 2, 3 ORDER BY metres_to_nearest_vertex LIMIT 5;
```

How many power cables lie within 5 km of each of several vessel positions:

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
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet') c
  ON ST_DWithin(ST_Transform(c.geometry, 'OGC:CRS84', 'EPSG:3035', always_xy := true),
                ST_Transform(ST_Point(v.lon, v.lat), 'OGC:CRS84', 'EPSG:3035', always_xy := true), 5000)
GROUP BY 1 ORDER BY 1;
```

Cable kilometres by grid level, for the Norwegian rows:

```sql
SELECT grid_level_desc, count(*) AS cables, round(sum(length_km), 1) AS km,
       round(median(voltage_kv), 1) AS median_kv
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet')
WHERE grid_level_desc IS NOT NULL
GROUP BY 1 ORDER BY km DESC;
```

Join the endpoint table back to the lines:

```sql
SELECT e.endpoint_role, count(*) AS points, round(avg(c.length_km), 1) AS mean_cable_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables-endpoints.parquet') e
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet') c USING (cable_id)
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
tylertoo tiles emodnet-power-cables.parquet emodnet-power-cables.pmtiles --layer-name emodnet-power-cables --max-zoom 12 --name "EMODnet subsea power cables (actual routes)" --description "Subsea power cable routes in European waters from EMODnet Human Activities (Cogea Srl, with BSH, Shom and NVE)" --attribution "EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, FR Shom, NO NVE), CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --line-visibility 0 --include-property cable_id --include-property provider --include-property provider_country_iso3 --include-property name --include-property owner --include-property voltage_kv --include-property grid_level --include-property grid_level_desc --include-property status_raw --include-property status_class --include-property commissioned_year --include-property length_km --include-property n_vertices
```

```
tylertoo tiles emodnet-power-cables-endpoints.parquet emodnet-power-cables-endpoints.pmtiles --layer-name emodnet-power-cables-endpoints --max-zoom 12 --name "EMODnet subsea power cables, route endpoints" --description "First and last vertex of every published power cable route, the companion point layer the cable styles take their legend from" --attribution "EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, FR Shom, NO NVE), CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --drop-rate 0 --point-thinning 0.1 --include-property cable_id --include-property source_layer --include-property provider --include-property provider_country_iso3 --include-property name --include-property status_class --include-property voltage_kv --include-property grid_level_desc --include-property length_km --include-property endpoint_role
```

The endpoint layer is tiled with `--drop-rate 0 --point-thinning 0.1`, which keeps the coarse zooms
dense: its z0 tile holds 1,010 of the 2,298 points.
A cable shorter than a z0 pixel, about 156 km on the ground, cannot be drawn at that zoom at all,
which is why the point layer carries the world view.
