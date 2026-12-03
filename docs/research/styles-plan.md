# Styles plan

Written 2026-12-03 by a design agent, from `AGENTS.md`,
`docs/BUILDER_BRIEF.md` ("Tiles and styles"), the dossiers' column
lists, the registry drafts, the sibling catalogs'
`tools/style_sheet.py` and real style JSON, and the live
portolan-browser source. Column names below marked **UNVERIFIED** need a
`DESCRIBE` / distinct-values query against the real download before a
builder commits to a `match` list.

## Legend mechanics (verified against the browser source)

`portolan-browser` `src/utils/portolanStyles.js` reads
`LEGEND_COLOR_PROPERTIES = { fill: 'fill-color', circle: 'circle-color' }`,
expressions `match` or `step` only. Consequences:

- Legend-bearing styles must be `fill`+`fill-color` or
  `circle`+`circle-color`, with `match` or `step`. `interpolate`,
  `case`, and anything on a `line`, `symbol` or `heatmap` layer never
  produce a legend.
- Every `match` branch must be a value verified to occur in the data
  (query first, write style second).
- High-cardinality columns (EEZ `SOVEREIGN1`, ~250 values) give a
  250-row legend — a usability failure. Reduce to a capped bucket set
  plus "other".
- Raster collections (GEBCO, World Bank density) get no legend under any
  expression. Treat their ramps as description-only, or add a coarse
  sample-point companion layer if a legend matters.

The sibling's `style_sheet.py` renders every style on a light `#e9edf0`
and a dark `#1d2329` ground — dual-basemap QA is the existing
convention. The browser ships light basemaps (Voyager, Positron) and
CartoDB Dark Matter (near-black) with no automatic switch, so one style
must read on both. House patterns to copy: `match` on category drives
`circle-color`/`fill-color`; size via nested `interpolate` on
zoom+magnitude (no legend impact); a stroke-color `match` that flips
white/dark per swatch.

Dark/light assumptions: avoid the `#8899aa`–`#b0c4de` slate-blue
midtone band and pale low-saturation blues (vanish on both grounds);
use mid-to-high saturation, mid-to-dark lightness anchors; keep
`fill-opacity`/`circle-opacity` at 0.75–0.9, not 1.0.

## Cross-catalog palette plan: one hue family per theme group

Anchors avoid the energy-monitor catalog's coal (charcoal), solar
(blue/orange), oil-gas (ochre/brown) and wind (green) families, since
infrastructure collections here sit next to that catalog in the browser.

| Group | Hue family | Anchor | Range | Why |
|---|---|---|---|---|
| `maritime-zones` | Indigo–blue-violet | `#4b3f91` | `#2e2566`→`#a79be0` | Legal/sovereignty base layer; violet reads as "boundary", not "water" |
| `protected-areas` | Forest green | `#1f7a4d` | `#0d4a2e`→`#8fd9b0` | Conventional conservation green |
| `ports` | Amber/gold | `#c98a1d` | `#7a4e0a`→`#ffd27a` | Warm "functional/built", not orange (reserved for infrastructure) |
| `infrastructure` | Rust/burnt-orange | `#b2491f` | `#6e2a0f`→`#e8a373` | Industrial; redder than ports' amber |
| `shipping-traffic` | Magenta/fuchsia | `#a62c6b` | `#5e1640`→`#e58fc0` | Kinetic (movement), distinct from alert reds |
| `maritime-security` | Crimson/red | `#c21f2e` | `#7a0f17`→`#f28b8f` | Alert reds reserved for this group: "red = risk" catalog-wide |
| `fisheries` | Teal/seafoam | `#128a7a` | `#0a4f46`→`#8fe0d1` | Distinct from zones (violet) and depth (cyan) |
| `coast-bathymetry` | Cyan sequential | `#1c6fa5` | `#09253a` (deep)→`#bfe3f5` (shallow) | Sequential ramp is the point (bathymetric convention) |
| `derived` | Neutral slate/graphite | `#4a4f57` | `#22262b`→`#c7ccd1` | Synthesis ink; except where it deliberately re-exposes a source hue (see maritime-zones-lookup) |

