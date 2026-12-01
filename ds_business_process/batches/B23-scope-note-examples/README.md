# Batch B23: the company passages in seven scope notes leave them, 3 kept as quoted examples

Status: applied, DSBP-DEC-0094 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out --removed-out` applies the batch on top of batch B22 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`, and this folder's `removed-passages.csv`. This batch's test takes the byte comparison of those files over from B22's (DSBP-DEC-0050); B22's test keeps comparing its own `dispositions.csv`. (Note of 2026-12-01: batch B24's test takes the release files over, DSBP-DEC-0095, and this test keeps comparing `removed-passages.csv`.)

## Why

After batch B22, check V5 (company neutrality) fails on 13 places: the ontology's own IRI and its 2 version IRIs, which the release settles; the definition of the reference-model assumption; and 9 failures on 7 scope notes. Those 7 scope notes name one company, MPC, its affiliate MPLX or its former retail brand Speedway, and cite the company's own filings.

The rule comes from three places. GOAL.md's done line 4 lets a company name stand in `skos:example` and nowhere else in the reference. VISION.md lines 12 and 13 say what such an example is: nothing internal to a company appears, not even as an example, and a company appears as the publisher of a cited source, "as a named, quoted example of a definition it published", or in the migration map. DSBP-DEC-0043 (H-1) records the owner's words: "we can quote companies own definitions as example as long as they are public".

This batch reads that rule as follows: a company's published words about its own work may stand as the example of the process they describe, quoted and attributed in the sentence to the company, the filing and its section. None of the 3 quotations is a definition in the strict sense; each says how one company does the work the process names. That reading is a judgement call the owner can reverse (DSBP-DEC-0040 reserves the reference and company split to the owner). A paraphrase does not qualify, so a passage whose filing's own words the repository does not hold is dropped.

This is why B22 and B23 differ. B22's README says one organization's order of work "is dropped, not kept as an example": those orders came from the source author's answers, which are internal to that company. B23's passages cite public filings, so the ones the repository can quote stay as quotations.

## What changes

`texts.csv` has one row for each of the 7 scope notes: the passage taken out (`old`, which must occur exactly once in one of the process's scope notes), what stands in its place (`new`), the example, the quote's source (`quote_source`, a file and row of `business_architecture/reference/mpc/`, the predecessor's record of the filings) and the reason. An empty example drops the passage.

| Process | Company passage | Disposition |
|---|---|---|
| DSBP-P-000114 Reconcile Movement Losses and Gains | How gains and losses arise and how an imbalance is carried and settled (MPLX FY2025 Form 10-K, Note 2, Imbalances) | Quoted: MPLX LP's 10-K, Note 2, row LG-01 |
| DSBP-P-000347 Manage Environmental Credits and Clean-Fuel Incentives | MPC's renewable diesel generates RINs, 45Z tax credits and LCFS credits (MPC FY2025 Form 10-K, Item 1) | Quoted: MPC's 10-K, Item 1, Renewable Diesel, row FT-03, with the filing's "when sold in California or similar markets" |
| DSBP-P-000359 Crude/Feed Supply Chain Management | "such as refined soybean oil (MPC FY2025 Form 10-K, renewable diesel section)" | Dropped: no words of the filing in the repository name refined soybean oil as a feedstock |
| DSBP-P-000360 Crude/Feed Quality Management | MPC's refineries are integrated with each other, and intermediate products move between them (MPC FY2025 Form 10-K, Item 1) | Quoted: MPC's 10-K, Item 1, row LG-02 |
| DSBP-P-000365 Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence | MPC's supplier feedstock information compliance commitment (MPC CDP Climate Change 2023 response) | Dropped: the release has no source record for the CDP response |
| DSBP-P-000473 Network Design (Retail) | MPC runs no company-operated retail since it sold Speedway in 2021 (MPC FY2025 Form 10-K, Item 1) | Dropped: as an example it would be a counter-example |
| DSBP-P-000657 Manage Intercompany Invoicing | "such as the per-barrel fees MPC's Refining & Marketing segment paid MPLX ($3.69 per barrel in 2025, MPC FY2025 Form 10-K, Item 7)" | Dropped: the repository records the figure, not the filing's words |

3 examples quote the filing and 4 passages are dropped. Each example has the form `MPC's FY2025 Form 10-K (Item 1) says: "..."`: the quote is in its source row word for word, and the attribution names the company, the filing and each part of the citation the passage gave. Each dropped passage is in `removed-passages.csv`, with the citation it gave and the reason.

Each new scope note is the old one with the passage removed and no word added, except in 2 scope notes that gain words in the place of the passage, pinned in the script:
- DSBP-P-000365: "The rules set the minimum" becomes "The rules set the minimum evidence", since the sentence before it, which said what the minimum was of, leaves.
- DSBP-P-000657: "such as the per-barrel fees MPC's Refining & Marketing segment paid MPLX (...)" becomes "such as a per-barrel fee a refining segment pays its logistics affiliate". The scope note keeps the rule that a disclosed figure is an aggregate expense for a period, not a tariff.

No claim is added and no source changes: the public sources the scope notes cite stay, and each example names in its own sentence the filing the scope note cited. Each example keeps the scope note's language tag. Each of the 7 processes gets the change note "Revised by batch B23 under DSBP-DEC-0094." and is on the approved list for check V3 (DSBP-P-000114 joins it; the other 6 were on it from earlier batches). No IRI and no migration-map row changes.

The core gains 10 triples, 3 examples and 7 change notes, and the 7 scope notes are replaced. It still has 556 processes, and 19 still cite nothing.

## Result

V5 falls from 13 to 4, losing only the 9 scope-note failures and gaining none. Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds with B22's known failures, unchanged.

## What stays

- 3 of V5's 4 failures are the ontology's own IRI and its 2 version IRIs, which the release settles.
- The fourth is the reference-model assumption's definition, "No verified MPC procedure supports it". Check V6 requires a complete public source for a changed definition, and this value of the project's own evidence-basis list has none (batch B17's README). Since batch B22 nothing in the core uses the value, and the list waits for its own disposition in the relationship batch (DSBP-DEC-0093), which may retire it, or for a rule on code-list values. (Note of 2026-12-01: batch B26, DSBP-DEC-0097, drops it with the list's rewrite, as the owner chose, so V5 counts 3.)
- The quotations are checked against the predecessor's record of the filings, not against the filings themselves.
- DSBP-P-000114's scope note no longer says what the gains and losses are or how an imbalance is settled; API MPMS Chapter 23 may support a generic sentence in a later batch. DSBP-P-000365's example can return as a quotation once the CDP response is read for this project and listed with its address and access date (DSBP-DEC-0062).

## Tests

`test_b23_scope_note_examples.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `texts.csv` is refused when a row breaks a rule: a repeated or non-process subject, a passage that names no company term or cites no filing, a new passage that keeps a company term, adds a word beyond the pinned ones or drops a date, or an example that is not its source's words, attributed to the company, filing and section the passage cited, or that names a company-built system. A tamper test for each.
- Each scope note is B22's with exactly the row's passage replaced, compared as a whole literal with its language tag and datatype; each example's full text is pinned and its quote is found word for word in its source row; the dropped passages are `removed-passages.csv`'s rows.
- The core is B22's plus exactly the 7 new scope notes, 3 examples and 7 change notes, less the 7 old scope notes; nothing else changes. The maps and the removals list are B22's, and the approved list is B22's plus the 7 processes.
- V5 falls from 13 to 4, losing only the 9 scope-note failures; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The README, the decision row, BUILD-STATUS and the earlier batches' dated notes state the figures.
- The release files and `removed-passages.csv` are what `build_candidate.py` writes, byte for byte.
