# Batch B47: the main handoff chain, from the plan to shipment loading

Status: applied to the working core, DSBP-DEC-0127 (proposed, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B37 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B37's (DSBP-DEC-0050).

## Why

The outside industry review of 2026-12-02 found that the core no longer records the main handoff chain of a refinery: crude supply feeds the plan, the plan feeds the schedule, the schedule feeds blending, and certified product feeds dispatch. Batch B22 (DSBP-DEC-0093) held 1.2's facts for these links until public evidence supports them, and B26 (DSBP-DEC-0097) dropped 1.2's relationship vocabulary for the core's own predicates. The owner answered "All as recommended" on 2026-12-02 at 17:44 UTC to the coordinator's five calls on that review; the second restores the chain and accepts the ISA-95 standard as evidence for it. The review and its triage are kept with the project's files, outside this repository.

ISA-95 (ANSI/ISA-95, also published as IEC 62264) is the standard for how a plant's business systems and its operations systems hand work to each other. It splits the work into levels: Level 4 is business planning, which sets what to produce and when; Level 3 is operations management, which turns that plan into a schedule and dispatches the work; Levels 2 to 0 run the equipment. ISA sells the standard's text. This batch reads it in two free NIST publications: a handbook chapter that reproduces part of the standard's own text, and a NIST contractor report that restates the levels and says what passes between them.

## What changes

`facts.csv` has one row for each new fact: its neutral ID, its ends and predicate, its evidence basis, its sources (keys of `sources.csv`, or the address of a source the core already holds), the sources cited as support only, each quotation with its source and section, the term-by-term check (the subject's work, the object's work and the predicate's meaning), and its limits. `sources.csv` lists the 2 sources this batch adds, with address, version, issue date and access date. The rules for each row are B24's: a fact passes on a tier-1 standard or regulator's rule tied to the work, or on the public disclosures of 3 or more independent companies, and every source a row names is quoted.

| Fact | Subject | Predicate and object | Sources |
|---|---|---|---|
| DSBP-F-000010 | DSBP-P-000218 Production Scheduling | dependsOnOutputOf DSBP-P-000128 Refinery Planning and Optimization | NIST GCR 19-022: Level 4 develops the production plan, "the resulting production plan is passed from Level 4 to Level 3", and Level 3 "consumes the production plan, creates a production schedule"; support: the NIST chapter's ISA-95 text, which puts plant production scheduling at Level 4, and the SNF overview of refinery planning, where crude scheduling uses "the optimal crude feed ... from the production plan" |
| DSBP-F-000011 | DSBP-P-000734 Blend and Certify Finished Fuels | dependsOnOutputOf DSBP-P-000218 Production Scheduling | the NIST chapter's ISA-95 text: dispatching sends jobs and batches to equipment and personnel, and "the flow is governed by the sequence of operations"; NIST GCR 19-022: Level 3 "must translate the production schedule into tasks or jobs"; support: the SNF overview, where refinery scheduling covers "blending of components to finished products" |
| DSBP-F-000012 | DSBP-P-000106 Administer Scheduled Shipment Loading | requires DSBP-P-000734 Blend and Certify Finished Fuels | 40 CFR 1090.1310(b): a fuel manufacturer must test each batch of gasoline and diesel "before fuel ... from a given batch leaves the facility" |

The predicates are the core's own. `dependsOnOutputOf`: the subject process consumes an output of the object process, stored from consumer to producer. `requires`: the subject cannot validly proceed without the object's completed control. Each quotation is word for word from the source as read on 2026-12-02. The SNF overview is a PDF whose text layer breaks some words and joins others; its quotations match the text once those breaks are closed up. The saved texts sit with the review record in the project files.

For each fact the core gains:

- the direct triple between the two processes;
- a node at `https://w3id.org/ds-bp/ontology/fact/<ID>`, typed `dsbp:CanonicalFact`, naming its subject, predicate and object, with one `dcterms:source` for each source, a `dsbp:evidenceSource` for each source that is not support only, its `dsbp:evidenceBasis` (regulator or standard) and the change note "Added by batch B47 under DSBP-DEC-0127.".

Each new source gets a record (`dcterms:BibliographicResource` with title, publisher, version, issue date and access date), written as batch B5 writes them. The SNF overview and 40 CFR 1090.1310 are already in the core and are cited under their records' addresses. The approved list gains the 3 nodes and the 2 source records. The process, term, source and fact maps and the removals list do not change: the facts are new, so none of 1.2's facts is restored and none of the fact map's rows changes.

The core gains 44 triples: 3 direct triples, 29 on the 3 fact nodes and 12 on the 2 new source records. Nothing is removed. It holds 580 processes and 5 fact nodes, up from 2. V5 stays at 3, the three company names the core keeps on purpose. The taxonomy gate still reports 4 failures, TX-3's and TX-4's, as B28's list says. Neither NIST publication names a refiner, so V5 stays at 3 with this batch's sources in the core.

Competency question 39 asks what is affected upstream or downstream when a meaning changes. Until now its graph part found nothing (B24's `PLAN.md`). With these facts it finds the chain: a change to Refinery Planning and Optimization reaches Production Scheduling, and through it Blend and Certify Finished Fuels. The test runs that query.

## Judgement calls for the owner

- **NIST's publications as ISA-95 evidence.** The owner accepted ISA-95 as evidence. Its text is sold, so this batch reads it through NIST. The handbook chapter reproduces the standard's own text, so it counts as the standard (tier 1). The link from the plan to the schedule, though, is stated only in NIST's contractor report (tier 2), whose disclaimer says its contents do not necessarily reflect NIST's views. The chapter's text supports it: it puts plant production scheduling among Level 4's functions, which is where the plan is made. This batch counts the report as a restatement of the standard. If the owner does not, DSBP-F-000010 waits until the standard's own text, or 3 companies, is read.
- **The levels apply to a refinery.** ISA-95 covers manufacturing in general. Each term check maps the refinery process to its level by the process's own definition: planning sets crude intake, operating modes and yield targets over weeks or months (Level 4); scheduling sequences campaigns, blends and movements (Level 3); blending is production work run as jobs (Levels 2 to 0). The SNF overview, a research survey of refinery planning and scheduling, is cited as support for the refinery case.

## Limits

- DSBP-F-000011 holds for the blending work of Blend and Certify Finished Fuels. Its certification work, sampling and testing the fuel, is not shown to consume the schedule. The dispatching step between scheduling and blending, which the core places in Daily Execution Planning, is not recorded as its own fact.
- DSBP-F-000012 covers gasoline and diesel batches leaving a fuel manufacturer's facility: sulfur for each batch, and RVP for summer gasoline. It does not cover shipments from a terminal of fuel already certified, other fuels, or other countries' rules. Its exceptions stand: under paragraph (f) a refiner may load gasoline or diesel onto a marine vessel and test it there, so loading may start first, but the fuel may not leave the area the paragraph sets before it meets the standards.
- No ISO or IEC text is quoted. IEC 62264 is named here only as the standard's other edition.

## What stays

- **The crude supply end stays held.** B22 holds 1.2's fact that Develop Feedstock Demand (DSBP-P-000368) depends on the output of Refinery Planning and Optimization (`https://w3id.org/mpc/ontology/fact/CM-1-2-5-2-2--dependsOnOutputOf--CM-1-1-4`). Two companies say in their filings that the planning model chooses the crude: United Refining (10-K for fiscal 2016: an LP model "selects the most profitable feedstock and product mix") and Petrobras (6-K of March 2023: its refineries "do not have autonomy to choose the oil to be processed", which an integrated model of operational planning sets). That is 2 companies, short of 3. CVR Energy's crude supply agreement with Trafigura ties the monthly crude nomination to the refinery's charge rate, but it does not say that a plan sets the rate, so it is a lead only. An ISA-95 Part 1 draft on an unofficial site is a lead only, and the SNF overview is support only. The fact stays held, and its fact map row does not change.
- **B22's dropped sequence stays dropped.** B22 excluded 1.2's scoped sequence from planning to scheduling. DSBP-F-000010 is a new fact with its own predicate and sources; it does not restore that record.
- **Nothing is merged or generalized.** The batch adds links between existing processes and changes no label, definition or scope note, so no downstream content is lost.

## Tests

The test was written before the build, and pins each fact, its quotations and its sources. It checks each node's shape, the chain, competency question 39, that the crude supply fact stays held, that no fact of 1.2 is restored, that broken rows are refused, that nothing else changes, that the built core passes V2 to V8 and the taxonomy gate as B28 lists, and that the release files are what the script writes. B37's test hands the byte comparison over (notes in B37's README).
