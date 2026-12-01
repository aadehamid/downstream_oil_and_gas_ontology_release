# Batch B25: a second held relationship fact restored on public evidence

Status: applied to the working core, DSBP-DEC-0096 (proposed, delegated under DSBP-DEC-0040, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B24 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B24's (DSBP-DEC-0050).

## Why

Batch B22 (DSBP-DEC-0093) held 431 of 1.2's process-to-process facts until a public source supports them: a tier-1 standard or regulator's rule tied to an operator's work, or the public disclosures of 3 or more independent companies, checked term by term (the subject's work, the object's work and the predicate's meaning). Batch B24 (DSBP-DEC-0095) restored the first of them and read groups 1 and 2 of its `PLAN.md`.

This run read candidates from groups 4 and 5 of that plan: the receivables facts of Operational Accounting and the card and credit facts of Marketing. Two candidates were read in full. One passes the evidence rule and this batch restores it; the other stays held (see What stays). The method is B24's `PLAN.md`, and the rules for each row are B24's.

## What changes

`restored.csv` has one row for each restored fact, with the columns of B24's: its neutral ID, the held fact's old IRI, its ends and predicate, its sources (keys of `sources.csv`), the company each source stands for, the sources cited as support only (none here), each quotation with its source and section, and the term-by-term check. A fact passes on 3 or more distinct companies whose quoted text names both kinds of work and the link. `sources.csv` lists the 4 sources this batch adds, with address, version, issue date where one is printed and access date.

