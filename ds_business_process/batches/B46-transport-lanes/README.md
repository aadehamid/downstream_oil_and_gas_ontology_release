# Batch B46: the transport-mode module

This batch builds a new module, `ontology/transport-mode/`, beside the office-lane module. The office lanes say which office of a trading organization does a process. The transport modes say which method of transportation a process is specific to: pipeline, marine, rail, truck, or the transfer between them at a terminal.

Status: applied as a candidate, DSBP-DEC-0126. There is no release: the module's 1.0.0 waits for the owner's approval, like every module's.

## The owner's choice

An outside reviewer found that the lane module covers office lanes, not transport routes. On 2026-12-02 the coordinator put five calls to the owner. The first was: "Lanes: keep the office lanes, and also build a transport-mode module for pipeline, marine, rail and truck? Yes, add it." The owner answered "All as recommended" (17:44 UTC). The coordinator's brief for this batch also named the terminal transfer, which the module holds as a fifth value.

## What the module holds

| Term | Kind | What it is |
|---|---|---|
| `dsbp:TransportModes` | code list | the five values below |
| `dsbp:TransportMode` | class | the class of the five values |
| `dsbp:transportMode` | property | places a process of the core in a mode |
| `dsbp:transport-mode/pipeline` | value | Pipeline |
| `dsbp:transport-mode/marine` | value | Marine (tankers and barges) |
| `dsbp:transport-mode/rail` | value | Rail |
| `dsbp:transport-mode/truck` | value | Truck |
| `dsbp:transport-mode/terminal-transfer` | value | Terminal Transfer |

The four methods are the ones by which the U.S. Energy Information Administration (EIA) counts refinery receipts of crude oil: pipeline, tanker, barge, tank cars (rail) and trucks. The module keeps tanker and barge together as marine, and its scope note says the EIA counts them apart. The label "Marine" follows the core's own Marine Transportation Services. The core's own processes do the same: Perform Vessel & Barge Actualization and Settle Vessels & Barge.

The fuel excise tax rules of 26 CFR 48.4081-1 speak of bulk transfer (of taxable fuel, by pipeline or vessel) and of tank cars and trucks outside the bulk transfer/terminal system. Those are tax terms limited to gasoline, diesel fuel and kerosene, so the module gives them in scope notes with that limit, not in the definitions (review round 1, B1).

The terminal transfer is not a means of carriage. It is the place where crude oil or products change mode, go into storage or leave it. Two federal rules describe it. PHMSA's 49 CFR 195.1(b)(9)(ii) speaks of facilities at a terminal that "transfer hazardous liquid or carbon dioxide between non-pipeline modes of transportation or between a non-pipeline mode and a pipeline". The IRS's 26 CFR 48.4081-1 defines a terminal as "supplied by pipeline or vessel" with product "removed at a rack", and a rack as "a mechanism capable of delivering taxable fuel into a means of transport other than a pipeline or vessel". The party module's terminal site type names the facility; this value names the transfer done there.

The values are not declared disjoint, and a process may have more than one, though none does today.

## The evidence

Each definition cites tier 1 sources only, and the evidence rule asks for no more: 12 sources, 20 passages, all read on 2026-12-02.

| Source | Publisher | Supports |
|---|---|---|
| 49 CFR 195.1 | PHMSA (eCFR) | pipeline; tank truck and tank car as non-pipeline modes; terminal transfer |
| 49 CFR 195.2 | PHMSA (eCFR) | hazardous liquids include petroleum (crude oil among it) and petroleum products |
| 49 CFR 174.1 | PHMSA (eCFR) | rail: "in or on rail cars" |
| 49 CFR 176.1 | PHMSA (eCFR) | marine: "by vessel" |
| 49 CFR 177.800 | PHMSA (eCFR) | truck: "by private, common, or contract carriers by motor vehicle" |
| 33 CFR 154.100 | U.S. Coast Guard (eCFR) | terminal transfer to or from a vessel |
| 40 CFR 60.501 | EPA (eCFR) | the loading rack fills "delivery tank trucks" |
| 26 CFR 48.4081-1 | IRS (eCFR) | terminal and rack; in scope notes only, the tax rules' bulk transfer of taxable fuel by pipeline or vessel, and taxable fuel in tank cars and trucks outside the bulk transfer/terminal system |
| Refinery receipts of crude oil by method of transportation | EIA | the five methods: pipeline, tanker, barge, tank cars (rail), trucks |
| Its table definitions | EIA | pipeline; tanker and barge |
| Glossary, B | EIA | bulk terminal and bulk station; petroleum products received by tank car or truck |
| Glossary, T | EIA | tank farm: terminal operators store crude oil |

