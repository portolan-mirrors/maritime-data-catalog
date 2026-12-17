# Agent guide: EMODnet telecommunication cables (actual routes)

756 MultiLineString rows, one per cable feature, from six national providers in one table.
GeoParquet 2.0, WKB geometry in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd.
CC BY 4.0, so attribute "EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, ES CICA, FR Shom, FR SIGCables / Orange, MT IOI-MOC, UK OGA), CC BY 4.0".

- Lines: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet`
- Route endpoints, 1,512 points, two per cable: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables-endpoints.parquet`

## Keys

| Column | Use |
|---|---|
| `cable_id` | Unique in this release, and the join key between the line table and the endpoint table. The WFS feature id, which the providers renumber on rebuild. |
| `source_feature_id` | The provider's own id, where it publishes one (721 rows). Shom's is an INSPIRE identifier. |
| `provider` | The unit of coverage and of attribute quality. Comparisons across providers should group by it first. |
| `provider_country_iso3` | The publishing agency's country, not the country of the water. |

## Quirks a query will hit

- `name` is null on 606 rows, and Shom publishes no name at all. CICA's
  `name` is a Spanish category string, not a cable name.
- `status_raw` mixes words and bare integer codes. Use `status_class`, and treat
  "coded, not documented" as unknown.
- `length_km` is derived from the published polyline. 95 routes have two vertices, so
  their length is a straight-line distance.
- The bbox is global, because the French extracts reach the overseas territories. Filter on
  `provider` or a bbox for European waters only.
- Dutch cables are absent by the producer's decision.
- One physical cable can be several rows. Never count rows as cables.

## `status_class` mapping

Derived by this catalog from `status_raw`. A value not in this table, such as Shom's `4` or
SIGCables' `1`, becomes `coded, not documented`. A null or blank becomes `not stated`.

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

## Recipes (tested against this release)

Nearest cable to a vessel position. This is the main join for a cable collection: a point is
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
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet') c, pos
WHERE ST_DWithin(c.geometry, pos.g, 0.5)                -- degrees: a cheap pre-filter
ORDER BY metres
LIMIT 5;
```

The same question without a projection, anywhere on Earth. It measures to the nearest vertex of
the route rather than to the nearest point on it, so it reads a little long:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(1.52, 51.08) AS g),
     v AS (SELECT cable_id, name, provider,
                  unnest(ST_Dump(ST_Points(geometry))) AS pt
           FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet')
           WHERE ST_DWithin(geometry, (SELECT g FROM pos), 0.5))
SELECT cable_id, name, provider,
       round(min(ST_Distance_Sphere(ST_FlipCoordinates(pt.geom),
                                     ST_FlipCoordinates((SELECT g FROM pos))))) AS metres_to_nearest_vertex
FROM v GROUP BY 1, 2, 3 ORDER BY metres_to_nearest_vertex LIMIT 5;
```

How many cables lie within 5 km of each of several vessel positions:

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
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet') c
  ON ST_DWithin(ST_Transform(c.geometry, 'OGC:CRS84', 'EPSG:3035', always_xy := true),
                ST_Transform(ST_Point(v.lon, v.lat), 'OGC:CRS84', 'EPSG:3035', always_xy := true), 5000)
GROUP BY 1 ORDER BY 1;
```

Cable kilometres by provider and status:

```sql
SELECT provider, status_class, count(*) AS cables, round(sum(length_km), 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet')
GROUP BY 1, 2 ORDER BY km DESC LIMIT 12;
```

Join the endpoint table back to the lines:

```sql
SELECT e.endpoint_role, count(*) AS points, round(avg(c.length_km), 1) AS mean_cable_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables-endpoints.parquet') e
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet') c USING (cable_id)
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
tylertoo tiles emodnet-telecom-cables.parquet emodnet-telecom-cables.pmtiles --layer-name emodnet-telecom-cables --max-zoom 12 --name "EMODnet telecommunication cables (actual routes)" --description "Subsea telecommunication cable routes in European waters from EMODnet Human Activities (Cogea Srl and six national providers)" --attribution "EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, ES CICA, FR Shom, FR SIGCables / Orange, MT IOI-MOC, UK OGA), CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --line-visibility 0 --include-property cable_id --include-property provider --include-property provider_country_iso3 --include-property name --include-property description --include-property operator --include-property type_raw --include-property status_raw --include-property status_class --include-property install_year --include-property length_km --include-property n_vertices
```

```
tylertoo tiles emodnet-telecom-cables-endpoints.parquet emodnet-telecom-cables-endpoints.pmtiles --layer-name emodnet-telecom-cables-endpoints --max-zoom 12 --name "EMODnet telecommunication cables, route endpoints" --description "First and last vertex of every published telecom cable route, the companion point layer the cable styles take their legend from" --attribution "EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, ES CICA, FR Shom, FR SIGCables / Orange, MT IOI-MOC, UK OGA), CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --drop-rate 0 --point-thinning 0.1 --include-property cable_id --include-property source_layer --include-property provider --include-property provider_country_iso3 --include-property name --include-property status_class --include-property length_km --include-property endpoint_role
```

The endpoint layer is tiled with `--drop-rate 0 --point-thinning 0.1`, which keeps the coarse zooms
dense: its z0 tile holds 728 of the 1,512 points.
