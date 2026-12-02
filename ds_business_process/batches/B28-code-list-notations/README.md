# Batch B28: each code-list value's neutral ID as its notation

This batch gives each of the 36 code-list values that had no notation exactly one: its neutral ID. The rule joins two decisions already recorded, so the batch applies it under the delegation of DSBP-DEC-0040.

Status: applied to the working core, DSBP-DEC-0100 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B27 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B27's (DSBP-DEC-0050). (Note of 2026-12-02: batch B36's test takes the release files over, DSBP-DEC-0111; this batch's script still builds the core B36 builds on.)

## Why

`check_taxonomy.py`, the ontology skill's mechanical check, fails a concept with no `skos:notation`. B26's `taxonomy-known.csv` lists 36 such failures as TX-1: every value of 9 of the core's 10 code lists. The baseline has 46; batch B26 dropped 12 values and added 2 (DSBP-DEC-0097).

## The rule

- **DSBP-DEC-0048:** each process concept carries exactly one `skos:notation`, its own neutral ID, such as `DSBP-P-000123`. The SKOS Reference (W3C Recommendation, 18 August 2009, section 6) defines a notation as a string that identifies a concept within its scheme. The ontology skill's master copy (`skills/data/ontology/references/identity-taxonomy.md`, Step 2, rule 2) keeps a source's local IDs as notations, except in a build that generalizes an existing release, which mints neutral IDs as the notations and slugs.
- **DSBP-DEC-0091:** a code-list value's neutral ID is its local path under `https://w3id.org/ds-bp/ontology/`, such as `hold-status/no-hold`. B20's README gives the reason: a code-list value has no place in the hierarchy to give, and its slug was minted once from its label.

Together they give the rule: a code-list value's one notation is its local path. `hold-status/no-hold` has the notation "hold-status/no-hold", and `cadence/daily` has "cadence/daily". The notation is a plain literal with no language tag, as the processes' notations are. The batch uses the whole local path, not the slug alone, because DSBP-DEC-0091 names the path as the neutral ID.

## What changes

| Code list | Path | Values | Example notation |
|---|---|---|---|
| Business domain | `business-domain/` | 7 | "business-domain/refining" |
| Cadence | `cadence/` | 5 | "cadence/monthly" |
| Concept kind | `concept-kind/` | 3 | "concept-kind/structural-anchor" |
| Evidence basis | `evidence-basis/` | 2 | "evidence-basis/three-companies" |
| Governance status | `governance-status/` | 5 | "governance-status/approved-baseline" |
| Hold status | `hold-status/` | 5 | "hold-status/no-hold" |
| Lifecycle status | `lifecycle-status/` | 3 | "lifecycle-status/active" |
| Operating mode | `operating-mode/` | 3 | "operating-mode/event-driven" |
| Planning level | `planning-level/` | 3 | "planning-level/tactical" |
| Total | | 36 | |

The core gains 36 triples, one `skos:notation` on each value. Nothing else in the core changes: no label, definition, change note or IRI. The migration, term, source and fact maps, the approved list and the removals list are B27's. The term map's rows for these values stay `retained`, since a notation adds an identifier and changes no meaning. Check V3 ignores `skos:notation` (BUILD-STATUS, item 3), so the approved list needs no new entry. The core still has 556 processes.

The script refuses a value whose IRI is not a list and a slug under the namespace, a value in no scheme or in more than one, and a notation that another value of the same scheme already has.

## What stays

- The 5 values of the APQC mapping-decision list keep their notations: "ADOPTED", "NO CANDIDATE", "NO SOURCE", "REJECTED" and "REVIEW LINK". These are the codes 1.2's definition review wrote, not neutral IDs. Whether they take their local paths instead, which would take 1.2's codes off the concepts as DSBP-DEC-0031 did for the processes' codes, is left open for a later batch.
- The other rows of the taxonomy list: TX-3, the 2 annotation properties that have a range, and TX-4, the 2 literals with no language tag, wait for their own batches.

## Result

`check_taxonomy.py` on the core falls from 40 failures to 4: the 36 TX-1 failures go, and TX-3's 2 and TX-4's 2 stay. This batch's `taxonomy-known.csv` is B26's less the TX-1 row. V5 stays at 3. Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass.

## Tests

`test_b28_code_list_notations.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- Each value with no notation in B27's core gets exactly one, its local path, as a plain literal; there are 36, in 9 lists. The APQC values keep their codes. Every concept now has exactly one notation, unique in its scheme.
- A value outside the namespace's paths, a value in no scheme, a value in two schemes and a notation another value of the scheme already has are refused, each with a tamper test.
- The core is B27's plus the 36 notation triples; the maps, the approved list and the removals list are B27's.
- V5 stays at 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass; the taxonomy gate holds with this batch's list, which is B26's less exactly the TX-1 row.
- The README, the decision row, BUILD-STATUS and the dated notes in B20's, B26's and B27's records state the rule and the figures, each computed from the data.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test. (Note of 2026-12-02: batch B36's test compares the release files now, DSBP-DEC-0111.)
