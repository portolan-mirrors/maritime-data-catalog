# Marine Regions (VLIZ) and related marine region sets

Research date: 2026-12-03

Tags: **[A]** attested on producer page (URL), **[R]** researched from another page (URL), **UNVERIFIED**.

## TL;DR
- Build the Maritime Boundaries Geodatabase v12 family (EEZ, 12 nm, 24 nm, internal waters, archipelagic waters, high seas, ECS) plus EEZ-IHO intersect v5, all CC BY 4.0, group `maritime-zones` (license_class open). These give the AIS-join labels (sovereign, territorial sea, EEZ, high seas).
- OPEN DECISION: VLIZ asks users "not to make our products available for download elsewhere" (every download form and the disclaimer). CC BY 4.0 legally permits redistribution, but the request is explicit. Email info@marineregions.org for permission before publishing mirrors. Fallback: link-only (source-role assets plus WFS) and ship only a derived work.
- IHO Sea Areas v3 and Longhurst v4 are CC BY-NC-SA, so they stay in `maritime-zones` with license_class `noncommercial` (same rehosting request applies). Note: the notes lead "Longhurst is CC BY" was wrong; its form says CC-BY-NC-SA.
- MARPOL ECA layers (CC BY 4.0) are stale: processed June 2019, WFS SOx layer has 6 areas and no Mediterranean (in force 1 May 2025). Do not mirror as-is. Build a `derived` updated ECA set from IMO coordinates later (deferred).
- MEOW/PPOW is not hosted by VLIZ and has no clear open license. Defer.
- Downloads are gated by a form (name, organisation, email, purpose, disclaimer checkbox) and the file URLs return an HTML form page when fetched directly. Scripted access must go through the WFS (JSON/SHAPE-ZIP) or the form POST.

