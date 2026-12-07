#!/usr/bin/env python3
"""Write the root catalog, the subcatalogs (one per theme group), and their docs.

Subcatalogs are split by theme (tools/sources.json `groups`), because a reader
navigates by theme: "I need ports". Licenses differ collection by collection and
are made prominent instead of structural: every collection carries a
`license_class` in the registry, every generated README carries a **Licenses**
section built from it, and every collection carries a `license:<class>` keyword
(written by `marcommon.write_collection`). Each collection lives at
`catalog/<group>/<id>/`.

Run after any collection build:

    python3 tools/make_catalog.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marcommon import (  # noqa: E402
    CATALOG, LICENSE_CLASSES, PORTOLAN_SCHEMA, PUBLIC_BASE, REPO, ROOT_TITLE, browser_url,
    coll_path, icon_link, nav_markdown, navigation_links, registry,
)

TITLE = ROOT_TITLE
DESCRIPTION = (
    "Global maritime reference data for joining against vessel positions, mirrored from the "
    "producers that publish it and converted to cloud-native formats: GeoParquet, PMTiles and "
    "Cloud-Optimized GeoTIFF, each collection with map styles and a documented join recipe. "
    "The themes: maritime zones (EEZ, territorial seas, the high seas), marine protected areas, "
    "ports and anchorages, offshore platforms and submarine cables, shipping traffic, piracy "
    "incidents and risk areas, fishing areas, and coastlines, bathymetry and distance rasters. "
    "Every polygon collection carries a stable documented key and a human-readable name; "
    "geometry is valid, in CRS84, and split at the antimeridian; large polygon sets also ship a "
    "subdivided companion file that keeps point-in-polygon joins over millions of positions "
    "fast. Collections are grouped by theme. Licenses differ by source: each collection opens "
    "with its license terms, and the Licenses section below tabulates all of them. The "
    "[agent guide](AGENTS.md) documents the query patterns."
)

# The root catalog and the root README both open with this, so a reader who wants one
# answer does not have to judge every collection first. The collections and the reasons
# come from the registry's `featured` list.
START_HEADING = "Which collection do I want?"
LICENSE_HEADING = "Licenses"

# The spine of the catalog: the compilation of national maritime claims every zone
# collection comes from.
ROOT_VIA = "https://www.marineregions.org/downloads.php"


def licenses_section(reg: dict, colls: dict, members: list[dict] | None = None) -> str:
    """The **Licenses** section: what the four classes mean, then a table of collections.

    `members` limits the table to one group's collections (the group README); None
    lists every built collection (the root README). The classes and their meanings
    come from `marcommon.LICENSE_CLASSES`, so they are stated in one place only.
    """
    entries = members if members is not None else [
        t for g in reg["groups"] for t in reg["collections"] if t["group"] == g["slug"]]
    entries = [t for t in entries if t["id"] in colls]
    classes = "\n".join(f"| `license:{cls}` | {meaning} |" for cls, meaning in LICENSE_CLASSES.items())
    rows = "\n".join(
        f"| [{colls[t['id']]['title']}]({coll_path(t['id'])}/README.md) | {t['group']} | "
        f"[{t['license_title']}]({t['license_url']}) | `{t['license_class']}` |"
        for t in entries)
    return f"""## {LICENSE_HEADING}

There is no single license. A collection's own terms govern its use, and combining
collections combines their obligations. Every collection states its license in `license`,
in its README, in a `rel: license` link, and as one of these four keywords:

| Keyword | What it means |
|---|---|
{classes}

A `link-only` collection carries no data at all: it holds the metadata, a link to the
producer's own download page, and a link to the open alternative in this catalog.

