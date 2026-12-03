# Session research notes (2026-12-03). Treat as leads; verify on source pages.

Verified = read on the producer's page by the research agent. Everything else is a lead.

## Marine Regions (VLIZ) — marineregions.org/downloads.php (verified)
- World EEZ v12 (2023-10-25, 122 MB, GPKG/SHP/KML; 0-360 and low-res variants)
- 24 nm contiguous zone v4, 12 nm territorial seas v4, internal waters v4, archipelagic waters v4 (all 2023-10-25)
- High seas v2 (2024-10-10), Extended continental shelves v2 (2024-10-10)
- EEZ ∩ IHO "Marine and land zones" v5 (2024, from EEZ v12, 125 MB)
- IHO Sea Areas v3 (2018, SHP, 102 MB) — download page says CC BY-NC-SA 4.0 (lead)
- Longhurst provinces v4 (2010)
- MARPOL ECA: Reg 13 NOx (DOI 10.14284/396), Reg 14 SOx/PM (DOI 10.14284/397, CC BY 4.0); processed 2019, so the Mediterranean SOx ECA (in force 1 May 2025, unverified) is likely missing.
- No separate EEZ boundary-lines download seen (lead: Marine Regions used to publish them; check).
- MEOW/PPOW not hosted; links out to WWF/TNC.
- WFS (verified): https://geo.vliz.be/geoserver/MarineRegions/wfs — layers MarineRegions:eez, eez_12nm, iho, ...; outputs application/json, SHAPE-ZIP, CSV. Capabilities AccessConstraints: "Please contact VLIZ if you want to use a layer."
- License (verified, marineregions.org/disclaimer.php): CC BY 4.0 since Maritime Boundaries v11 (2019). Disclaimer asks users NOT to make the products downloadable elsewhere and to point to marineregions.org. Data has no legal value. → Open decision: email info@marineregions.org for permission to mirror.

## Protected areas
- WDPA/WDOECM (UNEP-WCMC & IUCN, protectedplanet.net/en/legal, verified): custom terms; commercial use needs permission (IBAT); redistribution / downloadable publishing / web services prohibited. Attribution "UNEP-WCMC and IUCN (year), Protected Planet". → link-only.
- MPAtlas (marine-conservation.org/mpatlas/download/, data-use page): non-commercial, no redistribution, request form. → link-only.
- ProtectedSeas Navigator (protectedseas.net/terms/): terms page says CC BY 4.0; Scientific Data paper is CC BY-NC-ND (article, not data). Request form. Confirm with admin@anthinst.org.
- OSM boundary=protected_area (+ protect_class, marine tags): ODbL; patchy for marine.

## Cables
- TeleGeography: https://www.submarinecablemap.com/api/v3/cable/cable-geo.json and .../landing-point-geo.json. Cable file fetched: FeatureCollection of MultiLineString, properties id, name, feature_id, color, coordinates. License CC BY-NC-SA 3.0 per secondary sources (GitHub mirrors of their repo README); no license in the JSON. Also per-cable JSON at /api/v3/cable/<id>.json has RFS year, owners, length, landing points (lead).
- EMODnet Human Activities telecom cables: CC BY 4.0 per catalogue record ows.emodnet-humanactivities.eu/geonetwork/srv/api/records/39ebe289-410b-4a5d-88a4-51bfcde538de; Europe; annual; Dutch waters removed. Power cables separate record (license unchecked).
- OSM: communication=line + location=underwater; power=cable + location=underwater; telecom=cable_landing_station (proposal). ODbL.

## Maritime security
- NGA ASAM: msi.nga.mil/Piracy; API msi.nga.mil/api/publications/asam?output=json|csv (unreachable from research env; reports of 404/503 — may be retired). US Gov work, public domain (secondary). hrbrmstr/asam R package. Check Wayback.
- IMB PRC (icc-ccs.org): live map + PDFs; no API, no license → link-only.
- JWC Listed Areas: PDF circulars (JWLA-033 3 Mar 2026; jwla.ai references JWLA-035 16 Sep 2026); text-defined, no official geometry.
- UKMTO/MSCHOA VRA & HRA: defined on UKHO chart Q6099 (BMP5); UKMTO VRA overview PDF (2026-09-11) https://www.ukmto.org/-/media/ukmto/products/20260911-ukmto_vra_overview.pdf. No official GIS. Digitizing from published coordinates is a possible derived collection.
- IMO GISIS piracy module: login-gated.

