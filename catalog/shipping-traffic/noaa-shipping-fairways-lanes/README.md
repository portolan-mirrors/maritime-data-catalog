# Shipping fairways, lanes and zones in US waters (NOAA)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work; use constraint: coastal and ocean use planning, not for navigation](https://www.fisheries.noaa.gov/inport/item/39986).

332 polygons of the regulated and recommended traffic structure of United States waters, from [NOAA Office of Coast Survey](https://nauticalcharts.noaa.gov/)'s [Shipping Fairways, Lanes, and Zones](https://www.fisheries.noaa.gov/inport/item/39986) layer: traffic separation scheme lanes and separation zones, shipping safety fairways, precautionary areas, recommended routes, areas to be avoided, the seasonal North Atlantic right whale speed restriction zones, and particularly sensitive sea areas. This is the only open traffic-separation dataset in the catalog with chart-grade geometry, which is why a vessel track can bend in open water where nothing else is visible nearby. Each row carries NOAA's `theme_layer`, the S-57 object class decoded from the chart ([IHO S-57 Appendix A, Object Catalogue](https://iho.int/uploads/user/pubs/standards/s-57/31Main.pdf)), and the chart note that holds the actual rule. US waters only; the global companion `shipping-traffic/osm-traffic-separation` is patchy by comparison. The shapefile was last modified 2020-11-09 while the [InPort record](https://www.fisheries.noaa.gov/inport/item/39986) claims weekly maintenance, so see the vintage note in the README. Geometry is CRS84 as published. **Intended for coastal and ocean use planning. Not for navigation.** [InPort metadata record](https://www.fisheries.noaa.gov/inport/item/39986) · [ArcGIS REST service](https://encdirect.noaa.gov/arcgis/rest/services/NavigationChartData/MarineTransportation/MapServer) · [license and use constraints](https://www.fisheries.noaa.gov/inport/item/39986).

## What a row is

One polygon per charted zone. 332 rows, 332 with geometry, 332 in the
tiles, covering 1,282,664.2 km² in total (zones overlap, so that is not a map area), from
0.0014 km² to 362,600.9 km² (median 43.203 km²).
The layer is 180,979 vertices in total; the largest polygon has 45,488 and
13 rows exceed 2,000, so a point-in-polygon join over millions of vessel positions
needs no `*-subdivided` companion and none is published. 0 rows are multi-part.

Everything here is a polygon: the source shapefile holds no lines, despite the layer's name, so
every style in this collection carries a real legend. (The catalog's styles plan expected a mixed
polygon-and-line layer; it is not one.)

## What is in the data

By NOAA's own theme layer:

| `theme_layer` | Polygons | Total km² | Median km² | With a chart note |
|---|---:|---:|---:|---:|
| Traffic Separation Schemes/Traffic Lanes | 119 | 25981.8 | 57.66 | 80 |
| Traffic Separation Schemes | 68 | 4631.9 | 10.26 | 6 |
| Precautionary Areas | 54 | 8387.3 | 43.2 | 18 |
| Area to be Avoided | 41 | 764827.4 | 499.18 | 31 |
| Shipping Fairways Lanes and Zones | 31 | 21511.5 | 13.45 | 31 |
| Speed Restrictions/Right Whales | 9 | 67647.8 | 1819.13 | 9 |
| Recommended Routes | 7 | 312.4 | 29.75 | 1 |
| Particularly Sensitive Sea Area | 3 | 389364.0 | 14260.0 | 3 |

Grouped by what the zone asks of a vessel (`restriction_class`, this catalog's grouping of the
same eight values):

| `restriction_class` | Polygons | Total km² |
|---|---:|---:|
| directional traffic lane | 119 | 25981.8 |
| traffic separation zone | 68 | 4631.9 |
| navigate with caution | 54 | 8387.3 |
| avoid or keep out | 41 | 764827.4 |
| fairway: structures prohibited | 31 | 21511.5 |
| speed restriction | 9 | 67647.8 |
| recommended route | 7 | 312.4 |
| environmentally sensitive | 3 | 389364.0 |

By S-57 object class. Note the last column: `RESARE` alone spans three different theme layers,
which is why `theme_layer` is the column to group on:

| `objl_acronym` | `objl` | `objl_desc` | Polygons | Theme layers |
|---|---:|---:|---:|---:|
| TSSLPT | 148 | Traffic Separation Scheme lane part | 100 | 1 |
| TSEZNE | 150 | Traffic Separation Zone | 59 | 1 |
| PRCARE | 96 | Precautionary area | 54 | 1 |
| RESARE | 112 | Restricted area | 53 | 3 |
| FAIRWY | 51 | Fairway | 31 | 1 |
| TWRTPT | 152 | Two-way route part | 19 | 1 |
| DWRTPT | 41 | Deep water route part | 9 | 1 |
| RECTRC | 109 | Recommended track | 7 | 1 |

NOAA's abstract defines the kinds: "Traffic lanes define specific traffic flow, while traffic
separation zones assist opposing streams of marine traffic. Precautionary areas represent areas
where ships must navigate with caution, and shipping safety fairways designate where artificial
structures are prohibited. Recommended Routes are predetermined routes for shipping adopted for
reasons of safety. Along certain zones of the East Coast of the United States, ships are required
to reduce speeds to 10 knots or less over ground during seasonal periods within designated
endangered species areas, such as the North Atlantic Right Whales. Particularly Sensitive Sea
Areas need special protection because of their vulnerability to damage by international maritime
activities. Areas to be avoided are within defined limits where navigation is particularly
hazardous or it is exceptionally important to avoid casualties and should be avoided by all ships
or certain classes of ships." ([InPort record 39986](https://www.fisheries.noaa.gov/inport/item/39986))

## The rule is in the chart note

`information` is populated on 179 of 332 rows
(53.9%) and `object_name` on only 30
(9.0%); 32 rows mention IMO. Sample notes:

- *33 CFR 150.940…*
- *33 CFR 165.117 and 33 CFR 150.940 All vessels, with the exception of LNGCs and deepwater p…*
- *33 CFR 165.520: Navigation regulations are published in Chapter 2 of the U.S. Coast Pilot…*
- *33 CFR 166.200: Navigation regulations are published in Chapter 2 of the  U.S. Coast Pilot…*
- *33 CFR 167.404…*
- *50 CFR 224.105: All vessels great than or equal to 65ft/19.8m in length must slow to speed…*

A polygon with no note is still a charted zone, but this file does not say what it requires. The
rules themselves are in the regulations and the IMO instruments the notes cite: US shipping
safety fairways in [33 CFR part 166](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-L/part-166), and the duty to use a traffic separation scheme
properly in [COLREGS rule 10, 33 CFR 83.10](https://www.ecfr.gov/current/title-33/section-83.10).

The largest zones:

| `object_name` | `theme_layer` | km² | Vertices |
|---|---:|---:|---:|
| Papahanaumokuakea Marine National Monument | Particularly Sensitive Sea Area | 362600.9 | 372 |
| Atka Area to be Avoided | Area to be Avoided | 121284.9 | 21 |
| Unalaska Area to be Avoided | Area to be Avoided | 103359.9 | 52 |
| Area to be Avoided | Area to be Avoided | 99894.6 | 1,401 |
| Area to be Avoided | Area to be Avoided | 93614.7 | 930 |
| East Area to be Avoided | Area to be Avoided | 71226.7 | 59 |
| Area to be Avoided | Area to be Avoided | 68781.1 | 1,347 |
| Amchitka Area to be Avoided | Area to be Avoided | 68602.7 | 106 |

## Coverage and vintage

US waters, including Alaska and the Pacific territories. The bounding box is
-180.000, 9.356 to 180.000, 66.567: it touches both
±180°, because 2 polygons reach the western edge and 1 the
eastern. No single polygon spans more than 180° of longitude, so the Aleutian zones are already
cut at the antimeridian in the source and a naive bounding-box filter still behaves.

The shapefile's vintage conflicts with the metadata record. The file at
`encdirect.noaa.gov/theme_layers/data/shipping_lanes/shippinglanes.zip` has
`Last-Modified: 2020-11-09` (checked 2026-12-03) and its DBF carries
`DBF_DATE_LAST_UPDATE=2020-11-08`, while the [InPort record](https://www.fisheries.noaa.gov/inport/item/39986) gives a maintenance
frequency of weekly, a publication date of 2015-12-04 and a record updated 2026-03-04. Treat the
file as a 2020 snapshot. The [ArcGIS REST service](https://encdirect.noaa.gov/arcgis/rest/services/NavigationChartData/MarineTransportation/MapServer) that InPort also lists is the place to
look for anything newer; this collection takes the file because it is a stable, citable download,
and a reader who needs the current picture should query the service.

Routeing measures change: IMO adopts new schemes and amends existing ones at MSC sessions, and
the right-whale speed-restriction zones are seasonal. A 2020 snapshot will be missing recent
measures, and nothing in the file dates an individual polygon.

## Accuracy and fitness

NOAA's use constraint is explicit: "These data are intended for coastal and ocean use planning.
Not for navigation." ([InPort record](https://www.fisheries.noaa.gov/inport/item/39986)); access constraints are "None". The geometry is
chart-derived and the shapefile declares WGS 84, so it is published here unprojected, with
`ST_MakeValid` applied and nothing else changed.

## Where to fix the data

Report errors to NOAA Office of Coast Survey; this mirror cannot correct the source data. The
contact on the [InPort record](https://www.fisheries.noaa.gov/inport/item/39986) is Patrick Keown
([patrick.keown@noaa.gov](mailto:patrick.keown@noaa.gov)), or use the
[Coast Survey inquiry form](https://www.nauticalcharts.noaa.gov/customer-service/assist/).

## Further reading

- [InPort metadata record 39986](https://www.fisheries.noaa.gov/inport/item/39986) for the abstract, constraints and the REST links
- [ArcGIS REST service](https://encdirect.noaa.gov/arcgis/rest/services/NavigationChartData/MarineTransportation/MapServer), the fresher form of the same layer
- [IHO S-57 Appendix A, Object Catalogue](https://iho.int/uploads/user/pubs/standards/s-57/31Main.pdf) for the object classes
- [33 CFR part 166, Shipping Safety Fairways](https://www.ecfr.gov/current/title-33/chapter-I/subchapter-L/part-166) and
  [COLREGS rule 10, traffic separation schemes](https://www.ecfr.gov/current/title-33/section-83.10)
- This catalog's [traffic and infrastructure dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/traffic-infrastructure.md),
  section "NOAA/MarineCadastre shipping fairways, lanes, zones (US TSS)"

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`noaa-shipping-fairways-lanes.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.parquet) | 2.0 MB |
| PMTiles | [`noaa-shipping-fairways-lanes.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/shipping-traffic/noaa-shipping-fairways-lanes/noaa-shipping-fairways-lanes.pmtiles) | 6.0 MB |

Row count: 332 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| NOAA theme layer (default) | Colour by the producer's own `theme_layer`: magenta traffic lanes, dark magenta separation zones, pink precautionary areas, fuchsia fairways, pale pink recommended routes, dark red areas to be avoided, violet right-whale speed restrictions, teal particularly sensitive sea areas. Eight categories, every one present in the data. |
| What the zone asks of a vessel | The same eight categories relabelled by the obligation they carry (keep out, slow down, navigate with caution, follow the lane) rather than by the chart layer they came from. Use this one when reading the map as rules. |
| S-57 object class | Colour by the chart object class (`TSSLPT`, `TSEZNE`, `PRCARE`, `RESARE`, `FAIRWY`, `TWRTPT`, `DWRTPT`, `RECTRC`). Coarser than the theme layer, because one RESARE covers areas to be avoided, speed restrictions and sensitive sea areas, but it is the vocabulary the ENC itself uses. |
| Area of the zone | Stepped magenta by area in square kilometres: under 1, 1-10, 10-100, 100-1,000, 1,000-10,000 and over 10,000. Separates the short lane segments from the ocean-scale areas to be avoided. |
| Chart note cites IMO | Magenta where the chart note or the feature name mentions IMO (an adopted routeing measure or a circular), pale where it does not. A false value means the note is silent; the measure can still be IMO-adopted. |
| Single colour | Every polygon in one magenta tone: a plain overlay to put under a track or a traffic-density raster. No legend, by design. |

## Source and license

Producer: [NOAA Office of Coast Survey](https://nauticalcharts.noaa.gov/).
Original source: [NOAA Shipping Fairways, Lanes, and Zones for US waters](https://www.fisheries.noaa.gov/inport/item/39986).
Original files:

- [shippinglanes.zip](https://encdirect.noaa.gov/theme_layers/data/shipping_lanes/shippinglanes.zip)
- [ArcGIS REST](https://encdirect.noaa.gov/arcgis/rest/services/NavigationChartData/MarineTransportation/MapServer)

Mirrored release: **zip 2020-11-09; record updated 2026-03-04**.

License: [US Government work; use constraint: coastal and ocean use planning, not for navigation](https://www.fisheries.noaa.gov/inport/item/39986). No license field in InPort; access constraints none. Zip dated 2020-11-09 vs weekly maintenance in record: compare with REST layers.

Attribution: *NOAA Office of Coast Survey; MarineCadastre.gov*

Cite as: *NOAA Office of Coast Survey. Shipping Fairways, Lanes, and Zones for US waters.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