| Collection | Group | License | Class |
|---|---|---|---|
{rows}
"""


def main() -> int:
    reg = registry()
    groups = reg["groups"]
    built = [t for t in reg["collections"]
             if (CATALOG / coll_path(t["id"]) / "collection.json").exists()]
    if not built:
        print("no collections built yet: nothing to write. Run a builder under "
              "tools/collections/ first.")
        return 0
    colls = {t["id"]: json.loads((CATALOG / coll_path(t["id"]) / "collection.json").read_text())
             for t in built}
    by_group = {g["slug"]: [t for t in built if t["group"] == g["slug"]] for g in groups}
    live = [g for g in groups if by_group[g["slug"]]]
    updated = max((c["updated"] for c in colls.values()), default=None) or \
        dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    total_rows = sum(c.get("table:row_count") or 0 for c in colls.values())

    # A link-only collection has no data asset and no row count: its terms forbid
    # mirroring the data (AGENTS.md "Licenses: prominent, not structural").
    def data_name(cid):
        asset = colls[cid]["assets"].get("data")
        return Path(asset["href"]).name if asset else None

    def data_url(cid):
        name = data_name(cid)
        if not name:
            return "none (link-only)"
        href = colls[cid]["assets"]["data"]["href"]
        if href.startswith(("http://", "https://")):
            return f"`{href}`"  # served by another catalog: print it as it is
        return f"`{PUBLIC_BASE}/{coll_path(cid)}/{name}`"

    def rows_of(cid):
        n = colls[cid].get("table:row_count")
        return f"{n:,}" if n is not None else "—"

    def lic(cid):
        t = next(x for x in reg["collections"] if x["id"] == cid)
        return f"[{t['license_title']}]({t['license_url']})"

    def coll_row(t, *, root: bool = False):
        """One row of a Collections table. `root`: doc links are relative to the catalog
        root (`<group>/<id>/`), not to the group directory (`<id>/`)."""
        cid = t["id"]
        docs = coll_path(cid) if root else cid
        return (f"| [{colls[cid]['title']}]({browser_url(coll_path(cid) + '/collection.json')}) | "
                f"[{t['source_name']}]({t['source_page']}) | {lic(cid)} | "
                f"`{t['license_class']}` | {rows_of(cid)} | "
                f"[README]({docs}/README.md) · [agent guide]({docs}/AGENTS.md) |")

    COLL_HEAD = ("| Collection | Source | License | Class | Rows | Docs |\n"
                 "|---|---|---|---|---:|---|")

    # ---------------- subcatalogs ------------------------------------------
    for g in live:
        slug, members = g["slug"], by_group[g["slug"]]
        rel = f"{slug}/catalog.json"
        links = [
            {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": TITLE},
            {"rel": "self", "href": f"{PUBLIC_BASE}/{rel}", "type": "application/json", "title": g["title"]},
            icon_link("../", slug, f"{g['title']} icon"),
            {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": f"{g['title']} README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": f"{g['title']} agent guide"},
            {"rel": "via", "href": g["source_page"], "type": "text/html", "title": f"{g['title']} (source)"},
            *navigation_links(rel, g["title"]),
        ]
        for t in members:
            links.append({"rel": "child", "href": f"./{t['id']}/collection.json",
                          "type": "application/json", "title": colls[t["id"]]["title"]})
        sub = {"type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [PORTOLAN_SCHEMA],
               "id": slug, "title": g["title"], "description": g["description"],
               "updated": updated, "links": links}
        d = CATALOG / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "catalog.json").write_text(json.dumps(sub, indent=2, ensure_ascii=False) + "\n")

        rows = "\n".join(coll_row(t) for t in members)
        others = "\n".join(
            f"- [{o['title']}](../{o['slug']}/README.md), {len(by_group[o['slug']])} "
            f"collection{'s' if len(by_group[o['slug']]) != 1 else ''}"
            for o in live if o["slug"] != slug)
        # The group README sits in the group directory, so its links drop the group segment.
        group_licenses = licenses_section(reg, colls, members)
        for t in members:
            group_licenses = group_licenses.replace(f"({coll_path(t['id'])}/README.md)",
                                                    f"({t['id']}/README.md)")
        (d / "README.md").write_text(f"""# {g['title']}

{nav_markdown(rel)}

{g['description']}

## Collections

{COLL_HEAD}
{rows}

Each collection you can query in place over HTTP has a GeoParquet or COG file, a
PMTiles file for maps, and several map styles. Open one in the
[data browser]({browser_url(rel)}) to see the styles and download the files. A
`link-only` collection has no files: see the Licenses section below.

{group_licenses}
## The other groups

{others}

