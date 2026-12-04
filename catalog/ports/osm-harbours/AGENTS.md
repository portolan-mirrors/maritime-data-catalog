# Agent guide: OpenStreetMap harbours, ports, anchorages and marinas

49,558 rows, all with geometry, **mixed geometry types**:
28,130 MultiPolygon, 21,182 Point,
246 LineString. GeoParquet 2.0 (Parquet-native `GEOMETRY` logical
type), WKB in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd. ODbL: credit
© OpenStreetMap contributors, and a database you derive from this one is ODbL too.

| File | Size | Rows |
|---|---:|---:|
| [`osm-harbours.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet) | 13.3 MB | 49,558 |
| `osm-harbours.pmtiles` | 46.8 MB | — |

OSM database timestamp of this build (Overpass `osm_base`): **2026-12-03T23:27:18Z** (the seven
extracts were cut between 2026-12-03T23:18:06Z and 2026-12-03T23:27:18Z).

## Keys

| Column | Use |
|---|---|
| `harbour_id` | `node/123`, `way/456`, `relation/789`. The key: unique, never null, and stable across rebuilds because OSM element ids are stable. |
| `osm_type` + `osm_id` | The same key in two columns, for joining to other OSM-derived data. `osm_id` alone is **not** unique: a node and a way can share a number. |
| `wikidata` | On 1,392 rows: the one external identifier in here. |
| `name`, `seamark_name` | Free text, any script, non-null on 29,802 and 5,952 rows. Fuzzy-match to the World Port Index at your own risk. |

## Quirks a query will hit

- **Filter the marinas out, or in, deliberately.** 10,132 of
  49,558 rows are `leisure=marina`.
- **Only `geometry_kind = 'area'` can contain a point.** The
  21,182 point rows need a distance threshold; both recipes are
  below.
- **Overlapping features are normal**: a marina inside a harbour inside a port area is
  three rows. A point-in-polygon join returns all of them; `ORDER BY area_km2` and take the
  first if you want the most specific.
- **`source_tags`, not `harbour_kind`, is the complete tag list.** 25,054 rows
  carry several of the seven tags; `harbour_kind` keeps one by precedence
  (`port > harbour_basin > harbour > anchorage > marina`).
- **`harbour_category` is a semicolon list** (`cargo;ferry`), sometimes comma-separated.
  Use `harbour_category_primary` to group, `harbour_category_desc` for the decoded text,
  and remember 54 tagged rows hold values outside the S-57 code list.
- **`harbour_category_group` is for legends only** (10 classes including
  `not stated`). Analyse on `harbour_category_primary`.
- **No `-subdivided` companion**, unlike the big-polygon collections: the heaviest row has
  26,020 vertices and the median 6, so a
  point-in-polygon join reads these directly.
- **`area_km2` is null on point and line rows**, and on area rows it is what the mapper
  drew, not an official limit.
- **duckdb-spatial has no usable spheroid distance** (see docs/BUILDER_BRIEF.md):
  `ST_Distance_Sphere` takes POINT only, which is what `rep_lon`/`rep_lat` are for.

## Recipes (every one run against this build)

Is a vessel position inside a mapped port area? The point-in-polygon join, most specific
match first:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (244660000, 4.0486, 51.9470),   -- Maasvlakte, Rotterdam
    (477000000, 114.1200, 22.3000), -- Kwai Tsing, Hong Kong approaches
    (205521000, 3.2000, 51.3400))   -- off Zeebrugge, outside any port polygon
SELECT v.mmsi, h.harbour_id, coalesce(h.name, h.seamark_name) AS harbour_name,
       h.harbour_kind, h.harbour_category_primary, round(h.area_km2, 3) AS area_km2
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet') h
  ON h.geometry_kind = 'area'
 AND h.bbox.xmin <= v.lon AND h.bbox.xmax >= v.lon
 AND h.bbox.ymin <= v.lat AND h.bbox.ymax >= v.lat
 AND ST_Contains(h.geometry, ST_Point(v.lon, v.lat))
ORDER BY v.mmsi, h.area_km2;
```

The bbox predicates are not redundant: they let the reader skip row groups before any
`ST_Contains` runs.

Nearest harbour within 5 km of a position, including the point-only rows — the query to
use when a position is in no polygon:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES
    (205521000, 3.2000, 51.3400),   -- off Zeebrugge
    (244660000, 4.0486, 51.9470),   -- Maasvlakte
    (369000000, -122.3400, 47.6000))-- Elliott Bay, Seattle
