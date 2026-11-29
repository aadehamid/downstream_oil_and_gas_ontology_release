# Batch B7: public sources for processes that cite none (applied, part 1)

Status: applied by script on top of batch B6 (DSBP-DEC-0062, delegated under DSBP-DEC-0040; decided once the independent reviewer agrees). `build_candidate.py --out --map-out --approved-out` writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`. This batch's test took the byte comparison over from B6's (DSBP-DEC-0050).

## Why

After batch B6, 206 of the 709 processes cite no source: they cited only the private workbook, or nothing even in 1.2. A reference term needs a standard, or 3 or more independent companies, behind it (DSBP-DEC-0002). This batch gives such processes their public sources, a few areas at a time. Part 1 covers 11 of the 13 Midstream & Logistics processes that cited none. Schedule and Operate Pipeline Movements and Manage Marine Fleet Availability wait for a later part, with the turnaround processes: the sources read so far back some of their claims with fewer than three companies (the independent review's first round).

## What a row does

`changes.csv` has one row per process, with its evidence: which source names what.

| Change | Count | What the batch does |
|---|---|---|
| sources | 1 | Cites the sources and keeps the definition, since the sources say what it says. |
| rewrite | 10 | Also sets a new definition. The sources support a narrower or plainer wording, and a term that fewer than three companies name becomes an example or leaves (other hydrocarbons, shippers and affiliated shippers on pipelines; affiliated and third-party customers at terminals and storage; blending at terminals; towboats and barges as the only kind of vessel, and refiners as the customers; billing marine fees; allocating and tracking storage capacity; excess storage charges). |

A row's sources are keys of this batch's `sources.csv` (3 annual reports new to the core: Delek Logistics, Kirby and Martin Midstream), keys of B5's `sources.csv` (annual reports already in the core), or the web address of a source already in the core whose work was read. A source already in the core is cited as it is and never changed. A key may be in one of the two lists only.

The word-for-word passages behind each row's evidence are in `evidence.md`, quoted from each report; the words find each passage with a text search. `definition-review.md` tests each changed definition against the ontology skill's quality bar.

## What this does not do

It leaves 195 processes without a source. About 160 of them are planning-cycle steps named after one company's own tools and meetings; what happens to those waits for the owner's choice. The other 35 are in parts to come: the top-level areas, Marketing, Supply & Trading, two Midstream & Logistics processes, five turnaround processes, refinery planning and scheduling, and demand forecasting. Three labels no longer match their definitions: Measure Pipeline Throughput and Bill Transportation (no source names measuring), Account for Terminal Throughput and Bill Services (no source names the accounting) and Manage Marine Service Agreements and Billing (fewer than three name the billing); they wait for the batch that reviews labels.

## Result

- 241 of the 709 processes now cite at least one source that meets every point of check V6. 273 still cite only APQC, a hub, an unverified source or a not-found source. 195 cite nothing.
- Checks V2 to V4 and V6 to V8 pass, and V5 does not rise.
- `check_taxonomy.py` fails only where `taxonomy-known.csv` says, the same list as B6's.

## The tests, written first

`test_b7_sources.py`:
- Each process the list names cites nothing in B6's core and only public sources in this batch's core. A rewrite sets its definition, and a sources row keeps the old one.
- Each changed process differs from B6's core only in its sources, its change note, and, where its row says, its definition and scope note; nothing else points to it differently. This stands in for check V3, which the approved list turns off for these processes. Scope modes `replace` and `append` are tested on a copy of B6's core.
- The count that cites nothing falls from 206 by the number of rows, and nothing else differs from B6's core but those processes and the new sources. A source already in the core is not changed.
- The release checks pass, and V5 does not rise.
- The list is refused when a row has an unknown change or scope mode, a definition on a sources row or none on a rewrite, a scope note that does not fit its mode, no source, no evidence, or a second row for one process. A source key that is unknown, a web address not in the core, a new source already in the core, a key both source lists hold, a source whose work was not read, a label that is not the core's, an ID that is not a concept, and a process that already cites a source are refused too. Every new source is used and dated, and every row has its row in `definition-review.md` and its sources in `evidence.md`. Each refusal test was seen to fail with its check removed (DSBP-DEC-0011).
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B6's test).
