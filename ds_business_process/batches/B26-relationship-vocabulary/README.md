# Batch B26: the relationship vocabulary cleaned up for public evidence

Status: applied to the working core, DSBP-DEC-0097 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B25 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B25's (DSBP-DEC-0050). (Note of 2026-12-01: batch B27's test takes the release files over, DSBP-DEC-0098.)

## Why

Batch B24's `VOCABULARY.md` asked, for each term of the relationship vocabulary, whether it describes public evidence, which a restored fact needs, or 1.2's relationship workbook, which no fact may rest on any more. It proposed a disposition for each and asked the owner five questions. The owner answered on the decision card of 2026-12-01 in the project thread, to the question "Clean up the relationship vocabulary as proposed, before facts come back?": "Apply as proposed (drop)". The other options were "Same, but deprecate" and "Show me the proposal first". That answers questions 1 to 3 (drop the scoped sequences and the scope-unit list, rewrite `CanonicalFact` and replace `evidenceRow`, replace the evidence-basis list) and accepts question 4. This batch applies the proposal, delegated under DSBP-DEC-0040.

## What changes

`terms.csv` lists each change: the term, whether it is dropped, revised or added, its kind, and for a revised or added term its label, definition and sources; `scope-unit/*` stands for every value of the scope-unit list. `sources.csv` lists the 2 public sources this batch adds, each read on 2026-12-01.

It drops 21 terms, outright, not as deprecations:

- the scoped-sequence class, its 6 properties (`earlierProcess`, `laterProcess`, `sequenceScope`, `sequenceCondition`, `refinesSequence`, `sourceRow`) and the scope-unit list with its 10 values. No fact in the core is a scoped sequence since batch B22, and `sourceRow` pointed into the workbook. If a public source later states a scoped sequence, the class can come back with that evidence.
- `evidenceRow`, whose value was a workbook row (a REL ID). Neither restored fact carried one.
- the evidence-basis values `reference-model-assumption` and `source-confirmed`, which judged the evidence by 1.2's source author. The first one's definition named the predecessor's company and was the last literal V5 failed on.

It revises 4 terms and adds 3. Each new or rewritten definition cites a public source (check V6):

| Term | Change | Definition | Source |
|---|---|---|---|
| `CanonicalFact` | revised | One relationship fact between two processes, as a node that names its subject, predicate and object and the public sources that support it. The direct triple stays; the node is its evidence record. | w3c-nary-relations: W3C's note on n-ary relations, whose pattern 1 represents a relation instance as an individual of a new class, with links to its participants and to the information about it |
| `linksToAncestor` | revised; domain moved from the scoped sequence to the canonical fact | True when one end of the relationship fact is an ancestor of the other in the process taxonomy. Allowed only where public evidence of a kind the evidence-basis list names states that link explicitly. | the SKOS Reference, already in the core, for the broader-than hierarchy an ancestor sits in |
| `evidenceBasis` | revised; domain set to the canonical fact | The kind of public evidence that the relationship fact rests on, taken from the evidence-basis list. | w3c-prov-o |
| `EvidenceBases` | revised; values replaced | The kinds of public evidence on which a relationship fact between two processes may rest. Each is a primary source on the link: a text written by the party whose work or rule it describes. | w3c-prov-o |
| `dsbp:evidenceSource` | added; domain the canonical fact, range `dcterms:BibliographicResource` | A public source that states the link the relationship fact records and that the fact rests on: a primary source, such as a standard, a regulator's rule or a company's own published terms or filing. | w3c-prov-o |
| `evidence-basis/regulator-or-standard` | added | A standard, or a regulator's rule that applies to the work an operator does, states the link in its published text: a primary source on what the work must do. | w3c-prov-o |
| `evidence-basis/three-companies` | added | The published terms or filings of three or more independent companies each state the link for the company's own work, each a primary source on that work. Two sources of one company count once, and a source cited as support only does not count. | w3c-prov-o |