## Common facts
- Landing: https://www.marineregions.org/downloads.php **[A]**; source descriptions https://www.marineregions.org/sources.php **[A]**.
- License statement (https://www.marineregions.org/disclaimer.php **[A]**): "Marine Regions' products have been licensed under CC-BY since Maritime Boundaries version 11 (2019)." Per-product download forms repeat: "This dataset is licensed under a Creative Commons Attribution 4.0 International License. contact us for other uses of the Licensed Material beyond license terms." **[A]**
- Rehosting request (disclaimer and each download form) **[A]**: "We kindly request our users not to make our products available for download elsewhere and to always refer to marineregions.org for the most up-to-date products and services."
- Data has no legal value (disclaimer). Database citation: "Flanders Marine Institute (2026): MarineRegions.org. Available online at www.marineregions.org. Consulted on 2026-12-03." **[A]**
- WFS: https://geo.vliz.be/geoserver/MarineRegions/wfs (GetCapabilities returned 200 on 2026-12-03). Formats: application/json, SHAPE-ZIP, csv, GML. Capabilities: Fees "NONE", AccessConstraints "Please contact VLIZ if you want to use a layer" **[A]**. Layer names seen: eez, eez_boundaries, eez_12nm, eez_24nm, eez_internal_waters, eez_archipelagic_waters, high_seas, ecs, ecs_boundaries, eez_iho, iho, longhurst, eca_reg13_nox, eca_reg14_sox_pm, eez_land, ices_areas, ices_ecoregions, fao, lme, goas, ospar_regions, world_bay_gulf and others.
- Download URL pattern: https://www.marineregions.org/download_file.php?name=<file> (form page, not a direct file) **[A]**. Variants per product: _gpkg.zip, .zip (shapefile), _0_360.zip, _kml.zip; EEZ also _LR.zip and _HR_0_360.zip.
- Join notes common to all: polygons in EPSG:4326. Use the standard (-180..180) variants, not _0_360. Some polygons cross the antimeridian (WFS layer `cross_dateline_polygons` exists); check validity after load. Large, detailed polygons: subdivide (ST_Subdivide or a grid split) for point-in-polygon speed.
- Group: `maritime-zones` (collection ids prefixed `marineregions-`; license_class open unless noted).

## Maritime Boundaries Geodatabase v12 (EEZ, 12 nm, 24 nm, internal, archipelagic, high seas, ECS)
- Publisher: Flanders Marine Institute (VLIZ). Citation: "Flanders Marine Institute (2023). Maritime Boundaries Geodatabase, version 12. https://doi.org/10.14284/628" **[A]** (sources.php).
- Versions, dates, sizes **[A]** (downloads.php):
  - EEZ v12, 2023-10-25, 122 MB, DOI 10.14284/632, file `World_EEZ_v12_20231025_gpkg.zip`
  - 12 nm territorial seas v4, 2023-10-25, 50 MB, DOI 10.14284/633, `World_12NM_v4_20231025_gpkg.zip`
  - 24 nm contiguous zone v4, 2023-10-25, 46 MB, DOI 10.14284/630, `World_24NM_v4_20231025_gpkg.zip`
  - Internal waters v4, 2023-10-25, 54 MB, DOI 10.14284/631, `World_Internal_Waters_v4_20231025_gpkg.zip`
  - Archipelagic waters v4, 2023-10-25, 28 MB, DOI 10.14284/629, `World_Archipelagic_Waters_v4_20231025_gpkg.zip`
  - High seas v2, 2024-10-10, 6.85 MB, DOI 10.14284/696, `World_High_Seas_v2_20241010_gpkg.zip`
  - Extended continental shelves v2, 2024-10-10, 6 MB, DOI 10.14284/697, `World_ECS_v2_20241010_gpkg.zip`
- Format: GeoPackage, Shapefile, KML, 0-360 variant. Geometry: polygons (WFS `eez` has 285 features, 2026-12-03).
- Caveat (sources.php **[A]**): "for the delineation of our EEZ, we include the archipelagic waters and the internal waters of each country. This is a deviation from the UNCLOS EEZ definition." So a point in internal waters is also inside the EEZ polygon. Label order must be applied by precedence: internal waters > territorial sea > contiguous zone > EEZ.
- EEZ boundary lines: yes, they exist. The EEZ v12 and ECS v2 downloads "include the boundary polylines" **[A]**; WFS layers `eez_boundaries` (2349 MultiLineString features, props line_id, line_name, line_type e.g. "Unsettled median line") and `ecs_boundaries`. Not a separate download item. Useful for "distance to maritime boundary" and "disputed/joint-regime" flags, not for point labels.
- Key columns: **resolved 2026-12-04** (was UNVERIFIED). Two VLIZ dictionary pages document the schema: the EEZ attribute table https://marineregions.org/eezattribute.php **[A]** and the line-type list https://marineregions.org/eezlinetype.php **[A]** (15 `LINE_TYPE` values with definitions). Read from the WFS GeoJSON at build time, the polygon layers carry MRGID, GEONAME, POL_TYPE, SOVEREIGN1-3, MRGID_SOV1-3, TERRITORY1-3, MRGID_TER1-3, ISO_TER1-3, ISO_SOV1-3, UN_TER1-3, UN_SOV1-3, X_1, Y_1, MRGID_EEZ, AREA_KM2. `high_seas` is the exception: MRGID, NAME, SOURCE, AREA_KM2 only, one row. `eez_boundaries` carries LINE_ID, LINE_NAME, LINE_TYPE, TERRITORY1/2, SOVEREIGN1/2, MRGID_TER1/2, MRGID_SOV1/2, MRGID_EEZ1/2, EEZ1/2, ORIGIN, DOC_DATE, SOURCE1-3, URL1-3, MRGID_JREG, JOINT_REG, LENGTH_KM, and no ISO columns.
- Downloads are form-gated: `download_file.php` returns an HTML form that asks for a name, an organisation and an e-mail, so a build cannot fetch it without putting a person's details on the wire. The builders read the WFS instead (`outputFormat=application/json&srsName=EPSG:4326`), which needs no registration. WFS AccessConstraints still says "Please contact VLIZ if you want to use a layer" **[A]**, which is the same request as open decision 1 in HANDOFF.
- Methodology page https://marineregions.org/eezmethodology.php **[A]** adds two facts the sources page does not: median lines are VLIZ's own, "achieved by drawing Thiessen polygons rooted on points along both the straight and normal baselines", and "The High Seas (HS) and Extended Continental Shelves (ECS) ... are based on version 11 of the Maritime Boundaries dataset", so the high-seas polygon complements an older EEZ set than the v12 polygons.
- Verified counts (WFS `resultType=hits`, 2026-12-04, each equal to the features read): eez 285, eez_12nm 230, eez_24nm 220, eez_internal_waters 113, eez_archipelagic_waters 23, high_seas 1, eez_boundaries 2349. Only 230 of 285 EEZ territories declare a 12 NM zone in the layer, only 220 a contiguous zone and only 113 internal waters (internal waters appear only where a state has declared straight baselines), so the zone layers are not a complete partition of the EEZ layer. `AREA_KM2` is sound: measured on a cylindrical equal-area projection the EEZ rows differ by 0.008% at the median and 0.16% at the 90th percentile, with one row off by 36%. `DOC_DATE` in `eez_boundaries` uses 1899-12-31 as a "no date" placeholder on 2 rows.
- Correction: the `marineregions-eez-boundaries` registry entry cited DOI 10.14284/628 (the geodatabase) for the polylines. The lines ship inside the EEZ download, so the entry now cites 10.14284/632, as downloads.php does.
- AIS-join: gives sovereign, territory, EEZ name, zone type; high seas = "not in any EEZ". Join role for ECS: seabed rights only, low value for vessel labels (tier 2). Disputed areas are overlapping polygons (POL_TYPE) so a point can match several rows: aggregate.
- Proposed collections: `maritime-zones/marineregions-eez`, `maritime-zones/marineregions-territorial-sea-12nm`, `maritime-zones/marineregions-contiguous-zone-24nm`, `maritime-zones/marineregions-internal-waters`, `maritime-zones/marineregions-archipelagic-waters`, `maritime-zones/marineregions-high-seas`, `maritime-zones/marineregions-extended-continental-shelf`, `maritime-zones/marineregions-eez-boundaries` (line; from the EEZ download or WFS).
- Cadence: irregular, roughly yearly (2019, 2023, 2024).

## EEZ intersected with IHO sea areas (v5)
- Version 5, 2024, 125 MB, built from EEZ v12, DOI 10.14284/699, file `Intersect_EEZ_IHO_v5_20241010.zip` **[A]**. License on form: CC BY 4.0 **[A]**. Citation: "Flanders Marine Institute (2024). The intersect of the Exclusive Economic Zones and IHO sea areas, version 5. https://doi.org/10.14284/699".
- Content: "Marine and land zones": EEZ and land cut by IHO sea areas. Note CC BY 4.0 even though IHO v3 alone is NC-SA (as stated on its form; the intersect form states CC BY). Flag: a derivative of the NC-SA layer carrying CC BY looks inconsistent; ask VLIZ when emailing.
- AIS-join: one lookup that labels sea name (IHO) plus EEZ sovereign in one pass. Good for a combined region lookup. Proposed: `maritime-zones/marineregions-eez-iho` (tier 1).

## IHO Sea Areas v3 (NC-SA)
- 2018, Shapefile only, 102 MB, DOI 10.14284/323, `World_Seas_IHO_v3.zip` **[A]**. Source: IHO Special Publication 23 (1953); Southern Ocean added by VLIZ.
- License on download form **[A]** (https://www.marineregions.org/download_file.php?name=World_Seas_IHO_v3.zip): "This dataset is licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License." Contradicts the site-wide "CC-BY since v11" statement; the product-level text wins. Group `maritime-zones`, license_class `noncommercial`.
- Citation: "Flanders Marine Institute (2018). IHO Sea Areas, version 3. https://doi.org/10.14284/323".
- AIS-join: names the sea or ocean basin. Largely redundant with `eez-iho` (CC BY), which carries the same IHO areas. Proposed: `maritime-zones/marineregions-iho-sea-areas`, tier 3 (skip unless the intersect is not used). Known-issues file: https://www.marineregions.org/files/IHO_v3_known_issues.txt.

## Longhurst provinces v4 (NC-SA)
- March 2010, 2.34 MB, `longhurst_v4_2010.zip` **[A]**. License on form **[A]**: "This product is licensed under CC-BY-NC-SA." Group `maritime-zones`, license_class `noncommercial`.
- Ecological provinces (about 54), based on phytoplankton physical forcing. Boundaries are static approximations of dynamic features. Low value for vessel labelling. Proposed `maritime-zones/marineregions-longhurst-provinces`, tier 3. Cite Longhurst (1995; 1998; 2006) per sources.php.

## MARPOL Annex VI Emission Control Areas (Marine Regions)
- Files `eca_reg13_nox.zip` (5.63 MB), `eca_reg14_sox_pm.zip` (11.6 MB); DOI 10.14284/396 (NOx), 10.14284/397 (SOx/PM) per earlier notes; the SOx form text shows CC BY 4.0 **[A]**. Citation year 2020. Coordinates "processed in June 2019", coastline from ESRI Countries 2014 **[A]** (sources.php).
- Currency check: WFS `eca_reg14_sox_pm` returns 6 areas: Baltic Sea, US Caribbean Sea, North American area 1, 2, 3, North Sea **[R]** (WFS query 2026-12-03). No Mediterranean. The Med SOx ECA entered into force 1 May 2025 **[R]** (https://www.imo.org/en/mediacentre/pages/whatsnew-2254.aspx; https://www.rempec.org/en/news-media/rempec-news/effective-application-of-the-med-sox-emission-control-area-under-marpol-annex-vi). IMO MEPC 83 (April 2025) approved a North-East Atlantic ECA designation **[R]** (search result, not read; adoption and entry-into-force dates **UNVERIFIED**). Canadian Arctic and Norwegian Sea ECAs: **UNVERIFIED**.
- Conclusion: no post-2025 Marine Regions version exists on the downloads page. Mirroring the 2019 version would mislabel Mediterranean traffic. Options: (a) defer; (b) build `derived/marpol-eca` from IMO resolution coordinates (Med: MEPC.361(79)) by hand. Tier 2, deferred. The 2019 file may still serve as a coarse base for the older areas.
- Proposed: `maritime-zones/marineregions-marpol-eca-2019` only if clearly labelled "superseded; excludes Med SOx ECA". Recommendation is to skip and do the derived set.

## Marine Ecoregions of the World (MEOW) and Pelagic Provinces (PPOW)
- Not hosted by Marine Regions: its page links out to WWF **[A]** (downloads.php). The WWF publication page returned HTTP 403 to our fetch.
- Current combined product: UNEP-WCMC "Marine Ecoregions and Pelagic Provinces of the World" (WCMC-036), page https://resources.unep-wcmc.org/products/80567b4443f4457b822f645a2f0d70cf, download https://wcmc.io/WCMC_036 **[R]**. The page states no license and links to https://www.unep-wcmc.org/terms-conditions. A secondary source says "UNEP-WCMC General Data License" **UNVERIFIED**. Original TNC copy: https://maps.tnc.org/files/metadata/MEOW.xml (metadata says data are "as is"; no open license found). A GeoNode copy lists "Not Specified".
- Caveat: MEOW boundaries extend about 200 nm from land and far inland; not for area statistics.
- Verdict: deferred pending license (likely UNEP-WCMC restrictive terms, same family as WDPA). Citation: The Nature Conservancy (2012); Spalding et al. 2007 (10.1641/B570707); Spalding et al. 2012 (10.1016/j.ocecoaman.2011.12.016) **[R]**.

## Other Marine Regions layers seen on the WFS (not in scope, noted)
`lme` (Large Marine Ecosystems), `goas` (Global Oceans and Seas), `ices_areas`, `ices_ecoregions`, `ospar_regions`, `world_bay_gulf`, `gsas_mediterraneanfishingzones`, `fao`. Licenses not checked. The FAO areas layer should come from FAO itself (see fishing-zones dossier).

## Open questions
1. Permission from VLIZ to mirror (info@marineregions.org). Ask also: IHO-intersect licensing consistency; whether the WFS AccessConstraints note applies to scripted use; whether an updated ECA layer is planned.
2. Whether the gated forms permit an automated fetch for a catalog build (submit the form with a project contact).
3. Attribute schemas: confirm on first download.