See the [catalog README](../README.md) for every collection and every license.
""")
        agent_rows = "\n".join(
            f"| `{coll_path(t['id'])}` | {colls[t['id']]['title']} | {colls[t['id']]['license']} | "
            f"`{t['license_class']}` | {rows_of(t['id'])} | {data_url(t['id'])} |"
            for t in members)
        (d / "AGENTS.md").write_text(f"""# AGENTS.md — {g['title']}

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `{PUBLIC_BASE}/{rel}`

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
{agent_rows}

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `{coll_path(members[0]['id'])}`, not `{members[0]['id']}`.
""")

    # ---------------- root ---------------------------------------------------
    links = [
        {"rel": "self", "href": f"{PUBLIC_BASE}/catalog.json", "type": "application/json", "title": TITLE},
        {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": TITLE},
        icon_link("./", "catalog", f"{TITLE} catalog icon"),
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Catalog README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Catalog agent guide"},
        {"rel": "via", "href": ROOT_VIA, "type": "text/html",
         "title": "VLIZ Marine Regions (the maritime-zones source)"},
        *navigation_links("catalog.json", TITLE),
    ]
    # A featured entry renders only when its collection is built AND its data is
    # published: pointing a new reader at a data_held collection (metadata and
    # styles, no files) is worse than not pointing at all.
    held = {t["id"] for t in reg["collections"] if t.get("data_held")}
    featured = [f for f in reg.get("featured", []) if f["id"] in colls and f["id"] not in held]
    # The featured collections get a `related` link each, not a `child` link. A `child` link is
    # structural: the Portolan spec requires its target to sit directly under the object that
    # holds the link (rashid PTL-LNK-006), and these collections live in their group
    # subcatalogs. The root description and the root README name them instead.
    for f in featured:
        links.append({"rel": "related", "href": f"./{coll_path(f['id'])}/collection.json",
                      "type": "application/json",
                      "title": f"Start here: {colls[f['id']]['title']}"})
    for g in live:
        links.append({"rel": "child", "href": f"./{g['slug']}/catalog.json",
                      "type": "application/json", "title": g["title"]})
    # The description carries the license classes too: a reader seeing this collection
    # list in a browser must see the license spread without opening a README.
    class_counts = {cls: sum(1 for t in built if t["license_class"] == cls)
                    for cls in LICENSE_CLASSES}
    license_para = (
        f"### {LICENSE_HEADING}\n\n"
        "Licenses differ by collection, so each one carries a `license:<class>` keyword: "
        + ", ".join(f"`license:{cls}` ({n})" for cls, n in class_counts.items() if n)
        + ". `open` is public domain, CC0 or CC BY; `share-alike` is ODbL or CC BY-SA, where a "
          "derived database must carry the same terms; `noncommercial` bars commercial use; and "
          "`link-only` means the producer forbids redistribution, so the collection holds "
          "metadata and links and no data. The [catalog README](README.md) tables every "
          "collection with its license.")
    start_para = ("\n\n".join(
        f"- **[{colls[f['id']]['title']}]({browser_url(coll_path(f['id']) + '/collection.json')})** "
        f"(`{coll_path(f['id'])}`): {f['when']}" for f in featured))
    description = DESCRIPTION
    if featured:
        description += (
            f"\n\n### {START_HEADING}\n\n"
            "The collections most analyses start with. The groups below hold the full "
            "list, including the sources these are built from.\n\n"
            f"{start_para}")
    description += f"\n\n{license_para}"
    cat = {"type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [PORTOLAN_SCHEMA],
           "id": "maritime-data-catalog", "title": TITLE, "description": description,
           "updated": updated, "links": links}
    (CATALOG / "catalog.json").write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n")

    sections = "\n\n".join(
        f"### [{g['title']}]({g['slug']}/README.md)\n\n{COLL_HEAD}\n"
        + "\n".join(coll_row(t, root=True) for t in by_group[g["slug"]])
        for g in live)
    start_rows = ("| Collection | License | Class | Rows | Use it for |\n|---|---|---|---:|---|\n"
                  + "\n".join(
        f"| [{colls[f['id']]['title']}]({browser_url(coll_path(f['id']) + '/collection.json')})"
        f"<br>`{coll_path(f['id'])}` | {lic(f['id'])} | "
        f"`{next(x for x in reg['collections'] if x['id'] == f['id'])['license_class']}` | "
        f"{rows_of(f['id'])} | {f['when'][0].upper() + f['when'][1:]} |"
        for f in featured)) if featured else ""
    assessed = reg.get("assessed_sources", [])
    assessed_rows = "\n".join(
        f"| [{a['name']}]({a['url']}) | {a['verdict']} | {a['reason']} |" for a in assessed)
    assessed_block = f"""## Sources assessed

