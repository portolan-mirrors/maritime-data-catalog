# Agent guide: BSEE Gulf of Mexico pipelines

Lines, one per BSEE pipeline segment (15,592 rows, 15,592 with
geometry, all tiled), plus a derived endpoints file of 31,184 points.
GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type plus a `bbox` covering
column for 1.x readers), Hilbert-sorted, zstd, geometry in OGC:CRS84. US
Government work, no proprietary rights; **not for navigation**.

Lines: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet`
Endpoints: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.parquet`
Tiles: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.pmtiles` (layer `boem-gom-pipelines`) and
`https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.pmtiles` (layer `boem-gom-pipelines-endpoints`)

## Keys

| Column | Use |
|---|---|
| `segment_num` | BSEE's segment number. Unique in the line file (0 duplicates); the join key to BSEE's own pipeline permit and ROW tables. |
| `row_number` | Right-of-way number, null for lease-term segments (10,390 rows). |
| `endpoint_id` | In the endpoints file: `segment_num`-`start` or `segment_num`-`end`. Unique. |
| `operator_name` | A label, **not** a key: truncated at 30 characters, with spelling variants. |

## CRS and what it cost

BSEE publishes NAD27 (EPSG:4267, Clarke 1866); this file is CRS84, reprojected
with `ogr2ogr -t_srs EPSG:4326` under PROJ 9.6.2. Segment centroids moved
1 to 30 m (median 10 m). That
is larger than the corridor you would buffer for a "pipeline nearby" test, so do
not mix this file with an unprojected NAD27 one.

## Quirks a query will hit

- **12,654 of 15,592 segments are not active.** Filter
  `status_code = 'ACT'` for what is in service. An `ABN` (abandoned) line is
  usually still on the seabed; a `REM` (removed) one is not.
- **Not every row is a pipeline.** BSEE's product codes include umbilicals,
  power and communications cables, protective casings and tow routes. Use
  `prod_group`, or `prod_code` when you need BSEE's own distinctions.
- **`seg_length_ft` is not the length of the drawn line.** It measures the
  federal portion only, stopping at the seaward edge of the state territorial
  sea; `length_km` is the geodesic length of the geometry. The totals differ by
  3,114 km across the file.
- **`diameter_in` is derived.** BSEE's size codes are text, and a code with two
  numbers is a taper; `diameter_in` takes the larger end.
- The source's `Shape_Length` column (Esri's own length in degrees) is dropped:
  it is an artifact of the geodatabase, not a measurement.
- Every geometry is a single-part MultiLineString, so expect `MULTILINESTRING`
  from `ST_GeometryType`, not `LINESTRING`.

## The product grouping

Derived by this catalog from the `PROD_CODE` code list in
[BSEE's FGDC metadata](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html). Anything BSEE adds later falls into
`unknown` rather than being guessed into a group.

| `prod_group` | `prod_code` values |
|---|---|
| `oil` | `OIL`, `OILH`, `BLKO`, `BLOH`, `O/W`, `COND`, `LPRO`, `NGL` |
| `gas` | `GAS`, `GASH`, `BLKG`, `BLGH`, `LIFT`, `FLG`, `SPLY`, `INJ`, `NGER`, `LGER` |
| `oil and gas` | `G/C`, `G/CH`, `G/O`, `G/OH` |
| `umbilical or cable` | `UMB`, `UMBE`, `UMBH`, `UMBC`, `UBEH`, `CBLP`, `CBLC`, `CBLR` |
| `water or chemical` | `H2O`, `CHEM`, `METH`, `ACID`, `SULF`, `PWTR`, `AIR`, `CO2` |
| `service or other` | `SERV`, `TEST`, `SPRE`, `CSNG`, `TOW` |

## Recipes (tested against this release)

Vessel positions within 500 m of an active pipeline, with what the line carries:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ts, lon, lat) AS (VALUES
  (367000001, TIMESTAMP '2026-06-01 12:00:00', -91.00, 28.60),
  (367000002, TIMESTAMP '2026-06-01 12:05:00', -86.00, 26.00)
)
SELECT v.mmsi, p.segment_num, p.prod_group, p.prod_desc, round(p.diameter_in) AS inches,
       round(ST_Distance_Sphere(ST_Point(v.lon, v.lat), p.geometry)) AS metres
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet') p
  ON p.status_code = 'ACT'
 AND ST_DWithin_Sphere(ST_Point(v.lon, v.lat), p.geometry, 500)
ORDER BY metres
LIMIT 10;
```