| Fact | Subject | Predicate and object | Sources |
|---|---|---|---|
| DSBP-F-000002 | DSBP-P-000574 Loyalty and Cards Management (Marketing) | governedBy DSBP-P-000618 Manage Credit & Risk | 4 companies, each the party that extends the credit and sets the limit: pilot-titan-terms (Pilot Travel Centers; purchases run up to the credit limit the Issuer assigns, and a transaction that would take the balance over it may be refused), maverik-xfleet (Maverik decides whether to extend credit, assigns the Credit Limit and may refuse a transaction over it), fleetcor-caseys-mc (FLEETCOR, for Casey's business card; the Credit/Spend Limit is the credit FLEETCOR will extend, and it may decline transactions over it) and wex-exxonmobil-universal (WEX Bank, for the ExxonMobil Universal card program; it extends credit, assigns the Credit Limit and may refuse a transaction over it) |

The predicate is the core's `governedBy`: the subject "operates within a policy, authority, control framework, delegation, limit or approved rule owned by the object process". Each quotation is word for word from the page as read on 2026-12-01.

How the companies are counted. Independence is counted by the party that extends the credit and sets the limit, not by the brand on the card:

- Maverik's sections 3.1 and 3.2 follow the wording of WEX Bank's agreement almost line for line. Maverik's page names Maverik, Inc. as the party that provides the account and decides whether to extend credit, names a payment processor for its transactions, and names no WEX entity and no bank as issuer. So the two count as two companies. Had Maverik's card been issued by WEX Bank, the two would have counted once.
- Casey's business card is issued by Regions Bank, but its terms say the credit is FLEETCOR's to extend and its limit FLEETCOR's to raise or lower, so the card counts as FLEETCOR.
- Pilot's terms name Pilot and RTS Carrier Services together as the Issuer and say that any credit is provided by Pilot alone, so the card counts as Pilot Travel Centers.
- WEX Bank's agreement is the one for the ExxonMobil Universal program. Any other brand's card issued by WEX Bank would count as WEX again.

The subject's definition operates "loyalty, proprietary-fuel-card, fleet-card, and, where applicable, network-payment-card programs", through issuance, servicing and transaction processing. The sources describe that card-program work: business fuel card accounts whose purchases are authorized up to an assigned credit limit. They do not describe the loyalty-program scope, and a prepaid account runs against a prepaid amount, not a credit limit. So the fact holds for the card programs that extend credit, which is the work the definition names for the card-program scope. The object's definition is the capability "establishing customer credit limits and risk codes" and "the decision home for every credit control the commercial processes apply"; each source names the credit decision and the limit it sets.

For the fact the core gains:

- the direct triple between the two processes;
- a node at `https://w3id.org/ds-bp/ontology/fact/DSBP-F-000002`, typed `dsbp:CanonicalFact`, naming its subject, predicate and object, with one `dcterms:source` for each source and the change note "Restored by batch B25 under DSBP-DEC-0096.".

As in B24, the node cites source records, not workbook rows: it carries no `dsbp:evidenceRow`, so its shape holds whichever way the owner decides the vocabulary questions in B24's `VOCABULARY.md`.

Each new source gets a record (`dcterms:BibliographicResource` with title, publisher, version and access date, and an issue date where the source prints one), written as batch B5 writes them. The fact map's 1 row turns from `excluded` to `retained` with the new IRI and a note naming the sources; the removals list loses its 1 direct triple; the approved list gains the 1 node and the 4 source records. The process, term and source maps do not change.

The source register (`../../registers/sources.md`) grows from 170 to 174 rows, and the core cites 145 of them, up from 141.

The core gains 31 triples: 1 direct triple, 9 on the 1 node and 21 on the 4 source records. It still has 556 processes, 19 citing nothing. With B24's fact and this one restored, 429 held facts are left in B22's `dispositions.csv`, which this batch does not change: a fact's state is read from it together with B24's and this batch's `restored.csv`.

## Result

V5 stays at 4: the new sources' addresses and titles name companies, as a cited source's may. Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B24's fact map, and the taxonomy gate holds with B22's known failures. Competency question 39's graph part follows `dependsOnOutputOf`, `triggeredBy` and `informedBy`, and the restored fact is `governedBy`, so the query still finds nothing.

## What stays

- DSBP-P-000649 Determine Bad Debt Allowance dependsOnOutputOf DSBP-P-000648 Manage Receivables Collections stays held. Three companies' 10-Ks were opened on 2026-12-01 at their accounting-policy notes: Calumet's for 2025 ("Individual accounts are written off against the allowance for credit losses" "after all reasonable collection efforts have been exhausted."), Genesis Energy's for 2025 ("Actual balances are not applied against the reserve until substantially all collection efforts have been exhausted.") and MPLX's for 2024 ("Balances that remain outstanding after reasonable collection efforts have been unsuccessful are written off"). Each names the collection work and the write-off, but the link it states is a condition on when the write-off may happen: after the collection efforts, not until they are exhausted. That is the core's `requires` ("The subject cannot validly start, proceed or reach its controlled state without the object, its completed control or its required condition"). `dependsOnOutputOf` says the subject "consumes an output of the object process", and no source names an output of the collection work, such as its record or its recoveries, that the write-off or the allowance uses. Genesis's allowance is estimated from "historical collectability trends, recoveries, historical write-offs, and current market data", which does not tie it to the collection work either. Under B24's method step 2 a fact is not restored under its predicate when the source states another link; restoring this one as `requires` is the owner's call. The research also proposed this fact as `dependsOnOutputOf`, reading the end of the collection efforts as an output; this batch does not take that reading.
- The other card and credit facts the research read stay held. This batch did not re-read their sources; the research's reasons are that the card terms leave card, driver and vehicle limits to the customer and do not say they must sit within the account's credit limit (DSBP-P-000585 Handle Card Limits constrainedBy DSBP-P-000620); they assign a credit limit but do not say an account cannot be set up without one, and prepaid accounts have none (DSBP-P-000575 Set Up Prospect requires, and enabledBy, DSBP-P-000620); and declining transactions on a delinquent account does not separate the card program's delinquency work from credit monitoring (DSBP-P-000586 informedBy DSBP-P-000621).
- The other facts of groups 3, 4 and 6 that the research read restore nothing. By the research, no public source, standard or regulator's rule opened states their links, and ISA-95 Part 3, the Energy Institute's HM 31 and HM 32 and API MPMS Chapters 12 and 21 are paid standards not read.
- Restoring 1 fact ahead of the rest of Marketing departs, as B24 did, from B24's `PLAN.md` method step 4 (a group at a time). The author chose to restore it ahead of the rest of the group, since it passes on its own evidence.
- The fact node is a `dsbp:CanonicalFact` whose class definition still speaks of workbook rows, and it carries none; with B24's node it waits on question 2 of B24's `VOCABULARY.md`.

## Tests

`test_b25_relationships.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `restored.csv` is refused when a row breaks one of B24's rules, with a tamper test for each, and when it uses a fact ID or restores a fact batch B24 already restored. The row's sources, companies and quotations are pinned in full, and the fact read and kept held is not in it. A source key or address shared with an earlier list is refused.
- The node's shape: type, ends, predicate, sources, change note, and no `dsbp:evidenceRow`.
- The core is B24's plus exactly the 1 direct triple, the 1 node and the 4 source records. The maps and the removals list are B24's except the 1 fact-map row and the 1 removal, and the approved list is B24's plus the 1 node and the 4 sources. The fact kept held is still excluded in the fact map and still listed in the removals.
- V5 stays at 4; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B24's fact map, and the taxonomy gate holds.
- The README, the decision row, BUILD-STATUS and the dated notes in B22's and B24's records state the facts and the figures, each figure computed from the data: the held facts from `dispositions.csv` less both batches' `restored.csv`, the register's rows and citations from `registers/sources.csv`, and the triples and processes from the built core.
- The release files are what `build_candidate.py` writes, byte for byte.
