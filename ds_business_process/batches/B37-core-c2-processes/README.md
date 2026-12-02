# Batch B37: the 7 operations, legal and maintenance processes the owner approved

Status: applied to the working core, DSBP-DEC-0112 (proposed, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B36 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B36's (DSBP-DEC-0050).

## Why

The research thread on the core's missing processes proposed new processes for gaps in Refining, Pipeline Transportation Services, Legal & External Affairs and refinery maintenance, as well as in Environment, Health & Safety. The owner approved them on the decision card of 2026-12-02 (01:32 UTC), choosing "Add all 23, in two batches", and added "Manage equipment reliability and maintenance" on the same card's follow-up ("Add it with the 23"). Batch B36 was the first batch, C1: the 17 EHS processes. This batch is the second, C2: the 6 other processes and the maintenance process.

## What changes

The core gains 7 processes, with the IDs reserved for them, DSBP-P-000733 to DSBP-P-000739. The script gives them the next free neutral IDs, in the order of `expected-changes.csv`, after the highest ID the core and the migration map hold (DSBP-P-000732), and refuses any ID outside that range:

| Working key | Neutral ID | Label | Parent | Level |
|---|---|---|---|---|
| C2-UNITS | DSBP-P-000733 | Operate Refinery Process Units | DSBP-P-000684 | 2 |
| C2-BLEND | DSBP-P-000734 | Blend and Certify Finished Fuels | DSBP-P-000684 | 2 |
| C2-PIPEINT | DSBP-P-000735 | Manage Pipeline Integrity | DSBP-P-000690 | 3 |
| C2-PIPEOPS | DSBP-P-000736 | Operate Pipeline Systems | DSBP-P-000690 | 3 |
| C2-PIPECR | DSBP-P-000737 | Manage Pipeline Control Room | DSBP-P-000736 | 4 |
| C2-LEGAL | DSBP-P-000738 | Manage Legal and Regulatory Proceedings | DSBP-P-000681 | 2 |
| C2-MAINT | DSBP-P-000739 | Manage Equipment Reliability and Maintenance | DSBP-P-000688 | 3 |

Each new process is a `skos:Concept` in its parent's scheme, with its label, its definition (the research's draft, five of them reworded after the term-by-term check below), its scope note, its neutral ID as its one notation (DSBP-DEC-0048), its level as `dsbp:taxonomyLevel`, one `skos:broader` link to its parent, the change note "Added by batch B37 under DSBP-DEC-0112." and a `dcterms:source` for each source its rows of `evidence.csv` name. A new process has no baseline concept, so the migration, term, source and fact maps and the removals list are B36's. The approved list for check V3 gains the 7 new IDs and the 16 new source records; the 9 existing processes below were on it already.

Two existing definitions are widened in the stand-in's words, so that the approved children pass the parent test (DSBP-DEC-0065), and 7 existing processes gain a sentence each, as a second scope note:

- Pipeline Transportation Services (DSBP-P-000690) now also operates and maintains "the pipeline systems that carry them" (decision pack 5, C2-S-6), on 49 CFR 195.401(a) and 195.402(a), which it now cites. Its scope note starts with the carrier's side, the operation, maintenance and integrity of the pipelines among it, and keeps its sentence on the shipper's side. Its label stays.
- Refinery Asset Reliability and Turnaround Coordination (DSBP-P-000688) gains "and that inspects and maintains refinery equipment" (C2-S-8), on 29 CFR 1910.119(j)(2) and (j)(4)(i), the California Energy Commission's maintenance guidelines and three refiners' 10-Ks, which it now cites. Its scope note in the stand-in's words records that the owner's approval of 2026-12-02 is the separate approval the decision of 2026-10-18 required, and replaces the note that set that condition. Batch B36's sentence, which said this process schedules the integrity program's inspection and maintenance windows, leaves too: the new note covers the windows and names Maintain Mechanical Integrity, as B36's sentence did. Its label stays, as the stand-in ruled. Its other note, 1.2's, which leaves maintenance execution out "unless separately assigned by the enterprise operating model", stays as it is.
- Terminal Services (DSBP-P-000694) gains the stand-in's sentence on the sampling and testing a terminal blender does (C2-S-4); it names no certification, since no quoted passage requires a terminal blender to certify.
- Update Refinery Execution Instructions (DSBP-P-000215), Create Production Scheduling and Sequencing Plan (DSBP-P-000221), Energy & Utility Management (DSBP-P-000225), Manage Lot/Batch Inventory (DSBP-P-000111), Maintain Mechanical Integrity (DSBP-P-000723) and Prevent and Respond to Spills and Releases (DSBP-P-000731) each gain the sentence that writes their side of a boundary below.

