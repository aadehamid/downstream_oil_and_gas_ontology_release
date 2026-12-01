# Batch B11: the predecessor's working traces leave the core's texts

Status: applied, DSBP-DEC-0082 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B10 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B12's script took over those files on top of this one's result (DSBP-DEC-0083). This batch's test took the byte comparison over from B10's (DSBP-DEC-0050) and handed it on to B12's.

## Why

Check V5 (company neutrality) fails on 1,127 places in B10's core: 1,019 IRIs in the predecessor's namespace, which is the owner's to settle (note of 2026-12-01: the owner approved moving them to the new namespace on the decision card of 2026-12-01, in batches; batch B20, DSBP-DEC-0091, moves the module's 104 terms, its properties, classes and code lists, so 915 such IRIs remained; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain), and 108 literals. This batch is the first slice of the literals. It takes the passages that cite the predecessor's own working records by a change-proposal code or a file name. A reader outside the predecessor cannot follow either, and fixing them needs no new source and changes no claim: each new passage keeps the decision date the old one cited, and KPI Store 1.2 keeps the code or file name.

## What changes

`passages.csv` replaces 80 passages, each exactly once in its field:

| What | Where | Old | New |
|---|---|---|---|
| Change-proposal code in provenance | 13 fuels-logistics processes (DSBP-P-000690 to 000702) | (MPC-P01, fuels logistics) | (fuels logistics) |
| | 5 turnaround processes (DSBP-P-000703 to 000707) | (MPC-P02b, turnaround coordination) | (turnaround coordination) |
| | DSBP-P-000347 to 000349 | (MPC-P05, environmental credits) | (environmental credits) |
| | DSBP-P-000603 | (MPC-P10.1, customer onboarding) | (customer onboarding) |
| Change-proposal code in change notes | 23 renamed processes (DSBP-P-000296, 000636, 000656, and 20 of 000402 to 000425: all but 000406, 000411, 000416 and 000421) | , by MPC-P12 (the decision of 2026-10-26). | , by the decision of 2026-10-26. |
| | DSBP-P-000688 | MPC-P02b populated it ... (the decision of 2026-10-18), and | The decision of 2026-10-18 populated it ..., and |
| Change-proposal code in scope notes | DSBP-P-000213 | ; MPC-P03 coverage check, (the proposal's file path) (the decision of 2026-10-18). | ; from the coverage check of these transfers (the decision of 2026-10-18). |
| | DSBP-P-000347 | Item 1). the decision of 2026-10-18, MPC-P05. | Item 1). The note follows the decision of 2026-10-18. |
| | DSBP-P-000359 | (the decision of 2026-10-18, MPC-P04). | (the decision of 2026-10-18). |
| | DSBP-P-000360 | MPC-P03 coverage check, the decision of 2026-10-19. | The note follows the decision of 2026-10-19. |
| | DSBP-P-000473 | (the decision of 2026-10-18, MPC-P07). | (the decision of 2026-10-18). |
| | DSBP-P-000657 | (the decision of 2026-10-18, MPC-P08). | (the decision of 2026-10-18). |
| | DSBP-P-000603 | trading counterparties. MPC-P10.1 (the decision of 2026-10-23). | trading counterparties (the decision of 2026-10-23). |
| | DSBP-P-000688 | (the decision of 2026-10-18, MPC-P02b). | (the decision of 2026-10-18). |
| Script name in an editorial note | DSBP-P-000484 | the single BLOCKING finding of (the validation script's file name) | the single blocking finding of 1.2's workbook validation script |
| File name in citations | 15 module properties | step4-decisions.md, | 1.2's Step 4 modelling decisions, |
| | taxonomyLevel | step4-decisions.md:35-37 | 1.2's Step 4 modelling decisions, the design deltas adopted from external review |
| | 6 relationship properties | verb-predicate-mapping-v2.md, | 1.2's verb-to-predicate mapping, |
| | apqcMappingDecision, plannedChildNote, primaryPurpose | ledger-v2.md, | 1.2's modelling ledger, |

The citations keep their question or section and its date, such as "Q6 (approved 2026-09-22)". taxonomyLevel's old citation gave only line numbers, so its new one names the section those lines sit in, and 1.2 keeps the line numbers.

For each process a row changes, the batch adds the change note "Revised by batch B11 under DSBP-DEC-0082." The properties get none, since the core's properties carry no change notes; the decision record names them.

No IRI, concept or migration-map row changes. Each changed process's map row already carries its 1.2 IRI, and 1.2's own text keeps the codes and file names, so the trace back holds without a map note.

52 processes and 25 properties change. 36 of the processes and the 25 properties join the approved list for check V3; the other 16 processes were on it already. The core still has 556 processes, and 19 still cite nothing.

## Result

V5 falls by 76, from 1,127 to 1,051. 75 literals pass, and one of them, Refinery Production Planning and Scheduling's scope note (DSBP-P-000213), had failed twice, on a code and a file name. Five scope notes, DSBP-P-000347, 000359, 000360, 000473 and 000657, lose their code but still fail, on a company passage that waits for a public source.

## What stays

The 32 literal failures left need a new source, a rewording of what the text claims, or the owner:
- the scope notes that describe one company's practice or cite its 10-K (seven processes, DSBP-P-000114, 000347, 000359, 000360, 000365, 000473 and 000657; note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those passages out of the scope notes, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`);
- the core's title and description (note of 2026-12-01: B17, DSBP-DEC-0088, rewrites the description; the title waits for the owner, open question DSBP-Q-B17-1; note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090, which closes it);
- the definition of the reference-model assumption;
- the PTC codes in the predecessor's parking notes, on 13 processes; their notes also name working files, which V5 reports once the code is gone (note of 2026-12-01: batch B12 removes both, DSBP-DEC-0083);
- the 1,019 IRIs in the predecessor's namespace, since namespace hosting is reserved to the owner (DSBP-DEC-0040). (Note of 2026-12-01: the owner approved moving them to the new namespace on the decision card of 2026-12-01, in batches; batch B20, DSBP-DEC-0091, moves the module's 104 terms, its properties, classes and code lists, so 915 such IRIs remained; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain.)

