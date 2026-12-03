# Batch B47: the main handoff chain, from certified fuel to shipment loading

Status: applied to the working core, DSBP-DEC-0127 (decided, delegated under DSBP-DEC-0040; the owner chose on 2026-12-02 to hold the two links until ISA-95's own text or 3 refiners' filings state them). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B40 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B40's (DSBP-DEC-0050). (Note of 2026-12-02: batch B48's test takes the release files over, DSBP-DEC-0128; this batch's script still builds the core B48 builds on.) (Note of 2026-12-02: the batch was built and reviewed on batch B37, whose test it took the comparison from; on integration it was chained on B40, the last core batch before it, so the figures below are on B40's core.)

## Why

The outside industry review of 2026-12-02 found that the core no longer records the main handoff chain of a refinery: crude supply feeds the plan, the plan feeds the schedule, the schedule feeds blending, and certified product feeds dispatch. Batch B22 (DSBP-DEC-0093) held 1.2's facts for these links until public evidence supports them, and B26 (DSBP-DEC-0097) dropped 1.2's relationship vocabulary for the core's own predicates. The owner answered "All as recommended" on 2026-12-02 at 17:44 UTC to the coordinator's five calls on that review; the second restores the chain and accepts the ISA-95 standard as evidence for it. The review and its triage are kept with the project's files, outside this repository.

ISA-95 (ANSI/ISA-95, also published as IEC 62264) is the standard for how a plant's business systems and its operations systems hand work to each other. It splits the work into levels: Level 4 is business planning and logistics, Level 3 is manufacturing operations (detailed scheduling, dispatching), and Levels 2 to 0 run the equipment. ISA sells the standard's text. This batch read it in two free publications served by NIST: a handbook chapter whose material, it says, "is taken from" Part 1 of the standard, and a NIST contractor report that restates the levels and what passes between them.

Each link was read against the evidence rule of B24: a tier-1 standard or regulator's rule tied to the work, or the public disclosures of 3 or more independent companies, checked term by term (the subject's work, the object's work and the predicate's meaning), with every source a row names quoted word for word. One link passes and enters the core. Two do not, and are kept in `held.csv` for the owner.

## What changes

`facts.csv` has one row for the new fact: its neutral ID, its ends and predicate, its evidence basis, its sources (here the address of a source the core already holds), the sources cited as support only (none), each quotation with its source and section, the term-by-term check and its limits. `sources.csv` lists the sources this batch adds: none.

| Fact | Subject | Predicate and object | Sources |
|---|---|---|---|
| DSBP-F-000012 | DSBP-P-000106 Administer Scheduled Shipment Loading | requires DSBP-P-000734 Blend and Certify Finished Fuels | 40 CFR 1090.1310(b): a fuel manufacturer "must perform the following measurements before fuel ... from a given batch leaves the facility", sulfur for each batch of gasoline and diesel and RVP for each batch of summer gasoline |

The core defines `requires` as: the subject cannot validly start, proceed or reach its controlled state without the object, its completed control or its required condition. The rule bars the fuel leaving the facility before the measurements, not the loading. So the fact says that a refinery's shipment of gasoline or diesel cannot reach its controlled state, leaving the facility, without the certification work's completed testing; it does not say that loading cannot start first. The quotations are word for word from the eCFR page as read on 2026-12-02 (section last amended 2026-06-15).

For the fact the core gains:

- the direct triple between the two processes;
- a node at `https://w3id.org/ds-bp/ontology/fact/DSBP-F-000012`, typed `dsbp:CanonicalFact`, naming its subject, predicate and object, with `dcterms:source` and `dsbp:evidenceSource` on the rule's record, its `dsbp:evidenceBasis` (regulator or standard), the change note "Added by batch B47 under DSBP-DEC-0127." and one `skos:scopeNote`, the limits row of `facts.csv` (below), so the rule's limits reach the graph.

The rule's record is already in the core (batch B37) and is cited under its address. The approved list gains the node. The process, term, source and fact maps and the removals list do not change: the fact is new, so none of 1.2's facts is restored.

