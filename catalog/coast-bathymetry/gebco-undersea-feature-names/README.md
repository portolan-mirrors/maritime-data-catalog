# GEBCO undersea feature names (SCUFN gazetteer)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [No formal license; citation required (same caveat as gebco-2025-grid)](https://www.gebco.net/data-products/undersea-feature-names).

The [IHO-IOC GEBCO Gazetteer of Undersea Feature Names](https://www.gebco.net/data-products/undersea-feature-names) (SCUFN): 2,645 named seafloor features (seamounts, banks, canyons, basins, ridges and more) as points, maintained by the GEBCO Sub-Committee on Undersea Feature Names and hosted as an ArcGIS FeatureServer by the [IHO Data Centre for Digital Bathymetry](https://www.ncei.noaa.gov/products/iho-data-center-digital-bathymetry) (NOAA NCEI). Each row carries the gazetteer's own `name` and `type` text; this catalog adds a normalised `feature_class` and a flag for features mapped with more than one point. Use it to name the seafloor feature nearest a vessel position (a nearest-feature join, not point-in-polygon) when no maritime zone, port or protected area applies. Read the [AGENTS.md](AGENTS.md) guide for the nearest-feature recipe.

## What a row is

One named undersea feature from the gazetteer, as a point (or, for 83 of the 2,645 rows,
a MultiPoint of up to 12 points mapping one name to several charted peaks or low points in a
chain). The file keeps all 2,645 rows the FeatureServer returned on retrieval.

The GEBCO [dataset page](https://www.gebco.net/data-products/undersea-feature-names) describes the gazetteer as maintained by the "GEBCO Sub-Committee on
Undersea Feature Names (SCUFN)", which reviews and ratifies name proposals; the page does not state how
complete seafloor coverage is, so treat the gazetteer as a register of *named* features, not an inventory
of every seamount, bank or canyon on the seafloor. Most of the ocean floor has no feature here at all.

## Feature type and the derived feature_class

`type` is the gazetteer's own free-text generic term, with 59 distinct values. The
[dataset page](https://www.gebco.net/data-products/undersea-feature-names) calls this a "generic feature type" and names IHO Publication B-6,
*Standardization of Undersea Feature Names*, as the source of the standard vocabulary, but does not publish
that vocabulary on the page itself, so this collection does not attempt to map `type` onto it.

`feature_class` folds 13 plural or spacing variants onto the singular form already
used elsewhere in the column (for example `seamounts` to `seamount`), leaving 48 distinct
classes. The 15 most common:

| `feature_class` | Rows |
|---|---:|
| `seamount` | 1,022 |
| `bank` | 351 |
| `canyon` | 192 |
| `basin` | 177 |
| `guyot` | 127 |
| `knoll` | 104 |
| `hill` | 92 |
| `ridge` | 90 |
| `reef` | 61 |
| `rise` | 48 |
| `trough` | 45 |
| `plateau` | 43 |
| `abyssal plain` | 36 |
| `valley` | 30 |
| `escarpment` | 20 |

## Multi-point features

2,562 rows (96.9%) carry exactly one point. 83 rows carry
2 to 12 points under one name, most often a chain of seamounts, knolls or hills charted as
several peaks. `point_count` and `is_multi_point` are derived from the geometry at build time.

## Quirks

- `name` repeats on 187 row(s): the gazetteer can carry the same name for more than one
  feature (for example a name used in two oceans).
- `feature_id` is unique on every row (0 repeats) and is this collection's key.
- Positions come from SCUFN's own gazetteer entries, at whatever precision the original name proposal
  used; treat as approximate, not survey-grade.
- The license position is unresolved: GEBCO requires the citation below but states no formal license
  on this page or on [NCEI's hosting page](https://www.ncei.noaa.gov/products/iho-data-center-digital-bathymetry).
  Treat this collection the same as `coast-bathymetry/gebco-2025-grid`,
  whose grid-licence caveat is the same open question.

## Fixing the data

Name proposals and corrections go through SCUFN's own process, described on the
[dataset page](https://www.gebco.net/data-products/undersea-feature-names). Do not file data corrections against this mirror.

## Further reading

- [GEBCO Gazetteer of Undersea Feature Names](https://www.gebco.net/data-products/undersea-feature-names) (citation requirement, SCUFN process)
- [Undersea Features FeatureServer](https://services2.arcgis.com/C8EMgrsFcRFL6LrL/ArcGIS/rest/services/Undersea_Features/FeatureServer) (the live service this collection mirrors)
- This catalog's [coast-bathymetry dossier](../../../docs/research/coast-bathymetry.md) and
  [gap analysis](../../../docs/research/gap-analysis.md), section 1 item 8

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`gebco-undersea-feature-names.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet) | 0.1 MB |
| PMTiles | [`gebco-undersea-feature-names.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.pmtiles) | 1.9 MB |

Row count: 2,645 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Feature type (generic term) (default) | Cyan-family points by `feature_class`, the dataset's own `TYPE` text normalised for plural and spacing variants: dark teal for the 7 most common classes (seamount, bank, canyon, basin, knoll, guyot, ridge, measured at build time), pale grey for the other 39 rarer classes (trench, caldera, mud volcano and more). GEBCO calls `TYPE` a 'generic feature type' and points to IHO Publication B-6 for the standard vocabulary; this collection keeps the producer's own text rather than remapping it. |
| Single-point vs multi-point features | Teal points are named features mapped with a single charted position. Orange points are named features whose FeatureServer geometry carries more than one point (most often a seamount or knoll chain mapped with several peaks under one name). |
| Every named feature (monochrome) | Every row in one cyan colour: a plain locator layer for 'is there a named seafloor feature here', with no classification. |

## Source and license

Producer: [IHO-IOC GEBCO Sub-Committee on Undersea Feature Names (SCUFN)](https://www.gebco.net/data-products/undersea-feature-names).
Original source: [IHO-IOC GEBCO Gazetteer of Undersea Feature Names (SCUFN)](https://www.gebco.net/data-products/undersea-feature-names).
Original files:

- [Undersea Features FeatureServer (2,645 features; verified live 2026-12-03)](https://services2.arcgis.com/C8EMgrsFcRFL6LrL/ArcGIS/rest/services/Undersea_Features/FeatureServer)

Mirrored release: **continuously maintained by SCUFN; use retrieval date**.

License: [No formal license; citation required (same caveat as gebco-2025-grid)](https://www.gebco.net/data-products/undersea-feature-names). No license statement found on the GEBCO or IHO DCDB/NOAA NCEI pages; the stated requirement is a citation: "IHO-IOC GEBCO Gazetteer of Undersea Feature Names, www.gebco.net" (UNVERIFIED, from secondary reading 2026-12-03). Classed `open` with the same unresolved terms caveat gebco-2025-grid already carries; reconcile both before release.

Attribution: *IHO-IOC GEBCO Gazetteer of Undersea Feature Names, www.gebco.net*

Cite as: *IHO-IOC GEBCO Gazetteer of Undersea Feature Names, www.gebco.net. Retrieved <date>.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
