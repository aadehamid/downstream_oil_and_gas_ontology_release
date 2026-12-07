# Batch B43: four new processes for Procurement and for Lubricants & Specialties

This batch adds four processes that the balance sweep found missing from two areas with no children: Procurement & Supply Chain (Goods and Services) and Lubricants & Specialties. It is batch C10 of the sweep's plan (`wave1/balance/COMBINED.md` in the project files, section 2, rows 30 to 39).

Status: applied to the working core, DSBP-DEC-0118 (decided, delegated under DSBP-DEC-0040, after the independent review approved it at 7cce115). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B41 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B41's (DSBP-DEC-0050). (Note of 2026-12-02: batch B40's test takes the release files over, DSBP-DEC-0115; this batch's script still builds the core B40 builds on.) (Note of 2026-12-02: the batch was built and reviewed on batch B28; on integration it was chained on B41, the last core batch before it in merge order.)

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

Each new process carries its label, definition, scope note (and for Manage Suppliers and Contractors an editorial note), parent, level, the parent's scheme, its notation, the change note "Added by batch B43 under DSBP-DEC-0118." and its sources. The approved list gains the four IDs and the six new source records. Nothing else in the core changes: no label, definition or scope note of an existing process. The parents' scope notes already name this work: 000686's names "supplier selection and contracting" and "supplier performance and risk", and 000712's names "their marketing and delivery". The maps and the removals list are B41's, since a new process has no baseline row. The core now has 592 processes (560 on B28's core, which the batch was built on).

The script refuses a parent that is neither in the core nor an earlier row, a level that is not the parent's plus one, a label another concept already has, a key used twice, more rows than the range holds, an ID the core already uses, a row with no source, and a source with no record in the core and no row in `sources.csv`, or a row with a blank title, publisher, version or access date.

## Evidence

