# Internal Waters, Marine Regions v4

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-internal-waters/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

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

So `tools/collections/build_marineregions-internal-waters.py` runs end to end and writes
`marineregions-internal-waters.parquet`, `marineregions-internal-waters-subdivided.parquet` and `marineregions-internal-waters.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: Internal Waters, version 4, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:eez_internal_waters` — ask VLIZ first, per its
access constraint.

## What a row is

One internal-waters polygon: the water between a state's straight baseline and its
coastline. 113 rows, all 113 with geometry, all tiled; `mrgid` is
unique and never null. The WFS reported `numberMatched` = 113 for layer
`MarineRegions:eez_internal_waters` and 113 features were read, so nothing was
dropped.

VLIZ's definition:

> “The area of the seas enclosed between the landward side of the Straight baselines and the seaward side of the normal baselines (coastline).”

and the layer abstract:

> “Internal Waters are the waters on the landward side of the baseline of a nation’s territorial waters, except in archipelagic states. It includes waterways such as rivers and canals, and sometimes the water within small bays.”

`pol_type` is constant: every row carries `Internal waters`.

A state can appear more than once, because VLIZ keys the polygon on the territory rather
than on the state: France (13), United Kingdom (5), Norway (4), Denmark (3), Kiribati (3), Portugal (3), Australia (2), Spain (2), Ecuador (2).

## Where this sits among the six

Innermost to outermost: **this collection** → [archipelagic waters](../marineregions-archipelagic-waters/README.md) → [territorial sea, 12 NM](../marineregions-territorial-sea-12nm/README.md) → [contiguous zone, 24 NM](../marineregions-contiguous-zone-24nm/README.md) → [EEZ, 200 NM](../marineregions-eez/README.md) → [high seas](../marineregions-high-seas/README.md).

The zones **nest**: “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” A position in internal waters is therefore inside the
territorial sea, the contiguous zone and the EEZ polygon as well. Label from the
innermost match outwards (internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas); do not treat a match in any one of these
collections as exclusive. The lines between the polygons are
[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md), and
[derived/maritime-zones-lookup](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)
is the flat precedence-resolved table this catalog will build from all six.

`mrgid_eez` is the MRGID of the EEZ polygon these waters sit inside. It is populated on
113 of 113 rows.

## Coverage, and what absence means

113 polygons, held by 85 distinct `sovereign1` values,
6,243,050 km² in
total by VLIZ's `AREA_KM2`, from 0 to 2,614,271 km²
(median 10,161). 1 row carries `AREA_KM2` = 0, which is
rounding to the nearest whole square kilometre, not an empty polygon.