Active kilometres by product group:

```sql
SELECT prod_group, count(*) AS segments, round(sum(length_km)) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet')
WHERE status_code = 'ACT'
GROUP BY 1 ORDER BY km DESC;
```

Which pipelines end near a given platform, using the endpoints file and the
platforms collection:

```sql
INSTALL spatial; LOAD spatial;
SELECT s.structure_id, s.structure_type_desc, count(*) AS pipeline_ends
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet') s
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines-endpoints.parquet') e
  ON ST_DWithin_Sphere(s.geometry, e.geometry, 250)
WHERE s.status = 'standing' AND e.status_code = 'ACT'
GROUP BY 1, 2 ORDER BY pipeline_ends DESC LIMIT 10;
```

Where BSEE's federal-portion length falls furthest short of the drawn line,
which is where a segment runs into state waters:

```sql
SELECT segment_num, operator_name, round(length_km, 1) AS drawn_km,
       round(seg_length_ft * 0.0003048, 1) AS federal_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet')
WHERE seg_length_ft IS NOT NULL AND length_km > 1
ORDER BY drawn_km - federal_km DESC LIMIT 5;
```

## Styles and the legend problem

The data browser reads a legend only from a `match` or `step` expression on a
`fill-color` or a `circle-color`. A line layer yields none, whatever colours it.
Every style here therefore draws two layers: the pipeline lines, and the
endpoint points from the companion tileset, coloured by the same expression. The
legend is the dots'.

## Related collections

- [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/AGENTS.md) - the
  structures these segments run between, same publisher, same source datum.
- [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/AGENTS.md) -
  BOEM's offshore wind leases, where `CBLR` (renewable energy power cable)
  segments will appear as the Gulf leases are built out.

## How this file was built

`tools/collections/build_boem-gom-pipelines.py`:

1. downloads [`Pipelines.gdb.zip`](https://www.data.boem.gov/Mapping/Files/Pipelines.gdb.zip) (15,592 segments, NAD27) and
   [`ppl_arcs_meta.html`](https://www.data.boem.gov/Mapping/Files/ppl_arcs_meta.html);
2. reprojects with `ogr2ogr -f Parquet -t_srs EPSG:4326`, keeping an unprojected
   copy so the datum shift can be measured rather than quoted;
3. parses every `Enumerated_Domain` block out of BSEE's FGDC metadata and decodes
   `status_code`, `prod_code`, `ppl_size_code` and `aprv_code` from it;
4. derives `prod_group`, `diameter_in` and the geodesic `length_km`
   (`pyproj.Geod(ellps='WGS84')`), runs `ST_MakeValid`, then
   `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`;
5. writes both ends of every segment to the endpoints file and sorts it the same way.

Tiles:

```
tylertoo tiles boem-gom-pipelines.parquet boem-gom-pipelines.pmtiles --layer-name boem-gom-pipelines --max-zoom auto:13 --name "BSEE Gulf of Mexico pipelines" --description "Pipeline, flowline, umbilical and cable segments on the Gulf of Mexico federal OCS (BSEE/BOEM)" --attribution "BSEE/BOEM Data Center" --spill-dir <tmp dir> --memory-limit 1500MB -f --min-zoom 0 --include-property segment_num --include-property row_number --include-property status_code --include-property status_desc --include-property prod_code --include-property prod_desc --include-property prod_group --include-property ppl_size_code --include-property diameter_in --include-property aprv_code --include-property aprv_desc --include-property operator_name --include-property length_km
```

```
tylertoo tiles boem-gom-pipelines-endpoints.parquet boem-gom-pipelines-endpoints.pmtiles --layer-name boem-gom-pipelines-endpoints --max-zoom auto:13 --name "BSEE Gulf of Mexico pipeline endpoints" --description "Both ends of every BSEE Gulf of Mexico pipeline segment, carrying the segment's attributes" --attribution "BSEE/BOEM Data Center" --spill-dir <tmp dir> --memory-limit 1500MB -f --point-thinning 1 --min-zoom 0 --include-property segment_num --include-property endpoint_role --include-property status_code --include-property status_desc --include-property prod_code --include-property prod_desc --include-property prod_group --include-property diameter_in --include-property aprv_code --include-property operator_name --include-property length_km
```

Largest line tile 143,056 bytes (z0
3,340); largest endpoint tile
9,331 bytes (z0 7,223).
