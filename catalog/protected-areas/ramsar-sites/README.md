# Ramsar Wetlands of International Importance (RSIS)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International (CC BY 4.0), per the Ramsar licence information page](https://www.ramsar.org/licence-information).

1,658 [Ramsar Wetlands of International Importance](https://www.ramsar.org/) with a published boundary, from the Ramsar Convention Secretariat's [Ramsar Sites Information Service](https://rsis.ramsar.org/ris-search/), across 122 countries. The RSIS lists 2,536 sites, so 878 have a centroid and no boundary: they are in the companion centroids file. Each row carries the Ramsar site number (`ramsar_id`), the site's official name and country, and two flags this catalog derives against the Natural Earth ocean polygon: `is_coastal_marine` and `marine_area_percent`. The join this exists for is "is this vessel inside a Ramsar wetland". Most sites are inland: 996 of 1,658 are inland, so filter on `is_coastal_marine` before treating a match as an at-sea event. A Ramsar listing is a recognition and carries no vessel rules of its own. Geometry is CRS84, with a `ramsar-sites-subdivided.parquet` companion for point-in-polygon joins. See the [agent guide](AGENTS.md) for recipes and quirks. [RSIS](https://rsis.ramsar.org/ris-search/) · [licence](https://www.ramsar.org/licence-information).

## What a row is

One row per Ramsar site that has a boundary in the RSIS: one `ramsar_id`, one dissolved
boundary. 1,658 rows, 1,658 with geometry, all in the tiles. They cover
1,367,486.7 km² in total, from 0.0013 km² to 119,481.4 km² (median
31.527 km²). 450 rows are multi-part polygons, the largest with
1,177 parts. The whole layer is 7,408,089 vertices and
117 sites carry more than 10,000, so use the `ramsar-sites-subdivided.parquet` companion for
point-in-polygon work. It cuts the same polygons into 68,905 parts of at most
256 vertices.

## Dissolved to one row per site

The RSIS boundary layer (`ramsar_sdi:features_published`) has 7,468 features for 1,658
sites. A site can be many features: 158 sites here are made of more than one,
and Lower Wisconsin Riverway has 3,045. The features of one site share a name, country
and area (checked at build time) and differ only in geometry.

**This collection dissolves them to one row per site.** The reason is the join. A vessel
position in a site should return one `ramsar_id` and one row, and a count of rows should count
sites. The cost is that the original feature boundaries are not kept, and `boundary_features`
records how many were merged. The source layer stays available through the WFS link in
`collection.json`. 3 features have null geometry in the source and
contribute nothing.

## Sites with no boundary

The RSIS centroid layer (`ramsar_sdi:features_centroid_published`) holds 2,536 points, one per site,
matching the 2,536 sites the RSIS search page reports. Only
1,658 of them have a boundary. `ramsar-sites-centroids.parquet` carries all
2,536 points with `has_boundary`, so a reader can find the
878 sites the polygon file cannot show. A point join
against the centroids tells you a vessel is near a site, not inside it.

## The coastal and marine flag

Most Ramsar sites are inland wetlands, and the RSIS has no marine flag. This catalog derives
one, so a reader can keep every site and still ask the marine question. The method is
reproducible from `tools/collections/build_ramsar_sites.py`:

1. Take the [Natural Earth 10m ocean polygon](https://www.naturalearthdata.com/downloads/10m-physical-vectors/) (public domain).
2. `is_coastal_marine` is true when the site's dissolved boundary, buffered by
   0.01 degrees (about 1 km), intersects the ocean polygon.
3. `marine_area_percent` is the geodesic area of the site's intersection with the ocean
   polygon, divided by the site's geodesic area.

Counts are in the table below. 573 sites overlap the ocean polygon, 305 do so for at least half their area and
46 lie wholly on it. 89 flagged sites touch the coast
without overlapping the polygon.

| `setting` | Sites | Total km² | Median km² |
|---|---:|---:|---:|
| inland | 996 | 968809.9 | 24.27 |
| coastal or marine | 662 | 398676.8 | 43.86 |

Natural Earth's coastline is generalised for maps at 1:10 million. A small island, a narrow
estuary, a lagoon or a tidal flat can fall either side of it, so the flag is a screen and not
a survey. A site the flag marks inland can still border tidal water. A coastal site's polygon
includes its land.

Flagged sites by country (top ten):

| `iso3` | Country | Coastal sites |
|---|---:|---:|
| GBR | United Kingdom of Great Britain and Northern Ireland | 95 |
| NOR | Norway | 45 |
| DNK | Denmark | 41 |
| NLD | Netherlands (Kingdom of the) | 34 |
| ITA | Italy | 33 |
| AUS | Australia | 30 |
| FRA | France | 30 |
| IRL | Ireland | 21 |
| SWE | Sweden | 21 |
| MAR | Morocco | 20 |

## What is in the data

By country, the twelve with most sites with a boundary:

| `iso3` | Country | Sites | Coastal or marine | Total km² |
|---|---:|---:|---:|---:|
| GBR | United Kingdom of Great Britain and Northern Ireland | 169 | 95 | 10413.0 |
| IND | India | 77 | 5 | 7556.0 |
| SWE | Sweden | 68 | 21 | 6652.0 |
| ITA | Italy | 63 | 33 | 824.0 |
| NOR | Norway | 63 | 45 | 9102.0 |
| CHN | China | 58 | 13 | 55699.0 |
| NLD | Netherlands (Kingdom of the) | 58 | 34 | 9286.0 |
| FRA | France | 52 | 30 | 40127.0 |
| DZA | Algeria | 50 | 8 | 30159.0 |
| AUS | Australia | 49 | 30 | 53673.0 |
| FIN | Finland | 49 | 18 | 8117.0 |
| IRL | Ireland | 45 | 21 | 757.0 |

The largest sites:

| `name` | `iso3` | km² | `setting` |
|---|---:|---:|---:|
| Rio Negro | BRA | 119481.0 | inland |
| Ngiri-Tumba-Maindombe | COD | 63631.0 | inland |
| Grands affluents | COG | 57247.0 | inland |
| Okavango Delta System | BWA | 55385.0 | inland |
| Lisima Lya Mwono | AGO | 53307.0 | inland |
| Gueltas et Oasis de l'Aïr | NER | 49246.0 | inland |

## Quirks and caveats

- The official area and the measured area differ. `source_area_ha / 100` is the RSIS's
  figure in km² (the unit is read as hectares, since the median ratio of `area_km2` to it is
  1.0). 1,552 of 1,658 sites agree within 5%.
  11 sites measure more than twice the official area and 4
  less than half. Reported areas are often from an earlier or a coarser boundary.
- A Ramsar listing is a recognition under the Convention on Wetlands. It is not a rule: this
  dataset says nothing about what a vessel may do inside a site.
- Sites overlap other protected areas. Many coastal Ramsar sites are also in a Natura 2000
  site or an MPA, so a position can match several collections.
- `name` is as the RSIS holds it, in its language and script, and is not unique.
- The producer's `v_idris` column is not published. It is constant per site, equals no other
  documented id, and the layer does not define it. Use `ramsar_id`.
- Null geometry: none in this file. No site spans more than 180 degrees of longitude
  (0 cut).
- RIS photographs are CC BY-NC 4.0 and are not mirrored, nor is any other RIS content beyond
  the boundary and centroid layers.

## Where to fix the data

A wrong boundary or attribute belongs with the Ramsar Secretariat: itadmin@ramsar.org. The
Secretariat also asks to receive a link to, or a copy of, any product that uses its content
as a source. The Secretariat does not endorse this mirror.

## Further reading

- [Ramsar Sites Information Service](https://rsis.ramsar.org/ris-search/)
- [Ramsar licence information](https://www.ramsar.org/licence-information)
- [Natural Earth ocean polygon](https://www.naturalearthdata.com/downloads/10m-physical-vectors/): the layer the flag is computed against
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/other-candidates.md),
  section "Ramsar Sites Information Service"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`ramsar-sites.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites.parquet) | 100.9 MB |
| PMTiles | [`ramsar-sites.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites.pmtiles) | 11.1 MB |
| GeoParquet | [`ramsar-sites-subdivided.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites-subdivided.parquet) | 104.4 MB |
| GeoParquet | [`ramsar-sites-centroids.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/ramsar-sites/ramsar-sites-centroids.parquet) | 0.2 MB |

Row count: 1,658 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Coastal or marine versus inland (default) | Teal for sites within about 1 km of the Natural Earth 10m ocean polygon or overlapping it (`is_coastal_marine`), light green for inland sites. Most sites are inland, so this is the style that shows which ones matter to a vessel. |
| Share of the site on the ocean | Stepped blue by `marine_area_percent`: 0 (inland, or touching the coast without overlapping the ocean polygon), then 1-9%, 10-49%, 50-89%, 90-99% and 100%. The darkest sites are open water. |
| Country | The ten countries with the most sites with a boundary take a colour each and the rest share grey. |
| Area of the site | Stepped green by geodesic area in square kilometres: under 1, 1-10, 10-100, 100-1,000, 1,000-10,000 and over 10,000. |
| Single colour | Every site in one teal, as a plain overlay. No legend, by design. |

## Source and license

Producer: [Ramsar Convention Secretariat](https://rsis.ramsar.org/).
Original source: [Ramsar Sites Information Service (boundaries and centroids)](https://rsis.ramsar.org/ris-search/).
Original files:

- [RSIS WFS layer ramsar_sdi:features_published, the boundary features this collection is built from (7,468 features, read 2026-12-09; page it with COUNT and STARTINDEX and send a browser User-Agent)](https://rsis.ramsar.org/geoserver/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=ramsar_sdi:features_published&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326)
- [RSIS WFS layer ramsar_sdi:features_centroid_published, one centroid for each of the 2,536 sites (read 2026-12-09), including the 878 sites that have no boundary in the boundary layer](https://rsis.ramsar.org/geoserver/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=ramsar_sdi:features_centroid_published&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326)
- [RSIS search page, the producer's own map and download page](https://rsis.ramsar.org/ris-search/)
- [Ramsar licence information: CC BY 4.0 for RSIS data, CC BY-NC 4.0 for RIS photos (read by the maintainer 2026-12-07)](https://www.ramsar.org/licence-information)
- [Natural Earth 10m ocean polygon (public domain), the layer the coastal and marine flag is computed against](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_ocean.zip)

Mirrored release: **RSIS WFS read on 2026-12-09: 7,468 boundary features for 1,658 sites, and 2,536 site centroids**.

License: [Creative Commons Attribution 4.0 International (CC BY 4.0), per the Ramsar licence information page](https://www.ramsar.org/licence-information). Read by the maintainer in a browser on 2026-12-07 (Cloudflare blocks automated fetches of ramsar.org, so the text is not machine-verifiable here). The page states: "Unless otherwise indicated, other data displayed in the RSIS and included in downloads or exports are made available under the Creative Commons Attribution 4.0 International (CC BY 4.0) licence." The Ramsar Information Sheet (RIS) photos are CC BY-NC 4.0, so this collection does not mirror photos. The page also asks: "The Secretariat would appreciate receiving a link to, or a copy of, any product, publication or material that uses content of the Convention on Wetlands as a source." Contact: itadmin@ramsar.org.

Attribution: *Ramsar Convention Secretariat, Ramsar Sites Information Service (RSIS), https://rsis.ramsar.org/, CC BY 4.0. Coastal and marine flag derived by this catalog against Natural Earth (public domain).*

Cite as: *Ramsar Convention Secretariat. Ramsar Sites Information Service (RSIS), site boundaries and centroids, read from the RSIS WFS on 2026-12-09. https://rsis.ramsar.org/*

Changes from the source: the RSIS boundary layer is dissolved to one row per site (7,468 features become 1,658 sites), converted to GeoParquet 2.0 and PMTiles, renamed to snake_case, cut at the antimeridian, and given derived area, perimeter, representative-point and coastal/marine columns. Columns marked *Derived.* are computed by this catalog. Every other value is as published.
The producer does not endorse this mirror.
