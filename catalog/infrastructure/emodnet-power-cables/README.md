# Subsea power cables in European waters (EMODnet Human Activities)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).

1,149 subsea power cable routes in European waters, from the [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities) dataset `EMODnet_HA_Cables_Power_20261102` aggregated by Cogea Srl. These are actual surveyed routes, so they are the layer for asking whether a vessel is anchoring or trawling over a power cable. Coverage is a union of three national providers and nothing else: NO NVE (918), FR SHOM (142), DE BSH-CONTIS (89). The routes total 8,190 km, and most of them are short Norwegian fjord and island links rather than interconnectors. Dutch cables were removed from the dataset by Rijkswaterstaat for security reasons and are not here. Only the Norwegian provider publishes a voltage, an owner and a grid level, and none of the three publishes a positional accuracy. A companion point layer holds the first and last vertex of every route, so the map styles can carry a legend. See the [dataset record](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc) for the producer's own description and the [agent guide](AGENTS.md) for the nearest-cable query and the caveats. License: [Creative Commons CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## What a row is

One row per cable feature in one of EMODnet's three national power-cable WFS layers. The geometry
is a MultiLineString: the route as the national provider surveyed or digitized it. All
1,149 rows carry geometry, and the z0 line tile holds 29 of them.

| `provider` | Cables | Total km | Median vertices |
|---|---:|---:|---:|
| NO NVE | 918 | 2,538.3 | 13 |
| FR SHOM | 142 | 1,110.7 | 11 |
| DE BSH-CONTIS | 89 | 4,541.1 | 2,055 |

NVE publishes four fifths of the rows, so the collection is mostly a map of the Norwegian subsea
grid. Comparisons across providers should group by `provider` first.

## Coverage and what is missing

- Coverage is three countries, not all of Europe: Germany, France and Norway only. A gap on the map
  is a gap in the dataset, not open water.
- The Netherlands is absent on purpose. The record states that this version "excludes submarine
  cables in Dutch waters, which have been removed from public dissemination by Rijkswaterstaat for
  security reasons related to the protection of critical infrastructure".
- France reaches outside Europe. The Shom extract includes French overseas territories, so some
  `FRA` rows sit in the Pacific and the Indian Ocean and the collection bbox is wide because of
  them.
- Attribute detail is Norwegian. `voltage_kv` is on 918 rows, `owner` on 917 and
  `grid_level` on 918, all from NVE. `status_raw` is on 90 rows, all but one of
  them from BSH, the last from Shom.

Attribute fill rates, counted in this release: `name` 917, `owner` 917,
`voltage_kv` 918, `grid_level` 918, `status_raw` 90,
`commissioned_year` 690, `type_raw` 231, `source_feature_id` 1,149, out of
1,149 rows.

## Voltage, grid level and owner

Voltage runs from 5.0 to 420.0 kV among the rows that state one
(median 22.0). 14 NVE rows carry 0, which means NVE stated no voltage.

| `grid_level_desc` | Cables | Total km |
|---|---:|---:|
| distribution grid | 736 | 873.6 |
| regional grid | 132 | 240.6 |
| transmission grid | 50 | 1,424.1 |

64 Norwegian grid companies own cables here. The six with the most:

| `owner` | Cables | Total km |
|---|---:|---:|
| AGDER ENERGI NETT AS | 116 | 59.8 |
| SKAGERAK NETT AS | 71 | 28.2 |
| LOFOTKRAFT AS | 64 | 128.8 |
| BKK NETT AS | 59 | 118.9 |
| MØRENETT AS | 55 | 83.6 |
| STATNETT SF | 48 | 1,414.6 |

`commissioned_year` runs from 1899 to 2012 on the 690 rows that state
one.

## Status

| `status_class` | Rows | Share |
|---|---:|---:|
| not stated | 1,059 | 92.2% |
| in use | 70 | 6.1% |
| planned | 7 | 0.6% |
| approved | 6 | 0.5% |
| under construction | 3 | 0.3% |
| not in use | 2 | 0.2% |
| unknown | 1 | 0.1% |
| coded, not documented | 1 | 0.1% |

