#!/usr/bin/env python3
"""Every style class has to exist in the data, and every style must parse.

The browser derives a legend only from a `match` or `step` expression in the
`circle-color` or `fill-color` of a style's layers. This gate reads every
style of every collection, finds those expressions, and counts the rows each
branch would colour in the built GeoParquet:

- a `match` branch that no row holds fails (legend lists a phantom class);
- a populated value that no branch covers is reported as a note (it renders
  in the fallback colour, which is sometimes intended, e.g. "other");
- a `step` band with no rows fails.

Structural checks (version 8, every pmtiles source pointing at one of the
collection's own tilesets, a source-layer that one of them carries) run
always. A collection may publish several tilesets: a line collection tiles a
companion point layer so its styles can carry a legend, and its styles draw
both. A collection with `maritime:data_held` publishes styles but no data or
pmtiles asset, so this gate reads its tile layer names from the staged PMTiles
header instead, and both checks still run. A collection that declares
`maritime:spatial = "none"` is a non-spatial reference table with no geometry
column: nothing to tile, nothing to paint, so the floor of three styles does
not apply and the gate instead checks that it claims neither. Value checks
need the built data under staging/publish/ and skip when it is absent, as in
CI. Run locally after every rebuild:

    python3 tests/test_styles.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon  # noqa: E402

CATALOG = ROOT / "catalog"
PUBLISH = ROOT / "staging" / "publish"
CI_LIGHT = os.environ.get("CI_LIGHT") == "1"

errors: list[str] = []
notes: list[str] = []


def field_of(getter):
    if isinstance(getter, list):
        if getter[0] == "get":
            return getter[1]
        for sub in getter[1:]:
            f = field_of(sub)
            if f:
                return f
    return None


def coloured(style: dict):
    for layer in style.get("layers", []):
        key = {"circle": "circle-color", "fill": "fill-color", "line": "line-color"}.get(layer["type"])
        if not key:
            continue
        expr = layer.get("paint", {}).get(key)
        if isinstance(expr, list) and expr[0] in ("match", "step"):
            yield layer, expr


def is_geometry_filter(f) -> bool:
    """True for a filter that tests only ["geometry-type"]."""
    return isinstance(f, list) and len(f) > 1 and f[1] == ["geometry-type"]


def attr_filter(f):
    """The attribute part of a layer filter, without a geometry-type test.

    eunat.poly_layers gives its dot layer ["all", POINT_ONLY, <attribute filter>].
    The value checks need only the attribute filter."""
    if isinstance(f, list) and f and f[0] == "all":
        rest = [sub for sub in f[1:] if not is_geometry_filter(sub)]
        return rest[0] if len(rest) == 1 else None
    return None if is_geometry_filter(f) else f


def is_remote(href: str) -> bool:
    return href.startswith(("http://", "https://"))


def sql_value(v):
    if isinstance(v, str):
        return "'" + v.replace("'", "''") + "'"
    return str(v)


def main() -> int:
    try:
        import duckdb
    except ImportError:
        duckdb = None
    con = duckdb.connect() if duckdb else None

    for coll_path in sorted(CATALOG.rglob("collection.json")):
        coll = json.loads(coll_path.read_text())
        cid = coll["id"]
        held = bool(coll.get("maritime:data_held"))
        if coll.get("maritime:spatial") == "none":
            # A non-spatial reference table (derived/mmsi-mid-flag-states): plain
            # Parquet, no geometry column, so there is nothing to tile and nothing a
            # style could paint. The collection declares that with
            # maritime:spatial = "none", and the floor of three styles does not apply
            # to it. What does apply is that it must not claim tiles or styles it
            # cannot have.
            if any("style" in v.get("roles", []) for v in coll["assets"].values()):
                errors.append(f"{cid}: maritime:spatial is none but it has style assets")
            if any(str(v.get("type", "")).endswith("pmtiles") for v in coll["assets"].values()):
                errors.append(f"{cid}: maritime:spatial is none but it has a PMTiles asset")
            continue
        link_only = "license:link-only" in coll.get("keywords", [])
        if link_only:
            # link-only collection (AGENTS.md "link-only collections"): no data,
            # no tiles, no styles, ever. The license:link-only keyword is the
            # authoritative signal for this, not the absence of a "data" asset
            # key: a registry source_assets entry can be *named* "data" (a
            # pointer to the producer's download page) without being a real
            # data asset, and that name collides with this check if it drives
            # the guard instead of the keyword.
            if "data" in coll["assets"]:
                errors.append(f"{cid}: license:link-only but has a data asset")
            if any("style" in v.get("roles", []) for v in coll["assets"].values()):
                errors.append(f"{cid}: license:link-only but has style assets")
            continue
        if "data" not in coll["assets"] and not held:
            # Not link-only and not data-held, so it should have a real data
            # asset; silently skipping here would hide a broken build.
            errors.append(f"{cid}: has no data asset and is not license:link-only or data_held")
            continue
        # A collection can publish more than one tileset. A line collection
        # (pipelines, cables) gets no legend from a line layer, so AGENTS.md
        # "Tiles and styles" has it tile a companion point layer as well, and its
        # styles draw both: the lines for the geography, the circles for the
        # legend. Every PMTiles asset of the collection is therefore a legitimate
        # style source, and every layer any of them carries a legitimate
        # source-layer.
        # A collection that points at another catalog's files (infrastructure/gem-offshore-
        # wind-and-fields-link) has absolute hrefs. Its style sources are then
        # pmtiles://<absolute href>, and its value checks read the remote GeoParquet.
        tilesets = {(v["href"] if is_remote(v["href"]) else Path(v["href"]).name): v.get("pmtiles:layers", [])
                    for v in coll["assets"].values()
                    if str(v.get("type", "")).endswith("pmtiles")}
        parquets = {v["href"] for v in coll["assets"].values()
                    if str(v.get("type", "")).endswith("parquet") and is_remote(v["href"])}
        if held:
            # A data-held collection (maritime:data_held, see tools/mrcommon.py
            # HELD_ASSETS) ships styles but no data or pmtiles asset, because the
            # producer has not yet agreed to redistribution. The files exist under
            # staging/publish/, so both the structural and the value checks still
            # run: read the tile layer names from the staged PMTiles header.
            # Under CI_LIGHT=1 there is no staging/ (a GitHub checkout holds no
            # built data), so skip the read and the source-layer check.
            stage = PUBLISH / cid
            data = stage / f"{cid.split('/')[-1]}.parquet"
            if not CI_LIGHT:
                for pm in sorted(stage.glob("*.pmtiles")):
                    tilesets[pm.name] = sorted(marcommon.pmtiles_layers(pm))
                if not tilesets:
                    errors.append(f"{cid}: data_held, but no PMTiles under {stage}")
        else:
            data_href = coll["assets"]["data"]["href"]
            data = PUBLISH / cid / Path(data_href).name if not is_remote(data_href) else None
        # A held collection under CI_LIGHT has no staged PMTiles to compare with.
        skip_tiles = held and CI_LIGHT
        layers = sorted({ly for lys in tilesets.values() for ly in lys})
        pm_names = sorted(tilesets)
        style_assets = {k: v for k, v in coll["assets"].items() if "style" in v.get("roles", [])}
        if len(style_assets) < 3:
            errors.append(f"{cid}: only {len(style_assets)} style(s); the catalog floor is 3")
        defaults = [k for k, v in style_assets.items() if "default" in v["roles"]]
        if len(defaults) != 1:
            errors.append(f"{cid}: {len(defaults)} default styles, need exactly 1")

        for key, asset in style_assets.items():
            path = coll_path.parent / asset["href"]
            name = f"{cid}/{asset['href']}"
            style = json.loads(path.read_text())
            if style.get("version") != 8:
                errors.append(f"{name}: version is not 8")
            for sname, src in style.get("sources", {}).items():
                allowed = [f"pmtiles://{n}" if is_remote(n) else f"pmtiles://../{n}" for n in pm_names]
                if (not skip_tiles and src.get("type") == "vector"
                        and src.get("url") not in allowed):
                    errors.append(f"{name}: source {sname} url {src.get('url')} is not one of "
                                  + ", ".join(allowed))
            for layer in style.get("layers", []):
                sl = layer.get("source-layer")
                if sl and not skip_tiles and sl not in layers:
                    errors.append(f"{name}: source-layer {sl} is not in pmtiles:layers {layers}")
            # MapLibre draws a circle layer at every vertex of a polygon or line
            # feature. A circle layer that reads the same source-layer as a fill or
            # line layer must therefore keep to point features with a
            # ["geometry-type"] filter (eunat.POINT_ONLY), or it rings every
            # polygon with dots.
            shaped = {(ly.get("source"), ly.get("source-layer")) for ly in style.get("layers", [])
                      if ly.get("type") in ("fill", "line")}
            for ly in style.get("layers", []):
                if ly.get("type") != "circle" or (ly.get("source"), ly.get("source-layer")) not in shaped:
                    continue
                f = ly.get("filter")
                subs = f[1:] if isinstance(f, list) and f and f[0] == "all" else [f]
                if not any(is_geometry_filter(sub) for sub in subs):
                    errors.append(f"{name} [{ly['id']}]: circle layer on a polygon/line source "
                                  "has no geometry-type filter, so it draws every vertex")

            if con is None or (data is not None and not data.exists()):
                continue
            if data is None and CI_LIGHT:
                continue  # remote files: CI_LIGHT stays offline
            if data is None:
                con.execute("INSTALL httpfs; LOAD httpfs")
            for layer, expr in coloured(style):
                if data is None:
                    # <dir of the source's PMTiles>/<source-layer>.parquet, which must be
                    # one of the collection's own data assets.
                    base = style["sources"][layer["source"]]["url"].removeprefix("pmtiles://").rsplit("/", 1)[0]
                    src = f"{base}/{layer['source-layer']}.parquet"
                    if src not in parquets:
                        errors.append(f"{name} [{layer['id']}]: no data asset {src} for source-layer "
                                      f"{layer['source-layer']}")
                        continue
                else:
                    src = data.as_posix()
                field = field_of(expr[1])
                if field is None:
                    continue
                flt = ""
                lf = attr_filter(layer.get("filter"))
                if lf and lf[0] == "match" and field_of(lf[1]):
                    ff = field_of(lf[1])
                    vals = lf[2] if isinstance(lf[2], list) else [lf[2]]
                    flt = f' AND "{ff}" IN ({", ".join(sql_value(v) for v in vals)})'
                if expr[0] == "match":
                    pairs = expr[2:-1]
                    branches = []
                    for i in range(0, len(pairs), 2):
                        branches += pairs[i] if isinstance(pairs[i], list) else [pairs[i]]
                    rows = con.execute(
                        f'SELECT "{field}", count(*) FROM read_parquet(?) WHERE TRUE{flt} GROUP BY 1', [src]
                    ).fetchall()
                    present = {r[0]: r[1] for r in rows}
                    missing = [b for b in branches if b not in present]
                    if missing:
                        errors.append(f"{name} [{layer['id']}]: match on {field} lists {missing}, which no row holds")
                    unmatched = {v: n for v, n in present.items() if v not in branches}
                    if unmatched:
                        notes.append(f"{name} [{layer['id']}]: {sum(unmatched.values())} row(s) fall back "
                                     f"({len(unmatched)} value(s), e.g. {list(unmatched)[:4]})")
                    print(f"OK   {name} [{layer['id']}]: match {field}, {len(branches)} branch(es)")
                else:
                    edges = [None, *expr[3::2], None]
                    counts = []
                    for lo, hi in zip(edges, edges[1:]):
                        where = ["TRUE"]
                        if lo is not None:
                            where.append(f'"{field}" >= {lo}')
                        if hi is not None:
                            where.append(f'"{field}" < {hi}')
                        counts.append(con.execute(
                            f"SELECT count(*) FROM read_parquet(?) WHERE {' AND '.join(where)}{flt}", [src]
                        ).fetchone()[0])
                    if any(n == 0 for n in counts[1:]):
                        errors.append(f"{name} [{layer['id']}]: step on {field} has an empty band: {counts}")
                    print(f"OK   {name} [{layer['id']}]: step {field}, bands {counts}")

    for n in notes:
        print(f"note   {n}")
    if errors:
        print("\n".join(f"error  {e}" for e in errors))
        return 1
    print("OK: every style parses and every legend class is populated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
