# Exclusive Economic Zones (200 NM), Marine Regions v12

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-eez/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

## Why there is no download here

> **The data for this collection is built and held, not published.** This page carries
> the metadata, the column documentation, the map styles and the tested queries; it
> carries no GeoParquet and no PMTiles asset.

Marine Regions is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which permits
redistribution. But VLIZ asks, on the [disclaimer page](https://www.marineregions.org/disclaimer.php) and on every
download form, that users not redistribute:

> “We kindly request our users not to make our products available for download elsewhere and to always refer to marineregions.org for the most up-to-date products and services.”

and the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetCapabilities) carries
`AccessConstraints` “Please contact VLIZ if you want to use a layer”. The request is not a licence condition — VLIZ
states that where its own provisions and the CC licence diverge, "the CC-license
provisions prevail" — but it is explicit, and this catalog honours it until VLIZ has
been asked.

So `tools/collections/build_marineregions-eez.py` runs end to end and writes
`marineregions-eez.parquet`, `marineregions-eez-subdivided.parquet` and `marineregions-eez.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: Maritime Boundaries and Exclusive Economic Zones (200NM), version 12, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:eez` — ask VLIZ first, per its
access constraint.

## What a row is

One Exclusive Economic Zone polygon as VLIZ delineates it. 285 rows, all
285 with geometry, all 285 tiled; `mrgid` is unique and never
null. The WFS reported `numberMatched` = 285 for layer
`MarineRegions:eez` at build time, and 285 features were read,
so nothing was dropped.

VLIZ defines the product as:

> “This dataset builds on previous versions of the world’s EEZ. In version 9, the 200 nautical miles outer limit was completely recalculated using a higher resolution coastline as a normal baseline (ESRI Countries 2014) and straight baselines, where available. This dataset consists of two shapefiles: polylines that represent the maritime boundaries of the world’s countries, the other one is a polygon layer representing the Exclusive Economic Zone of countries. This dataset also contains digital information about treaties, joint regime, and disputed boundaries.”

and the layer as:

> “An exclusive economic zone (EEZ) is a seazone extending from a state’s coast or baseline over which the state has special rights over the exploration and use of marine resources. Generally a state’s EEZ extends 200 nautical miles out from its coast, except where resulting points would be closer to another country. This dataset also contains delimitation of disputed areas and joint regimes.”

### The deviation that matters most

> “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.”

So these polygons are **not** the UNCLOS EEZ. They run from the baseline out to 200 NM
and include the three zones VLIZ names — the archipelagic waters, the internal waters and
the territorial seas — which means the contiguous zone falls inside them as well, because
it lies between 12 and 24 NM. A position in a Norwegian fjord is inside the Norwegian
EEZ polygon *and* inside the internal-waters polygon. Apply precedence
(internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas) rather than treating a match here as "in the EEZ, and nothing else";
the [agent guide](AGENTS.md) has the query.

## Types of claim

| `pol_type` | Rows |
|---|---:|
| 200NM | 229 |
| Overlapping claim | 35 |
| Joint regime | 21 |

56 rows name more than one claimant (`claimant_count` up to
3): VLIZ fills `SOVEREIGN2` on 56 rows and `SOVEREIGN3`
on 6. The largest contested areas:

| `geoname` | `sovereign1` | `sovereign2` | `sovereign3` | km² |
|---|---|---|---|---:|
| Overlapping claim South Georgia and the South Sandwich Islands: United Kingdom / Argentina | United Kingdom | Argentina |  | 1,237,783 |
| Overlapping claim Falkland / Malvinas Islands: United Kingdom / Argentina | United Kingdom | Argentina |  | 550,566 |
| Overlapping claim Wake Island / Enenkio: United States / Marshall Islands | United States | Marshall Islands |  | 406,970 |
| Overlapping claim Taiwan: Taiwan / China | Taiwan | China |  | 355,433 |
| Overlapping claim: South China Sea | China |  |  | 338,839 |
| Overlapping claim Western Sahara: Western Sahara / Morocco | Western Sahara | Morocco |  | 284,054 |
| Overlapping claim Ile Tromelin: France / Madagascar / Republic of Mauritius | France | Madagascar | Republic of Mauritius | 274,555 |
| Overlapping claim Kuril Islands: Japan / Russia | Japan | Russia |  | 213,723 |
| Overlapping claim Matthew and Hunter Islands: France / Vanuatu | France | Vanuatu |  | 187,184 |
| Overlapping claim Ukraine: Ukraine / Russia | Ukraine | Russia |  | 136,198 |

A point-in-polygon join inside one of these areas returns every claimant's row. That is
the data being honest, not a defect: aggregate, or pick by a rule you can defend. VLIZ
states plainly that it "expresses no opinion about the legal state neither of any
country, territory or area nor concerning its delimitation, frontier or borders".

## Coverage

157 distinct values of `sovereign1`, 285 zones,
140,775,904 km² in total by VLIZ's own `AREA_KM2`. Areas run from
1 to 7,730,566 km² (median 135,060).
34 rows have no `ISO_TER1` code and 38 no UN M49
code, almost all of them contested or jointly claimed areas that no ISO list names.