26 CFR 48.4081-1 is the record batch B32 already lists, and 49 CFR 195.2 the record batch B31 already lists. The module repeats each record word for word, so the source register holds one row for each address. The other 10 are listed in `sources.csv`. (Note of 2026-12-02: on the B40 chain with B31, 49 CFR 195.2 is B31's record, at B31's address, DSBP-DEC-0126.)

`evidence.csv` holds each passage word for word, with where it sits in its source. The EIA table's passage is its title and row headings, joined by "...". The eCFR sections were read in full through eCFR's own versioner API (the text of 2026-11-27), and each section's version is from eCFR's versions list. The EIA pages were read live, opened on the access date. Each row's `read_via` names how its own source was read: eCFR's versioner API for an eCFR section, the live page for an EIA page. (Note of 2026-12-03: until the pull request's review, every row named both ways in one string, DSBP-DEC-0126.)

`term-check.csv` checks each definition term by term. Each row names a term that stands word for word in the definition, an evidence row, and the words of that row's passage that back it. The test also checks that every content word of each definition sits inside some checked term. There are 40 rows covering the 5 values, the class and the code list. The property's definition states the module's rule ("only the node whose label names a mode has one"). That is a modelling rule, not an industry claim, so it is not term-checked. It cites the EIA table and 49 CFR 195.1 for the idea of a method of transportation.

## The placements

A process is placed in a mode when its label names that mode. This is the same rule the office lanes follow: only the node that names a lane has one, and its children do not inherit it. `placements.csv` lists every process of the working core whose label names a mode, as the test finds them (pipeline, marine, vessel, barge, tanker, rail, railcar, truck, terminal or rack, as whole words). There are 30 such processes. 28 are placed: pipeline 9, marine 5, rail 2, truck 2, terminal transfer 10. Two are excluded with a reason:

| Process | Why it is not placed |
|---|---|
| DSBP-P-000431 Capture Terminal Sales Deal | It records a sale of product whose delivery point is a terminal (rack and spot sales and their pricing): a sales record, not a terminal service, a transfer or a control on lifting. |
| DSBP-P-000556 Manage Sales Pipeline | Here "pipeline" means the list of sales opportunities, not a transport pipeline. |

The label rule leaves out some processes that are specific to one mode by their definitions, though their labels name none: Manage Fleet (Own/Third Party) (DSBP-P-000397, the road-delivery fleet) and the secondary distribution processes (DSBP-P-000123, 000125, 000126 and 000127, delivery from terminals by vehicle), which are truck work; Process Customer Lifting Forecasts and Nominations (DSBP-P-000429), at terminals; and Administer Scheduled Shipment Loading (DSBP-P-000106), at refineries and terminals. The code list's note says so, so that no mode on a process is not read as "not specific to a mode". Placing them by definition is a later choice. Terminal Operations Management (DSBP-P-000395) is placed in terminal transfer, though its definition also covers the distribution fleet at the terminals.

Processes that cover every mode at once, such as Plan & Execute Nominations, Manage Carrier Contracts and Crude/Feed Transportation Management, name no single mode in their labels and are not placed. Placing them in all four modes would add nothing.

Nothing in the core changes. The module adds no statement about a core process except its mode, and the test checks this.

## The office lanes against the CCRO paper

The coordinator's brief also asked for a check of the office lanes against their only source, the Committee of Chief Risk Officers' white paper "Governance and Controls" (2002). Batch B29 already records the outcome in the module's notes and its README. It still stands:

- The paper names three offices: front, middle and back. It has no operations office. The operations lane rests on the paper's logistics section, which describes a process, not an office.
- The paper puts scheduling and nominations (logistics) in the front office.
- The paper lists actualization among the back office's functions (Section I, 3.3, and Section II, 1.4.1). DSBP-P-000295, Record Actual Quantities on Trades, is defined as bringing "the actual quantity delivered, as measured, into each trade ... so that the trade is invoiced and settled on actuals". That is the back-office work the paper describes. It sits in the operations lane only because of the owner's choice in DSBP-DEC-0102.

This batch does not move it. The question went to the owner on a decision card on 2026-12-02, recommending the back office. Moving it changes batch B29's output, so it waits for the owner's answer and is then applied in B29's own build. (Note of 2026-12-03: the owner kept it in the operations lane, on 2026-12-02 at 23:54 UTC in the lanes thread, so nothing moves. Batch B52, DSBP-DEC-0132, adds a scope note to the operations lane saying the paper lists actualization among the back office's functions and that operations enters the actual quantities while settlement uses them; B29 is frozen, so the note is added by B52's own build step after B29's.)

