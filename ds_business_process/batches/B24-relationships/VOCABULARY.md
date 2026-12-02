# Batch B24: what to do with the relationship vocabulary

Status: analysis and proposals only. Nothing here changes the core. (Note of 2026-12-01: the owner chose "Apply as proposed (drop)" on the decision card of 2026-12-01 in the project thread, to the question "Clean up the relationship vocabulary as proposed, before facts come back?", which answers questions 1 to 3 below as proposed, dropping rather than deprecating, and accepts question 4. Batch B26, DSBP-DEC-0097, applies it: the scoped-sequence class, its six properties, the `ScopeUnits` list, `evidenceRow` and both evidence-basis values are dropped; `CanonicalFact` and `linksToAncestor` are rewritten; `dsbp:evidenceSource` and the values `regulator-or-standard` and `three-companies` are added, and both restored facts use them; V5 falls from 4 to 3. The dropped terms are recorded as excluded in `migration/core-term-map.csv`, which is where check V2 reads them; `migration/core-removals.txt` is check V7's list of triples between processes, and dropping terms removes none. The new property's range is the source record class, `dcterms:BibliographicResource`, since the restored facts' source records are public web addresses, not records under `https://w3id.org/ds-bp/ontology/source/`. Question 5 is not about the vocabulary and stays open. (Note of 2026-12-01: the owner answered it; batch B27, DSBP-DEC-0098, applies the answer.)) The
owner decides each proposal that deprecates or drops a term (the sequence
class, its properties and `ScopeUnits`, `evidenceRow`, the evidence-basis
values and the reference-model assumption's definition): DSBP-DEC-0040
does not delegate a deprecation. A later batch may make only the other
changes under DSBP-DEC-0040, once the owner has answered the questions
below.

Batch B22 (DSBP-DEC-0093) left the core with the relationship vocabulary
but no instance of it. Batch B24 restores one fact: the core now holds 1
direct relationship triple between processes (`governedBy`), 1 fact node
that cites its public sources with `dcterms:source` and carries no
`evidenceRow`, and no scoped sequence. (Note of 2026-12-01: batch B25, DSBP-DEC-0096, restores a second `governedBy` fact, so the core holds 2 direct relationship triples and 2 fact nodes, the second also with no `evidenceRow`.) The question for each term
is whether it describes public evidence, which a restored fact needs, or
1.2's workbook, which no fact may rest on any more.

## The terms

| Term | What it says now | Users now | Proposal |
|---|---|---:|---|
| The nine predicates (`dependsOnOutputOf`, `informedBy`, `enabledBy`, `governedBy`, `constrainedBy`, `assuredBy`, `requires`, `precedes`, `triggeredBy`) | Neutral definitions of how one process relies on another | 1 (`governedBy`; the other eight 0) | Keep all nine. Their definitions name no company and no workbook, and the plan's method checks a source against them. `precedes` and `triggeredBy` have no held fact, so they come back only from new public evidence. |
| `CanonicalFact` | A fact node that "carries the workbook rows that support it" | 1 (DSBP-F-000001, which carries no workbook row) | Keep, rewritten: one relationship fact between two processes, as a node that names its subject, predicate and object and the public sources that support it. The direct triple stays; the node is its evidence record. |
| `factSubject`, `factPredicate`, `factObject` | The node's three ends | 1 each | Keep as they are. They name no workbook. |
| `evidenceRow` | "A relationship-workbook row (REL ID) that supports the fact" | 0 | Replace with a property whose value is a source record under `https://w3id.org/ds-bp/ontology/source/`, so a fact points at the register entry it rests on (for example `dsbp:evidenceSource`, range the source record). Drop `evidenceRow`, since a REL ID points into 1.2's workbook. |
| `evidenceBasis` and the `EvidenceBases` list | How firm the evidence is: `reference-model-assumption` or `source-confirmed`, both judged by "the source author", meaning 1.2's author | 0 | Rewrite the list to describe public evidence: for example `regulator-or-standard` (a tier-1 rule or standard states the link) and `three-companies` (three or more independent companies' disclosures state it). Drop both current values. A restored fact must be one or the other, so "assumption" has no place. |
| `reference-model-assumption` (its definition) | Names MPC: "No verified MPC procedure supports it" | 0 | Drop with the list's rewrite. It is the last literal of check V5's company-term failures that is not an IRI under the old namespace, so dropping it takes V5's count from 4 to 3. |
| `ScopedSequence` and its properties (`earlierProcess`, `laterProcess`, `sequenceScope`, `sequenceCondition`, `refinesSequence`, `sourceRow`) | A part of one process happens before a part of another, for each instance of a scope unit | 0 (the 17 sequences went with B22) | Deprecate, or drop. No held fact is a sequence, the held list has no `precedes` fact, and `sourceRow` points into the workbook. If a public source later states a scoped sequence (for example a tariff's nomination cycle per delivery period), the class can come back with that evidence. |
| `ScopeUnits` list (10 values) | The kinds of business object a sequence repeats for | 0 | Goes with `ScopedSequence`. |
| `linksToAncestor` | True when one end of a fact is an ancestor of the other; allowed only where "a source-author answer" states it | 0 | Keep, rewritten: allowed only where a public source that meets the evidence rules states the link. "Source author" means 1.2's author. The SG-11 rule still applies to restored facts. |

## What follows if the owner accepts

- The rewrite of `CanonicalFact`, the new evidence property and the new
  evidence-basis list go in the batch after the owner's answer, and that
  batch moves the restored facts onto them. Batch B24 restored the first
  fact before the answer: its node cites its sources with `dcterms:source`
  and carries no workbook row, so it fits either answer.
- If the owner drops `ScopedSequence`, its properties and `ScopeUnits`,
  that can be its own small batch, with the removals listed in
  `migration/core-removals.txt` for check V2.
- If the owner drops the reference-model assumption's definition, that
  leaves V5 with the 3 failures that are the ontology's own IRI and its
  two version IRIs, which the release settles.

## Open questions for the owner

1. Drop `ScopedSequence`, its six properties and the `ScopeUnits` list
   now, or deprecate them until a public source states a scoped sequence?
2. Accept the neutral rewrite of `CanonicalFact`, and replace
   `evidenceRow` with a property that points at a source record? The
   restored fact's node is an instance waiting on this answer.
3. Replace the evidence-basis list with two public-evidence values, and so
   drop the reference-model assumption?
4. Accept that CQ 39's graph part stays empty until a restoring batch
   brings back `dependsOnOutputOf` or `informedBy` facts?
5. For the Marketing group: test a sample of 20 and propose dropping the
   group if fewer than 5 find evidence (the plan's group 5)? (Note of 2026-12-01: the owner chose "Yes: sample
   20, drop if under 5" on the decision card of 2026-12-01 in the project thread. The sample found public
   evidence for 1 of 20 facts. Batch B27, DSBP-DEC-0098, applies it and drops the group's untested facts.)
