# Batch B52: a scope note on actualization in the lane module

Status: applied as a candidate, DSBP-DEC-0132 (Decided (delegated under DSBP-DEC-0040)). `build_candidate.py` runs batch B29's build unchanged, adds one scope note to the operations lane and writes the lane module and its manifest, `../../ontology/lane/lane.ttl` and `../../ontology/lane/manifest.json`. B29's other outputs stay B29's.

## The owner's choice

Batch B29 placed DSBP-P-000295, Record Actual Quantities on Trades, in the operations lane, as 1.2 had it, and noted that the CCRO paper gives actualization to the back office. Batch B46 sent the question to the owner. In the lanes thread, the owner answered a recommendation to keep the process in the operations lane: "Sounds good to me." (2026-12-02 23:54 UTC). So the placement does not move. The one change is a scope note that says why it stays.

## The note

The note is one `skos:scopeNote` on the operations lane, `dsbp:lane/operations`:

> The cited white paper of the Committee of Chief Risk Officers (2002) lists actualization among the back office's functions (Section I, 3.3, and Section II, 1.4.1). DSBP-P-000295, Record Actual Quantities on Trades, stays in this lane by the owner's choice recorded in DSBP-DEC-0132: operations enters the actual quantities on the trades, and settlement (Settlements & Accounting, DSBP-P-000305, in the back office lane) uses them.

### Where it sits

B29 writes its notes on the module's own concepts: the class, the code list and the operations lane. It writes none on a placement, which the module states as a single `dsbp:officeLane` triple, and none on a process, which belongs to the core. So the note goes on the operations lane, beside B29's note on what the paper does and does not support.

It is a scope note, not a second `skos:note`: B29's note records an evidence gap, and this one says what the lane covers for actualization. The transport-mode module uses scope notes the same way.

### What it rests on

The note keeps to the two passages of the paper that B29 records for actualization, and quotes neither:

- Section I, 3.3, the back office's functions, which include actualization. B29's `quotes.csv` holds the sentence word for word.
- Section II, 1.4.1, Actualization, a back-office process. B29's `definition-terms.csv` reads it there.

The split of the work is the owner's choice, not the paper's. Operations enters the actual quantities and settlement uses them. The note attributes it to DSBP-DEC-0132. The process's own definition in the core supports the split: it brings the actual quantity delivered into each trade "so that the trade is invoiced and settled on actuals". Settlements & Accounting (DSBP-P-000305) is the back office lane's process.

The second opinion of 2026-12-02 (reviews/B46/actualization-second-opinion.md in the project files) read only vendor and practitioner pages, none of tier 1. One puts scheduling and operations inside the back office for physical trading. Another, a course advert and weak, has actuals updated at the cargo loading step. Neither is cited by the note. The CCRO paper remains the lane's only governance source, at tier 4. A source that meets the evidence rule is still owed for the operations lane, as B29 records.

## How the frozen batch is amended

B29 is frozen, and its build writes the lane module. Later core batches amend the core the same way: each builds on the one below, and the newest test takes over the byte comparison of the files. So this batch:

- names B29's build script (`BELOW`) and runs its `build()` unchanged;
- adds the one triple to B29's module and writes it again: the module grows from 71 triples to 72, and nothing else in it changes;
- rewrites B29's manifest with the module's new hash, the triple count and this decision after B29's;
- takes the byte comparison of `lane.ttl` and `manifest.json` over from B29's test. B29's test still compares its other written files, and its README notes the handover.

B46's README, which said the answer would be applied in B29's own build, has a dated note on the outcome.

## Tests

`test_b52_actualization_note.py`, written before the note was added and shown failing on the base:

- N-1 requires the exact `skos:scopeNote` on the operations lane. The replay fails if the note moves to a process. On 2026-12-08 the check of the current module was updated to allow the later scope notes on the `dsbp:officeLane` property (B193) and the `dsbp:OfficeLanes` scheme (B195). It still rejects extra notes on any other subject.
- N-2: the module is B29's build plus that triple, and DSBP-P-000295 is still in the operations lane. Fails on a copy with the placement moved or a second triple added.
- N-3: the note names the paper's two sections, quotes nothing, and attributes the split of the work to the owner's choice, not to the paper. Fails on a note that says the paper lists actualization among operations functions, or one that quotes. The sections are the ones B29's `quotes.csv` and `definition-terms.csv` record.
- N-4: the manifest is B29's with the new hash, the triple count and this decision.
- N-5: the module passes checks V1 to V9 in module mode (V8 left to the full check, as in B29's test without Java).
- N-6: the decision row, BUILD-STATUS and this README record the batch and the owner's answer, and B29's test and README hand the comparison on.
- N-7: the written files are what the script writes, byte for byte, the script writes only those two, and `scripts/check.sh` runs this test.
