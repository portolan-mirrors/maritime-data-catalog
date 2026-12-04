# Agent guide: UN/LOCODE

Points, one per UN/LOCODE entry: 116,095 rows, 114,596 with geometry, 1,499 with a null
geometry (locations no source could place; kept, and absent from the tiles). 17,531 rows carry the
maritime-port function. GeoParquet 2.0, WKB point geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd. 7,227,677 bytes.

Built from the coordinates-improved mirror [cristan/improved-un-locodes](https://github.com/cristan/improved-un-locodes), **not** from UNECE directly.
Licence is mixed and `share-alike`: the ODbL coordinates make the file ODbL unless you drop
`coordinate_source = 'openstreetmap'`. The README has the table.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet`

## Keys

| Column | Use |
|---|---|
| `locode` | The five-character code, and the join key. Unique (0 duplicates). This is what an AIS destination field usually holds. |
| `iso3` | ISO 3166-1 alpha-3, for joins to every other collection here. Null on 46 rows (`XZ`). |
| `country` | ISO 3166-1 alpha-2. Joins to `iso2` in [derived/mmsi-mid-flag-states](../../derived/mmsi-mid-flag-states/AGENTS.md). |
| `parent_locode` | Collapse a city's several terminal codes onto one place (4,247 rows). |
| `iata` | IATA code where it differs from `location_code` (715 rows). |

## Quirks a query will hit

- The geometry is a **town or city centre**, not a berth, terminal or port entrance. Never use it to decide
  whether a vessel is in port; use it to resolve where a vessel says it is going.
- `geometry`, `longitude` and `latitude` are **null on 1,499 rows**. Add
  `WHERE geometry IS NOT NULL` to any spatial query, or they silently vanish from a join and quietly stay in a
  count.
- An AIS destination field is free text. A bare `NLRTM` resolves; `NL RTM`, `ROTTERDAM`, `>NLRTM`,
  `RTM VIA SUEZ` and `FOR ORDERS` do not. Normalise before joining, then fall back to `name_wo_diacritics`.
  There is a recipe for both below.
- `coordinates_ddmm` is **not** UNECE's original coordinate on the 25,474 rows whose coordinate is
  not `official`; the mirror re-encodes its own choice into UNECE's format.
- `coordinate_disagreement_km` is a disagreement between sources, not an error bar. Null on the rows where
  nothing could be compared; `coordinate_note` says why.
- `function` is positional, not a set of codes: position 1 is the maritime port flag. Use `is_port` and the other
  booleans, or `function_desc`, rather than searching the string — `'1'` also matches nothing useful elsewhere in
  it.
- `status = 'RL'` (85,513 rows) means the name was checked against a gazetteer, not
  that the entry was approved.
- Latitude and longitude order: the geometry is (lon, lat), and DuckDB spatial's `ST_Distance_Sphere` wants
  (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Resolve AIS declared destinations — the join this collection exists for. The `CASE` is the part people forget:
real destination strings are dirty.

```sql
WITH ais(mmsi, destination) AS (
  VALUES ('244660000', 'NLRTM'), ('636019825', 'SGSIN'), ('211281610', '>DEHAM'),
         ('538004567', 'us hou'), ('229012345', 'FOR ORDERS')
), cleaned AS (
  SELECT mmsi, destination,
         upper(regexp_replace(destination, '[^A-Za-z0-9]', '', 'g')) AS code
  FROM ais
)
SELECT c.mmsi, c.destination, c.code,
       l.locode, l.name, l.country_name, l.is_port, l.longitude, l.latitude
FROM cleaned c
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet') l ON l.locode = c.code
ORDER BY c.mmsi;
```

`FOR ORDERS` resolves to nothing, which is correct: it is not a destination.

Fall back to a name match when the code does not resolve, which recovers the `ROTTERDAM`-style strings:

```sql
WITH ais(destination) AS (VALUES ('ROTTERDAM'), ('SINGAPORE'), ('NLRTM'), ('ZZZZZ'))
SELECT a.destination,
       coalesce(byc.locode, byn.locode) AS locode,
       coalesce(byc.name, byn.name) AS name,
       CASE WHEN byc.locode IS NOT NULL THEN 'code' WHEN byn.locode IS NOT NULL THEN 'name' END AS matched_on
FROM ais a
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet') byc
       ON byc.locode = upper(a.destination)
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet') byn
       ON upper(byn.name_wo_diacritics) = upper(a.destination) AND byn.is_port
ORDER BY a.destination;
```

The name match is ambiguous by nature: several countries have a Rotterdam-like name, so this returns one of
possibly many and is a last resort, not a rule.

The maritime ports of one country, with their positions, as a destination gazetteer:

```sql
SELECT locode, name, subdivision_name, longitude, latitude, coordinate_source, status_desc
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet')
WHERE iso3 = 'NLD' AND is_port AND geometry IS NOT NULL
ORDER BY name;
```

Nearest coded location to a vessel position — useful for guessing an unstated destination. DuckDB spatial's
`ST_Distance_Sphere` takes (latitude, longitude), so flip the stored point:

```sql
INSTALL spatial; LOAD spatial;
SELECT locode, name, country_name, is_port,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(51.95, 4.14)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet')
WHERE geometry IS NOT NULL AND is_port
  AND bbox.xmin BETWEEN 3.0 AND 5.5 AND bbox.ymin BETWEEN 51.0 AND 53.0
ORDER BY km
LIMIT 5;
```

The share-alike-free subset, when ODbL is a problem — note what it costs:

```sql
SELECT coordinate_source, count(*) AS rows,
       count(*) FILTER (WHERE is_port) AS ports
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet')
WHERE coordinate_source <> 'openstreetmap'
GROUP BY 1
ORDER BY rows DESC;
```

The positions to distrust: where the two sources the mirror compared disagree by more than 100 km:

```sql
SELECT locode, name, country_name, coordinate_source, coordinate_disagreement_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet')
WHERE coordinate_disagreement_km > 100
ORDER BY coordinate_disagreement_km DESC
LIMIT 15;
```

Chain the catalog's two lookup tables: a vessel's broadcast flag state against the country of the LOCODE it
declares, which is the shape of a "domestic or international voyage?" query:

```sql
WITH ais(mmsi, destination) AS (
  VALUES ('244660000', 'NLRTM'), ('636019825', 'SGSIN'), ('211281610', 'DEHAM')
)
SELECT a.mmsi, m.iso3 AS flag_iso3, m.country_name AS flag,
       l.locode, l.name AS destination, l.iso3 AS destination_iso3,
       m.iso3 = l.iso3 AS domestic_voyage
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet') m ON m.mid = substr(a.mmsi, 1, 3)
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet') l ON l.locode = a.destination
ORDER BY a.mmsi;
```

## How this file was built

`tools/collections/build_un-locode.py` downloads 6 CSVs from `https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/`, joins the code list to the mirror's
function, status, subdivision and parent tables in DuckDB, decodes the eight-position function classifier into
`function_desc` and eight booleans, derives `coordinate_source` and `coordinate_disagreement_km` from the
undocumented `Source` and `Distance` columns (semantics read off
[the mirror's own script](https://github.com/cristan/improved-un-locodes/blob/main/scripts/analyze-and-improve/generate-improved-coordinates.js)), resolves ISO 3166-1 alpha-3 with `pycountry`, builds the point
with `ST_Point(lon, lat)` where a coordinate exists and leaves it null where none does, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`. The builder fails if the join changes
the row count. Tiles:

```
tylertoo tiles un-locode.parquet un-locode.pmtiles --layer-name un-locode --max-zoom auto:12 --name "UN/LOCODE locations" --description "UN/LOCODE: 114,596 coded trade and transport locations with coordinates, of which 17,531 are maritime ports" --attribution "UNECE UN/LOCODE (CC BY 4.0); coordinates (c) OpenStreetMap contributors (ODbL) via Nominatim; aliases and some coordinates from Wikidata (CC0); compiled by cristan/improved-un-locodes" --spill-dir <tmp dir> --memory-limit 1500MB -f --point-thinning 1 --min-zoom 0 --include-property locode --include-property country --include-property iso3 --include-property name --include-property name_wo_diacritics --include-property location_code --include-property function --include-property function_desc --include-property function_class --include-property is_port --include-property is_airport --include-property status --include-property status_desc --include-property iata --include-property subdivision_name --include-property coordinate_source --include-property coordinate_disagreement_km --include-property country_class --include-property parent_locode
```

Tiles cover z0-z7; the largest z0 tile is 12,833 bytes and the largest
tile at any zoom is 64,520 bytes. Point thinning is set to 1 so the low zooms keep the global
distribution rather than tylertoo's default thinning, which drops most of a dense world layer.
