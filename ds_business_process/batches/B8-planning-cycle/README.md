# Batch B8: the planning cycle's company-specific steps move to the company layer

Status: applied, DSBP-DEC-0069 (decided). Moving the steps is the owner's decision, from the decision card of 2026-11-29 (option "Generalize stages, move steps out"). The classification, the neutral note, and the stage wording as a proposal that waits for sources, are decided, delegated under DSBP-DEC-0040, with the independent reviewer's agreement in round 2. The stages themselves still wait for sources: part 2 (DSBP-DEC-0070, decided, delegated under DSBP-DEC-0040, with the independent reviewer's agreement in round 1) sought them again and adds no row. `build_candidate.py --out --map-out --approved-out` applies the batch on top of batch B7 and wrote the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`, until batch B9's script took over those files on top of this one's result (DSBP-DEC-0077); batch B10's script wrote them next (DSBP-DEC-0081), and batch B11's writes them now (DSBP-DEC-0082). This batch's test took the byte comparison over from B7's (DSBP-DEC-0050) and handed it on to B9's.

## Why

Planning, Scheduling & Optimization held 205 processes. Most of the ones without a source were steps of one company's own planning cycle: running and reconciling its planning models, preparing and holding its meetings, entering data on its screens, and handing plans between its teams. No public source can back such a step, since it describes one company's tools and routine, not the industry's work. The owner chose to keep the planning cycle as a few generic stages, each with a public source, and to move those steps out. The owner also confirmed, in the project thread on 2026-11-29, that no company system name may stand anywhere in the release, the migration map included. The card counted about 160 such steps; classifying each against B7's core gives 153, every one without a source. The half of the choice that gives each stage a public source is not yet met: every stage waits (below).

The company layer is what one company adds for itself on top of the reference ontology. The release ships none of it.

## What the batch does

| File | What it holds |
|---|---|
| `steps.csv` | Every process under Planning, Scheduling & Optimization, once, by its neutral ID and 1.2 IRI, with its parent, its count of sources in B7's core, its class (`moves` or `stays`) and a neutral reason. A moved step is listed without its label, so that its wording stays only in 1.2. |
| `map-rows.csv` | One migration-map row for each moved step: its 1.2 IRI, no new IRI, status `excluded`, and the note "company-specific step, kept in 1.2", nothing else. |
| `stages.csv` | The generic stages proposed for the planning cycle, each on a process that stays, with proposed wording and why it waits. |
| `evidence.md` | What was read for the stages, with addresses, versions and the access date, and why none of it sources them yet. |

| Class | Reason | Count |
|---|---|---|
| moves | names a planning tool | 104 |
| moves | a meeting or its preparation | 19 |
| moves | a screen or data-entry step | 15 |
| moves | a step of one company's planning cycle | 15 |
| stays | generic process with a public source | 46 |
| stays | generic stage | 5 |
| stays | generic process (Reconcile Movement Losses and Gains, which waits for its sources in a later part) | 1 |

Every moved step cites no source. A moved step leaves the core with every statement that points to it, and with the record of the one Step 4 relationship fact that has a moved step at one end (Refinery Planning and Optimization informed by a regional target step); the Step 4 facts file under `business_architecture/` is not touched. No process that stays sits under a moved one.

The reason column was first set by rule from each step's 1.2 label, definition, planned inputs and planned outputs (a tool's name, or a model, case or LP run, before a meeting, before a screen or data entry), and then read through by hand. A step may fit more than one reason; it takes the first. Of the 104 steps that name a planning tool, 47 name one in their label or definition, 54 only in a planned input or output, and 3 name none and rest on a case, an LP run or a dashboard (DSBP-P-000073, 000167 and 000205); a tool named only in an input or output is weaker ground for calling the step itself tool-specific, but each of the 54 is still a step of one company's monthly cycle. Seven rows were corrected by hand: DSBP-P-000011, 000058 and 000073 to "names a planning tool", and DSBP-P-000031 to 000034 to "a screen or data-entry step". Where a moved step did generic work, a process that stays holds it: Evaluate Crude & Feedstock the crude evaluations, the Capture processes under Refinery Optimization the input gathering, Maintain Supply Planning Master Data the model upkeep, Perform Scenario Analysis the scenario runs, Capture Monthly Operating Plan the hand-over to scheduling, and the two backcasting stages the backcast cases and meetings. The exceptions are the refinery-target link and the transfer coverage below.

## The stages

Four stages, on five processes that stay:

