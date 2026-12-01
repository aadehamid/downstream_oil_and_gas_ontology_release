# Batch B5: definitions, scope notes and public sources (applied)

Status: applied by script on top of batch B3 (DSBP-DEC-0053, decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and the approved list `../../migration/core-approved.txt`. Tests fail when a committed file differs by one byte from a fresh run. This batch's test took that comparison over from B3's (DSBP-DEC-0050). Note of 2026-11-28: batch B6 builds on this result and its script now writes those files; B6's test makes the comparison, and this batch's was retired (DSBP-DEC-0054).

## What changes

`changes.csv` has one row per concept, with the decision behind each and the evidence, by source and section. `sources.csv` lists the public sources, each with a title, publisher, version or issue date, web address and access date (check V6).

| Kind | Count | What |
|---|---|---|
| Rewrite | 6 | The six processes B3's review failed, five of them renamed: Planning, Scheduling & Optimization and Supply & Trading (level 2); Midstream & Logistics, Procurement & Supply Chain (Goods and Services) and Legal & External Affairs (level 1); and Terminal Loading (level 3), rewritten as the lifting-control work at the terminal (DSBP-DEC-0049). |
| Add | 9 | A definition for Develop Strategic Business Plan, which 1.2 lacked, and sourced definitions and scope notes for the 8 concepts B3 added. |
| Scope note | 2 | Environment, Health & Safety and Terminal Services: new scope notes, without old names or old codes. |
| Reciprocal sentence | 8 | Terminal Operations Management, Allocate Finished Products, Allocate & Release Order, Manage Credit & Risk, Finance, Refining, Pricing Strategy Management and Sales Pricing Management: one sentence naming back the concept whose new scope note names them (quality bar, point 4). |
| Sources | 2 | Coordinate Site Business Risk Management and Refinery Planning and Optimization: the private workbook replaced by public sources. |
| Exclude | 1 | Process Business Renewal Request, which 1.2 never defined and no public source names (DSBP-DEC-0052). |

On every changed concept, the private Step 3c workbook leaves as a source (DSBP-DEC-0002) and a change note names DSBP-DEC-0053 and the row's decision. Where a row records the decision behind a boundary, or work a later batch will do, it goes in an editorial note, not the scope note a reader sees. `build_candidate.py` refuses a row that breaks the rules of its kind: a definition or sources on a row that may not change them, a scope mode the kind does not allow, a missing or extra scope note, two rows for one concept, or a decision that is not a DSBP-DEC ID. The batch also declares `dsbp:accessDate` (`../../validation/README.md`), defined from ISO 690:2021.

Sources, by the evidence order of the industry-reference mode: standards and public bodies first (ISO 31000, ISO 690, the NIST Cybersecurity Framework 2.0, the EIA glossary, EPA's Greenhouse Gas Reporting Program, OSHA's recordkeeping rule), then the public filings and pages of independent companies (15 SEC filings, 3 company pages and 1 sustainability report). Regulatory Reporting rests on two federal agencies' rules, which are public bodies, the first tier. Several definitions fall short of the mode's rule, a standard or 3 or more companies for every claim, and `definition-review.md` marks point 7 open on each: Business Process Excellence and Refinery Planning and Optimization rest on two companies; Legal & External Affairs, Strategy & Business Development and Develop Strategic Business Plan on officers' titles, which show a function but not its work; Planning, Scheduling & Optimization, Supply & Trading and Procurement & Supply Chain on fewer than three companies for some claims; and Terminal Loading's four controls on its children. The independent review found that an earlier version claimed more than these sources support. The claims are trimmed, but the definitions marked open on point 7 are provisional candidates: they wait for the public sources listed in `../../BUILD-STATUS.md`, and a later batch confirms or rewrites each before release. Information Technology (applications, data and infrastructure on one company) and Sales Pricing Management (no source on the pricing work once the workbook leaves) are marked open as well. MPC's sustainability report section is cited at the address MPC publishes, whose file name is spelled `Engage_Staekholders.pdf`, as the peer research recorded it.

## What must not change

Every concept not in `changes.csv` keeps every statement (check V3), and every relationship between processes still holds (check V7).

## The tests, written first

`test_build_candidate.py`:
- On B3's core, V4 fails on the 2 missing definitions and V6 on the 8 unsourced new concepts. On this batch's core, V1 to V4 and V6 to V8 pass. V5 still fails, 1,454 times, on 1.2's namespace and editorial text, which later batches fix.
- V3 fails when a concept the batch does not list changes, and V6 when a cited source loses its access date.
- Each row writes what it says: its definition, its scope note (the only one on a replace, one more on an append), its editorial note, and each source with the title, publisher, version, issue date and access date `sources.csv` gives.
- A change row with the wrong label, for a concept B3 lacks, of an unknown kind, or that breaks the rules of its kind is refused, as are two rows for one concept, two sources with one key or web address, and an issue or access date that is not a real one. Every source is cited and every cited source is listed, and each has the facts V6 asks for.
- Every scope note this batch writes that names another process is named back in that process's scope note, unless they are parent and child. The check reads both notes from the core and matches labels the same way in each, so "Supply" inside "Supply & Trading" is not a mention; a test proves it catches a missing sentence.
- `check_taxonomy.py` fails only where `taxonomy-known.csv` says (B3's list without TX-2, the 2 missing definitions this batch adds), and a test proves the gate catches an untagged source fact.
- `definition-review.md` has a row for every row of `changes.csv`.

## Found on the way

- **The approved list shortened web addresses.** `read_approved` cut every line to its last path segment, so listing a source page such as `https://www.iso.org/standard/65694.html` would approve any IRI ending in `65694.html`. A full IRI now stays whole (`validation/test_dsbp_checks.py`, `test_an_approved_iri_approves_that_iri_only`).
- **The reasoner cannot read `xsd:date` as a range.** HermiT accepts only the OWL 2 datatype map, so `dsbp:accessDate` is an annotation property with no declared range, as check V8 showed.
- **Develop Strategic Business Plan still carries 1.2's implementation hold**, with a working trace check V5 finds. B3 made the move the hold waited for, and this batch gives it a definition. The batch that rewrites 1.2's editorial notes lifts the hold. (Note of 2026-12-01: batch B13 lifts it, DSBP-DEC-0084.)
- **Business Process Excellence rests on two companies' disclosures**, with no standard behind it, one short of the 3 the industry-reference mode asks for. Its place was decided in round 2 (DSBP-DEC-0017); a third source is open in the definition review.
- **Rows that only add a sentence keep 1.2's text around it.** Eight concepts' retained scope notes still carry 1.2's codes, old names or jargon, so the definition review fails points 4 and 5 on them until the batch that rewrites 1.2's editorial text. Two of them, Allocate & Release Order and Manage Credit & Risk, cite only APQC, a crosswalk.
- **Four changed concepts keep 1.2 definitions with no public source**: Environment, Health & Safety; Terminal Services; Finance; Refining. They cited only the workbook. Their definitions are unchanged, so V6 does not test them, but the definition review marks point 7 open until a batch sources 1.2's unchanged definitions.
