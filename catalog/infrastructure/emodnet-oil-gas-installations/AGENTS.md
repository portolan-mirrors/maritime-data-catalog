# Agent guide: EMODnet offshore oil and gas installations

1,617 point rows, one per offshore installation on the European shelf. GeoParquet 2.0, WKB
point in OGC:CRS84, `bbox` covering column, Hilbert-sorted, zstd. All 1,617 rows carry
geometry. CC BY 4.0, so attribute "EMODnet Human Activities, Cogea Srl and national sources (OSPAR, NPD, NSTA, TNO, DEA, MISE, CHA, HELCOM, MarineTraffic), CC BY 4.0".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet`

## Keys

| Column | Use |
|---|---|
| `installation_id` | Unique in this release. The WFS feature id, which EMODnet renumbers on rebuild. |
| `platform_id` | The national source's own id. Null on some rows and not unique. Its form changes by country. |
| `name` + `country` | The most stable human key across releases. A few names repeat. |
| `country_iso3` | ISO 3166-1 alpha-3, for joins to the AIS flag state and the other collections here. |

## Quirks a query will hit

- `water_depth_m` = 0 on 529 rows and means "not stated".
- `category`, `function` and `operator` mix national vocabularies. Use `structure_class` for a
  grouped read of `category`.
- `primary_production` is null on 790 rows.
- `valid_from` is parsed from an 8-digit string. Many values are the first of January, which is a
  year written as a date.
- Europe only. A vessel elsewhere never matches, which is a coverage limit.
- `production_start` and `valid_to` are in EMODnet's attribute list but empty in every row, so this
  file does not carry them.

## `structure_class` mapping

Derived by this catalog from `category`. A null `category` becomes `not stated`.

| Source `category` | `structure_class` |
|---|---|
| `BUOY` | buoy or mooring |
| `FPSO` | floating platform |
| `FSO` | floating platform |
| `Fixed steel` | fixed platform |
| `Floating concrete` | floating platform |
| `Floating steel` | floating platform |
| `Gravity-based concrete` | fixed platform |
| `MONITOR BUOY` | buoy or mooring |
| `OTHER SURFACE` | other |
| `Other` | other |
| `Others` | other |
| `PLATFORM` | platform, kind not stated |
| `SBM` | buoy or mooring |
| `Subsea steel` | subsea |
| `TERMINAL` | terminal |

## Recipes (tested against this release)

Is a vessel position near an offshore installation? This is the main join. A 500 m radius is the
safety zone most European states declare around a platform:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (257123456, 1.8545, 61.2560),   -- beside Statfjord A, Norwegian shelf
         (244987654, 4.7488, 55.7155),   -- Danish Tyra field
         (538001234, -25.0, 45.0)        -- mid Atlantic, nothing near
)
SELECT v.mmsi, i.name, i.country_iso3, i.structure_class, i.current_status,
       round(ST_Distance_Sphere(ST_FlipCoordinates(i.geometry),
                                ST_FlipCoordinates(ST_Point(v.lon, v.lat)))) AS metres
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet') i
  ON ST_DWithin_Spheroid(i.geometry, ST_Point(v.lon, v.lat), 500)
ORDER BY v.mmsi, metres;
```

Count the installations within 5 km of a position, by structure class:

```sql
INSTALL spatial; LOAD spatial;
SELECT structure_class, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet')
WHERE ST_DWithin_Spheroid(geometry, ST_Point(4.7488, 55.7155), 5000)
GROUP BY 1 ORDER BY n DESC;
```

Operational platforms by country and product:

```sql
SELECT country_iso3,
       count(*) FILTER (WHERE primary_production = 'Crude Oil') AS oil,
       count(*) FILTER (WHERE primary_production = 'Natural Gas') AS gas,
       count(*) AS operational
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet')
WHERE current_status = 'Operational'
GROUP BY 1 ORDER BY operational DESC LIMIT 10;
```

Deep-water installations, skipping the rows whose depth is not stated:

```sql
SELECT name, country_iso3, structure_class, water_depth_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet')
WHERE water_depth_m > 0
ORDER BY water_depth_m DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_emodnet-oil-gas-installations.py` downloads `emodnet:platforms` from the
EMODnet Human Activities WFS as GeoJSON in EPSG:4326, checks `numberMatched` against
`numberReturned`, adds `country_iso3` and `structure_class`, parses `valid_from` from `YYYYMMDD`,
runs `ST_MakeValid`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 2.0
--compression zstd`. Every longitude is inside -180..180 and nothing crosses the antimeridian.
Tiles:

```
tylertoo tiles emodnet-oil-gas-installations.parquet emodnet-oil-gas-installations.pmtiles --layer-name emodnet-oil-gas-installations --max-zoom 12 --name "EMODnet offshore oil and gas installations" --description "Offshore oil and gas installations in European seas from EMODnet Human Activities (Cogea Srl)" --attribution "EMODnet Human Activities, Cogea Srl and national sources (OSPAR, NPD, NSTA, TNO, DEA, MISE, CHA, HELCOM, MarineTraffic), CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --drop-rate 0 --point-thinning 0.1 --include-property installation_id --include-property platform_id --include-property name --include-property country --include-property country_iso3 --include-property current_status --include-property category --include-property structure_class --include-property function --include-property operator --include-property primary_production --include-property water_depth_m --include-property coast_dist_m
```

`--drop-rate 0 --point-thinning 0.1` keeps the coarse zooms dense, because the installations
cluster in the North Sea and the default density budget thins exactly that cluster. The z0 tile
holds 994 of the 1,617 rows; the rest land on the same z0 tile coordinate
as another row.
