# Batch B22: the canonical facts and scoped sequences get a disposition on their evidence

Status: applied, DSBP-DEC-0093. Moving the predecessor's IRIs to the new namespace, the facts kept or dropped on their evidence, is the owner's decision, on the decision card of 2026-12-01 (option "Yes, move them"); how this batch does it, with each record's disposition, is proposed, delegated under DSBP-DEC-0040, pending the independent review. `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out --dispositions-out` applies the batch on top of batch B21 and writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv`, `../../migration/core-approved.txt`, `../../migration/core-term-map.csv`, `../../migration/core-source-map.csv`, and, new, `../../migration/core-fact-map.csv`, `../../migration/core-removals.txt` and this folder's `dispositions.csv`. This batch's test takes the byte comparison over from B21's (DSBP-DEC-0050).

## Why

The owner approved moving the IRIs still under the predecessor's namespace, `https://w3id.org/mpc/`, to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), in batches, one kind at a time, with the facts kept or dropped on their evidence first, never simply renamed. Batches B20 and B21 moved the module's terms and the source records (DSBP-DEC-0091, DSBP-DEC-0092). This batch takes the last kind: the 639 canonical facts and the 17 scoped sequences.

## What the records are

- **A canonical fact** is a direct triple between two processes, such as `DSBP-P-000005 dsbp:precedes DSBP-P-000006`, and a node under `https://w3id.org/mpc/ontology/fact/` that records it. The node names the triple's subject, predicate and object, and carries the rows of 1.2's relationship workbook behind it (`dsbp:evidenceRow REL-00001`).
- **A scoped sequence** is a node under `https://w3id.org/mpc/ontology/sequence/` saying that, for each instance of a scope unit (a forecast version, a transaction), part of one process happens before part of another. It cites a 1.2 reviewer's comment.

The workbook and the comments are the predecessor's own material, never public evidence. No record cites anything else, and no public source has been checked for any pair (the review of 1.2's Step 4 material, pack 4 and 5).

## The rules

The evidence rules, from that review and accepted under DSBP-DEC-0040, are skill gaps SG-11 to SG-13 in `registers/skill-gaps.csv`:
- A fact enters the reference only when it is restated generically and backed by public evidence: a standard tied to operator work, or the public material of 3 or more independent organizations. Otherwise it is excluded, with a row in the migration map.
- One organization's order of work is dropped, not kept as an example. Taxonomy order implies no sequence; the reference keeps an order only where a standard, a physical or logical necessity, or 3 or more independent organizations establish it (SG-12).
- A link from a process to its own ancestor restates the hierarchy and is rejected (SG-11).
- Sharing a parent is structural nearness, never evidence on its own (SG-11).

## What changes

None of the 656 records carries public evidence, so none is promoted, and each leaves the core with one of two dispositions:

| Disposition | Records |
|---|---|
| dropped, sibling step order | 172 |
| dropped, sequence link across areas | 30 |
| dropped, link to its own ancestor | 7 |
| dropped, scoped sequence | 17 |
| held | 430 |
| promoted | 0 |

- **Dropped (226).** Every `precedes` and `triggeredBy` fact: 172 between two processes under the same parent and 30 across areas, all one organization's order of work (SG-12). The 7 `governedBy` facts from a process to its own ancestor (SG-11). And the 17 scoped sequences, one organization's scoped orders (SG-12). A later batch may still add an order that a standard or 3 or more independent organizations show, as a new fact.
- **Held (430).** 430 facts are held: every `dependsOnOutputOf`, `informedBy`, `enabledBy`, `governedBy`, `constrainedBy`, `assuredBy` and `requires` fact between processes that are not ancestor and descendant. The relation may well be typical of the industry, but no public evidence is recorded for the pair, so it leaves the core and waits for a relationship batch that restores it, with a public source for the pair or 3 or more independent organizations, under a new neutral IRI. Whether its ends share a parent does not count either way.

The position is read from the working core's hierarchy (`skos:broader`), after batch B9's moves. A record that cites anything but the workbook or a reviewer's comment, or carries more than its ends and rows, is refused, since a person must weigh its evidence.

For each fact the batch removes its node and the direct triple it records; for each sequence, its node. So the batch removes 639 direct triples. Nothing else changes: no process, label, literal, module term or source record. The relationship vocabulary stays for the batches that restore relationships: the nine predicates, the fact and sequence classes and their properties, and the scope-unit and evidence-basis lists.

**The records of the change.**
- `dispositions.csv` lists each record with its two ends, by neutral ID and label, its predicate, where its ends sit in the hierarchy (`sibling`, `cross-area` or `ancestor`), its rows, its disposition and the reason. It is the held list a relationship batch starts from.
- `migration/core-fact-map.csv` accounts for the baseline's 640 facts and 17 sequences, every one `excluded` with no new IRI: the 656 this batch takes, with the disposition and reason in the note, and the one fact batch B8 removed with its moved step (DSBP-DEC-0069).
- `migration/core-removals.txt` names each direct triple removed, as `subject predicate object` in the baseline's local IDs, for check V7.
- The approved list gains each removed record and each process that loses a direct triple of its own.

Check V2, given `--fact-map`, now checks the facts and sequences too. Each has exactly one row. A kept one moves to the new namespace with its types, its ends are the new IRIs the process map gives the baseline's ends (SG-13), and its direct triple holds. An excluded one has a reason and no new IRI, and is gone with its direct triple. No IRI is left or minted in the old namespace's fact or sequence path. The core still has 556 processes, and 19 still cite nothing.

## Result

V5 falls from 669 to 13: the 656 records' IRI failures go, and none is new.

## Still open

- 3 of V5's 13 failures are IRIs under the old namespace: the ontology's own IRI and its 2 version IRIs, which the release settles. The other 10 are the reference-model assumption's definition and 9 failures on 7 scope notes, as B19's README says.
- The 430 held facts, for a relationship batch that restores each with public evidence. Until then the core states no relationship between processes.
- The definitions of the fact class and of `dsbp:evidenceRow` and `dsbp:sourceRow` still describe 1.2's workbook rows, and the evidence-basis list describes 1.2's source author; that batch rewrites them for public evidence.

## Tests

`test_b22_fact_dispositions.py` was written before the release files were rebuilt, and failed on them until they were:
- Every one of the 639 canonical facts and the 17 scoped sequences has exactly one disposition, by kind, predicate and position as in the table, decided by the rules above, and none is promoted. A record citing anything else is refused.
- The fact map has one row for each of the baseline's facts and sequences, every one excluded, and V2 passes on it.
- The built core is B21's without the records and their direct triples, and nothing else; every literal left is B21's. No IRI is left in the fact or sequence path; the 3 left under the old namespace are the ontology's own.
- V5 falls from 669 to 13, losing exactly the 656 records' failures and gaining none.
- The process map, term map and source map are B21's; 556 processes, 19 citing nothing. The approved list is B21's plus the removed records and the processes that lose a direct triple. The removals list names the 639 direct triples, each a statement of the baseline.
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V7 with the removals list and failing on exactly those 639 without it, and V8 with the reasoner when Java is installed. The taxonomy gate holds with B21's known failures, unchanged.
- The README, the decision row and BUILD-STATUS state these figures.
- The release files, the fact map, the removals list and `dispositions.csv` among them, equal a fresh build, byte for byte, the core is still written with the `dsbp:` prefix, and B3's old approved list is gone (taken over from B21's test).
