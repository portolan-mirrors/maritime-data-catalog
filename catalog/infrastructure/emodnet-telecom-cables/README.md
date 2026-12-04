# Subsea telecommunication cables in European waters (EMODnet Human Activities)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).

756 subsea telecommunication cable routes in European waters, from the [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities) dataset `EMODnet_HA_Cables_Telecommunication_20261102` aggregated by Cogea Srl. These are actual surveyed routes, not the schematic great-circle arcs a global cable map draws, so they are the right layer for asking whether a vessel is anchoring or trawling over a cable. Coverage is a union of six national providers and nothing else: FR SHOM (603), FR SIGCables (60), UK OGA (30), ES CICA (29), DE BSH-CONTIS (28), MT IOI-MOC (6). The routes total 246,269 km. Dutch cables were removed from the dataset by Rijkswaterstaat for security reasons and are not here. Attribute detail changes by provider, and two providers publish a bare integer status code with no code list, which this mirror leaves undecoded. A companion point layer holds the first and last vertex of every route, so the map styles can carry a legend. See the [dataset record](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de) for the producer's own description and the [agent guide](AGENTS.md) for the nearest-cable query and the caveats. License: [Creative Commons CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## What a row is

One row per cable feature in one of EMODnet's six national telecom-cable WFS layers. The geometry
is a MultiLineString: the route as the national provider surveyed or digitized it. All
756 rows carry geometry, and the z0 line tile holds 250 of them.

| `provider` | Cables | Total km | Median vertices |
|---|---:|---:|---:|
| FR SHOM | 603 | 212,385.4 | 15 |
| FR SIGCables | 60 | 23,262.2 | 45 |
| UK OGA | 30 | 281.0 | 2 |
| ES CICA | 29 | 4,824.2 | 11 |
| DE BSH-CONTIS | 28 | 2,836.4 | 48 |
| MT IOI-MOC | 6 | 2,680.0 | 36 |

Each provider is a separate upstream dataset with its own attributes, its own vintage and its own
vocabulary. `provider` is therefore the first column to group by, and the table above is also the
honest statement of what this collection covers.

## Coverage and what is missing

- Coverage is six countries, not all of Europe: Germany, Spain, France, Malta and the United
  Kingdom only. There is no cable where no provider published one, so a gap on the map is a gap in
  the dataset.
- The Netherlands is absent on purpose. The record states that this version "excludes submarine
  cables in Dutch waters, which have been removed from public dissemination by Rijkswaterstaat for
  security reasons related to the protection of critical infrastructure".
- France reaches far outside Europe. The Shom and SIGCables extracts include French overseas
  territories, so `provider_country_iso3` = `FRA` rows appear in the Pacific, the Caribbean and the
  Indian Ocean. The collection bbox is global because of them.
- The UK layer is not only telecom. Its `fluid` value is `FIBRE` throughout, but several
  `pipe_name` values read `... POWER CABLE ...` or `... UMBILICAL`, so the UK rows are platform
  service cables more than carrier trunk cables.
- For a global picture, the TeleGeography collections in this catalog's `infrastructure` group
  cover schematic routes with worldwide coverage; this collection holds actual routes with European
  coverage.

Attribute fill rates, counted in this release: `name` 150, `description` 30,
`operator` 30, `type_raw` 661, `status_raw` 448,
`install_year` 90, `dismantle_year` 5, `source_length_raw` 89,
`source_feature_id` 721, out of 756 rows.

## Status

| `status_class` | Rows | Share |
|---|---:|---:|
| coded, not documented | 390 | 51.6% |
| not stated | 308 | 40.7% |
| in use | 26 | 3.4% |
| not in use | 15 | 2.0% |
| not yet commissioned | 13 | 1.7% |
| unknown | 3 | 0.4% |
| approved | 1 | 0.1% |

`status_raw` keeps each provider's own word or code:

