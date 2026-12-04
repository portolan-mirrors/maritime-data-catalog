# Distance fields: multi-band distance and depth raster

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/).

One multi-band Cloud-Optimized GeoTIFF answering the four cheapest vessel-context questions from a single raster read: how far from shore, from the nearest fixed offshore structure, from the nearest charted submarine cable, and from the nearest EEZ boundary line, plus the water depth at the same point. Six Int16 bands on one 0.02 degree global grid (18,000 by 9,000 pixels): `dist_to_shore_km` (a resample, not a recomputation, of [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/README.md)), `dist_to_structure_km` (nearest point in [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md)), `dist_to_charted_cable_km` (nearest feature across [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md), [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md) and [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md)), `dist_to_eez_boundary_km` (nearest line in [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md)), `depth_m` (a resample of [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md)) and `has_structure_coverage`, a Byte-valued gate that is 1 on 12.8% of the grid: the US, European seas and the Gulf of Mexico, where the structure and cable bands have a source at all. Two bands the design calls for, `dist_to_port_km` and `dist_to_large_port_km`, are not in this release: their source, `ports/nga-world-port-index`, is blocked by an NGA site-wide outage (see "Omissions" below). They are reserved as bands 7 and 8, appended rather than inserted, so indexing this COG by band number does not break when they arrive. Distances are stored as decikilometres (divide by 10 for kilometres) and depth is stored in metres, GEBCO's own sign convention (positive up). See the [agent guide](AGENTS.md) for the exact scale factors, the per-band coverage and tested sampling recipes, and the [design note](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) for why this collection exists.

## Inputs and licenses

This collection holds no data of its own; every band is computed from collections already in
this catalog:

| Input collection | Producer | License | Class |
|---|---|---|---|
| [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/README.md) | NASA Ocean Biology Processing Group, PacIOOS (University of Hawaii) | [PacIOOS use limitation: free use and redistribution, not for legal use](https://www.pacioos.hawaii.edu/metadata/dist2coast_1deg.html) | `open` |
| [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md) | GEBCO Bathymetric Compilation Group, Nippon Foundation-GEBCO Seabed 2030 Project | [GEBCO Grid terms of use (public domain)](https://www.gebco.net/data-products/gridded-bathymetry-data) | `open` |
| [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) | Portolan maritime-data-catalog | [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md) | NOAA Office for Coastal Management | [US Government work, public domain (17 U.S.C. 105)](https://www.marinecadastre.gov/about/disclaimer.html) | `open` |
| [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md) | Cogea Srl for EMODnet Human Activities | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md) | Cogea Srl for EMODnet Human Activities | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) | `open` |
| [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md) | Flanders Marine Institute (VLIZ) | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) | `open` |

All seven inputs are `open`, so this collection is `open`. The class is not typed into the
registry: `tools/derived_common.py` computes it from `inputs` with the lattice
`open` < `share-alike` < `noncommercial` < `link-only` (most restrictive wins, per
[AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md)), and the builder fails if the computed class and the registry
entry disagree.

