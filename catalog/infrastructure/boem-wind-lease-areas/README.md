# Offshore wind lease areas, US Outer Continental Shelf (BOEM)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [U.S. Government Work (public domain)](https://www.usa.gov/publicdomain/label/1.0/).

52 polygons covering the active offshore wind leases on the United States Outer Continental Shelf, as [BOEM's Offshore Wind Lease Outlines](https://www.arcgis.com/home/item.html?id=709831444a234968966667d84bcc0357) feature service publishes them: 45 lease numbers held by 43 lessees, 14,499 km2 in all, from 2012-12-01 to 2024-12-16. A row is a commercial lease, a research lease, or the export-cable easement that serves one: BOEM dissolves a lease's blocks into one outline but keeps the easement separate, so a lease number can appear more than once. Attributes are the lessee, the lease date and term, the state, the protraction diagram, the planned project names, and links to the lease document and the project's Federal Permitting Dashboard page. Coverage is the Atlantic, the Pacific (5 lease areas off California) and the Gulf of Mexico (1, which BOEM labels `Louisanna/Texas`). **Lease outlines only.** BOEM also publishes wind planning areas and wind energy areas; those are proposals, and since the January 2025 withdrawal of unleased OCS areas from wind leasing (recited in BOEM's [rescission of its leasing schedule](https://www.federalregister.gov/documents/2025/08/05/2025-14805/rescission-of-renewable-energy-leasing-schedule)) they no longer indicate where leasing will happen next. A companion `-subdivided` GeoParquet cuts the polygons into parts of at most 256 vertices for fast point-in-polygon joins. US Government work, [public domain](https://www.usa.gov/publicdomain/label/1.0/). Not for navigation. See the [agent guide](AGENTS.md) for the join keys and a tested vessel-position recipe.

BOEM describes the layer itself as: "These data are an outline version of offshore wind leases managed by the Bureau of Ocean Energy Management (BOEM). Active offshore wind leasing areas within the U.S. Outer Continental Shelf (OCS) waters include commercial, research, and right of way lease areas. Leases are considered provisional after auction and prior to signatures from BOEM and the Lessee. All blocks for each lease have been dissolved by Lease Number to create outline polygons of active wind leases managed by BOEM. Easement sections are not dissolved into the lease but are considered part of the lease agreement."

## What a row is

One polygon per **lease area**: 52 rows covering 45 lease
numbers, 52 with geometry, all 52 in the tiles. `lease_number`
is **not** unique, because a lease and its export-cable easement are separate
rows with the same number; `lease_area_id` is this catalog's unique row key, and
it is derived, because BOEM publishes no per-polygon identifier and `OBJECTID` is
renumbered whenever the layer is republished.

32 rows name a planned project, and 20 link to a
[Federal Permitting Dashboard](https://www.permits.performance.gov/) page.

## Coverage, vintage and what is missing

- **Leases, not plans.** This collection carries lease outlines only. BOEM's
  [Renewable Energy GIS Data page](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data) also offers wind planning areas,
  wind energy areas and marine hydrokinetic planning areas. Those are proposals;
  a January 2025 withdrawal of unleased OCS areas from wind leasing, recited in
  BOEM's own [rescission of the renewable energy leasing schedule](https://www.federalregister.gov/documents/2025/08/05/2025-14805/rescission-of-renewable-energy-leasing-schedule)
  (published 2025-08-05, effective 2025-09-04), means they no longer indicate
  where leasing will happen next. A lease is a property interest that stands
  whatever the leasing schedule does.
- **Federal waters only.** BOEM's service description for the companion layer is
  explicit: "State leases are managed by individual state leasing authorities",
  so a state-water wind lease is not here.
- **Provisional leases are included.** BOEM: "Leases are considered provisional
  after auction and prior to signatures from BOEM and the Lessee."
- **Vintage.** The ArcGIS Online item was last modified
  2026-04-03; the newest lease date in this release is
  2024-12-16. BOEM states no update cadence for the service. The
  shapefile and geodatabase downloads on the
  [GIS data page](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data) and the
  [shapefiles page](https://www.boem.gov/renewable-energy/boem-renewable-energy-shapefiles) lag the service, which is why this
  collection is built from the service.
- **Attribute gaps.** 5 rows have no `acres`,
  1 no parsable lease date, 1 no lease term.
  `area_km2` is computed from the geometry and is never null.
- **BOEM's own values are untidy, and are reproduced as published.** The `state`
  column has 15 spellings for 14 states,
  including the misspellings `Massachussets` and `Louisanna/Texas`;
  `project_easement` carries both `TBD` and the typo `TDB`. This catalog adds
  normalised `state_code` rather than editing the producer's text.

## Lease types

| Type | Rows | km2 |
|---|---:|---:|
| Commercial | 44 | 14,316 |
| Easement | 7 | 122 |
| Research | 1 | 61 |

## Where the leases are

| Code | BOEM's own label(s) | Rows | km2 |
|---|---|---:|---:|
| `MA` | Massachussets / Massachusetts | 12 | 4,232 |
| `NY-NJ` | NY/NJ | 6 | 1,976 |
| `CA` | CA | 5 | 1,511 |
| `NJ` | New Jersey | 7 | 1,420 |
| `VA` | Virginia | 4 | 1,183 |
| `NC` | North Carolina | 4 | 941 |
| `RI-MA` | Rhode Island / Massachusetts | 3 | 840 |
| `ME` | Maine | 2 | 457 |
| `LA-TX` | Louisanna/Texas | 1 | 415 |
| `DE-MD` | Delaware/Maryland | 1 | 412 |
| `NY` | New York | 3 | 398 |
| `DE` | Delaware | 2 | 391 |
| `MD` | Maryland | 1 | 323 |
| `RI` | Rhode Island | 1 | 1 |

## When they were issued

| Year | Lease areas |
|---|---:|
| 2012 | 2 |
| 2013 | 6 |
| 2014 | 2 |
| 2015 | 6 |
| 2016 | 6 |
| 2017 | 2 |
| 2019 | 3 |
| 2021 | 1 |
| 2022 | 8 |
| 2023 | 6 |
| 2024 | 9 |

## Largest lessees by area

| Lessee (as BOEM writes it) | Rows | km2 |
|---|---:|---:|
| Avangrid Renewables, LLC | 2 | 905 |
| Invenergy NE Offshore Wind, LLC | 2 | 873 |
| Virginia Electric and Power Co | 1 | 715 |
| Bay State Wind LLC | 1 | 586 |
| Vineyard Northeast LLC | 1 | 536 |
| Beacon Wind LLC | 1 | 521 |
| SouthCoast Wind Energy LLC | 1 | 516 |
| Community Offshore Wind, LLC | 1 | 510 |

## BOEM's acreage against the geometry

Where the two disagree most. `acres` is BOEM's recorded figure; the third column
is the geodesic area of the polygon, the fourth is `acres` converted to km2.

| `lease_area_id` | `acres` | km2 from geometry | km2 from `acres` |
|---|---:|---:|---:|
| `OCS-A 0517-easement` | 2,723 | 17 | 11 |
| `OCS-A 0557-commercial` | 101,443 | 412 | 411 |
| `OCS-A 0558-commercial` | 176,505 | 715 | 714 |
| `OCS-A 0568-commercial` | 124,897 | 506 | 505 |
| `OCS-A 0567-commercial` | 117,780 | 477 | 477 |

## Areas range widely

0.9 to 715 km2, median 314. The
smallest rows are easement corridors and the largest are multi-block commercial
leases.

## The subdivided companion

The polygons carry 207,497 vertices between them, and
197,057 of those are in a single export-cable easement - a digitised
corridor rather than a block outline. A point-in-polygon probe against the main
file therefore reads that whole geometry. `boem-wind-lease-areas-subdivided.parquet` holds the same
areas cut into 1,326 parts of at most 256 vertices with the
key columns repeated, so an AIS join reads kilobytes instead. Group by
`lease_area_id` to get back to one row per lease area.

## Fixing the data

Lease attributes and boundaries belong to BOEM's Office of Renewable Energy
Programs; corrections go to BOEM through the
[Renewable Energy GIS Data page](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data), not to this mirror.

## Further reading

- [BOEM Renewable Energy GIS Data](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data) - the publisher's data page
- [Offshore Wind Lease Outlines](https://www.arcgis.com/home/item.html?id=709831444a234968966667d84bcc0357) - the ArcGIS Online item, with BOEM's license statement
- [The feature service](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer) and [its layer schema](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer/8?f=json) - what this collection was built from
- [Offshore Wind Leases (block level)](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Leases__BOEM_/FeatureServer) - BOEM's undissolved blocks and sub-blocks, joinable on `lease_number`
- [BOEM renewable energy shapefiles](https://www.boem.gov/renewable-energy/boem-renewable-energy-shapefiles) - the file downloads, which lag the service
- [Rescission of Renewable Energy Leasing Schedule](https://www.federalregister.gov/documents/2025/08/05/2025-14805/rescission-of-renewable-energy-leasing-schedule) - the rule that recites the January 2025 withdrawal
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 5, which proposed this collection
- Related here: [`infrastructure/boem-gom-platforms`](../boem-gom-platforms/README.md)
  and [`infrastructure/boem-gom-pipelines`](../boem-gom-pipelines/README.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`boem-wind-lease-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet) | 2.3 MB |
| PMTiles | [`boem-wind-lease-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.pmtiles) | 0.5 MB |
| GeoParquet | [`boem-wind-lease-areas-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas-subdivided.parquet) | 2.4 MB |

Row count: 52 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Lease type (default) | Rust for commercial leases, blue for the export-cable easements that serve them, yellow for the research lease. The easements are the long thin polygons running shoreward; BOEM keeps them as separate rows that share the lease number. |
| Lessee | Colour by lessee, for the 10 companies holding the most rows in this release: Ocean Wind LLC, Vineyard Wind 1 LLC, Avangrid Renewables, LLC, Invenergy NE Offshore Wind, LLC, South Fork Wind, LLC, Sunrise Wind, LLC, Virginia Department of Energy, Atlantic Shores Offshore Wind (ASOW) Project 1, LLC, Atlantic Shores Offshore Wind (ASOW) Project 2, LLC, Atlantic Shores Offshore Wind Bight, LLC. The other 33 lessees share the grey fallback. `company` is the legal entity on the lease, so a project can change colour when it changes owner. |
| State the lease is off | Colour by the state a lease lies off, normalised to USPS codes: MA, NJ, NY-NJ, CA, NC, VA, NY, RI-MA, DE, ME, DE-MD, LA-TX, MD, RI. Hyphenated codes are leases BOEM records against two states. BOEM's own `state` column has 15 spellings for these 14 codes, including two misspellings, which is why the style uses the normalised column. |
| Lease area | Pale-to-dark rust steps by geodesic area: under 50 km2, 50-149, 150-299, 300-499, 500-699, and 700 km2 and over. Computed from the geometry rather than read from BOEM's `ACRES`, which is null on several rows. |
| When the lease was issued | Pale-to-dark rust steps by the year of issue: before 2015, 2015-2018, 2019-2021, 2022-2023, and 2024 onward. Rows with no published lease date take the palest colour. |
| Every lease area, one colour | A single rust fill for every lease and easement, for use as a reference layer under vessel tracks. No legend, by design. |

## Source and license

Producer: [Bureau of Ocean Energy Management](https://www.boem.gov/).
Original source: [BOEM Renewable Energy: wind lease outlines and active wind leases](https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data).
Original files:

- [Wind Lease Outlines FeatureServer](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer)
- [Active Wind Leases FeatureServer](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Leases__BOEM_/FeatureServer)
- [BOEM renewable energy shapefiles page (file downloads, which lag the feature service)](https://www.boem.gov/renewable-energy/boem-renewable-energy-shapefiles)
- [Offshore Wind Lease Outlines, ArcGIS Online item (BOEM's own license statement and modification date)](https://www.arcgis.com/home/item.html?id=709831444a234968966667d84bcc0357)
- [Layer 8 schema, with the field aliases used as this collection's column documentation](https://services7.arcgis.com/G5Ma95RzqJRPKsWL/ArcGIS/rest/services/Wind_Lease_Boundaries__BOEM_/FeatureServer/8?f=json)

Mirrored release: **built from the live feature service on 2026-12-03 (52 features); the ArcGIS Online item was last modified 2026-04-03 and the newest lease date in the release is 2024-12-16. CORRECTED: the registry's "last file update 2025-02-05" is the date BOEM's GIS page gives for the Renewable Energy Leases and Planning Areas *file* downloads, which lag the service; BOEM states no cadence for the service itself**.

License: [U.S. Government Work (public domain)](https://www.usa.gov/publicdomain/label/1.0/). CORRECTED 2026-12-03: the license is attested, not inferred. The ArcGIS Online item behind the feature service (https://www.arcgis.com/home/item.html?id=709831444a234968966667d84bcc0357) carries licenseInfo "https://www.usa.gov/publicdomain/label/1.0/" - the U.S. Government Works public-domain label - and accessInformation "Bureau of Ocean Energy Management (BOEM), Office of Renewable Energy Programs (OREP)". The registry previously pointed license_url at the GIS data page, which states no terms. Not for navigation.

Attribution: *Bureau of Ocean Energy Management (BOEM), Renewable Energy GIS Data*

Cite as: *Bureau of Ocean Energy Management. Renewable Energy GIS Data: Wind Lease Outlines. https://www.boem.gov/renewable-energy/mapping-and-data/renewable-energy-gis-data. Retrieved <date>.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