Every open source considered for this catalog, and what was decided. The research
behind each verdict, with citations, is in
[docs/research]({REPO}/tree/main/docs/research) in the source repository.

| Source | Verdict | Reason |
|---|---|---|
{assessed_rows}
""" if assessed_rows else ""
    readme = f"""# {TITLE}

{nav_markdown('catalog.json')}

{DESCRIPTION}

{len(colls)} collections, {total_rows:,} rows, in {len(live)} groups.

## {START_HEADING}

{start_rows}

Every other collection answers a narrower question: one producer's version of a zone,
one region's infrastructure, one reporting grid. The tables below list them all.

## Collections

{sections}

{licenses_section(reg, colls)}
{assessed_block}
## Attribution

Each collection names its producer in `providers` and states how it asks to be cited.
No producer endorses this catalog.

Catalog metadata, styles and tooling: Apache-2.0, maintained in
[{REPO.removeprefix('https://')}]({REPO}). Report a problem with the mirror in the
[issue tracker]({REPO}/issues); report a problem with a record to its producer, as
each collection's README explains.
"""
    (CATALOG / "README.md").write_text(readme)

    coll_rows = "\n".join(
        f"| `{coll_path(t['id'])}` | {colls[t['id']]['title']} | {colls[t['id']]['license']} | "
        f"`{t['license_class']}` | {rows_of(t['id'])} | {data_url(t['id'])} |"
        for g in live for t in by_group[g["slug"]])
    queryable = [t for t in built if data_name(t["id"])]
    # Pin the example to a collection with global coverage and small
    # features, so the bbox below always returns rows. queryable[0]
    # changes as builds land; a regional first collection once paired a
    # Dutch bbox with US-only cables and the recipe returned no rows.
    example = next((t for t in queryable
                    if coll_path(t["id"]) == "infrastructure/offshore-structures"),
                   queryable[0] if queryable else None)
    first = coll_path(example["id"]) if example else None
    query_block = f"""
GeoParquet 2.0, CRS84 (longitude, latitude), native `geometry` plus a `bbox`
covering struct for 1.x readers, Hilbert-sorted, zstd. DuckDB reads it in
place over HTTP range requests:

```sql
SELECT *
FROM read_parquet('{PUBLIC_BASE}/{first}/{data_name(example['id'])}')
WHERE bbox.xmin > 4 AND bbox.xmax < 6 AND bbox.ymin > 51.5 AND bbox.ymax < 53
LIMIT 10;
```

The PMTiles files are for maps and carry a subset of columns; query the GeoParquet.
Raster collections are Cloud-Optimized GeoTIFFs: read them with GDAL or
`ST_Read` and the spatial extension, not with `read_parquet`.
""" if first else "\nNo queryable collection is built yet.\n"
    agents = f"""# AGENTS.md — {TITLE}

Guidance for AI agents and automated clients. Each collection's own `AGENTS.md`
has the column-level detail, join keys and tested queries; read it before querying
that collection.

Root: `{PUBLIC_BASE}/catalog.json`

## Shape

One subcatalog per theme ({', '.join(f'`{g["slug"]}`' for g in live)}), and every
collection under its theme. A collection id is its path from the root, for example
`{first or coll_path(built[0]['id'])}`.

| id | Collection | License | Class | Rows | Data file |
|---|---|---|---|---:|---|
{coll_rows}

## How to read it
{query_block}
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
"""
    (CATALOG / "AGENTS.md").write_text(agents)
    print(f"wrote catalog.json with {len(live)} subcatalog(s) and {len(colls)} collection(s), "
          f"{total_rows:,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