Largest zones:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
| Russian Exclusive Economic Zone | 5690 | Russia | RUS | 7,730,566 | 644,265 |
| Australian Exclusive Economic Zone | 8323 | Australia | AUS | 6,873,830 | 171,780 |
| Indonesian Exclusive Economic Zone | 8492 | Indonesia | IDN | 6,019,205 | 1,696,471 |
| Canadian Exclusive Economic Zone | 8493 | Canada | CAN | 5,740,658 | 1,003,307 |
| French Exclusive Economic Zone (French Polynesia) | 8440 | France | PYF | 4,766,689 | 295,848 |
| New Zealand Exclusive Economic Zone | 8455 | New Zealand | NZL | 4,104,551 | 265,428 |
| Japanese Exclusive Economic Zone | 8487 | Japan | JPN | 4,066,513 | 95,820 |
| United States Exclusive Economic Zone (Alaska) | 8463 | United States |  | 3,682,912 | 223,448 |
| Brazilian Exclusive Economic Zone | 8464 | Brazil | BRA | 3,205,183 | 119,012 |
| Mexican Exclusive Economic Zone | 8429 | Mexico | MEX | 3,187,013 | 66,506 |

By sovereign state, largest total area first:

| `sovereign1` | Zones | km² |
|---|---:|---:|
| United States | 15 | 12,167,100 |
| France | 23 | 10,061,267 |
| Australia | 6 | 8,993,463 |
| Russia | 1 | 7,730,566 |
| New Zealand | 4 | 6,712,792 |
| Indonesia | 1 | 6,019,205 |
| United Kingdom | 18 | 5,882,272 |
| Canada | 2 | 5,765,430 |
| Japan | 3 | 4,281,860 |
| Brazil | 2 | 3,677,664 |
| Chile | 3 | 3,668,775 |
| Kiribati | 3 | 3,440,220 |

## Quirks

- **Zones overlap, by construction.** See the deviation above and the contested areas
  table. Never assume one row per position.
- **The polygons are enormous.** 10,187,894 vertices, up to 1,696,471
  in a single row. The full-resolution file is the default; use
  `marineregions-eez-subdivided.parquet` (112,924 pieces, mean
  95.9 vertices) for point-in-polygon work.
- **4 of 285 source rows are not valid geometry** (ring
  self-intersections). `ST_MakeValid` repaired every one; on the few rows where it
  returned a mixed collection, the zero-area line and point fragments were dropped and
  the total planar area was unchanged.
- **Geometry is split at the antimeridian already.** 3,110 polygon parts, of
  which 0 straddle it: VLIZ's standard variant cuts Russia, the United
  States (Alaska and Hawaii), New Zealand, Fiji, Tuvalu and Kiribati at ±180°. This
  catalog reads that variant, never the `_0_360` one.
- **`AREA_KM2` is the producer's number**, not one measured here, and VLIZ does not say
  how it was computed; an equal-area measurement of the same geometry differs by
  0.008% on the median row and 0.16% at the 90th percentile, with a worst row at 35.9%.
- **Not for navigation or for law.** VLIZ: “Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes. It is developed solely for scientific, educational and research purposes.” VLIZ adds: “VLIZ expresses no opinion about the legal state neither of any country, territory or area nor concerning its delimitation, frontier or borders. The data has no legal value whatsoever.”

## Fixing the data

Corrections go to the producer, not to this mirror: VLIZ takes them at
[info@marineregions.org](mailto:info@marineregions.org) and on its public issue tracker,
[vlizBE/marineregions-issues](https://github.com/vlizBE/marineregions-issues).

## Further reading

- [Marine Regions downloads](https://www.marineregions.org/downloads.php) — the producer's own files, and the form
- [Maritime Boundaries methodology](https://marineregions.org/eezmethodology.php) — baselines, median lines, connection lines
- [Attribute table](https://marineregions.org/eezattribute.php) — the data dictionary every column description here cites
- [Line types](https://marineregions.org/eezlinetype.php) — for the companion boundary collection
- [Licence, terms of use and citation](https://www.marineregions.org/disclaimer.php)
- [MRGID in the Marine Regions gazetteer](https://www.marineregions.org/mrgid.php)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/marine-regions.md)

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Map styles

| Style | What it shows |
|---|---|
| Type of claim (POL_TYPE) (default) | Indigo for a settled 200 NM zone, crimson for an overlapping claim, amber for a joint regime. VLIZ's own `POL_TYPE`, and the first thing to read: an overlapping claim means two or more states claim the same water, so a vessel position there matches more than one row. |
| Settled or contested | The same column read as two classes: indigo where one state's 200 NM claim stands alone, crimson where the area is an overlapping claim or a joint regime. Crimson is reserved catalog-wide for maritime security; it is borrowed here because a contested boundary is the one thing on this map a reader must not miss. |
| Sovereign state (nine largest, rest grouped) | One indigo step per sovereign for the nine states with the most EEZ area in this file, pale violet for everything else. `SOVEREIGN1` has about 150 distinct values, which would make a legend no one can read, so this styles the derived `sovereign_group` column instead. Use `sovereign1` for analysis. |
| Zone area (km²) | Five dark-to-light indigo bands on VLIZ's `AREA_KM2`: under 10 000 km², 10 000-99 999, 100 000-499 999, 500 000-1 999 999, and 2 million km² and over. Shows how much of the world's EEZ area sits in a handful of Pacific and Southern Ocean zones. |
| Outline complexity (vertices per zone) | Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, 20 000-99 999, and 100 000 or more. A quality-control read, and the argument for the subdivided companion file: the heaviest outlines here carry hundreds of thousands of vertices. |
| Plain overlay | Every zone in one low-opacity indigo with a crisper outline, for use as a backdrop under vessel tracks or another collection. No legend, by design. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World EEZ v12](https://www.marineregions.org/downloads.php).
Original files:

- [World EEZ v12 (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_EEZ_v12_20231025_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:eez (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v12 (2023-10-25)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2023). Maritime Boundaries Geodatabase: Maritime Boundaries and Exclusive Economic Zones (200NM), version 12. Available online at https://www.marineregions.org/. https://doi.org/10.14284/632*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
