# Batch B44: wholesale and marketing tidy-up (batch C8 of the balance sweep)

This batch merges 17 processes into 9 survivors, renames 7 processes, moves one, and adds one: Manage Branded Fuel Supply Agreements with Distributors and Dealers (DSBP-P-000810). It updates 18 cross-references: other processes that named a merged or renamed process by its old label, listed a merged process as one of their steps, or now hold or border a moved or new process. The core goes from 556 processes to 540.

Status: applied to the working core, DSBP-DEC-0119 (proposed, delegated under DSBP-DEC-0040, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B28 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B28's (DSBP-DEC-0050).

## Approval

The owner approved two cards on 2026-12-02. On the additions card, "Add the 29 ready ones now", which covers ready row 29 of the balance sweep (`wave1/balance/COMBINED.md`, section 2): the branded supply agreements process. Row 28 (rack price posting) was marked "near", not ready, so this batch leaves it out. On the trims card, "Merges and lifts; moves one by one", which approves the merges of T14 to T17; each move of a process to another area or to the company layer goes back to the owner one at a time, so this batch makes none. The one move here, of the measurement framework to Marketing Insight and Metrics Stewardship, stays inside Marketing and is part of the T14 merge (decision pack 7, Q-B2).

## What changes

| trim | merged away | survivor (new label) | why one process |
|---|---|---|---|
| T14 | DSBP-P-000466, 000472, 000477, 000485, 000491 | DSBP-P-000460 Define Marketing Measurement Framework, moved under DSBP-P-000426 at level 5 | the same framework activity once per strategy topic; the topic is a dimension (decision pack 7, Q-B2 and X-5; commercial sweep H3) |
| T15 | DSBP-P-000562 Measure & report | DSBP-P-000545 Marketing Performance Analysis | a vague label that duplicates Marketing Performance Analysis (commercial sweep H9) |
| T16a | DSBP-P-000528 Integrated Marketing Planning (Advertising) | DSBP-P-000529 Marketing Communications Planning | empty and overlapping with communications planning (commercial sweep H8) |
| T16b | DSBP-P-000542, 000543 | DSBP-P-000544 Create Promotional and Site Marketing Calendar | one calendar split by level (event, point of purchase, site); decision pack 7, X-4, with no move to Retail (commercial sweep H8) |
| T16b | DSBP-P-000533, 000535 | DSBP-P-000536 Define Communications Mix, Budgets and Plan | the mix model and the budget allocation are parts of the communications plan (commercial sweep H8) |
| T17 | DSBP-P-000575, 000578 | DSBP-P-000584 Set Up and Administer Card Accounts | card-issuer steps of one card-program activity (commercial sweep H7) |
| T17 | DSBP-P-000587, 000577 | DSBP-P-000580 Manage Card Transactions and Fraud | card-issuer steps of one card-program activity (commercial sweep H7) |
| T17 | DSBP-P-000586 | DSBP-P-000585 Manage Card Limits and Delinquency | card-issuer steps of one card-program activity (commercial sweep H7) |
| T17 | DSBP-P-000583 | DSBP-P-000582 Bill and Reimburse Card Programs | card-issuer steps of one card-program activity (commercial sweep H7) |

T16b also says to trim Marketing Communications Planning (DSBP-P-000529) from 10 steps to 6, without naming the steps. This batch makes one such merge, the mix model and the budget allocation into the communications plan (DSBP-P-000533 and 000535 into 000536), whose definition already names channels and budgets, and the removal of Integrated Marketing Planning (Advertising) under T16a, so 529 goes from 10 steps to 8. Two further pairs read as the same work, DSBP-P-000538 into 000531 and DSBP-P-000532 into 000530, are this batch's reading, not named in the trims list, the commercial sweep's tables or decision pack 7; the batch leaves them out as the cautious call, for the integrator or a later batch to settle. DSBP-P-000539 is a move (T25), so it waits for the owner.

Each survivor takes the merged process's sources, references, inputs and labels (its preferred and alternative labels become alternative labels). In the migration map the merged process is `excluded`, with an empty new IRI and a note naming its survivor, and the survivor is `modified`, with a note naming what it took in. The brief asks that a merged IRI point to its survivor; check V2 lets an `excluded` row carry no new IRI, and a row that keeps its IRI must name a concept that still exists, so the survivor can only be named in the note. That limit applies to every merge batch, and is logged as a skill gap (SG-B44-1). The map notes do not repeat the survivors' new labels or DSBP-P-000460's new parent; those are in this README and the core. No process-to-process fact and no lane placement names a merged process.

The definitions of DSBP-P-000545, 000529, 000544 and 000536 stay as they were, and their scope notes take in each merged process's content. Two of those definitions do not name all of their new work: 545's names spend, campaign returns and customer programs but not sales-performance measurement, and 544's names only the site-level calendar under its new label. Widening them needs a public source for each, which this batch does not have; it is left open for a later batch, and the scope notes hold the work meanwhile. DSBP-P-000460 and the four card survivors get new definitions. 000460's cites the Petroleum Marketing Monthly (U.S. Energy Information Administration), which supports only its example clause, "petroleum product prices and volumes"; the rest of the definition is the five merged definitions joined, from the predecessor. The four card definitions claim only what three or more of four card operators' published terms show (Pilot, Maverik, FLEETCOR for Casey's, WEX Bank for ExxonMobil). The rest of each survivor's work stays in its scope note, which says which parts are carried over from the predecessor's wording: the onboarding controls and authenticated instruction, card renewal and blocking, transaction confirmation for billing cycles, acceptance-side reconciliation, data for bad-debt assessment, supplying data to enterprise invoicing, and reimbursing accepting sites. DSBP-P-000580's operating mode changes from periodic to continuous, since fraud monitoring runs continuously; each card survivor's scope note says how each merged part runs. See `evidence.md`. The card terms' source records carry the access date 2026-12-01, when batch B25 first read them; this batch read them again on 2026-12-02.

