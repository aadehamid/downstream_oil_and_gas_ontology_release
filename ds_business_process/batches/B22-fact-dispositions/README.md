# Batch B22: the canonical facts and scoped sequences get a disposition on their evidence

Status: applied, DSBP-DEC-0093. Moving the predecessor's IRIs to the new namespace, the facts kept or dropped on their evidence, is the owner's decision, on the decision card of 2026-12-01 (option "Yes, move them"); how this batch does it, with each record's disposition, is decided, delegated under DSBP-DEC-0040. `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out --dispositions-out` applies the batch on top of batch B21 and writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv`, `../../migration/core-approved.txt`, `../../migration/core-term-map.csv`, `../../migration/core-source-map.csv`, and, new, `../../migration/core-fact-map.csv`, `../../migration/core-removals.txt` and this folder's `dispositions.csv`. This batch's test takes the byte comparison over from B21's (DSBP-DEC-0050). (Note of 2026-12-01: batch B23's script now writes the release files on top of this one's result, and its test takes their byte comparison over, DSBP-DEC-0094; this batch's test keeps comparing `dispositions.csv`.)

## Why

The owner approved moving the IRIs still under the predecessor's namespace, `https://w3id.org/mpc/`, to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), in batches, one kind at a time, with the facts kept or dropped on their evidence first, never simply renamed. Batches B20 and B21 moved the module's terms and the source records (DSBP-DEC-0091, DSBP-DEC-0092). This batch takes the last kind: the 639 canonical facts and the 17 scoped sequences.

## What the records are

- **A canonical fact** is a direct triple between two processes, such as `DSBP-P-000005 dsbp:precedes DSBP-P-000006`, and a node under `https://w3id.org/mpc/ontology/fact/` that records it. The node names the triple's subject, predicate and object, and carries the rows of 1.2's relationship workbook behind it (`dsbp:evidenceRow REL-00001`).
- **A scoped sequence** is a node under `https://w3id.org/mpc/ontology/sequence/` saying that, for each instance of a scope unit (a forecast version, a transaction), part of one process happens before part of another. It cites a saved answer of 1.2's source author (`urn:epm:comment:6115309253` or `urn:epm:comment:6116668059`) and records an evidence basis: 9 are `source-confirmed`, an order the author confirmed as that organization's own, and 8 are `reference-model-assumption`, the author's assumption with no verified company procedure behind it.

The workbook and the answers are the predecessor's own material, never public evidence. No record cites anything else, and no public source has been checked for any pair (the review of 1.2's Step 4 material, pack 4 and 5).

## The rules

