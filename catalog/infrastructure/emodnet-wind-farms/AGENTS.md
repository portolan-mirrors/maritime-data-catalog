# Agent guide: EMODnet offshore wind farms

1,231 rows, one per wind-farm feature: 600 polygons and 631
points in one table. GeoParquet 2.0, WKB geometry in OGC:CRS84, `bbox` covering column,
Hilbert-sorted, zstd. All 1,231 rows carry geometry. CC BY 4.0, so attribute
"EMODnet Human Activities, CETMAR (CC BY 4.0)".

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet`

## Keys

| Column | Use |
|---|---|
| `windfarm_id` | Unique in this release. The WFS feature id, which EMODnet renumbers on rebuild. |
| `name` + `country` | The join key that survives a release. `name` alone is not unique. |
| `country_iso3` | ISO 3166-1 alpha-3, for joins to the AIS flag state and the other collections here. |
| `geom_kind` | `point` or `polygon`. Filter before a point-in-polygon join. |

## Quirks a query will hit

- The table holds two WFS layers. `geom_kind` = `polygon` rows answer "is the vessel inside";
  `geom_kind` = `point` rows only answer "how far from the published centre".
- 10 rows are the same farm as a row in the other layer. They carry
  `also_in_other_layer` = true.
- Most rows are `status` = Planned. Filtering on status matters before reporting built
  infrastructure.
- `n_turbines`, `power_mw`, `start_year` and `type_inst` are sparse. A null means "not stated".
- `area_sqkm` is null on every point row.
- Europe only. A vessel outside European seas never matches, which is a coverage limit, not a fact
  about the sea.

## Recipes (tested against this release)

Which wind farm is a vessel position inside? Point-in-polygon against the polygon rows:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (
  VALUES (244123456, 2.95, 51.65),   -- Borssele zone, Dutch North Sea
         (235123456, 1.55, 53.92),   -- Hornsea Project 2, UK North Sea
         (538001234, -25.0, 45.0)    -- mid Atlantic, outside the farms
)
SELECT v.mmsi, w.name, w.country_iso3, w.status, w.power_mw
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet') w
  ON w.geom_kind = 'polygon'
 AND ST_Contains(w.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, w.name;
```

Nearest wind farms to a position, points and polygons together. `ST_Distance_Sphere` takes two
points, and DuckDB's spatial extension has no `ST_ClosestPoint`, so this measures to a point on
the farm. The number is therefore a distance to the farm, not to its nearest edge:

```sql
INSTALL spatial; LOAD spatial;
WITH pos AS (SELECT ST_Point(2.95, 51.65) AS g)
SELECT w.name, w.country_iso3, w.status, w.geom_kind,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_PointOnSurface(w.geometry)),
                                ST_FlipCoordinates(pos.g))) AS metres
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet') w, pos
WHERE ST_DWithin(w.geometry, pos.g, 0.3)   -- degrees: a cheap pre-filter
ORDER BY metres
LIMIT 5;
```

Built capacity by country, with the planned pipeline beside it:

```sql
SELECT country_iso3,
       round(sum(power_mw) FILTER (WHERE status = 'Production')) AS production_mw,
       round(sum(power_mw) FILTER (WHERE status = 'Planned')) AS planned_mw,
       count(*) AS rows
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet')
GROUP BY 1 ORDER BY production_mw DESC NULLS LAST LIMIT 10;
```

Drop the farms published in both layers, keeping the polygon:

```sql
SELECT count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet')
WHERE NOT (also_in_other_layer AND geom_kind = 'point');
```

## How this file was built

`tools/collections/build_emodnet-wind-farms.py` downloads both layers from the EMODnet Human
Activities WFS as GeoJSON in EPSG:4326, checks `numberMatched` against `numberReturned`,
concatenates them, adds `country_iso3`, `geom_kind` and `also_in_other_layer`, runs
`ST_MakeValid`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 2.0
--compression zstd`. No geometry in either layer crosses the antimeridian and every longitude is
already inside -180..180, so no splitting was needed. Tiles:

```
tylertoo tiles emodnet-wind-farms.parquet emodnet-wind-farms.pmtiles --layer-name emodnet-wind-farms --max-zoom 12 --name "EMODnet offshore wind farms" --description "Offshore wind farms in European seas from EMODnet Human Activities (CETMAR): points and polygons in one layer" --attribution "EMODnet Human Activities, CETMAR (CC BY 4.0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --collapse --polygon-visibility 0 --drop-rate 0 --point-thinning 0.1 --include-property windfarm_id --include-property geom_kind --include-property name --include-property country --include-property country_iso3 --include-property status --include-property type_inst --include-property n_turbines --include-property power_mw --include-property start_year --include-property update_year --include-property dist_coast_m --include-property area_sqkm
```

`--collapse --polygon-visibility 0` makes tylertoo carry a sub-pixel polygon as a point at coarse
zooms, which the circle layer in every style draws. `--drop-rate 0 --point-thinning 0.1` keeps the
coarse zooms dense: the z0 tile holds 1,151 of the 1,231 rows,
including all 600 polygons. The rest are features that land on the
same z0 tile coordinate as another row.
