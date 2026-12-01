# Batch B21: the source records move to the new namespace

Status: applied, DSBP-DEC-0092. Moving the predecessor's IRIs to the new namespace is the owner's decision, on the decision card of 2026-12-01 (option "Yes, move them"); how this batch does it, with the dispositions, is decided, delegated under DSBP-DEC-0040. `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out` applies the batch on top of batch B20 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv`, `../../migration/core-approved.txt`, `../../migration/core-term-map.csv` and, new, `../../migration/core-source-map.csv`, until batch B22's script took over those files on top of this one's result (DSBP-DEC-0093). This batch's test took the byte comparison over from B20's (DSBP-DEC-0050) and handed it on to B22's (note of 2026-12-01).

## Why

The owner approved moving the IRIs still under the predecessor's namespace, `https://w3id.org/mpc/`, which names the company KPI Store 1.2 modelled, to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), each with a neutral ID and a migration-map row, in batches, one kind at a time. Batch B20 moved the module's terms (DSBP-DEC-0091). This batch moves the second kind, the source records; the facts come next, each kept or dropped on its evidence. Registering the namespace at w3id.org stays the owner's step at release.

## What changes

This batch moves the 256 source records still under the old source namespace, `https://w3id.org/mpc/ontology/source/`: every subject there typed `dcterms:BibliographicResource`.

**Dispositions first.** Before a record moves, it gets a disposition under the evidence rules: an internal source, or one that names a company's private material, is not simply re-pointed. None of the 256 is internal:

| Disposition | Records |
|---|---|
| crosswalk only | 253 |
| public work with no public copy found yet | 2 |
| public glossary that nothing cites | 1 |
| internal | 0 |

- **Crosswalk only (253).** APQC's Process Classification Framework for downstream petroleum: its 7.2.2 record, its 251 elements (each a part of that record; 250 of them referenced by a process by `dcterms:references`, and element 19951 by nothing now, since the one process that referenced it, Shared Services, is excluded, DSBP-DEC-0018) and 1.2's unversioned record of the framework, which processes cite. In an industry reference APQC is a crosswalk only (DSBP-DEC-0005).
- **No public copy found yet (2).** CCRO's risk management standards and FASB's credit-loss update (`src-ccro-002a`, `src-fasb-asc326-001`). Batch B6 found no public copy of either, so it left them under the old namespace (DSBP-DEC-0054). They keep their flag in the source register, and check V6 still does not count them for a new or changed definition.
- **Nothing cites it (1).** The EIA glossary (`eia-glossary`). The core cites EIA's glossary at its web address, a record batch B6 made; this one is left for a later batch to merge or drop.

So every record is kept, and none is re-pointed to a web address: batch B6 re-pointed every source it found an address for.

**The neutral ID.** Each record keeps its local path and moves to `https://w3id.org/ds-bp/ontology/source/`: `src-ccro-002a`, `apqc-pcf-7.2.2`, `apqc-pcf-7.2.2/element/10003`. It is the rule batch B20 used for the module's terms: these paths say nothing about a place in a hierarchy or about the predecessor's company (the ontology skill's `generalization.md`, rule 3). For the two sources with no public copy, it is also the key the source register gives them (`registers/sources.csv`).

Every use of a record's IRI moves with it, as subject or object: 299 citations by `dcterms:source`, 498 references by `dcterms:references` and the 251 elements' `dcterms:isPartOf`. Nothing else changes: no literal, no process, no other IRI.

**The source map.** `migration/core-source-map.csv` accounts for all 302 source records the baseline names under the old source namespace:
- the 256 this batch moves, status `retained`, with the disposition in the note;
- the 45 batch B6 re-pointed to their web addresses, status `modified`, since B6 rewrote their records from the page it read (DSBP-DEC-0054);
- the private definition workbook B6 removed with every citation of it, status `excluded` (DSBP-DEC-0002).

Check V2 now reads that map too, given `--source-map`. Each source record of the baseline has exactly one row. A kept one moves either to the new namespace with its local path and its types, or to a public web address the candidate holds as a source record. Its old IRI is gone, no two records share a new IRI, and no IRI is left or minted in the old source namespace. A record the map excludes or re-points is not in the candidate under the new namespace either, as subject or object, since checks V3 and V7 would read it there as the baseline record. Checks V3 and V7 read a moved record as the same IRI, as they read a moved term. V3 also accepts an approved-list entry that names a removed record by its old IRI, as B6's list names the records it re-pointed; a record the candidate adds or changes under the new namespace must be on the list by its own name. A source record in both namespaces at once fails V3.

No process, process-map row, approved-list entry or term-map row changes. The core still has 556 processes, and 19 still cite nothing. The source register's builder now reads the moved IRIs: the two records with no public copy, and APQC's unversioned record, are cited by their new IRIs.

## Result

V5 falls from 925 to 669: the 256 records' IRI failures go, and none is new.

## Still open

- 659 of V5's 669 failures are IRIs under the old namespace: the 639 canonical facts and the 17 scoped sequences, which wait for their own batches (the facts next, each kept or dropped on its evidence), and the ontology's own IRI and its 2 version IRIs, which the release settles. (Note of 2026-12-01: batch B22, DSBP-DEC-0093, excludes the facts and the sequences on their evidence, so 3 such IRIs remain and V5 counts 13 failures.) The other 10 are the reference-model assumption's definition and 9 failures on 7 scope notes, as B19's README says. (Note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those 7 scope notes' company passages out, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`, so their 9 failures pass and V5 counts 4.) (Note of 2026-12-01: batch B26, DSBP-DEC-0097, drops the reference-model assumption with the evidence-basis list's rewrite, which the owner chose, so V5 counts 3.)
- The EIA glossary record that nothing cites: merge it into the record the core cites, or drop it.
- A public copy of CCRO's risk standards and of FASB's credit-loss update (B6's not-found sources).

## Tests

`test_b21_source_namespace.py` was written before the release files were rebuilt, and failed on them until they were:
- Every record left under the old source namespace has a disposition, by kind as in the table, and none is internal. A record with no disposition is refused.
- The source map has one row for each of the 302 source records of the baseline: 256 moved, 45 re-pointed by B6 to the addresses in its register, and the workbook. Each moved record's new IRI is its old local path under the new source namespace, and no two records share one. A new IRI already in use is refused.
- No triple is lost or added: the built core is B20's with the records' IRIs replaced, and every literal is B20's.
- No IRI is left in the old source namespace. What stays under the old namespace is the facts, the sequences and the ontology's own IRIs. Every citation, reference and part-of link of a moved record points at its new IRI.
- V5 falls from 925 to 669, losing exactly the 256 records' failures and gaining none.
- No process, process-map row, approval or term-map row changes; 556 processes, 19 citing nothing.
- Checks V2 (with the term map and the source map) to V4 and V6 to V8 pass, V8 with the reasoner when Java is installed. The taxonomy gate holds, with this batch's `taxonomy-known.csv`, which differs from B20's only in TX-4: the source's plain issue date, now read under the new namespace.
- The README, the decision row and BUILD-STATUS state these figures.
- The release files, the source map among them, equal a fresh build, byte for byte, the core is still written with the `dsbp:` prefix, and B3's old approved list is gone (taken over from B20's test, and handed on to B22's test, DSBP-DEC-0093).
