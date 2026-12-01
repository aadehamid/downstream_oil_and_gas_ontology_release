# Batch B24: research plan for restoring the held relationship facts

Status: plan only. This batch restores no fact yet. No held fact has public
evidence that has been opened, quoted and checked term by term, so the
batch commits this plan and the vocabulary analysis in `VOCABULARY.md`, and
no decision row is added.

## What is held, and why

Batch B22 (DSBP-DEC-0093) excluded all 639 of 1.2's process-to-process
facts. 431 of them are held in
`batches/B22-fact-dispositions/dispositions.csv` (disposition `held`). 430
carry the same reason: no public evidence was recorded for the pair, only
1.2's workbook rows. The other one is a process governed by its own part,
which no rule decides.

A held fact comes back only on public evidence, under the rules of
DSBP-DEC-0093:

- **What counts:** a tier-1 standard, or a regulator's rule that is tied to
  the work an operator does, or the public disclosures of three or more
  independent companies. Each term is checked: the subject's work, the
  object's work, and the predicate's meaning (see the predicate table
  below). Evidence classes V, T, I and A only.
- **What does not count:** vendor restatements of one specification (they
  count as one source); two processes sharing a parent; one company's order
  of steps; 1.2's workbook rows alone.

A source supports a fact only when its text names both kinds of work and
the kind of link between them. A source that names both kinds of work but
not the link is a lead, not evidence.

## The predicates, and what a source must show for each

| Predicate | Held | What the source must say |
|---|---:|---|
| dependsOnOutputOf | 190 | The subject's work uses something the object's work produces |
| informedBy | 98 | The subject's work takes information from the object's work |
| enabledBy | 93 | A capability the object maintains or governs lets the subject's work happen |
| governedBy | 29 | A policy or authority the object owns governs the subject's work |
| constrainedBy | 11 | The object sets a binding limit on the subject's work |
| assuredBy | 5 | The object oversees or assures the subject's work |
| requires | 5 | The subject's work cannot start or go on without the object's |
| precedes | 0 | None held |
| triggeredBy | 0 | None held |

Counts come from `dispositions.csv`, filtered on `disposition = held`.

## The held facts by process area

Each process is placed under its ancestor two levels below the root of the
core's process scheme (the third-level area), using `skos:broader` in
`ontology/core/core.ttl`.

| Subject area | Object area | Held |
|---|---|---:|
| Marketing | Marketing | 194 |
| Supply & Trading | Supply & Trading | 106 |
| Planning, Scheduling & Optimization | same | 41 |
| Operational Accounting | Operational Accounting | 24 |
| Operational Accounting | Marketing | 15 |
| Supply & Trading | Planning, Scheduling & Optimization | 13 |
| Planning, Scheduling & Optimization | Supply & Trading | 7 |
| Refinery Production Planning and Scheduling | same | 7 |
| Terminal Services | Terminal Services | 6 |
| Marketing | Planning, Scheduling & Optimization | 3 |
| Terminal Services | Marketing | 3 |
| Marketing | Operational Accounting | 3 |
| 8 other pairs | | 9 |
| **Total** | | **431** |

Largest groups by predicate and area:

| Predicate | Area pair | Held |
|---|---|---:|
| dependsOnOutputOf | Marketing, within | 88 |
| informedBy | Marketing, within | 54 |
| dependsOnOutputOf | Supply & Trading, within | 35 |
| enabledBy | Marketing, within | 34 |
| enabledBy | Supply & Trading, within | 32 |
| informedBy | Supply & Trading, within | 20 |
| dependsOnOutputOf | Operational Accounting, within | 19 |
| dependsOnOutputOf | Planning, Scheduling & Optimization, within | 14 |
| governedBy | Marketing, within | 13 |
| governedBy | Supply & Trading, within | 12 |
| enabledBy | Planning, Scheduling & Optimization, within | 10 |
| dependsOnOutputOf | Operational Accounting to Marketing | 9 |
| constrainedBy | Planning, Scheduling & Optimization, within | 8 |
| dependsOnOutputOf | Supply & Trading to Planning, Scheduling & Optimization | 8 |

## What the competency questions need

CQ 39 asks what is affected upstream or downstream when a meaning changes.
Its graph part follows `dependsOnOutputOf`, `triggeredBy` and `informedBy`
from the changed process to the processes that rely on it. With every fact
excluded, the graph part returns nothing, so CQ 39 is answered from its
meaning part only. `triggeredBy` has no held fact, so CQ 39's graph part can
come back only through the 288 held `dependsOnOutputOf` and `informedBy`
facts. Those two predicates rank first below.

The other predicates serve questions about control and oversight (which
policy governs a piece of work, what limits it, who assures it). They rank
after the CQ 39 predicates, except where a regulator states the control
link directly, which makes the evidence easier to find.

## Ranked research groups

Groups are ranked by two things: how likely it is that a public source
states the link, and whether the facts serve CQ 39. A group's sources are
listed in the order to try them, sources already in
`registers/sources.csv` first.

### 1. Supply & Trading: confirmation, credit and market risk (about 30 facts)

Facts such as Trade Capture governed by Market Risk Management and by
Credit Risk Management, Trading Strategy Management constrained by Manage
Risk Limits, Confirmations Management depending on Contract Management,
Create New Counterparty requiring Perform Counterparty Credit Reviews, and
Manage Risk Reporting depending on the risk analyses.

- In the register: `ecfr-17-23-500`, `ecfr-17-23-501` (swap confirmation),
  `ecfr-17-23-600` (risk management program: risk limits, a risk unit
  separate from the trading unit, reporting to senior management),
  `naesb-base-contract-2006` (confirmation procedure under a base
  contract), `src-cftc-gloss-001`.
