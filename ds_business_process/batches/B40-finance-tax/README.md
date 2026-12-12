# Batch B40: the finance and tax additions (balance sweep batch C5)

This batch adds the six finance and tax processes the owner approved on the additions card, links the transaction-tax processes to the new enterprise tax process, and fixes the wording that the additions make stale.

Status: applied to the working core, DSBP-DEC-0115 (decided, delegated under DSBP-DEC-0040, after two review rounds and a quick check; the placement of File Energy Statistics Reports decided by the owner on 2026-12-02). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B43 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B43's (DSBP-DEC-0050). (Note of 2026-12-02: batch B47's test takes the release files over, DSBP-DEC-0127; this batch's script still builds the core B47 builds on.) (Note of 2026-12-02: the batch was built and reviewed on batch B28; on integration it was chained on B43, the last core batch before it in merge order, so the figures below are on B43's core of 592 processes.)

## Why

The balance sweep (2026-12-02) found Finance lean where the law makes the work mandatory: corporate reporting and internal control, treasury and enterprise tax had no process, though SEC Rules 13a-1, 13a-13 and 13a-15, Regulation S-K Item 303 and the IRS's forms require them of every refiner that reports to the SEC. The owner chose "Add the 29 ready ones now" on the additions card (2026-12-02 02:19 UTC). Six of the 29 are Finance's: rows 4 to 8 and 10 of the sweep's combined table (`wave1/balance/COMBINED.md`, section 2). Row 9, Plan Capital Spending, is "near" (three quotes for the sustaining and growth split are still owed) and is not built.

## What is added

The core grows from 592 processes to 598. Each new process has a label, a definition, a scope note, a parent, a level, its neutral ID as its one notation, its parent's scheme, the change note "Added by batch B40 under DSBP-DEC-0115." and the public sources its definition rests on. The IDs come from the range the integrator reserved for this batch, DSBP-P-000770 to DSBP-P-000779, in the order of `expected-changes.csv`, so that core batches built in parallel never mint the same ID.

| ID | Label | Parent | Level | Sweep key and row | Evidence |
|---|---|---|---|---|---|
| DSBP-P-000770 | Manage Treasury, Liquidity and Debt | Finance (DSBP-P-000679) | 2 | E-F1, row 4 | Regulation S-K Item 303(b)(1); eight refiners' releases and reports |
| DSBP-P-000771 | Report Financial Results and Maintain Internal Control | Finance | 2 | E-F2, row 5 | 17 CFR 240.13a-1, 13a-13, 13a-15 |
| DSBP-P-000772 | Manage Enterprise Taxes | Finance | 2 | E-F3, row 6 | IRS Forms 1120, 720 and 637, the employment taxes page; seven refiners on sales and excise taxes |
| DSBP-P-000773 | Manage Fuel Excise Taxes and Registrations | Manage Enterprise Taxes | 3 | E-F3a, row 7 | IRS Form 637 (Rev. December 2025), 26 U.S.C. 4081, IRS Form 720 |
| DSBP-P-000774 | File Energy Statistics Reports | Finance | 2 | E-R1, row 10 | Form EIA-810 instructions. The working scope was widened on 2026-12-08 by [B183](../B183-finance-energy-statistics/README.md). |
| DSBP-P-000775 | Measure Financial Performance Against Plan | Financial Planning and Performance Management (DSBP-P-000687) | 3 | E-F4a, row 8 | Six refiners' segment notes |

`evidence.md` quotes each passage, term by term. Three sources are new to the core (`sources.csv`): Form 637, 26 U.S.C. 4081 and the EIA-810 instructions, each opened on 2026-12-02. The rest were quoted by batch B7 (parts 7, 12, 14, 15 and 16) for Finance's own definition, which these processes split up; no 10-K passage was read on a third-party mirror.

Where the drafts went beyond the passages, the definitions were narrowed: "close the books" and "explain the variances" had no passage and left; "each month" is an example, since three of the six refiners name it, and so is "personnel", which two name beside the capital and other resources that the rest allocate; File Energy Statistics Reports covers refinery reports only, as the stand-in asked, and names the pipeline report in its scope note as an example that joins when its own form is read.

## The stand-in's calls applied (decision pack 7)

- **X-1.** The tax process is "Manage Enterprise Taxes", not "Manage Taxes", which is DSBP-P-000329's label (transaction-tax accounting in Supply & Trading). Motor fuel excise sits under it (row 7); commercial gap G6 under DSBP-P-000344 is not built.
- **Part 9, E-Q1.** File Energy Statistics Reports is an L2 under Finance, not an L3 under a new grouping, and Finance's definition gains the clause "and file the statistical reports on its refinery operations that energy agencies require", citing the EIA-810 instructions. Part 9 calls the placement the owner's, with this recommendation, and says the parent follows the owner's additions answer; this batch follows the recommendation, and the owner chose it on a card in this batch's thread (2026-12-02, "Under Finance, as its own L2"). Had the owner picked another parent, the row's parent and level would have changed, and Finance would have lost its definition clause, its scope-note sentence on this process and its citation of the EIA-810 instructions, with the tests that hold them.
- **2026-12-08 update to E-Q1.** DSBP-DEC-0315 keeps the Level 2 placement and widens the working definition and citations. B40 tests retain the original decision and replay. [Current definition checks](../B183-finance-energy-statistics/README.md)
- **Part 9, wording fix.** The three texts Part 9 names no longer name "EHS & Government Reporting", which no process is called: Enabling Functions (DSBP-P-000677, definition: now "Environment, Health & Safety", the label of DSBP-P-000678), Forecast Renewables (DSBP-P-000234, scope note) and Regulatory & Compliance (DSBP-P-000339, scope note), which now name Regulatory Reporting for environmental, health and safety reports and Finance for financial and tax filings.

