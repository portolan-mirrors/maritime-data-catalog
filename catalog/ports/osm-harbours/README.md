# OpenStreetMap harbours, ports, anchorages and marinas

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [Open Data Commons Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Share-alike: attribution is required, and a database derived from this one must be released under the same terms.

## Licence and attribution, first

This is OpenStreetMap data under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/), which is a
**share-alike** licence: it may be copied, distributed and adapted, OpenStreetMap must be
credited, and a database derived from it must be released under the ODbL as well. OSM's
own wording ([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)):

> “OpenStreetMap® is open data, licensed under the Open Data Commons Open Database License (ODbL) by the OpenStreetMap Foundation (OSMF).”

Credit **© OpenStreetMap contributors**. OSM's own attribution guidance: credit “© OpenStreetMap contributors”, and make clear that the data is available under the Open Database License.

## What a row is

One OSM element carrying at least one of seven tags. 49,558 rows, all
49,558 with geometry, all 49,558 tiled. The seven extracts returned
75,839 tag matches for 49,563 distinct features: 25,054
features carry more than one of the tags, which accounts for most of the difference, and
5 `type=site` relations held no polygon member at all (only nodes and
open ways grouped by the relation) and were dropped, which accounts for the rest.

| `harbour_kind` | Rows | What it is |
|---|---:|---:|
| `harbour` | 26,496 | A harbour: `seamark:type=harbour` or the generic `harbour=yes`. |
| `marina` | 10,132 | A leisure marina: `leisure=marina`. |
| `port` | 7,978 | A commercial port area: `industrial=port` or `landuse=harbour`. |
| `anchorage` | 4,690 | A charted anchorage: `seamark:type=anchorage`. |
| `harbour_basin` | 262 | An enclosed basin inside a harbour: `seamark:type=harbour_basin`. |

| `geometry_kind` | Rows |
|---|---:|
| `area` | 28,130 |
| `point` | 21,182 |
| `line` | 246 |

### The tag set, and why these seven

Every tag below was chosen from [taginfo](https://taginfo.openstreetmap.org/) element counts and the OSM wiki's
own definition, both read on 2026-12-04. The wiki text is quoted verbatim; the counts are
taginfo's worldwide totals, which the extract reproduces to within a few features (the
database moves between the two reads).