Within a group, each collection takes a different *position* in the
family (EEZ warmer violet, territorial sea cooler indigo) so siblings
stay distinct in a card grid, per AGENTS.md.

---

## Per-collection style sets

### `maritime-zones/marineregions-eez` (polygon) — 5 styles

Columns (schema **UNVERIFIED**, from VLIZ WFS field names): `MRGID,
GEONAME, SOVEREIGN1-3, TERRITORY1, ISO_TER1, POL_TYPE, AREA_KM2`.

| Style | Column | Expression | Palette | Reading |
|---|---|---|---|---|
| `default` by-pol-type | `POL_TYPE` | `match` (fill) | indigo, ~4-6 branches (confirm exact strings) | settled vs disputed/joint/overlapping |
| by-sovereign (grouped) | `SOVEREIGN1` → region bucket | `match` (fill), capped + other | indigo, ~8-10 | coarse "whose water" without a 250-row legend |
| by-area-size | `AREA_KM2` | `step` (fill) | indigo sequential | small coastal vs vast EEZs |
| monochrome-structure | constant | single color (fill) | one indigo, low opacity | plain overlay |
| disputed-flag | derived boolean from `POL_TYPE` | `match` (fill), 2 branches | indigo vs crimson accent | "is this contested" — a deliberate exception to red=security, documented as a derived column |

The territorial-sea / contiguous-zone / internal-waters / archipelagic
siblings share the v12 schema family: reuse this recipe, shift the
indigo anchor per collection, and drop by-area-size where the zone is
uniformly narrow (12/24 nm bands).

### `maritime-zones/marineregions-high-seas` — 3 styles (honest)

Open caveat: one global multipolygon or split by basin? **UNVERIFIED —
check feature count.** If single-feature, categorical styling is
impossible. Styles: monochrome default; by-ocean-basin (conditional on
multi-feature); by-area-size (`step`) if `AREA_KM2` exists.

### `ports/nga-world-port-index` (point) — 6 styles

Columns (Pub 150, **UNVERIFIED**): port number, name, region, UN/LOCODE,
harbor size, harbor type, shelter, channel depth, facility flags.

| Style | Column | Expression | Reading |
|---|---|---|---|
| `default` by-harbor-size | harbor size `*_desc` (Large/Medium/Small/Very Small) | `match` (circle) | port scale |
| by-harbor-type | harbor type decoded | `match` (circle) | coastal natural / breakwater / river / roadstead |
| by-shelter | shelter (Excellent…None) | `match`/`step` (circle) | anchoring safety |
| by-channel-depth | channel depth | `step` (circle), size+color | deep-draft capability |
| by-region | NGA region name | `match` (circle), capped | geographic grouping |
| monochrome-structure | constant | single color, small radius | plain overlay |

All amber family. Coded fields need `*_desc` companions per AGENTS.md.

### `maritime-security/nga-asam` (point) — 6 styles (one no-legend)

Columns (attested from hrbrmstr/asam mirror): `reference, date,
latitude, longitude, navArea, subreg, hostility, victim, description`.

| Style | Column | Expression | Reading |
|---|---|---|---|
| `default` by-hostility-type | `hostility` (**UNVERIFIED** distincts; likely boarding/robbery/hijack/fired-upon/…) | `match` (circle), capped ~6 | incident type |
| by-nav-area | `navArea` | `match` (circle) | navigation area |
| by-victim-type | `victim` (**UNVERIFIED** fill rate) | `match` (circle) | targeted vessel types |
| by-recency | derived age band (<1y/1-5y/5-15y/>15y) | `step` (circle), bright=recent | archive staleness |
| heatmap-density | count | `heatmap` layer | hotspots — **no legend**, say so in description |
| monochrome-structure | constant | single color (circle) | plain overlay |

