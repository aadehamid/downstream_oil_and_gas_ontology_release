# Batch B15: the rewrite of 1.2's editorial notes, part 3, the step names

Status: applied, DSBP-DEC-0086 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --steps-out` applies the batch on top of batch B14 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B16's script took over those files on top of this one's result (DSBP-DEC-0087), and writes this folder's `removed-steps.csv`. This batch's test took the byte comparison of the release files over from B14's (DSBP-DEC-0050) and handed it on to B16's; it still compares `removed-steps.csv` with a fresh run.

## Why

1.2 built its taxonomy in numbered steps, and its notes name them: "Step 3d naming pass", "the Step 3d tree pass", "the Step 3b human gate". A step number is a mark of 1.2's working method. 1.2's worklog names each step: step 3b is its definition triangulation, which ended at a human gate, and step 3d is its tree reconciliation, which began with a naming pass and ended with a consolidated tree pass. B14's README counts 123 step names on 121 concepts, written "Step" and a number. The notes also name steps in two shorter forms that count missed: a bare "3b" ("scored STRONG at 3b", 18 times, and "Workbook 3b review note", once), and "step 7" of a playbook (4 times on 2 processes). 125 of these, on 118 processes, sit in editorial notes and provenances in one of seven fixed forms, and the step can be named in words by rule, with no claim changed and every date kept. No note in the core cites a step this batch removes by its number, so, unlike B14's batch labels, no anchor leaves the core. Each removed passage still stays in this folder's `removed-steps.csv`, one row per match with the process, the field, the rule, the step and the passage, and 1.2 keeps the numbers in its own text, which each process's migration-map row reaches by its 1.2 IRI.

## What changes

`rules.csv` lists 7 rules. Each is a regular expression applied to every editorial note and provenance of a process, in order. Each states how many matches it makes and in how many values, and gives a real passage of B14's core that it must turn into its stated result.

| Rule | Matches | Was | Now |
|---|---|---|---|
| R1 | 96, in 95 values | "Step 3d naming pass — scope-ambiguity Batch 1 (A+B+C, ..." | "1.2's naming pass — scope-ambiguity Batch 1 (A+B+C, ..." |
| R2 | 3 | "Revived by the Step 3d tree pass, not by a definition batch." | "Revived by 1.2's tree pass, not by a definition batch." |
| R3 | 2 | "Step 3d tree pass for 1.2's change that moved nodes out of Refinery Planning (2026-09-21)" | "1.2's tree pass for its change that moved nodes out of Refinery Planning (2026-09-21)" |
| R4 | 4 | "was REJECTED at the Step 3b human gate as circular validation" | "was REJECTED at the human gate of 1.2's definition triangulation as circular validation" |
| R5 | 1 | "that is a cosmetic Step 3d item, not a re-definition" | "that is a cosmetic item of 1.2's tree reconciliation, not a re-definition" |
| R6 | 18 | "APQC 10759 'Manage cash' scored STRONG at 3b but NO SOURCE" | "APQC 10759 'Manage cash' scored STRONG in 1.2's definition triangulation but NO SOURCE" |
| R7 | 1 | "Workbook 3b review note confirmed: APQC 'Develop KM strategy'" | "1.2's definition-triangulation review note confirmed: APQC 'Develop KM strategy'" |

R3 takes the passages that already name 1.2's change (batch B12's wording), so "its" keeps 1.2 from being named twice; R2 runs first and takes the passages that open "the Step 3d tree pass". R6 and R7 take the bare "3b": 1.2's step 3b scored each node's best APQC candidate and kept its review notes in a review sheet (1.2's worklog, Step 3b).

Each process the rules change gets the change note "Revised by batch B15 under DSBP-DEC-0086."

No IRI, concept or migration-map row changes, and every date stays. 125 matches change 118 values on 118 processes. All 118 were on the approved list for check V3 already, so none joins it. The core still has 556 processes, and 19 still cite nothing.

## Result

Check V5 does not change: 1,031 failures before and after. A step name is not a pattern V5 looks for. No editorial note or provenance of a process names step 3b or 3d any more, in any form. Two still name "step 7" of a playbook (below).

## Still open

The rest of the rewrite of 1.2's editorial notes. These are the marks of 1.2's working method that its notes keep, counted on this batch's core:
- 566 batch numbers on 270 concepts, among them the batch rules that notes cite ("the batch 31 distinction"), whose anchors are in B14's `removed-labels.csv` and in 1.2;
- 239 review shorthands such as "b26 precedent" on 113;
- 17 step names ("Step 4 modelling decisions") on 17;
- 4 playbook step references ("playbook step 7") on 2;
- 29 option letters ("Option A") on 25;
- the old process codes ("CM-1-1-4"), in scope notes and input flows as well as notes.

The 17 step names left are not notes. 16 are the citations of 16 module properties, which name a document of 1.2 by its title, "1.2's Step 4 modelling decisions" (batch B11's wording); renaming them belongs with the slice that rewrites the core's title and description and introduces 1.2. (Note of 2026-12-01: B17, DSBP-DEC-0088, introduces 1.2 in the core's description and renames none of the 16; they stay as they are, since the core now introduces 1.2, and the title waits for the owner; note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.) One is "(Step 3b)" in the definition of the class for an APQC mapping decision, a definition that the batch rewriting class definitions takes. The 4 playbook step references, in one editorial note, one provenance and two scope notes of DSBP-P-000109 and DSBP-P-000118, are left: they name step 7 of a playbook as the holder of an open question on loss-control ownership, and 1.2's records do not say plainly which playbook and which step 7 they mean (its playbook's own section 7 is on how the team works, and its Step 7 built the modules), so naming them in words is not mechanical.

B6's 12 source comments call the predecessor "1.2", and the core does not introduce it yet; the same is true of B11's to B14's new passages and of this batch's. They wait for the slice that rewrites the core's title and description, which names 1.2 there once. (Note of 2026-12-01: B17, DSBP-DEC-0088, introduces 1.2 in the core's description; the title stays the owner's. Note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.)

## Tests

`test_b15_step_names.py` was written before the release files were rebuilt, and failed on them until they were:
- `rules.csv` is the 7 rules above, 125 matches, each with the pattern and replacement the test writes out itself. A rule with no ID of its own, a pattern that does not compile or names no step, a count that is not a whole number of 1 or more, more values than matches, no reason, or an example it does not turn into its stated result, that keeps a step number or changes a date, is refused.
- A rule whose matches or values on B14's core are not the ones it states is refused, and so is one that changes a date.
- On the built core, no editorial note or provenance of a process names a step by its number in any form ("Step 3d", "step 7", a bare "3b") except the 2 that name step 7 of a playbook, and each changed literal equals the old one with the rules applied, written out again in the test, with the same language tag and datatype, and nothing else changed; every date is kept.
- `removed-steps.csv` is what the script writes, byte for byte: 125 rows, each passage in its process's field on B14's core and gone from the built core, all of steps 3b and 3d. No literal of the built core names step 3d; step 3b is left only in the one class definition, and step 4 only in the 16 citations, and step 7 only in the 4 playbook references.
- V5 stays at 1,031, with the same failures.
- No IRI, process or map row changes; only editorial notes, provenances and change notes differ from B14's core, 118 processes.
- None joins the approved list and 118 were on it; 556 processes, 19 citing nothing.
- The "Still open" counts are what the built core holds, read from the README's own lines.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The release files and `removed-steps.csv` equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B14's test, and handed on to B16's test, DSBP-DEC-0087, and from it to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090); `removed-steps.csv` still equals a fresh run here.
