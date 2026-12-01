# Batch B23: the company passages in seven scope notes become examples

Status: applied, DSBP-DEC-0094 (proposed, delegated under DSBP-DEC-0040, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B22 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B22's (DSBP-DEC-0050); B22's test keeps comparing its own `dispositions.csv`.

## Why

After batch B22, check V5 (company neutrality) fails on 13 places: the ontology's own IRI and its 2 version IRIs, which the release settles; the definition of the reference-model assumption; and 9 failures on 7 scope notes. Those 7 scope notes name one company, MPC, its affiliate MPLX or its former retail brand Speedway, and cite the company's own filings. GOAL.md's done line 4 lets a company name stand in `skos:example` and nowhere else in the reference. So each passage moves out of the scope note and becomes the same process's example, with its citation, and the scope note keeps what holds for any company.

## What changes

`texts.csv` has one row for each of the 7 scope notes: the passage taken out (`old`, which must occur exactly once in one of the process's scope notes), what stands in its place (`new`), the example and the reason.

| Process | Company passage | Example |
|---|---|---|
| DSBP-P-000114 Reconcile Movement Losses and Gains | How gains and losses arise and how an imbalance is carried and settled (MPLX FY2025 Form 10-K, Note 2, Imbalances) | The passage itself |
| DSBP-P-000347 Manage Environmental Credits and Clean-Fuel Incentives | MPC's renewable diesel generates RINs, 45Z tax credits and LCFS credits (MPC FY2025 Form 10-K, Item 1) | The passage itself |
| DSBP-P-000359 Crude/Feed Supply Chain Management | "such as refined soybean oil (MPC FY2025 Form 10-K, renewable diesel section)" | Restated: "Refined soybean oil is a renewable feedstock for renewable diesel (...)" |
| DSBP-P-000360 Crude/Feed Quality Management | MPC's refineries are integrated with each other, and intermediate products move between them (MPC FY2025 Form 10-K, Item 1) | The passage itself |
| DSBP-P-000365 Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence | MPC's supplier feedstock information compliance commitment (MPC CDP Climate Change 2023 response) | The passage itself |
| DSBP-P-000473 Network Design (Retail) | MPC runs no company-operated retail since it sold Speedway in 2021 (MPC FY2025 Form 10-K, Item 1) | The passage itself |
| DSBP-P-000657 Manage Intercompany Invoicing | "such as the per-barrel fees MPC's Refining & Marketing segment paid MPLX ($3.69 per barrel in 2025, MPC FY2025 Form 10-K, Item 7)" | Restated: "The per-barrel fees MPC's Refining & Marketing segment paid MPLX: $3.69 per barrel in 2025 (...)" |

5 examples are the passage itself. 2 restate it as a sentence of their own, since the passage was part of a sentence. 2 scope notes gain words in the place of the passage:
- DSBP-P-000365: "The rules set the minimum" becomes "The rules set the minimum evidence", since the sentence before it, which said what the minimum was of, becomes the example.
- DSBP-P-000657: "such as the per-barrel fees MPC's Refining & Marketing segment paid MPLX (...)" becomes "such as a per-barrel fee a refining segment pays its logistics affiliate".

No other text changes and no claim is added. No source changes: each example cites, in its own words, the filing the scope note cited, and the public sources the scope notes cite stay. Each example keeps the scope note's language tag. Each of the 7 processes gets the change note "Revised by batch B23 under DSBP-DEC-0094." and is on the approved list for check V3 (DSBP-P-000114 joins it; the other 6 were on it from earlier batches). No IRI and no migration-map row changes.

The core gains 14 triples, 7 examples and 7 change notes, and the 7 scope notes are replaced. It still has 556 processes, and 19 still cite nothing.

## Result

V5 falls from 13 to 4, losing only the 9 scope-note failures and gaining none. Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds with B22's known failures, unchanged.

## What stays

- 3 of V5's 4 failures are the ontology's own IRI and its 2 version IRIs, which the release settles.
- The fourth is the reference-model assumption's definition, "No verified MPC procedure supports it". Check V6 requires a complete public source for a changed definition, and this value of the project's own evidence-basis list has none (batch B17's README). Since batch B22 nothing in the core uses the value, and the list waits for its own disposition in the relationship batch (DSBP-DEC-0093), which may retire it, or for a rule on code-list values.

## Tests

`test_b23_scope_note_examples.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `texts.csv` is refused when a row breaks a rule: a repeated or non-process subject, a passage that names no company term, a new passage that keeps one, an example that names a company-built system, or a dropped date.
- Each scope note is B22's with exactly the row's passage replaced, compared as a whole literal with its language tag and datatype; each example is the row's text with the scope note's language tag; 5 examples are the passage itself, and every example keeps the citation the passage gave.
- The core is B22's plus exactly the 7 new scope notes, 7 examples and 7 change notes, less the 7 old scope notes; nothing else changes. The maps and the removals list are B22's, and the approved list is B22's plus the 7 processes.
- V5 falls from 13 to 4, losing only the 9 scope-note failures; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The README, the decision row, BUILD-STATUS and the earlier batches' dated notes state the figures.
- The release files are what `build_candidate.py` writes, byte for byte.
