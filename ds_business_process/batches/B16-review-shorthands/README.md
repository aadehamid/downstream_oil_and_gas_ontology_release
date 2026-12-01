# Batch B16: the rewrite of 1.2's editorial notes, part 4, the short forms of 1.2's review batches

Status: applied, DSBP-DEC-0087 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --shorthands-out` applies the batch on top of batch B15 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B17's script took over those files on top of this one's result (DSBP-DEC-0088), and writes this folder's `removed-shorthands.csv`. This batch's test took the byte comparison of the release files over from B15's (DSBP-DEC-0050) and handed it on to B17's; it still compares `removed-shorthands.csv` with a fresh run.

## Why

1.2's notes cite its review batches in two forms: in full ("the batch 31 distinction") and in a short form, the letter b and the batch's number ("b26 precedent", "b23/24 rows", "b10/15/16/20 line"). B15's README counts 239 of these on 113 concepts as "review shorthands", one for each b. A reader of the core cannot decode them. 1.2's handoff record for its definition review uses the short form for its review batches ("Contract Management (b09"), and 1.2's worklog records 42 review batches, 01 to 42. Every short form in the core sits in one of five fixed shapes, a single batch or a list of two, three, four or six, so it can be written out in the full form the core's other citations use, by rule, with every number and date kept and no claim changed.

This batch does not name the rules the batches stand for. The cited batches stay cited by number, as the core's other batch citations are, and each still resolves through batch B14's `removed-labels.csv`, which keeps the label each of these batches gave the notes it opened (its rule R1, 1.2's intake review). Naming each batch's rule in words needs a reading of each rule and is left for a later part (below).

## What changes

`rules.csv` lists 5 rules. Each is a regular expression applied to every scope note, editorial note, provenance and key input flow of a process, in order, longest list first, with its replacement and, for key input flows, the same replacement after "1.2's review ". Each states how many matches it makes and in how many values, and gives a real passage of B15's core that it must turn into its stated result.

| Rule | Matches | Was | Now |
|---|---|---|---|
| R1 | 1 | "the single-lifecycle test (b04/07/11/12/15/21 pattern)" | "the single-lifecycle test (batches 04/07/11/12/15/21 pattern)" |
| R2 | 6 | "neutrality applies (b10/15/16/20)" | "neutrality applies (batches 10/15/16/20)" |
| R3 | 3 | "the onboarding/credit/KYC chain (b28/b31/b34)" | "the onboarding/credit/KYC chain (batches 28/31/34)" |
| R4 | 29, in 26 values | "governance, approval, and publication (b11/12 exclusions carried forward)" | "governance, approval, and publication (batches 11/12 exclusions carried forward)" |
| R5 | 181, in 120 values | "the lease chain (contract b09, actualization b13, settlement ..." | "the lease chain (contract batch 09, actualization batch 13, settlement ..." |

A list keeps its numbers in their order and drops the second and later b's, which some lists carry ("b10/b23") and some do not ("b23/24"). A key input flow names what flows into a process, and there a bare "(batch 37)" could be read as a batch of product, so in key input flows each rule writes the batch as 1.2's review batch: "Daily reconciled positions (b37)" becomes "Daily reconciled positions (1.2's review batch 37)". 11 of the matches sit in key input flows, in 11 values on 10 processes. Elsewhere the citation sits in a note about 1.2's review, which names it as a batch of that review already ("per the batch 04 decision"). Each process the rules change gets the change note "Revised by batch B16 under DSBP-DEC-0087."

`removed-shorthands.csv` records each of the 220 replaced passages, one row per match with the process, the field, the rule, the batch numbers and the passage. The migration map gives each process's 1.2 IRI.

No IRI, concept or migration-map row changes, and every number and date stays. 220 matches, citing 278 batch numbers, change 147 values on 113 processes: 111 of the matches sit in scope notes, 79 in editorial notes, 19 in provenances and 11 in key input flows. (B15's count of 239 counted each b, so "b23/24" once and "b10/b23" twice.) All 113 were on the approved list for check V3 already, so none joins it. The core still has 556 processes, and 19 still cite nothing.

## Result

Check V5 does not change: 1,031 failures before and after. A short form is not a pattern V5 looks for. No literal of the core keeps a short form of 1.2's review batches, in either letter case; a "B" and a number is left only as one of DSBP's own batches ("batch B14", in the change notes and two notes).

## Still open

The rest of the rewrite of 1.2's editorial notes. These are the marks of 1.2's working method that its notes keep, counted on this batch's core:
- 804 batch citations on 339 concepts, among them the batch rules that notes cite ("the batch 31 distinction", "batches 23/24 rows"), whose anchors are in B14's `removed-labels.csv` and in 1.2; a list of batches counts once;
- 17 step names ("Step 4 modelling decisions") on 17;
- 4 playbook step references ("playbook step 7") on 2;
- 29 option letters ("Option A") on 25;
- the old process codes ("CM-1-1-4"), in scope notes and input flows as well as notes.

The batch citations grow from B15's 566 on 270 because the 220 short forms join them, written out, and because B15's count read "batch" and a number only, not "batches" and a number (18 such citations on B15's core). The option letters stay: each names which option of a question of 1.2's the decision owner or the subject matter expert chose ("Q2 decision (the decision owner, Option A)"), and the options themselves are written only in 1.2, so the letter cannot be named in words by rule.

B6's 12 source comments call the predecessor "1.2", and the core does not introduce it yet; the same is true of B11's to B15's new passages and of this batch's 11 key input flows that say "1.2's review batch". They wait for the slice that rewrites the core's title and description, which names 1.2 there once. (Note of 2026-12-01: B17, DSBP-DEC-0088, names it in the core's description; the title stays the owner's. Note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.)

## Tests

`test_b16_review_shorthands.py` was written before the release files were rebuilt, and failed on them until they were:
- `rules.csv` is the 5 rules above, 220 matches, each with the pattern and replacement the test writes out itself, and in key input flows that replacement after "1.2's review ". No key input flow keeps a bare batch citation in any letter case; 11 cite 1.2's review batches, in 11 values on 10 processes.
- The README's counts of what changes (the table, and the matches, batch numbers, values, processes and fields) are what the build has. A rule with no ID of its own, a pattern that does not compile or matches no short form, a count that is not a whole number of 1 or more, more values than matches, no reason, or an example it does not turn into its stated result, that keeps a short form or changes a number or date, is refused.
- A rule whose matches or values on B15's core are not the ones it states is refused, and so is one that drops a number.
- On the built core, no literal keeps a short form in either letter case, except DSBP's own batches after the word "batch"; each changed literal equals the old one with the rules applied, written out again in the test, with the same language tag and datatype, and nothing else changed; every number and date is kept.
- `removed-shorthands.csv` is what the script writes, byte for byte: 220 rows, 278 batch numbers, each passage in its process's field on B15's core and gone from the built core. Every batch number it cites is one of the batches whose labels B14's `removed-labels.csv` keeps.
- V5 stays at 1,031, with the same failures.
- No IRI, process or map row changes; only the four fields and change notes differ from B15's core, 113 processes, 147 values.
- None joins the approved list and 113 were on it; 556 processes, 19 citing nothing.
- The "Still open" counts are what the built core holds, read from the README's own lines.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The release files and `removed-shorthands.csv` equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B15's test, and handed on to B17's test, DSBP-DEC-0088, and from it to B19's, DSBP-DEC-0090); `removed-shorthands.csv` still equals a fresh run here.