The core gains 10 triples: 1 direct triple and 9 on the fact node. (Note of 2026-12-03: 9 triples and 8 on the node until the pull request's review fix gave the node its scope note, DSBP-DEC-0127.) Nothing is removed. It holds 598 processes and 3 fact nodes, up from 2. V5 stays at 3, the three company names the core keeps on purpose. The taxonomy gate still reports 4 failures, TX-3's and TX-4's, as B28's list says. The script now refuses a regulator-or-standard fact that rests on no tier-1 source, by the tier in this batch's list or in the source register.

## Held for the owner: the plan, the schedule and blending

`held.csv` keeps, in the same columns, the two links read for the middle of the chain. Neither enters the core, and their IDs stay reserved. `held-sources.csv` lists the two NIST sources they cite, with their tiers.

| Fact | Subject | Predicate and object | Why it is held |
|---|---|---|---|
| DSBP-F-000010 | DSBP-P-000218 Production Scheduling | dependsOnOutputOf DSBP-P-000128 Refinery Planning and Optimization | The contractor report says "the resulting production plan is passed from Level 4 to Level 3" and Level 3 "consumes the production plan, creates a production schedule". But the standard's own text, in the chapter, names plant production scheduling among Level 4's functions and says Level 4 "establishes and modifies the basic plant production schedule". It puts planning and plant production scheduling both at Level 4 and states no handoff between them. The link rests on the report alone, which is tier 2; the script refuses the row. |
| DSBP-F-000011 | DSBP-P-000734 Blend and Certify Finished Fuels | dependsOnOutputOf DSBP-P-000218 Production Scheduling | The chapter's dispatching text says the flow of production "is governed by the sequence of operations", but not which activity's output that sequence is. The core's own notes put detailed unit-operation scheduling and the daily scheduling basis in Daily Execution Planning and Refining's operations layer, not in Production Scheduling. So the standard's Level 3 text describes that layer, and the step to blending is an inference that only the contractor report states. |

The independent review's first round found both problems, and the owner has been asked whether to count NIST's contractor report as ISA-95 evidence. If the owner does, both links can go in marked as resting on a tier 2 restatement; a reading consistent with the core's boundaries maps Production Scheduling to Level 4's basic plant production schedule and runs the handoff to blending through Daily Execution Planning. If not, they wait for the standard's own text or 3 refiners' filings. Either way, competency question 39's graph part, which follows `dependsOnOutputOf`, `triggeredBy` and `informedBy` from a changed process, still finds nothing from Refinery Planning and Optimization: `requires` is not one of its predicates.

On the chapter's standing: it says its material "is taken from" Annex D and Section 5.1 of ANSI/ISA-S95.00.01-2000, which does not promise the standard's words throughout; it is counted tier 1 here only on the chapter's own claim, and no fact in the core rests on it. That tier is unsettled until the owner answers: the script's tier check would let DSBP-F-000011 through on the chapter, so that link is held by judgement, not by the script. Before either link is revived, the owner should also say whether quoting ANSI/ISA text through the chapter is acceptable, as ISO and IEC text is never quoted. Its authors are at NIST and Purdue University, and NIST's publications portal serves the file; no issue date is recorded, since the saved text prints none.

## Limits of DSBP-F-000012

- The rule covers gasoline and diesel batches leaving a fuel manufacturer's facility: sulfur for each batch, and RVP for summer gasoline. It does not cover shipments from a terminal of fuel already certified, other fuels, or other countries' rules. Administer Scheduled Shipment Loading also covers terminals; the fact holds for the refinery's shipments only.
- The rule names two exceptions. Under its paragraph (f) a refiner may load gasoline or diesel onto a marine vessel and test it there, so loading may start first, but the fuel may not leave the area the paragraph sets before it meets the standards. Under 40 CFR 1090.1315 a fuel manufacturer using in-line blending equipment may qualify for a waiver from testing every batch before the fuel leaves the facility, testing composite samples instead; under such a waiver the fact does not hold batch by batch.
- These limits are in `facts.csv`, here and in the graph, as the fact node's one scope note, which is `facts.csv`'s limits text; the node still links the whole processes, as B24's nodes do. (Note of 2026-12-03: the scope note was added on the pull request's review; before it, the limits stood only in `facts.csv` and here.)
- No ISO or IEC text is quoted. IEC 62264 is named here only as the standard's other edition.

## What stays

- **The crude supply end stays held.** B22 holds 1.2's fact that Develop Feedstock Demand (DSBP-P-000368) depends on the output of Refinery Planning and Optimization (`https://w3id.org/mpc/ontology/fact/CM-1-2-5-2-2--dependsOnOutputOf--CM-1-1-4`). Two companies' filings say their planning model chooses the crude: United Refining's 10-K for fiscal 2016 and Petrobras's 6-K of March 2023. That is 2 companies, short of 3. A crude supply agreement filed by CVR Energy ties the monthly crude nomination to the refinery's charge rate but does not say that a plan sets the rate, so it is a lead only. An ISA-95 Part 1 draft on an unofficial site is a lead only. The fact stays held, and its fact map row does not change. These were read during the research and are not quoted here; their texts are not saved with the batch.
- **B22's dropped sequence stays dropped.** B22 excluded 1.2's scoped sequence from planning to scheduling. This batch does not restore it.
- **Nothing is merged or generalized.** The batch adds one link between existing processes and changes no label, definition or scope note, so no downstream content is lost.

## Tests

The test was written before the build, and pins the fact, its quotations and its source, and the two held links with theirs. It checks the node's shape, that nothing of the held links is in the core, that competency question 39 still finds nothing from the plan, that the crude supply fact stays held, that no fact of 1.2 is restored, that broken rows are refused (a regulator-or-standard row on no tier-1 source among them), that nothing else changes, that the built core passes V2 to V8 and the taxonomy gate as B28 lists, and that the release files are what the script writes. (Note of 2026-12-02: batch B48's test compares the release files now, DSBP-DEC-0128.) B40's test hands the byte comparison over (notes in B40's README), since the integration of 2026-12-02; B37's did before it.
