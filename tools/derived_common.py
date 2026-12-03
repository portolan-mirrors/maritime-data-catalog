"""Helpers shared by the builders of the `derived` group.

A derived collection is built from other collections in this catalog rather than
from a producer's download, so it has three problems the source builders do not:

- **The license lattice.** `AGENTS.md` ("Licenses: prominent, not structural")
  makes a derived collection carry the most restrictive class of its inputs, and
  `docs/research/derived-collections.md` ("Design rules") says to enforce that in
  code rather than prose. `derived_license_class` computes it from the registry
  and raises on a `link-only` input, which has no data to read at all. Every
  `build_<derived>.py` calls it and checks the answer against its own registry
  entry, so a `license_class` can never be typed wrong.
- **Pinned inputs.** A derived collection is reproducible only when its inputs
  are pinned, so `input_versions` records each input's `release` string from the
  registry and `derived_at` records when the build ran. `input_provenance`
  returns both, ready to go into `collection.json` and into the docs.
- **No producer page of its own.** The "source" is this catalog, so the README
  has to carry the inputs-and-licenses story itself; `inputs_table` writes it.

`circle_layers`, `verify_match_branches` and `finish` are the same helpers
`tools/collections/boem.py` gives the three BOEM builders, repeated here so the
`derived` group does not import a source group's module. Thumbnails are left to
`portolan:portolan-thumbnails`, as in that module.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402

# The derived group's hue family, from docs/research/styles-plan.md: neutral
# slate / graphite, anchor #4a4f57, range #22262b -> #c7ccd1. "Synthesis ink":
# a derived layer should not borrow a source group's hue, so a reader can tell
# at a glance that it is computed here. The one documented exception is
# derived/maritime-zones-lookup, which re-exposes its sources' hues on purpose.
SLATE = {
    "darkest": "#22262b",
    "darker": "#2b3a4a",
    "anchor": "#4a4f57",
    "mid": "#5a6472",
    "light": "#7d8690",
    "lightest": "#c7ccd1",
    "teal": "#3f6b73",
    "warm": "#6b4f52",
    "warm_light": "#8c7f78",
    "unknown": "#a8aeb5",
}

# The license lattice, most permissive first. docs/research/derived-collections.md
# "Design rules": open < share-alike < noncommercial < link-only, and the most
# restrictive input wins.
RANK = {"open": 0, "share-alike": 1, "noncommercial": 2, "link-only": 3}


def derived_license_class(input_ids: list[str], registry: dict) -> str:
    """The license class a collection derived from `input_ids` must carry.

    `registry` is a `marcommon.registry()` dict. Raises on a `link-only` input:
    its producer's terms forbid redistribution, so there is no mirrored data to
    read and no derived product to publish. Raises on an unknown id or an
    unknown class rather than guessing, because guessing here would mislabel the
    license of published data.
    """
    classes = {t["id"]: t.get("license_class") for t in registry["collections"]}
    if not input_ids:
        raise ValueError("a derived collection must declare at least one input")
    worst = "open"
    for cid in input_ids:
        if cid not in classes:
            raise KeyError(f"input {cid!r} is not in the registry")
        cls = classes[cid]
        if cls not in RANK:
            raise ValueError(f"input {cid}: license_class is {cls!r}, "
                             f"not one of {', '.join(RANK)}")
        if cls == "link-only":
            raise ValueError(
                f"input {cid} is link-only: its terms forbid redistribution, so there is "
                "no mirrored data to derive from. Drop it, or replace it with the open "
                "alternative this catalog carries.")
        if RANK[cls] > RANK[worst]:
            worst = cls
    return worst


def check_license_class(collection_id: str, input_ids: list[str]) -> str:
    """Compute the class from the inputs and check the registry entry matches."""
    reg = mc.registry()
    computed = derived_license_class(input_ids, reg)
    declared = mc.entry(collection_id).get("license_class")
    if computed != declared:
        raise SystemExit(
            f"{collection_id}: registry says license_class {declared!r} but its inputs "
            f"{input_ids} compute to {computed!r}. Fix the registry entry, or the inputs.")
    return computed


def input_provenance(input_ids: list[str]) -> dict:
    """`{"inputs": [...], "input_versions": {...}, "derived_at": "..."}`.

    `inputs` are STAC collection paths (`group/id`), so a reader can resolve each
    one in this catalog; `input_versions` is each input's `release` string from
    the registry, which is the only version its producer publishes.
    """
    return {
        "inputs": [mc.coll_path(cid) for cid in input_ids],
        "input_versions": {mc.coll_path(cid): mc.entry(cid).get("release", "")
                           for cid in input_ids},
        "derived_at": mc.now_iso(),
    }


def input_link(cid: str, file: str = "README.md") -> str:
    """A markdown link from a `derived` collection's docs to an input's docs.

    Relative, like the links the source collections use between themselves, so it
    resolves in the repository, on the hosting page and in the data browser alike.
    """
    return f"[`{mc.coll_path(cid)}`](../../{mc.coll_path(cid)}/{file})"


def inputs_table(input_ids: list[str], rows: dict[str, int] | None = None) -> str:
    """The README's inputs-and-licenses table: one row per input collection."""
    head = ["Input collection", "Producer", "License", "Class"]
    if rows is not None:
        head.insert(1, "Rows used")
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join("---" for _ in head) + "|"]
    for cid in input_ids:
        t = mc.entry(cid)
        producers = ", ".join(p["name"] for p in t["providers"] if "producer" in p["roles"])
        cells = [input_link(cid), producers,
                 f"[{t['license_title']}]({t['license_url']})",
                 f"`{t['license_class']}`"]
        if rows is not None:
            cells.insert(1, f"{rows.get(cid, 0):,}")
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def circle_layers(cid: str, colour, *, layer_id: str, source: str | None = None,
                  flt=None, radius=None, opacity: float = 0.85) -> list[dict]:
    """One circle layer. The browser reads its legend from a `match` or `step`
    `circle-color`, so this is the legend-bearing layer type for a point
    collection."""
    layer = {
        "id": layer_id,
        "type": "circle",
        "source": source or cid,
        "source-layer": source or cid,
        "paint": {
            "circle-color": colour,
            "circle-radius": radius or ["interpolate", ["linear"], ["zoom"],
                                        0, 1.2, 4, 1.8, 7, 2.6, 10, 4.0, 14, 6.5],
            "circle-opacity": opacity,
        },
    }
    if flt:
        layer["filter"] = flt
    return [layer]


