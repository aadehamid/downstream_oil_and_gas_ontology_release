# Batch B24: the first held relationship facts restored on public evidence

Status: applied to the working core, DSBP-DEC-0095 (proposed, delegated under DSBP-DEC-0040), pending the independent review. `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B23 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B23's (DSBP-DEC-0050); B23's test keeps comparing its own `removed-passages.csv`.

`PLAN.md` ranks the held facts into research groups and records, for each fact read in this run, why it was restored or why it stays held. `VOCABULARY.md` proposes a disposition for each term of the relationship vocabulary, with the questions the owner must answer.

## Why

Batch B22 (DSBP-DEC-0093) took all of 1.2's process-to-process facts out of the core and held 431 of them until a public source supports them: a tier-1 standard or regulator's rule tied to an operator's work, or the public disclosures of 3 or more independent companies, checked term by term (the subject's work, the object's work and the predicate's meaning). Since then the core states no relationship between processes.

This run read the sources for group 2 (Terminal Services: authorization, nomination and lifting) and group 1 (Supply & Trading: confirmation, credit and market risk). Neither group passes; `PLAN.md` gives the reason per fact. While reading for group 1's credit facts, the credit clauses of published sales terms and the credit passages of refiners' and marketers' 10-Ks turned out to support 2 Marketing facts, which this batch restores.

## What changes

`restored.csv` has one row for each restored fact: its neutral ID, the held fact's old IRI, its ends and predicate, its sources (keys of `sources.csv` or of an earlier batch's list, or an address already cited), each quotation with its source and section, and the term-by-term check. `sources.csv` lists the 4 sources this batch adds, with address, version, issue date and access date.

| Fact | Subject | Predicate and object | Sources |
|---|---|---|---|
| DSBP-F-000001 | DSBP-P-000611 Capture And Manage Order Fulfillment | governedBy DSBP-P-000618 Manage Credit & Risk | Five companies: vlo-gtc-2014, wfs-gtc-na and husky-gtc-2021 (a sale goes ahead within the credit the seller's credit function approves); ngl-10k and the Phillips 66 10-K already in the register as psx-10k (credit limits per counterparty, under a credit policy or a credit review) |
| DSBP-F-000002 | DSBP-P-000613 Allocate & Release Order | governedBy DSBP-P-000618 Manage Credit & Risk | Four companies: husky-gtc-2021, wfs-gtc-na and vlo-gtc-2014 (deliveries are suspended until the credit condition is met); ngl-10k (liftings are restricted against previously approved credit limits) |

The predicate is the core's `governedBy`: the subject "operates within a policy, authority, control framework, delegation, limit or approved rule owned by the object process". Each quotation is word for word from the page as read on 2026-12-01. DSBP-P-000613's own scope note already says release depends on credit conditions and leaves credit release decisions to the credit process.

For each fact the core gains:

- the direct triple between the two processes;
- a node at `https://w3id.org/ds-bp/ontology/fact/DSBP-F-00000n`, typed `dsbp:CanonicalFact`, naming its subject, predicate and object, with one `dcterms:source` for each source and the change note "Restored by batch B24 under DSBP-DEC-0095.".

The node cites source records, not workbook rows: it carries no `dsbp:evidenceRow`, so its shape holds whichever way the owner decides the vocabulary questions in `VOCABULARY.md`. `dsbp:CanonicalFact`'s own definition still speaks of workbook rows; it changes only with that decision.

Each new source gets a record (`dcterms:BibliographicResource` with title, publisher, version and access date, and an issue date where the source prints one), written as batch B5 writes them; the Phillips 66 10-K's record is the one already in the core. The fact map's 2 rows turn from `excluded` to `retained` with the new IRI and a note naming the sources; the removals list loses their 2 direct triples; the approved list gains the 2 nodes and the 4 source records. The process, term and source maps do not change.

The source register (`../../registers/sources.md`) grows from 166 to 170 rows, and the core cites 141 of them, up from 137; the Phillips 66 10-K's count of citations rises from 15 to 16.

The core gains 43 triples: 2 direct triples, 19 on the 2 nodes and 22 on the 4 source records. It still has 556 processes, 19 citing nothing. 429 held facts remain in B22's `dispositions.csv`, which this batch does not change: a fact's state is read from it together with this batch's `restored.csv`.

## Result

V5 stays at 4: the new sources' addresses and titles name companies, as a cited source's may. Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B23's fact map, and the taxonomy gate holds with B22's known failures. Competency question 39's graph part now has data for these 2 facts; no `dependsOnOutputOf` or `informedBy` fact is restored yet.

## What stays

- Group 2 and group 1 restore nothing, for the reasons per fact in `PLAN.md`.
- Two terminal automation vendors' manuals state that a lifting allocation depends on the customer's terminal authorization; they are vendors' documents of their own systems, not operators' disclosures, and are two at most.
- PBF Energy, Par Pacific and NGL say credit limits are set under a credit policy. That supports "Establish Credit Limit & Risk Code governedBy Maintain Credit Policies", while the held fact says `enabledBy`; restoring it under another predicate is the owner's call.
- Restoring 2 facts ahead of the rest of Marketing departs from `PLAN.md`'s method step 4 (a group at a time); the other Marketing facts are still to be checked.

## Tests

`test_b24_relationships.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `restored.csv` is refused when a row breaks a rule: an ID that is not neutral or repeats, a fact B22 did not hold or one restored twice, ends or predicate other than the held fact's, an unknown source, fewer than 3 sources, a source with no quotation or a quotation with no source, an empty term check. A tamper test for each. Each row's sources and quotations are pinned in full.
- Each node's shape: type, ends, predicate, sources, change note, and no `dsbp:evidenceRow`.
- The core is B23's plus exactly the 2 direct triples, the 2 nodes and the 4 source records. The maps and the removals list are B23's except the 2 fact-map rows and the 2 removals, and the approved list is B23's plus the 2 nodes and the 4 sources.
- V5 stays at 4; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B23's fact map, and the taxonomy gate holds.
- The README, the decision row and BUILD-STATUS state the facts and the figures.
- The release files are what `build_candidate.py` writes, byte for byte.
