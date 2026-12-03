# Agent guide: BOEM offshore wind lease areas

Polygons, one per lease area (52 rows, 52 with geometry, all
tiled), plus a subdivided companion of 1,326 parts. GeoParquet 2.0
(Parquet-native `GEOMETRY` logical type plus a `bbox` covering column for 1.x
readers), Hilbert-sorted, zstd, geometry in OGC:CRS84. US Government work,
[public domain](https://www.usa.gov/publicdomain/label/1.0/).

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet`
Subdivided: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas-subdivided.parquet`
Tiles: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.pmtiles` (layer `boem-wind-lease-areas`)

## Keys

| Column | Use |
|---|---|
| `lease_area_id` | Unique row key, derived here (`lease_number` + lease type + an ordinal). |
| `lease_number` | BOEM's lease number. **Not unique**: 52 rows carry 45 numbers, because easements share the lease's number. Join to BOEM's lease documents and to its block-level [Wind Leases service](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Leases__BOEM_/FeatureServer) on it. |
| `protraction_number` | Official Protraction Diagram, for joining to BOEM lease-block data. |
| `objectid` | The live service's row number. Traceability only: ArcGIS renumbers it on republish. |
| `sovereign_iso3` | `USA` throughout, so this collection joins to the rest of the catalog on the same column name. |

## Which file to use

Use the main file for attributes and for drawing. Use `boem-wind-lease-areas-subdivided.parquet` for a
point-in-polygon join over many positions: the main file holds
207,497 vertices, 197,057 of them in one export-cable
easement, so a probe against it reads that whole geometry. The subdivided parts
hold at most 256 vertices each. Group by `lease_area_id` afterwards;
`area_km2` in the subdivided file is the **parent's** area, so summing it over
parts multiplies it.

## Quirks a query will hit

- **`lease_number` is not a row key.** A lease and its easement share it.
- **Easements are not leases.** `lease_type = 'Easement'` rows are export-cable
  corridors: long thin polygons running shoreward. Filter them out for a
  "how much sea is leased" answer, keep them for "is this vessel over a cable
  corridor".
- **BOEM's text columns are untidy and are reproduced as published**: two
  misspelled state labels, `TDB` for `TBD` in `project_easement`, the literal
  `n/a - constructed` in `fast41_url`, trailing line breaks in `company`
  (stripped here). Use `state_code` when you need to group by state.
- **`acres` is null on 5 rows** and disagrees with the geometry
  on others; `area_km2` is derived from the geometry and is always present.
- **No status column.** BOEM publishes no "constructed / under construction /
  planned" flag here. `fast41_url` sometimes carries `n/a - constructed`, which
  is the only hint in the data, and the proposed and installed turbine, cable and
  substation layers on the [GIS data page](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data) are where build status
  actually lives.
- **Planning areas are not here**, deliberately; see the README.

## State normalisation

`state_code` is derived from BOEM's `state` with this mapping. Anything BOEM adds
later fails the build rather than being guessed into a code.

| BOEM's `state` | `state_code` |
|---|---|
| `CA` | `CA` |
| `Delaware` | `DE` |
| `Delaware/Maryland` | `DE-MD` |
| `Louisanna/Texas` | `LA-TX` |
| `Maine` | `ME` |
| `Maryland` | `MD` |
| `Massachusetts` | `MA` |
| `Massachussets` | `MA` |
| `NY/NJ` | `NY-NJ` |
| `New Jersey` | `NJ` |
| `New York` | `NY` |
| `North Carolina` | `NC` |
| `Rhode Island` | `RI` |
| `Rhode Island / Massachusetts` | `RI-MA` |
| `Virginia` | `VA` |

## Recipes (tested against this release)

Which lease area a vessel position is inside, using the subdivided file. The
first two positions are inside `OCS-A 0558-commercial` and
`OCS-A 0500-commercial`; the third is mid-Atlantic and returns a null lease,
which is what the `LEFT JOIN` is there to show.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ts, lon, lat) AS (VALUES
  (367000003, TIMESTAMP '2026-06-01 09:00:00', -75.0067, 36.9092),
  (367000004, TIMESTAMP '2026-06-01 09:30:00', -70.7922, 40.9688),
  (367000005, TIMESTAMP '2026-06-01 10:00:00', -40.00, 30.00)
)
SELECT v.mmsi, l.lease_area_id, l.lease_number, l.lease_type, l.company, l.state_code
FROM vessels v
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas-subdivided.parquet') l
  ON ST_Within(ST_Point(v.lon, v.lat), l.geometry)
ORDER BY v.mmsi;
```

Leased sea area by state, easements excluded:

```sql
SELECT state_code, count(*) AS lease_areas, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet')
WHERE lease_type <> 'Easement'
GROUP BY 1 ORDER BY km2 DESC;
```

Named projects with their lease and permitting-dashboard link:

```sql
SELECT lease_number, company, project_name_1, lease_date_iso, fast41_url
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet')
WHERE project_name_1 IS NOT NULL AND fast41_url LIKE 'http%'
ORDER BY lease_date_iso DESC LIMIT 10;
```

Export-cable easements, longest first, which is where survey and cable-lay
traffic concentrates:

```sql
SELECT lease_area_id, company, state_code, round(area_km2, 1) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet')
WHERE lease_type = 'Easement'
ORDER BY km2 DESC LIMIT 5;
```

## Related collections

- [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/AGENTS.md) and
  [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/AGENTS.md) - the
  oil and gas side of BOEM/BSEE's OCS, Gulf of Mexico only.
- The pipelines collection's `prod_code` list includes `CBLR`, "renewable energy
  power cable", which is where Gulf wind export cables will appear as these
  leases are built out.

## How this file was built

`tools/collections/build_boem-wind-lease-areas.py`:

1. reads the feature count from
   [`https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer/8/query`](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer/8/query?where=1%3D1&returnCountOnly=true&f=json), then
   pages `outFields=*&outSR=4326&f=geojson` at 1000 features a page and
   fails if the total does not match;
2. keeps the service, layer and ArcGIS Online item JSON as the provenance record
   (the item's `licenseInfo` is the public-domain label this collection cites);
3. normalises whitespace in BOEM's text columns, parses `lease_date` and
   `lease_term`, maps `state` to `state_code`, computes the geodesic `area_km2`
   with `pyproj.Geod(ellps='WGS84')` and builds `lease_area_id`;
4. runs `ST_MakeValid`, then
   `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`;
5. subdivides with `tools/collections/fisheries_subdivide.py` (shapely; DuckDB
   spatial has no `ST_Subdivide`) and sorts the companion the same way.

Tiles:

```
tylertoo tiles boem-wind-lease-areas.parquet boem-wind-lease-areas.pmtiles --layer-name boem-wind-lease-areas --max-zoom 12 --name "BOEM offshore wind lease outlines" --description "Offshore wind leases, research leases and export-cable easements on the US Outer Continental Shelf (BOEM)" --attribution "Bureau of Ocean Energy Management (BOEM), Office of Renewable Energy Programs (OREP)" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --include-property lease_area_id --include-property lease_number --include-property lease_type --include-property company --include-property state --include-property state_code --include-property lease_date --include-property lease_year --include-property lease_term --include-property acres --include-property area_km2 --include-property project_name_1 --include-property protraction_name --include-property fast41_url
```

Largest tile 4,383 bytes; z0 1,263 bytes.
