# Contiguous Zones (24 NM), Marine Regions v4

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-contiguous-zone-24nm/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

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

So `tools/collections/build_marineregions-contiguous-zone-24nm.py` runs end to end and writes
`marineregions-contiguous-zone-24nm.parquet`, `marineregions-contiguous-zone-24nm-subdivided.parquet` and `marineregions-contiguous-zone-24nm.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: Contiguous Zones (24NM), version 4, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:eez_24nm` — ask VLIZ first, per its
access constraint.

## What a row is

One contiguous zone, drawn as the band between 12 and 24 nautical miles from the
baseline. 220 rows, all 220 with geometry, all tiled; `mrgid` is
unique and never null. The WFS reported `numberMatched` = 220 for layer
`MarineRegions:eez_24nm` and 220 features were read, so nothing was
dropped.

VLIZ's definition, which contains the trap:

> “Area enclosed within the maritime delimitations of a coastal state extending 24 Nautical Miles seawards from the baselines (normal and straight where available) and excluding the 12 nautical miles zone.”

and the layer abstract:

> “The Contiguous Zone is a band of water extending from the outer edge of the territorial sea to up to 24 nautical miles (44.4 km; 27.6 mi) from the baseline.”

`pol_type` is constant: every row carries `24NM`.

### The ring

Because the 12 NM zone is excluded, a contiguous-zone polygon has a hole in it wherever
the coast is open water, and a crescent shape wherever it is not.
212 of 220 rows are measurably non-convex for that reason. Two
consequences for a join:

- **A near-shore position does not match.** Anything inside 12 NM is in the
  [territorial sea](../marineregions-territorial-sea-12nm/README.md), not here. Testing
  only this collection for "within 24 NM of the coast" gives the wrong answer for every
  position inside 12 NM.
- **"Within 24 NM" needs both collections.** Union this one with the territorial sea, or
  use the precedence chain below.

## Where this sits among the six

Innermost to outermost: [internal waters](../marineregions-internal-waters/README.md) → [archipelagic waters](../marineregions-archipelagic-waters/README.md) → [territorial sea, 12 NM](../marineregions-territorial-sea-12nm/README.md) → **this collection** → [EEZ, 200 NM](../marineregions-eez/README.md) → [high seas](../marineregions-high-seas/README.md).

The zones **nest**: “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” A position in internal waters is therefore inside the
territorial sea, the contiguous zone and the EEZ polygon as well. Label from the
innermost match outwards (internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas); do not treat a match in any one of these
collections as exclusive. The lines between the polygons are
[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md), and
[derived/maritime-zones-lookup](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)
is the flat precedence-resolved table this catalog will build from all six.

`mrgid_eez` is the MRGID of the EEZ polygon this ring sits inside — populated on
220 of 220 rows — so the sovereign context is a key join, not a
second spatial one.

## Coverage

220 zones, held by 149 distinct `sovereign1` values,
8,746,172 km² in total by VLIZ's `AREA_KM2`, from 14 to
740,917 km² (median 13,273). 14 rows carry
no `ISO_TER1` code.

| `territory_class` | Rows |
|---|---:|
| sovereign state | 148 |
| dependency or territory | 72 |

Largest zones:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
| Russian 24 NM | 49264 | Russia | RUS | 740,917 | 51,189 |
| Australian 24 NM | 49285 | Australia | AUS | 566,312 | 1,336,097 |
| French 24 NM (French Polynesia) | 49388 | France | PYF | 349,720 | 336,979 |
| United States 24 NM (Alaska) | 49409 | United States |  | 306,642 | 72,978 |
| Japanese 24 NM | 49432 | Japan | JPN | 268,756 | 58,657 |
| Indonesian 24 NM | 49435 | Indonesia | IDN | 262,303 | 62,299 |
| Mexican 24 NM | 49380 | Mexico | MEX | 241,388 | 51,923 |
| Canadian 24 NM | 49436 | Canada | CAN | 221,613 | 55,558 |
| United States 24 NM | 49403 | United States | USA | 190,996 | 42,356 |
| Micronesian 24 NM | 49279 | Micronesia | FSM | 182,066 | 187,606 |

By sovereign state, largest total area first:

| `sovereign1` | Zones | km² |
|---|---:|---:|
| Russia | 1 | 740,917 |
| United States | 12 | 702,106 |
| France | 18 | 602,790 |
| Australia | 6 | 602,788 |
| Japan | 1 | 268,756 |
| Indonesia | 1 | 262,303 |
| New Zealand | 4 | 258,863 |
| Mexico | 1 | 241,388 |
| Canada | 1 | 221,613 |
| United Kingdom | 12 | 186,674 |
| Micronesia | 1 | 182,066 |
| Denmark | 3 | 178,911 |

## Quirks

- **The polygons are rings.** See above. This is the quirk that will bite.
- **Not every state claims one.** 220 rows here against
  230 in the territorial-sea layer. A missing state has made no claim VLIZ
  records.
- **It nests inside the EEZ polygon**, which includes it: “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.”
- **6 of 220 source rows are not valid geometry.**
  `ST_MakeValid` repaired each one and only the polygonal parts were kept.
- **Geometry is split at the antimeridian already** — 623 polygon parts, of
  which 0 straddle it. This catalog reads VLIZ's standard -180..180
  variant.
- **`AREA_KM2` is VLIZ's figure**, not measured here; an equal-area measurement of the
  same geometry differs by 0.002% on the median row and 0.02% at the 90th percentile, with a worst row at 2.0%.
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
| Sovereign state (nine largest, rest grouped) (default) | One blue step per sovereign state for the nine with the most contiguous-zone area in this file, grey-blue for the rest. The legend comes from the derived `sovereign_group` column because `SOVEREIGN1` has too many values to read; analyse on `sovereign1`. |
| Sovereign state or dependency | Dark blue where the zone belongs to a state in its own right, light blue where it belongs to a dependency or overseas territory. Derived by comparing VLIZ's `TERRITORY1` with `SOVEREIGN1`: customs and immigration enforcement in a dependency's contiguous zone is exercised by the sovereign named in `sovereign1`. |
| Ring area (km²) | Four dark-to-light bands on VLIZ's `AREA_KM2`: under 10 000 km², 10 000-99 999, 100 000-499 999, and 500 000 km² and over. Because the zone is drawn as a ring from 12 to 24 NM, the area tracks coastline length, not the size of any state's waters. |
| Outline complexity (vertices per zone) | Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, 20 000-99 999, and 100 000 or more. A ring has an inner and an outer edge, so these polygons carry roughly twice the detail of a solid zone of the same width, which is why the subdivided companion exists. |
| Plain overlay | Every contiguous zone in one low-opacity blue with a crisp outline, for use as a backdrop under vessel tracks. The ring shape is clearest in this style. No legend, by design. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World 24 nm Zone v4](https://www.marineregions.org/downloads.php).
Original files:

- [World 24 nm Zone v4 (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_24NM_v4_20231025_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:eez_24nm (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez_24nm&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v4 (2023-10-25)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2023). Maritime Boundaries Geodatabase: Contiguous Zones (24NM), version 4. Available online at https://www.marineregions.org/. https://doi.org/10.14284/630*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
