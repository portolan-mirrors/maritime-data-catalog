# Pilot boarding areas in US waters (MarineCadastre)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html).

168 pilot boarding areas in United States waters — the patches of water where a pilot transfers to or from a ship — published by NOAA Office for Coastal Management on [MarineCadastre.gov](https://marinecadastre.gov/data/) for 159 named pilot stations. Each row carries the station name and the source document's own words for where the boarding happens; this catalog parses the distance, the true bearing and the quoted position out of that text into `offset_distance_nm`, `offset_bearing_deg` and `has_cited_position`. For AIS work these polygons explain a signature that otherwise looks like trouble: a deep-draft vessel slowing to a near-stop a few miles off the coast, then getting under way again, is usually embarking a pilot, and a port call effectively begins here rather than at the berth. US waters only, from Attu Island to the US Virgin Islands. Geometry is CRS84, transformed from the source's NAD83. **For coastal and ocean planning, not for navigation.** [MarineCadastre data registry](https://marinecadastre.gov/data/) · [dataset page on data.gov](https://catalog.data.gov/dataset/pilot-boarding-areas) · [license and disclaimer](https://www.marinecadastre.gov/about/disclaimer.html).

## What a row is

One row per boarding area polygon. 168 rows, 168 with geometry, 168 in the
tiles, over 159 distinct `station_name` values. Areas run from 0.4302 km² to
38.6 km² (median 2.693 km², total 641.5 km²).
0 rows are multi-part. The layer is 231,904 vertices in total, the
largest polygon 5,137, and 2 rows exceed 2,000 vertices, so a
point-in-polygon join needs no `*-subdivided` companion and none is published.

The stations with more than one boarding area: Saint Thomas Island (4), Kuskokwim Bay (2), Long Beach (2), Miami (2), Port Angeles (2), Saint George Island (2), Saint Paul Island (2). A station has several when different
approaches, drafts or weather call for different boarding places, so `station_name` is not a key.

## The description is the real definition

The polygon is a digitisation; the authority is the sentence in `description`. How tightly those
sentences pin the place:

| `description_kind` | Polygons | Median km² |
|---|---:|---:|
| distance only | 60 | 2.69 |
| relative to a feature | 54 | 2.69 |
| distance and bearing | 54 | 2.69 |

- `offset_distance_nm` parsed on 114 rows (67.9%),
  from 0.3 to 17.4 nm (median 1.5 nm).
- `offset_bearing_deg` parsed on 54 rows (32.1%).
- 84 rows (50.0%) quote a latitude and longitude in the text.
- 2 descriptions contain a literal newline, so trim before printing them in a
  table.

The largest and smallest areas, with the start of their descriptions:

| `station_name` | km² | Kind | Description (start) |
|---|---:|---:|---:|
| Cape Henry | 38.6 | relative to a feature | North of Cape Henry Light |
| Portland | 32.5 | distance only | 2.0 nm radius is centered at 43°31'36.6"N,70°05'30.0"W |
| Chesapeake Bay | 27.5 | relative to a feature | Vicinity of Chesapeake Channel Mid-Channel Lighted Whistle B |
| Calcasieu 1 | 23.2 | distance only | 1.0 nm of 29°38.8'N,93°19.5'W and thence an area 1.0 nm wide |
| Calcasieu 3 | 20.5 | distance only | 1.0 nm of a point in 29°27.3'N,93°13.4'W and thence an area  |
| Calcasieu 2 | 19.3 | distance only | 1.0 nm wide and extending 2.5 nm northwest and southeast fro |
| Cape Henlopen | 17.6 | relative to a feature | Within the Precautionary Area and centered on the Lighted Wh |
| Wilmington | 15.9 | distance only | 1.0 nm seaward of Cape Fear River Entrance Lighted Whistle B |

| `station_name` | km² | Description (start) |
|---|---:|---:|
| Brewerton Channel | 0.4302 | Channel area east of Francis Scott Key Bridge |
| Saint Marys | 0.4985 | 0.5 nm north Lighted Buoy 6 |
| Saint Marys Deep Draft | 0.4986 | Vicinity of St. Marys Entrance Lighted Buoy STM |
| Delaware Canal | 0.9406 | Vicinity of Chesapeake City Bridge |
| Saint Thomas Island | 0.987 | 0.5 nm south of Flamingo Point |

## Coverage and vintage

US waters only. The bounding box is -178.080, 13.439 to
177.622, 71.342, which spans the antimeridian because the layer reaches
both Attu Island (Alaska, east longitude) and Guam; no single polygon crosses it, so a naive
bounding-box filter over the Pacific still behaves.

The zip was last modified **2026-07-06** (checked 2026-12-03), which makes this the freshest of
the three MarineCadastre layers in this catalog. The layer carries no per-row date: there is no
column for when a boarding area was established or last revised, so a row cannot be aged.

Pilotage itself is regulated by the states for most waters and federally for the Great Lakes
([46 CFR part 401](https://www.ecfr.gov/current/title-46/chapter-II/subchapter-B/part-401)); the pilot associations listed by the
[American Pilots' Association](https://www.americanpilots.org/) are the operational authority for where their pilots
actually board, and they can change a boarding place without this layer changing.

## Accuracy and fitness

MarineCadastre's use constraint for the layer is "For coastal and ocean planning"
([data.gov record](https://catalog.data.gov/dataset/pilot-boarding-areas)). **Do not navigate with it**, and do not treat a polygon edge as a
boundary with legal effect: unlike the anchorage and danger-zone layers in this catalog, a pilot
boarding area is an operational convention, not a regulation. Positions are published in NAD83
and converted here to CRS84, a shift of about a metre.

## Where to fix the data

Report an error to the producer, not to this mirror: NOAA Office for Coastal Management,
[coastal.info@noaa.gov](mailto:coastal.info@noaa.gov), through
[MarineCadastre.gov](https://marinecadastre.gov/data/). A boarding place that has moved is a matter for the pilot
association concerned.

## Further reading

- [Pilot Boarding Areas on data.gov](https://catalog.data.gov/dataset/pilot-boarding-areas)
- [MarineCadastre.gov data registry](https://marinecadastre.gov/data/) and [disclaimer](https://www.marinecadastre.gov/about/disclaimer.html)
- [American Pilots' Association](https://www.americanpilots.org/) for who pilots which waters
- [46 CFR part 401](https://www.ecfr.gov/current/title-46/chapter-II/subchapter-B/part-401), Great Lakes pilotage regulations
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 7, which proposed this collection

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`marinecadastre-pilot-boarding-areas.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.parquet) | 3.1 MB |
| PMTiles | [`marinecadastre-pilot-boarding-areas.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/marinecadastre-pilot-boarding-areas/marinecadastre-pilot-boarding-areas.pmtiles) | 0.5 MB |

Row count: 168 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Area of the boarding area (default) | Stepped amber by area in square kilometres: under 0.5, 0.5-2, 2-8, 8-30, 30-100 and over 100. Size is the clearest signal in a layer with only two source attributes, and it separates a tight boarding circle from an offshore boarding ground. |
| How the description defines it | Dark amber where the source text gives a distance and a true bearing from a named feature, mid amber where it gives a distance only, pale amber where it only says 'north of' or 'in the vicinity of'. A map of how exactly the boarding place is specified. |
| Offset distance in the description | Stepped amber by the distance in nautical miles the description puts between the boarding place and its reference feature: under 1, 1-2, 2-4, 4-8 and over 8 nm. Areas whose description gives no distance are grey. |
| Description quotes a position | Darker amber where the description quotes a latitude and longitude in degrees and minutes, pale where it names a feature without coordinates. The darker polygons are the ones a reader can check against the source text. |
| Single colour | Every polygon in one amber tone: a plain overlay to put under a track. No legend, by design. |

## Source and license

Producer: [NOAA Office for Coastal Management](https://marinecadastre.gov/).
Original source: [Pilot Boarding Areas, MarineCadastre.gov](https://catalog.data.gov/dataset/pilot-boarding-areas).
Original files:

- [PilotBoardingArea.zip (2,440,426 bytes; verified live 2026-12-03)](https://marinecadastre.gov/downloads/data/mc/PilotBoardingArea.zip)

Mirrored release: **zip Last-Modified 2026-07-06**.

License: [US Government work (public domain)](https://www.marinecadastre.gov/about/disclaimer.html). No formal license; US federal work, as with the other MarineCadastre layers in this group.

Attribution: *NOAA Office for Coastal Management, MarineCadastre.gov, Pilot Boarding Areas*

Cite as: *NOAA Office for Coastal Management. Pilot Boarding Areas. MarineCadastre.gov. Retrieved <date>.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