| Stage | Process that stays | Status |
|---|---|---|
| Forecast demand | DSBP-P-000003 Demand Forecasting | waiting |
| Develop the plan | DSBP-P-000010 Regional Optimization, beside DSBP-P-000128 Refinery Planning and Optimization, which keeps its own sources | waiting |
| Schedule, and follow execution | DSBP-P-000087 Distribution Planning & Scheduling and Inventory Management; following execution against the schedule (planning does not itself execute) is done by its sourced narrower processes, so it has no node of its own | waiting |
| Review against plan | DSBP-P-000156 Regional Backcasting and DSBP-P-000208 Distribution Backcasting | waiting |

No stage is sourced by what this batch read, and for Demand Forecasting nothing was sought beyond the 10-K passages below. The 10-K passages read name one company's optimization of its operations, crude choice by price (which Crude/Feed Supply Chain Management holds), and planning as an office function; the EIA white paper on refinery planning models is a consultancy's; IEC 62264's public previews show its planning, scheduling and performance-analysis activities only as clause headings; the fetch tool reported that ISA's page forbids entering its content into AI tools (part 2 found no such notice on the page); and the IOF Production Planning ontology defines plans as information objects, not stages. Each stage keeps B7's label and definition until a later batch finds sources for its proposed wording. The labels proposed in `stages.csv` wait for the batch that reviews labels (note of 2026-12-01: batch B10, DSBP-DEC-0081, leaves them waiting with their proposed wording). Regional Optimization's proposed wording no longer takes in what each refinery runs and makes, which is Refinery Planning and Optimization's work. Which stage develops the distribution plan is open: the steps that developed the base and final distribution plan moved, Distribution Backcasting still reviews results against the approved distribution plan, and the definition of DSBP-P-000087 still opens with the distribution planning connections to Regional Optimization, which were moved steps. Either Regional Optimization develops it, or it sets the targets a distribution plan under DSBP-P-000087 meets; the batch that sources the stages settles it.

## Part 2 (DSBP-DEC-0070, decided): the stages' sources sought again

Part 2 adds no row. The 2025 annual reports of eight refiners were read in full by keyword from the filings saved from sec.gov, with the public previews of ANSI/ISA-95.00.03-2013 and IEC 62264-3 (`evidence.md`, part 2). They are all sources the core already has. What they support, term by term, falls short for each stage, and `stages.csv` says why:

| Stage | What the sources show | Why it still waits |
|---|---|---|
| Forecast demand | MPC ties demand analysis to its planning, in an impairment estimate | No source names forecasting demand as the plan's basis |
| Develop the plan | Six refiners name a plan or budget for a coming period; three use the word optimize of their operations or supply, each of a different object | Four of the six plans are the segment budget, a financial plan that Financial Planning and Performance Management (DSBP-P-000687) holds, so a plan of supplying and running the refineries rests on two companies; the wording fails the parent test for Allocate Finished Products and Plan Finished Goods Inventory; the monthly crude slate plan is the intake Refinery Planning and Optimization holds |
| Schedule, and follow execution | ISA-95 Part 3 (tier 1) names managing and tracking inventory and material movement in its preview's text; scheduling inventory is only a contents heading | Within one manufacturing facility, not a distribution network; no 10-K read describes scheduling product movements |
| Review against plan | Five refiners compare a past period's actual results with the plan or budget, three monthly | Every passage is the segment's financial results against budget, which DSBP-P-000687 holds; a stage definition on it would take that work over (DSBP-DEC-0065), and no source names comparing planned with actual volumes |
| (Distribution review) | IEC 62264-3's contents heading for inventory performance analysis | No text |

The segment-note passages are a lead for the source DSBP-DEC-0067 found missing for Finance (measuring financial performance against the plan). B7's part 7 (DSBP-DEC-0071) tested them against Finance's definition and its parent test, and Finance now cites them. The leads for the stages are the text of IEC 62264-1 clause 5.2.3 and IEC 62264-3 clause 6, which need a licensed copy, and the parts of Items 1, 7 and 7A that the keyword search could miss.

## Result

