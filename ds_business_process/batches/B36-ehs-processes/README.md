# Batch B36: the 17 Environment, Health & Safety processes the owner approved

Status: applied to the working core, DSBP-DEC-0111 (decided). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B28 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B28's (DSBP-DEC-0050).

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

Each new process is a `skos:Concept` in its parent's scheme, with its label, its definition as the research drafted it (eleven of them reworded after the term-by-term check below), its scope note, its neutral ID as its one notation (DSBP-DEC-0048), its level as `dsbp:taxonomyLevel`, one `skos:broader` link to its parent, the change note "Added by batch B36 under DSBP-DEC-0111." and a `dcterms:source` for each source its rows of `evidence.csv` name. A new process has no baseline concept, so the migration, term, source and fact maps and the removals list are B28's. The approved list for check V3 gains the 17 new IDs and the 29 new source records; the 4 existing processes below were on it already.

## The research files

The files of the research hand-back are copied here:

- `expected-changes.csv` is the research's file, in batch B3's columns, with its working keys. Its decision column names the pack row the owner's card approved; this register records it as DSBP-DEC-0111. Eleven definitions differ from the research's drafts, as `term-check.csv` records, and two rows name more evidence: Manage Occupational Health and Safety adds KPI-WA40, KPI-B6 and KPI-B20, and Manage Water and Waste adds KPI-WA31 and KPI-WA33.
- `evidence.csv` holds the 54 rows of the research's evidence file and 5 rows added from the KPI thread's evidence, 59 in all.
  - Where the passages come from. 49 of the research's rows quote the page opened on 2026-12-02, as the research's reading log records it; the log shortens 12 of them (E-68.1, E-68.10(l), E-RP754-purpose, E-63.640(a), E-63.658(a), E-98.250(c), E-98.252, E-112.1(b), E-112.20(a), E-280.50, E-261.1(a) and E-262.10(a)), and the rows hold the hand-back's longer passages. E-280.60 had no entry in the research's reading log; the integrator opened the page and eCFR's versions of the section on 2026-12-02 and appended the entry to that log, with the passage word for word and one version, dated 2016-12-31, which is what the source record `ecfr-40-280-60` states. The row now holds that passage, and the response term is restored in the passage's words: "respond to a confirmed release from a petroleum or hazardous substance underground storage tank system", with the passage's exceptions, in place of the draft's "carry out the response to a release".
  - The KPI rows. The 3 research rows that pointed to the KPI thread (KPI-WA19, KPI-WA20 and KPI-WA22) carry that thread's verified passage and its source. The build added 5 more from the same file, `wave1/kpi/evidence.csv`, each with its verified passage word for word: KPI-WA31 (SASB) and KPI-WA33 (Ipieca), which back the waste term of Manage Water and Waste's definition, "dispose of, recycle, reuse or recover the wastes they generate", in place of the research's "or recycling", a term it marked weak, as decision pack 5 asks; the waste term, like the water terms, rests on Ipieca's guidance and the SASB exposure draft, and not on the draft alone, since it is a proposal; and, for Manage Occupational Health and Safety, KPI-WA40 (Ipieca's total recordable injury rate), KPI-B6 (the Bureau of Labor Statistics' incidence-rate formula) and KPI-B20 (a refiner's refinery incident rate). KPI-B6 and KPI-B20 were read on 2026-12-01, the other 6 KPI rows on 2026-12-02. No ruling names these three; the build added them so that the injury-rate term does not rest on Ipieca's guidance alone.
  - The ISO 45001 row, E-ISO45001, quotes nothing: the owner chose "Link only, no quotes" for ISO's catalogue pages on the decision card of 2026-12-02, so the standard is cited by its link and title only, its version cell holds the edition and its date only, and it backs no term alone.
- `sources.csv` lists the 29 sources new to the core, in the batches' columns: 25 of the research's source list, without its two rows for sources the core already holds (the PSM standard, `src-osha-psm-001`, and ISO 45001), and the 4 documents of the KPI thread's rows: the SASB Refining & Marketing standard's proposed amendments of July 2025, an exposure draft not yet approved; Ipieca's reporting guidance of 2020, industry guidance; the Bureau of Labor Statistics' page on incidence rates; and Valero's report on its guiding principles of August 2026, a refiner's report. The two sources the core holds are cited as they are, under their records' addresses.
- `scope-notes.csv` holds the scope note of each new process, the research's draft with the boundary sentences below, and the sentence each of 4 existing processes gains, added as a second scope note, as batches B5 and B7 added sentences, with the change note "Scope note extended by batch B36 under DSBP-DEC-0111.".
- `term-check.csv` checks each term of all 17 definitions against the quoted evidence, as the stand-in asked for the 12 process-safety children (decision pack 5, C1-S-3), with a verdict for each. The terms that were not backed leave or are reworded to the passages' own words:
  - Compile Process Safety Information loses "keep current", which the quoted paragraph (d) does not require.
  - Perform Process Hazard Analysis says "a process hazard analysis appropriate to the complexity of the process", since paragraph (e)(5) documents the resolution of the recommendations, not the analysis. Perform Pre-Startup Safety Review analyses the hazards of a new facility only, Maintain Mechanical Integrity keeps the "on-going integrity" of the equipment, and Manage Process Change "manages" changes and names the time a change needs.
  - Plan Process Emergency Response names the plant that holds a covered process and the chemicals the standard covers. No quoted passage ties paragraph (n) to refineries or terminals, so neither is named.
  - Manage Process Safety lists the elements without calling them "a written program", and names the prevention of accidental releases in EPA's words, not "risk management program".
  - Manage Occupational Health and Safety records injuries and illnesses under part 1904 and calculates the incidence rates by the Bureau of Labor Statistics' formula, with a refinery's rate per 200,000 working hours and Ipieca's per million hours as examples. Its hazard and risk terms rested on ISO 45001's catalogue page alone and leave, and so does "management system" in its scope note and in DSBP-P-000396's new sentence.
  - Manage Air Emissions and Greenhouse Gases says "emissions", "a permit to operate that assures compliance by the source with all applicable requirements" for each source subject to 40 CFR part 70, a flare's pilot flame and boundary sampling for benzene, in place of "air pollutants", "emission standards" and "flare operating limits".
  - Prevent and Respond to Spills and Releases prevents discharges of oil only, from containers and tanks, as part 112 says; the pipelines and the other regulated substances move to the clauses the rows back: detecting and notifying a release, responding to a confirmed release from a petroleum or hazardous substance underground storage tank system, and the response plans for onshore oil pipelines.
  - The PR verdict bot found five definitions that claimed more than their passages, fixed in the commit after 2ff4e1c, with a quick check to follow: Train Process Operators names the passage's two classes of employee, those presently involved in operating a process and those before being involved in operating a newly assigned process; Manage Process Safety says only that a covered process subject to the OSHA standard is in Program 3 under EPA's part 68 unless it meets 40 CFR 68.10(g), not that every such process is covered by part 68; Perform Pre-Startup Safety Review says "highly hazardous chemicals"; the spills process gives the two notices their own clocks, immediately to the National Response Center for oil and within 24 hours to the implementing agency for released regulated substances; and Manage Air Emissions and Greenhouse Gases gives the permit to operate to each source subject to 40 CFR part 70, not to each listed unit.
  - Quick check 3 of that commit found qualifiers its passages give dropped from definitions, two of them blocking, and a read of all 17 definitions against their passages found more; the commit after it restores each from the passage already in `evidence.csv`; quick check 4 of 5c969f7 approved it. Investigate Process Safety Incidents says "a highly hazardous chemical in the workplace"; Compile Process Safety Information names "the highly hazardous chemicals used or produced by" the process and the employer beside the employees; the spills process prevents discharges of oil into or upon the navigable waters or adjoining shorelines from the aboveground containers and completely buried tanks of non-transportation-related facilities, detects releases from piping that routinely contains product, gives the oil notice its trigger, a discharge "in violation of section 311(b)(3) of the Act", reports releases at the site "or in the surrounding area", responds to a confirmed release from a petroleum or hazardous substance system other than the tanks 40 CFR 280.10(b) excludes and the systems under RCRA Subtitle C corrective action, and prepares a facility response plan only for a facility that could reasonably be expected to cause substantial harm to the environment; Manage Water and Waste names discharges "into waters of the United States" and the refining subpart's "topping and catalytic reforming"; the flare example adds "at all times when regulated material is routed to" the flare; and, from the read of all 17, Develop Process Operating Procedures adds "consistent with the process safety information", Train Process Operators "applicable to the employee's job tasks", Manage Contractor Process Safety the passage's hazards, emergency plan provisions, covered process areas and periodic evaluation, Maintain Mechanical Integrity the deficiencies "outside acceptable limits" and the second branch's condition, Control Hot Work 29 CFR 1910.252(a) and "before the work begins", Plan Process Emergency Response 29 CFR 1910.38, and Audit Process Safety Compliance "promptly". Manage Process Safety's Program 3 clause now reads as what the process does: it manages each covered process subject to the OSHA standard under Program 3 unless it meets 40 CFR 68.10(g), which claims what the earlier clause did.
  - Manage Water and Waste names the discharge permit, the petroleum refining point source category and the designated facility, and the CFR parts, in place of "effluent limits" and the two acts' names, which no row quotes.

## The boundaries, written on both sides

The research names six boundaries the scope notes must state; `scope-notes.csv` marks each row with the boundaries it carries:

1. Regulatory Reporting (DSBP-P-000715) files the injury and illness records and the greenhouse gas report. Keeping the records is Manage Occupational Health and Safety's, and calculating the emissions Manage Air Emissions and Greenhouse Gases'; preparing and filing stays in Regulatory Reporting. Written in the scope notes of all three. Regulatory Reporting's sentence also states the stand-in's rule for notices (Q1 below).
2. Manage Safety (Materials, Staff, Contractor) (DSBP-P-000396) runs staff training and contractor safety at company-managed terminals; Train Process Operators and Manage Contractor Process Safety cover the processes the process-safety rules cover. Written in 000396's and in both children's, and in those of Manage Process Safety and Manage Occupational Health and Safety.
3. Manage and Support Emissions Trading (DSBP-P-000228) leaves regulatory emissions monitoring to EHS; its new sentence points to Manage Air Emissions and Greenhouse Gases, whose note names it back.
4. Refinery Asset Reliability and Turnaround Coordination (DSBP-P-000688) schedules the integrity program's inspection and maintenance windows; Maintain Mechanical Integrity sets the integrity program. Written in both. 000688's sentence says only that it schedules the windows, since the second batch widens 000688 to inspecting and maintaining refinery equipment (decision pack 5, C2-S-8).
5. Plan Process Emergency Response plans for the people at the plant; Prevent and Respond to Spills and Releases plans for discharges to the environment. Written in both.
6. Response plans for onshore pipelines sit in the spills process. Pipeline accident reports are filed by Regulatory Reporting, with their content from the pipeline integrity work, which the second batch's Manage Pipeline Integrity holds: the stand-in changed this boundary (decision pack 5, C2-S-5). Written in the spills process's note and in Regulatory Reporting's; Manage Pipeline Integrity's side is written when the second batch adds it.

## The stand-in's rulings

The research left three questions for the stand-in, who decided them in decision pack 5 on 2026-12-02:

- Q1 (C1-S-1): the immediate notice of a discharge or release that a rule requires within hours of its discovery is part of the response, in Prevent and Respond to Spills and Releases; Regulatory Reporting files the written follow-up and periodic reports, with their content from the process that owns the work. Both scope notes say so, in the stand-in's words. The stand-in also kept DSBP-P-000396's boundary: site execution, including initial notification at the site, stays with 000396. The spills process's note says so: at company-managed terminal and fleet sites, 000396 carries out the site's incident response, including initial notification at the site.
- Q2 (C1-S-2): Manage Water and Waste is built as one process at level 2, with its waste term, the research's "or recycling", now "dispose of, recycle, reuse or recover the wastes they generate", backed by KPI-WA31 and KPI-WA33. A split into water and waste stays an open item for the review of the EHS area: the regimes and the SASB topics differ, but a split would add processes beyond those the owner approved, so it would be the owner's call.
- Q3 (C1-S-3): all 12 process-safety children stay, one for each element, with the term-by-term check in `term-check.csv`.

## What this does not do

- Identifying workplace hazards and controlling their risks, outside the processes the process-safety rules cover, has no process in the core. Manage Occupational Health and Safety's draft named that work on ISO 45001's catalogue page alone, which backs no term. It stays an open item, with no new process, until a regulator or three companies' sources back it, as the owner's card allows.
- ISO text elsewhere in the repository: `../B7-sources/evidence.md` (lines 243 to 244) still quotes two passages of ISO 45001's catalogue page. This batch quotes none; removing those quotes is left to a separate ISO cleanup batch.
- The measures: the KPI module links the measures to these processes.
- An internal audit process: the research asked whether one exists before Audit Process Safety Compliance is built; the core has none, so that process's note names no other audit process.
- Manage Site Assets (Tank, Rack, Etc.) (DSBP-P-000398) is named in the spills process's note; its own note, which already leaves out site safety programs, is not changed.

## Result

- The core holds 573 processes, up from 556.
- The core gains 352 triples: 197 on the 17 new processes, 147 on the 29 new source records and 8 on the 4 existing processes (a scope note and a change note each). No triple leaves it.
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and V5 stays at 3. `check_taxonomy.py` fails only where B28's `taxonomy-known.csv` says: 4 failures, TX-3's 2 and TX-4's 2.

## The frozen batches

`../frozen.sha256` is rewritten by `../batch_suite.py freeze`, which is what that script is written to do. It freezes every batch but the newest, so with B36 the newest it freezes B29 for the first time, and it lists, as shared files, every file outside the batch folders that the build of the batch before the newest reads. That batch is now B29, the lane module, whose build reads the core and the process map (`../../ontology/core/core.ttl`, `../../migration/core-process-map.csv`), so both are listed. The script asks that a batch be frozen once it has merged and the full check has passed on it. The second part held: `freeze` ran every test of B3 to B29 and refuses when one fails. B29 is recorded as decided (DSBP-DEC-0102) on the branch this batch builds on; whether it has merged is for the pull request to state, since this branch cannot show it.

The side effect follows from the same design: the next core batch rewrites `core.ttl`, so until the next `freeze` every batch counts as changed and the fast lane runs every test. That is safe, since it only runs more tests; making the shared files a per-batch list would be a change to `batch_suite.py`, outside this batch.

## Tests

`test_b36_ehs_processes.py`:
- The 17 processes get the IDs, labels, parents, levels, schemes, notations, change notes, definitions and scope notes the files give, and cite exactly the sources their evidence rows name; the new source records carry what check V6 asks, and the two sources the core held are unchanged.
- Each boundary is written on both sides; the 4 existing processes gain one scope note and one change note each, and nothing else.
- A parent that is not a process, a level that is not one below the parent's, a label another process holds, an evidence ID of another key, a source in no list, a new source the core already holds, an existing process under a wrong label and a new process with no scope note are refused, each with a tamper test, and so is an evidence row with no passage unless its source is cited by link and title only, and a row of such a source that carries a passage.
- No 5-word run of the ISO 45001 text that the research and batch B7 quoted is in this batch's files or in a literal the batch adds; the test holds hashes of those runs, not the text.
- The term check covers all 17 processes, and no term it marks not backed is in a definition.
- Nothing else changes: the core is B28's plus the triples above, and the maps and the removals list are B28's.
- Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
- The README, the decision row, BUILD-STATUS and the dated note in B28's README state the figures, each computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test.