The new process, DSBP-P-000810, sits under Channel & Partner Management (DSBP-P-000550) at level 5. Its definition and scope note rest on the Petroleum Marketing Practices Act (15 U.S.C. 2801 and 2802), which counts a contract to supply motor fuel sold or consigned under a refiner's trademark as a franchise, and on six companies' annual reports, cited as its sources (Marathon Petroleum, Valero, Sunoco LP, Global Partners, Phillips 66, Delek), which name branded supply to jobbers, distributors and dealers. Its five examples quote company filings, which check V5 allows in `skos:example`.

The 18 cross-references: DSBP-P-000621, 000597, 000603, 000624, 000644, 000479, 000481, 000547 and 000546 named a merged or renamed process by its old label; DSBP-P-000456, 000461, 000467, 000473, 000486 and 000555 listed a merged process as their own step; DSBP-P-000426 and 000550 now hold the moved and the new process; DSBP-P-000551 borders the new process, as the new process's scope note borders it. Survivors also lose the 5 inputs that named their own merged parts (on DSBP-P-000529, 000536, 000544 and 000580), and DSBP-P-000582's two copies of one input become one input naming DSBP-P-000580. Old 1.2 codes that other scope notes cite (such as CM-1-3-5-2) stay; the migration map's notes name each merged code's survivor.

The merges and the step-list edits change which literals say "KPI Store": the core now has 25 on 18 processes, against the 46 that batch B18 recorded. B18's record stays as of B17's core, and its test now reads that core, with a dated note in its README.

Integration notes: the KPI module's link from fuel gallons sold per store to DSBP-P-000477 must point to DSBP-P-000460, its survivor, when the module is rebuilt. Every merge batch meets the same map limit (a merged row is excluded with its survivor in the note only). `batch_suite.py freeze` is not run here: it runs once a batch has merged.

## The fidelity rule

The build brief's fidelity rule: a merge happens only if every distinctive item of the merged process (mode, commodity, regulation, industry term, actor, trigger, output) lands in the survivor's definition, scope note, example or dimension value. The fidelity table lists 243 distinctive items. `build_candidate.py` refuses the build when any listed words are missing from the field named, or when a merged process has no row; the test checks both refusals on a broken copy. The test also guards the table's completeness: each item of a merged process's in-scope and out-of-scope lists is in its survivor word for word (its bracketed codes aside), or the table has a row for it, whose item begins "in scope:" or "out of scope:".

