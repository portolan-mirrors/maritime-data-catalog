# UN/LOCODE locations

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Mixed: UN/LOCODE CC BY 4.0, Nominatim/OSM ODbL, Wikidata CC0 (the mirror's own statement)](https://github.com/cristan/improved-un-locodes). Share-alike: attribution is required, and a database derived from this one must be released under the same terms.

UN/LOCODE as points: 116,095 United Nations Code for Trade and Transport Locations entries, 114,596 of them (98.7%) with a coordinate, covering 249 country codes, of which 17,531 are recorded as maritime ports. This is the table that resolves an AIS Message 5 destination field, which very often holds nothing but a bare LOCODE such as `NLRTM`, to a place on the map, and the crosswalk between port records that key on the code. Built from the coordinates-improved community mirror [cristan/improved-un-locodes](https://github.com/cristan/improved-un-locodes) rather than from [UNECE's own release](https://unlocode.unece.org/publications), because the official list places only about 80% of its locations and some of those positions are wrong; the price is a mixed licence, stated in full in the [README](README.md), and a `coordinate_source` column on every row saying which licence applies to that row's position. UNECE's status and function classifiers are decoded into companion `*_desc` columns from UNECE's own code lists. The point is a town or city centre, not a berth or a port entrance. See the [agent guide](AGENTS.md) for the destination-resolution recipe and its traps.

## Licence: three licences in one table, and how to tell them apart

This collection is `share-alike` because some of its coordinates are OpenStreetMap data. The mirror states the
mix itself ([README](https://github.com/cristan/improved-un-locodes#readme)), and it applies per column and, for the coordinates, per row:

| Part of the table | Licence | Holder |
|---|---|---|
| The code list: `locode`, `name`, `status`, `function`, `subdivision`, `iata`, `remarks`, `date_yymm` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | UNECE — but see the conflict below |
| Coordinates where `coordinate_source = 'openstreetmap'` (24,178 rows) | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), via [Nominatim](https://nominatim.org/release-docs/latest/api/Overview/) |
| Coordinates where `coordinate_source = 'wikidata'` (1,202 rows) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | [Wikidata](https://www.wikidata.org/) |
| Everything else the mirror adds (`parents.csv`, the alias list) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | the mirror; "No attribution to this repo is needed" |

Because the ODbL coordinates are mixed into the same file, **treat the whole file as ODbL unless you drop the
`openstreetmap` rows**: a database derived from it must be released under the same terms. Filtering
`coordinate_source <> 'openstreetmap'` leaves 91,917 rows whose
positions carry no share-alike obligation, at the cost of the coverage the mirror exists to provide.

**UNECE's own terms contradict themselves, and the question is open.** The mirror's
[attribution file](https://github.com/cristan/improved-un-locodes/blob/main/ATTRIBUTION.txt) says so in UNECE's own words: the [site terms](https://unlocode.unece.org/terms) "allow
personal, non-commercial use without any right to resell or redistribute or to create derivative works", while
"the footer of the same site says 'All UN/CEFACT standards are free to use under CC By 4.0 license'", and "we
could not establish which applies to the code list". This catalog has not resolved it either; the question is on
the maintainer's list in
[docs/HANDOFF.md](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/HANDOFF.md). Until
UNECE answers in writing, this collection is built from the mirror and classed `share-alike`, which is the
mirror's own published position rather than a reading of UNECE's terms by this catalog. If you need certainty
about the code list itself, ask UNECE.

Neither UNECE nor the mirror endorses this republication.

## What a row is

One UN/LOCODE entry: a two-letter country code, a three-character location code, a name, and UNECE's classifiers
saying what the place does and how well the entry is verified. `NLRTM` is
Rotterdam at 4.5000, 51.9167, function `Maritime transport (sea port or maritime port), Rail transport, Road transport, Air transport (airport) or space transport (spaceport), International Mail Processing Centre (IMPC) recognized by the Universal Postal Union (UPU)`.

A UN/LOCODE is **not** a port. It is a location code used in trade documents, and UNECE assigns them to towns,
villages, airports, rail yards, postal exchange offices, border crossings and offshore installations as well as
to seaports. Of 116,095 rows, 17,531 (15.1%) carry the maritime-port function.
What a row is for, one label per row, maritime reading first:

| `function_class` | Rows |
|---|---:|
| maritime port | 17,531 |
| multimodal | 13,066 |
| inland road or rail | 78,783 |
| airport | 5,380 |
| postal exchange office | 116 |
| fixed transport installation | 235 |
| cross-border | 77 |
| not officially functional | 907 |

The full eight-position classifier is kept in `function` and decoded in `function_desc`; a location can hold
several functions at once:

| Position | Code | Meaning | Rows |
|---|---|---|---:|
| 1 | `1` | maritime port | 17,531 |
| 2 | `2` | rail terminal | 13,144 |
| 3 | `3` | road terminal | 90,420 |
| 4 | `4` | airport | 9,029 |
| 5 | `5` | postal exchange office | 816 |
| 6 | `6` | multimodal | 15,107 |
| 7 | `7` | fixed transport installation | 322 |
| 8 | `B` | cross-border | 484 |

UNECE's code list also defines `8` (inland water transport) and `A` (Special Economic Zone); neither occurs in
this release.

## Coverage, and where the coordinates come from

114,596 of 116,095 rows (98.7%) have a coordinate — the number the mirror
exists to raise, against roughly 80% in UNECE's own list. The remaining 1,499 rows are kept with a
null geometry, because this catalog drops no source row, and they do not reach the tiles. Of the maritime ports,
16,676 of 17,531 are placed.

| `coordinate_source` | Rows | Share |
|---|---:|---:|
| `official` | 89,125 | 76.8% |
| `openstreetmap` | 24,178 | 20.8% |
| `none` | 1,499 | 1.3% |
| `wikidata` | 1,202 | 1.0% |
| `other_locode` | 91 | 0.1% |

`coordinate_disagreement_km` records how far the two sources the mirror compared were apart, for the
88,085 rows where a comparison was possible. It is a disagreement measure, not an error bar: a big
number means the sources name different places, not that this one is wrong by that much.

| Disagreement (km) | Rows |
|---|---:|
| 0 | 14,930 |
| 1-4 | 67,104 |
| 5-19 | 2,355 |
| 20-99 | 1,494 |
| 100-499 | 1,292 |
| 500+ | 910 |

The worst disagreements are the rows to distrust first:

| `locode` | Name | Country | km | `coordinate_source` |
|---|---|---|---:|---|
| `MYSBS` | Sungai Besi | MY | 17,326 | `openstreetmap` |
| `SVSSO` | Armenia | SV | 16,958 | `openstreetmap` |
| `MXVEP` | Venta Parada | MX | 15,564 | `openstreetmap` |
| `INRAR` | Raichur | IN | 15,469 | `openstreetmap` |
| `AUMID` | Midland | AU | 15,157 | `openstreetmap` |
| `VETIN` | Tinaquillo | VE | 14,732 | `openstreetmap` |

Country coverage is very uneven. The twelve largest hold 79,151 of 116,095 rows
(68.2%):

| `country` | Name | Rows |
|---|---|---:|
| `US` | United States | 20,858 |
| `FR` | France | 14,370 |
| `DE` | Germany | 10,025 |
| `GB` | United Kingdom | 5,878 |
| `IT` | Italy | 5,801 |
| `BR` | Brazil | 5,635 |
| `ES` | Spain | 4,768 |
| `CA` | Canada | 3,225 |
| `AU` | Australia | 2,593 |
| `JP` | Japan | 2,170 |
| `PL` | Poland | 1,952 |
| `NL` | Netherlands | 1,876 |

## Quirks

- **A LOCODE is a place, not a berth.** The point is a town or city centre. `NLRTM` is one point for the whole
  port of Rotterdam. Use it to resolve a declared destination, never to decide whether a vessel is alongside;
  for that, join to a port-area or anchorage collection in this group.
- **`coordinates_ddmm` is not UNECE's original coordinate.** The mirror rewrites that field to the coordinate it
  finally chose, in UNECE's degrees-and-minutes format, so on the 25,474 rows whose coordinate is
  not `official` it re-encodes an OpenStreetMap or Wikidata position. UNECE's own value is in the mirror's
  [code-list.csv](https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/code-list.csv).
- **`status = 'RL'` is not approval.** It is the commonest value (85,513 rows) and
  means only that the name was checked against a gazetteer. The `A*` codes are the approved forms.
- **Functions are incomplete.** The mirror's [notes](https://github.com/cristan/improved-un-locodes/blob/main/determining-locations.md) give Port Tampa (`USPOT`) as a place
  with "Port" in its name and only the rail function set. A missing `1` is weak evidence that somewhere is not a
  port.
- **`XZ` is not a country.** UN/LOCODE uses it for "Installations in International Waters", 46 rows here,
  mostly named offshore oil and gas fields: `XZAAD` Aasgard (Country: NO); `XZALV` Alve; `XZANT` Ardjuna (Country: ID); `XZANU` Anoa Natuna (Country: ID); `XZBRA` Brage. They have no `iso3`, and `remarks` often names the country the
  field lies off.
- **Several LOCODEs can share a point.** Where `coordinate_source = 'other_locode'`
  (91 rows) the mirror reused another entry's coordinate outright.
- **Entries marked for removal are still here.** `change_desc = 'to be removed'` and `status = 'XX'` mark entries
  UNECE intends to drop, and the mirror deliberately keeps some deleted codes because they are still in use. A
  destination string can legitimately hold a dead code.
- **UNECE's subdivision codes lag ISO 3166-2**, so `subdivision_name` resolves on 98,898 of the
  102,140 rows that carry a code.

## Fixing the data

Corrections to the code list itself go to UNECE, which maintains UN/LOCODE with UN/CEFACT and publishes twice a
year; the [download and submission page](https://unece.org/trade/cefact/UNLOCODE-Download) is the route in, and a request normally comes through a
national body. Corrections to a **coordinate** belong either in
[OpenStreetMap](https://www.openstreetmap.org/copyright), where the mirror will pick them up on its next run, or in the mirror's
[issue tracker](https://github.com/cristan/improved-un-locodes/issues) when the mirror has chosen the wrong place. Fixes reach this catalog when the
mirror rebuilds. Do not file data corrections against this mirror-of-a-mirror; file problems with the conversion,
the decoding or the documentation on the
[catalog issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [improved-un-locodes README](https://github.com/cristan/improved-un-locodes#readme) — what the mirror changes and why, and its licence statement
- [improved-un-locodes ATTRIBUTION.txt](https://github.com/cristan/improved-un-locodes/blob/main/ATTRIBUTION.txt) — the UNECE licence conflict in UNECE's own words
- [improved-un-locodes datapackage.json](https://github.com/cristan/improved-un-locodes/blob/main/datapackage.json) — the field descriptions quoted in `table:columns`
- [Determining locations](https://github.com/cristan/improved-un-locodes/blob/main/determining-locations.md) — the mirror's own account of how unreliable each UN/LOCODE field is
- [UN/LOCODE publications](https://unlocode.unece.org/publications) and [UNECE's UN/LOCODE page](https://unece.org/trade/uncefact/unlocode)
- [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and [the OpenStreetMap copyright page](https://www.openstreetmap.org/copyright)
- This catalog's
  [ports and anchorages dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md)
  and [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 2

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`un-locode.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.parquet) | 7.2 MB |
| PMTiles | [`un-locode.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/un-locode/un-locode.pmtiles) | 9.5 MB |

Row count: 116,095 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| What the location is for (function) (default) | Colour by the first function the UN/LOCODE function classifier lists, maritime reading first: dark teal maritime port, green multimodal, olive inland road or rail, blue airport, purple postal exchange office, magenta fixed transport installation, orange cross-border, slate 'not officially functional'. Ports are drawn larger and on top, because a port is what an AIS destination usually means. |
| Where the coordinate came from | Teal: UNECE's own coordinate was accepted. Light green: the coordinate is from OpenStreetMap via Nominatim, because UNECE published none or published one that failed a check. Purple: from Wikidata. Orange: another UN/LOCODE's coordinate was reused. Grey: no coordinate at all (those rows carry no geometry and so do not appear). Read this before trusting a position. |
| How far the sources disagree (km) | Pale to dark green steps by `coordinate_disagreement_km`, the rounded great-circle distance between the coordinate published here and the alternative the mirror compared it against: under 1 km, 1-4, 5-19, 20-99, 100-499, 500 km and more. Dark points are places where the two sources name different spots on the earth; treat them as unresolved. Rows with no comparison (no alternative source) are not coloured by this style. |
| UNECE approval status | Colour by UNECE's two-letter status indicator, decoded in `status_desc`: teals are the approved forms (approved by a national agency, customs, a facilitation body, a standardisation body, the UN/LOCODE maintenance agency, or adopted by IATA or ECLAC), grey is 'recognised location' (the commonest value by far - name checked against a gazetteer, nothing more), yellow 'not verified since date of entry', blue a national request, magenta a user request not officially approved, red 'will be removed from the next issue'. |
| The twelve countries with the most entries | One colour for each of the twelve countries holding the most UN/LOCODE entries, and grey for everywhere else. UN/LOCODE coverage is extremely uneven between countries, and this is the fastest way to see it: the listed twelve hold most of the table. |
| Every location, one colour | Every location as one small dark teal dot, no classification. Use it to read the shape of the coverage itself - where UN/LOCODE is dense and where it is empty - without a colour scheme competing for attention. A single-colour layer carries no legend by design. |

## Source and license

Producer: [United Nations Economic Commission for Europe (UNECE)](https://unece.org/trade/cefact/UNLOCODE-Download), [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Original source: [UN/LOCODE (UNECE), via the coordinates-improved mirror cristan/improved-un-locodes](https://unlocode.unece.org/publications).
Original files:

- [code-list-improved.csv, the file this collection is built from (coordinates for 98.71% of locations, verified by counting 2026-12-04; the coordinates make this file ODbL)](https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/code-list-improved.csv)
- [code-list.csv, the mirror's copy of UNECE's own code list with UNECE's original coordinates (the improved file overwrites them)](https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/code-list.csv)
- [function-classifiers.csv, UNECE's wording for the 8-position function classifier decoded into function_desc](https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/function-classifiers.csv)
- [status-indicators.csv, UNECE's wording for the status codes decoded into status_desc](https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/status-indicators.csv)
- [parents.csv, the location hierarchy UN/LOCODE itself does not record, joined here as parent_locode](https://raw.githubusercontent.com/cristan/improved-un-locodes/main/data/parents.csv)
- [The mirror's ATTRIBUTION.txt, which records the UNECE licence contradiction in UNECE's own words](https://github.com/cristan/improved-un-locodes/blob/main/ATTRIBUTION.txt)
- [datapackage.json, the field descriptions quoted in table:columns (it does not cover Source, Distance or CoordinatesDecimal)](https://github.com/cristan/improved-un-locodes/blob/main/datapackage.json)
- [UNECE UN/LOCODE publications (csv/txt/mdb; licence terms conflict, see license_note)](https://unlocode.unece.org/publications)

Mirrored release: **UNECE publishes twice yearly; the mirror rebuilds continuously from the 'Pre-Release (Latest)' and carries no version of its own, so the retrieval date in `updated` is the version**.

License: [Mixed: UN/LOCODE CC BY 4.0, Nominatim/OSM ODbL, Wikidata CC0 (the mirror's own statement)](https://github.com/cristan/improved-un-locodes). VERIFIED 2026-12-04 against the mirror's own README and ATTRIBUTION.txt. UNECE's terms CONTRADICT THEMSELVES and the question is still OPEN: the mirror's ATTRIBUTION.txt records that the site terms (https://unlocode.unece.org/terms) 'allow personal, non-commercial use without any right to resell or redistribute or to create derivative works', that 'the footer of the same site says "All UN/CEFACT standards are free to use under CC By 4.0 license"', and that 'we could not establish which applies to the code list'. ASK UNECE for a written answer; until then the collection carries the MIRROR's published position rather than this catalog's reading of UNECE's terms. The mirror's licence statement is per part, not blanket: UN/LOCODE code list CC BY 4.0 (UNECE); the Nominatim/OSM coordinates in code-list-improved.csv ODbL 1.0, and the mirror says explicitly 'code-list-improved.csv contains coordinates from it, so that file is shared under ODbL 1.0'; Wikidata CC0 1.0; everything else in the repo CC0 1.0 with 'no attribution to this repo is needed'. `share-alike` is therefore correct AND load-bearing: the ODbL coordinates are mixed into the same file, so the whole file is ODbL unless a consumer drops the 24,178 rows with coordinate_source = 'openstreetmap'. The collection publishes coordinate_source on every row so a consumer can do exactly that, and the README states the share-alike obligation and the UNECE conflict up front, with the per-part table.

Attribution: *UNECE UN/LOCODE (CC BY 4.0); coordinates (c) OpenStreetMap contributors (ODbL) via Nominatim; aliases and some coordinates from Wikidata (CC0); compiled by cristan/improved-un-locodes*

Cite as: *UNECE. United Nations Code for Trade and Transport Locations (UN/LOCODE). Coordinates improved by cristan/improved-un-locodes. Retrieved <date>.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
