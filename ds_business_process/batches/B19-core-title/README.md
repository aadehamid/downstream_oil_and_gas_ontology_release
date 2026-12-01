# Batch B19: the core's title

Status: applied, DSBP-DEC-0090. The new title is the owner's decision, on the decision card of 2026-12-01 (option "Downstream Business Process Core"); applying it is decided, delegated under DSBP-DEC-0040. `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B17 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B20's script took over those files on top of this one's result (DSBP-DEC-0091). This batch's test took the byte comparison over from B17's (DSBP-DEC-0050) and handed it on to B20's (note of 2026-12-01). Batch B18 changes no text of the core and has no script, so this batch builds on B17's.

## Why

The core's title, "MPC Core Process Ontology", named the company that KPI Store 1.2 modelled, and check V5 failed on it. Batch B17 left it for the owner (open question DSBP-Q-B17-1). The owner chose the new title on the decision card of 2026-12-01: option "Downstream Business Process Core", whose consequence read that the title becomes "Downstream Oil and Gas Business Process Ontology: Core" and the IRIs and namespace stay as they are. That answer closes DSBP-Q-B17-1.

## What changes

`texts.csv` lists 1 replacement, a whole text. The test writes its old and new text out itself.

| Subject | Field | Was | Now |
|---|---|---|---|
| the core (the ontology header) | `dcterms:title` | "MPC Core Process Ontology" | "Downstream Oil and Gas Business Process Ontology: Core" |

No IRI changes: the ontology IRI, its version IRI, the namespace and the prefix stay, as the card said. No process, concept or migration-map row changes. The core (its local ID, `core`) is already on the approved list since batch B17, so the list does not change. No change note is added, since the ontology header carries none. The core still has 556 processes, and 19 still cite nothing.

The title of the predecessor's own releases under `business_architecture/` is 1.2's and stays, as that folder does not change.

## Result

V5 falls from 1,030 to 1,029: the title's failure goes, and none is new.

## Still open

- The definition of the reference-model assumption, 1 of V5's 1,029 failures (B17's README says why it waits); the other 9 failures are on 7 scope notes that wait for a public source, and 1,019 are IRIs in the predecessor's namespace, which is the owner's to settle. (Note of 2026-12-01: the owner approved moving them to the new namespace on the decision card of 2026-12-01, in batches; batch B20, DSBP-DEC-0091, moves the module's 104 terms, its properties, classes and code lists, so 915 such IRIs remained and V5 counted 925 failures; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained and V5 counted 669; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain and V5 counts 13.) (Note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those 7 scope notes' company passages out, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`, so their 9 failures pass and V5 counts 4.) (Note of 2026-12-01: batch B26, DSBP-DEC-0097, drops the reference-model assumption with the evidence-basis list's rewrite, which the owner chose, so V5 counts 3.)
- The core's `dcterms:rights`, its dates and its version, which the licence (DSBP-DEC-0009) and the release settle.

## Tests

`test_b19_core_title.py` was written before the release files were rebuilt, and failed on them until they were:
- `texts.csv` is the 1 replacement above, written out again in the test. A row with an unknown field, an empty or unchanged new text, no reason, a new text that keeps a company term of the register, or a second row for one subject and field, is refused; so is a row whose old text is not the subject's one value of that field on B17's core.
- On the built core the title is its new text, with the old one's language tag and datatype, it names no company term of the register, and nothing else differs from B17's core; the description and the assumption's definition are B17's.
- V5 falls from 1,030 to 1,029, losing exactly the title's failure and gaining none; the assumption's stays.
- No IRI, process or map row changes; the approved list is B17's; 556 processes, 19 citing nothing.
- Checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds.
- The decision row cites the owner's decision card of 2026-12-01.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B17's test, and handed on to B20's test, DSBP-DEC-0091).
