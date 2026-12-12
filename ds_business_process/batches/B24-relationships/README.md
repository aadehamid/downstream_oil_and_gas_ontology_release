# Batch B24: the first held relationship fact restored on public evidence

Status: applied to the working core, DSBP-DEC-0095 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B23 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B23's (DSBP-DEC-0050); B23's test keeps comparing its own `removed-passages.csv`. (Note of 2026-12-01: batch B25's test takes the release files over, DSBP-DEC-0096. Note of 2026-12-01: batch B26's test takes the release files over, DSBP-DEC-0097.)

`PLAN.md` ranks the held facts into research groups and records, for each fact read in this run, why it was restored or why it stays held. `VOCABULARY.md` proposes a disposition for each term of the relationship vocabulary, with the questions the owner must answer; a deprecation or a drop among them is the owner's to decide.

## Why

Batch B22 (DSBP-DEC-0093) took all of 1.2's process-to-process facts out of the core and held 431 of them until a public source supports them: a tier-1 standard or regulator's rule tied to an operator's work, or the public disclosures of 3 or more independent companies, checked term by term (the subject's work, the object's work and the predicate's meaning). Until this batch the core stated no relationship between processes.

This run read the sources for group 2 (Terminal Services: authorization, nomination and lifting) and group 1 (Supply & Trading: confirmation, credit and market risk). Neither group passes; `PLAN.md` gives the reason per fact. While reading for group 1's credit facts, the credit clauses of published sales terms and the credit passages of refiners' and marketers' 10-Ks turned out to support 1 Marketing fact, which this batch restores. A second, on releasing orders, was read and stays held (see What stays).

## What changes

`restored.csv` has one row for each restored fact: its neutral ID, the held fact's old IRI, its ends and predicate, its sources (keys of `sources.csv` or of an earlier batch's list, or an address already cited), the company each source stands for, the sources cited as support only, each quotation with its source and section, and the term-by-term check. A fact passes on 3 or more distinct companies whose quoted text names both kinds of work and the link; a source cited as support does not count, and two sources of one company count once. `sources.csv` lists the 4 sources this batch adds, with address, version, issue date and access date. Husky's terms are recorded at the address they were opened at on 2026-12-01, on Cenovus's site; the address first recorded, on the same site, redirects. NGL Energy Partners is a midstream and marketing partnership, not a refiner, so its 10-K is recorded as a company filing. World Fuel Services' terms speak for the company and its subsidiaries and affiliates, and its record's publisher says so.

| Fact | Subject | Predicate and object | Sources |
|---|---|---|---|
| DSBP-F-000001 | DSBP-P-000611 Capture And Manage Order Fulfillment | governedBy DSBP-P-000618 Manage Credit & Risk | 4 companies: vlo-gtc-2014 (where the seller's credit department has not approved sufficient credit, the buyer exceeds that credit limit or the seller has reasonable grounds for insecurity, the seller may require prepayment, a standby letter of credit or other credit support, and may terminate the agreement or suspend its performance if the buyer does not provide it in time), wfs-gtc-na (a transaction not requiring cash in advance needs credit approval by WFS, which WFS may grant or refuse), husky-gtc-2021 (the seller may revoke or reduce the buyer's line of credit, may require Performance Assurance when it finds the line insufficient, and may suspend deliveries pending any required Performance Assurance) and ngl-10k (its credit policy specifies its procedures and limits for managing credit risk, and its means include, as separate items, monitoring customer receivables against previously approved credit limits and suspending sales to customers that have not timely paid outstanding invoices); the Phillips 66 10-K already in the register as psx-10k, which sets a credit limit for each counterparty after a credit review, is cited as support and not counted |

The predicate is the core's `governedBy`: the subject "operates within a policy, authority, control framework, delegation, limit or approved rule owned by the object process". Each quotation is word for word from the page as read on 2026-12-01.

For the fact the core gains:

- the direct triple between the two processes;
- a node at `https://w3id.org/ds-bp/ontology/fact/DSBP-F-000001`, typed `dsbp:CanonicalFact`, naming its subject, predicate and object, with one `dcterms:source` for each source and the change note "Restored by batch B24 under DSBP-DEC-0095.".

The node cites source records, not workbook rows: it carries no `dsbp:evidenceRow`, so its shape holds whichever way the owner decides the vocabulary questions in `VOCABULARY.md`. `dsbp:CanonicalFact`'s own definition still speaks of workbook rows; it changes only with that decision. (Note of 2026-12-01: the owner chose to apply `VOCABULARY.md` as proposed; batch B26, DSBP-DEC-0097, rewrites the definition and gives the node its basis and evidence sources.)