`status_raw` keeps each provider's own word or code:

| `provider` | `status_raw` | Rows |
|---|---:|---:|
| DE BSH-CONTIS | `inUse` | 70 |
| DE BSH-CONTIS | `Planned` | 7 |
| DE BSH-CONTIS | `Approved` | 6 |
| DE BSH-CONTIS | `UnderConstruction` | 3 |
| DE BSH-CONTIS | `OutOfUse` | 2 |
| DE BSH-CONTIS | `Unknown` | 1 |
| FR SHOM | `(null)` | 141 |
| FR SHOM | `4` | 1 |
| NO NVE | `(null)` | 918 |

Shom publishes a bare integer on one row and nothing on the rest. The EMODnet output carries no
code list, so this catalog groups it as "coded, not documented" rather than guessing. NVE publishes
no status at all, which is why most rows read "not stated". Do not read "not stated" as "in use".

| `type_raw` | Rows |
|---|---:|
| `(null)` | 918 |
| `1` | 142 |
| `Unclassified` | 58 |
| `Unknown` | 30 |
| `SingleConductorHVCable` | 1 |

## Route geometry and its precision

Route lengths run from 0.000 to 308.7 km
(median 1.0), 8,190 km in total. Vertex counts run from
2 to 93,780 (median 14), and 149 routes
have only two vertices, which means a straight line between two points rather than a survey.
13 routes are published in more than one disconnected part, up to
10 parts.

The eight longest routes:

| Name | Provider | kV | km | Vertices |
|---|---:|---:|---:|---:|
| NorNed | NO NVE |  | 308.7 | 57,443 |
| NorNed | NO NVE |  | 308.0 | 60,953 |
| (no name) | DE BSH-CONTIS |  | 287.2 | 44 |
| COBRAcable | DE BSH-CONTIS |  | 272.9 | 32,693 |
| NorNed | NO NVE |  | 268.6 | 51,318 |
| NorNed | DE BSH-CONTIS |  | 243.3 | 16,109 |
| (no name) | DE BSH-CONTIS |  | 187.5 | 101 |
| NeuConnect | DE BSH-CONTIS |  | 180.8 | 1,213 |

## The companion endpoint layer

The Portolan data browser builds a map legend only from a fill or a circle layer, so a line-only
collection cannot carry one. This collection therefore also publishes
`emodnet-power-cables-endpoints.parquet` and `emodnet-power-cables-endpoints.pmtiles`: 2,298 points, two per cable, the first
and the last vertex of the published route. Every style here draws the lines and these points
together and takes its legend from the points.

Read them as route ends, not as landing points. A national extract often stops at the edge of the
provider's own area rather than at the shore, so an endpoint is where the published polyline ends.
`endpoint_role` says which end it is.

| File | Size |
|---|---:|
| [`emodnet-power-cables-endpoints.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables-endpoints.parquet) | 0.1 MB |
| [`emodnet-power-cables-endpoints.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables-endpoints.pmtiles) | 1.2 MB |

The z0 endpoint tile holds 1,010 of the 2,298 points.

## Unfit uses

- Not a navigation or a works product. Do not use these routes to plan an anchoring position, a
  dredge or a cable crossing. Many routes are coarse and no provider publishes a positional
  accuracy. Ask the cable owner and read the national charts.
- Do not count cables from these rows. One physical circuit can appear as several rows, and a cable
  crossing a border stops at the edge of each provider's extract.
- Do not treat voltage as complete. It exists only for Norway, and 0 means "not stated".

## Fixing the data

The national providers own the data. The record says "Validation and quality assurance remain up to
the primary sources. Cogea simply retrieved the information available online or submitted by data
sources". Report an error through the [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities), not against
this mirror.

## Further reading

