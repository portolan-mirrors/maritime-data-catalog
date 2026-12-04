# AGENTS.md — Global maritime data

Guidance for AI agents and automated clients. Each collection's own `AGENTS.md`
has the column-level detail, join keys and tested queries; read it before querying
that collection.

Root: `https://data.source.coop/portolan-mirrors/maritime-data-catalog/catalog.json`

## Shape

One subcatalog per theme (`maritime-zones`, `protected-areas`, `ports`, `infrastructure`, `shipping-traffic`, `maritime-security`, `fisheries`, `coast-bathymetry`, `derived`), and every
collection under its theme. A collection id is its path from the root, for example
`infrastructure/offshore-structures`.

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
| `maritime-zones/natural-earth-marine-polys` | Natural Earth marine polygons (1:10m) | other | `open` | 306 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-zones/natural-earth-marine-polys/natural-earth-marine-polys.parquet` |
| `maritime-zones/marineregions-eez` | Exclusive Economic Zones (200 NM), Marine Regions v12 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-territorial-sea-12nm` | Territorial Seas (12 NM), Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-contiguous-zone-24nm` | Contiguous Zones (24 NM), Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-internal-waters` | Internal Waters, Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-archipelagic-waters` | Archipelagic Waters, Marine Regions v4 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-high-seas` | High Seas, Marine Regions v2 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-eez-boundaries` | Maritime Boundaries (EEZ boundary lines), Marine Regions v12 | CC-BY-4.0 | `open` | — | none (link-only) |
| `maritime-zones/marineregions-iho-sea-areas` | IHO Sea Areas (Marine Regions) | CC-BY-NC-SA-4.0 | `link-only` | — | none (link-only) |
| `maritime-zones/sar-regions` | Search and Rescue Regions (AMSA/IMO) | other | `link-only` | — | none (link-only) |
| `protected-areas/ramsar-sites` | Ramsar Sites Information Service | other | `link-only` | — | none (link-only) |
| `protected-areas/wdpa-marine` | World Database on Protected Areas (WDPA) — marine subset | other | `link-only` | — | none (link-only) |
| `protected-areas/noaa-mpa-inventory` | Marine protected areas in US waters (NOAA MPA Inventory) | LicenseRef-US-Gov-Public-Domain | `open` | 981 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/noaa-mpa-inventory/noaa-mpa-inventory.parquet` |
| `protected-areas/eea-natura2000-marine` | Marine and coastal Natura 2000 sites (EEA, end 2024) | CC-BY-4.0 | `open` | 4,418 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/protected-areas/eea-natura2000-marine/eea-natura2000-marine.parquet` |
| `ports/port-approaches` | Port approaches: berth, anchorage and fairway partition | ODbL-1.0 | `share-alike` | 29,793 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/port-approaches/port-approaches.parquet` |
| `ports/marinecadastre-anchorage-areas` | Anchorage areas in US waters (MarineCadastre, 33 CFR 110) | other | `open` | 679 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-anchorage-areas/marinecadastre-anchorage-areas.parquet` |
| `ports/osm-harbours` | OpenStreetMap harbours, ports, anchorages and marinas | ODbL-1.0 | `share-alike` | 49,558 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet` |
| `ports/imf-portwatch-ports` | IMF PortWatch ports database | other | `link-only` | — | none (link-only) |
| `ports/un-locode` | UN/LOCODE locations | other | `share-alike` | 116,095 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet` |
| `ports/marinecadastre-pilot-boarding-areas` | Pilot boarding areas in US waters (MarineCadastre) | other | `open` | 168 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet` |
| `infrastructure/noaa-submarine-cables-us` | NOAA submarine cables (US waters) | other | `open` | 2,816 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-submarine-cables-us/noaa-submarine-cables-us.parquet` |
| `infrastructure/emodnet-telecom-cables` | Subsea telecommunication cables in European waters (EMODnet Human Activities) | CC-BY-4.0 | `open` | 756 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-telecom-cables/emodnet-telecom-cables.parquet` |
| `infrastructure/emodnet-power-cables` | Subsea power cables in European waters (EMODnet Human Activities) | CC-BY-4.0 | `open` | 1,149 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-power-cables/emodnet-power-cables.parquet` |
| `infrastructure/offshore-structures` | Offshore structures, deduplicated across sources | CC-BY-4.0 | `open` | 82,610 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet` |
| `infrastructure/noaa-wrecks-obstructions` | Charted wrecks and obstructions in US waters (NOAA ENC Direct) | CC0-1.0 | `open` | 72,445 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/noaa-wrecks-obstructions/noaa-wrecks-obstructions.parquet` |
| `infrastructure/boem-gom-platforms` | Oil and gas platforms, Gulf of Mexico OCS (BSEE/BOEM) | other | `open` | 7,317 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-platforms/boem-gom-platforms.parquet` |
| `infrastructure/boem-gom-pipelines` | Offshore pipelines, Gulf of Mexico OCS (BSEE/BOEM) | other | `open` | 15,592 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-gom-pipelines/boem-gom-pipelines.parquet` |
| `infrastructure/emodnet-wind-farms` | Offshore wind farms in European seas (EMODnet Human Activities) | CC-BY-4.0 | `open` | 1,231 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-wind-farms/emodnet-wind-farms.parquet` |
| `infrastructure/emodnet-oil-gas-installations` | Offshore oil and gas installations in European seas (EMODnet Human Activities) | CC-BY-4.0 | `open` | 1,617 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/emodnet-oil-gas-installations/emodnet-oil-gas-installations.parquet` |
| `infrastructure/gem-offshore-wind-and-fields-link` | Global Energy Monitor offshore wind and oil/gas fields (see sibling catalog) | CC-BY-4.0 | `link-only` | — | none (link-only) |
| `infrastructure/boem-wind-lease-areas` | Offshore wind lease areas, US Outer Continental Shelf (BOEM) | other | `open` | 52 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/boem-wind-lease-areas/boem-wind-lease-areas.parquet` |
| `shipping-traffic/noaa-shipping-fairways-lanes` | Shipping fairways, lanes and zones in US waters (NOAA) | other | `open` | 332 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet` |
| `shipping-traffic/worldbank-shipping-traffic-density` | Global shipping traffic density, AIS positions 2015 to February 2021 | CC-BY-4.0 | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/worldbank-shipping-traffic-density/worldbank-ship-density-all.tif` |
| `shipping-traffic/imf-portwatch-chokepoints` | IMF PortWatch chokepoints | other | `link-only` | — | none (link-only) |
| `maritime-security/imb-piracy-reports` | ICC IMB Piracy Reporting Centre incident reports | other | `link-only` | — | none (link-only) |
| `maritime-security/recaap-incidents` | ReCAAP ISC piracy and armed robbery incident reports | other | `link-only` | — | none (link-only) |
| `maritime-security/marinecadastre-danger-zones-restricted-areas` | Danger zones and restricted areas in US waters (33 CFR 334) | other | `open` | 422 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/maritime-security/marinecadastre-danger-zones-restricted-areas/marinecadastre-danger-zones-restricted-areas.parquet` |
| `fisheries/fao-major-fishing-areas` | FAO major fishing areas | CC-BY-4.0 | `open` | 370 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/fao-major-fishing-areas/fao-major-fishing-areas.parquet` |
| `fisheries/ices-statistical-areas` | ICES statistical areas and rectangles | other | `open` | 66 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/fisheries/ices-statistical-areas/ices-statistical-areas.parquet` |
| `coast-bathymetry/osm-water-polygons` | OpenStreetMap water polygons (oceans and seas) | ODbL-1.0 | `share-alike` | 53,328 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-water-polygons/osm-water-polygons.parquet` |
| `coast-bathymetry/osm-land-polygons` | OpenStreetMap land polygons (continents and islands) | ODbL-1.0 | `share-alike` | 877,326 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/osm-land-polygons/osm-land-polygons.parquet` |
| `coast-bathymetry/nasa-dist2coast` | Distance to the nearest coastline (NASA OBPG, 0.01 degree) | other | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/nasa-dist2coast/nasa-dist2coast-km.tif` |
| `coast-bathymetry/gebco-2025-grid` | GEBCO 2025 global bathymetry and elevation grid (15 arc-second) | other | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-2025-grid/gebco-2025-elevation.tif` |
| `coast-bathymetry/gebco-undersea-feature-names` | GEBCO undersea feature names (SCUFN gazetteer) | other | `open` | 2,645 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/gebco-undersea-feature-names/gebco-undersea-feature-names.parquet` |
| `coast-bathymetry/depth-bands` | Depth bands: polygonized isobaths from GEBCO | other | `open` | 148,477 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/depth-bands/depth-bands.parquet` |
| `coast-bathymetry/distance-fields` | Distance fields: multi-band distance and depth raster | CC-BY-4.0 | `open` | — | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/coast-bathymetry/distance-fields/distance-fields.tif` |
| `derived/mmsi-mid-flag-states` | MMSI Maritime Identification Digits to flag state | other | `open` | 294 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet` |
| `derived/sensitive-areas` | Sensitive areas: MPAs, cable corridors, platform safety zones and restricted areas (derived) | CC-BY-4.0 | `open` | 20,712 | `https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/sensitive-areas/sensitive-areas.parquet` |

## How to read it

GeoParquet 2.0, CRS84 (longitude, latitude), native `geometry` plus a `bbox`
covering struct for 1.x readers, Hilbert-sorted, zstd. DuckDB reads it in
place over HTTP range requests:

```sql
SELECT *
FROM read_parquet('https://data.source.coop/portolan-mirrors/maritime-data-catalog/infrastructure/offshore-structures/offshore-structures.parquet')
WHERE bbox.xmin > 4 AND bbox.xmax < 6 AND bbox.ymin > 51.5 AND bbox.ymax < 53
LIMIT 10;
```

The PMTiles files are for maps and carry a subset of columns; query the GeoParquet.
Raster collections are Cloud-Optimized GeoTIFFs: read them with GDAL or
`ST_Read` and the spatial extension, not with `read_parquet`.

## Rules that hold across the catalog

- **This catalog exists to be joined.** The question it is built for is: given a vessel
  position, which zone, area, port or risk area is it in, and how far is it from shore?
  Every polygon and point collection carries a stable documented key and a
  human-readable `name` for exactly that.
- **Use the subdivided companion for a big join.** Where a collection ships a
  `*-subdivided` GeoParquet, it holds the same rows cut into small parts with the same
  key columns. Point-in-polygon over millions of positions is far faster against it;
  the un-subdivided file stays the default asset and is what you want for drawing or
  for area calculations.
- **Licenses differ by collection.** Check the `license:<class>` keyword before you
  combine. Joining a `share-alike` collection (ODbL, CC BY-SA) with another table can
  make the result a derivative database subject to the same terms; see the
  [OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines).
  A `noncommercial` collection bars commercial use of anything derived from it. A
  `link-only` collection has no data assets at all: use the producer's own download under
  their terms, or the open alternative its `related` link names. Not legal advice.
- **The same feature appears in several sources.** Several producers publish the same
  theme (ports, MPAs, cables) with different ids, geometry and coverage. Do not union
  collections and count; pick one source, or join on the key each collection documents.
- **Zones are a compilation, not a legal determination.** The maritime-zones collections
  record claims as their producer compiled them. Overlapping and disputed claims exist,
  and a point can fall in more than one zone. Never present a zone join as an
  authoritative statement of sovereignty.
- **Geometry:** CRS84, made valid, split at the antimeridian, longitudes -180..180. A
  polygon that crosses 180° is a multipart geometry, so filter with the `bbox` column
  and not with a longitude range alone.
- Columns marked *Derived.* in `table:columns` are computed by this catalog; all others
  are as published by the producer.