The transport-mode module does not replace the operations lane. The four operations processes (DSBP-P-000295, 000359, 000377 and 000390) are offices' work on physical supply, and none of their labels names a mode.

## Checks

The module has no 1.2 predecessor, so the checks' module mode (`dsbp_checks.py --module`), which compares a module with its 1.2 release, has nothing to compare (skill gap SG-50). The batch test runs the checks that read the module alone:

- **T-1, check V5:** no company term and no IRI under the old namespace, in the module, its shapes or its manifest.
- **T-2:** exactly the five values, each with one label, notation and definition, in the list and named by it.
- **T-3, check V6:** every definition cites a complete public source, counting every definition as new, and every cited source is tier 1 and listed.
- **T-4:** the term check, as above.
- **T-5:** the placements are exactly `placements.csv`'s placed rows, each on a process of the working core whose label names its mode; every process whose label names a mode is listed.
- **T-6:** nothing about a core process but its mode, and no file of the core or the migration folder changes.
- **T-7, check V4:** the shapes conform on the module and the working core, and reject a value off the list and a value with no notation.
- **T-8, check V8:** HermiT finds the module consistent.
- **T-9:** the written files are a fresh build, byte for byte, and the manifest's hashes match.
- **T-10:** the decision row cites the owner's answer and states the figures.
- **T-11:** a scope note that names a tax term of 26 CFR 48.4081-1 also names its taxable-fuel limit, and no definition names one.

T-1 to T-5, T-7 and T-11 each have a test that shows the check failing on a broken copy; T-6, T-8, T-9 and T-10 do not, as in batch B29. The tests were committed before the build (DSBP-DEC-0011).

The module adds no competency question. The locked list has none about transport modes, so V9 has nothing to run, and the manifest lists no questions.

## What stays open

- **The module IRI.** `https://w3id.org/ds-bp/ontology/modules/transport-mode` is provisional, like every module's. The release batch settles it.
- **The pin to the core.** The manifest names the working core by path, as the lane module's does (SG-34).
- **DSBP-P-000295's office lane**, waiting for the owner's card. (Note of 2026-12-03: settled; the owner kept it in operations, DSBP-DEC-0132, batch B52.)
- **The processes the label rule leaves out**, listed above.
- **Rack loading of other products.** Both rack passages (26 CFR 48.4081-1 and 40 CFR 60.501) are about gasoline, diesel fuel and kerosene, so the Terminal Transfer definition names only those at the rack. A source for loading other products at a rack, such as fuel oil, asphalt or LPG, is owed.
- **A competency question** for transport modes, if the owner wants one in the locked list.
