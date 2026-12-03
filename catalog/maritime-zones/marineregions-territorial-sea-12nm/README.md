# Territorial Seas (12 NM), Marine Regions v4

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-territorial-sea-12nm/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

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

So `tools/collections/build_marineregions-territorial-sea-12nm.py` runs end to end and writes
`marineregions-territorial-sea-12nm.parquet`, `marineregions-territorial-sea-12nm-subdivided.parquet` and `marineregions-territorial-sea-12nm.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: Territorial Seas (12NM), version 4, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:eez_12nm` — ask VLIZ first, per its
access constraint.

## What a row is

One territorial sea as VLIZ delineates it: the belt from the baseline out to 12 nautical
miles, clipped against the neighbours' belts. 230 rows, all 230
with geometry, all tiled; `mrgid` is unique and never null. The WFS reported
`numberMatched` = 230 for layer `MarineRegions:eez_12nm` and
230 features were read, so nothing was dropped.

VLIZ's definition:

> “Area enclosed within the maritime delimitations of a coastal state extending 12 Nautical Miles seawards from the baselines (normal and straight where available).”

and the layer abstract:

> “Territorial seas are a belt of coastal waters extending at most 12 nautical miles (22.2 km; 13.8 mi) from the baseline (usually the mean low-water mark) of a coastal state.”

`pol_type` is the constant Territorial Seas (12NM), version 4 marker:
every row carries `12NM`. Unlike the
[EEZ collection](../marineregions-eez/README.md) there are no overlapping-claim or
joint-regime rows here, so a position normally matches exactly one territorial sea.

## Where this sits among the six

Innermost to outermost: [internal waters](../marineregions-internal-waters/README.md) → [archipelagic waters](../marineregions-archipelagic-waters/README.md) → **this collection** → [contiguous zone, 24 NM](../marineregions-contiguous-zone-24nm/README.md) → [EEZ, 200 NM](../marineregions-eez/README.md) → [high seas](../marineregions-high-seas/README.md).

The zones **nest**: “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” A position in internal waters is therefore inside the
territorial sea, the contiguous zone and the EEZ polygon as well. Label from the
innermost match outwards (internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas); do not treat a match in any one of these
collections as exclusive. The lines between the polygons are
[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md), and
[derived/maritime-zones-lookup](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)
is the flat precedence-resolved table this catalog will build from all six.

`mrgid_eez` is the hinge: it is the MRGID of the EEZ polygon this belt sits inside, so
`JOIN marineregions-eez ON mrgid_eez = mrgid` gives the sovereign context without a
second spatial join. It is populated on 230 of 230 rows, and it
equals this row's own `mrgid` on only 2 of them.

## Coverage

230 belts, held by 153 distinct `sovereign1` values,
8,996,335 km² in total by VLIZ's `AREA_KM2`, from 13 to
786,831 km² (median 11,453). 18 rows carry
no `ISO_TER1` code.

| `territory_class` | Rows |
|---|---:|
| sovereign state | 152 |
| dependency or territory | 78 |

Largest belts:

| `geoname` | MRGID | `sovereign1` | `iso_ter1` | km² | Vertices |
|---|---:|---|---|---:|---:|
| Russian 12 NM | 49031 | Russia | RUS | 786,831 | 136,129 |
| Australian 12 NM | 49052 | Australia | AUS | 646,913 | 1,238,622 |
| United States 12 NM (Alaska) | 49177 | United States |  | 451,492 | 240,752 |
| United States 12 NM | 49171 | United States | USA | 293,047 | 219,074 |
| Indonesian 12 NM | 49204 | Indonesia | IDN | 282,871 | 33,591 |
| Japanese 12 NM | 49201 | Japan | JPN | 247,194 | 40,500 |
| Canadian 12 NM | 49205 | Canada | CAN | 246,801 | 41,026 |
| French 12 NM (French Polynesia) | 49155 | France | PYF | 236,143 | 184,945 |
| Mexican 12 NM | 49147 | Mexico | MEX | 235,510 | 59,355 |
| Greek 12 NM | 49020 | Greece | GRC | 184,446 | 287,795 |

