"""Helpers shared by the three BOEM/BSEE builders in the `infrastructure` group.

`infrastructure/boem-gom-platforms`, `infrastructure/boem-gom-pipelines` and
`infrastructure/boem-wind-lease-areas` come from the same two publishers (BSEE's
Data Center for the Gulf of Mexico files, BOEM's Office of Renewable Energy
Programs for the wind leases) and share three problems the rest of the catalog
does not have:

- **FGDC code lists.** BSEE publishes its Gulf of Mexico mapping files with
  `mp`-generated FGDC metadata whose `Enumerated_Domain` blocks are the only
  published decode for `STATUS_CODE`, `PROD_CODE`, `PPL_SIZE_CODE` and
  `APRV_CODE`. `fgdc_attributes` parses those pages, so every `*_desc` column in
  this group is decoded from the producer's own words rather than guessed.
- **Fixed-width ASCII companions.** BSEE's richer attribute tables (Platform
  Structures) are fixed-width dumps documented only as a start-position table on
  a Data Center page. `fixed_width` reads one with that layout.
- **No thumbnails.** These three were built with thumbnails skipped, so they use
  `finish` here (write the collection, the README and the agent guide) rather
  than `eunat.finish`, which renders one.

Everything else comes from `marcommon`.
"""
from __future__ import annotations

import datetime as dt
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import marcommon as mc  # noqa: E402

# The infrastructure group's hue family, from docs/research/styles-plan.md:
# rust / burnt-orange, anchor #b2491f, range #6e2a0f -> #e8a373. Each collection
# takes a distinct position in that family so two of them never read as one
# dataset in a card grid.
RUST = {
    "darkest": "#5a2208",
    "darker": "#7a3312",
    "dark": "#9a3f17",
    "anchor": "#b2491f",
    "mid": "#c76332",
    "light": "#d88a5a",
    "lighter": "#e8a373",
    "lightest": "#f3c7a8",
    "unknown": "#9a9a9a",
}


