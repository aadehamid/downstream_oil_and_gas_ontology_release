# Batch B17: the core's description introduces its predecessor

Status: applied, DSBP-DEC-0088 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B16 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B19's script took over those files on top of this one's result (DSBP-DEC-0090). This batch's test took the byte comparison over from B16's (DSBP-DEC-0050) and handed it on to B19's (note of 2026-12-01).

## Why

The core's description said it held "Governed definitions of MPC's business processes". It named the company that KPI Store 1.2 modelled, and check V5 failed on it. Batches B11 to B16 named 1.2's working traces in words ("1.2's naming pass", "1.2's intake review"), and B6's 12 source comments call the predecessor "1.2", but the core introduced 1.2 nowhere, so a reader of the core could not tell what "1.2" is.

## What changes

`texts.csv` lists 1 replacement, a whole text. The test writes its old and new text out itself.

| Subject | Field | Was | Now |
|---|---|---|---|
| the core (the ontology header) | `dcterms:description` | "Governed definitions of MPC's business processes: identity, hierarchy, relationships, and lifecycle." | "Governed, company-agnostic definitions of downstream oil and gas business processes: identity, hierarchy, relationships, and lifecycle. Generalized from the core module of KPI Store 1.2, which defined one company's business processes and which this module's notes call "1.2"; the migration map pairs each process's 1.2 IRI with its neutral ID." |

Each claim of the new text is already recorded: "company-agnostic" and "downstream oil and gas business process" are the goal's aim (DSBP-DEC-0014, GOAL.md), "generalized from KPI Store 1.2" is the goal's and `ds_business_process/README.md`'s, the predecessor's description named one company's business processes, and the migration map pairs each old IRI with one neutral ID (DSBP-DEC-0031). The goal's "industry-validated" is left out: it is what the release must show, not yet what the core is.

The core now introduces 1.2 once, so B6's 12 source comments and B11's to B16's passages that call it "1.2" need no change of their own.

No IRI, process, concept or migration-map row changes. The core (its local ID, `core`) joins the approved list for check V3. No change note is added, since the ontology header carries none. The core still has 556 processes, and 19 still cite nothing.

## Result

V5 falls from 1,031 to 1,030: the description's failure goes, and none is new.

## Left, and why

- **The title**, "MPC Core Process Ontology", still names the company, and V5 still fails on it. DSBP-DEC-0040's reserved list does not name the title, but renaming the ontology was put to the owner on the decision card of 2026-12-01 (recommended: "Downstream Oil and Gas Business Process Ontology: Core"), and the title waits for that answer (open question DSBP-Q-B17-1). (Note of 2026-12-01: the owner chose that title on the card; batch B19 applies it, DSBP-DEC-0090, and DSBP-Q-B17-1 is closed.)
- **The definition of the reference-model assumption**, one of the evidence bases, still says "No verified MPC procedure supports it", and V5 still fails on it. Check V6 requires a complete public source for any changed definition, and this value of the project's own code list has none, so rewording it waits for a rule on code-list values. (Note of 2026-12-01: batch B26, DSBP-DEC-0097, drops the value with the evidence-basis list's rewrite, as the owner chose, so V5 no longer fails on it.)
- **The core's `dcterms:rights`**, which still reads as the predecessor's proprietary notice, its dates and its version. The licence (CC BY 4.0 with the APQC/IBM notice, DSBP-DEC-0009) and the release are a later step.

## Still open

- The title and the reference-model assumption's definition (above), 2 of V5's 1,030 failures; the other 9 failures are on 7 scope notes that wait for a public source, and 1,019 are IRIs in the predecessor's namespace, which is the owner's to settle. (Note of 2026-12-01: batch B19, DSBP-DEC-0090, applies the title the owner chose, so V5 falls to 1,029, and the assumption's definition is the 1 of those failures left.) (Note of 2026-12-01: the owner approved moving them to the new namespace on the decision card of 2026-12-01, in batches; batch B20, DSBP-DEC-0091, moves the module's 104 terms, its properties, classes and code lists, so 915 such IRIs remained and V5 counted 925 failures; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained and V5 counted 669; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain and V5 counts 13.) (Note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those 7 scope notes' company passages out, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`, so their 9 failures pass and V5 counts 4.) (Note of 2026-12-01: batch B26, DSBP-DEC-0097, drops the reference-model assumption with the evidence-basis list's rewrite, which the owner chose, so V5 counts 3.)
- "KPI Store" now has two meanings in the core: the description uses "KPI Store 1.2" for the predecessor, and 46 other literals (scope notes, key input flows, provenances) use "KPI Store" for one company's KPI governance and its rules, such as "KPI Store governance". The name is not in the register of company terms; those 46 wait for the batch that rewrites 1.2's editorial notes or for a term rule. (Note of 2026-12-01: batch B18, DSBP-DEC-0089, records the 46 in `batches/B18-kpi-store-literals/kpi-store-literals.csv`; it finds each uses "KPI Store" for the KPI governance of 1.2's measurement/KPI rule, changes none, and leaves them for the batch that migrates the KPI Store. That reading replaces this item's "one company's KPI governance": the rule is the product's design, which GOAL.md's done line 5 migrates.)
- The rest of the rewrite of 1.2's editorial notes, as B16's README counts it: the batch citations, 17 step names, 4 playbook step references, 29 option letters and the old process codes.

## Tests

`test_b17_core_header.py` was written before the release files were rebuilt, and failed on them until they were:
- `texts.csv` is the 1 replacement above, written out again in the test. A row with an unknown field, an empty or unchanged new text, no reason, a new text that keeps a company term of the register, or a second row for one subject and field, is refused; so is a row whose old text is not the subject's one value of that field on B16's core.
- On the built core the description is its new text, with the old one's language tag and datatype, and nothing else differs from B16's core; the title and the assumption's definition are B16's.
- The description introduces KPI Store 1.2 once, as "1.2", and B6's 12 source comments that call it "1.2" are still there.
- V5 falls from 1,031 to 1,030, losing exactly the description's failure and gaining none; the title's and the assumption's stay.
- No IRI, process or map row changes; `core` joins the approved list; 556 processes, 19 citing nothing.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B16's test, which still compares its `removed-shorthands.csv` with a fresh run, and handed on to B19's test, DSBP-DEC-0090).