- [EMODnet dataset record for power cables](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc) (the producer's metadata, lineage and license)
- [EMODnet Human Activities portal](https://emodnet.ec.europa.eu/en/human-activities)
- [WFS GetCapabilities](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities) and one of the downloads this build uses:
  [`emodnet:pcablesnve` as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:pcablesnve&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [Creative Commons CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- The telecom companion in this catalog: `infrastructure/emodnet-telecom-cables`, built from the
  same service and the same license
- This catalog's research dossier:
  [docs/research/cables.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/cables.md), section "EMODnet Human
  Activities cables (Europe)"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`emodnet-power-cables.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet) | 15.0 MB |
| PMTiles | [`emodnet-power-cables.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.pmtiles) | 1.6 MB |
| GeoParquet | [`emodnet-power-cables-endpoints.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables-endpoints.parquet) | 0.1 MB |

Row count: 1,149 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Voltage (kV) (default) | Light-to-dark rust steps by `voltage_kv`: under 11 kV, 11 to 21, 22 to 65, 66 to 131, 132 to 299, and 300 kV or more. Only the Norwegian provider publishes a voltage, so the German and French rows fall to pale grey. The legend comes from the route endpoints, because a line layer carries none. |
| Grid level | Colour by `grid_level_desc`, this catalog's English reading of NVE's `nettnivaa`: near-black transmission grid, rust regional grid, light rust distribution grid. Only the Norwegian rows carry it; every other row falls to pale grey. The legend comes from the route endpoints. |
| Cable status | Colour by `status_class`, this catalog's grouping of each provider's own status words: rust in use, grey-brown not in use, pale sand planned, light rust approved, mid rust under construction, pale grey unknown, dark brown "coded, not documented", pale warm grey not stated. Most rows are not stated, because NVE publishes no status. The legend comes from the route endpoints. |
| National provider | Colour by `provider`: rust BSH-CONTIS for Germany, near-black Shom for France, mid orange NVE for Norway. This is the honest map of the collection's coverage. The legend comes from the route endpoints. |
| Route length | Light-to-dark rust steps by `length_km`: under 5 km, 5 to 19, 20 to 99, 100 to 199, and 200 km or more. Most Norwegian rows are short fjord and island links; the long ones are interconnectors. The legend comes from the route endpoints. |
| Plain overlay | One dark rust colour for every cable and endpoint. Use it as a backdrop under a vessel-track or anchoring layer. It carries no legend, because the colour is constant. |

## Source and license

Producer: [Cogea Srl for EMODnet Human Activities](https://emodnet.ec.europa.eu/).
Original source: [EMODnet Human Activities, Cables, Power, Actual Routes](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc).
Original files:

- [EMODnet Human Activities WFS GetCapabilities](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities)
- [WFS layer emodnet:pcablesnve, "Power Cables - NO NVE", as GeoJSON](https://ows.emodnet-humanactivities.eu/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=emodnet:pcablesnve&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=20000)
- [EMODnet's own shapefile download (EMODnet_HA_Cables_Power_20230628.zip)](https://ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/41b339f8-b29c-4550-b787-3d68f08fdbcc/attachments/EMODnet_HA_Cables_Power_20230628.zip)

Mirrored release: **2026-11-02, dataset EMODnet_HA_Cables_Power_20261102 (record dateStamp 2026-11-04; annual)**.

License: [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Verified 2026-12-03 on the record itself: gmd:otherConstraints reads "Creative Commons CC-BY 4.0 https://creativecommons.org/licenses/by/4.0/" and "This data was downloaded from the EMODnet Portal (https://emodnet.ec.europa.eu/en/). The data originator is Cogea Srl." Access constraint otherRestrictions. Coverage is three national providers only, not all of Europe.

Attribution: *EMODnet Human Activities, Cogea Srl and national providers (DE BSH-CONTIS, FR Shom, NO NVE), CC BY 4.0*

Cite as: *EMODnet Human Activities. Cables, Power, Actual Routes (EMODnet_HA_Cables_Power_20261102). Cogea Srl.*

Changes from the source: the three national WFS layers are joined into one GeoParquet 2.0 table whose columns are harmonized across providers, geometry passes through ST_MakeValid, and `grid_level_desc`, `status_class`, `length_km`, `n_parts` and `n_vertices` are added. NVE's `driftsatta` = 0 becomes a null `commissioned_year`. A companion `-endpoints` point table holds the first and last vertex of every route, so a map style can carry a legend that a line layer cannot. Shom's integer status code is left undecoded because no code list is published. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
