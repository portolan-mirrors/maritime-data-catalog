# AGENTS.md: infrastructure/gem-offshore-wind-and-fields-link

## Overview

This collection holds **no data** of its own. Its assets are absolute URLs of
files that the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog)
publishes, CC BY 4.0. It exists so a reader of this catalog finds offshore
wind and offshore oil and gas next to the other infrastructure, and can map
them with the styles here. There is no `staging/publish/` copy.

## Assets

| Key | File | Holds |
|---|---|---|
| `data` | `https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.parquet` | 33,248 wind phase points |
| `wind-pmtiles` | `https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.pmtiles` | layer `wind` |
| `oil-gas-fields` | `https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction.parquet` | 7,673 fields; 618 with no geometry |
| `oil-gas-outlines` | `https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction-outlines.parquet` | 972 polygons |
| `oil-gas-pmtiles` | `https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction.pmtiles` | layers `oil-gas-extraction`, `oil-gas-extraction-outlines` |

## Join keys and filters

- Wind: `gem_phase_id` (one row per phase), `gem_location_id` (one per
  project location). Offshore: `installation_type` in `Offshore hard mount`,
  `Offshore mount unknown`, `Offshore floating`.
- Fields: `unit_id`. Offshore: `onshore_offshore = 'offshore'`. Outlines repeat
  `unit_id` and `onshore_offshore`.
- Read the sibling collections' own AGENTS.md for column meanings.

## Example queries

Offshore wind phases within 0.5 degrees of a vessel point. DuckDB's
`ST_Distance_Sphere` reads (latitude, longitude), so both points are flipped.
Vessel 1 sits on the Cabo Frio turbine, so its first row is 0 m:

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (1, -41.6597, -23.3454), (2, -41.5, -23.3))
SELECT v.mmsi, w.project_name, w.phase_name, w.installation_type, w.status,
       round(ST_Distance_Sphere(ST_FlipCoordinates(ST_Point(v.lon, v.lat)),
                           ST_FlipCoordinates(w.geometry))) AS metres
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.parquet') w
  ON w.installation_type LIKE 'Offshore%'
 AND w.bbox.xmin BETWEEN v.lon - 0.5 AND v.lon + 0.5
 AND w.bbox.ymin BETWEEN v.lat - 0.5 AND v.lat + 0.5
ORDER BY metres
LIMIT 10;
```

Is a vessel point inside a mapped offshore field outline (vessel 1 is inside an Argentine field outline, vessel 2 is in no outline):

```sql
INSTALL spatial; LOAD spatial;
WITH vessels(mmsi, lon, lat) AS (VALUES (1, -68.09118, -52.64738), (2, 2.0, 56.5))
SELECT v.mmsi, o.unit_id, o.unit_name, o.fuel_type, o.status
FROM vessels v
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction-outlines.parquet') o
  ON o.onshore_offshore = 'offshore'
 AND ST_Contains(o.geometry, ST_Point(v.lon, v.lat));
```

## Data quality and usage notes

Treat this as a standing cross-reference. The sibling's counts and release
dates move when GEM publishes. `file:size` and `file:checksum` in
`collection.json` are the values fetched on 2026-12-07.

## Related collections

- `renewables-and-other-power/wind` and `oil-and-gas/oil-gas-extraction` in
  the sibling catalog: the same files, with all rows and their own styles.
- `infrastructure/offshore-structures` in this catalog: platforms from other
  sources.
