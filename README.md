# maritime-data-catalog

The git-backed [Portolan](https://www.portolan-sdi.org/) catalog of global
maritime data: maritime zones, protected areas, ports and anchorages,
offshore infrastructure, submarine cables, maritime security areas, fishing
areas, shipping traffic, coastlines and bathymetry. It is built to be joined
with AIS vessel positions and satellite ship detections.

Planned home: **source.coop/portolan-mirrors/maritime-data-catalog**. Not
built or published yet; see [docs/HANDOFF.md](docs/HANDOFF.md).

| Subcatalog | What it holds |
|---|---|
| `maritime-zones/` | EEZ, territorial seas, contiguous zones, internal waters, high seas, sea areas |
| `protected-areas/` | marine protected areas |
| `ports/` | ports, harbours, anchorages |
| `infrastructure/` | offshore platforms, wind farms, oil and gas, submarine cables |
| `shipping-traffic/` | traffic density, fairways and separation schemes, chokepoints |
| `maritime-security/` | piracy incidents, high-risk areas |
| `fisheries/` | FAO fishing areas, RFMO and ICES areas |
| `coast-bathymetry/` | water and land polygons, distance to shore, bathymetry |
| `derived/` | one flat maritime-zones lookup for point-in-polygon joins |

## Licenses differ by collection

The sources range from public domain to non-commercial. Some sources forbid
redistribution: their collections hold metadata and links only, no data.
Each collection is marked `open`, `share-alike` (ODbL), `noncommercial` or
`link-only`, and its README opens with the producer's license. Check it
before you use the data. After the first build, the catalog root lists every
collection with its license.

## Layout

| Path | What it is | Published? | In git? |
|---|---|---|---|
| `docs/research/` | one cited dossier per theme | never | yes |
| `tools/sources.d/` | draft registry, one entry per proposed collection | never | yes |
| `catalog/` | STAC JSON, READMEs, agent guides, styles (after the first build) | yes, 1:1 | yes |
| `staging/publish/` | built GeoParquet, PMTiles, COGs | yes, by `upload_data.py` | no |
| `sources/` | downloads from each producer | **never** | no |

## Building

Open the repository in Claude Code and ask it to start the build. It reads
[AGENTS.md](AGENTS.md), [docs/HANDOFF.md](docs/HANDOFF.md) and
[docs/BUILDER_BRIEF.md](docs/BUILDER_BRIEF.md), which say what to build in
which order.
