# Batch B14: the rewrite of 1.2's editorial notes, part 2, the batch numbers

Status: applied, DSBP-DEC-0085 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --labels-out` applies the batch on top of batch B13 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B15's script took over those files on top of this one's result (DSBP-DEC-0086), and writes this folder's `removed-labels.csv`. This batch's test took the byte comparison of the release files over from B13's (DSBP-DEC-0050) and handed it on to B15's; it still compares `removed-labels.csv` with a fresh run.

## Why

1.2 approved its rows in numbered review batches (its worklog records 42, 01 to 42; the labels in the core run from 02 to 42), and then renamed some of them in numbered batches of its naming pass. Its notes keep those numbers. A batch number is a mark of 1.2's working method. In B13's core, the label a note opens with was also the anchor for the notes that cite a batch by its number ("the batch 12 EOM binding"): a reader could find the rows that batch approved. This batch removes the labels and leaves the citations, so that anchor leaves the core. Each removed label stays in this folder's `removed-labels.csv`, one row per label with the process, the field, the rule, the batch, the date and the passage, and in 1.2's own text, which each process's migration-map row reaches by its 1.2 IRI. B13's README counts 1,091 batch numbers on 482 concepts. Most of them, 525, are of one of two fixed forms that only label a note with the batch and its date. Those can go by rule, with the date kept, and no claim changes. The rest cite a batch's rule from inside another note ("the batch 31 distinction"); naming each such rule in words needs a reading of 1.2's record, so they wait for a later part.

## What changes

`rules.csv` lists 2 rules. Each is a regular expression applied to every editorial note and provenance of a process. Each states how many matches it makes and in how many values, and gives an example that it must turn into its stated result.

| Rule | Matches | Was | Now |
|---|---|---|---|
| R1 | 478, each at the start of a note or provenance | "Batch 17 (2026-09-20). Inbound leg intake ..." | "1.2's intake review of 2026-09-20. Inbound leg intake ..." |
| R2 | 47, inside a note on 1.2's naming pass | "naming pass — generic-operational Batch 5 (2026-09-21): renamed from ..." | "naming pass — generic-operational batch of 2026-09-21: renamed from ..." |

The number goes from the core and the date stays. The script writes `removed-labels.csv`, 525 rows, one for each removed label, and 1.2 keeps the number in its own text. R2 keeps the kind of naming-pass batch ("generic-operational", "normalization-only mechanical"), which says why the row was renamed.

Each process the rules change gets the change note "Revised by batch B14 under DSBP-DEC-0085."

No IRI, concept or migration-map row changes, and every date stays. 525 matches change 480 values on 480 processes. 388 of the processes join the approved list for check V3; the other 92 were on it already. The core still has 556 processes, and 19 still cite nothing.

## Result

Check V5 does not change: 1,031 failures before and after. A batch number is not a pattern V5 looks for. No note or provenance of a process opens with a batch number any more.

## Still open

The rest of the rewrite of 1.2's editorial notes. These are the marks of 1.2's working method that its notes keep, counted on this batch's core:
- The anchors of the batch citations: the core keeps 566 batch numbers on 270 concepts (below), and those that cite an intake batch (every number from 2 to 41 that the core still cites) no longer have the labelled rows they point to in the core. 89 processes cite the batch their own note used to open with. Until a later part names each cited rule in words, a reader resolves a citation through `removed-labels.csv` or 1.2. Two other cited numbers had no label in B13's core either: the naming pass's scope-ambiguity Batch 1, whose labels stay in the core, and review batch 01, which labelled no row of the core and is cited twice.
- 566 batch numbers on 270 concepts, among them the batch rules that notes cite ("the batch 31 distinction", "batch 07's Forecast Revenue"), the 33 scope-ambiguity batches of the naming pass, which carry option letters as well ("scope-ambiguity Batch 1 (A+B+C, ...)"), and the batches of 1.2's other passes;
- 239 review shorthands such as "b26 precedent" on 113;
- 123 step names ("Step 3d") on 121;
- 29 option letters ("Option A") on 25;
- the old process codes ("CM-1-1-4"), in scope notes and input flows as well as notes.

A cited batch number and a review shorthand point to the same thing: the rule a batch of 1.2's review set. The part that takes them reads 1.2's record for each and names the rule in words.

B6's 12 source comments call the predecessor "1.2", and the core does not introduce it yet; the same is true of B11's to B13's new passages and of this batch's. They wait for the slice that rewrites the core's title and description, which names 1.2 there once. (Note of 2026-12-01: B17, DSBP-DEC-0088, introduces 1.2 in the core's description; the title stays the owner's. Note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.)

## Tests

`test_b14_batch_numbers.py` was written before the release files were rebuilt, and failed on them until they were:
- `removed-labels.csv` is what the script writes, byte for byte: 525 rows, 478 for R1 and 47 for R2, each passage in its process's field on B13's core and gone from the built core; every batch number the built core still cites is an R1 batch in the file, except the naming pass's scope-ambiguity Batch 1 and review batch 01 (2 citations), which had no label in B13's core either; 89 processes cite the batch they were labelled with.
- `rules.csv` is the 2 rules above, 525 matches. A rule with no ID of its own, a pattern that does not compile or names no batch, a count that is not a whole number of 1 or more, more values than matches, no reason, or an example it does not turn into its stated result, that keeps a batch number or changes a date, is refused.
- On the built core, no editorial note or provenance of a process keeps a match of either rule, and each changed literal equals the old one with the rules applied, written out again in the test, with the same language tag and datatype, and nothing else changed; every date is kept.
- A rule whose matches or values on B13's core are not the ones it states is refused, and so is one that changes a date.
- V5 stays at 1,031, with the same failures.
- No IRI, process or map row changes; only editorial notes, provenances and change notes differ from B13's core, 480 processes.
- 388 processes join the approved list and 92 were on it; 556 processes, 19 citing nothing.
- The "Still open" counts are what the built core holds, read from the README's own lines.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B13's test, and handed on to B15's test, DSBP-DEC-0086, and from it to B16's, DSBP-DEC-0087, and to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090); `removed-labels.csv` still equals a fresh run here.
