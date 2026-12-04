# MMSI Maritime Identification Digits to flag state

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/collection.json) · [Source repository](https://github.com/portolan-mirrors/maritime-data-catalog) · [Report a problem](https://github.com/portolan-mirrors/maritime-data-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/maritime-data-catalog)

License: [ITU copyright notice: "ITU holds copyright in the information available on this Web site, unless otherwise stated"](https://www.itu.int/en/Pages/copyright.aspx).

A non-spatial reference table that turns the first three digits of an AIS MMSI into a flag state: 294 Maritime Identification Digits (MID) allocations covering 292 distinct MIDs and 231 ISO 3166-1 alpha-3 codes, read from the ITU's own live allocation database ([GLAD](https://www.itu.int/gladapp/Allocation/MIDs), the table embedded by the ITU's [Table of Maritime Identification Digits](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx)). `substr(mmsi, 1, 3)` joins to `mid`; `iso3` then joins to every collection in this catalog that names a country. Each row carries the ITU's own administration string, the ISO 3166-1 codes and names for the territory and for its sovereign state, and the counts a query needs to avoid multiplying rows. **It has no geometry, no tiles and no map styles**, which is why it sits in `derived` rather than in a theme group. The flag state is the registry a vessel broadcasts: it is not ownership, not the operator, and it is spoofable. See the [agent guide](AGENTS.md) for the join and its traps.

## What a row is

One MID allocation: a three-digit code and the administration the ITU has allocated it to.
[ITU-R M.585-10](https://www.itu.int/rec/R-REC-M.585/en) Annex 1 Section 1 defines a ship station MMSI as nine digits
`M1I2D3X4X5X6X7X8X9`, where "the first three digits represent the maritime identification digits (MID)" and
"the MID denotes the administration having jurisdiction over the ship station so identified". So
`substr(mmsi, 1, 3)` is the only part of an MMSI with a published meaning, and this table is what it means.

Examples from the data: `211` = Germany (DEU), `244` = Netherlands (NLD), `338` = United States (USA), `477` = Hong Kong (HKG), `636` = Liberia (LBR).

The table has **294 rows** for 292 distinct MIDs: a GLAD row listing several MIDs against one
administration becomes one row per MID here, and
one MID is listed against more than one
administration (below).

## Coverage

292 MIDs from `201` to `775`, 231 distinct ISO 3166-1 alpha-3
codes, 195 distinct sovereign states. 43 rows are territories, dependencies or
overseas departments rather than states.

By first digit of the MID:

| First digit | Allocations | Distinct `iso3` |
|---|---:|---:|
| 2 | 74 | 50 |
| 3 | 60 | 39 |
| 4 | 43 | 37 |
| 5 | 41 | 36 |
| 6 | 62 | 56 |
| 7 | 14 | 14 |

The ITU allocates MIDs in blocks and the first digit goes with a part of the world, but neither M.585-10 nor the
GLAD table publishes a digit-to-region rule, so this collection publishes `mid_first_digit` and leaves the naming
of regions to the reader.

Countries and territories with the most MIDs — a large open register needs several, because one MID allows only a
million MMSIs:

| `iso3` | Name | MIDs | Which |
|---|---|---:|---|
| PAN | Panama | 12 | 351, 352, 353, 354, 355, 356, 357, 370, 371, 372, 373, 374 |
| USA | United States | 6 | 303, 338, 366, 367, 368, 369 |
| MLT | Malta | 5 | 215, 229, 248, 249, 256 |
| ATF | French Southern Territories | 4 | 501, 607, 618, 635 |
| GBR | United Kingdom | 4 | 232, 233, 234, 235 |
| GRC | Greece | 4 | 237, 239, 240, 241 |
| SGP | Singapore | 4 | 563, 564, 565, 566 |
| BHS | Bahamas | 3 | 308, 309, 311 |

Territory rows keep both codes, so a query can count by territory or by sovereign:

| `mid` | `itu_administration` | `iso3` | `sovereign_iso3` |
|---|---|---|---|
| `204` | Portugal - Azores | PRT | PRT |
| `231` | Denmark - Faroe Islands | FRO | DNK |
| `236` | United Kingdom of Great Britain and Northern Ireland - Gibraltar | GIB | GBR |
| `255` | Portugal - Madeira | PRT | PRT |
| `301` | United Kingdom of Great Britain and Northern Ireland - Anguilla | AIA | GBR |
| `303` | United States of America - Alaska (State of) | USA | USA |

## Quirks

- **`mid` is not unique.** - MID `306`: Netherlands (Kingdom of the) - Bonaire, Sint Eustatius and Saba; Netherlands (Kingdom of the) - Curaçao; Netherlands (Kingdom of the) - Sint Maarten (Dutch part)
  A join on `mid` alone multiplies those rows. Filter `administrations_for_mid = 1` to be safe.
- **The flag state is not the owner.** It is the registry the vessel broadcasts in its identity. It does not tell
  you who owns the ship, who operates it, where it is managed or where it trades. Open registers
  (Panama, with 12 MIDs) exist precisely so that ownership and flag diverge.
- **An MMSI can be wrong.** AIS transponders are configured by hand and MMSIs are mistyped, shared, reused and
  deliberately spoofed. A three-digit prefix outside this table is not a country; it is usually a
  misconfiguration. Nine-digit MMSIs beginning `00`, `0`, `111`, `970`, `972` or `974` are not ship stations at
  all: M.585-10 assigns those forms to coast stations, group calls, SAR aircraft, AIS-SART, MOB and EPIRB-AIS
  devices. See the [agent guide](AGENTS.md) for the filter.
- **No geometry.** There is nothing to put on a map: a flag state is an attribute of a vessel, not a place. The
  collection therefore ships no PMTiles and no map styles. Style a vessel layer by its joined `iso3` instead.
- **ISO 3166-1 codes are this catalog's, not the ITU's.** The ITU publishes names, not codes. `iso3`, `iso2`,
  `country_name`, `sovereign_iso3` and `sovereign_name` are derived by the crosswalk documented in the column
  descriptions and spelled out, with a reason per line, in `tools/collections/build_mmsi-mid-flag-states.py`.
- **Allocation changes are slow but real.** The ITU adds MIDs when a register fills and allocates new ones to new
  administrations. GLAD is live, so rebuilding this collection picks the change up; there is no version number to
  pin to, only the retrieval date in `updated`.

## Why the ITU GLAD table and not USCG NAVCEN

The registry entry asked for the [USCG NAVCEN mirror](https://navcen.uscg.gov/maritime-identification-digits), because a US federal work is unambiguously
public domain. NAVCEN answered **HTTP 403** to this builder's own fetch, as it did to the research pass on
2026-12-03, with the plain client string this catalog uses. The builder records that status on every run.

The fallback the registry named — transcribing from the
[ITU-R M.585-10 PDF](https://www.itu.int/dms_pubrec/itu-r/rec/m/R-REC-M.585-10-202604-I!!PDF-E.pdf) Annex — **does not work**: M.585-10 defines the MMSI formats and refers the
reader to the Preface of ITU List VIIA and to RR No. 19 Section VI for the allocations themselves. It contains no
MID table. The allocation table is published by the ITU as a live database, GLAD, which is what the ITU's own
[Table of Maritime Identification Digits](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx) page embeds, and that is what this builder reads. The result
is a better source than the mirror: it is first-party and current rather than a copy of unknown age.

Cross-check against an independent list: the English Wikipedia article
[Maritime identification digits](https://en.wikipedia.org/wiki/Maritime_identification_digits) yields
236 MIDs. Every one of them is in this table (0 are not), and this table holds
56 more — consistent with the ITU table being the complete and current one. Wikipedia is used
only for this count; no value in the published data comes from it.

## Fixing the data

MID allocations are made by the ITU Radiocommunication Bureau on request from an administration; they cannot be
corrected by a third party. A wrong or missing allocation is a matter for the administration and the ITU
([ITU-R M.585](https://www.itu.int/rec/R-REC-M.585/en)). An ISO 3166-1 code that this catalog has resolved wrongly, or an administration name
this catalog has mapped to the wrong country, **is** a bug here: report it on the
[issue tracker](https://github.com/portolan-mirrors/maritime-data-catalog/issues).

## Further reading

- [ITU Table of Maritime Identification Digits](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx) and the [GLAD allocation table](https://www.itu.int/gladapp/Allocation/MIDs) it embeds
- [Recommendation ITU-R M.585](https://www.itu.int/rec/R-REC-M.585/en), "Assignment and use of identities in the maritime mobile service" —
  what an MMSI is and what each form of it identifies
- [ISO 3166 country codes](https://www.iso.org/iso-3166-country-codes.html), the source of the alpha-2 and alpha-3 codes
- [USCG NAVCEN MID page](https://navcen.uscg.gov/maritime-identification-digits) (HTTP 403 to automated fetch)
- This catalog's [gap analysis](https://github.com/portolan-mirrors/maritime-data-catalog/blob/main/docs/research/gap-analysis.md),
  section 1 item 1

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`mmsi-mid-flag-states.parquet`](https://data.source.coop/portolan-mirrors/maritime-data-catalog/derived/mmsi-mid-flag-states/mmsi-mid-flag-states.parquet) | 0.0 MB |

Row count: 294 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Source and license

Producer: [International Telecommunication Union](https://www.itu.int/), [International Organization for Standardization](https://www.iso.org/iso-3166-country-codes.html).
Original source: [ITU Table of Maritime Identification Digits (GLAD allocation database)](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/mid.aspx).
Original files:

- [ITU GLAD MID allocation table (the table this collection is built from; embedded by the ITU MID page in an iframe)](https://www.itu.int/gladapp/Allocation/MIDs)
- [Recommendation ITU-R M.585, which defines the MMSI and what the MID means in it (it does NOT contain the allocation table)](https://www.itu.int/rec/R-REC-M.585/en)
- [ISO 3166 country codes, the authority for the iso3, iso2 and name columns derived here](https://www.iso.org/iso-3166-country-codes.html)
- [USCG NAVCEN Maritime Identification Digits (the intended public-domain mirror; HTTP 403 to automated fetch, re-verified 2026-12-04)](https://navcen.uscg.gov/maritime-identification-digits)

Mirrored release: **GLAD is a live database with no edition or version; the retrieval date in `updated` is the only version. Rebuild to pick up new allocations.**.

License: [ITU copyright notice: "ITU holds copyright in the information available on this Web site, unless otherwise stated"](https://www.itu.int/en/Pages/copyright.aspx). CORRECTED 2026-12-04 by the builder; MAINTAINER DECISION NEEDED. The `open` class was justified by the USCG NAVCEN mirror being a US federal work, but NAVCEN returns HTTP 403 to every automated fetch (curl with the catalog's own UA and WebFetch, both paths, verified again 2026-12-04) and no Wayback capture of that path exists, so there is no public-domain copy to build from. The registry's other fallback does not exist either: ITU-R M.585-10 defines the MMSI formats and refers the reader to the Preface of ITU List VIIA and RR No. 19 Section VI for the allocations; it contains NO MID table, and ITU MARS table-3.pdf is a list of abbreviations. The builder therefore reads the ITU's own live allocation table at https://www.itu.int/gladapp/Allocation/MIDs, which is what the ITU MID page embeds in an iframe. ITU's copyright page asserts copyright over its website materials and directs reproduction requests to jur@itu.int. The class is left at `open` on the maintainer's own stated ground - the MID-to-administration mapping is a table of facts, and this collection republishes only those facts plus ISO 3166-1 codes derived here, never an ITU document - but that ground is now the ONLY one. Confirm with jur@itu.int, or reclass. Added to docs/HANDOFF.md open decisions.

Attribution: *Maritime Identification Digits per ITU-R Recommendation M.585-10, as published in the ITU GLAD allocation database; ISO 3166-1 codes from ISO*

Cite as: *International Telecommunication Union. Table of Maritime Identification Digits (GLAD allocation database), per ITU-R Recommendation M.585-10. Retrieved <date>.*

Changes from the source: format conversion to GeoParquet 2.0 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
