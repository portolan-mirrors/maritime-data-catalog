# Offshore oil and gas installations in European seas (EMODnet Human Activities)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

1,617 offshore oil and gas installations in European seas, from the [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities) dataset `EMODnet_HA_OG_OffshoreInstallations_20240216` harmonized by Cogea Srl from national regulators and the OSPAR Commission. One point per installation: fixed and floating platforms, subsea templates and manifolds, terminals and mooring buoys, with `current_status`, `operator`, `primary_production`, water depth and distance to coast. 1,319 rows are Operational. Coverage is European only, over 14 countries, and it is strongest in the North Sea and the Norwegian shelf. Use it to answer whether a vessel position is near an offshore installation, and to label the kind of installation. See the [dataset record](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ddbe3597-4e3f-4e74-8d31-947c4efef2e9) for the producer's own description and attribute list, and the [agent guide](AGENTS.md) for join keys, caveats and tested queries. License: [Creative Commons CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## What a row is

One row per feature of the WFS layer `emodnet:platforms`, which the service titles "Offshore
Installations". A row is one installation: a platform, a subsea structure, a terminal or a mooring
buoy. All 1,617 rows carry a point geometry, 1,617 of them reach the
finest tile zoom z12, and the z0 tile holds 994.

`name` has 1,613 distinct values over 1,617 rows, so a few names repeat.
`platform_id` is the national source's own id and is present on 1,598 rows with
1,595 distinct values. Neither is a safe key on its own; see
[AGENTS.md](AGENTS.md).

## Coverage and completeness

| `country` | Rows |
|---|---:|
| Norway | 722 |
| United Kingdom | 391 |
| Netherlands | 252 |
| Italy | 140 |
| Denmark | 67 |
| Croatia | 19 |
| Ireland | 7 |
| Russia | 5 |
| Spain | 5 |
| Germany | 3 |
| Ukraine | 3 |
| Bulgaria | 1 |
| Lybia | 1 |
| Poland | 1 |

The record names the national sources behind each country: OSPAR for Germany, Ireland and Atlantic
Spain, the Italian Ministry of Economic Development for Italy, the Danish Energy Agency for
Denmark, TNO for the Netherlands, the Croatian Hydrocarbon Agency for Croatia, the Norwegian
Petroleum Directorate for Norway, the Oil and Gas Authority for the United Kingdom, MarineTraffic
and HELCOM for Polish and Russian installations in the Baltic, and MarineTraffic for Bulgarian,
Russian and Ukrainian installations in the Black Sea and Spanish installations in the
Mediterranean. Coverage therefore varies in kind as well as in density: a MarineTraffic-sourced
country has far less attribute detail than a regulator-sourced one.

There is no coverage outside European seas. For the United States Gulf of Mexico, use the
BOEM and BSEE platform data in this catalog's `infrastructure` group instead.

Attribute fill rates, counted in this release: `platform_id` 1,598, `category` 1,299,
`function` 1,398, `operator` 1,527, `location_blocks` 907,
`weight_sub_t` 416, `weight_top_t` 300, `valid_from` 1,243,
`remarks` 1,143, out of 1,617 rows. Two attributes the record lists, `production_start`
and `valid_to`, are empty in every row of this release, so this mirror leaves them out rather than
shipping two all-null columns.

## Status, structure and product

| `current_status` | Rows | Share |
|---|---:|---:|
| Operational | 1,319 | 81.6% |
| Decommissioned | 128 | 7.9% |
| Closed down | 91 | 5.6% |
| Under construction | 77 | 4.8% |
| Removed | 2 | 0.1% |

`category` holds two mixed vocabularies, so this catalog adds `structure_class` to group them.
The mapping, with the row count of each source value:

| Source `category` | `structure_class` | Rows |
|---|---:|---:|
| Fixed steel | fixed platform | 446 |
| Subsea steel | subsea | 400 |
| PLATFORM | platform, kind not stated | 288 |
| BUOY | buoy or mooring | 56 |
| Floating steel | floating platform | 24 |
| Other | other | 21 |
| FPSO | floating platform | 18 |
| TERMINAL | terminal | 18 |
| Gravity-based concrete | fixed platform | 14 |
| OTHER SURFACE | other | 4 |
| MONITOR BUOY | buoy or mooring | 3 |
| Floating concrete | floating platform | 2 |
| FSO | floating platform | 2 |
| SBM | buoy or mooring | 2 |
| Others | other | 1 |
| (null) | not stated | 318 |

| `primary_production` | Rows |
|---|---:|
| Natural Gas | 421 |
| Crude Oil | 404 |
| Condensate | 2 |
| (none published) | 790 |

`function` is free text with 296 distinct values, and `operator` has
91, because EMODnet's harmonization reduced neither to a code list. The six
commonest operators:

| `operator` | Rows |
|---|---:|
| Equinor Energy AS | 409 |
| ENI | 119 |
| PERENCO OIL & GAS | 69 |
| Aker BP ASA | 68 |
| ConocoPhillips Skandinavia AS | 61 |
| Mærsk | 54 |

