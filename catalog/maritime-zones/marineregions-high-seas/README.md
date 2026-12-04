# High Seas, Marine Regions v2

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/marineregions-high-seas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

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

So `tools/collections/build_marineregions-high-seas.py` runs end to end and writes
`marineregions-high-seas.parquet`, `marineregions-high-seas-subdivided.parquet` and `marineregions-high-seas.pmtiles` into this
repository's local staging tree, and
[`tools/upload_data.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/upload_data.py)
has nothing of theirs to upload. Flipping to full publication is one constant,
`PUBLISH_DATA` in
[`tools/mrcommon.py`](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/tools/mrcommon.py),
plus a rebuild.

**What would unblock it:** a written answer from info@marineregions.org to the question in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md)
open decision 1 — may this catalog publish a subdivided, re-keyed GeoParquet
derivative of Maritime Boundaries Geodatabase: High Seas, version 2, attributed to VLIZ and keyed on MRGID, with every page
pointing back to marineregions.org? That is a smaller ask than a mirror of the
shapefiles, and it is the thing the catalog needs.

**Get the data meanwhile** from the producer: the [Marine Regions downloads
page](https://www.marineregions.org/downloads.php) (a short form: name, organisation, e-mail, country, user category,
purpose), or the [WFS](https://geo.vliz.be/geoserver/MarineRegions/wfs) layer `MarineRegions:high_seas` — ask VLIZ first, per its
access constraint.

## What a row is

This layer holds one row: the whole high seas, as one MultiPolygon. The WFS reported
`numberMatched` = 1 for layer `MarineRegions:high_seas` at build time, and
one feature was read, so nothing was dropped: this layer genuinely holds a single
feature, unlike its five siblings.

| Column | Value |
|---|---|
| `mrgid` | [63203](https://marineregions.org/mrgid/63203) |
| `name` | High Seas |
| `source` | [https://marineregions.org/eezmethodology.php](https://marineregions.org/eezmethodology.php) |
| `area_km2` | 222,496,418 |
| `part_count` | 21 |
| `vertex_count` | 503,180 |

[VLIZ](https://www.marineregions.org/)'s definition:

> “The area of the seas that is not included in the exclusive economic zone, in the territorial sea or in the internal waters of a State, or in the archipelagic waters of an archipelagic State.”

and the layer abstract:

> “The United Nations Convention on the Law of the Sea describes the high seas as ‘all parts of the sea that are not included in the exclusive economic zone, in the territorial sea or in the internal waters of a State, or in the archipelagic waters of an archipelagic State.’”

The [methodology page](https://marineregions.org/eezmethodology.php) adds one thing the sources page does not: the
High Seas and Extended Continental Shelves layers "are based on version 11 of the
Maritime Boundaries dataset", while the EEZ, territorial sea, contiguous zone, internal
waters and archipelagic waters in this catalog are version 12. So this polygon is the
complement of a slightly older set of EEZs than the ones in
[marineregions-eez](../marineregions-eez/README.md), and a position within a few hundred
metres of an EEZ outer limit can in principle match both or neither.

## The parts, and the enclaves

The high seas are not contiguous. 21 parts, the largest six by area:

| Longitude | Latitude | Vertices |
|---|---|---:|
| -180.0 to 180.0 | -85.6 to 63.3 | 428,021 |
| -180.0 to 180.0 | 72.9 to 90.0 | 4,653 |
| 143.8 to 180.0 | -1.6 to 51.5 | 26,935 |
| 125.6 to 142.3 | 7.8 to 22.5 | 11,072 |
| -6.6 to 10.3 | 64.4 to 77.0 | 3,855 |
| 157.3 to 174.9 | -11.8 to 3.2 | 6,086 |

The first two span the full longitude range because they encircle a pole (the main body
reaches the Antarctic coast, and the Arctic body reaches the North Pole), not because
they straddle the antimeridian. The build checked every part and found
0 straddling it: where the high seas meet ±180° the polygon is already
cut there, because this catalog reads VLIZ's standard -180..180 variant and never the
`_0_360` one.

The small parts are the high-seas enclaves: water outside every EEZ but surrounded
by it. They are where flag-state-only jurisdiction applies in the middle of otherwise
national seas, and they are the reason this collection is worth joining to at all.

## Where this sits among the six

Innermost to outermost: [internal waters](../marineregions-internal-waters/README.md) → [archipelagic waters](../marineregions-archipelagic-waters/README.md) → [territorial sea, 12 NM](../marineregions-territorial-sea-12nm/README.md) → [contiguous zone, 24 NM](../marineregions-contiguous-zone-24nm/README.md) → [EEZ, 200 NM](../marineregions-eez/README.md) → **this collection**.

The zones **nest**: “Please note that for the delineation of our EEZ, we include the archipelagic waters, internal waters and territorial seas of each country. This is a deviation from the UNCLOS EEZ definition.” A position in internal waters is therefore inside the
territorial sea, the contiguous zone and the EEZ polygon as well. Label from the
innermost match outwards (internal_waters → archipelagic_waters → territorial_sea → contiguous_zone → eez → high_seas); do not treat a match in any one of these
collections as exclusive. The lines between the polygons are
[marineregions-eez-boundaries](../marineregions-eez-boundaries/README.md), and
[derived/maritime-zones-lookup](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md)
is the flat precedence-resolved table this catalog will build from all six.

## Coverage and accuracy

`AREA_KM2` is 222,496,418 km², about 61.6% of the ocean by the commonly cited
361 million km² figure. Measured here on a cylindrical equal-area projection, the same
geometry comes to 222,496,551.0 km².

The source row is not valid geometry (`ST_IsValid` is false: ring self-touches where
parts meet). `ST_MakeValid` repaired it, the result was reduced to its polygonal parts,
and 503,180 of the source's 503,203 vertices survive with the
planar area unchanged.

## Quirks

- Every style is monochrome and no legend can be derived, since this collection holds
  one row; see [Map styles](#map-styles) below, and the three descriptions, which say so.
- This polygon is built from version 11 EEZs, as noted above; the siblings here are
  version 12.
- Join against the subdivided companion, not this file: the one
  503,180-vertex geometry defeats bbox pruning entirely, while the companion has
  4,436 pieces of at most 256 vertices.
- Better still, an anti-join against [marineregions-eez](../marineregions-eez/README.md)
  is cheaper than joining this file directly, since "High seas" is the complement of the
  EEZ layer. Its answer also agrees with that collection exactly, because it uses the
  same v12 polygons this one does not. The [agent guide](AGENTS.md) gives both forms.
- The polygon includes the Southern Ocean to the Antarctic coast, where no EEZ is
  claimed under the Antarctic Treaty System, and the central Arctic Ocean.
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
- [UNCLOS Part VII, High Seas](https://www.un.org/depts/los/convention_agreements/texts/unclos/part7.htm)
- [The BBNJ Agreement](https://www.un.org/bbnjagreement/en), the 2023 treaty on marine
  biodiversity of areas beyond national jurisdiction, which is the law that applies in
  this polygon

## Files

None. This collection carries no data assets; see the license notice above and the
`source`-role link in [collection.json](collection.json) for the producer's own download.

## Map styles

| Style | What it shows |
|---|---|
| The high seas (default) | The one feature in deep indigo at moderate opacity, with a thin outline. This collection holds a single global polygon, so no `match` or `step` style is possible and the data browser can derive no legend: there is exactly one class. Read it as “where no state's EEZ reaches”. |
| Low-opacity wash | The same feature at low opacity and with no outline, for laying under vessel tracks, traffic density or another collection without hiding them. The enclaves surrounded by EEZ (the Banana Hole, the Peanut Hole, the Donut Hole in the Bering Sea) are easiest to pick out in this style. No legend, as above. |
| Edge of national jurisdiction | Almost no fill and a bright, heavy outline, which turns the collection into a map of the outer limit of every EEZ in the world seen from the other side. Pair it with the EEZ collection's own styles. No legend, as above. |

## Source and license

Producer: [Flanders Marine Institute (VLIZ)](https://www.marineregions.org/).
Original source: [World High Seas v2](https://www.marineregions.org/downloads.php).
Original files:

- [World High Seas v2 (GeoPackage zip, form-gated page; not fetched by the build)](https://www.marineregions.org/download_file.php?name=World_High_Seas_v2_20241010_gpkg.zip)
- [VLIZ MarineRegions WFS, layer MarineRegions:high_seas (GeoJSON; the build's source)](https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:high_seas&outputFormat=application/json&srsName=EPSG:4326)

Mirrored release: **v2 (2024-10-10)**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Download form: 'This dataset is licensed under a Creative Commons Attribution 4.0 International License.' VLIZ asks users not to make products available for download elsewhere and to refer to marineregions.org. Permission to mirror not yet obtained (open decision). Verified on the download form and the disclaimer 2026-12-04. VLIZ adds: 'Marine Regions is not meant to be used for legal, economical (in the sense of exploration of natural resources) or navigational purposes', and 'The data has no legal value whatsoever.' The build reads the registration-free WFS, whose GetCapabilities AccessConstraints say 'Please contact VLIZ if you want to use a layer'; the download_file.php links are an HTML form (name, organisation, e-mail, country, user category, purpose) and cannot be fetched by a build.

Attribution: *Flanders Marine Institute (VLIZ). Marine Regions, https://www.marineregions.org/*

Cite as: *Flanders Marine Institute (2024). Maritime Boundaries Geodatabase: High Seas, version 2. Available online at https://www.marineregions.org/. https://doi.org/10.14284/696*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