def zoom_features(cid: str, pmtiles: Path, zoom: int, key: str = "*") -> int:
    """How many features one zoom level of a PMTiles archive holds.

    Decodes the level back to GeoParquet with `tylertoo decode` and counts. The
    low zooms must show the shape of the data, so a point builder reports the z0
    count in its docs instead of trusting the tiling flags. Pass `key` to count
    distinct ids at the finest zoom, where one feature can repeat across tiles.
    The same helper as `tools/emodnet_ha.zoom_features`, repeated so the derived
    group does not import a source group's module.
    """
    import duckdb

    out = mc.tmp_dir(cid) / f"{pmtiles.stem}-z{zoom}.parquet"
    mc.run([mc.BIN / "tylertoo", "decode", "--zoom", str(zoom), pmtiles, out, "-f", "-q"])
    expr = "count(*)" if key == "*" else f"count(DISTINCT {key})"
    n = duckdb.connect().execute(f"SELECT {expr} FROM '{out.as_posix()}'").fetchone()[0]
    out.unlink()
    return int(n)


def verify_match_branches(parquet: Path, column: str, values: list[str]) -> list[str]:
    """Raise unless every value occurs in `column`. Returns the values, so a style
    can be written as `verify_match_branches(...)` and fail the build instead of
    shipping a legend entry that paints nothing."""
    import duckdb

    present = {r[0] for r in duckdb.connect().execute(
        f"SELECT DISTINCT {column} FROM '{parquet.as_posix()}'").fetchall()}
    missing = [v for v in values if v not in present]
    if missing:
        raise SystemExit(f"{parquet.name}: {column} has no rows for {missing}")
    return values


def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, extra_assets: dict | None = None,
           extra_links: list[dict] | None = None, extra_fields: dict | None = None) -> None:
    """Write collection.json, README.md and AGENTS.md. No thumbnail: the derived
    collections are built with thumbnails deferred to `portolan:portolan-thumbnails`,
    and `write_collection` picks one up on a later run if one is rendered."""
    mc.write_collection(
        collection_id=cid, title=title, description=description, keywords=keywords,
        bbox=bbox, temporal=temporal, row_count=row_count, columns=columns,
        data_path=parquet, data_title=data_title, pmtiles_path=pmtiles,
        pmtiles_title=pmtiles_title, styles=styles_meta, extra_assets=extra_assets,
        extra_links=extra_links, extra_fields=extra_fields)
    mc.write_readme(cid, readme)
    (mc.catalog_dir(cid) / "AGENTS.md").write_text(agents)
    mc.log(cid, f"done: {mc.browser_url(mc.coll_path(cid) + '/collection.json')}")


def today() -> str:
    return dt.date.today().isoformat()
