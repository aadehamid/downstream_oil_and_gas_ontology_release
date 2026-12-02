# Batch B36: the 17 Environment, Health & Safety processes the owner approved

Status: applied to the working core, DSBP-DEC-0111 (proposed, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B28 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B28's (DSBP-DEC-0050).

## Why

Environment, Health & Safety (DSBP-P-000678) had one child, Regulatory Reporting (DSBP-P-000715), although its definition names process safety, occupational health and safety, environmental compliance, emergency planning and incident investigation. The research thread on the core's missing processes proposed new processes for these and other gaps, and the owner approved them on the decision card of 2026-12-02 (01:32 UTC), choosing "Add all 23, in two batches". This batch is the first of the two, C1: the 17 EHS processes. The second, C2, adds the operations, legal and maintenance processes when its research is handed back.

## What changes

The core gains 17 processes: 5 at level 2 under Environment, Health & Safety, and 12 at level 3 under the first of them, Manage Process Safety, one for each element of the process safety program. The script gives them the next free neutral IDs, in the order of `expected-changes.csv`, after the highest ID the core and the migration map hold (DSBP-P-000715):

| Working key | Neutral ID | Label | Parent | Level |
|---|---|---|---|---|
| C1-PS | DSBP-P-000716 | Manage Process Safety | DSBP-P-000678 | 2 |
| C1-PS-PSI | DSBP-P-000717 | Compile Process Safety Information | DSBP-P-000716 | 3 |
| C1-PS-PHA | DSBP-P-000718 | Perform Process Hazard Analysis | DSBP-P-000716 | 3 |
| C1-PS-OP | DSBP-P-000719 | Develop Process Operating Procedures | DSBP-P-000716 | 3 |
| C1-PS-TRN | DSBP-P-000720 | Train Process Operators | DSBP-P-000716 | 3 |
| C1-PS-CON | DSBP-P-000721 | Manage Contractor Process Safety | DSBP-P-000716 | 3 |
| C1-PS-PSSR | DSBP-P-000722 | Perform Pre-Startup Safety Review | DSBP-P-000716 | 3 |
| C1-PS-MI | DSBP-P-000723 | Maintain Mechanical Integrity | DSBP-P-000716 | 3 |
| C1-PS-HW | DSBP-P-000724 | Control Hot Work | DSBP-P-000716 | 3 |
| C1-PS-MOC | DSBP-P-000725 | Manage Process Change | DSBP-P-000716 | 3 |
| C1-PS-II | DSBP-P-000726 | Investigate Process Safety Incidents | DSBP-P-000716 | 3 |
| C1-PS-EP | DSBP-P-000727 | Plan Process Emergency Response | DSBP-P-000716 | 3 |
| C1-PS-CA | DSBP-P-000728 | Audit Process Safety Compliance | DSBP-P-000716 | 3 |
| C1-OHS | DSBP-P-000729 | Manage Occupational Health and Safety | DSBP-P-000678 | 2 |
| C1-AIR | DSBP-P-000730 | Manage Air Emissions and Greenhouse Gases | DSBP-P-000678 | 2 |
| C1-SPILL | DSBP-P-000731 | Prevent and Respond to Spills and Releases | DSBP-P-000678 | 2 |
| C1-WW | DSBP-P-000732 | Manage Water and Waste | DSBP-P-000678 | 2 |

Each new process is a `skos:Concept` in its parent's scheme, with its label, its definition as the research drafted it (five of them reworded after the term-by-term check below), its scope note, its neutral ID as its one notation (DSBP-DEC-0048), its level as `dsbp:taxonomyLevel`, one `skos:broader` link to its parent, the change note "Added by batch B36 under DSBP-DEC-0111." and a `dcterms:source` for each source its rows of `evidence.csv` name. A new process has no baseline concept, so the migration, term, source and fact maps and the removals list are B28's. The approved list for check V3 gains the 17 new IDs and the 27 new source records; the 4 existing processes below were on it already.

## The research files

The files of the research hand-back are copied here:

- `expected-changes.csv` is the research's file, in batch B3's columns, with its working keys. Its decision column names the pack row the owner's card approved; this register records it as DSBP-DEC-0111. Five definitions differ from the research's drafts, as `term-check.csv` records, and two rows name more evidence: Manage Occupational Health and Safety adds KPI-WA40, and Manage Water and Waste adds KPI-WA31 and KPI-WA33.
- `evidence.csv` holds the 54 rows of the research's evidence file, each passage quoted from the page opened on 2026-12-02, and 3 rows added from the KPI thread's evidence, 57 in all. The 3 research rows that pointed to the KPI thread (KPI-WA19, KPI-WA20 and KPI-WA22) carry that thread's passage, checked against the saved page text, and its source. The added rows are KPI-WA31 (SASB) and KPI-WA33 (Ipieca), which back "or recycling" in Manage Water and Waste's definition, a term the research marked weak, and KPI-WA40 (Ipieca's total recordable injury rate). The ISO 45001 row, E-ISO45001, quotes nothing: the owner chose "Link only, no quotes" for ISO's catalogue pages on the decision card of 2026-12-02, so the standard is cited by its link and title only and backs no term alone.
- `sources.csv` lists the 27 sources new to the core, in the batches' columns: 25 of the research's source list, without its two rows for sources the core already holds (the PSM standard, `src-osha-psm-001`, and ISO 45001), and the 2 documents of the KPI thread's rows: the SASB Refining & Marketing standard's proposed amendments of July 2025 and Ipieca's reporting guidance of 2020. The two sources the core holds are cited as they are, under their records' addresses.
- `scope-notes.csv` holds the scope note of each new process, the research's draft with the boundary sentences below, and the sentence each of 4 existing processes gains, added as a second scope note, as batches B5 and B7 added sentences, with the change note "Scope note extended by batch B36 under DSBP-DEC-0111.".
- `term-check.csv` checks each term of the 12 process-safety children's definitions, and of Manage Occupational Health and Safety's, against the quoted evidence, as the stand-in asked (decision pack 5, C1-S-3). Two terms were not backed and leave: "keep current" in Compile Process Safety Information, which the quoted paragraph (d) does not require, and the hazard and risk terms of Manage Occupational Health and Safety, which rested on ISO 45001's catalogue page alone; that definition now rests on the recordkeeping rule and Ipieca's injury rate. Three are reworded to the rule's own terms: Perform Pre-Startup Safety Review analyses the hazards of a new facility only, Maintain Mechanical Integrity keeps the "on-going integrity" of the equipment, and Manage Process Change "manages" changes and names the time a change needs.

## The boundaries, written on both sides

The research names six boundaries the scope notes must state; `scope-notes.csv` marks each row with the boundaries it carries:

1. Regulatory Reporting (DSBP-P-000715) files the injury and illness records and the greenhouse gas report. Keeping the records is Manage Occupational Health and Safety's, and calculating the emissions Manage Air Emissions and Greenhouse Gases'; preparing and filing stays in Regulatory Reporting. Written in the scope notes of all three. Regulatory Reporting's sentence also states the stand-in's rule for notices (Q1 below).
2. Manage Safety (Materials, Staff, Contractor) (DSBP-P-000396) runs staff training and contractor safety at company-managed terminals; Train Process Operators and Manage Contractor Process Safety cover the processes the process-safety rules cover. Written in 000396's and in both children's, and in those of Manage Process Safety and Manage Occupational Health and Safety.
3. Manage and Support Emissions Trading (DSBP-P-000228) leaves regulatory emissions monitoring to EHS; its new sentence points to Manage Air Emissions and Greenhouse Gases, whose note names it back.
4. Refinery Asset Reliability and Turnaround Coordination (DSBP-P-000688) schedules the windows; Maintain Mechanical Integrity sets the integrity program. Written in both. The maintenance work itself is C2's maintenance process, so neither note names a home for it yet.
5. Plan Process Emergency Response plans for the people at the plant; Prevent and Respond to Spills and Releases plans for discharges to the environment. Written in both.
6. Response plans for onshore pipelines sit in the spills process. Pipeline accident reports are filed by Regulatory Reporting, with their content from the pipeline integrity work, which the second batch's Manage Pipeline Integrity holds: the stand-in changed this boundary (decision pack 5, C2-S-5). Written in the spills process's note and in Regulatory Reporting's; Manage Pipeline Integrity's side is written when the second batch adds it.

## The stand-in's rulings

The research left three questions for the stand-in, who decided them in decision pack 5 on 2026-12-02:

- Q1 (C1-S-1): the immediate notice of a discharge or release that a rule requires within hours of its discovery is part of the response, in Prevent and Respond to Spills and Releases; Regulatory Reporting files the written follow-up and periodic reports, with their content from the process that owns the work. Both scope notes say so, in the stand-in's words.
- Q2 (C1-S-2): Manage Water and Waste is built as one process at level 2, with "or recycling" backed by KPI-WA31 and KPI-WA33. A split into water and waste stays an open item for the review of the EHS area: the regimes and the SASB topics differ, but a split would add processes beyond those the owner approved, so it would be the owner's call.
- Q3 (C1-S-3): all 12 process-safety children stay, one for each element, with the term-by-term check in `term-check.csv`.

## What this does not do

- The measures: the KPI module links the measures to these processes.
- An internal audit process: the research asked whether one exists before Audit Process Safety Compliance is built; the core has none, so that process's note names no other audit process.
- Manage Site Assets (Tank, Rack, Etc.) (DSBP-P-000398) is named in the spills process's note; its own note, which already leaves out site safety programs, is not changed.

## Result

- The core holds 573 processes, up from 556.
- The core gains 339 triples: 195 on the 17 new processes, 136 on the 27 new source records and 8 on the 4 existing processes (a scope note and a change note each). No triple leaves it.
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and V5 stays at 3. `check_taxonomy.py` fails only where B28's `taxonomy-known.csv` says: 4 failures, TX-3's 2 and TX-4's 2.

## Tests

`test_b36_ehs_processes.py`:
- The 17 processes get the IDs, labels, parents, levels, schemes, notations, change notes, definitions and scope notes the files give, and cite exactly the sources their evidence rows name; the new source records carry what check V6 asks, and the two sources the core held are unchanged.
- Each boundary is written on both sides; the 4 existing processes gain one scope note and one change note each, and nothing else.
- A parent that is not a process, a level that is not one below the parent's, a label another process holds, an evidence ID of another key, a source in no list, a new source the core already holds, an existing process under a wrong label and a new process with no scope note are refused, each with a tamper test, and so is an evidence row with no passage unless its source is cited by link and title only.
- Nothing else changes: the core is B28's plus the triples above, and the maps and the removals list are B28's.
- Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
- The README, the decision row, BUILD-STATUS and the dated note in B28's README state the figures, each computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test.