`evidence.csv` holds 35 passages, each read word for word on 2026-12-02 from the page it cites, opened with a fetch of the whole page on the company's or the body's own site. Company words count only when read there (the owner's card of 2026-12-02 on company words). Each row of `expected-changes.csv` lists its clauses, and each passage names the clauses it supports, so the rule is checked clause by clause: every clause rests on API, a standards body, or on three companies. Passages marked `not-claimed` hold work that fewer than three of the companies read name; the definitions leave that work out.

| Clause | What it says | Basis |
|---|---|---|
| E-LS3/sell | sells lubricants and specialty products to customers, directly or through distributors | HF Sinclair's third-quarter 2026 earnings release on its investor site ("marketing operations, which distribute products to both retail and wholesale outlets through a global sales network"), Chevron's Netherlands page ("directly to consumer, commercial and industrial customers and through authorized distributors"), a Phillips 66 Lubricants release on its own site ("available exclusively through Phillips 66 Lubricants distributors") |
| E-LS3/licence, E-LS3a/licence | keeps the engine oil licences its labels claim | API's page for its Engine Oil Licensing and Certification System: it "authorizes engine oil marketers that meet specified requirements to use the API Engine Oil Quality Marks" |
| E-LS3a/sampling | answers the program's testing of oils bought in the market | API: licensed oils "are purchased in the marketplace and tested"; API "will work with the licensee to evaluate the nonconformity and take appropriate corrective action" |
| E-LS3a/requirements | meets the performance requirements and the rules for using the marks | API: API 1509 "describes the program’s performance requirements ... shows how the marks are to be used" |
| E-LS3a/roles | who sets the requirements and who runs the program | API: the requirements and test methods "are established by vehicle and engine manufacturers and technical societies and trade associations"; the program "is backed by a monitoring and enforcement program" |
| E-P1/select | selects suppliers | Phillips 66 ("Suppliers are chosen first on their ability to meet the needs of our business."), Marathon Petroleum's supply chain site ("sourcing, and contracting strategies"; "seeks to work with Suppliers that have the following values, qualities, and capabilities"), an HF Sinclair posting on its own careers site ("supplier identification, sourcing, evaluation, negotiation, selection") |
| E-P1/contract | agrees contracts with them | Valero ("contracts with suppliers"), Marathon Petroleum ("sourcing, and contracting strategies"), HF Sinclair ("Prepare, negotiate, and manage procurement agreements") |
| E-P1/goods-services | for the goods and services the business uses | Valero, Phillips 66 ("buy materials and services"), Marathon Petroleum ("goods and services being provided") |
| E-P1/needs | so that the business's needs are met | Phillips 66 ("meet the needs of our business"), Marathon Petroleum ("understand business needs"), HF Sinclair ("Understands business requirements") |
| E-P2/qualify | qualifies suppliers against the business's requirements | Phillips 66 ("All suppliers must meet the following criteria:"), Marathon Petroleum ("seeks to work with Suppliers that have the following values, qualities, and capabilities"), HF Sinclair ("supplier qualification") |
| E-P2/safety | such as safety | Phillips 66 ("Outstanding Safety Rating"), Marathon Petroleum ("Possess robust safety programs"), HF Sinclair ("criteria including safety") |
| E-P2/contractors | contractors as well as suppliers | Marathon Petroleum ("vendors, consultants, and contractors (collectively, “Suppliers”)"), Phillips 66 ("contractor selection"), HF Sinclair ("track contractor performance") |

At B43, fewer than three of the companies read named each of the following: reviewing supplier performance (HF Sinclair; Marathon Petroleum's passage honours suppliers at an annual awards event, which is recognition rather than a review), holding suppliers to their contracts (HF Sinclair, Marathon Petroleum), financial standing (Phillips 66, Marathon Petroleum) and developing a diverse supplier base (Phillips 66, Marathon Petroleum). At that point, the parent's scope note mentioned supplier performance and risk. The child covered qualification. DSBP-DEC-0220 adds monitoring during supply on three operator records. DSBP-DEC-0224 clarifies how the scope relates to site and contractor process safety. The category management of the sweep's draft is left to the parent's scope note, which already names it.

What the definitions take from their parents rather than from this batch's passages: the examples of goods and services in Source and Contract Goods and Services (chemicals, catalysts, equipment, maintenance materials and contracted services) are the parent 000686's, and Valero's page names them all; the label Market and Distribute Lubricants and Specialties keeps the sweep's word "Distribute", which the parent 000712's definition ("sell and deliver them") covers on its own sources. Clause E-LS3/sell rests on a looser reading than the others: each of its three passages describes selling through a channel, but "directly" is Chevron's word only, "through distributors" is Chevron's and Phillips 66's (HF Sinclair sells "through a global sales network"), and "specialty products" is HF Sinclair's and Chevron's (the Phillips 66 passages name lubricants and base oils); the parent 000712's scope note already holds specialty products and their marketing.

Limits:
- The HF Sinclair posting is dated 2026-11-11 and may be taken down. A copy of the posting as read, every section word for word but the company boilerplate at its end, is saved in the project files (`wave1/balance/c10/saved/`).
- Marathon Petroleum's supply chain site calls itself "Marathon Supply Chain". It was confirmed as the company's own because the company's contact page (https://www.marathonpetroleum.com/About/Contact-Us/, opened 2026-12-02) links to it under "Supplier Relations". The independent reviewer could not open that contact page from its container.
- The Chevron passage describes its Netherlands business, one of its lubricants marketing businesses; the page as served on 2026-12-02 reads "Chevron Netherlands B.V. Markets lubricants", with a capital M, and the passage keeps it. The Phillips 66 release is from 2022.
- The Valero and Phillips 66 supplier pages were read again on 2026-12-02; their records in the core keep the access date of batch B5's read, 2026-11-24, since this batch changes no existing record.
- API 1509 itself was not opened; API's page describes it. No ISO text and no APQC element was used, and no 10-K text read on a mirror.
- Market and Distribute Lubricants and Specialties has one child so far, the licence process. Its other work, such as distributor management, has no level 3 process yet; that is for a later batch.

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
- Manage Suppliers and Contractors checks a supplier's or contractor's safety as part of qualifying it. Controlling contractors' safety while they work on a site belongs to that site's safety processes, such as Manage Safety (Materials, Staff, Contractor) (DSBP-P-000396) at terminals, and to Environment, Health & Safety. Pointer for the integrator: when batch C1's process safety processes land, the scope note can name its contractor process there. (Note of 2026-12-02: on integration, the scope note names Manage Contractor Process Safety, DSBP-P-000721, which evaluates a contractor's safety performance and programs when selecting it for work on or next to a covered process.) Second pointer: 000396's scope note holds "contractor safety qualification, induction, and work control", so qualifying contractors on safety at terminals sits in both 000396 and this process; the integrator may narrow 000396's note to induction and work control.
- Market and Distribute Lubricants and Specialties leaves fuels marketing to Commercial & Marketing.

## Tests

`test_b43_procurement_lubricants.py`, written and committed before the build (DSBP-DEC-0011):
- Each row becomes one process with the next IDs of the reserved range, in order, with its label, definition, scope note, parent, level, scheme, notation, change note and sources; each cited source has a complete record.
- An unknown parent, a later row as parent, a wrong level, a label in use, a key used twice, a full range, an ID in use, a row with no source, a source with no record and no row, and a source row with a blank field are each refused.
- The core is B41's plus the new processes and source records; the approved list gains exactly their IDs and addresses; the maps and the removals list are B41's.
- Checks V2 to V4, V6 and V7 pass, V5 stays at 3, and check V3 fails when an ID is taken off the approved list; the taxonomy gate holds with B28's list.
- The evidence rule, clause by clause: every clause rests on a tier-1 source or three companies, and a clause on two fails; every passage names a clause its row lists or is marked not claimed, comes from a source its row cites, and every cited source has a passage; every company passage was read on the company's own domain; no new label, definition or note names a company or brand.
- The README, the decision row, BUILD-STATUS and B41's dated notes record the batch.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test. (Note of 2026-12-02: batch B40's test compares the release files now, DSBP-DEC-0115.)

DSBP-DEC-0220 later adds continuing supplier and contractor performance monitoring using three operator records. [Supplier performance evidence](../../research/module-coverage-review.md#goods-and-services-supplier-performance)
