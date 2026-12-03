# Agent guide: BSEE Gulf of Mexico platforms

Points, one per offshore structure (7,317 rows, 7,317 with geometry,
all tiled). GeoParquet 2.0 (Parquet-native `GEOMETRY` logical type plus a `bbox`
covering column for 1.x readers), Hilbert-sorted, zstd, geometry in OGC:CRS84.
US Government work, no proprietary rights; **not for navigation**.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet`
Tiles: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.pmtiles` (layer `boem-gom-platforms`)

## Keys

| Column | Use |
|---|---|
| `structure_id` | `complex_id_num`-`structure_number`. Unique (0 duplicates). Use this as the row key. |
| `complex_id_num` | BSEE's complex identifier. **Not unique**: 6,399 complexes hold 7,317 structures. Joins to other BSEE platform tables. |
| `structure_number` | Structure within the complex, 1-99. |
| `authority_number` | Lease or right-of-way number (for example `G04138`); joins to BOEM lease files. |
| `area_code` + `block_number` | OCS block address, as BSEE and BOEM documents write it. |

## CRS and what it cost

BSEE publishes the geodatabase in NAD27 (EPSG:4267, Clarke 1866). This file is
CRS84: `ogr2ogr -t_srs EPSG:4326` with PROJ 9.6.2, which moved every point by
1 to 30 m (median 13 m). If
you compare against another NAD27 BSEE file, reproject that one too rather than
assuming the datum difference is noise - it is larger than the width of a
platform.

## Quirks a query will hit

- **5,797 of 7,317 rows are removed structures.** Filter
  `status = 'standing'` for a map of what is in the water now. `status` is
  derived from `removal_date` being null; BSEE publishes no status column.
- **`authority_status` is the lease's status, not the structure's.** A
  `TERMIN` lease can carry a standing platform.
- **232 rows have no attributes beyond the mapping file's five
  columns**, because BSEE's Platform Structures dump has no record for them.
  Every column from `structure_type_code` onward is null for those rows.
- `structure_name` is an owner's short label, not an identifier.
- Coordinates are approximate and BSEE says they are "NOT an OFFICIAL record".
- `block_number` is text. Block numbers are addresses, not quantities.

## Recipes (tested against this release)

Vessel positions within 500 m of a standing platform. The first position below
is 200 m east of structure `21411-1` and matches; the second is open
water in the deep Gulf and matches nothing, which is what the join should do.

The degree box in the `ON` clause is not decoration: it lets the reader's engine
prune row groups with the `bbox` covering column before any distance is
computed. `ST_Distance_Sphere` then gives metres, and it takes points only -
which is all this collection holds.

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, ts, lon, lat) AS (VALUES
  (367000001, TIMESTAMP '2026-06-01 12:00:00', -92.0597, 29.44177),
  (367000002, TIMESTAMP '2026-06-01 12:05:00', -90.00000, 27.00000)
)
SELECT v.mmsi, p.structure_id, p.structure_type_desc, p.area_code, p.block_number,
       round(ST_Distance_Sphere(ST_Point(v.lon, v.lat), p.geometry)) AS metres
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet') p
  ON p.status = 'standing'
 AND p.bbox.xmin BETWEEN v.lon - 0.01 AND v.lon + 0.01
 AND p.bbox.ymin BETWEEN v.lat - 0.01 AND v.lat + 0.01
 AND ST_Distance_Sphere(ST_Point(v.lon, v.lat), p.geometry) <= 500
ORDER BY metres;
```

Standing structures by type, deepest-water types last:

```sql
SELECT structure_type_code, any_value(structure_type_desc) AS means, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet')
WHERE status = 'standing'
GROUP BY 1 ORDER BY n DESC;
```

How many structures a complex holds, largest first:

```sql
SELECT complex_id_num, any_value(area_code) AS area, any_value(block_number) AS block,
       count(*) AS structures, count(*) FILTER (WHERE status = 'standing') AS standing
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet')
GROUP BY 1 HAVING count(*) > 4 ORDER BY structures DESC LIMIT 10;
```

The newest standing structures in one OCS protraction area (Green Canyon, the
deep-water area south of Louisiana). `area_code` is BSEE's own two-letter area
code, so this is the cheap way to narrow by place when you do not have a
bounding box:

```sql
SELECT structure_id, structure_type_desc, install_year
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet')
WHERE area_code = 'GC' AND status = 'standing'
ORDER BY install_year DESC LIMIT 10;
```

## Related collections

- [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/AGENTS.md) - the
  pipelines and umbilicals that connect these structures, from the same publisher
  and in the same NAD27 source datum.
- [`infrastructure/boem-wind-lease-areas`](../boem-wind-lease-areas/AGENTS.md) -
  BOEM's offshore wind leases, including the Gulf of Mexico lease areas.

## How this file was built

`tools/collections/build_boem-gom-platforms.py`:

1. downloads [`Platforms.gdb.zip`](https://www.data.boem.gov/Mapping/Files/Platforms.gdb.zip) (7,317 points, NAD27) and
   BSEE's [`platstrufixed.zip`](https://www.data.bsee.gov/Platform/Files/platstrufixed.zip) (7,092 fixed-width
   Platform Structures records);
2. reprojects with `ogr2ogr -f GeoJSON -t_srs EPSG:4326`, and writes the
   unprojected copy too so the datum shift can be measured rather than quoted;
3. reads the ASCII dump with the start positions published at
   [Field Definitions for Platform Structures](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructures), decodes
   `structure_type_code` and `area_code` from
   [Field Values for Platform Structures](https://www.data.bsee.gov/Main/HtmlPage.aspx?page=platformStructuresFields), and joins on
   `complex_id_num` + `structure_number`;
4. derives `status`, `install_year`, `removal_year`, `structures_in_complex` and
   `structure_id`, runs `ST_MakeValid`, then
   `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd`.

Tiles:

```
tylertoo tiles boem-gom-platforms.parquet boem-gom-platforms.pmtiles --layer-name boem-gom-platforms --max-zoom auto:13 --name "BSEE Gulf of Mexico platforms" --description "Oil and gas structures on the Gulf of Mexico federal OCS (BSEE/BOEM)" --attribution "BSEE/BOEM Data Center" --spill-dir <tmp dir> --memory-limit 1500MB -f --point-thinning 1 --min-zoom 0 --include-property structure_id --include-property structure_name --include-property status --include-property install_year --include-property removal_year --include-property structure_type_code --include-property structure_type_desc --include-property major_structure_flag --include-property deck_count --include-property slot_count --include-property structures_in_complex --include-property area_code --include-property area_name --include-property block_number --include-property authority_number --include-property authority_status
```

Largest tile in the set: 9,437 bytes; the z0 tile is
6,691 bytes, which is the whole Gulf in one request.
