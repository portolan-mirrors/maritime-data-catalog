# Marine and coastal Natura 2000 sites (EEA, end 2024)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

4,418 [Natura 2000](https://ec.europa.eu/environment/nature/natura2000/index_en.htm) sites with a marine area or lying within a kilometre of the coast, across 22 EU Member States: the marine and coastal subset of the European Environment Agency's end-2024 release. Natura 2000 is the EU's protected-area network: Special Protection Areas designated under the [Birds Directive](http://ec.europa.eu/environment/nature/legislation/birdsdirective/index_en.htm) and Sites of Community Importance and Special Areas of Conservation under the [Habitats Directive](http://ec.europa.eu/environment/nature/legislation/habitatsdirective/index_en.htm). Each row carries the site code the rest of the Natura 2000 world joins on (`site_code`), the site type (`site_type`, A/B/C, decoded), the Member State, the share of the site that is sea (`marine_area_percent`) and the designation dates. The join this exists for is "is this vessel inside a European protected site, under which directive, and how much of that site is actually sea". 1,617 sites have no marine area at all and are included for their coastline proximity, so a match should be filtered on `marine_area_percent` before it is treated as an at-sea event. The collection carries no information on what any site permits, because Natura 2000 measures are national and are not in this dataset. Geometry is CRS84, with a `eea-natura2000-marine-subdivided.parquet` companion for point-in-polygon joins. See the [agent guide](AGENTS.md) for the recipes and the quirks. [EMODnet metadata record](https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/ac911c34-1692-4642-a031-87bcb5822158) · [EEA Datahub](https://www.eea.europa.eu/en/datahub) · [Natura 2000 viewer](https://natura2000.eea.europa.eu/) · [licence](https://creativecommons.org/licenses/by/4.0/).

## What a row is

One row per Natura 2000 site in the marine and coastal subset: one site code, one boundary, one
set of reported attributes. 4,418 rows, 4,418 with geometry, 4,418 in the
tiles. They cover 817,500.0 km² in total, from 0.0002 km² to
71,968.5 km² (median 7.148 km²), of which about 683,897.8 km² is
sea by the EEA's own `marine_area_percent`. 1,220 rows are multi-part polygons, the
largest with 3994 parts.

The whole layer is 23,114,807 vertices, because these are coastline-following boundaries:
371 sites carry more than 10,000 and the heaviest 1,945,166. That is why
this collection publishes the `eea-natura2000-marine-subdivided.parquet` companion described under Files: it cuts the
same polygons into 215,177 parts of at most 256 vertices, so a
point-in-polygon join reads kilobytes instead of megabytes.

## Where this release comes from, and why not from the EEA directly

The spatial data is the EEA's. This mirror reads it through [EMODnet Human
Activities](https://emodnet.ec.europa.eu/), which republishes the EEA release as a
marine-and-coastal subset with the EEA's marine-area percentage and its own coastline
calculation attached. The EMODnet metadata record identifies the release as `EMODnet_HA_Environment_Natura2000_end2024_20260206`,
the EEA's end-2024 release, processed by Cogea on 2026-02-06
([metadata record](https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/ac911c34-1692-4642-a031-87bcb5822158)).

The EEA's own download hosts, `sdi.eea.europa.eu` and `discomap.eea.europa.eu`, returned
HTTP 503 with a "Temporary disruption
to European Environment Agency online services" page for every request on both 2026-12-03 and
2026-12-04, including the dataset's catalogue record and the `webdav/datastore/public` file paths.
The EEA's `www` host was up but its Datahub item pages read their metadata from the failing host.
When the EEA services return, this collection should be rebuilt from the EEA release directly and
the two row counts compared; until then the EMODnet republication is the only readable copy, and
it carries the marine filter this collection needs anyway.

EMODnet's abstract for the layer: "The dataset on Natura 2000 sites was created in 2014 by Cogea
for the European Marine Observation and Data Network. It is entirely based on spatial data from
the European Environmental Agency (EEA), plus selected EEA tabular data added as feature
attributes, as well as the Cogea's calculation of marine and coastal location of features."
([metadata record](https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/ac911c34-1692-4642-a031-87bcb5822158))

## What the marine filter is

This is the producer's own definition, quoted from the record's lineage statement: "Marine and
coastal areas are (i) the ones with a marine area percentage higher than 0 (as reported by the
EEA) and (ii) the ones that, ev[en if not identified as marine by the EEA], intersect the
coastline or that are within a distance of 1 km from the coastline (using a 1 km inner buffer),
as by Cogea's calculation. In both cases the COAST_MAR field value=1." The coastline is the
[EEA coastline for analysis](https://www.eea.europa.eu/data-and-maps/data/eea-coastline-for-analysis-2) for continental areas and Eurostat GISCO country
boundaries for the overseas entities.

`is_marine_or_coastal` is true on all 4,418 rows, since it is the producer's own
selection filter. The informative column is `marine_area_percent`:

| `marine_area_percent` | Sites | Total km² |
|---|---:|---:|
| 0 (coastal only) | 1,617 | 74309.3 |
| 1-9 | 515 | 20501.5 |
| 10-49 | 517 | 31934.9 |
| 50-89 | 665 | 55268.8 |
| 90-99 | 402 | 102300.8 |
| 100 | 702 | 533184.8 |

1,617 sites are at 0%: dunes, lagoon shores, coastal heath and cliff-top bird
sites that the EEA does not count as marine at all. 702 sites are wholly marine.
This collection does not clip any site to the coastline, so a coastal site's polygon includes
its land.

## What is in the data

By site type, which is also the directive the site is designated under:

| `site_type` | `site_type_desc` | Sites | Total km² | Median km² |
|---|---:|---:|---:|---:|
| B | SCI (Special Conservation Interest) | 3,068 | 422989.3 | 4.16 |
| A | SPA (Special Protection Areas) | 864 | 331372.3 | 41.52 |
| C | Both SPA and SCI | 486 | 63138.4 | 10.36 |

By Member State. The "marine km²" column is the area weighted by `marine_area_percent`, so it is
an estimate from the producer's percentage rather than a measured sea area:

| `country_code` | Country | `iso3` | Sites | Total km² | Marine km² (est.) |
|---|---:|---:|---:|---:|---:|
| SE | Sweden | SWE | 804 | 25576.4 | 20781.2 |
| IT | Italy | ITA | 614 | 38986.8 | 24297.7 |
| ES | Spain | ESP | 548 | 186185.1 | 171621.2 |
| HR | Croatia | HRV | 372 | 22716.4 | 6080.4 |
| FR | France | FRA | 328 | 238071.0 | 225942.5 |
| IE | Ireland | IRL | 297 | 17933.8 | 11697.9 |
| FI | Finland | FIN | 282 | 11099.5 | 9787.3 |
| GR | Greece | GRC | 266 | 43592.8 | 24075.6 |
| DK | Denmark | DNK | 229 | 38320.0 | 32928.2 |
| DE | Germany | DEU | 157 | 44914.1 | 40656.8 |
| EE | Estonia | EST | 126 | 11834.9 | 9403.8 |
| PT | Portugal | PRT | 95 | 51000.4 | 45473.4 |
| NL | Netherlands | NLD | 53 | 21915.6 | 18394.6 |
| MT | Malta | MLT | 50 | 5551.2 | 5500.7 |
| PL | Poland | POL | 43 | 14636.0 | 10819.2 |
| BG | Bulgaria | BGR | 37 | 8477.5 | 3020.1 |
| LV | Latvia | LVA | 27 | 5391.3 | 4383.9 |
| LT | Lithuania | LTU | 23 | 2729.6 | 1768.2 |
| RO | Romania | ROU | 20 | 17271.3 | 7537.4 |
| CY | Cyprus | CYP | 19 | 9446.7 | 8551.4 |
| SI | Slovenia | SVN | 15 | 19.7 | 5.9 |
| BE | Belgium | BEL | 13 | 1829.8 | 1170.5 |

The largest sites:

| `site_name` | MS | Type | km² | % marine | Vertices |
|---|---:|---:|---:|---:|---:|
| Mers Celtiques - Talus du golfe de Gascogne | FR | A | 71968.5 | 100.0 | 231 |
| Mers Celtiques - Talus du golfe de Gascogne | FR | B | 59075.7 | 100.0 | 252 |
| Montes submarinos del suroeste de Canarias | ES | B | 45821.5 | 100.0 | 19 |
| Banco Gorringe | PT | B | 22880.8 | 100.0 | 7 |
| Espacio marino del oriente y sur de Lanzarote-Fuerteventura | ES | B | 14335.7 | 100.0 | 149,648 |
| Corredor migratorio galaico-cantábrico occidental | ES | A | 14035.0 | 100.0 | 167,800 |
| Hoburgs bank och Midsjöbankarna | SE | C | 10512.5 | 100.0 | 17 |
| Banco de Galicia | ES | B | 10230.6 | 100.0 | 10 |

## Vintage recorded per site

`release_date` records the EEA release in which each site's record last changed. Because it is
recorded per site, this collection has many vintages, one per site, instead of a single release
date for the whole dataset. The recorded dates run
1998-04-30 to 2024-02-01 over 4,245 sites, with
173 sites carrying no release date at all:

| Year of `release_date` | Sites |
|---|---:|
| 2023 | 864 |
| 2012 | 707 |
| 2015 | 528 |
| 2020 | 461 |
| 2022 | 403 |
| 2018 | 353 |
| 2019 | 196 |
| (null) | 173 |

A 2012 release date means the Member State has not revised that site's record since 2012. It
says nothing about the current accuracy of the boundary or attributes. The EEA's own cadence,
verbatim from the record: "Member States update Natura 2000 spatial data continuously. The EEA
integrates and validates the data, producing one release almost once a year."

Designation dates: 1,318 sites carry a `date_spa`
(1900-01-01 to 2023-12-01), 2,392 a `date_sci`
(2001-12-01 to 2023-01-01) and 3,021 a `date_sac`
(1900-01-01 to 2023-12-01). 376 sites have a
`date_sci` but no `date_sac`: recognised as of Community importance but not yet designated a
Special Area of Conservation, which is the step at which the Member State must have conservation
measures in place.

## Quirks and caveats

- No United Kingdom. The UK left the EU on 2020-01-31 and its sites are not in the EEA
  network any more. UK marine protected areas require a national source; this collection stops
  at the Channel.
- No rules, anywhere in this dataset. Natura 2000 does not itself prohibit fishing,
  anchoring or transit; each Member State implements conservation measures site by site, and
  none of them are in this data. A vessel inside one of these polygons is inside a designated
  site. Whether that site carries any restriction is decided by national conservation measures,
  which are not part of this dataset. For a dataset that does carry regulations, see the
  related collections below.
- Coastal sites include their land, as noted above. A join should filter on
  `marine_area_percent > 0` at minimum.
- The reported area and the measured area differ. `source_area_ha / 100` is the Member
  State's reported figure in km² and `area_km2` is measured here from the published boundary.
  They disagree by up to 223.6 km², and 12 sites differ by more
  than 5%; reported areas are often from an earlier boundary version.
- `site_name` is in the Member State's own language and script and is not transliterated.
- Three columns say the same thing in three vocabularies: `site_type` (A/B/C),
  `site_type_desc` (the producer's words) and `directive`/`directive_url`. They agree on every
  row in this release, which the build checks.
- Null geometry: none. Invalid geometry: none after `shapely.make_valid`. No site spans more
  than 180 degrees of longitude.
- The producer's `shape_leng` and `shape_area` columns are not published here: they are planar
  measures in degrees, which are not a length or an area. Use `perimeter_km` and `area_km2`.

## Where to fix the data

A wrong boundary or a wrong attribute belongs with the Member State that reported it, through
the EEA: [eea.enquiries@eea.europa.eu](mailto:eea.enquiries@eea.europa.eu), or DG Environment at
[nature@ec.europa.eu](mailto:nature@ec.europa.eu). A problem with the marine subsetting or with
EMODnet's republication belongs with EMODnet Human Activities via the
[metadata record](https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/ac911c34-1692-4642-a031-87bcb5822158). Neither producer endorses this mirror.

## Further reading

- [Natura 2000](https://ec.europa.eu/environment/nature/natura2000/index_en.htm): the network, at DG Environment
- [Natura 2000 viewer](https://natura2000.eea.europa.eu/): the EEA's own map, and the Standard Data Form for each
  `site_code`
- [Habitats Directive 92/43/EEC](http://ec.europa.eu/environment/nature/legislation/habitatsdirective/index_en.htm) and [Birds Directive 2009/147/EC](http://ec.europa.eu/environment/nature/legislation/birdsdirective/index_en.htm)
- [EMODnet Human Activities metadata record](https://emodnet.ec.europa.eu/geonetwork/srv/eng/catalog.search#/metadata/ac911c34-1692-4642-a031-87bcb5822158): the abstract, lineage and licence
  this collection quotes
- [EEA Datahub](https://www.eea.europa.eu/en/datahub) and [EEA legal notice](https://www.eea.europa.eu/en/legal-notice)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/protected-areas.md),
  section "Natura 2000 (EEA), marine sites"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`eea-natura2000-marine.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet) | 257.6 MB |
| PMTiles | [`eea-natura2000-marine.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.pmtiles) | 23.4 MB |
| GeoParquet | [`eea-natura2000-marine-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine-subdivided.parquet) | 271.7 MB |

Row count: 4,418 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Natura 2000 site type (default) | Colour by the EEA's `site_type` code: grass green for `A` (Special Protection Areas, Birds Directive), deep green for `B` (Sites of Community Importance and Special Areas of Conservation, Habitats Directive), light green for `C` (both). The network's own structure, and the first thing to know about a site. |
| Directive | The same three classes, named by the legal directive instead of the code: Birds Directive, Habitats Directive, or both. Use this legend when the audience does not know the A/B/C codes. |
| Member State | The ten Member States with the most marine sites each take a swatch and the other twelve share grey, so the legend stays readable. Shows how unevenly the marine network is distributed: Sweden alone holds about a fifth of the sites. |
| Share of the site that is sea | Stepped green by `marine_area_percent`: 0 (a coastal site with no marine area, included for its proximity to the coastline), then 1-9%, 10-49%, 50-89%, 90-99% and 100%. Worth reading before joining vessel positions: the palest band is land. |
| Area of the site | Stepped green by geodesic area in square kilometres: under 1, 1-10, 10-100, 100-1,000, 1,000-10,000 and over 10,000. Separates a one-islet bird site from the large offshore Habitats Directive sites in the Baltic and the Bay of Biscay. |
| Single colour | Every site in one green: a plain overlay to put under a vessel track or a traffic-density raster. No legend, by design. |

## Source and license

Producer: [European Environment Agency](https://www.eea.europa.eu/).
Original source: [Natura 2000 (vector), end-2024 EEA release, marine and coastal subset via EMODnet Human Activities](https://emodnet.ec.europa.eu/geonetwork/emodnet/api/records/ac911c34-1692-4642-a031-87bcb5822158).
Original files:

- [EMODnet Human Activities metadata record ac911c34-1692-4642-a031-87bcb5822158 (release EMODnet_HA_Environment_Natura2000_end2024_20260206), with the license and lineage statement this collection quotes (checked 2026-12-04)](https://emodnet.ec.europa.eu/geonetwork/srv/api/records/ac911c34-1692-4642-a031-87bcb5822158)
- [The WFS layer this collection is fetched from (4,418 features, checked 2026-12-04)](https://ows.emodnet-humanactivities.eu/geoserver/emodnet/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:natura2000areas&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326)
- [EEA SDI catalogue record for the end-2024 release: returned HTTP 503 ('Temporary disruption to European Environment Agency online services') on 2026-12-03 and 2026-12-04; rebuild from this record once the EEA's services return](https://sdi.eea.europa.eu/catalogue/srv/api/records/91357f39-7866-41ce-b447-43905c364ec8)
- [EEA data page for Natura 2000 (vector): unreachable through the same outage, checked 2026-12-04](https://www.eea.europa.eu/data-and-maps/data/natura-12)
- [EEA legal notice: general CC BY reuse terms, read directly (not through the failing hosts), checked 2026-12-04](https://www.eea.europa.eu/en/legal-notice)

Mirrored release: **EEA end-2024 release, as processed by Cogea for EMODnet Human Activities on 2026-02-06 (release id EMODnet_HA_Environment_Natura2000_end2024_20260206)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Verified 2026-12-04 on the EMODnet Human Activities metadata record (https://emodnet.ec.europa.eu/geonetwork/srv/api/records/ac911c34-1692-4642-a031-87bcb5822158, redirected from the api/records path): license 'Creative Commons CC-BY 4.0 (https://creativecommons.org/licenses/by/4.0/)', 'No limitations on public access', with the required acknowledgement 'This data was downloaded from the EMODnet Portal. The data originator is Cogea Srl.' Cross-checked the same day against the EEA's own general legal notice (https://www.eea.europa.eu/en/legal-notice), which states 'EEA materials are published under the CC-BY license' and reuse is free for commercial and non-commercial purposes with acknowledgement. The EEA's own end-2024 catalogue record (sdi.eea.europa.eu) could not be read directly: both sdi.eea.europa.eu and discomap.eea.europa.eu returned HTTP 503 with a 'Temporary disruption to European Environment Agency online services' page on 2026-12-03 and again on 2026-12-04, so this collection is built from the EMODnet republication instead (see the collection's own README, section 'Where this release comes from, and why not from the EEA directly'). Rebuild from the EEA release directly and compare row counts once EEA services return.

Attribution: *Natura 2000 spatial data: European Environment Agency (data reported by EU Member States to DG Environment). Marine and coastal subset and marine/coastal calculation: Cogea Srl for EMODnet Human Activities.*

Cite as: *European Environment Agency. Natura 2000 (vector) - version end 2024, as republished by EMODnet Human Activities (EMODnet_HA_Environment_Natura2000_end2024_20260206). This data was downloaded from the EMODnet Portal. The data originator is Cogea Srl.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