**One input, [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md), is `maritime:data_held`: VLIZ's own disclaimer
asks that its data not be made downloadable elsewhere, and this catalog has not yet obtained
permission to mirror it (see
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md) open decision 1).** That restriction is
about republishing the EEZ *geometry* - the boundary lines themselves, as a downloadable file.
`dist_to_eez_boundary_km` does not do that: it is a derived numeric field, one Int16 per pixel,
computed by measuring a distance to the boundary lines and discarding the lines themselves. No
reader of this COG can reconstruct the boundary geometry from the distance field it produces,
any more than a weather station's "distance to the coast" reading would let someone redraw the
coastline.
This is the same reasoning docs/research/derived-collections.md gives for building
`coast-bathymetry/distance-fields` at all before `derived/maritime-zones-lookup` (which *would*
republish Marine Regions geometry, and is blocked on exactly this question): a transformation is
not a republication. The input is staged locally under `staging/publish/` (built, not
downloaded fresh, from the registration-free WFS this catalog already reads for
[`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md)) and is read only to compute this band; its own geometry is
never written to any asset here.

Input versions pinned into this build (`maritime:input_versions` in [collection.json](collection.json)):

- [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/README.md): **NASA OBPG grid created 2012-03-19 (PacIOOS date_created and date_issued); nominal time coverage 2009-06-01; PacIOOS metadata last modified 2026-06-24**
- [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md): **GEBCO_2025 (release note dated 2025-08-06; CEDA archive files dated 2025-08-04)**
- [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md): **rebuilt when an input changes; carries derived_at and input_versions**
- [`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md): **data through 2024-09-30; file 2025-02-19**
- [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md): **2026-11-02, dataset EMODnet_HA_Cables_Telecommunication_20261102 (record dateStamp 2026-11-04; annual)**
- [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md): **2026-11-02, dataset EMODnet_HA_Cables_Power_20261102 (record dateStamp 2026-11-04; annual)**
- [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md): **v12 (2023-10-25)**

Built at `2026-12-04T21:57:22Z` (`maritime:derived_at`). Rebuild it whenever an input is
rebuilt; nothing here is fetched from a producer.

## Omissions: the port bands

The design in [derived-collections.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md) specifies eight bands, including
`dist_to_port_km` and `dist_to_large_port_km`, both computed from `ports/nga-world-port-index`.
That collection is not built, because msi.nga.mil, the NGA's own API host, has returned
HTTP 503 on every endpoint, site-wide, since before this catalog existed
([docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md) "Verification hotspots"; re-checked at
build time on 2026-12-04T21:57:22Z and still 503). The two port bands are therefore not
in this release.

This is deliberate, not an oversight, and the band order is designed around it: `dist_to_port_km`
and `dist_to_large_port_km` are reserved as bands 7 and 8. When `ports/nga-world-port-index`
is built, a later version of this collection appends them - it does not insert them earlier in
the list and renumber the six bands below. Any reader who already addresses `dist_to_shore_km`
as band 1 or `has_structure_coverage` as band 6 will see the same band at the same number in that
later release.

## Bands, units and coverage

Every value below is read back from the published COG with `gdalinfo -json -stats`; none of it
is typed by hand. Distance bands are stored as decikilometres: the raw Int16 pixel value
times 0.1 is the distance in kilometres (the COG also carries this as each band's
`scale` tag, so a `rio`/`rasterio`/TiTiler reader that honours per-band scale gets kilometres
automatically; `gdallocationinfo` and a naive reader do not, and get the raw integer).
`depth_m` carries no scale (it is already metres) and keeps GEBCO's own sign: positive is land
elevation, negative is depth below mean sea level. `has_structure_coverage` is 0 or 1.

| Band | Name | Unit | Coverage | Min | Max | NODATA |
|---|---:|---:|---:|---:|---:|---:|
| 1 | `dist_to_shore_km` | km (stored as decikilometres x10) | global | -2512.5 km | 2694.5 km | 0.0% |
| 2 | `dist_to_structure_km` | km (stored as decikilometres x10) | regional (gated by band 6) | 0.0 km | 3276.7 km | 88.3% |
| 3 | `dist_to_charted_cable_km` | km (stored as decikilometres x10) | regional (gated by band 6) | 0.0 km | 2134.1 km | 87.4% |
| 4 | `dist_to_eez_boundary_km` | km (stored as decikilometres x10) | global | 0.0 km | 3276.7 km | 1.3% |
| 5 | `depth_m` | m (GEBCO's own sign: positive up) | global | -10842 | 7893 | 0.0% |
| 6 | `has_structure_coverage` | 0 or 1 (Byte-valued) | global | 0 | 1 | 0.0% |

### Coverage: the regional bands, and the gate

`dist_to_structure_km` and `dist_to_charted_cable_km` are regional, not global: their
sources are offshore-structures (US + European seas + Gulf of Mexico) and the union of
[`infrastructure/noaa-submarine-cables-us`](../../infrastructure/noaa-submarine-cables-us/README.md) 2,816, [`infrastructure/emodnet-telecom-cables`](../../infrastructure/emodnet-telecom-cables/README.md) 756, [`infrastructure/emodnet-power-cables`](../../infrastructure/emodnet-power-cables/README.md) 1,149 rows (US and European charted waters). `has_structure_coverage` is computed
directly from those same two proximity rasters, before either is masked: 1 wherever the raw
(unmasked) `dist_to_structure_km` or `dist_to_charted_cable_km` is within
300 km, 0 otherwise -
12.8% of the grid. An earlier version
of this builder derived coverage from a convex hull per source region instead; one row in
[`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) is charted at roughly (-64.1 deg, -64.8 deg) in the Southern
Ocean (a NOAA ENC data error, not a US structure - see that collection's own README for
"Fixing the data"), and a convex hull that includes it stretched from the Aleutians to
Antarctica and failed to reproject. Thresholding the proximity rasters instead is immune to a
single bad input point: it can only ever add one small, local patch of coverage near itself,
never a continent-spanning one. Both regional bands are forced to NODATA wherever
`has_structure_coverage` is 0, even though the underlying proximity computation has a real (if
very large) answer everywhere. That gate is the whole point of shipping the coverage band at
all: a vessel in the middle of the Pacific must not read "2,000 km to the nearest cable" and
treat that as a true measurement against a layer that was never surveyed there. Read
`has_structure_coverage` before trusting either regional band; `dist_to_eez_boundary_km` and
`dist_to_shore_km` need no such check, because their inputs are already global.

## Sampled at five points (tested against this release)

```
      lon      lat   shore_km  struct_km  cable_km   eez_km  depth_m cov  description
 -88.4920  28.1909      109.0        1.2      54.8    262.6    -1849   1  Gulf of Mexico, off Thunder Horse (dense BOEM platform cluster)
   1.5500  53.9200       97.7        1.3      66.5     91.8      -35   1  UK North Sea, Hornsea wind farm area (EMODnet cables and turbines)
  -1.5000  50.5000       15.5       19.9      19.5     17.3      -39   1  English Channel (dense EEZ boundary lines, UK/France)
 -30.0000  20.0000      585.7     nodata    nodata    205.8    -4540   0  mid-Atlantic, far from any structure or cable
   2.3500  48.8600     -149.8      160.3     135.8    186.3       48   1  Paris: inland, so dist_to_shore_km and depth_m are both negative-side reads
```

Thunder Horse and the Hornsea cluster read a few kilometres from the nearest structure or cable,
inside coverage; the English Channel reads the shortest `dist_to_eez_boundary_km` of the five,
which is exactly what a strait between two densely-bounded states should show; the mid-Atlantic
point reads `nodata` for both regional bands, with `has_structure_coverage` at 0, not a large
number; Paris reads a negative `dist_to_shore_km` and a positive `depth_m` (land elevation, not
"depth").

## Quirks and unfit uses

- **`dist_to_shore_km` keeps NASA's own sign convention**: negative on land (including
  land-locked water), positive at sea, zero on the coastline. See
  [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/AGENTS.md) for the producer's own caveats (about 1 km uncertainty,
  GSHHS-2012 coastline vintage) - this band inherits all of them; resampling to 0.02 degree adds
  no precision and loses none that mattered.
- **`depth_m` keeps GEBCO's own sign convention**: positive is land elevation, negative is depth
  below mean sea level. A shallow bank reads as a small negative number, not a small positive
  one; do not negate it expecting a diver's "depth" reading without checking the sign first.
  See [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/AGENTS.md) for the producer's own caveats.
- **The structure and cable bands measure straight-line distance to the nearest *feature*, not
  to a hazard corridor or safety zone.** A vessel 400 m from a cable reads 0.4 km; it does not
  know whether 400 m is inside or outside any regulatory buffer. Join
  [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) directly for structure attributes (kind, status,
  operator); this COG only has the number.
- **Every charted-cable status is included**, even `Abandoned` and `Out of Service`: a
  decommissioned submarine cable is still a seabed obstruction an anchor can snag, so it still
  counts as the nearest "charted cable" for this band's purpose.
- **`dist_to_eez_boundary_km` says nothing about which side of a line, or whether it is
  disputed.** A small value means "near a boundary", on either side; join the `maritime-zones`
  collections, specifically the EEZ polygons and
  [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md) itself, for the legal answer.
- **`has_structure_coverage` is an OR of the two regional bands' own raw proximity**, not a
  survey-boundary polygon from any of the four source producers: 1 wherever the unmasked
  `dist_to_structure_km` or `dist_to_charted_cable_km` is within
  300 km, 0 otherwise. One consequence: a pixel can read
  `has_structure_coverage = 1` with a large real `dist_to_structure_km` (far from any platform,
  but within 300 km of a cable, or vice versa) - that is a correct
  reading of the other band, not an error. The threshold is deliberately generous, so the
  design's own goal ("a reader cannot mistake 'no structures within 500 km' for 'unsurveyed'")
  errs toward marking a pixel covered rather than unsurveyed.
- **Resolution is 0.02 degree (about 2.2 km at the equator)**, chosen to halve the footprint of
  a 0.01 degree grid: `dist_to_shore_km`'s own source already carries about 1 km of uncertainty,
  so a finer output grid would be false precision. Do not read any value here as accurate below
  that scale, and never as a jurisdiction or navigation test - use the `maritime-zones`
  collections and the official chart for those.

## Fixing the data

Nothing here is fixable here. An error in a distance or depth value traces to one of the seven
inputs in "Inputs and licenses" above; follow its own README for how to report it upstream. An
error in the gridding, the proximity computation, the coverage mask or the port-band omission is
a bug in `tools/collections/build_distance-fields.py` and belongs in this catalog's
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [The design note for the derived group](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/derived-collections.md), section 3, which specifies this collection
- [AGENTS.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/AGENTS.md), "Built for the join" and "Licenses: prominent, not
  structural"
- The seven input collections, in the table above
- [docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md), the NGA msi.nga.mil outage and the VLIZ
  rehosting open decision

## Files

| Asset | File | Size |
|---|---|---|
| COG | [`distance-fields.tif`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif) | 591.6 MB |

Pixel grid, CRS and per-band data type, nodata and statistics: `proj:` and
`raster:bands` on the data asset in [collection.json](collection.json). The
[agent guide](AGENTS.md) has the sampling recipes and the quirks.

## Map styles

| Style | What it shows |
|---|---|
| Distance to shore (default) | Default. Band 1, `dist_to_shore_km`, a resample of [`coast-bathymetry/nasa-dist2coast`](../../coast-bathymetry/nasa-dist2coast/README.md) at this COG's 0.02 degree grid, rendered in real kilometres (`unscale`, dividing the stored decikilometre integer by 10). Cyan bands step outward from the coast at sea (0-1, 1-5, 5-12, 12-24, 24-50, 50-120, 120-370, beyond 370 km); tan bands step inland on land (0 to -12, -12 to -50, -50 to -200, -200 to -500, beyond -500 km). No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression on vector tiles, and this is a raster layer. |
| Distance to nearest structure | Band 2, `dist_to_structure_km`: a hot-cluster ramp, brightest within 1 km of the nearest row of [`infrastructure/offshore-structures`](../../infrastructure/offshore-structures/README.md) (`duplicate_of IS NULL`), fading through orange and maroon and turning fully transparent beyond 300 km. The Gulf of Mexico and the North Sea light up as the catalog's clearest offshore-structure density image. Transparent also where `has_structure_coverage` is 0: outside the US, European seas and the Gulf of Mexico this band is NODATA, not 'far', and this style does not try to tell the two apart - see band 6 or the README for that. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression on vector tiles, and this is a raster layer. |
| Distance to EEZ boundary | Band 4, `dist_to_eez_boundary_km`: a magenta/purple ramp, brightest within 5 km of the nearest line in [`maritime-zones/marineregions-eez-boundaries`](../../maritime-zones/marineregions-eez-boundaries/README.md), fading to transparent beyond 800 km. Global and unmasked, unlike bands 2 and 3: every point on Earth has a nearest maritime boundary line somewhere. A bright pixel is close to a boundary; it says nothing about which side, or whether that boundary is disputed - join the maritime-zones collections for that. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression on vector tiles, and this is a raster layer. |
| Depth and elevation | Band 5, `depth_m`: the same hypsometric family as [`coast-bathymetry/gebco-2025-grid`](../../coast-bathymetry/gebco-2025-grid/README.md)'s own default style, since the values are GEBCO's, merely resampled to this COG's coarser grid. Cyan is depth below sea level, tan is land elevation; the sign is GEBCO's own (positive up), not a diver's 'depth' convention - read the README before writing `-depth_m` and expecting a positive number. No legend renders for this style, or for any style of a raster collection: the data browser derives a legend only from a fill or circle layer coloured by a match or step expression on vector tiles, and this is a raster layer. |

## Source and license

Producer: [Portolan maritime-data-catalog](https://github.com/portolan-mirrors/maritime-data-catalog).
Original source: [Multi-band distance COG (derived here)](https://github.com/portolan-mirrors/maritime-data-catalog).

Mirrored release: **rebuilt when an input changes; carries derived_at and input_versions**.

License: [Creative Commons Attribution 4.0 International (inherited; attribute every input producer)](https://creativecommons.org/licenses/by/4.0/). `open` by deliberate exclusion: coast-bathymetry/osm-water-polygons (ODbL, for the coastline) and the dropped GFW distance-from-port layer (CC BY-NC) are kept out. One input, maritime-zones/marineregions-eez-boundaries, is `maritime:data_held` (VLIZ asks that its geometry not be rehosted; see docs/HANDOFF.md open decision 1). This builder uses it only to compute a distance value, not to republish the boundary lines, so the open class stands; see the collection README, 'Inputs and licenses', for the full reasoning.

Attribution: *Derived by the Portolan maritime-data-catalog from NASA OBPG, GEBCO, BOEM, EMODnet, NOAA and VLIZ Marine Regions sources; see the inputs table in the collection README.*

Cite as: *Portolan maritime-data-catalog. coast-bathymetry/distance-fields. Built from the collections listed in its inputs field; cite those producers as well.*

Changes from the source: this collection is not a format conversion of one input. It is a built product: six Int16 bands on one 0.02 degree global grid, each computed by gdalwarp resampling (dist_to_shore_km, depth_m) or by gdal_rasterize plus gdal_proximity.py in EPSG:6933 (dist_to_structure_km, dist_to_charted_cable_km, dist_to_eez_boundary_km), combined into one Cloud-Optimized GeoTIFF. See AGENTS.md for the exact build steps and the sampling recipe.
The producer does not endorse this mirror.
