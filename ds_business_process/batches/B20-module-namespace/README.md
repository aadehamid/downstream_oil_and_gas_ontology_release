# Batch B20: the module's terms move to the new namespace

Status: applied, DSBP-DEC-0091. Moving the predecessor's IRIs to the new namespace is the owner's decision, on the decision card of 2026-12-01 (option "Yes, move them"); how this batch does it is proposed, delegated under DSBP-DEC-0040, pending the independent review. `build_candidate.py --out --map-out --approved-out --term-map-out` applies the batch on top of batch B19 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv`, `../../migration/core-approved.txt` and, new, `../../migration/core-term-map.csv`, until batch B21's script took over those files on top of this one's result (DSBP-DEC-0092). This batch's test took the byte comparison over from B19's (DSBP-DEC-0050) and handed it on to B21's (note of 2026-12-01).

## Why

Check V5 failed 1,019 times on IRIs still under the predecessor's namespace, `https://w3id.org/mpc/`, which names the company KPI Store 1.2 modelled. The owner approved moving them to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), each with a neutral ID and a migration-map row, as the processes moved, in batches, one kind at a time: properties, classes and code lists first, then the sources, then the facts, each kept or dropped on its evidence. Registering the namespace at w3id.org stays the owner's step at release.

## What changes

This batch moves the module's 104 terms: every subject with an `rdf:type` under the old module namespace, `https://w3id.org/mpc/ontology/modules/core/`. That is its 42 properties and classes, its 11 code lists and their 51 values.

| Kind | Terms |
|---|---|
| object property | 26 |
| datatype property | 12 |
| annotation property | 2 |
| class | 2 |
| code list | 11 |
| code-list value | 51 |

The 42 are 26 object properties, 12 datatype properties, 2 annotation properties and 2 classes.

**The neutral ID.** Each term keeps its local path and moves to `https://w3id.org/ds-bp/ontology/`: `core/holdStatus` becomes `dsbp:holdStatus`, the code list `core/HoldStatus` becomes `dsbp:HoldStatus`, and its value `core/hold-status/no-hold` becomes `.../ds-bp/ontology/hold-status/no-hold`. These names say nothing about a place in the hierarchy or about the predecessor's company, which is what a neutral ID must not say (the ontology skill's `generalization.md`, rule 3). The opaque form `DSBP-P-000123` was minted for processes because their old codes gave their place (DSBP-DEC-0031); a property or a code-list value has no place to give. The code-list values' paths are slugs 1.2 minted once from their labels, and a minted slug is not changed (the skill's `identity-taxonomy.md`, Step 2, rule 2). The rule is the one check V3 and V7 already read as the same term, and the one `dsbp:accessDate` follows (DSBP-DEC-0053).

Every use of a term's IRI moves with it, as subject, predicate or object. The core is written with the new namespace bound to the `dsbp:` prefix the records already use, as in `dsbp:accessDate`, rather than a prefix the serializer makes up. Nothing else changes: no literal, no label, no process, no other IRI. `migration/core-term-map.csv` gets one row for each term: its old IRI, its new one, the status `retained` (the same meaning, so DSBP-DEC-0003's `skos:exactMatch`) and a note naming its kind. Check V2 now reads that map too, given `--term-map`: each module term of the baseline has exactly one row, a kept one carries its local path and its types into the new namespace, and no term is left or minted in the old module namespace.

No process, process-map row or approved-list entry changes: a moved term is not a change for V3, so the approved list is B19's. The core still has 556 processes, and 19 still cite nothing.

## Result

V5 falls from 1,029 to 925: the 104 terms' IRI failures go, and none is new.

## Still open

- 915 of V5's 925 failures are IRIs under the old namespace: the 639 canonical facts, the 256 source records and the 17 scoped sequences, which now point at the moved terms and wait for their own batches (the sources next, then the facts with a disposition each), and the ontology's own IRI and its 2 version IRIs, which the release settles. (Note of 2026-12-01: batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 such IRIs remained and V5 counted 669 failures; batch B22, DSBP-DEC-0093, excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain and V5 counts 13.) The other 10 are the reference-model assumption's definition and 9 failures on 7 scope notes, as B19's README says. (Note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those 7 scope notes' company passages out, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`, so their 9 failures pass and V5 counts 4.)
- A notation for the 46 code-list values that have no notation (`taxonomy-known.csv`, TX-1, now read under the new namespace).

## Tests

`test_b20_module_namespace.py` was written before the release files were rebuilt, and failed on them until they were:
- The term map has one row for each of the 104 module terms of B19's core, by kind as in the table; each new IRI is the old local path under the new namespace, and no two terms share one. A new IRI already in use is refused.
- No triple is lost or added: the built core is B19's with the terms' IRIs replaced, and every literal and label is B19's.
- No old term IRI is left, and what stays under the old namespace is the facts, the sources, the sequences and the ontology's own IRIs; the facts and sequences point at the moved terms.
- V5 falls from 1,029 to 925, losing exactly the 104 terms' failures and gaining none.
- No process, process-map row or approval changes; 556 processes, 19 citing nothing.
- The core is written with the `dsbp:` prefix for the new namespace and no made-up prefix.
- Checks V2 (with the term map) to V4 and V6 to V8 pass (V8's reasoner ran, with Java, OpenJDK 21, and owlready2 0.51, and found the core consistent), and the taxonomy gate holds, with this batch's `taxonomy-known.csv`, which differs from B7's only in TX-1's namespace and reason.
- The README, the decision row and BUILD-STATUS state these figures.
- The release files, the term map among them, equal a fresh build, byte for byte, and B3's old approved list is gone (taken over from B19's test, and handed on to B21's test, DSBP-DEC-0092).
