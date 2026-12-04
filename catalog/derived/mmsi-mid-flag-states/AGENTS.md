# Agent guide: MMSI Maritime Identification Digits to flag state

A **non-spatial** reference table: 294 rows, one per MID allocation, 292 distinct MIDs,
231 ISO 3166-1 alpha-3 codes. Plain Parquet with zstd compression — **no geometry column, no `bbox`
column, no Hilbert sort, no PMTiles and no map styles**, because a flag state is an attribute of a vessel and not
a place. Sorted by `mid`. 13,804 bytes.

Data: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet`

## Keys

| Column | Use |
|---|---|
| `mid` | The join key: `substr(mmsi, 1, 3)`. Three characters, **not unique** (see below). |
| `iso3` | ISO 3166-1 alpha-3. The join key to every other collection here that names a country. |
| `iso2` | ISO 3166-1 alpha-2. Joins to `country` in [ports/un-locode](../../ports/un-locode/AGENTS.md). |
| `sovereign_iso3` | The flag state including its dependencies; group on this to count a fleet by state. |

## Quirks a query will hit

- `mid` is **not** a primary key: one MID is allocated to more than one administration
  ('306'), so a naive join multiplies vessel rows. `administrations_for_mid = 1` filters them out.
- `mid` is a **string**, not an integer: `substr(mmsi, 1, 3)` gives a string, and MMSIs and MIDs keep leading
  digits that an integer cast would be happy to lose. Store MMSI as text, or use `lpad(mmsi::VARCHAR, 9, '0')`.
- `iso3` is null on 0 rows in this release; do not assume it is populated.
- Not every nine-digit MMSI has a MID in position 1-3. Per [ITU-R M.585-10](https://www.itu.int/rec/R-REC-M.585/en): a coast station is
  `00MIDXXXX`, a group of ship stations is `0MIDXXXXX`, and `111MIDXXX` (SAR aircraft), `970MIDXXXX`
  (AIS-SART), `972XXXXXX` (MOB) and `974XXXXXX` (EPIRB-AIS) are devices, not ships. Filter those before joining,
  or they resolve to a nonsense flag.
- `country_name` is ISO's wording, `itu_administration` is the ITU's. Quote the latter when reproducing the ITU's
  own publication.

## Recipes (all tested against this release)

Resolve a batch of MMSIs to a flag state — the one join this collection exists for:

```sql
WITH ais(mmsi) AS (
  VALUES ('244660000'), ('636019825'), ('211281610'), ('477995900'), ('338926423'), ('123456789')
)
SELECT a.mmsi,
       substr(a.mmsi, 1, 3) AS mid,
       m.iso3, m.country_name, m.sovereign_iso3, m.is_territory
FROM ais a
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet') m
  ON m.mid = substr(a.mmsi, 1, 3)
ORDER BY a.mmsi;
```

The last MMSI returns nulls: `123` is allocated to nobody, which is what an unresolvable prefix looks like.

Resolve only real ship stations, and never multiply a row — the safe form for a large AIS table:

```sql
WITH ais(mmsi) AS (
  VALUES ('244660000'), ('002442000'), ('111244001'), ('970244123'), ('636019825')
), ships AS (
  SELECT mmsi FROM ais
  WHERE length(mmsi) = 9
    AND mmsi NOT LIKE '0%'      -- coast station (00MID) or group call (0MID)
    AND mmsi NOT LIKE '111%'    -- SAR aircraft
    AND mmsi NOT LIKE '97%'     -- AIS-SART, MOB
    AND mmsi NOT LIKE '974%'    -- EPIRB-AIS
)
SELECT s.mmsi, m.iso3, m.country_name
FROM ships s
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet') m
  ON m.mid = substr(s.mmsi, 1, 3) AND m.administrations_for_mid = 1
ORDER BY s.mmsi;
```

Count a fleet by flag state, rolling dependencies into their sovereign:

```sql
WITH ais(mmsi) AS (
  VALUES ('232001234'), ('235009876'), ('348123456'), ('319000111'), ('244660000')
)
SELECT m.sovereign_iso3, m.sovereign_name, count(*) AS vessels,
       string_agg(DISTINCT m.country_name, ', ') AS registers
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet') m ON m.mid = substr(a.mmsi, 1, 3)
GROUP BY 1, 2
ORDER BY vessels DESC, 1;
```

The open registers, by how many MIDs they hold:

```sql
SELECT iso3, country_name, max(mids_for_iso3) AS mids,
       string_agg(DISTINCT mid, ', ' ORDER BY mid) AS which
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet')
GROUP BY 1, 2
HAVING max(mids_for_iso3) >= 4
ORDER BY mids DESC, iso3;
```

Chain the two lookup tables: a vessel's broadcast flag state against the country of the UN/LOCODE it declares as
its destination, which is the shape of a "is this ship going home?" query:

```sql
WITH ais(mmsi, destination) AS (
  VALUES ('244660000', 'NLRTM'), ('636019825', 'SGSIN'), ('211281610', 'DEHAM')
)
SELECT a.mmsi, m.iso3 AS flag_iso3, a.destination,
       l.name AS destination_name, l.iso3 AS destination_iso3,
       m.iso3 = l.iso3 AS domestic_voyage
FROM ais a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet') m ON m.mid = substr(a.mmsi, 1, 3)
JOIN read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet') l ON l.locode = a.destination
ORDER BY a.mmsi;
```

## How this file was built

`tools/collections/build_mmsi-mid-flag-states.py` fetches `https://www.itu.int/gladapp/Allocation/MIDs` (the table the ITU's own
[MID page](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx) embeds in an iframe), parses the two-column HTML table, expands each row that lists several
MIDs into one row per MID, resolves the ITU administration name to ISO 3166-1 with `pycountry` plus
34 named overrides, and writes plain Parquet with DuckDB
(`COPY ... (FORMAT parquet, COMPRESSION zstd)`), ordered by `mid`.

There is no `gpio sort hilbert` step and no `tylertoo` step: both need geometry. The builder also records what
[USCG NAVCEN](https://navcen.uscg.gov/maritime-identification-digits) answers on each run — HTTP 403 this time — because the registry named NAVCEN as
the intended source and it has been refusing automated fetches.

Cross-check at build time: Wikipedia's independently maintained MID list holds 236 MIDs, all of which
appear here; this table holds 56 that Wikipedia lacks.