SELECT mmsi, harbour_id, harbour_name, harbour_kind, km
FROM (
    SELECT v.mmsi, h.harbour_id,
           coalesce(h.name, h.seamark_name, '(unnamed)') AS harbour_name,
           h.harbour_kind,
           round(ST_Distance_Sphere(ST_Point(v.lon, v.lat),
                                    ST_Point(h.rep_lon, h.rep_lat)) / 1000, 3) AS km,
           row_number() OVER (PARTITION BY v.mmsi
                              ORDER BY ST_Distance_Sphere(ST_Point(v.lon, v.lat),
                                       ST_Point(h.rep_lon, h.rep_lat))) AS rn
    FROM vessels v
    JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet') h
      -- a degree box first: 0.07 degrees of latitude is about 7.8 km, and the longitude
      -- box widens with latitude. duckdb-spatial cannot do a spheroid DWithin.
      ON h.rep_lat BETWEEN v.lat - 0.07 AND v.lat + 0.07
     AND h.rep_lon BETWEEN v.lon - 0.07 / cos(radians(v.lat))
                       AND v.lon + 0.07 / cos(radians(v.lat))
)
WHERE rn = 1 AND km <= 5
ORDER BY mmsi;
```

Commercial ports only, by charted category, largest first:

```sql
SELECT harbour_id, coalesce(name, seamark_name, '(unnamed)') AS harbour_name,
       harbour_category_primary, harbour_category_desc, round(area_km2, 2) AS area_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet')
WHERE harbour_kind = 'port'
  AND harbour_category_primary IN ('container', 'cargo', 'bulk', 'tanker', 'roro')
ORDER BY area_km2 DESC NULLS LAST
LIMIT 15;
```

Charted anchorages with their decoded category, which is the "is this vessel at anchor
somewhere official" layer:

```sql
SELECT harbour_id, coalesce(name, seamark_name, '(unnamed)') AS harbour_name,
       anchorage_category, anchorage_category_desc, geometry_kind,
       round(area_km2, 3) AS area_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet')
WHERE source_tags LIKE '%seamark:type=anchorage%'
  AND anchorage_category_desc IS NOT NULL