Internal waters appear here only where VLIZ had a straight-baseline or archipelagic
declaration, mostly from the United Nations
[DOALOS](https://www.un.org/depts/los/index.htm) repository, per the
[methodology](https://marineregions.org/eezmethodology.php). So:

- An absent coast reflects an absent declaration, not an absent legal concept. Every
  state has internal waters landward of its normal baseline in law; this layer only maps
  the water that straight baselines enclose seaward of the coastline.
- Several of the largest polygons here rest on baselines that other states formally
  protest, so this layer maps the claim, not whether other states accept it. VLIZ states
  that it "expresses no opinion about the legal state neither of any country, territory or
  area nor concerning its delimitation, frontier or borders" and that the data "has no
  legal value whatsoever".

6 rows carry no `ISO_TER1` code.

| `territory_class` | Rows |
|---|---:|
| sovereign state | 83 |
| dependency or territory | 30 |

Largest polygons:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
| Canadian Internal Waters | 49553 | Canada | CAN | 2,614,271 | 978,506 |
| Russian Internal Waters | 49485 | Russia | RUS | 603,996 | 538,647 |
| Australian Internal Waters | 49567 | Australia | AUS | 257,908 | 175,708 |
| Danish Internal Waters (Greenland) | 49525 | Denmark | GRL | 229,236 | 174,550 |
| Chinese Internal Waters | 49549 | China | CHN | 153,694 | 69,058 |
| Japanese Internal Waters | 49550 | Japan | JPN | 150,737 | 60,352 |
| Indian Internal Waters | 49544 | India | IND | 119,669 | 57,842 |
| Chilean Internal Waters | 49533 | Chile | CHL | 119,641 | 197,266 |
| Myanma Internal Waters | 49546 | Myanmar | MMR | 111,800 | 53,040 |
| Brazilian Internal Waters | 49532 | Brazil | BRA | 106,052 | 80,366 |

By sovereign state, largest total area first:

| `sovereign1` | Polygons | km² |
|---|---:|---:|
| Canada | 1 | 2,614,271 |
| Russia | 1 | 603,996 |
| Australia | 2 | 257,935 |
| Denmark | 3 | 246,646 |
| China | 1 | 153,694 |
| Japan | 1 | 150,737 |
| Norway | 4 | 123,910 |
| India | 1 | 119,669 |
| Chile | 1 | 119,641 |
| Myanmar | 1 | 111,800 |
| Brazil | 1 | 106,052 |
| Malaysia | 1 | 102,294 |

## Quirks

- Coverage is partial by design. "Not in internal waters" does not mean "on the high
  side of a baseline".
- It nests inside the territorial sea and the EEZ polygons. “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.”
- This is the most detailed geometry in the family for its area: 4,934,855
  vertices over 113 rows, up to 978,506 in one. Use the subdivided
  companion for point-in-polygon work.
- 2 of 113 source rows are not valid geometry.
  `ST_MakeValid` repaired each one and only the polygonal parts were kept.
- Geometry is split at the antimeridian already: 2,530 polygon parts, of
  which 0 straddle it.
- `AREA_KM2` is VLIZ's figure, not measured here; an equal-area measurement of the
  same geometry differs by 0.051% on the median row and 0.91% at the 90th percentile, with a worst row at 22.6%, and
  1 row carries a value that rounds to 0.
- **Not for navigation or for law.** VLIZ: “Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes. It is developed solely for scientific, educational and research purposes.” VLIZ adds: “VLIZ expresses no opinion about the legal state neither of any country, territory or area nor concerning its delimitation, frontier or borders. The data has no legal value whatsoever.”

## Fixing the data

Corrections go to the producer, not to this catalog. VLIZ takes them at
[info@marineregions.org](mailto:info@marineregions.org) and on its public issue tracker,
[vlizBE/marineregions-issues](https://github.com/vlizBE/marineregions-issues). VLIZ also asks: "If Marine Regions' data is used
for a publication or product, we kindly request to inform us."

## Further reading

- [Marine Regions downloads](https://www.marineregions.org/downloads.php) — the producer's own files, and the form
- [Maritime Boundaries methodology](https://marineregions.org/eezmethodology.php) — baselines, median lines, connection lines, and how each zone is computed
- [Attribute table](https://marineregions.org/eezattribute.php) — the data dictionary every column description cites
- [Licence, terms of use and citation](https://www.marineregions.org/disclaimer.php)
- [MRGID in the Marine Regions gazetteer](https://www.marineregions.org/mrgid.php)
- [UNCLOS, the full text](https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_e.pdf)
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/marine-regions.md)

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Map styles

| Style | What it shows |
|---|---|
| Sovereign state (nine largest, rest grouped) (default) | One violet step per sovereign state for the nine with the most internal-water area in this file, muted lilac for the rest. Canada and Russia dominate: straight baselines across an archipelago or a fjord coast enclose enormous areas. The legend uses the derived `sovereign_group`; analyse on `sovereign1`. |
| Sovereign state or dependency | Dark violet where the internal waters belong to a state in its own right, light violet where they belong to a dependency or overseas territory. Derived by comparing VLIZ's `TERRITORY1` with `SOVEREIGN1`. |
| Enclosed area (km²) | Five dark-to-light violet bands on VLIZ's `AREA_KM2`: under 10 000 km², 10 000-99 999, 100 000-499 999, 500 000-1 999 999, and 2 million km² and over. The top band holds the Canadian Arctic archipelago alone, which is the single most consequential straight-baseline claim in the dataset. |
| Outline complexity (vertices per zone) | Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, 20 000-99 999, and 100 000 or more. Internal waters follow a fjord, delta or island coastline on one side and a straight baseline on the other, so they are the most detailed polygons in the family relative to their area. |
| Plain overlay | Every internal-waters polygon in one low-opacity violet with a crisp outline, for use as a backdrop under vessel tracks or a port collection. No legend, by design. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World Internal Waters v4](https://www.marineregions.org/downloads.php).
Original files:

- [World Internal Waters v4 (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_Internal_Waters_v4_20231025_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:eez_internal_waters (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez_internal_waters&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v4 (2023-10-25)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2023). Maritime Boundaries Geodatabase: Internal Waters, version 4. Available online at https://www.marineregions.org/. https://doi.org/10.14284/631*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