Crimson family throughout.

### `fisheries/fao-major-fishing-areas` (polygon) — 5 styles

Columns (attested): `F_CODE, F_LEVEL, F_STATUS, OCEAN, SUBOCEAN,
F_AREA…F_SUBUNIT, NAME_EN/FR/ES`.

| Style | Column | Expression | Reading |
|---|---|---|---|
| `default` by-ocean | `OCEAN` (~6-7 values, confirm) | `match` (fill) | ocean basin |
| by-level | `F_LEVEL` (MAJOR…SUBUNIT, attested) | `match` (fill), 5 | statistical granularity (levels nest) |
| by-status | `F_STATUS` (endorsed/draft) | `match` (fill), 2 | flags the 17 draft subareas |
| by-subocean | `SUBOCEAN` | `match` (fill), capped | finer basin grouping |
| monochrome-structure | constant | single (fill) | plain overlay |

Teal family.

### `coast-bathymetry/gebco-2025-grid` (raster COG) — 5 treatments, no legends

| Style | Expression | Palette | Reading |
|---|---|---|---|
| `default` hypsometric | continuous raster-color | cyan sequential + neutral tan land | classic depth map |
| ocean-only blues | land masked | cyan sequential | depth over any basemap |
| shallow-water-risk | hard cutoff at ~20 m | cyan vs amber warning | grounding/anchoring risk |
| hillshade | slope-shaded | greyscale | seafloor terrain |
| land-elevation | positive values only | land-tone sequential | emergent topography |

State "raster: no legend renders" in every description. Optional Tier-2
follow-up: a coarse sample-point GeoParquet with `step` circles for a
legend-bearing companion.

### `shipping-traffic/worldbank-shipping-traffic-density` (raster) — 6 treatments, no legends

One style per source band/file (**UNVERIFIED** multi-band vs files):
all, commercial, fishing, passenger, oil-and-gas-support (each magenta
sequential with different stop placement), plus a binary-threshold
"any traffic" monochrome. All no-legend; say so.

### `coast-bathymetry/osm-water-polygons` — 3 styles (honest)

No attribute columns beyond geometry (confirmed in dossier). Styles:
monochrome water mask (cyan, not indigo); by-polygon-size (`step` on
derived `ST_Area`: ocean vs inland sea vs inlet); low-opacity overlay
wash. Explicitly short of 5, reason stated.

### `infrastructure/emodnet-wind-farms` — 5 styles

All **UNVERIFIED** field names (EMODnet records typically carry
name/status/country/capacity). Styles, rust family: `default` by-status
(Planned/Approved/Construction/Production/Decommissioned, `match`,
fill for polygons + circle for points); by-country (capped);
by-capacity (`step`); by-source-feed (provenance `match`, muted);
monochrome-structure.

### `infrastructure/emodnet-oil-gas-installations` — 5 styles

Rust family, all category lists need distinct-values queries:
by-installation-type (platform/FPSO/subsea, **UNVERIFIED**); by-status
(active/decommissioned); by-country (capped); by-fuel (oil/gas/both if
separable); monochrome-structure.

### `infrastructure/boem-gom-platforms` — 5 styles

Every category **UNVERIFIED** until the BSEE schema is read:
by-structure-type; by-status (active/removed/idle); by-install-era
(`step` on decade); by-water-depth (`step`); monochrome-structure.
Rust family.

