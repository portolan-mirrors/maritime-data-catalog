# maritime-data-catalog

The git-backed [Portolan](https://www.portolan-sdi.org/) catalog of global
maritime data: maritime zones, protected areas, ports and anchorages,
offshore infrastructure, submarine cables, maritime security areas, fishing
areas, shipping traffic, coastlines and bathymetry. It is built to be joined
with AIS vessel positions and satellite ship detections.

Planned home: **source.coop/portolan-mirrors/maritime-data-catalog**. Not
built or published yet; see [docs/HANDOFF.md](docs/HANDOFF.md).

| Subcatalog | What it holds | License |
|---|---|---|
| `marineregions/` | EEZ, territorial seas, contiguous zones, internal waters, high seas from [Marine Regions](https://www.marineregions.org/) | CC BY 4.0 |
| `openstreetmap/` | water polygons, harbours, platforms, cables, protected areas | ODbL |
| `public-domain/` | NGA World Port Index and piracy reports, NOAA/BOEM MarineCadastre | public domain |
| `open/` | FAO fishing areas, World Bank shipping density, EMODnet, GEBCO | per source |
| `noncommercial/` | TeleGeography submarine cables, IHO sea areas | CC BY-NC(-SA) |
| `link-only/` | WDPA and other sources that forbid redistribution: metadata and links only | n/a |
| `derived/` | one flat maritime-zones lookup for point-in-polygon joins | inherits inputs |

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
