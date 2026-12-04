# Marine protected areas in US waters (NOAA MPA Inventory)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work, public domain](https://www.fisheries.noaa.gov/inport/item/69506).

981 marine protected area polygons in United States waters, from the [NOAA Marine Protected Areas Inventory](https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/) — the MPA Center's catalogue of federal, state, territorial, local and tribal place-based conservation sites that meet the IUCN definition of a protected area. Each row carries NOAA's own classification: the level of protection (`protection_level`, from `No Access` to `Uniform Multiple Use`), what the site does to commercial and recreational fishing (`fishing_restrictions`), the managing agency, the legal designation, the [IUCN category](https://iucn.org/resources/publication/guidelines-applying-protected-area-management-categories), and how much of the site is marine. The join this exists for is "is this vessel inside a US marine protected area, and what is allowed there": a fishing vessel working inside a `No Take` site is a different event from the same track inside a `Uniform Multiple Use` one. Covers US jurisdiction only (45 state and territory codes, 107 distinct designations); **80 sites have no marine area at all** and are in the inventory for their coastal interface, so filter on `marine_area_percent` before treating a row as ocean. Geometry is CRS84, cut at the antimeridian, with a `noaa-mpa-inventory-subdivided.parquet` companion for point-in-polygon joins. **Public domain, and not to be used for navigation.** See the [agent guide](AGENTS.md) for the join recipes and the quirks. [MPA Inventory page](https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/) · [InPort metadata record](https://www.fisheries.noaa.gov/inport/item/69506) · [feature service](https://www.arcgis.com/home/item.html?id=eb2b36aecb004f14ac29cf0260624291) · [use constraints](https://www.fisheries.noaa.gov/inport/item/69506).

## What a row is

One row per inventory site: one designated marine protected area, with one boundary and one set
of classification attributes. 981 rows, 981 with geometry, 981 in the
tiles. The sites cover 4,067,801.2 km² in total, from 0.0008 km² to
1,508,844.3 km² (median 6.323 km²), and 3,849,074.1 km² of that is
marine by the producer's own `source_marine_area_km2`. 251 sites record a no-take
area, 768,509.5 km² between them. 362 rows are multi-part polygons, the
largest with 20740 parts.

The whole layer is 4,791,499 vertices. 48 sites carry more than 10,000 and
5 more than 100,000; the heaviest single boundary has 1,441,335. That is
why this collection publishes the `noaa-mpa-inventory-subdivided.parquet` companion described under **Files** below: it
cuts the same polygons into 66,968 parts of at most 256 vertices, so a
point-in-polygon join reads kilobytes instead of megabytes.

NOAA's own description of the inventory: "The NOAA MPA Inventory is a comprehensive catalog that
provides detailed information for existing marine protected areas in the United States. The
inventory provides geospatial boundary information (in polygon format) and classification
attributes that seek to define the conservation objectives, protection level, governance and
related management criteria for all sites in the database." ([download item](https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e))

## What is in the data

The level-of-protection class, which is the column most readers come for:

| `protection_level` | Sites | Total km² | Median km² |
|---|---:|---:|---:|
| Uniform Multiple Use | 657 | 508531.6 | 6.51 |
| No Take | 158 | 371997.2 | 3.461 |
| Zoned Multiple Use | 67 | 298131.1 | 21.728 |
| No Access | 56 | 15172.1 | 1.059 |
| Zoned w/No Take Areas | 34 | 2873956.0 | 66.214 |
| No Impact | 9 | 13.4 | 0.248 |

What each site does to fishing. Read `Restrictions Unknown` as "not recorded", not as
"unrestricted":

| `fishing_restrictions` | Sites | Total km² |
|---|---:|---:|
| Commercial and Recreational Fishing Restricted | 264 | 123653.3 |
| Commercial and Recreational Fishing Prohibited | 226 | 385660.2 |
| No Site Restrictions | 218 | 289844.5 |
| Commercial Fishing Prohibited and Recreational Fishing Restricted | 99 | 3078238.3 |
| Restrictions Unknown | 70 | 102999.1 |
| Recreational Fishing Restricted | 34 | 507.0 |
| Commercial Fishing Restricted | 33 | 5868.9 |
| Commercial Fishing Prohibited | 29 | 80987.6 |
| Commercial Fishing Restricted and Recreational Fishing Prohibited | 5 | 32.9 |
| Recreational Fishing Prohibited | 3 | 9.4 |

Who manages the sites, and under what law:

| `gov_level` | Sites | Total km² |
|---|---:|---:|
| State | 572 | 34038.8 |
| Federal | 263 | 2514113.5 |
| Partnership | 73 | 1516605.7 |
| Territorial | 62 | 3020.3 |
| Local | 11 | 23.0 |

| `managing_agency` | Sites |
|---|---:|
| California Department of Fish and Wildlife | 163 |
| U.S. Fish and Wildlife Service | 154 |
| Florida Department of Environmental Protection | 105 |
| National Park Service | 45 |
| North Carolina Department of Environment and Natural Resources | 34 |
| Florida Fish and Wildlife Conservation Commission | 32 |
| Puerto Rico Department of Natural and Environmental Resources | 30 |
| Oregon Department of Fish and Wildlife | 27 |
| NOAA National Marine Sanctuary Program; Florida Fish and Wildlife Conservation Commission | 25 |
| New Jersey Department of Environmental Protection | 22 |

| `designation` | Sites |
|---|---:|
| National Wildlife Refuge | 155 |
| State Park | 103 |
| State Marine Conservation Area | 71 |
| Wildlife Management Area | 53 |
| State Marine Reserve | 49 |
| Aquatic Preserve | 35 |
| Natural Reserve | 32 |
| National Estuarine Research Reserve | 30 |
| Natural Area Preserve | 23 |
| Sanctuary Preservation Area | 21 |
| Wildlife Area | 17 |
| Special Closure | 17 |

[IUCN management category](https://iucn.org/resources/publication/guidelines-applying-protected-area-management-categories), of which four of the seven occur here:

| `iucn_category` | Sites | Total km² |
|---|---:|---:|
| IV | 487 | 1951694.1 |
| Ia | 233 | 387245.6 |
| V | 207 | 1725889.5 |
| VI | 54 | 2972.0 |

How marine the sites are. `marine_setting` is the producer's word for it and
`marine_area_percent` the producer's number:

| `marine_setting` | Sites | of which 0% marine |
|---|---:|---:|
| Mixed | 423 | 6 |
| Marine | 374 | 26 |
| Interface | 177 | 47 |
| MIxed | 7 | 1 |

Where they are, by the `state` code:

| `state` | Sites | Total km² |
|---|---:|---:|
| FL | 215 | 34299.7 |
| CA | 197 | 48252.9 |
| WA | 64 | 14321.3 |
| NC | 44 | 2377.7 |
| PR | 37 | 3510.2 |
| OR | 32 | 336.3 |
| HI | 30 | 1880157.3 |
| VA | 28 | 300.0 |
| NJ | 26 | 1011.9 |
| NY | 26 | 4752.2 |
| CT | 22 | 242.7 |
| TX | 22 | 3673.7 |

The largest sites, which hold almost all of the area and almost all of the vertices:

| `site_name` | State | Protection level | km² | Vertices |
|---|---:|---:|---:|---:|
| Papahanaumokuakea Marine National Monument | HI | Zoned w/No Take Areas | 1508844.3 | 2,731 |
| Pacific Remote Islands Marine National Monument | PRI | Zoned w/No Take Areas | 1270494.0 | 3,777 |
| Papahanaumokuakea Marine National Monument Particularly Sensitive Sea Area | HI | No Take | 362084.2 | 172 |
| Marianas Trench Marine National Monument | PRI | Zoned Multiple Use | 247256.5 | 5,197 |
| Mariana Trench National Wildlife Refuge | PRI | Uniform Multiple Use | 204537.6 | 27 |
| Yukon Delta National Wildlife Refuge | AK | Uniform Multiple Use | 84395.4 | 1,441,335 |
| Arctic National Wildlife Refuge | AK | Uniform Multiple Use | 80324.6 | 49,242 |
| National Marine Sanctuary of American Samoa | ASM | Zoned w/No Take Areas | 35123.8 | 2,796 |

## Quirks and caveats

- **Not all of it is ocean.** 80 sites have `marine_area_percent = 0` and
  212 are 100% marine. A point-in-polygon join against the whole collection will
  match inland lakes and dry refuge land. Filter first.
- **Seasonal and conditional sites.** 17 sites are `Seasonal` rather than
  `Year-round` and 13 are `Conditional` rather than `Permanent`. This collection
  carries no dates for the season or the condition, so a vessel inside one of those sites is not
  necessarily inside a restriction.
- **Restrictions are often unrecorded.** `anchoring_restrictions` is null on
  513 sites and `vessel_restrictions` on 533 — the source writes a single
  space, which this collection reads as null. Null means the inventory does not say, not that the
  activity is allowed.
- **The producer's area and the derived area differ.** `source_area_km2` is NOAA's own figure and
  `area_km2` is measured here from the published boundary. They disagree by up to
  84.8 km², and 0 sites differ by more than 5%. Use `area_km2`
  when you want a number that matches this file's geometry, `source_area_km2` when you want
  NOAA's published figure.
- **Producer typos are kept.** `marine_setting` reads `MIxed` on seven rows, `conservation_focus`
  reads `Cultural Herittge` on three, and `protection_focus` reads `Focal` rather than
  `Focal Resource` on two. They are passed through as published; a style that matches on those
  columns has to cover both spellings.
- **Cross-database identifiers are partial.** `wdpa_id` is null on 364 sites
  (the source writes 0) and `protectedseas_id` on 6.
  `protectedseas_id` differs from `site_id` on 77 rows.
- `established_year` is null on 60 sites (the source writes 0); the recorded years
  run 1903 to 2024 across 921 sites. `info_url` is null on
  20.
- **Overlaps.** Sites overlap: a no-take zone can sit inside a larger multiple-use sanctuary and
  both are separate rows. Expect more than one row per vessel position, and take the strictest
  `protection_level` rather than the first.

## Vintage: which release this is

This collection is built from the MPA Center's **feature service**
([AGOL item](https://www.arcgis.com/home/item.html?id=eb2b36aecb004f14ac29cf0260624291), titled "NOAA Marine Protected Areas Inventory 2024"), not from the
2023 zip the inventory page offers, because the service is the newer of the two.
The zipped file geodatabase the inventory page still links, the 2023 release, holds 979 rows against this release's 981. The producer's own download item is published as `NOAA_MPA_Inventory2025.zip`
(https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e) and describes the data as "updated 2024", so the vintage of a given site is
best read from the agency's own page in `info_url`. The inventory page gives the cadence as
annual; the [InPort record](https://www.fisheries.noaa.gov/inport/item/69506) gives it as "As Needed".

`is_iucn_mpa` is true and `inventory_category` is `IUCN MPA` on every row, because the published
layer is the IUCN-MPA subset of the inventory: "NOTE that this data layer represents IUCN MPAs
only" ([download item](https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e)). Sites the MPA Center tracks that do not meet the IUCN
definition are not here.

## Accuracy and fitness

The producer's use constraint, verbatim from the [InPort record](https://www.fisheries.noaa.gov/inport/item/69506): "These data are in
the Public domain. The data are not to be used for navigation." The download item adds: "The MPA
Center shall not be held liable for improper or incorrect use of the data described and/or
contained in this database. These data and related graphics are not legal documents and are not
intended to be used as such. The information contained in these data is dynamic and may change
over time. The data are not better than the original sources from which they were derived."
([item page](https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e))

Boundaries come from each managing agency and so vary in accuracy from a surveyed legal
description to a sketch. **The controlling document is always the regulation that creates the
site, not this file.** Coordinates were requested from the service at six decimal places (about
11 cm) and are published unchanged apart from the antimeridian cut and `make_valid`.

## Where to fix the data

Errors in a boundary or a classification belong with the producer, not this mirror: the NOAA
Marine Protected Areas Center, [mpainventory@noaa.gov](mailto:mpainventory@noaa.gov), via the
[MPA Inventory page](https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/). Errors in the underlying designation belong with the managing
agency named in `managing_agency`.

## Further reading

- [NOAA MPA Inventory](https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/) — the programme page, with the classification scheme
- [InPort metadata record 69506](https://www.fisheries.noaa.gov/inport/item/69506) — NOAA's own abstract, constraints and lineage
- [MPA Inventory metadata document (PDF)](https://marineprotectedareas.noaa.gov/pdf/helpful-resources/inventory/mpa_inventory_2014_metadata.pdf) — the attribute definitions
- [IUCN protected area categories](https://iucn.org/resources/publication/guidelines-applying-protected-area-management-categories)
- [Feature service item](https://www.arcgis.com/home/item.html?id=eb2b36aecb004f14ac29cf0260624291) and [download item](https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/protected-areas.md),
  section "NOAA MPA Inventory (US)"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`noaa-mpa-inventory.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet) | 34.2 MB |
| PMTiles | [`noaa-mpa-inventory.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.pmtiles) | 425.7 MB |
| GeoParquet | [`noaa-mpa-inventory-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory-subdivided.parquet) | 39.0 MB |

Row count: 981 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| NOAA level of protection (default) | Colour by `protection_level`, darkest where least is allowed: near-black green for No Access, through No Impact and No Take, to pale green for Uniform Multiple Use. The headline reading of the inventory, and the one legend worth memorising. |
| Fishing restrictions | Colour by `fishing_restrictions` over the eight populated values: dark green where both commercial and recreational fishing are prohibited, pale green where the site restricts nothing, grey where the inventory has not recorded the answer. Grey is 'unknown', not 'unrestricted'. |
| Managing agency | The nine agencies that manage the most sites each take a swatch; the other 85 agencies in the data share the grey 'other' colour, so the legend stays readable. A co-managed site lists several agencies in one string and falls to grey. |
| Legal designation | The nine most common values of `designation` — National Wildlife Refuge, State Park, State Marine Conservation Area and so on — each take a swatch, and the remaining 100 designations share grey. Shows how much of the inventory is one federal refuge system plus California's and Florida's state networks. |
| Area of the site | Stepped green by geodesic area in square kilometres: under 1, 1-10, 10-100, 100-1,000, 1,000-10,000 and over 10,000. Separates a one-reef state reserve from the Pacific monuments, which hold almost all the area. |
| Single colour | Every site in one forest green: a plain overlay to put under a vessel track or a traffic-density raster. No legend, by design. |

## Source and license

Producer: [NOAA National Marine Protected Areas Center](https://marineprotectedareas.noaa.gov/).
Original source: [NOAA Marine Protected Areas Inventory (IUCN MPAs, feature service)](https://marineprotectedareas.noaa.gov/dataanalysis/mpainventory/).
Original files:

- [Feature service layer this collection is paged from (981 sites, Query-only, read 2026-12-04)](https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/NOAA_MPA_Inventory_2023/FeatureServer/0)
- [ArcGIS Online item for the feature service, 'NOAA Marine Protected Areas Inventory 2024'](https://www.arcgis.com/home/item.html?id=eb2b36aecb004f14ac29cf0260624291)
- [The producer's own shapefile download item, NOAA_MPA_Inventory2025.zip (79 MB), with the use constraints](https://www.arcgis.com/home/item.html?id=b63cfce03a1e4ca2b09ac1f0b0e6952e)
- [Zipped file geodatabase, 2023 release (25,921,124 bytes, Last-Modified 2023-06-22, checked 2026-12-04): the older file the inventory page links, counted at build time for the vintage note](https://marineprotectedareas.noaa.gov/media/data/NOAA_Marine_Protected_Areas_Inventory_2023.zip)
- [The 2023 release's attributes as an Excel workbook (242,862 bytes, checked 2026-12-04)](https://marineprotectedareas.noaa.gov/media/data/NOAA_Marine_Protected_Areas_Inventory_2023.xlsx)
- [MPA Inventory metadata document: the attribute and classification definitions (HTTP 200, checked 2026-12-04)](https://marineprotectedareas.noaa.gov/pdf/helpful-resources/inventory/mpa_inventory_2014_metadata.pdf)
- [InPort metadata record 69506, with the public-domain use constraint](https://www.fisheries.noaa.gov/inport/item/69506)

Mirrored release: **feature service titled 'NOAA Marine Protected Areas Inventory 2024', AGOL item modified 2026-10-22 (read 2026-12-04); the zip on the inventory page is still the 2023 release**.

License: [US Government work, public domain](https://www.fisheries.noaa.gov/inport/item/69506). InPort: 'These data are in the Public domain. The data are not to be used for navigation.' The producer's AGOL download item adds 'The MPA Center shall not be held liable for improper or incorrect use of the data... These data and related graphics are not legal documents and are not intended to be used as such.' (verified 2026-12-04 on https://www.arcgis.com/sharing/rest/content/items/b63cfce03a1e4ca2b09ac1f0b0e6952e?f=json).

Attribution: *NOAA Marine Protected Areas Center in joint effort with the US Department of the Interior, NOAA, National Ocean Service, Office of National Marine Sanctuaries*

Cite as: *NOAA National MPA Center. Marine Protected Areas (MPA) Inventory. https://www.fisheries.noaa.gov/inport/item/69506*

Changes from the source: paged from the producer's feature service to GeoJSON in EPSG:4326 at six decimal places, converted to GeoParquet 2.0 and PMTiles, columns renamed to snake_case, whitespace trimmed, the source's `0` sentinels in Estab_Yr and WDPA_Cd read as null, polygons passed through shapely.make_valid and cut at the antimeridian, and a `-subdivided` companion added. The producer's FID, Longitude, Latitude, VxCount, SHAPE_Leng, Shape__Area and Shape__Length columns are replaced by columns derived here from the published geometry (see the README). Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
