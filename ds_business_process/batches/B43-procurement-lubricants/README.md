# Batch B43: four new processes for Procurement and for Lubricants & Specialties

This batch adds four processes that the balance sweep found missing from two areas with no children: Procurement & Supply Chain (Goods and Services) and Lubricants & Specialties. It is batch C10 of the sweep's plan (`wave1/balance/COMBINED.md` in the project files, section 2, rows 30 to 39).

Status: applied to the working core, DSBP-DEC-0118 (proposed, delegated under DSBP-DEC-0040), pending the independent review. `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B28 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B28's (DSBP-DEC-0050).

## Why

The owner chose "Add the 29 ready ones now" on the additions card of 2026-12-02 (question: "Add the missing processes across trading, finance, HR, IT, logistics and retail?"). The card's consequence says the 29 build in batches and that "The 15 near ones join as each gets one more source; insurance waits for any evidence."

Of C10's ten rows, two were ready: row 33, License Engine Oils to Industry Marks, and row 36, Source and Contract Goods and Services. Row 33's drafted parent is row 32, which was near. This batch re-read the sources on 2026-12-02 and brought rows 32 and 37 to three companies each, read on the companies' own sites, so they join under the card's consequence. The integrator thread agreed to both on 2026-12-02, and said to hold row 33 rather than give it another parent if row 32 had not reached its sources.

## What changes

| New ID | Process | Parent | Level | Sweep row | Evidence |
|---|---|---|---|---|---|
| DSBP-P-000820 | Market and Distribute Lubricants and Specialties | DSBP-P-000712 Lubricants & Specialties | 2 | 32 (E-LS3) | HF Sinclair, Chevron, Phillips 66; API for the licence clause |
| DSBP-P-000821 | License Engine Oils to Industry Marks | DSBP-P-000820 | 3 | 33 (E-LS3a) | API, a standards body (tier 1) |
| DSBP-P-000822 | Source and Contract Goods and Services | DSBP-P-000686 Procurement & Supply Chain (Goods and Services) | 2 | 36 (E-P1) | Valero, Phillips 66, Marathon Petroleum, HF Sinclair |
| DSBP-P-000823 | Manage Suppliers and Contractors | DSBP-P-000686 | 2 | 37 (E-P2) | Phillips 66, Marathon Petroleum, HF Sinclair |

The list is declarative: `expected-changes.csv` holds each row's label, parent, level, definition, scope note and sources, and `sources.csv` holds the six sources the core did not yet hold. Each new process takes the next neutral ID of the range the integrator reserved for this batch, DSBP-P-000820 to 000834 (the integrator's ID ranges of 2026-12-02), in the file's order, as its IRI and its one notation (DSBP-DEC-0031, DSBP-DEC-0048). Parallel core batches each hold their own range, so the IDs stay the same when the integrator re-chains this batch after others. Re-chaining changes one line of `build_candidate.py`, `PREVIOUS`.

Each new process carries its label, definition, scope note, parent, level, the parent's scheme, its notation, the change note "Added by batch B43 under DSBP-DEC-0118." and its sources. The approved list gains the four IDs and the six new source records. Nothing else in the core changes: no label, definition or scope note of an existing process. The parents' scope notes already name this work: 000686's names "supplier selection and contracting" and "supplier performance and risk", and 000712's names "their marketing and delivery". The maps and the removals list are B28's, since a new process has no baseline row. The core now has 560 processes.

The script refuses a parent that is neither in the core nor an earlier row, a level that is not the parent's plus one, a label another concept already has, a key used twice, more rows than the range holds, an ID the core already uses, a row with no source, and a source with no record in the core and no row in `sources.csv`, or a row with a blank title, publisher, version or access date.

## Evidence

`evidence.csv` holds 24 passages, each read word for word on 2026-12-02 from the page it cites, opened with a fetch of the whole page on the company's or the body's own site. Company words count only when read there (the owner's card of 2026-12-02 on company words).

- **Source and Contract Goods and Services.** Valero's supplier page ("contracts with suppliers of almost everything from chemicals and catalysts to equipment, maintenance materials and on-site/off-site services"), Phillips 66's supplier diversity page (it buys "materials and services"; "Suppliers are chosen first on their ability to meet the needs of our business"), Marathon Petroleum's supply chain site ("category management, sourcing, and contracting strategies"; "total cost of ownership") and an HF Sinclair posting on its own careers site (supplier identification, evaluation, negotiation, selection and "procurement agreements"). Marathon Petroleum's contact page links to its supply chain site, which is how the site was confirmed as the company's own.
- **Manage Suppliers and Contractors.** Qualification against requirements such as safety and financial standing: Phillips 66's supplier criteria, Marathon Petroleum's supplier expectations, and the HF Sinclair posting ("supplier qualification and performance audits"). Developing the supplier base: Phillips 66, Marathon Petroleum and HF Sinclair. Reviewing supplier performance and holding suppliers to their contracts are named by only HF Sinclair and Marathon Petroleum among the pages read, so the definition does not claim them; the parent's scope note keeps "supplier performance and risk". A third company would let a later batch add them.
- **Market and Distribute Lubricants and Specialties.** HF Sinclair's third-quarter 2026 earnings release, on its investor site (marketing operations that "distribute products to both retail and wholesale outlets through a global sales network"), Chevron's Netherlands page (lubricants sold "directly to consumer, commercial and industrial customers and through authorized distributors") and a Phillips 66 Lubricants release on its own site (products sold "exclusively through Phillips 66 Lubricants distributors"). The licence clause rests on API's page for its Engine Oil Licensing and Certification System.
- **License Engine Oils to Industry Marks.** API's page: the program "authorizes engine oil marketers that meet specified requirements to use the API Engine Oil Quality Marks", its requirements are in API 1509, and licensed oils are "purchased in the marketplace and tested". API 1509 itself was not opened; the page describes it.

Limits: the HF Sinclair posting is dated 2026-11-11 and may be taken down; a copy of the posting as read, every section word for word but the company boilerplate at its end, is saved in the project files (`wave1/balance/c10/saved/`). The Chevron passage describes its Netherlands business, which is one of its lubricants marketing businesses. The Phillips 66 release is from 2022. No ISO text and no APQC element was used, and no 10-K text read on a mirror.

## Rows of C10 this batch leaves

| Sweep row | Process | Why it waits |
|---|---|---|
| 30 | Manufacture Base Oils | Near: its 10-K passages (batch B5) need re-quoting on sec.gov or the companies' own sites |
| 31 | Blend and Package Finished Lubricants and Specialties | Near: the same |
| 34 | Produce and Sell Refinery Petrochemicals | Near; and the stand-in's decision pack 7 (E-Q5) recommends no Petrochemicals L2 for refinery petrochemicals, which is the owner's call |
| 35 | Operate Chemical Plants and Joint Ventures | Near: its 10-K passages need re-quoting |
| 38 | Manage Insurance and Risk Transfer | Held: no evidence read yet |
| 39 | Evaluate and Execute Acquisitions and Divestitures | Near: a third company to quote |

## Boundaries

- Source and Contract Goods and Services does not buy or sell crude oil, feedstocks or refined products, which belongs to Supply & Trading (DSBP-DEC-0012). Sweep row 1, Source and Contract Crude and Feedstock, is batch C4's.
- Manage Suppliers and Contractors leaves contractor safety under the process safety management standard to Environment, Health & Safety. Pointer for the integrator: when batch C1's process safety processes land, its scope note can name the contractor process there.
- Market and Distribute Lubricants and Specialties leaves fuels marketing to Commercial & Marketing.

## Tests

`test_b43_procurement_lubricants.py`, written and committed before the build (DSBP-DEC-0011):
- Each row becomes one process with the next IDs of the reserved range, in order, with its label, definition, scope note, parent, level, scheme, notation, change note and sources; each cited source has a complete record.
- An unknown parent, a later row as parent, a wrong level, a label in use, a key used twice, a full range, an ID in use, a row with no source, a source with no record and no row, and a source row with a blank field are each refused.
- The core is B28's plus the new processes and source records; the approved list gains exactly their IDs and addresses; the maps and the removals list are B28's.
- Checks V2 to V4, V6 and V7 pass, V5 stays at 3, and check V3 fails when an ID is taken off the approved list; the taxonomy gate holds with B28's list.
- The evidence rule: every row rests on a tier-1 source or three companies; every passage comes from a source its row cites, and every cited source has a passage; every company passage was read on the company's own domain.
- The README, the decision row, BUILD-STATUS and B28's dated note record the batch.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test.
