# Archipelagic Waters, Marine Regions v4

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-archipelagic-waters/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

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

So `tools/collections/build_marineregions-archipelagic-waters.py` runs end to end and writes
`marineregions-archipelagic-waters.parquet`, `marineregions-archipelagic-waters-subdivided.parquet` and `marineregions-archipelagic-waters.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: Archipelagic Waters, version 4, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:eez_archipelagic_waters` — ask VLIZ first, per its
access constraint.

## What a row is

One archipelagic-waters polygon: the water enclosed between an archipelagic baseline and
the coastlines of the islands inside it. 23 rows, all 23 with
geometry, all tiled; `mrgid` is unique and never null. The WFS reported `numberMatched` =
23 for layer `MarineRegions:eez_archipelagic_waters` and 23 features
were read, so nothing was dropped.

[VLIZ](https://www.marineregions.org/)'s definition:

> “The area of the seas enclosed between the landward side of the Archipelagic baselines and the seaward side of the normal baselines (coastline).”

and the layer abstract:

> “Archipelagic Waters are waters falling within archipelagic baselines.”

`pol_type` is constant: every row carries `Archipelagic waters`. Archipelagic baselines
themselves are in the
[boundary collection](../marineregions-eez-boundaries/README.md) under
`line_type = 'Archipelagic baseline'`, defined by VLIZ as baselines "established by a
state, sourced from the United Nations' [DOALOS](https://www.un.org/depts/los/index.htm)
repository (see UNCLOS part IV, article 47)".

## Every row in the collection

Small enough to print in full, largest first:

| `geoname` | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---|---|---:|---:|
| Indonesian Archipelagic Waters | Indonesia | IDN | 3,093,877 | 1,688,520 |
| Papua New Guinean Archipelagic Waters | Papua New Guinea | PNG | 718,016 | 56,651 |
| Philippine Archipelagic Waters | Philippines | PHL | 591,370 | 520,050 |
| Bahamian Archipelagic Waters | Bahamas | BHS | 236,668 | 28,669 |
| Fijian Archipelagic Waters | Fiji | FJI | 156,078 | 9,438 |
| Solomon Island Archipelagic Waters | Solomon Islands | SLB | 129,096 | 26,103 |
| Marshallese Archipelagic Waters | Marshall Islands | MHL | 108,577 | 63,300 |
| Maldivian Archipelagic Waters | Maldives | MDV | 71,547 | 31,019 |
| Vanuatuan Archipelagic Waters | Vanuatu | VUT | 70,824 | 6,258 |
| Dominican (Republic) Archipelagic Waters | Dominican Republic | DOM | 49,825 | 2,956 |
| Cabo Verdean Archipelagic Waters | Cape Verde | CPV | 35,927 | 16,769 |
| Kiribati Archipelagic Waters (Gilbert Islands) | Kiribati | KIR | 30,632 | 2,822 |
| Jamaican Archipelagic Waters | Jamaica | JAM | 22,029 | 1,814 |
| Comoran Archipelagic Waters | Comores | COM | 12,619 | 1,523 |
| Seychellois Archipelagic Waters | Seychelles | SYC | 8,559 | 2,317 |
| Trinidadian and Tobagonian Archipelagic Waters | Trinidad and Tobago | TTO | 7,154 | 1,483 |
| Mauritian Archipelagic Waters (Chagos Archipelago) | Republic of Mauritius |  | 6,582 | 3,910 |
| São Toméan Archipelagic Waters | Sao Tome and Principe | STP | 3,870 | 661 |
| Tuvaluan Archipelagic Waters | Tuvalu | TUV | 3,858 | 508 |
| Antiguan and Barbudan Archipelagic Waters | Antigua and Barbuda | ATG | 3,192 | 928 |
| Saint Vincentian Archipelagic Waters | Saint Vincent and the Grenadines | VCT | 1,472 | 847 |
| Mauritian Archipelagic Waters | Republic of Mauritius | MUS | 1,329 | 15,862 |
| Grenadian Archipelagic Waters | Grenada | GRD | 542 | 695 |

| `territory_class` | Rows |
|---|---:|
| sovereign state | 21 |
| dependency or territory | 2 |

## Where this sits among the six

Innermost to outermost: [internal waters](../marineregions-internal-waters/README.md) → **this collection** → [territorial sea, 12 NM](../marineregions-territorial-sea-12nm/README.md) → [contiguous zone, 24 NM](../marineregions-contiguous-zone-24nm/README.md) → [EEZ, 200 NM](../marineregions-eez/README.md) → [high seas](../marineregions-high-seas/README.md).

The zones **nest**: “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” A position in internal waters is therefore inside the
territorial sea, the contiguous zone and the EEZ polygon as well. Label from the
innermost match outwards (internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas); do not treat a match in any one of these
collections as exclusive. The lines between the polygons are
[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md), and
[derived/maritime-zones-lookup](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)
is the flat precedence-resolved table this catalog will build from all six.

`mrgid_eez` is the MRGID of the EEZ polygon these waters sit inside, populated on
23 of 23 rows.

## Coverage

22 sovereign states, 23 polygons, 5,363,643 km² in
total by VLIZ's `AREA_KM2`, from 542 to 3,093,877 km²
(median 30,632). The largest row alone is 57.7% of the total.
1 row carries no `ISO_TER1` code.

This is near-complete for declared archipelagic states, because the declarations are
lodged with the United Nations
[DOALOS](https://www.un.org/depts/los/index.htm) repository and VLIZ works from that list
(see the [methodology](https://marineregions.org/eezmethodology.php)). A state that has islands but has not declared
archipelagic baselines does not appear, and should not.

## Quirks

- **Few rows, enormous geometry.** 2,483,103 vertices over 23 rows.
  Use the subdivided companion for point-in-polygon work; a naive join against the full
  file reads megabytes per probe.
- **It nests inside the territorial sea and the EEZ polygons.**
  “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” Archipelagic waters and
  [internal waters](../marineregions-internal-waters/README.md) can also overlap, since a
  state may declare both; take the innermost match.
- **Passage rights differ from internal waters.** Archipelagic sea lanes passage applies
  here; it does not in internal waters. The geometry does not identify which lanes apply:
  no open global archipelagic-sea-lane layer is in this catalog.
- **0 of 23 source rows are not valid geometry** (and
  `ST_MakeValid` repaired any that were).
- **Geometry is split at the antimeridian already**, with 557 polygon parts, of
  which 0 straddle it; Fiji and Kiribati are the rows that need it.
- **`AREA_KM2` is VLIZ's figure**, not measured here; an equal-area measurement of the
  same geometry differs by 0.019% on the median row and 0.1% at the 90th percentile, with a worst row at 0.1%.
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
| Archipelagic state (default) | One magenta-violet step per state for the nine with the most archipelagic water in this file, muted mauve for the rest. With about two dozen rows this is close to a complete list of the world's archipelagic states, and Indonesia alone holds more than half the area. |
| Archipelagic state or dependency | Dark violet where the archipelago is a state in its own right, light violet where it is a dependency or overseas island group governed from elsewhere. Derived by comparing VLIZ's `TERRITORY1` with `SOVEREIGN1`; only a couple of rows fall in the second class. |
| Enclosed area (km²) | Five dark-to-light bands on VLIZ's `AREA_KM2`: under 10 000 km², 10 000-99 999, 100 000-499 999, 500 000-1 999 999, and 2 million km² and over. The top band is Indonesia on its own; the smallest rows are single island groups. |
| Outline complexity (vertices per polygon) | Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, 20 000-99 999, and 100 000 or more. An archipelagic polygon has a straight outer baseline and a landward edge that traces every island in the group, so a handful of rows here carry over a million vertices between them. |
| Plain overlay | Every archipelagic-waters polygon in one low-opacity violet with a crisp outline, for use as a backdrop under vessel tracks. No legend, by design. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World Archipelagic Waters v4](https://www.marineregions.org/downloads.php).
Original files:

- [World Archipelagic Waters v4 (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_Archipelagic_Waters_v4_20231025_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:eez_archipelagic_waters (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez_archipelagic_waters&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v4 (2023-10-25)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2023). Maritime Boundaries Geodatabase: Archipelagic Waters, version 4. Available online at https://www.marineregions.org/. https://doi.org/10.14284/629*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