The evidence rules, from that review and accepted under DSBP-DEC-0040, are skill gaps SG-11 to SG-13 in `registers/skill-gaps.csv`:
- A fact enters the reference only when it is restated generically and backed by public evidence: a standard tied to operator work, or the public material of 3 or more independent organizations. Otherwise it is excluded, with a row in the migration map.
- One organization's order of work is dropped, not kept as an example. Taxonomy order implies no sequence; the reference keeps an order only where a standard, a physical or logical necessity, or 3 or more independent organizations establish it (SG-12). This batch assessed necessity for no pair: the records are one organization's, and a necessity has to be argued and recorded, not assumed. (Note of 2026-12-01: the rule behind "not kept as an example" is VISION.md lines 12 and 13 and DSBP-DEC-0043 (H-1): nothing internal to a company appears in the reference, even as an example, and a company appears only as the publisher of a cited source, as a named, quoted example of what it published, or in the migration map. These orders come from the source author's answers, which are internal. Batch B23, DSBP-DEC-0094, applies the same rule to 7 scope-note passages that cite public filings: it keeps 3 as quotations of the filings and drops 4.)
- A link from a process to its own ancestor restates the hierarchy and is rejected (SG-11). The rule covers that direction only.
- Sharing a parent is structural nearness, never evidence on its own (SG-11).

## What changes

None of the 656 records carries public evidence, so none is promoted, and each leaves the core with one of two dispositions:

| Disposition | Records |
|---|---|
| dropped, sibling step order | 172 |
| dropped, order between processes under different parents | 30 |
| dropped, link to its own ancestor | 6 |
| dropped, scoped sequence | 17 |
| held | 431 |
| promoted | 0 |

- **Dropped (225).** Every `precedes` and `triggeredBy` fact, all one organization's order of work (SG-12): 172 between two processes under the same parent, and 30 between processes under different parents. Of those 30 orders, 25 sit under the same third-level process (counting the top processes, Downstream Operations and Enabling Functions, as the first level), 2 under the same second-level process, 1 under the same top process only, and 2 under different top processes. The 6 `governedBy` facts from a process to its own ancestor (SG-11). And the 17 scoped sequences: the 9 the author confirmed as one organization's scoped orders, and the 8 the author assumed with no evidence at all (SG-12). A later batch may still add an order that a standard, a physical or logical necessity, or 3 or more independent organizations establish, as a new fact.
- **Held (431).** 431 facts are held: every `dependsOnOutputOf`, `informedBy`, `enabledBy`, `governedBy`, `constrainedBy`, `assuredBy` and `requires` fact between processes that are not ancestor and descendant, and the one `governedBy` fact from a process to its own descendant (Accounting governedBy Maintain Trading Accounting Procedures and Guidance), which SG-11 does not cover. The relation may well be typical of the industry, but no public evidence is recorded for the pair, so it leaves the core and waits for a relationship batch that restores it, with a public source for the pair or 3 or more independent organizations, under a new neutral IRI. Whether its ends share a parent does not count either way. Of the 296 held facts between processes under different parents, 243 sit under the same third-level process.

The position is read from the working core's hierarchy (`skos:broader`), after batch B9's moves, and is directional: a record's object is its subject's `ancestor` or `descendant`, a `sibling` under the same parent, or under `different parents`. A record that cites anything but the workbook or an answer of the source author, or carries more than its ends and rows, is refused, since a person must weigh its evidence.

For each fact the batch removes its node and the direct triple it records; for each sequence, its node. So the batch removes 639 direct triples. Nothing else changes in the core: no process, label, literal, module term or source record. The relationship vocabulary stays for now: the nine predicates, the fact and sequence classes and their properties, and the scope-unit and evidence-basis lists. That is a holding position, not a decision (see Still open). (Note of 2026-12-01: the owner chose to apply batch B24's `VOCABULARY.md` as proposed; batch B26, DSBP-DEC-0097, drops the sequence class, its properties, the scope-unit list, `dsbp:evidenceRow` and both evidence-basis values, and rewrites the fact class and the evidence-basis list for public evidence.)

The source register follows: nothing cites the source author's 2 answers any more, so their rows go, and the register falls from 168 to 166 rows, from 139 to 137 cited, and from 25 to 23 flagged. (Note of 2026-12-01: batch B24, DSBP-DEC-0095, adds 4 rows for the sources of the 1 fact it restores, all cited. Note of 2026-12-01: batch B25, DSBP-DEC-0096, adds 4 more rows, for the sources of the 1 fact it restores, all cited.)

**The records of the change.**
- `dispositions.csv` lists each record with its two ends, by neutral ID and label, its predicate, where its object sits from its subject (`sibling`, `different parents`, `ancestor` or `descendant`), the level of the deepest process both ends sit under (`shared_level`, 0 for different top processes), its rows, a sequence's source and evidence basis, its disposition and the reason. It is the held list a relationship batch starts from. (Note of 2026-12-01: batch B27, DSBP-DEC-0098, drops 179 of these held facts on the owner's sample rule; this file does not change, so read it together with B27's `dropped.csv`.)
- `migration/core-fact-map.csv` accounts for the baseline's 640 facts and 17 sequences, every one `excluded` with no new IRI: the 656 this batch takes, with the disposition and reason in the note, and the one fact batch B8 removed with its moved step (DSBP-DEC-0069).
- `migration/core-removals.txt` names each direct triple removed, as `subject predicate object` in the baseline's local IDs, for check V7.
- The approved list gains each removed record and each process that loses a direct triple of its own.

Check V2, given `--fact-map`, now checks the facts and sequences too. Each has exactly one row. A kept one moves to the new namespace with its types, its ends are the new IRIs the process map gives the baseline's ends (SG-13), and its direct triple holds. An excluded one has a reason and no new IRI, and is gone with its direct triple. No IRI is left or minted in the old namespace's fact or sequence path. And every direct triple between two processes with one of the nine predicates must be recorded by a canonical fact node, so no relationship enters the core without a record; whether that record carries public evidence is for the relationship batch's own check. The core still has 556 processes, and 19 still cite nothing.

## Result

V5 falls from 669 to 13: the 656 records' IRI failures go, and none is new.

## Still open

- 3 of V5's 13 failures are IRIs under the old namespace: the ontology's own IRI and its 2 version IRIs, which the release settles. The other 10 are the reference-model assumption's definition and 9 failures on 7 scope notes, as B19's README says. (Note of 2026-12-01: batch B23, DSBP-DEC-0094, takes those 7 scope notes' company passages out, keeping 3 as quotations of the companies' filings in `skos:example` and recording the other 4 in its `removed-passages.csv`, so their 9 failures pass and V5 counts 4.) (Note of 2026-12-01: batch B26, DSBP-DEC-0097, drops the reference-model assumption with the evidence-basis list's rewrite, which the owner chose, so V5 counts 3.)
- The 431 facts held, for a relationship batch that restores each with public evidence. Until then the core states no relationship between processes. So locked competency question 39 ("What is affected upstream or downstream if a meaning changes?") has no data for its graph part, whose 1.2 query reads `dependsOnOutputOf`, `triggeredBy` and `informedBy` between processes, and V9's expected result for it waits for that batch; the relationships policy 2 puts in the reference's scope wait with it. (Note of 2026-12-01: batch B24, DSBP-DEC-0095, restores 1 of them, a `governedBy` fact, on public evidence; 430 stay held and question 39's query still finds nothing. Note of 2026-12-01: batch B25, DSBP-DEC-0096, restores a second `governedBy` fact; 429 of B22's facts remain out of the core and question 39's query still finds nothing. Note of 2026-12-01: batch B27, DSBP-DEC-0098, drops 179 untested Marketing facts on the owner's sample rule; 250 of B22's facts still wait for a restoring batch, 179 fewer, and question 39's query still finds nothing. Note of 2026-12-02: batch B47, DSBP-DEC-0127, adds 1 new `requires` fact on the main handoff chain, not one of B22's; the 250 still wait, and question 39's query still finds nothing.)
- Leads that batch should start from, named by the review of pack 5 and not yet opened: PIDX for terminal authorization and lifting relations, and ISA-95 Part 3 for plan-to-schedule flows, not stretched to commercial pairs. One dropped order is in that group: Process Customer Lifting Forecasts and Nominations precedes Administer Scheduled Shipment Loading.
- The relationship vocabulary needs its own dispositions. A predicate enters only with public evidence, and the nine rest on one source. Nothing waits to use the sequence class, its 7 properties or the 10 scope-unit values, since all 17 sequences are dropped. The definitions of the fact class and of `dsbp:evidenceRow` and `dsbp:sourceRow` still describe 1.2's workbook rows, and the evidence-basis list describes 1.2's source author. (Note of 2026-12-01: batch B26, DSBP-DEC-0097, settles these as the owner chose: the sequence terms, `dsbp:evidenceRow` and the list's two values are dropped, and the fact class and the list are rewritten.)

## Tests

`test_b22_fact_dispositions.py` was written before the release files were rebuilt, and failed on them until they were:
- Every one of the 639 canonical facts and the 17 scoped sequences has exactly one disposition, by kind, predicate, direction and position as in the table, decided by the rules above, and none is promoted. The sequences' sources and evidence bases are as recorded. A record citing anything else is refused.
- The fact map has one row for each of the baseline's facts and sequences, every one excluded, and V2 passes on it.
- The built core is B21's without the records and their direct triples, and nothing else; every literal left is B21's. No IRI is left in the fact or sequence path; the 3 left under the old namespace are the ontology's own.
- V5 falls from 669 to 13, losing exactly the 656 records' failures and gaining none.
- The process map, term map and source map are B21's; 556 processes, 19 citing nothing. The approved list is B21's plus the removed records and the processes that lose a direct triple. The removals list names the 639 direct triples, each a statement of the baseline.
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V7 with the removals list and failing on exactly those 639 without it, and V8 with the reasoner when Java is installed. The taxonomy gate holds with B21's known failures, unchanged.
- The README, the decision row, BUILD-STATUS and the earlier batches' dated notes state these figures, each computed from the data.
- The release files, the fact map, the removals list and `dispositions.csv` among them, equal a fresh build, byte for byte, the core is still written with the `dsbp:` prefix, and B3's old approved list is gone (taken over from B21's test; note of 2026-12-01: B23's test takes over the release files, DSBP-DEC-0094, and this test keeps `dispositions.csv` and B3's approved list).

The historical citation counts read the four source-register fields in [source-register-snapshot.csv](source-register-snapshot.csv), captured from commit `6c02e9bb5eea5f33a2ebd8188455446ec54fea9a`.