## Still open

The new citations call the predecessor "1.2", which the core does not introduce. The slice that rewrites the core's title and description names it there once. (Note of 2026-12-01: B17, DSBP-DEC-0088, introduces 1.2 in the core's description; the title stays the owner's. Note of 2026-12-01: B19 applies the title the owner chose, DSBP-DEC-0090.)

## Tests

`test_b11_company_traces.py` was written before the release files were rebuilt, and failed on them until they were:
- `passages.csv` is the 80 rows above. A row with an ID that is neither neutral nor a property name, an unknown field, an empty or unchanged new passage, no reason, or other columns is refused. So is a row whose new passage still carries a trace or a company term, drops or changes a date, or repeats another row.
- Each passage is replaced. No change-proposal code or working file name of the slice is left in any literal of the core.
- V5 falls from 1,127 to 1,051 and gains no new failure. The failures gone are on exactly the changed subjects, apart from four processes whose one changed passage, a scope note, still fails (DSBP-P-000359, 000360, 000473 and 000657), and 32 literal failures are left.
- No IRI, process or map row changes. Only the passages' fields and the processes' change notes differ from B10's core.
- 52 processes and 25 properties change, 36 of the processes and the 25 properties join the approved list, and 19 processes still cite nothing.
- A row that does not match B10's core (an unknown process or property, or a passage not found once) is refused.
- The release checks pass, and the taxonomy gate holds.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B10's test, and handed on to B12's test, DSBP-DEC-0083, and from it to B13's, DSBP-DEC-0084, and to B14's, DSBP-DEC-0085, and to B15's, DSBP-DEC-0086, and to B16's, DSBP-DEC-0087, and to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090).