Each new source gets a record (`dcterms:BibliographicResource` with title, publisher, version and access date, and an issue date where the source prints one), written as batch B5 writes them; the Phillips 66 10-K's record is the one already in the core. The fact map's 1 row turns from `excluded` to `retained` with the new IRI and a note naming the sources; the removals list loses its 1 direct triple; the approved list gains the 1 node and the 4 source records. The process, term and source maps do not change.

The source register (`../../registers/sources.md`) grows from 166 to 170 rows, and the core cites 141 of them, up from 137; the Phillips 66 10-K's count of citations rises from 15 to 16.

The core gains 33 triples: 1 direct triple, 10 on the 1 node and 22 on the 4 source records. It still has 556 processes, 19 citing nothing. 430 held facts remain in B22's `dispositions.csv`, which this batch does not change: a fact's state is read from it together with this batch's `restored.csv`. (Note of 2026-12-01: batch B25, DSBP-DEC-0096, restores 1 more, DSBP-F-000002, so 429 of B22's facts remain out of the core; a fact's state is then read with B25's `restored.csv` too. Note of 2026-12-01: batch B27, DSBP-DEC-0098, drops 179 untested Marketing facts on the owner's sample rule; 250 of B22's facts still wait for a restoring batch; a fact's state is then read with B27's `dropped.csv` too.)

## Result

V5 stays at 4: the new sources' addresses and titles name companies, as a cited source's may. Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B23's fact map, and the taxonomy gate holds with B22's known failures. Competency question 39's graph part follows `dependsOnOutputOf`, `triggeredBy` and `informedBy`, and the restored fact is `governedBy`, so the query still finds nothing.

## What stays

- Group 2 and group 1 restore nothing, for the reasons per fact in `PLAN.md`.
- DSBP-P-000613 Allocate & Release Order governedBy DSBP-P-000618 stays held. Husky's and Valero's terms let the seller suspend deliveries or its performance until the credit condition is met, World Fuel Services' terms require its credit approval for a transaction not requiring cash in advance, and NGL lists restrictions on product liftings among its means of limiting credit exposure; none speaks of allocating product to an order or releasing it. That is the reading that keeps the DSBP-P-000612 facts held, and the process's own scope note is the predecessor's material, not public evidence.
- Two terminal automation vendors' manuals state that a lifting allocation depends on the customer's terminal authorization; they are vendors' documents of their own systems, not operators' disclosures, and are two at most.
- PBF Energy, Par Pacific and NGL say credit limits are set under a credit policy. That supports "Establish Credit Limit & Risk Code governedBy Maintain Credit Policies", while the held fact says `enabledBy`; restoring it under another predicate is the owner's call.
- Restoring 1 fact ahead of the rest of Marketing departs from `PLAN.md`'s method step 4 (a group at a time). The author chose to restore it ahead of the rest of the group; the other Marketing facts are still to be checked.
- The fact node is a `dsbp:CanonicalFact` whose class definition still speaks of workbook rows, and it carries none; it waits on question 2 of `VOCABULARY.md`. (Note of 2026-12-01: batch B26, DSBP-DEC-0097, answers it as the owner chose.)

## Tests

`test_b24_relationships.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `restored.csv` is refused when a row breaks a rule: an ID that is not neutral or repeats, a fact B22 did not hold or one restored twice, ends or predicate other than the held fact's, an unknown source, a company list that does not match the sources, a support source the row does not cite, fewer than 3 distinct companies once the support is left out, a source with no quotation or a quotation with no source, an empty term check. A tamper test for each. Each row's sources, companies and quotations are pinned in full.
- Each node's shape: type, ends, predicate, sources, change note, and no `dsbp:evidenceRow`.
- The core is B23's plus exactly the 1 direct triple, the 1 node and the 4 source records. The maps and the removals list are B23's except the 1 fact-map row and the 1 removal, and the approved list is B23's plus the 1 node and the 4 sources. The fact kept held is still excluded in the fact map and still listed in the removals.
- V5 stays at 4; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B23's fact map, and the taxonomy gate holds.
- The README, `PLAN.md`, the decision row, BUILD-STATUS and the dated notes in B22's README state the facts and the figures, each figure computed from the data: the held facts from `dispositions.csv` less `restored.csv`, the register's rows and citations from `source-register-snapshot.csv`, the triples and processes from the built core, and `PLAN.md`'s tables from `dispositions.csv` and the core's hierarchy.
- The release files are what `build_candidate.py` writes, byte for byte. (Note of 2026-12-01: batch B25's test takes that comparison over, DSBP-DEC-0096, and this test keeps the rest.)

The historical citation counts read the four source-register fields in [source-register-snapshot.csv](source-register-snapshot.csv), captured from commit `054ab917f5c921898afcec25bc36887a099f0ab8`.