## Links and the other wording changes (trims card, T28)

- **H-6, option A.** The six transaction-tax processes stay where they are and are related, with `skos:related` both ways, to Manage Enterprise Taxes: Manage Taxes (DSBP-P-000329), Manage Tax Compliance (DSBP-P-000344), Maintain Tax Master Data (DSBP-P-000600), Determine Invoice Taxability (DSBP-P-000636), Reconcile And Report Indirect Tax (DSBP-P-000655) and Determine Taxability for Reporting (DSBP-P-000656). These are the core's only `skos:related` links. A `skos:related` link is not one of the baseline facts' predicates, so check V2 asks no canonical fact for it.
- **H-9.** Operational Accounting (DSBP-P-000632) loses its unsourced definition ("the ledger like capability leveraged by the users") and takes the words Finance's definition already gives this work, on the passages of B7 part 14 (Marathon Petroleum, Valero, Phillips 66, Sunoco). Its scope note gains its boundaries with the new processes.
- Finance's scope note gains the boundaries of its two new tax and reporting processes.
- Finance's definition gains two sets of words its new children need, so that it contains their work (review round 1): "register for" the excise taxes (Form 637) and "disclosure controls and procedures" beside internal control (17 CFR 240.13a-15(a), already cited).
- Regulatory & Compliance's scope note gave tax returns two owners once its filings went to Finance; both mentions of "the enterprise Tax function" there now name Finance and Manage Enterprise Taxes (review round 1).

Each changed process gets the change note "Revised by batch B40 under DSBP-DEC-0115.". `wording.csv` holds each change, with its reason; `links.csv` holds the links.

## What stays

- The maps and the removals list are B43's: no baseline process changes its ID or status, and the new processes have no baseline row.
- Row 9, Plan Capital Spending, waits for its three quotes.
- Other texts still name "EHS & Government Reporting"; decision pack 7 names only three, and two of the others are scope notes that batches C1 and C7 also change. They are left for the integrator: DSBP-P-000225 (scopeNote), DSBP-P-000228 (scopeNote), DSBP-P-000258 (scopeNote), DSBP-P-000303 (editorialNote), DSBP-P-000303 (scopeNote), DSBP-P-000324 (scopeNote), DSBP-P-000345 (scopeNote), DSBP-P-000395 (scopeNote), DSBP-P-000396 (scopeNote) and DSBP-P-000677 (editorialNote). The test lists them from the data.
- Enabling Functions' definition still lists 1.2's function names ("Supply Chain Management", "Shared Services", "Process Excellence & IT", "Legal & Corporate Communications"), which the round 2 renames (DSBP-DEC-0012 to 0030) changed. That is a wording fix outside this batch's scope, also left for the integrator.
- Regulatory & Compliance's scope note no longer names an owner of enterprise tax policy, which no definition holds; whether a process sets tax policy is left for the integrator. Batch B7's precedent, not a decision, lets 26 U.S.C. 4081 be read on Cornell LII; it supports only an example.
- Several transaction-tax texts other than Regulatory & Compliance's still say "the enterprise Tax function"; the links now point to the process that does that work.

## For the integrator

- The batch chains on B28 by one line, `BELOW = _load(...)` in `build_candidate.py`. Re-chained on a later core batch (C1 to C4), its lists apply unchanged: the IDs are reserved, a substitution needs only its text to occur once, and the scope-note appends and links touch no text another batch writes.
- Boundary pointers: none of the six scope notes points at a C1 or C2 process.
- The figures above (556 to 562) are on B28's core; on a re-chained core the test computes them from the core below. (Note of 2026-12-02: chained on B43 on integration, the batch's lists applied unchanged, and the figures above are now B43's core, 592 to 598.)

## Tests

`test_b40_finance_tax.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- The six ready rows are added, and only they; each has its parent, level, label, definition, scope note, notation, scheme, change note and sourced definition. The IDs are the reserved range's first six; an ID already used, or more additions than the range holds, is refused.
- The tax process's label, Finance's new clause and source, the links (both ways, and no others), Operational Accounting's wording, the three fixed texts, and the remaining mentions listed in this README.
- Nothing else changes: the subjects that differ from B43's core are exactly the batch's, and the approved list is B43's plus them.
- Refusals, each with a tamper test: an unknown parent, a wrong level, a label another concept has, an unknown source key, a row with no source, a wording row whose label or text does not match, a changed definition with no source, and a new source the core already holds.
- Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and `check_taxonomy.py` fails on the core exactly where it fails on B28's, as B28's `taxonomy-known.csv` lists.
- The README, the decision row and BUILD-STATUS record the batch; the release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test through `batch_suite.py tests`. (Note of 2026-12-02: batch B47's test compares the release files now, DSBP-DEC-0127.)