- To find: ISDA's published confirmation and credit support terms; the
  risk management and credit passages of three or more refiners' 10-Ks
  (Item 7A and the derivatives notes), which describe risk limits and
  credit review.
- Caution: 17 CFR 23.600 binds swap dealers and major swap participants,
  which most refiners are not. It can support a fact only where the fact is
  stated as the work of an entity the rule covers, or where three refiners
  describe the same control. That makes the refiners' 10-Ks the likelier
  evidence, with the rule as support.
- CQ 39: medium. About half are `dependsOnOutputOf` or `informedBy`.

### 2. Terminal Services: authorization, nomination and lifting (about 8 facts)

Facts such as Process Customer Lifting Forecasts and Nominations depending
on Set Up and Maintain Terminal Customer Authorization and on Capture
Terminal Sales Deal, Manage Terminal Lifting Allocation depending on the
nominations and constrained by the allocation, and Manage Terminal Lifting
Allocation governed by Allocate Finished Products.

- In the register: `colonial-rules`, `sunoco-tariff`, `vpl-lucas-rules`
  (pipeline rules on nominations and allocation).
- To find: PIDX's published terminal and transport standards (the
  standards list and the bill of lading and terminal authorization
  transactions); three or more terminal operators' published terminal
  rules or tariffs, which commonly require a shipper or lifter to be
  authorized before it nominates or lifts.
- CQ 39: high. Most are `dependsOnOutputOf`.

### 3. Planning, Scheduling & Optimization and Refinery Production Planning and Scheduling (about 60 facts)

Facts such as Product Scheduling depending on Monitor and Control Inventory
Positions, Plan & Execute Nominations enabled by Manage Carrier Contracts,
Production Scheduling informed by Energy & Utility Management, and the
eight `constrainedBy` facts inside the area.

- In the register: the three carriers' tariffs (nominations need a
  shipper's contract or tariff standing), `src-osha-psm-001` (for
  operating limits that constrain production schedules).
- To find: ISA-95 (IEC 62264) Part 3's production scheduling, dispatching
  and inventory activity model, which names flows between detailed
  scheduling, dispatching, tracking and inventory work. Batch B8's part 2
  (DSBP-DEC-0070) found that Part 3 falls short of naming 1.2's planning
  stages, so each fact must be checked against the model's own activity
  names, not 1.2's.
- CQ 39: high. Most are `dependsOnOutputOf` or `informedBy`.

### 4. Operational Accounting and its links to Marketing (about 42 facts)

Facts such as Create Credit Memo depending on Manage Receivables Disputes,
Manage Cash Application depending on Create Credit Memo, Reconcile And
Report Indirect Tax depending on Determine Invoice Taxability, and Manage
Trading Sub-Ledger depending on Manage Taxes.

- In the register: `ecfr-17-240-13a-15` (controls and procedures),
  `sec-regsk-303`, the four or five refiners' revenue and receivables
  notes already read for B7's parts 14 and 15.
- To find: the IRS's instructions for Form 720 and the states' published
  fuel tax reporting rules (taxability before the return); API MPMS
  Chapter 12 (calculating petroleum quantities), whose quantities feed
  accounting, and API MPMS Chapter 21 for measurement records.
- CQ 39: high for the `dependsOnOutputOf` facts.

### 5. Marketing (194 facts, the largest group)

Customer programs, cards, credit, orders, pricing frameworks and service
measurement. Most are links between steps one marketing organization
designs for itself (for example the six measurement frameworks that each
depend on Marketing Insight and Metrics Stewardship). Few regulators speak
to them.

- In the register: the Petroleum Marketing Practices Act sources and the
  refiners' annual reports read for B7's parts 8 and 11; the fleet card
  pages read for part 11.
- To find: the card networks' published operating rules for the card and
  fraud facts (authorization, settlement, chargeback); three or more
  marketers' 10-Ks for credit review before supply.
- Expectation: most of these facts will stay held. They describe one
  company's design of its marketing work, which the evidence rules do not
  accept. The plan is to test a sample of 20 first, and to propose
  dropping the group if fewer than 5 find evidence.
- CQ 39: high by count, low by likelihood.

### 6. The cross-area links between Supply & Trading and Planning, Scheduling & Optimization (20 facts)

Ranked last only because they depend on groups 1 and 3: a fact between two
areas is checked once both areas' sources are read.

## Method for each fact

1. Open the source at its address, record the version and the access date,
   and quote the passage that names the subject's work, the object's work
   and the link.
2. Check each term against the core: the source's wording must describe
   the work in the subject's and object's definitions, and the link must
   match the predicate's meaning in the table above. If the link is weaker
   (for example the source shows only that the two kinds of work share
   information, where the fact says `requires`), the fact is not restored
   under its predicate. Proposing a weaker predicate is the owner's call.
3. Record the outcome per fact: restored with its source keys, kept held
   with the source read and why it falls short, or proposed for dropping.
4. Restore a group as its own batch only when every fact in it has been
   checked: tests first, a candidate built on the previous batch, a map of
   the restored facts, neutral fact IDs under `https://w3id.org/ds-bp/`,
   a decision row, BUILD-STATUS, and the source register rebuilt.

## Sources to add to the register

Each needs its address, version, issue date and access date when read:
ISA-95 Part 3 (IEC 62264-3); PIDX's standards list and the transactions
named in group 2; API MPMS Chapters 12 and 21; ISDA's confirmation terms;
three or more terminal operators' terminal rules; the card networks'
operating rules; the IRS's Form 720 instructions.