| `provider` | `status_raw` | Rows |
|---|---:|---:|
| DE BSH-CONTIS | `OutOfUse` | 14 |
| DE BSH-CONTIS | `inUse` | 10 |
| DE BSH-CONTIS | `Unknown` | 3 |
| DE BSH-CONTIS | `Approved` | 1 |
| ES CICA | `(null)` | 29 |
| FR SHOM | `4` | 330 |
| FR SHOM | `(null)` | 273 |
| FR SIGCables | `1` | 38 |
| FR SIGCables | `2` | 22 |
| MT IOI-MOC | `(null)` | 6 |
| UK OGA | `ACTIVE` | 16 |
| UK OGA | `PRECOMMISSION` | 13 |
| UK OGA | `ABANDONED` | 1 |

Shom and SIGCables publish bare integers. The EMODnet output carries no code list for them, and
neither provider states that it follows a published one, so this catalog groups them as "coded, not
documented" rather than guessing. [IHO S-57 Appendix A](https://iho.int/en/s-57-appendix-a-use-of-the-object-catalogue)
defines `STATUS` and `CATCBL` attributes with the same acronyms, and Shom is a hydrographic office,
but the values present do not read sensibly as telecom cables under that catalogue, so the mapping
stays unmade. Anyone who knows the code list can report it by
[opening an issue](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

| `type_raw` | Rows |
|---|---:|
| `0` | 339 |
| `4` | 264 |
| `(null)` | 95 |
| `FIBRE` | 30 |
| `FiberOpticDataCable` | 26 |
| `CoaxDataCable` | 1 |
| `Unknown` | 1 |

## Route geometry and its precision

Route lengths run from 0.000 to 6,433.1 km
(median 22.7), 246,269 km in total. Vertex counts run from
2 to 4,738 (median 15), and 95 routes
have only two vertices, which means a straight line between two points rather than a survey.
6 routes are published in more than one disconnected part, up to
2 parts. 1 route has a length of zero, because its two vertices
sit on the same coordinate.

The eight longest routes:

| Name | Provider | Status | km | Vertices |
|---|---:|---:|---:|---:|
| (no name) | FR SHOM | coded, not documented | 6433.1 | 332 |
| (no name) | FR SHOM | not stated | 6332.9 | 1,192 |
| (no name) | FR SHOM | not stated | 6327.7 | 279 |
| (no name) | FR SHOM | not stated | 6257.3 | 1,069 |
| (no name) | FR SHOM | not stated | 6102.3 | 510 |
| (no name) | FR SHOM | coded, not documented | 6092.0 | 917 |
| (no name) | FR SHOM | coded, not documented | 5979.8 | 534 |
| (no name) | FR SHOM | coded, not documented | 5897.3 | 114 |

## The companion endpoint layer

The Portolan data browser builds a map legend only from a fill or a circle layer, so a line-only
collection cannot carry one. This collection therefore also publishes
`emodnet-telecom-cables-endpoints.parquet` and `emodnet-telecom-cables-endpoints.pmtiles`: 1,512 points, two per cable, the first
and the last vertex of the published route. Every style here draws the lines and these points
together and takes its legend from the points.

Read them as route ends, not as landing points. A national extract often stops at the edge of the
provider's own area rather than at the shore, so an endpoint is where the published polyline ends.
`endpoint_role` says which end it is. For real landing points, use the TeleGeography landing-points
collection in this catalog.

| File | Size |
|---|---:|
| [`emodnet-telecom-cables-endpoints.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables-endpoints.parquet) | 0.1 MB |
| [`emodnet-telecom-cables-endpoints.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables-endpoints.pmtiles) | 0.9 MB |

The z0 endpoint tile holds 728 of the 1,512 points.

## Unfit uses

- Not a navigation or a works product. Do not use these routes to plan an anchoring position, a
  dredge or a cable crossing. Vertex counts show that many routes are coarse, and no provider
  publishes a positional accuracy. Ask the cable owner and read the national charts.
- Do not count cables from these rows. One physical cable can appear as several rows in one
  provider and again in another, and a trunk cable crossing a border stops at the edge of each
  provider's extract.
- Do not read a null status as in use. 308 rows state
  no status at all.

## Fixing the data

The national providers own the data. The record says "Validation and quality assurance remain up to
the primary sources. Cogea simply retrieved the information available online or submitted by data
sources". Report an error through the [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities), not against
this mirror.

## Further reading

- [EMODnet dataset record for telecommunication cables](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de) (the producer's metadata, lineage
  and license)
- [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities)
- [WFS GetCapabilities](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities) and one of the downloads this build uses:
  [`emodnet:shomcables` as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:shomcables&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [Creative Commons CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- This catalog's research dossier:
  [docs/research/cables.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/cables.md), section "EMODnet Human
  Activities cables (Europe)"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`emodnet-telecom-cables.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet) | 0.6 MB |
| PMTiles | [`emodnet-telecom-cables.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.pmtiles) | 16.0 MB |
| GeoParquet | [`emodnet-telecom-cables-endpoints.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables-endpoints.parquet) | 0.1 MB |

Row count: 756 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Cable status (default) | Colour by `status_class`, this catalog's grouping of each provider's own status words: rust in use, grey-brown not in use, light rust approved, ochre not yet commissioned, pale grey unknown, dark brown "coded, not documented" where the provider publishes a bare integer, pale warm grey not stated. The legend comes from the route endpoints, because a line layer carries none. |
| National provider | Colour by `provider`, the agency that published the route: BSH-CONTIS for Germany, CICA for Spain, Shom and Orange SIGCables for France, IOI-MOC for Malta, the UK OGA for the United Kingdom. This is the honest map of the collection's coverage. The legend comes from the route endpoints. |
| Route length | Light-to-dark rust steps by `length_km`: under 10 km, 10 to 49, 50 to 199, 200 to 999, and 1,000 km or more. Short routes are usually a platform or landfall link, long ones a trunk cable. The legend comes from the route endpoints. |
| Survey detail (vertices per route) | Light-to-dark steps by `n_vertices`, the number of coordinates in the published route: under 10, 10 to 49, 50 to 199, 200 to 999, and 1,000 or more. It is the only measure of positional care any provider offers. A pale route with under 10 vertices is a sketch, not a survey. The legend comes from the route endpoints. |
| Plain overlay | One rust colour for every cable and endpoint. Use it as a backdrop under a vessel-track or anchoring layer. It carries no legend, because the colour is constant. |

## Source and license

Producer: [Cogea Srl for EMODnet Human Activities](https://emodnet.ec.europa.eu/).
Original source: [EMODnet Human Activities, Cables, Telecommunication, Actual Routes](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de).
Original files:

- [EMODnet Human Activities WFS GetCapabilities](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities)
- [WFS layer emodnet:shomcables, "Telecommunication Cables - FR SHOM", as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:shomcables&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [EMODnet's own shapefile download (EMODnet_HA_Cables_Telecommunication_20230628.zip)](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de/attachments/EMODnet_HA_Cables_Telecommunication_20230628.zip)

Mirrored release: **2026-11-02, dataset EMODnet_HA_Cables_Telecommunication_20261102 (record dateStamp 2026-11-04; annual)**.

License: [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Verified 2026-12-03 on the record itself: gmd:otherConstraints reads "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/" and "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is Cogea Srl." Access constraint otherRestrictions. Coverage is six national providers only, not all of Europe.

Attribution: *EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, ES CICA, FR Shom, FR SIGCables / Orange, MT IOI-MOC, UK OGA), CC BY 4.0*

Cite as: *EMODnet Human Activities. Cables, Telecommunication, Actual Routes (EMODnet_HA_Cables_Telecommunication_20261102). Cogea Srl.*

Changes from the source: the six national WFS layers are joined into one GeoParquet 2.0 table whose columns are harmonized across providers, geometry passes through ST_MakeValid, and `status_class`, `length_km`, `n_parts` and `n_vertices` are added. A companion `-endpoints` point table holds the first and last vertex of every route, so a map style can carry a legend that a line layer cannot. Two integer status code lists (Shom, SIGCables) are left undecoded because no code list is published. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
