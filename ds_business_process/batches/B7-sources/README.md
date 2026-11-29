# Batch B7: public sources for processes that cite none (parts 1 to 3 applied, part 4 proposed)

Status: applied by script on top of batch B6. Part 1 is DSBP-DEC-0062 (decided, delegated under DSBP-DEC-0040); part 2 is DSBP-DEC-0063 (decided, delegated under DSBP-DEC-0040); part 3 is DSBP-DEC-0064 (decided, delegated under DSBP-DEC-0040); part 4 is DSBP-DEC-0065 (proposed). `build_candidate.py --out --map-out --approved-out` writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`. This batch's test took the byte comparison over from B6's (DSBP-DEC-0050).

## Why

After batch B6, 206 of the 709 processes cite no source: they cited only the private workbook, or nothing even in 1.2. A reference term needs a standard, or 3 or more independent companies, behind it (DSBP-DEC-0002). This batch gives such processes their public sources, a few areas at a time. Part 1 covers 11 of the 13 Midstream & Logistics processes that cited none. Part 2 adds Schedule and Operate Pipeline Movements, from three carriers' FERC tariffs (the published rules under which a pipeline takes and schedules shipments), and one of the five refinery turnaround processes, its scope, from refiners' annual reports. A turnaround is a planned shutdown of refinery units for inspection and repair. Manage Marine Fleet Availability and the other four turnaround processes wait: the sources read so far name their work at fewer than three companies (fitting a turnaround into the supply plan, following it against its plan, restarting the units, and reviewing its cost against plan; the companies' accounting for turnaround costs is a finance task, not this one). Part 3 adds two Supply & Trading processes from the regulators that run each program: managing compliance credits, from the EPA (the Renewable Fuel Standard's RINs) and the California Air Resources Board (its low carbon fuel standard), and managing a clean-fuel production tax credit, from the IRS (the Section 45Z credit). A RIN is the credit number generated with a batch of renewable fuel; refiners and importers retire RINs to show they met their yearly obligation. Part 4 adds one Supply & Trading grouping from seven refiners' annual reports: supplying the refineries with crude oil and other feedstocks, the crude oil bought under term contracts and on the spot market and delivered by pipeline, ship, barge, rail or truck. Two other groupings wait. Products Distribution Management: the reports describe moving products, which belongs to Midstream & Logistics, and none of the passages read names the commercial side this grouping holds. Confirmations & Risk Management: the passages read name hedging and credit control, but none names confirming trades, which its narrower process Confirmations Management does.

## What a row does

`changes.csv` has one row per process, with its evidence: which source names what.

| Change | Count | What the batch does |
|---|---|---|
| sources | 0 | Cites the sources and keeps the definition, since the sources say what it says. No row of this batch is of this kind. |
| rewrite | 16 | Also sets a new definition. The sources support a narrower or plainer wording, and a term that fewer than three companies name becomes an example or leaves (other hydrocarbons, shippers and affiliated shippers on pipelines; customers at terminals and storage; blending at terminals; towboats and barges as the only kind of vessel, and refiners as the customers; billing marine fees; allocating and tracking storage capacity; excess storage charges; running pipeline movements beyond the schedule; a turnaround's estimated cost and its effect on throughput, yields, supply and margin; integrity checks on bought credits; for crude and feedstock supply, planning, organizing, coordinating and controlling, processing at the refinery, and optimizing the crude slate). |

A row's sources are keys of this batch's `sources.csv` (new to the core: the annual reports of Delek Logistics, Kirby, Martin Midstream, CVR Energy and Delek US, the FERC tariffs of Colonial, Sunoco and Valero Partners Lucas, and the EPA's, the California Air Resources Board's and the IRS's pages on the credit programs), keys of B5's `sources.csv` (annual reports already in the core), or the web address of a source already in the core whose work was read. A source already in the core is cited as it is and never changed. A key may be in one of the two lists only.

The word-for-word passages behind each row's evidence are in `evidence.md`, quoted from each report, tariff or regulator's page; the words find each passage with a text search. `definition-review.md` tests each changed definition against the ontology skill's quality bar.

## What this does not do

It leaves 190 processes without a source. About 160 of them are planning-cycle steps named after one company's own tools and meetings; what happens to those waits for the owner's choice. The other 30 are in parts to come: the top-level areas, Marketing, the rest of Supply & Trading (among them Trading Management, Confirmations & Risk Management, Products Distribution Management and Manage Environmental Credits and Clean-Fuel Incentives), Manage Marine Fleet Availability, four turnaround processes, refinery planning and scheduling, and demand forecasting. Five labels no longer match their definitions: Measure Pipeline Throughput and Bill Transportation (no source names measuring), Account for Terminal Throughput and Bill Services (no source names the accounting), Manage Marine Service Agreements and Billing (fewer than three name the billing), Schedule and Operate Pipeline Movements (none names operating beyond the schedule) and Define Turnaround Scope and Business Impacts (fewer than three state the impacts); they wait for the batch that reviews labels.

## Result

- 246 of the 709 processes now cite at least one source that meets every point of check V6. 273 still cite only APQC, a hub, an unverified source or a not-found source. 190 cite nothing.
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
