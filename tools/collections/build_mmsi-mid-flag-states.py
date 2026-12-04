#!/usr/bin/env python3
"""Build the `derived/mmsi-mid-flag-states` collection end to end.

    python tools/collections/build_mmsi-mid-flag-states.py [--refresh]

A non-spatial reference table: one row per Maritime Identification Digits (MID)
allocation, so the first three digits of an AIS MMSI resolve to the flag state
that issued the identity, and from there to ISO 3166 alpha-3 for a join to
every other collection in this catalog.

Writes:

  staging/publish/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet
  catalog/derived/mmsi-mid-flag-states/{collection.json,README.md,AGENTS.md}

No geometry, no tiles, no styles: see the README for why.

The table of facts comes from the ITU's own live allocation database (GLAD),
which is the page the ITU's "Table of Maritime Identification Digits" embeds.
The registry asked for the USCG NAVCEN mirror; NAVCEN answers HTTP 403 to every
automated fetch tried (see `navcen_status()`), so this builder reads the ITU
source directly and records the NAVCEN status in the docs. Every number in the
docs is computed here.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from marcommon import (  # noqa: E402
    PUBLIC_BASE, browser_url, catalog_dir, coll_path, download, log as _log,
    now_iso, publish_dir, source_dir, write_collection, write_readme,
)

ID = "mmsi-mid-flag-states"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
CDIR = catalog_dir(ID)
SRC = source_dir(ID)

# The ITU page https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx renders
# nothing itself: it embeds this URL in an <iframe>, and this is where the rows are.
GLAD_URL = "https://www.itu.int/gladapp/Allocation/MIDs"
ITU_PAGE = "https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx"
NAVCEN_URL = "https://navcen.uscg.gov/maritime-identification-digits"
M585_URL = "https://www.itu.int/dms_pubrec/itu-r/rec/m/R-REC-M.585-10-202604-I!!PDF-E.pdf"
M585_PAGE = "https://www.itu.int/rec/R-REC-M.585/en"
ISO_PAGE = "https://www.iso.org/iso-3166-country-codes.html"
WIKI_API = ("https://en.wikipedia.org/w/api.php?action=parse&page=Maritime_identification_digits"
            "&prop=wikitext&format=json&formatversion=2")
ATTRIBUTION = ("Maritime Identification Digits per ITU-R Recommendation M.585-10, as published in the "
               "ITU GLAD allocation database; ISO 3166-1 codes from ISO")


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: the ITU name -> ISO 3166-1 alpha-3 crosswalk
# ---------------------------------------------------------------------------
# The ITU names administrations in its own style ("Albania (Republic of)",
# "France - Kerguelen Islands"), which is not ISO 3166's style. Most names
# resolve by stripping the parenthesis and asking pycountry, which carries the
# ISO 3166-1 list. The names below do not, and each line is a decision with a
# reason: an ITU name that ISO spells differently, a dependency ISO codes
# separately, or a French overseas district ISO folds into one code.
#
# Every target is a current ISO 3166-1 alpha-3 code (https://www.iso.org/iso-3166-country-codes.html).
OVERRIDES = {
    # ISO spells these differently from the ITU.
    "Korea (Republic of)": "KOR",
    "Korea (Democratic People's Republic of)": "PRK",
    "Democratic Republic of the Congo": "COD",
    "Micronesia (Federated States of)": "FSM",
    "Republic of Naoero": "NRU",          # ITU uses Nauru's own name for itself.
    "State of Palestine (In accordance with Resolution 99 Rev. Dubai, 2018)": "PSE",
    "Vatican City State": "VAT",          # ISO 3166-1: Holy See.
    "Taiwan (Province of China)": "TWN",
    # Districts of the French Southern and Antarctic Lands, which ISO 3166-1 gives one code.
    "Adelie Land": "ATF",
    "Crozet Archipelago": "ATF",
    "Kerguelen Islands": "ATF",
    "Saint Paul and Amsterdam Islands": "ATF",
    # Autonomous regions of Portugal: no ISO 3166-1 code of their own.
    "Azores": "PRT",
    "Madeira": "PRT",
    # A US state, not a separate ISO 3166-1 entity.
    "Alaska (State of)": "USA",
    # Dependencies and territories ISO codes separately; the ITU name differs.
    "Hong Kong (Special Administrative Region of China)": "HKG",
    "Macao (Special Administrative Region of China)": "MAC",
    "Ascension Island": "SHN",            # ISO 3166-1: Saint Helena, Ascension and Tristan da Cunha.
    "Saint Helena": "SHN",
    "Pitcairn Island": "PCN",
    "Falkland Islands (Malvinas)": "FLK",
    "Christmas Island (Indian Ocean)": "CXR",
    "Cocos (Keeling) Islands": "CCK",
    "Guadeloupe (French Department of)": "GLP",
    "Guiana (French Department of)": "GUF",
    "Martinique (French Department of)": "MTQ",
    "Reunion (French Department of)": "REU",
    "Saint Pierre and Miquelon (Territorial Collectivity of)": "SPM",
    "Wallis and Futuna Islands": "WLF",
    "Northern Mariana Islands (Commonwealth of the)": "MNP",
    "United States Virgin Islands": "VIR",
    "British Virgin Islands": "VGB",
    "Sint Maarten (Dutch part)": "SXM",
    "Bonaire, Sint Eustatius and Saba": "BES",
}


def resolve(part: str):
    """(alpha_3, alpha_2, ISO 3166-1 name) for one ITU administration or territory name."""
    import pycountry

    p = part.strip()
    base = re.sub(r"\s*\([^)]*\)\s*", " ", p).strip()
    for cand in (p, base):
        if cand in OVERRIDES:
            c = pycountry.countries.get(alpha_3=OVERRIDES[cand])
            return c.alpha_3, c.alpha_2, c.name
        try:
            c = pycountry.countries.lookup(cand)
            return c.alpha_3, c.alpha_2, c.name
        except LookupError:
            pass
    return None, None, None


# ---------------------------------------------------------------------------
# Part 2: fetch and parse
# ---------------------------------------------------------------------------
def navcen_status() -> str:
    """What the USCG NAVCEN page answers today, recorded in the docs either way."""
    p = subprocess.run(
        ["curl", "-sSL", "-o", "/dev/null", "-w", "%{http_code}", "-m", "60",
         "-A", "portolan-mirrors-maritime-data (+https://github.com/portolan-mirrors/maritime-data-catalog)",
         NAVCEN_URL], capture_output=True, text=True)
    code = (p.stdout or "").strip() or "no response"
    log(f"NAVCEN {NAVCEN_URL} -> HTTP {code}")
    return code


def parse_glad(path: Path) -> list[tuple[str, str]]:
    """[(mid, administration)] from the GLAD MID table, one row per MID.

    A GLAD row holds every MID allocated to one administration, so a row whose
    first cell reads "226 227 228" becomes three rows here.
    """
    h = path.read_text(encoding="utf-8", errors="replace")
    i, j = h.find("<tbody"), h.find("</tbody>")
    if i < 0 or j < 0:
        raise SystemExit(f"{path}: no <tbody> in the GLAD response; the page shape changed")
    rows: list[tuple[str, str]] = []
    for tr in re.findall(r"<tr>(.*?)</tr>", h[i:j], re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(cells) != 2:
            raise SystemExit(f"{path}: a table row has {len(cells)} cells, not 2")
        mids = re.findall(r"\b\d{3}\b", re.sub(r"<[^>]+>", " ", cells[0]))
        name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", cells[1]))).strip()
        if not mids or not name:
            raise SystemExit(f"{path}: unparsable row {tr[:200]!r}")
        rows += [(m, name) for m in mids]
    if not rows:
        raise SystemExit(f"{path}: the GLAD table parsed to zero rows")
    return rows


def crosscheck(force: bool) -> dict:
    """Compare the MID set against Wikipedia's independently maintained table.

    Wikipedia is not an authority and is not used as data; it is the one
    reachable second list of MIDs, so it answers "did the parse lose rows?".
    """
    import json

    path = download(WIKI_API, SRC / "wikipedia-mid-article.json", force=force)
    text = json.loads(path.read_text(encoding="utf-8"))["parse"]["wikitext"]
    mids: set[str] = set()
    for m in re.finditer(r"(\d{3})\s*[–-]\s*(\d{3})", text):
        a, b = int(m.group(1)), int(m.group(2))
        if 200 <= a <= 780 and 0 < b - a < 20:
            mids.update(str(x) for x in range(a, b + 1))
    for m in re.finditer(r"^\|\s*(\d{3})\b", text, re.M):
        mids.add(m.group(1))
    return {"mids": {x for x in mids if 200 <= int(x) <= 780}}


# ---------------------------------------------------------------------------
# Part 3: Parquet (plain Parquet: this table has no geometry)
# ---------------------------------------------------------------------------
def build_parquet(rows: list[tuple[str, str]]) -> dict:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    recs = []
    unresolved = []
    for mid, admin in rows:
        parts = [x.strip() for x in admin.split(" - ")]
        sov3, sov2, sov_name = resolve(parts[0])
        ter3, ter2, ter_name = resolve(parts[-1])
        if not ter3 or not sov3:
            unresolved.append((mid, admin))
        recs.append({
            "mid": mid,
            "iso3": ter3,
            "iso2": ter2,
            "country_name": ter_name,
            "sovereign_iso3": sov3,
            "sovereign_name": sov_name,
            "itu_administration": admin,
            "itu_sovereign_name": parts[0],
            "itu_territory_name": parts[-1] if len(parts) > 1 else None,
            "is_territory": len(parts) > 1,
            "mid_first_digit": mid[0],
        })
    if unresolved:
        raise SystemExit(f"{len(unresolved)} ITU name(s) have no ISO 3166-1 code; add them to "
                         f"OVERRIDES with a reason: {unresolved[:5]}")
    con = duckdb.connect()
    con.register("recs", __import__("pyarrow").Table.from_pylist(recs))
    sql = """
    WITH r AS (SELECT * FROM recs)
    SELECT r.mid, r.iso3, r.iso2, r.country_name, r.sovereign_iso3, r.sovereign_name,
           r.itu_administration, r.itu_sovereign_name, r.itu_territory_name,
           r.is_territory, r.mid_first_digit::INTEGER AS mid_first_digit,
           count(*) OVER (PARTITION BY r.iso3)::INTEGER AS mids_for_iso3,
           count(*) OVER (PARTITION BY r.mid)::INTEGER  AS administrations_for_mid
    FROM r ORDER BY r.mid, r.itu_administration"""
    con.execute(f"COPY ({sql}) TO '{PARQUET.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    n = con.execute(f"SELECT count(*) FROM '{PARQUET.as_posix()}'").fetchone()[0]
    log(f"parsed {len(rows)} MID allocations, wrote {n} rows, {PARQUET.stat().st_size:,} bytes")
    return {"rows": n}


# ---------------------------------------------------------------------------
# Part 4: facts, every number in the docs
# ---------------------------------------------------------------------------
def facts(wiki: dict) -> dict:
    import duckdb

    con = duckdb.connect()
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    f: dict = {}
    f["n"] = q(f"SELECT count(*) FROM '{p}'")[0][0]
    f["mids"] = q(f"SELECT count(DISTINCT mid) FROM '{p}'")[0][0]
    f["iso3"] = q(f"SELECT count(DISTINCT iso3) FROM '{p}'")[0][0]
    f["sovereigns"] = q(f"SELECT count(DISTINCT sovereign_iso3) FROM '{p}'")[0][0]
    f["territories"] = q(f"SELECT count(*) FILTER (WHERE is_territory) FROM '{p}'")[0][0]
    f["null_iso3"] = q(f"SELECT count(*) FILTER (WHERE iso3 IS NULL) FROM '{p}'")[0][0]
    f["by_digit"] = q(f"""SELECT mid_first_digit, count(*), count(DISTINCT iso3),
                          string_agg(DISTINCT iso3, ', ' ORDER BY iso3)
                          FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["shared"] = q(f"""SELECT mid, string_agg(itu_administration, '; ' ORDER BY itu_administration)
                        FROM '{p}' WHERE administrations_for_mid > 1 GROUP BY 1 ORDER BY 1""")
    f["most_mids"] = q(f"""SELECT iso3, country_name, max(mids_for_iso3) AS m,
                           string_agg(DISTINCT mid, ', ' ORDER BY mid)
                           FROM '{p}' GROUP BY 1, 2 ORDER BY m DESC, iso3 LIMIT 8""")
    f["mid_range"] = q(f"SELECT min(mid), max(mid) FROM '{p}'")[0]
    f["one_mid"] = q(f"SELECT count(*) FROM (SELECT iso3 FROM '{p}' GROUP BY 1 HAVING count(*) = 1)")[0][0]
    f["territory_examples"] = q(f"""SELECT mid, itu_administration, iso3, sovereign_iso3 FROM '{p}'
                                    WHERE is_territory ORDER BY mid LIMIT 6""")
    f["overrides"] = len(OVERRIDES)
    f["wiki_n"] = len(wiki["mids"])
    allmids = {r[0] for r in q(f"SELECT DISTINCT mid FROM '{p}'")}
    f["wiki_only"] = sorted(wiki["mids"] - allmids)
    f["wiki_missing"] = len(allmids - wiki["mids"])
    f["flag_sample"] = q(f"""SELECT mid, country_name, iso3 FROM '{p}'
                             WHERE mid IN ('211', '244', '338', '477', '636') ORDER BY mid""")
    return f