Water depth runs from 2.0 to 1,315.0 m among the rows that state one
(median 115.0 m). 529 rows carry 0, which means the source gave no
depth. Distance to coast runs from 55 m to 285.1 km
(median 100.1 km). `valid_from` runs from 1964-01-01 to 2052-01-01.

## Quirks and unfit uses

- **`water_depth_m` = 0 means "not stated".** 529 rows carry it. Filter
  `water_depth_m > 0` before you average or band it.
- **Not a navigation product.** These are harmonized regulator extracts of varying vintage, not a
  survey. Do not use them for safety-zone or anti-collision work. Read the national notices to
  mariners for that.
- **One vintage for the whole layer.** The dataset was revised on 2024-02-16 and EMODnet refreshes
  it about once a year, so a recently installed platform may be missing and a recently removed one
  may still be present.
- **Mixed vocabularies.** `category`, `function`, `current_status` and `operator` keep each national
  source's own words. Group them before you count.
- **No stable id.** `installation_id` is the WFS feature id of this release.
- A handful of rows share a `name`, and `platform_id` is null on 19 rows.

## Fixing the data

EMODnet harmonizes data its national sources own. Its record says "Validation and quality assurance
remain up to primary data sources, while harmonization is carried out by Cogea". Report an error
through the [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities), not against this mirror.

## Further reading

- [EMODnet dataset record for offshore installations](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ddbe3597-4e3f-4e74-8d31-947c4efef2e9) (the producer's metadata, attribute
  list, lineage and license)
- [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities)
- [WFS GetCapabilities](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities) and the download this build uses:
  [`emodnet:platforms` as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:platforms&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [Creative Commons CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- This catalog's research dossier:
  [docs/research/traffic-infrastructure.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "EMODnet Human Activities"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`emodnet-oil-gas-installations.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet) | 0.1 MB |
| PMTiles | [`emodnet-oil-gas-installations.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.pmtiles) | 1.9 MB |

Row count: 1,617 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Structure class (default) | Colour by `structure_class`, this catalog's grouping of EMODnet's `category`: rust fixed platform, mid orange platform of unstated kind, light orange floating platform, near-black subsea structure, ochre buoy or mooring, brick red terminal, warm grey other, pale grey not stated. A third of the rows are subsea structures, so the near-black class is the one to look for. |
| Current status | Colour by `current_status`: rust Operational, mid orange Under construction, ochre Closed down, near-black Decommissioned, pale grey Removed. The three end-of-life values come from different national vocabularies and are not ranked. |
| Country | Colour by `country`, for the eight countries with the most installations; every other country is a single grey 'other' branch. Norway and the United Kingdom together hold most of the rows. |
| Primary production | Colour by `primary_production`: mid orange Natural Gas, near-black Crude Oil, ochre Condensate. About half the rows publish no product and fall to pale grey, so read the grey as unknown, not as dry. |
| Plain overlay | One rust colour for every installation. Use it as a backdrop under a vessel track or a density raster. It carries no legend, because the colour is constant. |

## Source and license

Producer: [Cogea / EMODnet](https://emodnet.ec.europa.eu/en/human-activities).
Original source: [EMODnet Human Activities, Oil and Gas, Offshore Installations](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ddbe3597-4e3f-4e74-8d31-947c4efef2e9).
Original files:

- [WFS layer emodnet:platforms, "Offshore Installations", as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:platforms&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [EMODnet's own shapefile download (EMODnet_HA_OG_Offshore_Installations_20240216.zip)](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/ddbe3597-4e3f-4e74-8d31-947c4efef2e9/attachments/EMODnet_HA_OG_Offshore_Installations_20240216.zip)
- [EMODnet Human Activities WFS GetCapabilities (layer titles and abstracts)](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities)

Mirrored release: **2024-02-16 revision, dataset EMODnet_HA_OG_OffshoreInstallations_20240216 (annual)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Verified 2026-12-03 on record ddbe3597-4e3f-4e74-8d31-947c4efef2e9, found by CSW title search: gmd:otherConstraints reads "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/" and "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is Cogea Srl." Access constraint otherRestrictions.

Attribution: *EMODnet Human Activities, Cogea Srl and national sources (OSPAR, NPD, NSTA, TNO, DEA, MISE, CHA, HELCOM, MarineTraffic), CC BY 4.0*

Cite as: *EMODnet Human Activities, Oil and Gas, Offshore Installations (EMODnet_HA_OG_OffshoreInstallations_20240216), Cogea Srl.*

Changes from the source: conversion to GeoParquet 2.0 and PMTiles, geometry through ST_MakeValid, snake_case column names, `country_iso3` and `structure_class` added, `valid_from` parsed from the source's YYYYMMDD string into a date, and the two attributes `production_start` and `valid_to` left out because the WFS serves them empty in every row. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
