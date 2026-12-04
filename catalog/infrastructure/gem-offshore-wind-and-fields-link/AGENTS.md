# AGENTS.md: infrastructure/gem-offshore-wind-and-fields-link

## Overview

This collection carries **no data** of its own. It points to two
collections already built and published in the sibling
[global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog):
`renewables-and-other-power/wind` and `oil-and-gas/oil-gas-extraction`,
both CC BY 4.0. There is no GeoParquet, no PMTiles and no join key in this
collection itself.

## Accessing the data

Query the sibling catalog's published GeoParquet directly over HTTP, the
same way you would query any collection in this catalog:

```sql
-- Offshore wind phases (adjust the installation-type filter to the
-- sibling catalog's actual column values; confirm them with a GROUP BY
-- before relying on this filter).
SELECT *
FROM read_parquet(
  'https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/renewables-and-other-power/wind/wind.parquet'
)
WHERE installation_type ILIKE '%offshore%';
```

```sql
-- Oil and gas fields, with their mapped outlines where available.
SELECT *
FROM read_parquet(
  'https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-gas-extraction/oil-gas-extraction.parquet'
);
```

Both file paths follow this catalog's own `PUBLIC_BASE` convention, applied
to the sibling catalog's bucket. Confirm the exact asset file names on the
sibling catalog's own collection pages before running these in production;
they have not been verified against a downloaded file from this builder.

## Schema & field notes

None in this collection. See the sibling catalog's own `AGENTS.md` for each
collection's column meanings once you are joining against it directly.

## Data quality & usage notes

Treat this as a standing cross-reference, not a snapshot: the sibling
catalog's row counts and release dates will move ahead of the numbers
quoted in this collection's README as GEM publishes new tracker releases.

## Example queries

See "Accessing the data" above; both queries run against the sibling
catalog's own published files, not against anything in this repository.

## Related collections

- `renewables-and-other-power/wind` and `oil-and-gas/oil-gas-extraction` in
  [global-energy-monitor-catalog](https://github.com/portolan-mirrors/global-energy-monitor-catalog):
  the actual data.