PROV-O (W3C Recommendation, 2013-04-30), section 3.2, says `prov:hadPrimarySource` "cites a preceding Entity produced by some agent with direct experience and knowledge about the topic". A standard or regulator's rule, and a company's own terms or filings about its own work, are sources of that kind, which is why the two values and the evidence property cite it. The n-ary relations note (W3C Working Group Note, 2006-04-12) says: "We create an individual that represents the relation instance itself". The note sets its patterns apart from RDF reification, whose vocabulary "is designed to talk about statements—individuals that are instances of rdf:Statement". A canonical fact comes close to that case, since it names a direct triple's ends and cites that triple's sources. It is cited from the note's pattern all the same, because it is not an `rdf:Statement`: it is its own class, with its own properties to its ends, its predicate and its evidence, which is the shape pattern 1 describes. RDF Schema's reification vocabulary is not added as a second source, since the core does not use it. The note is a Working Group Note, not a standard, so `sources.csv` records it as tier 2 with the kind `standards body note`; the register has no closer kind. `CanonicalFact` loses its old citation of a subject matter expert's decision of 2026-10-18, which was 1.2's provenance for the old definition.

The new terms are neutral local names under `https://w3id.org/ds-bp/ontology/`. Each new term has a label, a definition, a source and the change note "Added by batch B26 under DSBP-DEC-0097."; the new property also has `rdfs:isDefinedBy`, as `dsbp:accessDate` has. Each revised term has the change note "Revised by batch B26 under DSBP-DEC-0097.". The new values have no notation, as the list's other values have none (TX-1). (Note of 2026-12-01: batch B28, DSBP-DEC-0100, gives these values and the other code-list values with none their neutral IDs as their notations.)

**The 2 restored fact nodes** (DSBP-F-000001 and DSBP-F-000002) move onto the new terms. Each gets `dsbp:evidenceBasis` `three-companies`, since each rests on 3 or more independent companies (4 each), one `dsbp:evidenceSource` for each source it rests on, and the change note "Revised by batch B26 under DSBP-DEC-0097.". The Phillips 66 10-K, which DSBP-F-000001 cites as support only and does not count, gets no `dsbp:evidenceSource`. Each node keeps every `dcterms:source`, for two reasons. `dcterms:source` is how the core cites every source, and it is what check V5 reads to let a cited source's title name a company, what check V6 reads for a definition's source, and what the source register counts; without it the sources' titles would fail V5. And it still cites the support-only source, which `dsbp:evidenceSource` leaves out. So `dcterms:source` says what the node cites, and `dsbp:evidenceSource` says what the fact rests on.

**The maps.** The term map's 21 rows for the dropped terms turn `excluded`, and the 4 rows for the revised terms turn `modified`; 79 stay `retained`. An excluded row has no new IRI and gives the reason. The added terms get no row: check V2 reads the term map as the baseline's terms and refuses a row for a term the baseline lacks, as with `dsbp:accessDate`. The `evidenceRow` row names `dsbp:evidenceSource` as its replacement. The removals list (`core-removals.txt`) is check V7's list of direct triples between processes; dropping terms removes none, so it, the process map, the source map and the fact map are B25's. The proposal named the removals list "for check V2"; V2 reads the drops from the term map. The approved list gains 30 entries: the 21 dropped, 4 revised and 3 added terms and the 2 source records (the fact nodes are on it already).

**Nothing else used the dropped terms.** In the core, only the vocabulary's own statements named them (the evidence-basis list's top concepts and `linksToAncestor`'s domain), and the script refuses a dropped term that anything else still uses. Elsewhere in the repository:

- `../../validation/dsbp_checks.py` names the scoped-sequence class under both namespaces to read the baseline's relationship records for check V2; the baseline keeps them, so it stays.
- The tests of batches B3 to B25 name `evidenceRow` and `sourceRow` as code properties for the taxonomy gate, and B22's script and dispositions read the baseline's sequences and evidence bases. They test their own batch's core, which still has the terms, so they stay.
- `viewer/index.html`, `horoi_viewer/index.html`, `kpi-intake/pick-lists.json` and `kpi_store/tests/test_ai_modelling.py` use the terms under 1.2's namespace: they read 1.2's release, which never changes. GOAL line 5 migrates them later, from the new release.
- DS_Business_Process has no SHACL shapes, query files or competency-question queries of its own yet, and its docs and this repository's copy of the ontology skill do not name the dropped terms.

The source register (`../../registers/sources.md`) grows from 174 to 176 rows, and the core cites 147 of them, up from 145. The SKOS Reference, already in it, gains a citation.

The core loses 126 triples and gains 62. It still has 556 processes, 19 citing nothing, and the 2 relationship facts B24 and B25 restored.

## Result

V5 falls from 4 to 3: the reference-model assumption's definition goes. The 3 left are the ontology's own IRI and its 2 version IRIs, which the release settles. Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, V2 fails with B25's term map, and the taxonomy gate holds with this batch's `taxonomy-known.csv`: TX-1 falls from 46 to 36 (12 values dropped, 2 added) and TX-3 from 3 to 2, since `evidenceBasis` now has a domain.

Competency question 39's graph part stays empty: its query follows `dependsOnOutputOf`, `triggeredBy` and `informedBy`, and the 2 restored facts are `governedBy`. The owner's choice accepts question 4 of B24's `VOCABULARY.md`, that it stays so until a restoring batch brings back a `dependsOnOutputOf` or `informedBy` fact.

## What stays

- The nine predicates, unchanged, and `factSubject`, `factPredicate` and `factObject`.
- Question 5 of B24's `VOCABULARY.md`, whether to test a sample of 20 Marketing facts and propose dropping the group if fewer than 5 find evidence, is about the research plan, not the vocabulary. The owner's choice does not answer it, so it stays open (Note of 2026-12-01: the owner chose "Yes: sample 20, drop if under 5"; batch B27, DSBP-DEC-0098, applies it.).
- No shape yet requires a fact node to name its basis and evidence sources; the release's SHACL step (Step 9) adds one.
- Check V2 does not test that a term the term map excludes is gone under the new namespace too: `terms_moved` checks only its old IRI. This batch's tests check it for the 21 terms dropped here; a later validation batch should add it to V2.

## Tests

`test_b26_relationship_vocabulary.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `terms.csv` is pinned: the dropped terms, and the revised and added terms with their sources, and no new or rewritten definition names the workbook, the source author, the predecessor's company or an assumption. A broken row is refused, with a tamper test for each rule, and so is a dropped or revised term B25's core lacks, an added one it already has, a dropped term still in use, and a source shared with an earlier list.
- No dropped term is left in the core; each revised or added term has its label, definition, source, change note, type and domain; the evidence-basis list has the 2 new values only.
- The 2 fact nodes keep their `dcterms:source`, name their basis, and name each source they rest on with `dsbp:evidenceSource`, the support-only 10-K left out.
- Only the changed terms, the fact nodes and the new source records change. The term map is B25's with the dropped rows excluded and the revised rows modified; the other maps and the removals are B25's; the approved list is B25's plus the 30 entries.
- V5 falls from 4 to 3, to the 3 named IRIs; checks V2 to V4 and V6 to V8 pass; V2 fails with B25's term map, V3 without the approvals, and V6 when a rewritten definition loses its source; the taxonomy gate holds.
- The README, the decision row, BUILD-STATUS and the dated notes in B24's and B25's records state the facts and figures, each computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and the release core names no dropped term.

The historical citation counts read the four source-register fields in [source-register-snapshot.csv](source-register-snapshot.csv), captured from commit `cca49927aab17dc0518cb955abb2e579070a3383`.