# ---------------------------------------------------------------------------
# FGDC metadata (BSEE publishes one `mp`-generated HTML page per mapping file)
# ---------------------------------------------------------------------------
def fgdc_attributes(path: Path) -> dict[str, dict]:
    """Parse an `mp`-generated FGDC metadata page into
    {ATTRIBUTE_LABEL: {"definition": str|None, "domain": {code: definition}}}.

    BSEE's pages are the published data dictionary for the Gulf of Mexico
    mapping files; the `Enumerated_Domain_Value` / `..._Definition` pairs are the
    code lists this catalog's `*_desc` columns are decoded from. Long definitions
    are truncated by the producer at the width of the underlying TIMS column
    (roughly 60 characters), which is why some end mid-word.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    text = re.sub(r"<[^>]+>", "\n", text)
    text = html.unescape(text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.split("\n")]
    lines = [line for line in lines if line]

    def value_after(i: int) -> str:
        """The text of a `Label:` line, or the next line when `mp` wrapped it."""
        rest = lines[i].split(":", 1)[1].strip()
        return rest or (lines[i + 1] if i + 1 < len(lines) else "")

    out: dict[str, dict] = {}
    cur: str | None = None
    for i, line in enumerate(lines):
        if line.startswith("Attribute_Label:"):
            cur = value_after(i)
            out.setdefault(cur, {"definition": None, "domain": {}})
        elif cur and line.startswith("Attribute_Definition:") and out[cur]["definition"] is None:
            out[cur]["definition"] = value_after(i)
        elif cur and line.startswith("Enumerated_Domain_Value:"):
            code = value_after(i)
            definition = ""
            for j in range(i + 1, min(i + 6, len(lines))):
                if lines[j].startswith("Enumerated_Domain_Value_Definition:"):
                    definition = value_after(j)
                    break
            out[cur]["domain"][code] = definition
    return out


def fgdc_period(path: Path) -> tuple[str, str | None]:
    """`Time_Period_of_Content` of an FGDC page, as ISO dates.

    BSEE's mapping files carry no per-feature dates, so the collection's temporal
    extent is the currentness BSEE states for the file itself (`Beginning_Date`
    and `Ending_Date`, written as YYYYMMDD), not a date invented by this catalog.
    """
    text = html.unescape(re.sub(r"<[^>]+>", "\n", path.read_text(encoding="utf-8", errors="replace")))

    def grab(label: str) -> str | None:
        m = re.search(label + r":?\s*\n?\s*(\d{8})", text)
        return f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}" if m else None

    begin = grab("Beginning_Date")
    if not begin:
        raise SystemExit(f"{path.name}: no FGDC Beginning_Date found")
    return begin, grab("Ending_Date")


def sentence(text: str | None) -> str:
    """Title-case a SHOUTED FGDC definition into something a legend can show."""
    if not text:
        return ""
    t = text.strip().rstrip(".")
    if t.upper() == t:  # BSEE shouts most, but not all, of its definitions
        t = t.capitalize()
    return t


def code_list_markdown(domain: dict[str, str], *, limit: int | None = None) -> str:
    rows = list(domain.items())[: limit or len(domain)]
    return "\n".join(f"| `{code}` | {sentence(d)} |" for code, d in rows)


# ---------------------------------------------------------------------------
# Fixed-width ASCII dumps (BSEE Data Center "ASCII Downloads")
# ---------------------------------------------------------------------------
def fixed_width(path: Path, layout: list[tuple[str, int, int]]):
    """Read a BSEE fixed-width dump. `layout` is (name, start_position, length),
    using the 1-based start positions the Data Center's field-definition page
    publishes. Returns a pandas DataFrame of stripped strings, '' for blank."""
    import pandas as pd

    rows = []
    for line in path.read_text(encoding="latin-1").splitlines():
        if not line.strip():
            continue
        rows.append([line[start - 1:start - 1 + length].strip() for _, start, length in layout])
    return pd.DataFrame(rows, columns=[name for name, _, _ in layout])


def bsee_date(series):
    """BSEE writes dates as DD-MON-YYYY (for example `01-JAN-1988`)."""
    import pandas as pd

    return pd.to_datetime(series.replace("", None), format="%d-%b-%Y", errors="coerce")


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def circle_layers(cid: str, colour, *, layer_id: str, source: str | None = None,
                  flt=None, radius=None, opacity: float = 0.85) -> list[dict]:
    """One circle layer. The browser reads its legend from a `match` or `step`
    `circle-color`, so this is the legend-bearing layer type for a point
    collection (and for the companion point layer of a line collection)."""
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


def line_layers(cid: str, colour, *, layer_id: str, source: str | None = None,
                flt=None, width=None, opacity: float = 0.9) -> list[dict]:
    """One line layer. A line layer never produces a legend in the data browser,
    whatever expression colours it, so every style here that colours lines also
    draws the collection's companion point layer with the same expression."""
    layer = {
        "id": layer_id,
        "type": "line",
        "source": source or cid,
        "source-layer": source or cid,
        "paint": {
            "line-color": colour,
            "line-width": width or ["interpolate", ["linear"], ["zoom"],
                                    0, 0.3, 5, 0.5, 8, 0.9, 12, 1.6, 15, 2.6],
            "line-opacity": opacity,
        },
    }
    if flt:
        layer["filter"] = flt
    return [layer]


def two_source_style(collection_id: str, name: str, layers: list[dict],
                     sources: dict[str, str], attribution: str) -> dict:
    """A style document with more than one PMTiles source.

    `marcommon.style_doc` writes a single source, which is all a point or polygon
    collection needs. `boem-gom-pipelines` publishes two tilesets (the pipeline
    lines and the derived endpoint points), and every one of its styles draws
    both: the line carries the geography, the circle carries the legend.
    `sources` maps source id -> PMTiles file name beside the collection.
    """
    return {
        "version": 8,
        "name": name,
        "metadata": {"portolan:collection": mc.coll_path(collection_id)},
        "sources": {sid: {"type": "vector", "url": f"pmtiles://../{fn}",
                          "attribution": attribution} for sid, fn in sources.items()},
        "layers": layers,
    }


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


# ---------------------------------------------------------------------------
# The common builder tail, without a thumbnail
# ---------------------------------------------------------------------------
def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, extra_assets: dict | None = None,
           extra_links: list[dict] | None = None, extra_fields: dict | None = None) -> None:
    """Write collection.json, README.md and AGENTS.md. No thumbnail: these three
    collections were built with thumbnails deferred to `portolan:portolan-thumbnails`,
    so `write_collection` picks one up on a later run if one is rendered."""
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