Smallest:

| `geoname` | MRGID | `sovereign1` | km² |
|---|---:|---|---:|
| Bosnian and Herzegovinian 12 NM | 49239 | Bosnia and Herzegovina | 13 |
| Monégasque 12 NM | 49212 | Monaco | 74 |
| Jordanian 12 NM | 49203 | Jordan | 97 |
| Slovenian 12 NM | 49238 | Slovenia | 182 |
| Dutch 12 NM (Sint-Maarten) | 49213 | Netherlands | 452 |

By sovereign state, largest total area first:

| `sovereign1` | Belts | km² |
|---|---:|---:|
| United States | 12 | 872,733 |
| Russia | 1 | 786,831 |
| Australia | 6 | 667,691 |
| France | 18 | 452,802 |
| Indonesia | 1 | 282,871 |
| Japan | 1 | 247,194 |
| Canada | 1 | 246,801 |
| Mexico | 1 | 235,510 |
| New Zealand | 4 | 221,441 |
| Denmark | 3 | 195,233 |
| Greece | 1 | 184,446 |
| India | 2 | 181,766 |

## Quirks

- **It nests inside the EEZ polygon.** See above; this is the single most common mistake
  a reader makes with this family.
- **A 12 NM belt is not 12 NM wide everywhere.** Where neighbours are closer than 24 NM
  apart the belts are cut at the median line or the treaty line; where a state claims
  straight baselines the belt starts from those, not from the coast. The
  [methodology](https://marineregions.org/eezmethodology.php) explains both.
- **Width claims differ from the model.** VLIZ draws 12 NM for every coastal state. A
  handful of states claim a different breadth in national law; this layer does not record
  that, and VLIZ states the data "has no legal value whatsoever".
- **7 of 230 source rows are not valid geometry.**
  `ST_MakeValid` repaired each one and the polygonal parts were kept.
- **Geometry is split at the antimeridian already** — 767 polygon parts, of
  which 0 straddle it. This catalog reads VLIZ's standard -180..180
  variant, never the `_0_360` one.
- **`AREA_KM2` is VLIZ's figure**, not measured here; an equal-area measurement of the
  same geometry differs by 0.005% on the median row and 0.08% at the 90th percentile, with a worst row at 4.9%.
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
| Sovereign state (nine largest, rest grouped) (default) | One blue-indigo step per sovereign state for the nine with the most territorial-sea area in this file, slate for the rest. `SOVEREIGN1` has about 160 distinct values here, so the legend is built from the derived `sovereign_group` column; analyse on `sovereign1`. |
| Sovereign state or dependency | Dark blue where the territorial sea belongs to a state in its own right, light blue where it belongs to a dependency, overseas territory or island group governed by another state. Derived by comparing VLIZ's `TERRITORY1` with `SOVEREIGN1`, and a quick read of how much coastal jurisdiction is held at a distance. |
| Zone area (km²) | Four dark-to-light bands on VLIZ's `AREA_KM2`: under 10 000 km², 10 000-99 999, 100 000-499 999, and 500 000 km² and over. A 12 NM belt is the same width everywhere, so this is really a map of coastline length and island count, not of entitlement. |
| Outline complexity (vertices per zone) | Four bands on the derived `vertex_count`: under 2 000 vertices, 2 000-19 999, 20 000-99 999, and 100 000 or more. Fjords, reefs and archipelagos make a 12 NM belt far heavier than its area suggests, which is why the subdivided companion file exists. |
| Plain overlay | Every territorial sea in one low-opacity blue-indigo with a crisp outline, for use as a backdrop under vessel tracks or another collection. No legend, by design. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World 12 nm Zone v4](https://www.marineregions.org/downloads.php).
Original files:

- [World 12 nm Zone v4 (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_12NM_v4_20231025_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:eez_12nm (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez_12nm&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v4 (2023-10-25)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2023). Maritime Boundaries Geodatabase: Territorial Seas (12NM), version 4. Available online at https://www.marineregions.org/. https://doi.org/10.14284/633*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