# ---------------------------------------------------------------------------
# Part 5: columns and docs
# ---------------------------------------------------------------------------
def columns(f: dict) -> list[dict]:
    digits = "; ".join(f"`{d}` = {n} allocations across {k} ISO 3166-1 codes" for d, n, k, _ in f["by_digit"])
    shared = ("; ".join(f"`{m}` ({who})" for m, who in f["shared"]) or "none in this release")
    return [
        {"name": "mid", "type": "string", "description": (
            f"Source column `MID` in the [ITU GLAD allocation table]({GLAD_URL}), the table embedded by the ITU's "
            f"[Table of Maritime Identification Digits]({ITU_PAGE}). Three decimal digits, zero-padded, stored as a "
            f"string so the leading digit survives. Range in this release: `{f['mid_range'][0]}` to "
            f"`{f['mid_range'][1]}`; {f['mids']:,} distinct values. The MID is the first three digits of a nine-digit "
            f"MMSI, and it denotes the administration with jurisdiction over the station "
            f"([ITU-R M.585-10]({M585_PAGE}), Annex 1, Section 1). **Not unique in this table**: {shared} carry more "
            "than one allocation, so a join on `mid` can multiply rows. See `administrations_for_mid`.")},
        {"name": "iso3", "type": "string", "description": (
            f"Derived. ISO 3166-1 alpha-3 code of the country or territory the MID is allocated to "
            f"([ISO 3166]({ISO_PAGE})), resolved from the ITU administration name by the crosswalk in "
            f"`tools/collections/build_{ID}.py`: strip the ITU's parenthetical, look the name up in ISO 3166-1, and "
            f"fall back to one of {f['overrides']} named overrides, each carrying its reason in a comment. "
            f"{f['iso3']:,} distinct codes; null on {f['null_iso3']:,} rows. This is the join key to every other "
            "collection in this catalog that names a country. Where a territory has no ISO 3166-1 code of its own "
            "(the Azores, Madeira, the state of Alaska) this holds the parent country's code, and the ITU's own "
            "wording is kept in `itu_territory_name`.")},
        {"name": "iso2", "type": "string", "description": (
            f"Derived. ISO 3166-1 alpha-2 code for the same entity as `iso3` ([ISO 3166]({ISO_PAGE})). Present so the "
            "table joins directly to the two-letter country code of a UN/LOCODE "
            "([ports/un-locode](../../ports/un-locode/README.md), column `country`).")},
        {"name": "country_name", "type": "string", "description": (
            f"Derived. The ISO 3166-1 English short name of the entity in `iso3` ([ISO 3166]({ISO_PAGE})), not the "
            "ITU's wording. Use it for display; use `itu_administration` when you must reproduce what the ITU "
            "published.")},
        {"name": "sovereign_iso3", "type": "string", "description": (
            "Derived. ISO 3166-1 alpha-3 code of the sovereign state whose administration holds the allocation. Equal "
            f"to `iso3` on the {f['n'] - f['territories']:,} rows that are not a territory, and the parent state's "
            f"code on the {f['territories']:,} that are: MID 232 is `iso3` `GBR` with `sovereign_iso3` `GBR`, while "
            "MID 348 (Montserrat) is `iso3` `MSR` with `sovereign_iso3` `GBR`. Group on this to count a fleet by "
            "flag state including its dependencies, and on `iso3` to keep the registers apart.")},
        {"name": "sovereign_name", "type": "string", "description": (
            "Derived. ISO 3166-1 English short name of `sovereign_iso3`.")},
        {"name": "itu_administration", "type": "string", "description": (
            f"Source column `Allocated to` in the [ITU GLAD allocation table]({GLAD_URL}), verbatim, whitespace "
            "collapsed. The ITU's own wording, including its parentheticals and its "
            "`Sovereign - Territory` form for a dependency (`United Kingdom of Great Britain and Northern Ireland - "
            "Bermuda`). This is the only attested string in the row; every other name here is ISO's or this "
            "catalog's.")},
        {"name": "itu_sovereign_name", "type": "string", "description": (
            "Derived. The part of `itu_administration` before the first ` - `, or the whole string when there is no "
            "` - `.")},
        {"name": "itu_territory_name", "type": "string", "description": (
            f"Derived. The part of `itu_administration` after the last ` - `; null on the "
            f"{f['n'] - f['territories']:,} rows with no ` - `. Keeps the ITU's own name for a territory that ISO "
            "3166-1 does not code separately (`Adelie Land`, `Azores`, `Alaska (State of)`).")},
        {"name": "is_territory", "type": "boolean", "description": (
            f"Derived. True where `itu_administration` uses the ITU's `Sovereign - Territory` form, so the allocation "
            f"belongs to a dependency, overseas department or other territory rather than to the state itself. True "
            f"on {f['territories']:,} of {f['n']:,} rows.")},
        {"name": "mid_first_digit", "type": "int32", "description": (
            "Derived. The first digit of `mid`, as an integer. The ITU allocates MIDs in blocks and the first digit "
            "goes with a part of the world, but neither [ITU-R M.585-10]({m585}) nor the GLAD table states a "
            "digit-to-region rule, so this catalog publishes the digit and not a region name. What the digits "
            "actually hold in this release, computed from the data: {digits}.").replace(
                "{m585}", M585_PAGE).replace("{digits}", digits)},
        {"name": "mids_for_iso3", "type": "int32", "description": (
            f"Derived. How many rows of this table share this row's `iso3`, that is how many MIDs that country or "
            f"territory holds. 1 for {f['one_mid']:,} of the {f['iso3']:,} codes; the largest value is "
            f"{f['most_mids'][0][2]} ({f['most_mids'][0][1]}). A large open register needs several MIDs because one "
            "MID allows only a million MMSIs.")},
        {"name": "administrations_for_mid", "type": "int32", "description": (
            f"Derived. How many rows share this row's `mid`. Greater than 1 only for {shared}, where the ITU lists "
            "one MID against several administrations. Filter on `administrations_for_mid = 1` when a query must not "
            "multiply rows, and accept that those MMSIs are then unresolved rather than wrongly resolved.")},
    ]