| removed process | distinctive item | where it lives in the survivor (field: words) |
|---|---|---|
| DSBP-P-000466 Define Pricing Measurement Framework | the activity: measurement framework design | DSBP-P-000460 definition: "measurement framework" |
| DSBP-P-000466 Define Pricing Measurement Framework | the KPI routing rule | DSBP-P-000460 scopeNote: "may nominate measures as candidate KPIs but does not approve, publish, version, calculate, certify, or govern enterprise KPIs" |
| DSBP-P-000466 Define Pricing Measurement Framework | input: stewarded metric definitions | DSBP-P-000460 scopeNote: "metrics stewarded by this process's parent" |
| DSBP-P-000466 Define Pricing Measurement Framework | subject: pricing | DSBP-P-000460 definition: "pricing" |
| DSBP-P-000466 Define Pricing Measurement Framework | measure: price realization | DSBP-P-000460 scopeNote: "price realization" |
| DSBP-P-000466 Define Pricing Measurement Framework | measure: margin capture | DSBP-P-000460 scopeNote: "margin capture" |
| DSBP-P-000466 Define Pricing Measurement Framework | measure: differential integrity | DSBP-P-000460 scopeNote: "differential integrity" |
| DSBP-P-000466 Define Pricing Measurement Framework | measure: discount leakage | DSBP-P-000460 scopeNote: "discount leakage" |
| DSBP-P-000466 Define Pricing Measurement Framework | measure: competitive position | DSBP-P-000460 scopeNote: "competitive position" |
| DSBP-P-000466 Define Pricing Measurement Framework | consumer: Analyze Pricing Performance | DSBP-P-000460 scopeNote: "Analyze Pricing Performance (DSBP-P-000464)" |
| DSBP-P-000466 Define Pricing Measurement Framework | input: integrated pricing strategy | DSBP-P-000460 keyInputFlow: "Integrated pricing strategy" |
| DSBP-P-000466 Define Pricing Measurement Framework | label kept | DSBP-P-000460 altLabel: "Define Pricing Measurement Framework" |
| DSBP-P-000466 Define Pricing Measurement Framework | prior label kept | DSBP-P-000460 priorPreferredLabel: "Define KPI Framework (Pricing)" |
| DSBP-P-000472 Define Channel Measurement Framework | the activity: measurement framework design | DSBP-P-000460 definition: "measurement framework" |
| DSBP-P-000472 Define Channel Measurement Framework | the KPI routing rule | DSBP-P-000460 scopeNote: "may nominate measures as candidate KPIs but does not approve, publish, version, calculate, certify, or govern enterprise KPIs" |
| DSBP-P-000472 Define Channel Measurement Framework | input: stewarded metric definitions | DSBP-P-000460 scopeNote: "metrics stewarded by this process's parent" |
| DSBP-P-000472 Define Channel Measurement Framework | subject: sales and distribution channels | DSBP-P-000460 definition: "sales and distribution channels" |
| DSBP-P-000472 Define Channel Measurement Framework | measure: coverage | DSBP-P-000460 scopeNote: "Channel measures span coverage" |
| DSBP-P-000472 Define Channel Measurement Framework | measure: volume and share by segment | DSBP-P-000460 scopeNote: "volume and share by segment" |
| DSBP-P-000472 Define Channel Measurement Framework | measure: channel economics and cost-to-serve | DSBP-P-000460 scopeNote: "channel economics and cost-to-serve trends" |
| DSBP-P-000472 Define Channel Measurement Framework | measure: engagement and partner health | DSBP-P-000460 scopeNote: "engagement and partner health" |
| DSBP-P-000472 Define Channel Measurement Framework | alignment: channel-of-trade diagnostics | DSBP-P-000460 scopeNote: "channel-of-trade diagnostics (DSBP-P-000449)" |
| DSBP-P-000472 Define Channel Measurement Framework | exclusion: channel measurement execution | DSBP-P-000460 scopeNote: "Channel & Partner Management, DSBP-P-000550" |
| DSBP-P-000472 Define Channel Measurement Framework | input: channel design outputs | DSBP-P-000460 keyInputFlow: "Channel design outputs" |
| DSBP-P-000472 Define Channel Measurement Framework | label kept | DSBP-P-000460 altLabel: "Define Channel Measurement Framework" |
| DSBP-P-000472 Define Channel Measurement Framework | prior label kept | DSBP-P-000460 priorPreferredLabel: "Define KPI Framework (Channel)" |
| DSBP-P-000477 Define Network Measurement Framework | the activity: measurement framework design | DSBP-P-000460 definition: "measurement framework" |
| DSBP-P-000477 Define Network Measurement Framework | the KPI routing rule | DSBP-P-000460 scopeNote: "may nominate measures as candidate KPIs but does not approve, publish, version, calculate, certify, or govern enterprise KPIs" |
| DSBP-P-000477 Define Network Measurement Framework | input: stewarded metric definitions | DSBP-P-000460 scopeNote: "metrics stewarded by this process's parent" |
| DSBP-P-000477 Define Network Measurement Framework | subject: the retail network | DSBP-P-000460 definition: "the retail network" |
| DSBP-P-000477 Define Network Measurement Framework | measure: coverage against targets | DSBP-P-000460 scopeNote: "coverage against targets" |
| DSBP-P-000477 Define Network Measurement Framework | measure: per-site and network unit economics | DSBP-P-000460 scopeNote: "per-site and network unit economics" |
| DSBP-P-000477 Define Network Measurement Framework | measure linked by the KPI sweep: fuel gallons sold per store | DSBP-P-000460 scopeNote: "fuel gallons sold per store" |
| DSBP-P-000477 Define Network Measurement Framework | measure: format performance | DSBP-P-000460 scopeNote: "format performance" |
| DSBP-P-000477 Define Network Measurement Framework | measure: network health | DSBP-P-000460 scopeNote: "network health" |
| DSBP-P-000477 Define Network Measurement Framework | input: network design outputs | DSBP-P-000460 scopeNote: "Network Design (Retail) (DSBP-P-000473)" |
| DSBP-P-000477 Define Network Measurement Framework | input kept | DSBP-P-000460 keyInputFlow: "Network design outputs" |
| DSBP-P-000477 Define Network Measurement Framework | label kept | DSBP-P-000460 altLabel: "Define Network Measurement Framework" |
| DSBP-P-000477 Define Network Measurement Framework | prior label kept | DSBP-P-000460 priorPreferredLabel: "Define KPI Framework (Network)" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | the activity: measurement framework design | DSBP-P-000460 definition: "measurement framework" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | the KPI routing rule | DSBP-P-000460 scopeNote: "may nominate measures as candidate KPIs but does not approve, publish, version, calculate, certify, or govern enterprise KPIs" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | input: stewarded metric definitions | DSBP-P-000460 scopeNote: "metrics stewarded by this process's parent" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | subject: marketing communications | DSBP-P-000460 definition: "marketing communications" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | measure: reach and audience delivery | DSBP-P-000460 scopeNote: "reach and audience delivery" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | measure: engagement | DSBP-P-000460 scopeNote: "engagement, message effectiveness" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | measure: message effectiveness | DSBP-P-000460 scopeNote: "message effectiveness" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | measure: cost-efficiency by channel | DSBP-P-000460 scopeNote: "cost-efficiency by channel" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | consumer: Marketing Performance Analysis | DSBP-P-000460 scopeNote: "consumed by Marketing Performance Analysis (DSBP-P-000545)" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | input: channel-communication strategies | DSBP-P-000460 keyInputFlow: "The channel-communication strategies" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | label kept | DSBP-P-000460 altLabel: "Define Marketing Communications Measurement Framework" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | prior label kept | DSBP-P-000460 priorPreferredLabel: "Define KPI Framework (Marketing Communications)" |
| DSBP-P-000491 Define Operating Model Measurement Framework | the activity: measurement framework design | DSBP-P-000460 definition: "measurement framework" |
| DSBP-P-000491 Define Operating Model Measurement Framework | the KPI routing rule | DSBP-P-000460 scopeNote: "may nominate measures as candidate KPIs but does not approve, publish, version, calculate, certify, or govern enterprise KPIs" |
| DSBP-P-000491 Define Operating Model Measurement Framework | input: stewarded metric definitions | DSBP-P-000460 scopeNote: "metrics stewarded by this process's parent" |
| DSBP-P-000491 Define Operating Model Measurement Framework | subject: the marketing operating model | DSBP-P-000460 definition: "the marketing operating model" |
| DSBP-P-000491 Define Operating Model Measurement Framework | measure: process cycle and quality performance against the blueprint | DSBP-P-000460 scopeNote: "process cycle and quality performance against the blueprint" |
| DSBP-P-000491 Define Operating Model Measurement Framework | measure: capability health | DSBP-P-000460 scopeNote: "capability health" |
| DSBP-P-000491 Define Operating Model Measurement Framework | measure: operating efficiency | DSBP-P-000460 scopeNote: "operating efficiency" |
| DSBP-P-000491 Define Operating Model Measurement Framework | input: blueprints and frameworks | DSBP-P-000460 scopeNote: "blueprints and frameworks of Operating Model Design (DSBP-P-000486)" |
| DSBP-P-000491 Define Operating Model Measurement Framework | input kept | DSBP-P-000460 keyInputFlow: "Blueprints and frameworks" |
| DSBP-P-000491 Define Operating Model Measurement Framework | label kept | DSBP-P-000460 altLabel: "Define Operating Model Measurement Framework" |
| DSBP-P-000491 Define Operating Model Measurement Framework | prior label kept | DSBP-P-000460 priorPreferredLabel: "Define KPI Framework (Operating Model)" |
| DSBP-P-000562 Measure & report | activity: execute approved sales-performance measures | DSBP-P-000545 scopeNote: "executing approved sales-performance measures against targets, account plans, and the relevant measurement frameworks" |
| DSBP-P-000562 Measure & report | outputs: pursuit, conversion, account and serving views | DSBP-P-000545 scopeNote: "pursuit, conversion, account, and serving views and variance findings" |
| DSBP-P-000562 Measure & report | consumer: margin-gap analysis | DSBP-P-000545 scopeNote: "Analyze Gaps Between Forecast & Actual Margins (DSBP-P-000527)" |
| DSBP-P-000562 Measure & report | KPI routing | DSBP-P-000545 scopeNote: "routing candidate KPI proposals through the KPI Store" |
| DSBP-P-000562 Measure & report | cadence: weekly | DSBP-P-000545 scopeNote: "weekly for sales execution" |
| DSBP-P-000562 Measure & report | rule: governed actuals consumed, never produced | DSBP-P-000545 scopeNote: "Governed actuals from Finance are consumed, never produced" |
| DSBP-P-000562 Measure & report | boundary: quota and incentive measurement | DSBP-P-000545 scopeNote: "quota and incentive measurement belong to the performance-management processes" |
| DSBP-P-000562 Measure & report | boundary: plan corrections | DSBP-P-000545 scopeNote: "plan corrections stay with Sales Planning (DSBP-P-000523)" |
| DSBP-P-000562 Measure & report | input: governed actuals | DSBP-P-000545 keyInputFlow: "Governed actuals (Finance)" |
| DSBP-P-000562 Measure & report | input: pipeline and account evidence | DSBP-P-000545 keyInputFlow: "pipeline and account evidence" |
| DSBP-P-000562 Measure & report | label kept | DSBP-P-000545 altLabel: "Measure & report" |
| DSBP-P-000562 Measure & report | alternative label kept | DSBP-P-000545 altLabel: "Measure and Report Sales Performance" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | activity: one integrated advertising plan | DSBP-P-000529 scopeNote: "consolidating campaign-level advertising and media needs into one integrated advertising plan" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | output: calendar and budget envelope | DSBP-P-000529 scopeNote: "integrated advertising calendar and budget envelope under the applicable delegation of authority" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | activity: resolve cross-campaign conflicts | DSBP-P-000529 scopeNote: "prioritizing and resolving conflicts across campaigns, brands, and channels" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | authority limit | DSBP-P-000529 scopeNote: "cannot create new funding, approve media commitments beyond authority, or override Legal/Compliance claim/disclosure approval" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | handoff to media buying | DSBP-P-000529 scopeNote: "issuing the integrated plan to media buying and execution through the procurement and execution controls" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | implements media strategy | DSBP-P-000529 scopeNote: "Define Media Strategy, DSBP-P-000479" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | implements advertising strategy | DSBP-P-000529 scopeNote: "Define Advertising Strategy, DSBP-P-000481" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | output kept | DSBP-P-000529 primaryOutputFlow: "integrated advertising plan, calendar, and budget envelope" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | input: budget envelope | DSBP-P-000529 keyInputFlow: "budget envelope (delegated authority)" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | label kept | DSBP-P-000529 altLabel: "Integrated Marketing Planning (Advertising)" |
| DSBP-P-000542 Create Promotional Event Calendar | activity: event calendar across channels and periods | DSBP-P-000544 scopeNote: "schedules promotional events across channels and periods" |
| DSBP-P-000542 Create Promotional Event Calendar | input: promotional plan | DSBP-P-000544 scopeNote: "Define Promotional Plan, DSBP-P-000541" |
| DSBP-P-000542 Create Promotional Event Calendar | synchronization: supply and inventory readiness | DSBP-P-000544 scopeNote: "supply and inventory readiness through the accountable operating processes" |
| DSBP-P-000542 Create Promotional Event Calendar | forecast input to Produce Demand Forecast | DSBP-P-000544 scopeNote: "agreed sales-side forecast input under Develop & Agree Demand Forecasting Process (DSBP-P-000525)" |
| DSBP-P-000542 Create Promotional Event Calendar | Produce Demand Forecast | DSBP-P-000544 scopeNote: "Produce Demand Forecast (DSBP-P-000004)" |
| DSBP-P-000542 Create Promotional Event Calendar | boundary: supply commitments | DSBP-P-000544 scopeNote: "supply commitments (operating processes)" |
| DSBP-P-000542 Create Promotional Event Calendar | output kept | DSBP-P-000544 primaryOutputFlow: "promotional event" |
| DSBP-P-000542 Create Promotional Event Calendar | label kept | DSBP-P-000544 altLabel: "Create Promotional Event Calendar" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | activity: POP calendar at forecourts and stores | DSBP-P-000544 scopeNote: "at forecourts, stores, and other points of sale per site cluster and period" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | alignment: POS communication strategy | DSBP-P-000544 scopeNote: "Define POS Communication Strategy, DSBP-P-000482" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | material and display readiness | DSBP-P-000544 scopeNote: "material and display readiness" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | POS exclusions (fuel price, pump signs, legal metrology, labeling) | DSBP-P-000544 scopeNote: "no fuel-price setting, pump-sign configuration, legal metrology, product labeling, or price-display execution" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | output kept | DSBP-P-000544 primaryOutputFlow: "point-of-purchase" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | label kept | DSBP-P-000544 altLabel: "Create Point Of Purchase (Pop) Promotional Calendar" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | alternative label kept | DSBP-P-000544 altLabel: "Create Point-of-Purchase (POP) Promotional Calendar" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | activity: mix model | DSBP-P-000536 scopeNote: "Mix modeling allocates communications effort and spend across the channel roles set by strategy (media, direct, POS, digital, internal)" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | update from performance evidence | DSBP-P-000536 scopeNote: "updates the mix from performance evidence" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | assumptions and confidence | DSBP-P-000536 scopeNote: "states its assumptions and confidence" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | boundary: channel-role strategy | DSBP-P-000536 scopeNote: "channel-role strategy stays with Marketing Communications Strategy (DSBP-P-000478)" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | boundary: technology ownership | DSBP-P-000536 scopeNote: "model/technology ownership (technology owners)" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | label kept | DSBP-P-000536 altLabel: "Develop / Update Marketing Mix Model" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | alternative label kept | DSBP-P-000536 altLabel: "Develop and Update Marketing Mix Model" |
| DSBP-P-000535 Define Resource Allocation / Budgets | activity: distribute the approved envelope | DSBP-P-000536 scopeNote: "distributes the approved communications budget envelope across needs, campaigns, and channels per the mix model" |
| DSBP-P-000535 Define Resource Allocation / Budgets | tracking committed versus available | DSBP-P-000536 scopeNote: "tracks committed versus available within the planning cycle" |
| DSBP-P-000535 Define Resource Allocation / Budgets | delegation of authority | DSBP-P-000536 scopeNote: "under the applicable delegation of authority" |
| DSBP-P-000535 Define Resource Allocation / Budgets | boundary: budget approval with Finance | DSBP-P-000536 scopeNote: "budget approval and financial control are Finance's and the management authorities'" |
| DSBP-P-000535 Define Resource Allocation / Budgets | boundary: procurement commitments | DSBP-P-000536 scopeNote: "procurement commitments follow Procurement" |
| DSBP-P-000535 Define Resource Allocation / Budgets | boundary: spend analysis | DSBP-P-000536 scopeNote: "spend analysis (DSBP-P-000546)" |
| DSBP-P-000535 Define Resource Allocation / Budgets | label kept | DSBP-P-000536 altLabel: "Define Resource Allocation / Budgets" |
| DSBP-P-000535 Define Resource Allocation / Budgets | alternative label kept | DSBP-P-000536 altLabel: "Define Resource Allocation and Budgets" |
| DSBP-P-000575 Set Up Prospect | activity: application capture and completeness validation | DSBP-P-000584 scopeNote: "capturing applications and validating completeness" |
| DSBP-P-000575 Set Up Prospect | controls initiated: Credit, KYC, Compliance, Master Data, contract, program eligibility | DSBP-P-000584 scopeNote: "initiating the Credit, KYC, Compliance, Master Data, contract, and program-eligibility controls" |
| DSBP-P-000575 Set Up Prospect | governed record creation requested, not written | DSBP-P-000584 scopeNote: "requesting governed customer, member, and card-account records through their owning master-data controls" |
| DSBP-P-000575 Set Up Prospect | output: activation readiness | DSBP-P-000584 scopeNote: "confirming activation readiness" |
| DSBP-P-000575 Set Up Prospect | onboarding coordination model | DSBP-P-000584 scopeNote: "credit through Establish Credit Limit & Risk Code, identity through Perform KYC Due Diligence, customer records through Maintain Customer and Commercial Account Master Data" |
| DSBP-P-000575 Set Up Prospect | rule: never grants credit, bypasses KYC, or writes master data | DSBP-P-000584 scopeNote: "set-up never grants credit, bypasses KYC, or writes directly into governed master data" |
| DSBP-P-000575 Set Up Prospect | personal-data governance | DSBP-P-000584 scopeNote: "Personal data handled here is governed under the enterprise personal-data governance framework" |
| DSBP-P-000575 Set Up Prospect | boundary: marketing acquisition campaigns | DSBP-P-000584 scopeNote: "marketing acquisition campaigns" |
| DSBP-P-000575 Set Up Prospect | definition: open the account from the application | DSBP-P-000584 definition: "open the account from the customer's application" |
| DSBP-P-000575 Set Up Prospect | actor: prospective program members and cardholders | DSBP-P-000584 scopeNote: "onboarding prospective program members and cardholders" |
| DSBP-P-000575 Set Up Prospect | input: applications | DSBP-P-000584 keyInputFlow: "Applications" |
| DSBP-P-000575 Set Up Prospect | input: credit and KYC outcomes | DSBP-P-000584 keyInputFlow: "credit and KYC outcomes" |
| DSBP-P-000575 Set Up Prospect | label kept | DSBP-P-000584 altLabel: "Set Up Prospect" |
| DSBP-P-000575 Set Up Prospect | alternative label kept | DSBP-P-000584 altLabel: "Setup Prospect" |
| DSBP-P-000578 Manage Additional Card Services | on-road services: breakdown assistance, tolls, parking | DSBP-P-000584 scopeNote: "on-road services (breakdown assistance, tolls, parking)" |
| DSBP-P-000578 Manage Additional Card Services | partner services | DSBP-P-000584 scopeNote: "partner services" |
| DSBP-P-000578 Manage Additional Card Services | service enrollment administration | DSBP-P-000584 scopeNote: "administering enrollments in supplementary services offered through the card" |
| DSBP-P-000578 Manage Additional Card Services | partner delivery under executed agreements | DSBP-P-000584 scopeNote: "coordinating service-partner delivery under executed agreements" |
| DSBP-P-000578 Manage Additional Card Services | service transactions bill through billing coordination | DSBP-P-000584 scopeNote: "which bill through the same program billing-coordination boundary as card transactions" |
| DSBP-P-000578 Manage Additional Card Services | rule: no obligations beyond executed agreements | DSBP-P-000584 scopeNote: "create no obligations beyond executed agreements" |
| DSBP-P-000578 Manage Additional Card Services | new service types approved by program governance | DSBP-P-000584 scopeNote: "new service types are approved through program governance before offering" |
| DSBP-P-000578 Manage Additional Card Services | boundary: partner's own service delivery | DSBP-P-000584 scopeNote: "the partner's own service delivery" |
| DSBP-P-000578 Manage Additional Card Services | service-level issue resolution | DSBP-P-000584 scopeNote: "service-level issue resolution at program level" |
| DSBP-P-000578 Manage Additional Card Services | service scope follows program terms | DSBP-P-000584 scopeNote: "Service scope offered to customers follows approved program terms" |
| DSBP-P-000578 Manage Additional Card Services | boundary: invoicing execution | DSBP-P-000584 scopeNote: "invoicing execution (DSBP-P-000633)" |
| DSBP-P-000578 Manage Additional Card Services | operating mode: continuous | DSBP-P-000584 scopeNote: "additional card services run continuously while a customer is enrolled" |
| DSBP-P-000578 Manage Additional Card Services | definition: additional services through the card | DSBP-P-000584 definition: "add the additional services offered through the card" |
| DSBP-P-000578 Manage Additional Card Services | input: executed partner agreements | DSBP-P-000584 keyInputFlow: "executed partner agreements" |
| DSBP-P-000578 Manage Additional Card Services | input: service transaction data | DSBP-P-000584 keyInputFlow: "service transaction data" |
| DSBP-P-000578 Manage Additional Card Services | label kept | DSBP-P-000584 altLabel: "Manage Additional Card Services" |
| DSBP-P-000578 Manage Additional Card Services | prior label kept | DSBP-P-000584 priorPreferredLabel: "Manage Additional Card Services (On Road Services)" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | validation against expected patterns and program terms | DSBP-P-000580 scopeNote: "validating captured transactions for completeness and accuracy against expected patterns and program terms" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | billing-cycle confirmation | DSBP-P-000580 scopeNote: "confirming transaction sets for billing cycles" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | customer and internal transaction reports | DSBP-P-000580 scopeNote: "producing transaction reports for customers and internal stakeholders" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | feeds billing and reimbursement | DSBP-P-000580 scopeNote: "confirmed transaction sets feed billing and reimbursement (DSBP-P-000582)" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | measurement qualifier: evidence-layer, KPI Store routing | DSBP-P-000580 scopeNote: "metrics produced here are evidence-layer transaction measures; any nomination toward enterprise KPIs routes through the KPI Store" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | boundary: pricing analysis | DSBP-P-000580 scopeNote: "pricing analysis" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | definition: report transactions to customers | DSBP-P-000580 definition: "give customers their transaction data and reports" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | anomaly identification and routing | DSBP-P-000580 scopeNote: "anomaly identification and routing" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | boundary: invoicing execution | DSBP-P-000580 scopeNote: "invoicing execution (DSBP-P-000633)" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | operating mode: periodic | DSBP-P-000580 scopeNote: "Transaction confirmation runs periodically, per billing cycle" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | input: expected-pattern baselines | DSBP-P-000580 keyInputFlow: "expected-pattern baselines" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | input: captured transaction data | DSBP-P-000580 keyInputFlow: "Captured transaction data" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | label kept | DSBP-P-000580 altLabel: "Analyze, Report, and Confirm Card Transactions" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | alternative label kept | DSBP-P-000580 altLabel: "Perform Transaction Analysis Reporting & Confirmation" |
| DSBP-P-000577 Manage Fraudulent Transactions | activity: fraud alert monitoring | DSBP-P-000580 scopeNote: "monitoring transaction alerts" |
| DSBP-P-000577 Manage Fraudulent Transactions | program-level investigation | DSBP-P-000580 scopeNote: "investigating suspected misuse within program authority" |
| DSBP-P-000577 Manage Fraudulent Transactions | immediate response: block cards and accounts | DSBP-P-000580 scopeNote: "blocking cards and accounts" |
| DSBP-P-000577 Manage Fraudulent Transactions | dispute and chargeback initiation | DSBP-P-000580 scopeNote: "initiates and coordinates card-program disputes, fraud claims, and chargeback requests through the applicable acquirer, issuer, processor, O2C, or legal processes" |
| DSBP-P-000577 Manage Fraudulent Transactions | escalation boundary: Security and Legal | DSBP-P-000580 scopeNote: "enterprise fraud investigation, forensics, and law-enforcement engagement are owned by Security and Legal" |
| DSBP-P-000577 Manage Fraudulent Transactions | no legal determinations | DSBP-P-000580 scopeNote: "it makes no legal determinations" |
| DSBP-P-000577 Manage Fraudulent Transactions | no scheme adjudication or recovery execution | DSBP-P-000580 scopeNote: "it does not determine scheme adjudication or execute financial recovery" |
| DSBP-P-000577 Manage Fraudulent Transactions | boundary: write-offs | DSBP-P-000580 scopeNote: "write-offs (Finance)" |
| DSBP-P-000577 Manage Fraudulent Transactions | definition: lost or stolen cards, unauthorized use, fraud, disputes | DSBP-P-000580 definition: "detect and respond to lost or stolen cards, unauthorized use, and suspected fraud, including disputes" |
| DSBP-P-000577 Manage Fraudulent Transactions | input: Security fraud framework | DSBP-P-000580 keyInputFlow: "Security fraud framework" |
| DSBP-P-000577 Manage Fraudulent Transactions | input: customer verification data | DSBP-P-000580 keyInputFlow: "customer verification data" |
| DSBP-P-000577 Manage Fraudulent Transactions | output: contained fraud incidents | DSBP-P-000580 primaryOutputFlow: "contained fraud incidents with initiated dispute/chargeback workflows and escalation records" |
| DSBP-P-000577 Manage Fraudulent Transactions | label kept | DSBP-P-000580 altLabel: "Manage Fraudulent Transactions" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | delinquency-signal monitoring | DSBP-P-000585 scopeNote: "monitoring delinquency signals on card accounts" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | informed by Monitor Credit Against Limit | DSBP-P-000585 scopeNote: "credit exposure signals of Monitor Credit Against Limit (DSBP-P-000621)" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | servicing responses: card blocking, transaction holds, limit suspension | DSBP-P-000585 scopeNote: "card blocking, transaction holds, and limit suspension" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | referral to collections | DSBP-P-000585 scopeNote: "referring delinquent accounts to collections with complete account data" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | evidence for Determine Bad Debt Allowance | DSBP-P-000585 scopeNote: "Determine Bad Debt Allowance (DSBP-P-000649) consumes" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | reinstatement after resolution | DSBP-P-000585 scopeNote: "reinstating service after resolution" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | boundary: allowance, impairment, write-offs with Finance | DSBP-P-000585 scopeNote: "bad-debt allowance, impairment, write-off decisions, and their financial treatment remain with Finance" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | boundary: collections with Manage Receivables Resolution | DSBP-P-000585 scopeNote: "collection strategy, disputed debt, and recovery operations remain with Manage Receivables Resolution (DSBP-P-000646)" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | rule: never decides write-offs | DSBP-P-000585 scopeNote: "it never decides write-offs, sets allowances, or conducts collections" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | definition: past-due accounts suspended and referred | DSBP-P-000585 definition: "act on past-due accounts by suspending cards or accounts and referring them to collections" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | operating mode: periodic | DSBP-P-000585 scopeNote: "delinquency monitoring runs periodically" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | input: delinquency and payment data | DSBP-P-000585 keyInputFlow: "Delinquency and payment data" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | label kept | DSBP-P-000585 altLabel: "Manage Card Delinquency and Collections Referral" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | alternative label kept | DSBP-P-000585 altLabel: "Manage Bad Debt" |
| DSBP-P-000583 Manage Reimbursement | reimbursement to accepting sites and partners | DSBP-P-000582 scopeNote: "to accepting sites and partners for card transactions" |
| DSBP-P-000583 Manage Reimbursement | program credits to customers | DSBP-P-000582 scopeNote: "to customers for program credits and rebates" |
| DSBP-P-000583 Manage Reimbursement | claims validated against program terms | DSBP-P-000582 scopeNote: "validating claims against program terms and executed agreements" |
| DSBP-P-000583 Manage Reimbursement | reimbursement calculation | DSBP-P-000582 scopeNote: "reimbursement calculation" |
| DSBP-P-000583 Manage Reimbursement | authorized requests or settlement instructions | DSBP-P-000582 scopeNote: "preparing, validating, and submitting authorized reimbursement requests or settlement instructions" |
| DSBP-P-000583 Manage Reimbursement | status tracking and reconciliation | DSBP-P-000582 scopeNote: "tracking status and reconciling program records" |
| DSBP-P-000583 Manage Reimbursement | payment-authority rule | DSBP-P-000582 scopeNote: "it never moves funds, which remains with Finance/Treasury execution" |
| DSBP-P-000583 Manage Reimbursement | customer credits in invoice form | DSBP-P-000582 scopeNote: "Customer credits that take invoice form execute through Manage Customer Invoicing and Billing controls" |
| DSBP-P-000583 Manage Reimbursement | claim disputes and escalation | DSBP-P-000582 scopeNote: "Claim disputes are resolved at program level against program terms; unresolved disputes escalate per the applicable agreements" |
| DSBP-P-000583 Manage Reimbursement | definition: rebates and credits | DSBP-P-000582 definition: "administer the rebates and credits owed to customers under the program's terms" |
| DSBP-P-000583 Manage Reimbursement | operating mode: event-driven | DSBP-P-000582 scopeNote: "reimbursement runs as claims arrive (event-driven)" |
| DSBP-P-000583 Manage Reimbursement | input: claims | DSBP-P-000582 keyInputFlow: "Claims" |
| DSBP-P-000583 Manage Reimbursement | input: delegations of authority | DSBP-P-000582 keyInputFlow: "delegations of authority" |
| DSBP-P-000583 Manage Reimbursement | label kept | DSBP-P-000582 altLabel: "Manage Reimbursement" |
| DSBP-P-000466 Define Pricing Measurement Framework | in scope: Define pricing measures, baselines, targets, responsibilities, data sources, and review cadence | DSBP-P-000460 scopeNote: "Define offer, pricing, channel, network, communications, and operating-model measures, baselines, targets, responsibilities, data sources, and review cadence" |
| DSBP-P-000466 Define Pricing Measurement Framework | out of scope: performance measurement (CM-1-3-3-2-3) | DSBP-P-000460 scopeNote: "Analyze Pricing Performance, DSBP-P-000464" |
| DSBP-P-000472 Define Channel Measurement Framework | in scope: Define channel measures, baselines, targets, responsibilities, data sources, and review cadence | DSBP-P-000460 scopeNote: "Define offer, pricing, channel, network, communications, and operating-model measures, baselines, targets, responsibilities, data sources, and review cadence" |
| DSBP-P-000472 Define Channel Measurement Framework | measure: throughput (definition) | DSBP-P-000460 scopeNote: "Channel measures span coverage, throughput" |
| DSBP-P-000477 Define Network Measurement Framework | in scope: Define network measures, baselines, targets, responsibilities, data sources, and review cadence | DSBP-P-000460 scopeNote: "Define offer, pricing, channel, network, communications, and operating-model measures, baselines, targets, responsibilities, data sources, and review cadence" |
| DSBP-P-000477 Define Network Measurement Framework | measure: throughput (definition) | DSBP-P-000460 scopeNote: "Network measures span coverage against targets, throughput" |
| DSBP-P-000485 Define Marketing Communications Measurement Framework | in scope: Define communications measures, baselines, targets, responsibilities, data sources, and review cadence | DSBP-P-000460 scopeNote: "Define offer, pricing, channel, network, communications, and operating-model measures, baselines, targets, responsibilities, data sources, and review cadence" |
| DSBP-P-000491 Define Operating Model Measurement Framework | in scope: Define operating-model measures, baselines, targets, responsibilities, data sources, and review cadence | DSBP-P-000460 scopeNote: "Define offer, pricing, channel, network, communications, and operating-model measures, baselines, targets, responsibilities, data sources, and review cadence" |
| DSBP-P-000562 Measure & report | in scope: Execute approved sales-performance measures under the frameworks | DSBP-P-000545 scopeNote: "execute approved sales-performance measures" |
| DSBP-P-000562 Measure & report | in scope: produce evidence-layer pursuit, conversion, account, and serving views with variance findings | DSBP-P-000545 scopeNote: "producing evidence-layer pursuit, conversion, account, and serving views and variance findings" |
| DSBP-P-000562 Measure & report | in scope: route candidate KPI proposals through the KPI Store | DSBP-P-000545 scopeNote: "routing candidate KPI proposals through the KPI Store" |
| DSBP-P-000562 Measure & report | out of scope: KPI publication (KPI Store) | DSBP-P-000545 scopeNote: "rather than publishing enterprise KPIs" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | in scope: Consolidate campaign advertising and media needs into one integrated plan | DSBP-P-000529 scopeNote: "consolidating campaign-level advertising and media needs into one integrated advertising plan" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | in scope: maintain the integrated calendar and budget envelope under delegated authority | DSBP-P-000529 scopeNote: "maintaining the integrated advertising calendar and budget envelope under the applicable delegation of authority" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | in scope: prioritize and resolve cross-campaign conflicts within the approved envelope | DSBP-P-000529 scopeNote: "resolving conflicts across campaigns, brands, and channels within the approved envelope" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | in scope: issue the plan through procurement and execution controls | DSBP-P-000529 scopeNote: "through the procurement and execution controls" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | out of scope: Media/advertising strategy (CM-1-3-3-5-1/-3) | DSBP-P-000529 scopeNote: "It implements the approved media strategy (Define Media Strategy, DSBP-P-000479) and advertising strategy" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | out of scope: buying/placement execution (Procurement, CM-1-3-6-5) | DSBP-P-000529 scopeNote: "media buying commitment (Procurement, authorized process)" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | out of scope: claim approval (Legal, Compliance) | DSBP-P-000529 scopeNote: "claim/disclosure approval (Legal, Compliance)" |
| DSBP-P-000528 Integrated Marketing Planning (Advertising) | out of scope: budget approval/new funding (Finance, management) | DSBP-P-000529 scopeNote: "budget approval and new funding (Finance, management authorities)" |
| DSBP-P-000542 Create Promotional Event Calendar | in scope: synchronize iteratively with communications, advertising, supply, and forecast inputs | DSBP-P-000544 scopeNote: "synchronize with communications, advertising, supply, and forecast inputs" |
| DSBP-P-000542 Create Promotional Event Calendar | in scope: maintain the calendar | DSBP-P-000544 scopeNote: "maintaining the calendar as events change" |
| DSBP-P-000542 Create Promotional Event Calendar | out of scope: Event execution (CM-1-3-6-5) | DSBP-P-000544 scopeNote: "event execution (DSBP-P-000570)" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | in scope: Schedule POP promotional activity by site cluster and period | DSBP-P-000544 scopeNote: "schedule readiness-confirmed promotional events and POP activity by site cluster and period" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | in scope: coordinate material and display readiness | DSBP-P-000544 scopeNote: "coordinates material and display readiness" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | in scope: maintain the calendar within the POS boundaries | DSBP-P-000544 scopeNote: "The POS exclusions apply" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | out of scope: POS execution/merchandising (CM-1-3-6-5/-7) | DSBP-P-000544 scopeNote: "POS execution and merchandising (DSBP-P-000570)" |
| DSBP-P-000543 Create Point Of Purchase (Pop) Promotional Calendar | boundary: brand standards (CM-1-3-6-7) | DSBP-P-000544 scopeNote: "brand standards ownership (DSBP-P-000590)" |
| DSBP-P-000533 Develop / Update Marketing Mix Model | in scope: state assumptions and confidence | DSBP-P-000536 scopeNote: "states its assumptions and confidence" |
| DSBP-P-000535 Define Resource Allocation / Budgets | in scope: maintain allocations as plans change | DSBP-P-000536 scopeNote: "maintains allocations as plans change" |
| DSBP-P-000535 Define Resource Allocation / Budgets | operating mode: periodic | DSBP-P-000536 scopeNote: "Allocation runs periodically, within the planning cycle" |
| DSBP-P-000575 Set Up Prospect | in scope: Application capture and completeness validation | DSBP-P-000584 scopeNote: "capturing applications and validating completeness" |
| DSBP-P-000575 Set Up Prospect | in scope: initiation of Credit, KYC, Compliance, Master Data, contract, and program-eligibility controls | DSBP-P-000584 scopeNote: "initiating the Credit, KYC, Compliance, Master Data, contract, and program-eligibility controls" |
| DSBP-P-000575 Set Up Prospect | in scope: requests for governed record creation | DSBP-P-000584 scopeNote: "requesting governed customer, member, and card-account records" |
| DSBP-P-000575 Set Up Prospect | out of scope: Credit decisions and limit setting (CM-1-3-7-4) | DSBP-P-000584 scopeNote: "Credit and limit decisions" |
| DSBP-P-000575 Set Up Prospect | out of scope: master-data record ownership and writes outside governed submission (CM-1-3-7-1) | DSBP-P-000584 scopeNote: "master-data writes outside governed submission" |
| DSBP-P-000578 Manage Additional Card Services | in scope: Service enrollment administration | DSBP-P-000584 scopeNote: "administering enrollments in supplementary services" |
| DSBP-P-000578 Manage Additional Card Services | in scope: service transaction capture and routing to billing coordination | DSBP-P-000584 scopeNote: "capturing service transactions, which bill through the same program billing-coordination boundary" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | in scope: Transaction validation and completeness confirmation | DSBP-P-000580 scopeNote: "validating captured transactions for completeness and accuracy" |
| DSBP-P-000587 Analyze, Report, and Confirm Card Transactions | in scope: billing-cycle transaction confirmation | DSBP-P-000580 scopeNote: "confirming transaction sets for billing cycles" |
| DSBP-P-000577 Manage Fraudulent Transactions | in scope: dispute, fraud-claim, and chargeback initiation and coordination through the applicable acquirer, issuer, processor, O2C, or legal processes | DSBP-P-000580 scopeNote: "dispute, fraud-claim, and chargeback initiation and coordination" |
| DSBP-P-000586 Manage Card Delinquency and Collections Referral | out of scope: credit limit decisions (CM-1-3-7-4) | DSBP-P-000585 scopeNote: "Customer credit limits and risk codes" |
| DSBP-P-000583 Manage Reimbursement | out of scope: invoice and credit-memo issuance outside CM-1-3-8-1 controls | DSBP-P-000582 scopeNote: "Invoice creation, distribution, correction, reversal, credit memos" |

## Result

All of checks V2 to V7 pass on the built core, V5 stays at 3, and `check_taxonomy.py` fails only where B28's `taxonomy-known.csv` says.

## Tests

`test_b44_wholesale_marketing_tidy.py`, written before the release files were rebuilt (commit 0b5cc4e), checks the merges and their map rows, the fidelity table and its two refusals, the relabels, the move, the new process and its ID range, the refusal of a text change whose old text is not found exactly once, the cross-references by preferred and alternative label, the completeness of the fidelity table, that no survivor takes its own merged parts as inputs, checks V2 to V8, the taxonomy gate, the figures here, in the decision row and in BUILD-STATUS, and the release files byte for byte.