**Built 2026-12-03. What the schema allowed.** The mapping geodatabase has
five attribute columns and none of them is a type, a status or a depth; see
`docs/research/traffic-infrastructure.md`. Shipped, six styles:
`structure-type` (default, `match` on `structure_type_code`, 11 branches
present out of BSEE's 14, joined from the Platform Structures table),
`status` (`match` on a status derived from `REMOVAL_DATE`: standing 1,520,
removed 5,797), `install-era` (`step` on decade, 1942-2025),
`complex-size` (`step` on structures per complex, 1-17),
`major-structure` (`match` on BSEE's `Major Structure Flag`) and
`monochrome`. **by-water-depth is impossible** from this source: BSEE
publishes water depth only through an online query, not as a per-structure
column. Every branch is checked against the data at build time and the
build fails on a type code with no colour.

### `infrastructure/boem-gom-pipelines` (line) — companion-point fix

Line geometry → no legend under any expression. Line styles (rust):
by-status, by-product, by-diameter (`step` on line-width),
monochrome — all no-legend, noted in descriptions. **Build the
companion point layer** (derived endpoints or along-line samples with
the same attributes) carrying a `match` circle style with a real
legend; this is the case the brief anticipated.

**Built 2026-12-03. The companion-point fix, as planned.** The collection
publishes a second GeoParquet and a second tileset,
`boem-gom-pipelines-endpoints` (31,184 points: both ends of every segment,
carrying the segment's attributes), and **every** style draws the lines and
the endpoint circles with the same expression, so the legend is the dots'.
Shipped, five styles: `status` (default, `match` on `status_code`, all 10
codes present in the data), `product` (`match` on a derived `prod_group`,
because BSEE's `PROD_CODE` has 43 values and 37 of them occur here),
`diameter` (`step` on a diameter parsed from BSEE's text size codes, with
line width stepped the same way), `approval` (`match` on `aprv_code`, all
four values) and `active-only` (a filtered monochrome, which is the layer
to use as an obstruction overlay). All four coded columns are decoded from
the `Enumerated_Domain` blocks of BSEE's own FGDC metadata, so none of
these category lists is a guess.

### `infrastructure/boem-wind-lease-areas` — 6 styles (added after this plan was written)

This collection was proposed in `docs/research/gap-analysis.md` section 1
item 5, after this plan, so it had no section here. **Built 2026-12-03**,
polygons, rust family at the light-to-mid end: `lease-type` (default,
`match` fill on `lease_type`: commercial rust, easement blue, research
yellow — easements are the long thin export-cable corridors, so the colour
split is also a shape split), `lessee` (`match` on `company`, capped at the
ten with the most rows out of 44, the rest grey), `state` (`match` on a
derived `state_code`, because BOEM's own `STATE` column has 16 spellings
for 15 states), `area` (`step` on a geodesic `area_km2`, used rather than
BOEM's `ACRES` because that column is null on 5 rows), `lease-era` (`step`
on year of issue) and `monochrome`. Every branch is verified against the
data, and an unmapped state label fails the build rather than falling
silently into the fallback.

### `shipping-traffic/noaa-shipping-fairways-lanes` — 3-4 styles

Geometry mix (polygon/line) **UNVERIFIED**. Magenta family:
by-feature-class (`match` fill, polygon subset); by-restriction-level
(`match` fill); monochrome; the line subset styled but flagged
no-legend, with the polygon subset's legend carrying the meaning.

### `protected-areas/protectedseas-navigator` — 5 styles

Green family, 3 of 5 contingent on the unconfirmed schema:
`default` by-protection-level (no-take/limited-take/multiple-use,
**UNVERIFIED** strings); by-fishing-regulation
(allowed/restricted/prohibited); by-designation-type; by-area-size
(`step` on derived `ST_Area`); monochrome.

### `protected-areas/noaa-mpa-inventory` — 5 styles

Green family: by-protection-level (US convention No Take/No Impact/No
Access/Multiple Use — **UNVERIFIED for the shipped vintage**);
by-managing-agency (capped); by-designation; by-area-size (`step`);
monochrome.

### Submarine cables (`noaa-submarine-cables-us`, `telegeography-*`, `emodnet-*`)

Line-only → 3 honest styles each (by-cable-type, by-status, monochrome;
rust family; all no-legend). The legend fix is
`telegeography-landing-points` (attested columns `id, name, is_tbd`):
`default` `match` on `is_tbd` (2 branches) gives a real legend and
pairs with the cable lines. `telegeography-cables` carries a literal
per-cable `color` hex from the producer — a legitimate extra style is
`["get","color"]` line-color (the producer's own cartography), flagged
no-legend.

### `ports/marinecadastre-anchorage-areas` — 3 styles (honest)

Amber family: by-anchorage-class (33 CFR 110 designations,
**UNVERIFIED** strings); by-area-size (`step`); monochrome. Small
single-country set; 3 is the honest count.

### `maritime-zones/marineregions-marpol-eca-2019` — 3 styles

Indigo family: by-area-name (~6 named regions, attested);
by-regulated-pollutant (derived NOx vs SOx/PM from the two source
layers, `match`); monochrome. Styling is secondary: the README must
carry the "superseded 2019 snapshot; excludes the Mediterranean SOx ECA
in force 2025-05-01" warning regardless.

### `derived/maritime-zones-lookup` (featured) — 5 styles

| Style | Column | Expression | Reading |
|---|---|---|---|
| `default` by-zone-kind | `zone_kind` | `match` (fill) — each branch borrows its *source* group's hue (eez→indigo, fao_area→teal, high_seas→deep indigo, …): the one collection where re-exposing source colors is right | the headline "what kind of zone" |
| by-sovereign (grouped) | `sovereign` → region bucket | `match` (fill), capped | sovereignty across all kinds |
| by-source-collection | `source_collection` | `match` (fill) | provenance/QA read |
| by-area-size | derived `ST_Area` | `step` (fill) | scale contrast |
| monochrome-structure | constant | single slate | plain join overlay |

If `zone_kind` grows past ~8 values, consider a 6th
"by-join-confidence" style when a precedence/confidence column exists
(internal_waters > territorial_sea > contiguous_zone > eez).

### Derived collections (see derived-collections.md for data design)

- `traffic-corridors`: `default` step on `density_band` (3 warm stops,
  fill → real legend); one style per `vessel_class` (6 total);
  monochrome. 8 styles natural.
- `depth-bands`: `default` hypsometric `match` on `band_code` (6-7
  branches, fill → legend); shoal-only alert style; monochrome. The
  legend-bearing bathymetry the GEBCO raster can't give.
- `port-approaches`: `default` `match` on `zone_kind` (4-5 branches,
  warm-to-cool nested rings); by-harbor-size; by-geometry-origin (QA);
  by-country (capped); monochrome. 5 styles.
- `risk-areas`: `default` `match` on `risk_kind`; `step` on
  `incidents_per_1000km2` (choropleth); current-vs-historical
  (`is_current`); approximate-flag style; monochrome. 5 styles.
- `offshore-structures`: `match` on `structure_kind` (legend);
  by-status; by-install-era (`step`); by-source-collection (QA);
  monochrome. 5 styles.
- `sensitive-areas`: `match` on `sensitivity_kind`; by-protection-level
  (MPA subset); by-coverage-region (honesty style); monochrome.

## Cross-cutting flags

1. Several Tier-1/2 sources (EMODnet wind/oil-gas, BOEM, NOAA fairways,
   ProtectedSeas, NOAA MPA, NOAA cables) have **no attested column
   list** — every `match` list above is provisional until a
   distinct-values query runs.
2. The two Tier-1 line-only collections (`boem-gom-pipelines`,
   `noaa-submarine-cables-us`) must ship companion point layers rather
   than legend-less styles alone.
3. Rasters can never carry a legend; the derived vector layers
   (`depth-bands`, `traffic-corridors`) are the legend-bearing answer.
4. `osm-water-polygons`, `marinecadastre-anchorage-areas` and
   `marpol-eca-2019` honestly support only 3 styles; documented rather
   than padded.