ORDER BY area_km2 DESC NULLS LAST
LIMIT 10;
```

Dig into `other_tags`, where the long tail of OSM lives — here, maximum draught:

```sql
SELECT harbour_id, coalesce(name, seamark_name, '(unnamed)') AS harbour_name,
       regexp_extract(other_tags, '"(?:seamark:)?maxdraught"=>"([^"]*)"', 1) AS maxdraught
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet')
WHERE other_tags LIKE '%maxdraught%'
LIMIT 10;
```

How the tag set divides the collection, which is the provenance check:

```sql
SELECT primary_tag, harbour_kind, count(*) AS rows,
       count(*) FILTER (WHERE geometry_kind = 'area') AS areas,
       count(*) FILTER (WHERE source_tags LIKE '%; %') AS also_tagged_otherwise
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet')
GROUP BY 1, 2
ORDER BY rows DESC;
```

## Related collections

- `ports/nga-world-port-index` (not yet built; [registry entry](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/sources.d/ports-anchorages.json)) — 3,700-odd official port
  points with harbour size, type, shelter and depth. The authoritative list; no polygons.
  Match on name and position, not on an id: there is no shared key. Blocked on msi.nga.mil's
  site-wide HTTP 503; restore this as a relative link once it is built.
- [marinecadastre-anchorage-areas](../marinecadastre-anchorage-areas/README.md) — US
  regulatory anchorages (33 CFR 110) as polygons, far more reliable than OSM's anchorages
  inside US waters.
- [marinecadastre-pilot-boarding-areas](../marinecadastre-pilot-boarding-areas/README.md) —
  where a pilot boards, which is often where a port call starts.
- [imf-portwatch-ports](../imf-portwatch-ports/README.md) — port-level trade volumes
  (metadata only; the producer forbids redistribution).

## How this file was built

`tools/collections/build_osm-harbours.py`, with the tag set, the code lists and the
Overpass plumbing in `tools/osmcommon.py`:

1. seven global Overpass queries, one per tag, each of the form

   ```
   [out:xml][timeout:1800];
   nwr["seamark:type"="harbour"];
   (._;>;);
   out meta;
   ```

   The `(._;>;)` recursion pulls in the member nodes and ways, so the answer is a complete
   OSM document. The queries are cached beside their answers under
   `sources/osm-overpass/`.
2. each answer is read with GDAL's OSM driver through DuckDB `ST_Read`, with a generated
   `osmconf.ini` (`tools/osmcommon.py` `OSMCONF`) that adds `harbour`, `industrial`,
   `landuse`, `leisure` and the `seamark:*` keys to `closed_ways_are_polygons` and to the
   reported attributes — the shipped configuration lists none of them, so a closed way
   tagged `seamark:type=harbour` would otherwise arrive as an untagged LineString. All
   five driver layers are read (`points`, `lines`, `multipolygons`, `multilinestrings`,
   `other_relations`) and each is filtered on the tag that was queried, because the
   recursion also returns tagged member elements.
3. the 75,839 tag matches are deduplicated to 49,563 OSM features; the
   12 `type=site` relations GDAL reports as GeometryCollections keep
   their polygon members via `ST_CollectionExtract(..., 3)` rather than being dropped, and
   5 more `type=site` relations with no polygon member at all (only
   nodes and open ways, e.g. a slipway entrance or a mooring buoy grouped into the
   relation) come out of that extraction legitimately empty and are dropped, which is why
   49,563 features become 49,558 rows.
4. `gpio sort hilbert --add-bbox --geoparquet-version 2.0 --compression zstd` is the last
   writer, because GDAL 3.10 cannot write the Parquet-native geometry type.
5. tiles:

   ```
   tylertoo tiles osm-harbours.parquet osm-harbours.pmtiles --layer-name osm-harbours --max-zoom 12 --name "OpenStreetMap harbours, ports, anchorages and marinas" --description "49,558 OSM features tagged industrial=port, harbour=yes, landuse=harbour, seamark:type=harbour|harbour_basin|anchorage or leisure=marina; areas, points and a few lines" --attribution "© OpenStreetMap contributors (ODbL)" --spill-dir <tmp dir> --memory-limit 3000MB -f --point-thinning 1 --min-zoom 0 --collapse --polygon-visibility 0 --include-property harbour_id --include-property osm_type --include-property osm_id --include-property name --include-property harbour_kind --include-property primary_tag --include-property source_tags --include-property geometry_kind --include-property name_status --include-property harbour_category --include-property harbour_category_primary --include-property harbour_category_group --include-property harbour_category_desc --include-property anchorage_category --include-property anchorage_category_desc --include-property operator --include-property area_km2 --include-property vertex_count
   ```

   Tile stats: z0-12, largest tile 493,872 B, z0 493,872 B. `--collapse --polygon-visibility 0` turns the
   sub-pixel harbour polygons into points at low zoom, which every style's circle layer
   draws, and `--point-thinning 1` keeps the coastal clusters a reader opens the world view
   to see.