## Ports & anchorages
- NGA World Port Index Pub 150 (msi.nga.mil/Publications/WPI): CSV monthly (~3,700 ports, unverified count); beta GPKG/JSON/SHP/FGDB; public domain (secondary). JS-gated downloads, scripted 403 reported 2026-10-06. portolan-sdi/portolan-data#62 tracks it.
- GFW named_anchorages v2: CSV points, GFW login, site-wide CC BY-NC 4.0.
- IMF PortWatch (portwatch.imf.org, ArcGIS FeatureServer): ports (points) + ~24 chokepoints; "Custom License"; cite "UN Global Platform; IMF PortWatch".
- UN/LOCODE (UNECE; mirrors github.com/datasets/un-locode, cristan/improved-un-locodes): coordinates as text "2515N 05516E"; license unclear (UNECE terms vs CC BY 4.0 footer).
- OSM: harbour=*, seamark:type=harbour|anchorage|mooring, landuse=port, industrial=port. ODbL.

## Traffic & infrastructure
- World Bank Global Shipping Traffic Density: datacatalog.worldbank.org/search/dataset/0037580 (Zenodo 16894236?), 0.005° rasters, 6 layers (all, commercial, fishing, oil&gas, passenger, leisure), AIS 2015–Feb 2021, CC BY 4.0, cite Cerdeiro et al. 2020 (IMF).
- EMODnet Human Activities: WFS ows.emodnet-humanactivities.eu/wfs; wind farms (record 8201070b-4b0b-4d54-8910-abcea5dce57f, "EMODnet Open"), oil & gas installations, wells, dredge/dumping, vessel density (AIS input commercial — check). Europe only, annual.
- GFW offshore infrastructure (Paolo et al. 2024 Nature): oil/wind/unknown points, 2017+, bulk-download API; CC BY-NC 4.0 (OpenEPI mirror); SAR datasets offline since Jul 2026 (S1A retirement) per Bellingcat — check GFW platform updates.
- GEM Global Wind Power Tracker (incl. offshore ≥10 MW), Feb 2026 release, CC BY 4.0 (GEM general). Sibling repo portolan-mirrors/global-energy-monitor-catalog may already mirror it — check and link rather than duplicate. Also GEM oil & gas extraction tracker (offshore fields).
- OSM man_made=offshore_platform, seamark:type=platform|light*|wreck. ODbL.
- BOEM / NOAA MarineCadastre.gov (US, public domain): platforms, pipelines, lease blocks, wind lease areas, shipping fairways/lanes, TSS, anchorage areas, danger zones (lead — MarineCadastre "Shipping Fairways, Lanes, and Zones" is the best US TSS source).
- IMO TSS global: none open. OSM seamark:type=separation_zone|separation_line|separation_boundary; Shom (France).

## Fishing zones
- FAO Major Fishing Areas: GeoNetwork record ac02a460-da52-11dc-9d70-0017f293bd28; WFS https://www.fao.org/fishery/geoserver/wfs; CC BY 4.0 "(c) FAO"; ~19 areas plus subareas/divisions/subdivisions (levels; check).
- RFMO convention areas: IOTC, WCPFC, ICCAT, IATTC, CCAMLR (gis.ccamlr.org), NAFO, NEAFC, SPRFMO, SIOFA, GFCM — FAO also publishes RFB competence areas on its geoserver (lead). Licenses to check.

## Coast, land, bathymetry
- OSM water/land polygons: https://osmdata.openstreetmap.de/data/water-polygons.html (+ land-polygons, coastlines), EPSG:4326/3857 shapefiles, simplified versions for z0-9; ODbL (verified). Daily-ish regeneration.
- Natural Earth (public domain) ocean/land/coastline/marine_polys (named seas) — coarse.
- GSHHG (LGPL) — coarse.
- NASA OBPG distance to coast 0.01° (PacIOOS ERDDAP dist2coast); "free to use and redistribute" (not a formal license).
- GEBCO_2025 grid: 15 arc-sec; gebco.net says public domain; BODC cites "GEBCO 2018 Licence"; reconcile. Already likely on Source Cooperative / other mirrors (check).
- GEBCO SCUFN undersea feature names gazetteer: unverified.

## Other candidates (unverified)
- PSSA (IMO), Search and Rescue Regions (ArcGIS layer services.arcgis.com/UpqbsAzIhYvD0Asu/.../Search_and_Rescue_Regions_view/FeatureServer, AMSA/IMO credit), ISA DeepData contract areas (isa.org.jm/deepdata-database/maps/, permission needed), NOAA ENC wrecks/obstructions, Overture Maps base/water and infrastructure, sea ice extent (NSIDC), ICES statistical areas, Marine Regions "world marine heritage sites", Ramsar, EMODnet bathymetry.
