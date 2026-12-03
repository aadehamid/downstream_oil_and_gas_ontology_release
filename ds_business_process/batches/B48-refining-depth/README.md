# Batch B48: the refining depth the owner approved, hydrocarbon accounting and inspection

Status: applied to the working core, DSBP-DEC-0128 (decided). The independent review approved it in round 2, after one fix commit answered round 1's four blocking findings. `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B47 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B47's (DSBP-DEC-0050). (Note of 2026-12-02: batch B49's test takes the release files over, DSBP-DEC-0129; this batch's script still builds the core B49 builds on.) (Note of 2026-12-02: the batch was built and reviewed on batch B37, whose test it took the comparison from; on integration it was chained on B47, the last core batch before it, so the figures below are on B47's core.)

## Why

An outside industry review of 2026-12-02 found Refining thin. It had no process for hydrocarbon loss and yield accounting, and none for risk-based inspection and corrosion work beyond the process safety set of batch B36. The coordinator put the gap to the owner as the third of five calls: "add processes for hydrocarbon loss, yield accounting, and inspection and corrosion?" The owner answered "All as recommended" (project chat, 2026-12-02, 17:44 UTC). Adding processes is restructuring, so that answer is the approval this batch needs. The triage of the review is kept in the project's working files, outside this repository.

## What changes

The core gains 6 processes. Parallel batches build at the same time, so the IDs are not the next free ones: the integrator gave this batch the block DSBP-P-000840 to DSBP-P-000859, and each row of `expected-changes.csv` names its own ID. The script refuses an ID outside the block, one two rows share, and one the core or the migration map already holds.

| Working key | Neutral ID | Label | Parent | Level |
|---|---|---|---|---|
| H-BAL | DSBP-P-000840 | Reconcile Refinery Material Balance | DSBP-P-000217 | 5 |
| H-YIELD | DSBP-P-000841 | Account for Refinery Yields | DSBP-P-000217 | 5 |
| H-LOSS | DSBP-P-000842 | Control Refinery Hydrocarbon Losses | DSBP-P-000217 | 5 |
| I-RBI | DSBP-P-000843 | Plan Risk-Based Inspection | DSBP-P-000739 | 4 |
| I-INSP | DSBP-P-000844 | Inspect and Test Process Equipment | DSBP-P-000739 | 4 |
| I-DMR | DSBP-P-000845 | Review Damage Mechanisms | DSBP-P-000739 | 4 |

Each new process is a `skos:Concept` in its parent's scheme, with its label, its definition, its scope note, its neutral ID as its one notation (DSBP-DEC-0048), its level as `dsbp:taxonomyLevel`, one `skos:broader` link to its parent, the change note "Added by batch B48 under DSBP-DEC-0128." and a `dcterms:source` for each source its rows of `evidence.csv` name. A new process has no baseline concept, so the migration, term, source and fact maps and the removals list are the core below's. The approved list for check V3 gains the 6 new IDs and the 9 new source records; the 7 existing processes below were on it already.

### Where they sit, and why there

The parents already name this work, so the new processes detail it and nothing moves:

- Perform Production Accounting (DSBP-P-000217, level 4) already "reconciles ... unit charges and yields, blending, shipments, fuel and loss ... into an accounted material balance", and its alternative labels are "Production and Yield Accounting" and "Refinery Material Balance". Its three children split that work into the balance, the yields and the losses. Its own definition and notes keep every word.
- Manage Equipment Reliability and Maintenance (DSBP-P-000739, level 3, batch B37) already plans and carries out "the inspection of process equipment". Its three children are the inspection plan, the inspections themselves and the review of the damage mechanisms that drive both. The maintenance stays in the parent.

No process is merged, renamed or reworded, so there is no fidelity table: the no-dilution rule has nothing to check here beyond the test that each existing process gains one scope note and one change note only.

## The research files

- `expected-changes.csv`: one row per new process, in batch B3's columns with the `neutral_id` column added, its decision cell naming the owner's approval.
- `evidence.csv` holds 34 rows in all. Each passage is quoted word for word, from a saved copy of the page fetched on 2026-12-02, or, for 7 rows (the EIA glossary's refinery yield, EIA's inputs and outputs page, API RP 580's item on reassessment and California's (e)(3)(C), (k)(3) and (k)(6)), from the live page read in pieces of up to 125 characters and joined in order, as the `read_via` cell says. The KPI thread's row WJ34 quotes the same Energy Institute passage; its row WE49 quotes the first sentence of EIA's glossary entry for processing gain, a different page that agrees with these. 29 CFR 1910.119's passages are from the saved eCFR text in the project's working files (`reviews/B31/sources/`).
- `sources.csv` lists the 9 sources new to the core: EIA's table definitions for refinery net production and its glossary entry for refinery yield; California's refinery process safety rule, Title 8 section 5189.1; 40 CFR 68.73, EPA's mechanical integrity rule; OSHA's refinery national emphasis program, CPL 03-00-010, which OSHA cancelled in 2017 by folding it into CPL 03-00-021 (its record's version cell says so; it is cited only for the RAGAGEP it names, API 510 and API 570); the Chemical Safety Board's final report on the Chevron Richmond pipe rupture; API's product sheet for RP 580, third edition; PBF Energy's S-1 exhibit with the Paulsboro refinery purchase agreement, which lists the refinery's hydrocarbon accounting; and HollyFrontier's 2015 analyst day slides. This batch also cites the 3 sources the core already held as they are: 29 CFR 1910.119 (`src-osha-psm-001`), the Energy Institute's HM 31 and EIA's page on refining inputs and outputs.
- `scope-notes.csv` holds the scope note of each new process and the sentence each of 7 existing processes gains, as a second scope note, with the change note "Scope note extended by batch B48 under DSBP-DEC-0128."
- `term-check.csv` checks each term of the 6 definitions against the passages, and records what the drafts held that no passage backs:
  - Reconcile Refinery Material Balance names no mass balance. EIA's processing gain and loss are volumes, so the definition compares total output with input by volume and gives the reason in EIA's words.
  - Account for Refinery Yields uses EIA's definition and calculation, said to be EIA's, with EIA's exception for finished motor gasoline, finished aviation gasoline and distillate fuel oil, and keeps the accounts (yield) figures in HM 31's words. Comparing actual with planned yields leaves: the parent already actualizes production against the schedule. Yield statements leave too: only PBF Energy's filing names them.
  - Control Refinery Hydrocarbon Losses rests on the Energy Institute's HM 31, the industry guide to refinery hydrocarbon management. Its text is sold, so only the publisher's overview was read, and the definition claims only what that overview says: it names "loss control" as one area of best practice beside operation, accounting and hydrocarbon measurement, and the "errors and inaccuracies" of measurement in the accounts (yield) figures. The first draft's finding, investigating and reducing of losses, and its losses caused by measurement errors, leave: the overview says neither. The source register says of HM 31 that the claims it is cited for were not read in it; for this batch's three citations that is too strong, since they rest on the overview, which was read. The register's builder owns that sentence. The split into apparent and physical losses leaves: the Energy Institute draws it in HM 32, for terminals, and the core already uses it there, in Perform Inventory Reconciliation. An unaccounted-loss percentage leaves too, since only vendors define it; the KPI module holds that measure back for the same reason.
  - Plan Risk-Based Inspection rests on API RP 580 (the program's elements, among them "reassessment and updating") and on the frequency rules of 29 CFR 1910.119(j)(4)(iii) and California's 5189.1(j)(2)(B), which the definition applies only where those rules cover the equipment. HollyFrontier's slides are one refiner's example, not the evidence, and back no term. A second refiner's slides were read and left out: Tesoro is a predecessor of Marathon Petroleum and a term of `../../registers/company-terms.csv`.
  - Inspect and Test Process Equipment rests on 29 CFR 1910.119(j)(1) and (j)(4), 40 CFR 68.73(d), California's 5189.1(j)(2)(A), and OSHA's naming of API 510 and API 570 as RAGAGEP, in the list of documents its inspectors asked for under the cancelled directive. Whether CPL 03-00-021, the directive in force, names the same standards was not checked; a later batch can add it. Thickness measurement locations and corrosion rates leave: OSHA's directive names thickness measurement locations, but as a procedure question, and no quoted passage names corrosion rates.
  - Review Damage Mechanisms rests on California's 5189.1 (the definition in (c), the duty in (k)(1), the content in (k)(8) and the list of mechanisms in (k)(9)) and on the Chemical Safety Board's report, which recommended the review after the Chevron Richmond pipe rupture and found sulfidation corrosion "a damage mechanism present at every refinery that processes crude oil". The definition says California requires the review; it does not claim a federal rule does. The builder chose the parent: the review supplies the damage mechanisms the inspection plan assesses (API RP 580's item d), and Manage Process Safety's children are twelve elements of OSHA's standard, which has no such review. The integrator or the stand-in can move it under Manage Process Safety instead.

No ISO text is quoted or cited.

## The boundaries, written on both sides

`scope-notes.csv` marks each row with the boundaries it carries:

1. Perform Production Accounting keeps the daily assembly of the measured quantities and the day's actuals; its three children hold the balance, the yields and the losses. Written in all four.
2. Losses. The losses inside the refinery's own balance are controlled under Control Refinery Hydrocarbon Losses; the losses and gains between the two ends of a movement into, out of or between refineries stay with Reconcile Movement Losses and Gains (DSBP-P-000114), which produces the Loss Control data product; losses in the network's stock stay with Perform Inventory Reconciliation (DSBP-P-000118), and the measurements with Measure Inventory (DSBP-P-000117). Written in all five. Perform Inventory Reconciliation's note said that "a standing loss-control capability ... has no home in the current tree", an open question of 1.2. The owner's approval answers it for the refinery; its new sentence says that the network's loss-control owner is still open.
3. Manage Equipment Reliability and Maintenance keeps the maintenance; the inspection plan and the inspections are its children. Written in the parent and in both children.
4. Maintain Mechanical Integrity (DSBP-P-000723) sets what the process safety rules require to be inspected; the plan, the inspections and the damage mechanism review are carried out under the three new processes. Written in all four.
5. The damage mechanism review feeds the process hazard analysis: California's rule has the analysis address the review's reports ((e)(3)(C)) and makes the review available to the analysis team ((k)(6)), and gives the review its own five-year revalidation ((k)(3)). The Chemical Safety Board had recommended the review "as part of the Process Hazard Analysis cycle"; the rule as adopted keeps the two apart, and the notes follow the rule. Written in Review Damage Mechanisms and in Perform Process Hazard Analysis (DSBP-P-000718).

## The measures

`measure-links.csv` lists 4 links from measures of the KPI module (batch B35, not yet merged) to the new processes, for the KPI module's integration to apply: processing gain and refinery yield move down from Perform Production Accounting to the balance and yield processes; refinery unaccounted hydrocarbon loss, which the KPI module holds back, would measure the loss process once released; and safety-critical equipment inspection completion gains a second link to the inspection process, its primary link staying with Maintain Mechanical Integrity. This batch changes no measure.

## What this does not do

- The terminal tank boundary is written on Inspect and Test Process Equipment's side only; Manage Site Assets (Tank, Rack, Etc.) already excludes refinery-operated assets in general terms, and a sentence there can wait for the storage tank card.
- Storage tank inspection at terminals, and the operation of storage tanks, belong to the operations balance sweep's proposed Operate and Maintain Storage Tanks, still awaiting the owner's card. The refinery's tanks are process equipment under 29 CFR 1910.119(j)(1)(i) and are inspected under Inspect and Test Process Equipment; terminal tanks belong to Manage Site Assets (Tank, Rack, Etc.), which its scope note names.
- Fitness-for-service assessment (API 579) and the inspection of pressure-relieving devices (API RP 576) have no process of their own: OSHA's directive names both, but the inspection of relief devices is already in Inspect and Test Process Equipment, and no passage read describes a fitness-for-service process.
- The network's loss-control owner stays open, as boundary 2 says.
- Freezing: `../frozen.sha256` is not rewritten. Batch B37 has not merged yet, and `batch_suite.py freeze` asks that a batch be frozen only after it merges and the full check passes. The integrator re-freezes when the chain merges. (Note of 2026-12-02: the integration on B47 re-freezes the batches along the chain, B48 the newest.)

## Result

- The core holds 604 processes, up from 598.
- The core gains 137 triples and loses 0: 72 on the 6 new processes, 51 on the 9 new source records and 14 on the 7 existing processes (a scope note and a change note each).
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and V5 stays at 3. `check_taxonomy.py` fails only where B28's `taxonomy-known.csv` says: 4 failures, TX-3's 2 and TX-4's 2.

## Tests

`test_b48_refining_depth.py`:
- The 6 processes get their block's IDs, labels, parents, levels, schemes, notations, change notes, definitions and scope notes, and cite exactly the sources their evidence rows name; every evidence row is listed by its process; the new source records carry what check V6 asks, and the 3 existing ones are unchanged.
- The parents already name the work their children detail.
- The term check covers all 6 definitions, every backed term is in its definition, no term it marks not backed is, and the drafts' unbacked clauses (a mass balance, apparent and physical losses, thickness locations, corrosion rates, remaining life, unaccounted loss) are in none. Every term rests on a tier 1 row or three companies.
- No ISO text and no company term of the register is in a literal the batch adds.
- Each boundary is written on both sides; the 7 existing processes gain one scope note and one change note each, and nothing else.
- The measure links name only this batch's processes.
- An ID outside the block, a repeated ID, an ID the migration map holds, a parent that is not a process, a wrong level, a label another process holds, an evidence ID of another key, an evidence row its process does not list, a source in no list, a new source the core already holds, an existing process under a wrong label, a new process with no scope note, an evidence row with no passage and an unknown scope-note mode are refused, each with a tamper test.
- Nothing else changes: the core is the one below's (B47's since the integration) plus the triples above, and the maps and the removals list are the one below's.
- Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
- The README, the decision row, BUILD-STATUS and the dated notes in B47's README state the figures, each computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test. (Note of 2026-12-02: batch B49's test compares the release files now, DSBP-DEC-0129.)