Each changed existing process gains one change note: "Definition and scope note revised by batch B37 under DSBP-DEC-0112." for the two widened ones, "Scope note extended by batch B37 under DSBP-DEC-0112." for the others.

## The research files

The files of the research hand-back are copied here, with what changed:

- `expected-changes.csv` is the research's file, in batch B3's columns, with its working keys. Its decision column names the pack row the owner's card approved; this register records it as DSBP-DEC-0112. Five definitions differ from the research's drafts, as `term-check.csv` records, and Manage Equipment Reliability and Maintenance names two more evidence rows, KPI-WJ6 and CEC-maint.
- `evidence.csv` holds the 42 rows of the research's evidence file and 3 more, 45 rows in all. Each passage is quoted from the page opened on 2026-12-02; the read column says how the page was read and names no tool. The added rows are KPI-WJ6, the KPI thread's row from the California Energy Commission's maintenance guidelines, with its passage as that thread checked it against the saved page text; CEC-maint, a sentence of the same saved page text, which backs "planned and unplanned maintenance ... including turnarounds"; and the C1 research's row for 29 CFR 1910.119(j)(2), which backs "maintains" in 000688's widened definition. The ISO 14224 row quotes nothing: the owner chose "Link only, no quotes" for ISO's catalogue pages on the decision card of 2026-12-02 (01:47 UTC), so the standard is cited by its link and title only and backs no term.
- `sources.csv` lists the 16 sources new to the core, in the batches' columns: the research's source list without the 8 sources the core already held, which are cited as they are under their records' addresses (the EIA's refining page, 40 CFR 98.250 and 60.100a, the 10-Ks of PBF Energy, Delek US and Phillips 66, the PSM standard and the California Energy Commission's guidelines). The survey register already lists ISO 14224 at the same address; it keeps its row, and the source register now puts the address on this batch's row, which counts the citations.
- `scope-notes.csv` holds the scope note of each new process, the research's draft with the boundary sentences below, and each change to an existing process's notes: a sentence it gains (`append`), a note rewritten (`replace`, with the old note in `replaces`) or a note taken out (`remove`).
- `definitions.csv` holds the two widened definitions, with the old definition, the new one and the evidence rows behind the new words.
- `term-check.csv` checks each term of the 7 definitions, and the new words of the 2 widened ones, against the quoted evidence. Terms that are not backed by a tier 1 passage or by 3 or more companies leave or are reworded:
  - Operate Refinery Process Units: alkylation and hydrotreating leave the examples (two companies and one), and "other feedstocks", "intermediate and finished streams" and "to the approved production schedule" leave (no passage of this process names them; the research rested the schedule on the core's own notes).
  - Blend and Certify Finished Fuels: "purchased" blendstocks and "finished" fuels leave (no passage, and one company); the label keeps "Finished".
  - Operate Pipeline Systems: "moving the shipments that have been scheduled" leaves; the scope note names Schedule Pipeline Shipments.
  - Manage Legal and Regulatory Proceedings: "represent and defend", "claims", "government investigations" and "administrative and regulatory proceedings" become "handle the lawsuits and other legal proceedings ..., including proceedings by governmental authorities", and the legal reserves leave (one company, as the research said).
  - Manage Equipment Reliability and Maintenance: its three terms that rested on ISO 14224's catalogue page alone are worded as decision pack 5's Part 4 says. "Preventive and corrective maintenance" becomes "planned and unplanned maintenance", on the California Energy Commission's guidelines and the 10-Ks; recording equipment, failure and maintenance data and the reliability and availability purpose leave. Inspection and the turnarounds stay, on 29 CFR 1910.119(j)(4)(i), the guidelines and the 10-Ks.

## The boundaries, written on both sides

`scope-notes.csv` marks each row with the boundaries it carries, numbered as the research's hand-back numbers them, and the stand-in's questions:

- 4. Refinery Asset Reliability and Turnaround Coordination (DSBP-P-000688) coordinates the windows, the plan impacts and the restart; Manage Equipment Reliability and Maintenance inspects and maintains the equipment; Maintain Mechanical Integrity sets what must be inspected on covered process equipment, and its note now names the maintenance process. Written in all three.
- 6. Pipeline accident reports are filed by Regulatory Reporting, with their content from Manage Pipeline Integrity (C2-S-5). Manage Pipeline Integrity's note writes its side, which batch B36 left for this batch, and the spills process's note now names it. Regulatory Reporting's note already names pipeline accident reports among the written reports it files.
- 7. Refinery execution: Update Refinery Execution Instructions and Create Production Scheduling and Sequencing Plan say unit operation, line-ups and blend execution stay in Refining, and Energy & Utility Management that Refining runs the utility systems; each now names Operate Refinery Process Units or Blend and Certify Finished Fuels, whose notes name them back.
- 8. Blending at terminals stays in Midstream & Logistics under Terminal Services: written in Blend and Certify Finished Fuels' note, with Terminal Services' sentence (Q4, C2-S-4).
- 9. Manage Lot/Batch Inventory left laboratory testing, certificates and blending execution to others; for refinery fuels it now names Blend and Certify Finished Fuels, whose note names it back for the lot records.
- 10. Commercial disputes and claims stay in their processes until they become legal proceedings: written in Manage Legal and Regulatory Proceedings' note. The dispute and claim processes' own notes already hand legal proceedings, arbitration and litigation to Legal, so they do not change.
- Q6 and Q8: the widened definitions and notes above.

## The stand-in's rulings

The research left five questions on C2 for the stand-in, who decided them in decision pack 5 on 2026-12-02:

- Q4 (C2-S-4): one scope-note sentence in Terminal Services on sampling and testing, and no new process.
- Q5 (C2-S-5): pipeline accident reports are filed through Regulatory Reporting, with their content from Manage Pipeline Integrity.
- Q6 (C2-S-6): Pipeline Transportation Services is widened to operating and maintaining the pipeline systems, in the stand-in's words.
- Q7 (C2-S-7): two measure moves. They are the KPI module's, so this batch makes no measure link.
- Q8 (C2-S-8): Refinery Asset Reliability and Turnaround Coordination is widened to inspecting and maintaining refinery equipment, its scope note records that the condition of 2026-10-18 is met, and its label stays.
- Part 4: ISO 14224 is cited by link and title only, and the maintenance definition is worded from the regulator and the 10-Ks.

## What this does not do

- The measures: the KPI module links the measures to these processes, the two moves of C2-S-7 among them.
- A notice of a pipeline accident within hours: no such rule was quoted (49 CFR 195.52 was not opened), so no sentence is drafted for it, as the stand-in said.
- 000688's other notes: 1.2's note that leaves maintenance execution out "unless separately assigned by the enterprise operating model", its source note on the PSM boundary and its change note of core 2.2.0 are not changed. The owner's approval is that separate assignment; whether to reword them is left to the review.
- The label of Refinery Asset Reliability and Turnaround Coordination, which the stand-in kept; the owner may ask for a new one.

## Result

- The core holds 580 processes, up from 573.
- The core gains 204 triples and loses 5: 98 on the 7 new processes, 80 on the 16 new source records and 26 on the 9 existing processes. The 5 that leave are the two old definitions and three scope notes: 000690's, rewritten with its new first sentence, and 000688's note with the condition and batch B36's sentence.
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and V5 stays at 3. `check_taxonomy.py` fails only where B28's `taxonomy-known.csv` says: 4 failures, TX-3's 2 and TX-4's 2.

## Tests

`test_b37_core_c2_processes.py`:
- The 7 processes get the reserved IDs, their labels, parents, levels, schemes, notations, change notes, definitions and scope notes, and cite exactly the sources their evidence rows name; the new source records carry what check V6 asks, and the sources the core held are unchanged.
- The stand-in's words are written: the two widened definitions and notes, Terminal Services' sentence and the pipeline accident reports.
- ISO 14224 is cited by link and title only, no term rests on it, and none of its catalogue page's words is in the batch's files or the core; each evidence row says how its page was read and names no tool.
- Each term of the term check that is not backed is gone from the definition; each boundary is written on both sides; the 7 processes that gain a sentence gain one scope note and one change note each, and the 2 widened ones change only in their definition, notes, sources and change note.
- An ID outside the reserved range, a parent that is not a process, a level that is not one below the parent's, a label another process holds, an evidence ID of another key, a source in no list, a new source the core already holds, an existing process under a wrong label, a replaced note or an old definition the core does not hold, a new process with no scope note, an evidence row with no passage unless its source is cited by link and title only, and a widened definition with no evidence are refused, each with a tamper test.
- Nothing else changes: the core is B36's with the triples above, and the maps and the removals list are B36's.
- Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
- The README, the decision row, BUILD-STATUS and the dated notes in B36's README state the figures, each computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test.
