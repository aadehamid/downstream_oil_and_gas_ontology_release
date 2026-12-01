# Batch B10: the label review

Status: applied, DSBP-DEC-0081 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B9 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B11's script took over those files on top of this one's result (DSBP-DEC-0082), and batch B12's on top of B11's (DSBP-DEC-0083). This batch's test took the byte comparison over from B9's (DSBP-DEC-0050) and handed it on to B11's, which handed it on to B12's.

## Why

Batch B7 rewrote definitions from public sources. Where a source did not carry a term, the term left the definition, but the label still said it. B7's definition review left each such label "to the label review". This batch is that review.

## What changes

`labels.csv` relabels nine processes. Each new label is verb first, as the core's activity labels are, and says no more than the definition. Where it can, it takes the definition's own verb.

| Process | Old label | New label | Why |
|---|---|---|---|
| DSBP-P-000693 | Measure Pipeline Throughput and Bill Transportation | Bill Pipeline Transportation Services | No source names measuring; the definition starts at the fee and bills the throughput and any shortfall, so the object is the parent's own, transportation services. |
| DSBP-P-000696 | Account for Terminal Throughput and Bill Services | Bill Terminal Services | No source names the accounting; the label follows its counterpart under Storage Services, Bill Storage Services. |
| DSBP-P-000699 | Manage Marine Service Agreements and Billing | Manage Marine Transportation Agreements | Billing left the definition (fewer than three companies name the fees); Transportation is the definition's own word for the agreements. |
| DSBP-P-000692 | Schedule and Operate Pipeline Movements | Schedule Pipeline Shipments | No source names operating the movements beyond the schedule. |
| DSBP-P-000703 | Define Turnaround Scope and Business Impacts | Plan Turnaround Scope | The business impacts left the definition; "Plan" is its verb. |
| DSBP-P-000705 | Monitor Execution and Manage Commercial Impacts | Monitor Turnaround Execution | Managing commercial impacts left the definition. |
| DSBP-P-000295 | Actualizations | Record Actual Quantities on Trades | No source read names the word. Its narrower process keeps its own label, Perform Actualizations. |
| DSBP-P-000698 | Manage Marine Fleet Availability | Manage Marine Fleet | Availability is named by one company's agreement alone. |
| DSBP-P-000706 | Coordinate Restart and Return-to-Service Assumptions | Estimate Return-to-Service Dates | The definition estimates a date; no source names coordinating the restart. |

For each one:
- The IRI does not change.
- The old label is kept as the concept's prior preferred label (`core:priorPreferredLabel`), as batch B3 did for its renames.
- The migration-map row is marked `relabeled` (it was `retained`), and its note gains "relabeled (DSBP-DEC-0081)".
- The process gets a change note naming DSBP-DEC-0081.

`notes.csv` replaces the three scope-note passages that named a relabeled process by its old label: in Manage Marine Fleet, Reconcile Turnaround Costs and Review Performance, and Settlements & Accounting.

11 processes change, since Manage Marine Fleet is both relabeled and has a note passage, and all 11 join the approved list for check V3. The core still has 556 processes, and 19 still cite nothing.

## What stays

A scan of every process's label against its definition and scope notes flagged other labels. None of them needs a change:
- **Read broadly:** Coordinate Turnaround Schedule and Commercial Plan (the definition sets the timing and plans the supply around it; "Commercial Plan" is read as that supply plan, the crude, product purchases, inventory and intermediate feedstocks that are the commercial side of a turnaround, and is listed under "Still open" below); Reconcile Turnaround Costs and Review Performance (B7's review records that "Review Performance" now means comparing timing with the schedule); Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence (the records cover where the feedstock came from and its chain of custody); Manage Environmental Credits and Clean-Fuel Incentives (the tax credits are the incentives); Manage Environmental Compliance Credits.
- **Synonyms in 1.2's own definitions:** Capture Refinery Level Constraints (compile), Capture Monthly Operating Plan (issue), Settle Vessels & Barge, Create Outbound Delay Compensation Claim, Determine Bad Debt Allowance. Their definitions are 1.2's; the batch that rewrites them can revisit the labels.
- **Groupings:** labels such as Pipeline Transportation Services or Refined Product Supply Chain Management name a grouping, not a task.
- **Batch B8's planning stages:** the labels `stages.csv` proposes wait with their proposed wording, which waits for sources.

Still open:
- Texts from 1.2 that name Perform Actualizations by its 1.2 name, Actualizations, wait for the batch that rewrites 1.2's notes: the scope notes of Settlements, Crude/Feed Transportation Management and Coordinate S&T-Sourced Primary Transportation, Perform Actualizations' own notes, and the labels and definitions of two relationship facts. They name the narrower process (CM-1-2-3-1 in 1.2), not the one relabeled here.
- Record Actual Quantities on Trades (DSBP-P-000295) now reads narrower than its only narrower process, Perform Actualizations, which updates quantities, qualities, dates, statuses and charge determinants; the parent's label and its B7 definition cover quantities only, and B7's review records its parent test as a judgement call. It is also a grouping with a task-style label among noun-labelled siblings under Supply & Trading, because its definition, from B7, is written as an activity. The batch that rewrites 1.2's definitions settles which of the two moves.
- Coordinate Turnaround Schedule and Commercial Plan (DSBP-P-000704) is the weakest of the kept labels: "Coordinate" claims less than the definition's "set", and "Commercial Plan" can be read wider than the supply plan the definition states. The next label pass revisits it.

## Tests

`test_b10_labels.py` was written before the release files were rebuilt, and failed on them until they were:
- `labels.csv` is the nine rows above. A row with an ID that is not neutral, an empty, unchanged or repeated new label, no reason, or other columns is refused.
- Each of the nine has its new label and keeps its old one as its prior preferred label; the IRIs and the count of processes do not change.
- Each relabeled process's map row goes from `retained` to `relabeled` and is noted; no other map row changes.
- Each note passage is replaced, and no text in the core other than a prior preferred label still names one of the relabeled processes by its old label (except Actualizations, above).
- Only labels, prior labels, change notes and those scope notes change from B9's core; 11 processes change and join the approved list; 19 still cite nothing.
- A row that does not match B9's core (a wrong label, an unknown process, a new label another process has, a note passage not found once) is refused.
- The release checks pass, and the taxonomy gate holds.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B9's test, and handed on to B11's test, DSBP-DEC-0082, and from it to B12's, DSBP-DEC-0083, and to B13's, DSBP-DEC-0084, and to B14's, DSBP-DEC-0085, and to B15's, DSBP-DEC-0086, and to B16's, DSBP-DEC-0087, and to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090).