| Tag | The OSM wiki's own definition | taginfo elements | nodes / ways / rel. | `harbour_kind` |
|---|---|---:|---:|---|
| [`industrial=port`](https://wiki.openstreetmap.org/wiki/Tag:industrial=port) | “Port area handling commercial traffic” | 5,513 | 105 / 4,580 / 828 | `port` |
| [`harbour=yes`](https://wiki.openstreetmap.org/wiki/Key:harbour) | “General harbour tag” | 5,247 | 3,644 / 1,339 / 264 | `harbour` |
| [`landuse=harbour`](https://wiki.openstreetmap.org/wiki/Tag:landuse=harbour) | “The harbour land, consisting of queys, wharfs, piers, warehouses, storage areas, stockpiles, service roads, railway tracks, and much more. Often behind a fence with its own access control.” | 2,559 | 35 / 2,334 / 190 | `port` |
| [`seamark:type=harbour`](https://wiki.openstreetmap.org/wiki/Tag:seamark:type=harbour) | “A harbour installation with a service or commercial operation of public interest.” | 25,533 | 11,433 / 12,959 / 1,141 | `harbour` |
| [`seamark:type=harbour_basin`](https://wiki.openstreetmap.org/wiki/Seamarks/Harbours) | no wiki page of its own; listed in the Seamarks/Harbours tag table | 263 | 11 / 133 / 119 | `harbour_basin` |
| [`seamark:type=anchorage`](https://wiki.openstreetmap.org/wiki/Tag:seamark:type=anchorage) | “An area in which vessels anchor or may anchor.” | 4,704 | 2,545 / 2,099 / 60 | `anchorage` |
| [`leisure=marina`](https://wiki.openstreetmap.org/wiki/Tag:leisure=marina) | “A facility for mooring leisure yachts and motor boats.” | 32,062 | 15,037 / 15,720 / 1,305 | `marina` |

Tags considered and left out, with the count that settled it:

| Tag | taginfo elements | Why not |
|---|---:|---|
| `seamark:type=mooring` | 76,314 | 74,539 of 76,314 are nodes: individual mooring buoys and bollards, not harbours. Including them would quadruple the collection with furniture. |
| `man_made=pier` | 759,810 | A pier is a structure inside a harbour, mapped 760,000 times worldwide, mostly as small ways. Out of scope for an 'is this vessel in a port' join. |
| `amenity=ferry_terminal` | 37,665 | A terminal building or stop, not a harbour area; many are on lakes and rivers. |
| `waterway=dock` | 7,152 | The dock structure (a gated basin), overlapping `seamark:type=harbour_basin` where it matters at sea and otherwise inland. |
| `landuse=port` | 2 | 2 uses worldwide; `industrial=port` and `landuse=harbour` are the tags in use. |
| `harbour=marina / harbour=fishing` | 75 | 9 and 66 uses; `leisure=marina` and `seamark:harbour:category=fishing` carry the same meaning at scale, and both are queried. |

The research dossier named `landuse=port`; taginfo shows 2 uses of it worldwide, so
`industrial=port` and `landuse=harbour` were queried instead. That correction is recorded
in the registry entry's `notes`.

### How the data was fetched, and why not from a planet file

Each tag is rare enough that the whole world fits in one Overpass query: seven queries,
about 270 MB of OSM XML, about 14 minutes. The alternatives were a planet PBF (80 GB) or
Overture's base theme, which carries neither the `seamark:*` keys that hold the nautical
meaning nor OSM `source_tags` for these features. The queries are stored beside the
extracts as `.overpassql` files, and the exact form is in the
[agent guide](AGENTS.md).

## Coverage

Bounding box -179.003, -77.845 to 179.592, 80.775. The
features are worldwide, but density is not: OSM coverage follows its mapper community, so
northern Europe is mapped in far more detail than west Africa or the Pacific. A gap here
reflects a gap in OSM mapping, not an absence of harbours.

Names, operators and external identifiers:

| Column | Non-null rows | Share |
|---|---:|---:|
| `name` | 29,802 | 60.1% |
| `seamark_name` | 5,952 | 12.0% |
| `name_en` | 2,132 | 4.3% |
| `operator` | 4,345 | 8.8% |
| `website` | 5,987 | 12.1% |
| `wikidata` | 1,392 | 2.8% |
| `harbour_category` | 24,445 | 49.3% |
| `anchorage_category` | 936 | 1.9% |

### Charted harbour categories (S-57 CATHAF)

The twelve most common first values of `seamark:harbour:category`, decoded from the code
list on the OSM wiki's [Seamarks/Harbours](https://wiki.openstreetmap.org/wiki/Seamarks/Harbours) page:

| `harbour_category_primary` | Rows | S-57 CATHAF definition (OSM wiki) |
|---|---:|---:|
| `marina` | 21,097 | Yacht harbour/marina: a harbour with facilities for small boats and yachts. |
| `fishing` | 1,199 | Fishing harbour: a harbour with facilities for fishing boats. |
| `marina_no_facilities` | 1,120 | Yacht berths without facilities: a harbour for small boats and yachts without any facilities. |
| `cargo` | 168 | General cargo terminal: a terminal for handling general cargo. |
| `ferry` | 159 | Ferry terminal: a terminal for passenger and vehicle ferries. |
| `container` | 128 | Container terminal: a terminal for container ships. |
| `passenger` | 108 | Passenger terminal: a terminal for the loading and unloading of passengers. |
| `bulk` | 90 | Bulk terminal: a terminal for the handling of bulk materials such as iron ore, coal, etc. |
| `tanker` | 83 | Tanker terminal: a terminal for the bulk handling of liquid cargoes. |
| `shipyard` | 83 | Shipyard: a place where ships are built or repaired. |
| `roro` | 66 | RoRo-terminal: a terminal for roll-on roll-off ferries. |
| `naval` | 53 | Naval base: a centre of operations for naval vessels. |

54 of the 24,445 tagged rows carry only values outside that
code list (OSM free text such as `commercial`), and `harbour_category_desc` is null on
them rather than guessing.

### Anchorage categories (S-57 CATACH)

| `anchorage_category` (first value) | Rows | S-57 CATACH definition |
|---|---:|---:|
| `small_craft_mooring` | 348 | Small craft mooring area: an area in which yachts and small boats moor. |
| `small_craft` | 245 | Small craft anchorage: an area in which yachts and small boats anchor or may anchor. |
| `unrestricted` | 160 | Unrestricted anchorage: an area in which vessels anchor or may anchor. |
| `quarantine` | 36 | Quarantine anchorage: an area where a vessel anchors when satisfying quarantine regulations. |
| `raft` | 31 | Anchorage for rafts. |
| `tanker` | 25 | Tanker anchorage: an area in which tankers anchor or may anchor. |
| `explosives` | 20 | Explosives anchorage: an area set apart for anchored ships discharging or receiving explosives. |
| `deep_water` | 14 | Deep water anchorage: an area in which vessels of deep draught anchor or may anchor. |
| `24_hour` | 11 | Anchorage for periods up to 24 hours. |
| `cargo` | 8 | not in the CATACH code list |

24 of 936 rows carry only uncoded values.

### The largest mapped areas

| Name | `harbour_kind` | km² | Vertices |
|---|---|---:|---:|
| [Vancouver](https://www.openstreetmap.org/relation/15675404) | `port` | 468.1 | 26,020 |
| [4](https://www.openstreetmap.org/way/1012500504) | `anchorage` | 264.1 | 9 |
| [(unnamed)](https://www.openstreetmap.org/way/220138807) | `anchorage` | 244.4 | 5 |
| [Zona de Fondeo y Espera Oeste](https://www.openstreetmap.org/way/587826007) | `anchorage` | 174.6 | 5 |
| [No 1](https://www.openstreetmap.org/way/188884737) | `anchorage` | 148.0 | 5 |
| [Ría de Pontevedra](https://www.openstreetmap.org/relation/9982966) | `port` | 138.3 | 3,965 |
| [(unnamed)](https://www.openstreetmap.org/way/201863282) | `anchorage` | 126.9 | 5 |
| [Zona de Fondeo y Espera Este](https://www.openstreetmap.org/way/587826006) | `anchorage` | 118.7 | 5 |
| [(unnamed)](https://www.openstreetmap.org/way/220138793) | `anchorage` | 103.7 | 5 |
| [No.2](https://www.openstreetmap.org/way/1420323514) | `anchorage` | 102.9 | 6 |

## Quirks

- Marinas dominate the row count: 10,132 of
  49,558 rows are `leisure=marina`. A count of "ports" that does not filter
  `harbour_kind` is a count of yacht moorings.
- The mixed geometry is by design. Only the 28,130 `area` rows can
  answer "is this vessel inside the port". The 21,182 `point` rows
  are a position with no extent, and the 246 `line` rows are
  mapping mistakes kept rather than dropped (an open way tagged as a harbour), so the
  collection holds every element the tag query returned.
- A feature can carry several tags: 25,054 rows carry more than one of the
  seven tags; `harbour_kind` and `primary_tag` pick one by a documented precedence
  (`port > harbour_basin > harbour > anchorage > marina`), and `source_tags` keeps all of them. Finding
  "every marina" requires filtering `source_tags LIKE '%leisure=marina%'`, not `harbour_kind`.
- Features overlap each other. A marina inside a harbour inside a port area is three
  rows and three polygons covering the same water, by design in OSM. A point-in-polygon
  join returns all three; the smallest is usually the most specific match.
- The mapped area is not a legal port limit. No OSM polygon here is an official
  harbour authority boundary. A legal limit requires the national hydrographic office.
- Coverage follows the mapper community, and 19,756 rows have no
  name at all.
- Per-feature staleness is visible and uneven: `osm_timestamp` runs from
  2006-09-19 to 2026-12-03.
- Not for navigation. OSM's seamark tagging is derived from charts by volunteers and is
  not itself a chart; an official ENC is the navigation source.

## Fixing the data

Every row carries an `osm_url`. Signing in to OpenStreetMap there and editing the element,
a wrong category, a missing name or a misplaced polygon, is typically a five-minute fix,
and it reaches the next build of this collection. Nothing is fixable in this mirror
itself. For the seamark scheme in particular, the OpenSeaMap wiki pages
([Seamarks/Harbours](https://wiki.openstreetmap.org/wiki/Seamarks/Harbours), [Seamarks/Anchorages](https://wiki.openstreetmap.org/wiki/Seamarks/Anchorages)) document
what each tag and category means.

## Further reading

- [`industrial=port`](https://wiki.openstreetmap.org/wiki/Tag:industrial=port), [`harbour`](https://wiki.openstreetmap.org/wiki/Key:harbour),
  [`landuse=harbour`](https://wiki.openstreetmap.org/wiki/Tag:landuse=harbour), [`seamark:type`](https://wiki.openstreetmap.org/wiki/Key:seamark:type),
  [`leisure=marina`](https://wiki.openstreetmap.org/wiki/Tag:leisure=marina): the wiki pages every definition here is quoted from
- [Seamarks/Harbours](https://wiki.openstreetmap.org/wiki/Seamarks/Harbours) and [Seamarks/Anchorages](https://wiki.openstreetmap.org/wiki/Seamarks/Anchorages): the CATHAF and CATACH code lists
- [taginfo](https://taginfo.openstreetmap.org/): live element counts for every tag in and out of the set
- [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API): the service the extracts came from
- [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright): the licence and the attribution rules
- This catalog's [research dossier](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/ports-anchorages.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`osm-harbours.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.parquet) | 13.3 MB |
| PMTiles | [`osm-harbours.pmtiles`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/ports/osm-harbours/osm-harbours.pmtiles) | 46.8 MB |

Row count: 49,558 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| What kind of harbour (5 classes) (default) | The default. Dark amber for a commercial port area (`industrial=port` or `landuse=harbour`), mid amber for a harbour (`seamark:type=harbour` or `harbour=yes`), gold for a harbour basin, light gold for a charted anchorage, pale gold for a leisure marina. `harbour_kind` is derived: it collapses the seven OSM tags this collection is built from into the five things a row can be, most specific commercial reading first. This is the style to check first, because marinas outnumber everything else and are usually not relevant to a commercial-shipping question. |
| Charted harbour category (CATHAF) | The nautical-chart category from `seamark:harbour:category`, decoded against the S-57 CATHAF list on the OSM wiki's [Seamarks/Harbours](https://wiki.openstreetmap.org/wiki/Seamarks/Harbours) page: marina, fishing, ferry, container, cargo, tanker and so on, capped at the 8 most common with "other category" and "not stated" classes so the legend stays readable. This is the only column that says what a port handles, and most rows do not carry it; the "not stated" class is the majority. |
| Which OSM tag put it here | One amber step per tag in the seven-tag query set, assigned by the same precedence as `harbour_kind`, so a feature tagged twice is drawn as its most specific tag. A provenance read: it shows that the seamark tagging and the land-use tagging cover different parts of the world, and which regions have which. |
| Areas, points and lines | Dark amber where the harbour is mapped as an area, gold where it is a single node, dull amber for the handful mapped as an open way. It matters for the join: only the areas support a point-in-polygon "is this vessel inside the port" test, and the points need a distance threshold instead. |
| Mapped area (km², five bands) | Five dark-to-pale amber bands on the derived `area_km2`, cut at the quintiles of the mapped areas in this release. Points and lines have no area and fall to the base colour. The spread is four orders of magnitude: a pontoon marina against a whole industrial estuary, both tagged the same way. |
| Named or unnamed | Amber where the feature carries a `name` or a `seamark:name`, pale where it carries neither. A completeness read rather than a geographic one: an unnamed harbour polygon is still a usable port-area boundary, but it cannot be matched to the World Port Index or to a vessel's reported destination by name. |
| Plain overlay | Every feature in one low-opacity amber with a crisper outline, for use as a backdrop under vessel tracks or another collection. No legend, by design. |

## Source and license

Producer: [OpenStreetMap contributors](https://www.openstreetmap.org/).
Original source: [OpenStreetMap harbours, ports, anchorages and marinas (industrial=port, harbour=yes, landuse=harbour, seamark:type=harbour|harbour_basin|anchorage, leisure=marina)](https://www.openstreetmap.org/).
Original files:

- [Overpass API endpoint the seven tag extracts were fetched from](https://overpass-api.de/api/interpreter)
- [taginfo: the worldwide element count of every tag in the set](https://taginfo.openstreetmap.org/)
- [OSM wiki Seamarks/Harbours: the seamark harbour tags and the CATHAF category list](https://wiki.openstreetmap.org/wiki/Seamarks/Harbours)
- [OSM wiki Seamarks/Anchorages: the CATACH anchorage category list](https://wiki.openstreetmap.org/wiki/Seamarks/Anchorages)

Mirrored release: **Overpass osm_base timestamp of the extract; see maritime:source_release**.

License: [Open Data Commons Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). OpenStreetMap's own wording (https://www.openstreetmap.org/copyright): “OpenStreetMap® is open data, licensed under the Open Data Commons Open Database License (ODbL) by the OpenStreetMap Foundation (OSMF).” Share-alike: credit “© OpenStreetMap contributors”, and a database derived from this one must be released under the ODbL as well.

Attribution: *© OpenStreetMap contributors (ODbL)*

Cite as: *OpenStreetMap contributors. Harbour, port, anchorage and marina features, extracted from the OSM database via the Overpass API; see the collection's maritime:source_release for the database timestamp.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