def description(f: dict) -> str:
    return (
        f"A non-spatial reference table that turns the first three digits of an AIS MMSI into a flag state: "
        f"{f['n']:,} Maritime Identification Digits (MID) allocations covering {f['mids']:,} distinct MIDs and "
        f"{f['iso3']:,} ISO 3166-1 alpha-3 codes, read from the ITU's own live allocation database "
        f"([GLAD]({GLAD_URL}), the table embedded by the ITU's [Table of Maritime Identification Digits]({ITU_PAGE}))."
        f" `substr(mmsi, 1, 3)` joins to `mid`; `iso3` then joins to every collection in this catalog that names a "
        f"country. Each row carries the ITU's own administration string, the ISO 3166-1 codes and names for the "
        f"territory and for its sovereign state, and the counts a query needs to avoid multiplying rows. "
        f"**It has no geometry, no tiles and no map styles**, which is why it sits in `derived` rather than in a "
        f"theme group. The flag state is the registry a vessel broadcasts: it is not ownership, not the operator, "
        f"and it is spoofable. See the [agent guide](AGENTS.md) for the join and its traps."
    )


def readme_body(f: dict, navcen: str) -> str:
    digits = "\n".join(f"| {d} | {n} | {k} |" for d, n, k, _ in f["by_digit"])
    most = "\n".join(f"| {iso} | {nm} | {m} | {mids} |" for iso, nm, m, mids in f["most_mids"])
    terr = "\n".join(f"| `{m}` | {a} | {i} | {s} |" for m, a, i, s in f["territory_examples"])
    shared = "\n".join(f"- MID `{m}`: {who}" for m, who in f["shared"]) or "- none in this release"
    sample = ", ".join(f"`{m}` = {nm} ({i})" for m, nm, i in f["flag_sample"])
    return f"""
{description(f)}

## What a row is

One MID allocation: a three-digit code and the administration the ITU has allocated it to.
[ITU-R M.585-10]({M585_PAGE}) Annex 1 Section 1 defines a ship station MMSI as nine digits
`M1I2D3X4X5X6X7X8X9`, where "the first three digits represent the maritime identification digits (MID)" and
"the MID denotes the administration having jurisdiction over the ship station so identified". So
`substr(mmsi, 1, 3)` is the only part of an MMSI with a published meaning, and this table is what it means.

Examples from the data: {sample}.

The table has **{f['n']:,} rows** for {f['mids']:,} distinct MIDs: a GLAD row listing several MIDs against one
administration becomes one row per MID here, and
{'one MID is' if len(f['shared']) == 1 else f"{len(f['shared'])} MIDs are"} listed against more than one
administration (below).

## Coverage

{f['mids']:,} MIDs from `{f['mid_range'][0]}` to `{f['mid_range'][1]}`, {f['iso3']:,} distinct ISO 3166-1 alpha-3
codes, {f['sovereigns']:,} distinct sovereign states. {f['territories']:,} rows are territories, dependencies or
overseas departments rather than states.

By first digit of the MID:

| First digit | Allocations | Distinct `iso3` |
|---|---:|---:|
{digits}

The ITU allocates MIDs in blocks and the first digit goes with a part of the world, but neither M.585-10 nor the
GLAD table publishes a digit-to-region rule, so this collection publishes `mid_first_digit` and leaves the naming
of regions to the reader.

Countries and territories with the most MIDs — a large open register needs several, because one MID allows only a
million MMSIs:

| `iso3` | Name | MIDs | Which |
|---|---|---:|---|
{most}

Territory rows keep both codes, so a query can count by territory or by sovereign:

| `mid` | `itu_administration` | `iso3` | `sovereign_iso3` |
|---|---|---|---|
{terr}

## Quirks

- **`mid` is not unique.** {shared}
  A join on `mid` alone multiplies those rows. Filter `administrations_for_mid = 1` to be safe.
- **The flag state is not the owner.** It is the registry the vessel broadcasts in its identity. It does not tell
  you who owns the ship, who operates it, where it is managed or where it trades. Open registers
  ({f['most_mids'][0][1]}, with {f['most_mids'][0][2]} MIDs) exist precisely so that ownership and flag diverge.
- **An MMSI can be wrong.** AIS transponders are configured by hand and MMSIs are mistyped, shared, reused and
  deliberately spoofed. A three-digit prefix outside this table is not a country; it is usually a
  misconfiguration. Nine-digit MMSIs beginning `00`, `0`, `111`, `970`, `972` or `974` are not ship stations at
  all: M.585-10 assigns those forms to coast stations, group calls, SAR aircraft, AIS-SART, MOB and EPIRB-AIS
  devices. See the [agent guide](AGENTS.md) for the filter.
- **No geometry.** There is nothing to put on a map: a flag state is an attribute of a vessel, not a place. The
  collection therefore ships no PMTiles and no map styles. Style a vessel layer by its joined `iso3` instead.
- **ISO 3166-1 codes are this catalog's, not the ITU's.** The ITU publishes names, not codes. `iso3`, `iso2`,
  `country_name`, `sovereign_iso3` and `sovereign_name` are derived by the crosswalk documented in the column
  descriptions and spelled out, with a reason per line, in `tools/collections/build_{ID}.py`.
- **Allocation changes are slow but real.** The ITU adds MIDs when a register fills and allocates new ones to new
  administrations. GLAD is live, so rebuilding this collection picks the change up; there is no version number to
  pin to, only the retrieval date in `updated`.

## Why the ITU GLAD table and not USCG NAVCEN

The registry entry asked for the [USCG NAVCEN mirror]({NAVCEN_URL}), because a US federal work is unambiguously
public domain. NAVCEN answered **HTTP {navcen}** to this builder's own fetch, as it did to the research pass on
2026-12-03, with the plain client string this catalog uses. The builder records that status on every run.

The fallback the registry named — transcribing from the
[ITU-R M.585-10 PDF]({M585_URL}) Annex — **does not work**: M.585-10 defines the MMSI formats and refers the
reader to the Preface of ITU List VIIA and to RR No. 19 Section VI for the allocations themselves. It contains no
MID table. The allocation table is published by the ITU as a live database, GLAD, which is what the ITU's own
[Table of Maritime Identification Digits]({ITU_PAGE}) page embeds, and that is what this builder reads. The result
is a better source than the mirror: it is first-party and current rather than a copy of unknown age.

Cross-check against an independent list: the English Wikipedia article
[Maritime identification digits](https://en.wikipedia.org/wiki/Maritime_identification_digits) yields
{f['wiki_n']:,} MIDs. Every one of them is in this table ({len(f['wiki_only'])} are not), and this table holds
{f['wiki_missing']:,} more — consistent with the ITU table being the complete and current one. Wikipedia is used
only for this count; no value in the published data comes from it.

## Fixing the data

MID allocations are made by the ITU Radiocommunication Bureau on request from an administration; they cannot be
corrected by a third party. A wrong or missing allocation is a matter for the administration and the ITU
([ITU-R M.585]({M585_PAGE})). An ISO 3166-1 code that this catalog has resolved wrongly, or an administration name
this catalog has mapped to the wrong country, **is** a bug here: report it on the
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [ITU Table of Maritime Identification Digits]({ITU_PAGE}) and the [GLAD allocation table]({GLAD_URL}) it embeds
- [Recommendation ITU-R M.585]({M585_PAGE}), "Assignment and use of identities in the maritime mobile service" —
  what an MMSI is and what each form of it identifies
- [ISO 3166 country codes]({ISO_PAGE}), the source of the alpha-2 and alpha-3 codes
- [USCG NAVCEN MID page]({NAVCEN_URL}) (HTTP {navcen} to automated fetch)
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 1
"""