- The core holds 556 processes, down from 709. The processes that cite nothing fall from 180 to 27 (from 172 to 19 since B7's parts 7 to 11 and 13, DSBP-DEC-0071 to DSBP-DEC-0075 and DSBP-DEC-0078, sourced Finance, Commercial & Marketing, Manage Marine Fleet Availability, the turnaround review, Marketing & Sales Operations Management and three Supply & Trading groupings).
- Check V5 falls from 1,417 to 1,127 failures, and no company system name is left in the core. (B7's core gave 1,407 before this batch added rows for two system names the moved steps carried, the planning screen (in two forms) and the planning database, to `../../registers/company-terms.csv`; they add 10 failures to each earlier core and none to this one.) What remains is the company's name in 1.2's namespace and in a few literals, and the working-trace codes.
- Checks V2 to V4 and V6 to V8 pass on the core this batch builds, with the approved list it writes.
- `check_taxonomy.py` fails only where B7's `taxonomy-known.csv` says.

## What this does not do

- It sources no stage; see above.
- It drops the core's only link between Refinery Planning and Optimization (DSBP-P-000128) and Regional Optimization's subtree. The Step 4 fact REL-00028, Refinery Planning and Optimization is informed by the regional step that publishes refinery targets, leaves with that moved step, so DSBP-P-000128 has no relationship with DSBP-P-000010 or anything under it for now. That the regional plan sets each refinery's targets is generic work; the link is to be restated between the two staying processes when the relationships step (Step 4) runs. The Step 4 facts file under `business_architecture/` still holds REL-00028.
- It does not touch the text of scope notes and editorial notes on processes that stay. Two scope notes still name five moved steps by their 1.2 codes. Refinery Production Planning and Scheduling's (DSBP-P-000213) says transfers of intermediates between refineries run through existing steps, not a separate process, and lists four steps that moved: the regional targets that include refinery transfers, the transfer optimization case, and the two steps that receive actual transfer volumes and costs for backcasting. That is a coverage statement, not only a stale code: planning the transfers and reviewing them now rest on no step in the core, while the physical steps it lists stay. The batch that rewrites 1.2's notes must re-check that coverage, not only rewrite the codes. Refinery Planning and Optimization's (DSBP-P-000128) points to the refinery premise step, which moved, for the plan's input assumptions.
- It ships no company-layer content, and no example of one.

## The tests, written first

`test_b8_planning_cycle.py` was written before the release files were rebuilt, and failed on them until they were:
- `steps.csv` lists every process under Planning, Scheduling & Optimization once, with its 1.2 IRI, parent and count of sources as B7's core has them; a moved step cites nothing, and no process that stays sits under a moved one.
- Each moved step is gone from the core this batch builds, with every statement that points to it and the record of each Step 4 fact that has it at one end; nothing else differs from B7's core, and nothing is added. A process that stays differs only by its links to moved steps.
- Each moved step's map row is its 1.2 IRI, no new IRI, `excluded` and the neutral note; no other map row changes.
- No company system name is left in the core or in this batch's files, and V5 falls. The count that cites nothing falls from B7's (172 since B7's part 13) by the moved steps.
- The release checks pass, and the taxonomy gate holds.
- The lists are refused when a row has an unknown class or reason, a reason of the other class, a second row for one process, a non-neutral ID, other columns, or a map row with more than the IRIs and the note; and when the classification leaves out a process, lists one outside the planning cycle, gives another parent, count or 1.2 IRI, moves a sourced process, keeps a process under a moved one, or does not match the map rows. Four of these refusals (a sourced step moving, a process kept under a moved one, a map row with another note, a reason of the other class) were seen to fail with their check removed (DSBP-DEC-0011). The round 1 independent review broke 15 copies of the script, one check or step removed in each, every refusal among them, and the tests failed on every one, each time in the test that names that rule.
- Each proposed stage is a process that stays, keeps B7's definition and says why it waits; the decision row's status sentence records it as decided.
- No other tool name the moved steps carried (two commercial products and the generic class of scheduling tools, which the terms register leaves out) is left in the core, the map or this batch's text files. The planning screen, in both forms, and the planning database are rows of the terms register, so the register tests guard them, and the register's system names are not in this batch's scripts either.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone (both taken over from B7's test, and handed on to B9's test, DSBP-DEC-0077, and from it to B10's, DSBP-DEC-0081, and to B11's, DSBP-DEC-0082, and to B12's, DSBP-DEC-0083, and to B13's, DSBP-DEC-0084, and to B14's, DSBP-DEC-0085, and to B15's, DSBP-DEC-0086, and to B16's, DSBP-DEC-0087, and to B17's, DSBP-DEC-0088, and to B19's, DSBP-DEC-0090).
- Part 2: each of its eight 10-Ks is a source of the core whose work was read; every stage still has B7's definition and no source, and records part 2's reason; DSBP-DEC-0070 is recorded as decided, delegated under DSBP-DEC-0040. The last of these failed until its row was written; changed to expect the decision, it fails against the earlier row and passes against this one; the first two were written after `evidence.md` and `stages.csv`, and passed on their first run.