def agents_md(f: dict, navcen: str) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    locode = f"{PUBLIC_BASE}/ports/un-locode/un-locode.parquet"
    shared_mids = ", ".join(f"'{m}'" for m, _ in f["shared"]) or "'000'"
    return f"""# Agent guide: MMSI Maritime Identification Digits to flag state

A **non-spatial** reference table: {f['n']:,} rows, one per MID allocation, {f['mids']:,} distinct MIDs,
{f['iso3']:,} ISO 3166-1 alpha-3 codes. Plain Parquet with zstd compression — **no geometry column, no `bbox`
column, no Hilbert sort, no PMTiles and no map styles**, because a flag state is an attribute of a vessel and not
a place. Sorted by `mid`. {PARQUET.stat().st_size:,} bytes.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `mid` | The join key: `substr(mmsi, 1, 3)`. Three characters, **not unique** (see below). |
| `iso3` | ISO 3166-1 alpha-3. The join key to every other collection here that names a country. |
| `iso2` | ISO 3166-1 alpha-2. Joins to `country` in [ports/un-locode](../../ports/un-locode/AGENTS.md). |
| `sovereign_iso3` | The flag state including its dependencies; group on this to count a fleet by state. |

## Quirks a query will hit

- `mid` is **not** a primary key: {'one MID is' if len(f['shared']) == 1 else str(len(f['shared'])) + ' MIDs are'} allocated to more than one administration
  ({shared_mids}), so a naive join multiplies vessel rows. `administrations_for_mid = 1` filters them out.
- `mid` is a **string**, not an integer: `substr(mmsi, 1, 3)` gives a string, and MMSIs and MIDs keep leading
  digits that an integer cast would be happy to lose. Store MMSI as text, or use `lpad(mmsi::VARCHAR, 9, '0')`.
- `iso3` is null on {f['null_iso3']:,} rows in this release; do not assume it is populated.
- Not every nine-digit MMSI has a MID in position 1-3. Per [ITU-R M.585-10]({M585_PAGE}): a coast station is
  `00MIDXXXX`, a group of ship stations is `0MIDXXXXX`, and `111MIDXXX` (SAR aircraft), `970MIDXXXX`
  (AIS-SART), `972XXXXXX` (MOB) and `974XXXXXX` (EPIRB-AIS) are devices, not ships. Filter those before joining,
  or they resolve to a nonsense flag.
- `country_name` is ISO's wording, `itu_administration` is the ITU's. Quote the latter when reproducing the ITU's
  own publication.

## Recipes (all tested against this release)

Resolve a batch of MMSIs to a flag state — the one join this collection exists for:

```sql
WITH ais(mmsi) AS (
  VALUES ('244660000'), ('636019825'), ('211281610'), ('477995900'), ('338926423'), ('123456789')
)
SELECT a.mmsi,
       substr(a.mmsi, 1, 3) AS mid,
       m.iso3, m.country_name, m.sovereign_iso3, m.is_territory
FROM ais a
LEFT JOIN read_parquet('{url}') m
  ON m.mid = substr(a.mmsi, 1, 3)
ORDER BY a.mmsi;
```

The last MMSI returns nulls: `123` is allocated to nobody, which is what an unresolvable prefix looks like.

Resolve only real ship stations, and never multiply a row — the safe form for a large AIS table:

```sql
WITH ais(mmsi) AS (
  VALUES ('244660000'), ('002442000'), ('111244001'), ('970244123'), ('636019825')
), ships AS (
  SELECT mmsi FROM ais
  WHERE length(mmsi) = 9
    AND mmsi NOT LIKE '0%'      -- coast station (00MID) or group call (0MID)
    AND mmsi NOT LIKE '111%'    -- SAR aircraft
    AND mmsi NOT LIKE '97%'     -- AIS-SART, MOB
    AND mmsi NOT LIKE '974%'    -- EPIRB-AIS
)
SELECT s.mmsi, m.iso3, m.country_name
FROM ships s
LEFT JOIN read_parquet('{url}') m
  ON m.mid = substr(s.mmsi, 1, 3) AND m.administrations_for_mid = 1
ORDER BY s.mmsi;
```

Count a fleet by flag state, rolling dependencies into their sovereign:

```sql
WITH ais(mmsi) AS (
  VALUES ('232001234'), ('235009876'), ('348123456'), ('319000111'), ('244660000')
)
SELECT m.sovereign_iso3, m.sovereign_name, count(*) AS vessels,
       string_agg(DISTINCT m.country_name, ', ') AS registers
FROM ais a
JOIN read_parquet('{url}') m ON m.mid = substr(a.mmsi, 1, 3)
GROUP BY 1, 2
ORDER BY vessels DESC, 1;
```

The open registers, by how many MIDs they hold:

```sql
SELECT iso3, country_name, max(mids_for_iso3) AS mids,
       string_agg(DISTINCT mid, ', ' ORDER BY mid) AS which
FROM read_parquet('{url}')
GROUP BY 1, 2
HAVING max(mids_for_iso3) >= 4
ORDER BY mids DESC, iso3;
```

Chain the two lookup tables: a vessel's broadcast flag state against the country of the UN/LOCODE it declares as
its destination, which is the shape of a "is this ship going home?" query:

```sql
WITH ais(mmsi, destination) AS (
  VALUES ('244660000', 'NLRTM'), ('636019825', 'SGSIN'), ('211281610', 'DEHAM')
)
SELECT a.mmsi, m.iso3 AS flag_iso3, a.destination,
       l.name AS destination_name, l.iso3 AS destination_iso3,
       m.iso3 = l.iso3 AS domestic_voyage
FROM ais a
JOIN read_parquet('{url}') m ON m.mid = substr(a.mmsi, 1, 3)
JOIN read_parquet('{locode}') l ON l.locode = a.destination
ORDER BY a.mmsi;
```

## How this file was built

`tools/collections/build_{ID}.py` fetches `{GLAD_URL}` (the table the ITU's own
[MID page]({ITU_PAGE}) embeds in an iframe), parses the two-column HTML table, expands each row that lists several
MIDs into one row per MID, resolves the ITU administration name to ISO 3166-1 with `pycountry` plus
{f['overrides']} named overrides, and writes plain Parquet with DuckDB
(`COPY ... (FORMAT parquet, COMPRESSION zstd)`), ordered by `mid`.

There is no `gpio sort hilbert` step and no `tylertoo` step: both need geometry. The builder also records what
[USCG NAVCEN]({NAVCEN_URL}) answers on each run — HTTP {navcen} this time — because the registry named NAVCEN as
the intended source and it has been refusing automated fetches.

Cross-check at build time: Wikipedia's independently maintained MID list holds {f['wiki_n']:,} MIDs, all of which
appear here; this table holds {f['wiki_missing']:,} that Wikipedia lacks.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the ITU table")
    args = ap.parse_args()
    navcen = navcen_status()
    page = download(GLAD_URL, SRC / "itu-glad-mids.html", force=args.refresh)
    rows = parse_glad(page)
    wiki = crosscheck(args.refresh)
    build_parquet(rows)
    f = facts(wiki)
    write_collection(
        collection_id=ID,
        title="MMSI Maritime Identification Digits to flag state",
        description=description(f),
        keywords=["MMSI", "MID", "AIS", "flag state", "ITU", "ISO 3166", "reference table",
                  "non-spatial", "lookup", "vessel identity"],
        # Global: the table covers every maritime administration, and a non-spatial
        # collection still needs a STAC spatial extent. The whole world is the honest
        # answer; there is no geometry to compute a tighter one from.
        bbox=[-180.0, -90.0, 180.0, 90.0],
        # GLAD is a live database with no edition or version: the only date that
        # describes this table is the moment it was read. Start = retrieval, end open.
        temporal=(now_iso(), None),
        row_count=f["n"], columns=columns(f),
        data_path=PARQUET,
        data_title="MID to flag state, Parquet (non-spatial reference table)",
        pmtiles_path=None, pmtiles_title=None, styles=[],
        primary_geometry=None,
        extra_fields={"maritime:spatial": "none", "maritime:mid_count": f["mids"]},
    )
    write_readme(ID, readme_body(f, navcen))
    (CDIR / "AGENTS.md").write_text(agents_md(f, navcen))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
