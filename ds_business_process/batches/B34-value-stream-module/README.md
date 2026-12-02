# Batch B34: the value-stream module

This batch brings 1.2's value-stream module across to the new namespace, through the ontology skill's `references/new-module.md`, the second module after the core. It follows batch B29's path for the lane module (DSBP-DEC-0102) and adds the one new value stream the stand-in decided: Crude to Customer.

Status: applied as a candidate, DSBP-DEC-0109 (decided, delegated under DSBP-DEC-0040, after two review rounds and a quick check). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/value-stream/`, the module's map, its approved list and its files map under `../../migration/`, and competency question 10's two queries and answers under `../../regression/`.

## The decisions it applies

The stand-in's decision pack 2 (the owner set up the stand-in decider on 2026-12-01; `/mnt/project-files/ds_business_process/stand-in/decision-pack-2.md`, part "Market data and value streams") decided six questions for this module. Each is the stand-in's, and the owner can reverse it.

| Question | Decided by the stand-in | What the batch does |
|---|---|---|
| MV-S-1 | Add a Crude to Customer value stream with 4 stages, from EIA | Adds the stream, its 4 stages and 4 value-stream processes, and one capability (below) |
| MV-S-2 | Hold the regional prices only 2 companies confirm | Nothing here: those prices belong to the market-data module, not this one |
| MV-S-3 | Keep the Commercial Hydrocarbon Lifecycle with evidence class I | Keeps it, with a note giving its class and why 1.2's internal source is gone |
| MV-S-4 | Keep Order to Cash's Master Data Management stage, class I | Keeps it; the stream's note covers it |
| MV-S-5 | Rename "Performance Management and Backcasting" to "Performance Management and Plan-versus-Actual Analysis", with no "Backcasting" alternative label | Renames the capability |
| MV-S-6 | Do not collapse Order to Cash's process layer in 1.0 | Keeps the module's shape; the collapse stays a proposal for after 1.0 |

MV-S-3 also names CFTC 17 CFR 23.600 as a lead for the trading stream's front-office and middle-office split. This batch did not read it: the stream rests on class I and the core's own sources, and the lead stays owed.

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/value-stream/1.2.0/`, which check V1 guards. Its 127 terms move to `https://w3id.org/ds-bp/ontology/` with their local paths, the module segment dropped, by DSBP-DEC-0091's rule, with one exception. 1.2 kept its value-stream processes under `process/`, which is the core's own path for its processes, so they move to `value-stream-process/` instead: `vs:process/retail-sales-payment` becomes `dsbp:value-stream-process/retail-sales-payment`. Check V2's `_same_predicate` in `validation/dsbp_checks.py` takes that rename from a new `MODULE_PATHS` table, so V2 and V3 still pair each old term with its new one.

The module has 62 value-stream processes: 1.2's 58 and Crude to Customer's 4.

The module's map, `migration/value-stream-term-map.csv`, pairs every baseline term with its new IRI. With 1.2's two internal source records it has 129 rows. In it, the map has 129 rows: 73 retained, 41 relabeled, 5 modified and 10 excluded.

- **Relabeled (41):** "&" is written "and", "Mgmt." is written "Management" and a trailing "Ops" is written "Operations", by rule; and MV-S-5's capability gets its plain name. No definition changes with a label.
- **Modified (5):**
  - The property `measure` keeps its domain but loses its range, 1.2's `kpi:MeasureDefinition`, until the kpi batch settles the measure class.
  - The two 1.2 streams lose their `sourceDomain` and their citation of 1.2's internal slides, and gain a note on their evidence class (MV-S-3, MV-S-4 and MV-S-6).
  - `retail-sales-payment`'s definition loses the clause that named one company, and it now cites EIA's "Gasoline explained: Factors affecting gasoline prices".
  - `planning-optimization`'s label is written with "and", and its definition loses the clause "owns the Planning & Optimization data product line", which named one of 1.2's company data product lines. What stays, "Cross-stage value chain planning and optimization capability.", now cites the three refiners' 10-Ks (Marathon Petroleum, PBF Energy and Phillips 66, fiscal 2025) that the core's DSBP-P-000002, Planning, Scheduling and Optimization, cites for the same work; their records are the core's. This batch did not re-read the three filings; it relies on the core's reading of them for DSBP-P-000002, and a term-by-term check of the shorter definition against them is owed.
- **Other statements, on rows whose label and definition stay:** each row's note names what changed.
  - 12 scope notes that named 1.2's company data products leave, owed to the data-product batch (below).
  - One scope note, on Order to Cash's credit-limit review process, names the core's processes DSBP-P-000620 and DSBP-P-000621 in place of 1.2's process codes.
  - 23 citations that named 1.2's working files and decision codes name them in words, each date kept (`generalization.md`, rule 6).
- **Excluded (10):**
  - 7 measure links. Six wait for the kpi batch's measure and a public citation in place of 1.2's company citation; the map marks each "held:". The seventh, distribution cost per barrel, decision pack 1, decision 4 puts in the company layer.
  - The `sourceDomain` property: free text copied from 1.2's source files, the same word on both streams. A stream's area follows from the core processes it realizes, which question 10 already asks.
  - 1.2's two internal source records, the slide decks and taxonomy file the two streams cited.

All 73 `realizes` links and 31 `alignsToProcessGroup` links of the baseline move to the processes the core's map (`migration/core-process-map.csv`) gives them. The build stops if the core does not keep a target, so no link points at an excluded or merged process (MV-S-1's condition). A new shape pattern says each target is one of the core's `DSBP-P-` processes.

The module also states CC BY 4.0 (`dcterms:rights`, DSBP-DEC-0009), and its title becomes "Downstream Oil and Gas Business Process Ontology: Value Stream", the core's title with the module's name. Its own IRI becomes `https://w3id.org/ds-bp/ontology/modules/value-stream`, for now. It is provisional, as the lane module's is: the core's own IRI is still 1.2's and waits for the release, and the release batch settles both. Like the lane module, it names the working core by path in its manifest and does not state `dcterms:requires` (skill gap SG-34).

Nothing is deprecated, and no stage, stream order or capability-use link changes.

### What waits for another module

Two modules are not built yet, so their parts of 1.2's value-stream module wait. The manifest lists them under `owed`.

- **kpi:** the range of `measure`, the six measure links that wait for it, and 1.2's shape that kept a measure link from naming a designation.
- **data-product:** its 46 `produces` and `consumes` links, which point at 1.2's company data products (decision pack 2, F-7 excluded those), and the 12 scope notes that named those products. The properties `produces` and `consumes` stay in the module, with no statements.

The integration batch may also say that the system module's `SystemCapability` is a kind of this module's `Capability`. And 1.2's party module also has a `feeds` property, with another meaning; when party moves to the flat namespace, one of the two needs a name that states its meaning (the naming rule).

### The shapes

1.2's shapes move to their new IRIs with these changes:

- A public source is no longer required of every item (`dcterms:source` is optional): 1.2's two streams and their parts rest on the core processes they realize, not on a source of their own.
- The `sourceDomain` property shape leaves with the property.
- The class constraint on `measure` (1.2's kpi measure class) and the class choice on `produces` and `consumes` (1.2's data product classes) wait for the kpi and data-product batches, and so does 1.2's shape that kept a measure link from naming a designation. Nothing of them is left behind in the shapes graph.
- `realizes` and `alignsToProcessGroup` gain a pattern: each target is one of the core's `DSBP-P-` processes.

## Crude to Customer (MV-S-1)

The stream follows EIA's split of the retail fuel price into crude oil, refining, distribution and marketing, and taxes. It reads those components as stages of work, so it is class I (interpretation), like 1.2's two streams. Each stage is realized only by processes the core keeps:

| Order | Stage | Value-stream process | Core processes it realizes | Capability |
|---|---|---|---|---|
| 1 | Crude acquisition | Acquire crude oil | DSBP-P-000359 | Deal Capture and Contracting |
| 2 | Refining | Refine crude oil | DSBP-P-000684 | Crude Oil Refining (new) |
| 3 | Distribution | Distribute refined products | DSBP-P-000390, 000690, 000694, 000700 | Terminal and Transport Execution |
| 4 | Marketing and sale | Sell refined products | DSBP-P-000549, 000714 | Channel Pricing and Sales |

The new capability, Crude Oil Refining, aligns to DSBP-P-000684. The other three capabilities are 1.2's.

MV-S-1 names the stream and its stages, not a new capability. The batch adds Crude Oil Refining because none of 1.2's capabilities covers refining, and each stage's process must use one. It is a step past MV-S-1's wording, so it goes to the stand-in with this batch's hand-back.

### Each definition term against its passage

Each new definition says only what its passage says, as `quotes.csv` records it:

| Term | Definition's terms | Passage |
|---|---|---|
| Crude to Customer | crude oil bought for a refinery; refined; moved by pipeline, terminal and truck; sold to resellers and at retail; EIA's price components | gasoline page: the four components of the retail price; diesel page: the four components, among them "The refinery's cost for purchasing crude oil" |
| Crude acquisition, Acquire crude oil | buying the crude oil a refinery runs | diesel page: "The refinery's cost for purchasing crude oil" |
| Refining, Crude Oil Refining | converting crude oil by separation, conversion and treatment | refining page: "All refineries follow three basic steps: Separation, Conversion, Treatment" |
| Refine crude oil | the same, and combining streams from the processing units into finished products | refining page: "refinery technicians carefully combine a variety of streams from the processing units" |
| Distribution, Distribute refined products | storage near the refinery; pipeline to terminals near consuming areas; blending to local specifications; truck delivery | refining page: storage in tanks on a tank farm, and pipelines, trains and trucks; gasoline page: pipeline to terminals, blending to "local government and market specifications", tanker trucks |
| Marketing and sale, Sell refined products | retail outlets, some owned and operated by refiners; independent businesses that buy from refiners and marketers for resale | gasoline page: "Some retail outlets are owned and operated by refiners, and others are independent businesses that purchase gasoline from refiners and marketers for resale to the public" |

The passages speak of gasoline and diesel; the definitions say "refined products". The stream's trigger and outcome repeat its definition's first and last stage.

The sources are three EIA pages, tier 1 (a U.S. statistical agency), read whole on 2026-12-02 through TinyFish with no cache. `quotes.csv` holds each passage word for word, one row for each term and the source it cites, with how it was read:

- "Gasoline explained: Factors affecting gasoline prices" (`eia-gasoline-prices`)
- "Diesel fuel explained: Factors affecting diesel prices" (`eia-diesel-prices`)
- "Refining crude oil: the refining process (Oil and petroleum products explained)" (`eia-refining-process`), titled as the core's record has it

The core already holds a record for the refining page (batch B7), so the module cites that record and does not repeat it; check V6 in module mode now reads the core's records as well as the module's (`evidence`'s new `records` argument). The module writes records for the two price pages, which `sources.csv` lists and the source register now holds. Neither price page shows a date, so each record's version says "web page as read on the access date (no date shown)".

## The files map

`migration/value-stream-files.csv` holds the module's 25 rows: 13 migrate-generalized and 12 superseded, in the columns, disposition values and kinds of the full files map's draft (`wave1/files/files.csv`). 11 rows name what this batch built.

- 1.2's value-stream builder, source graph, vocabulary, shapes and test are superseded by this batch's script, module, shapes and test.
- 1.2's two process-authority JSON files and the schema keep the draft's values: they migrate generalized, but this batch does not build them, since migrating files still read them.
- 1.2's module README and its HTML, and the release's catalog and JSON-LD, migrate too; they are built later.
- The 7 rows of the module's release history (its change log and release 1.1.0) are superseded. They cite HC-3, the owner's card: "Exclude, note the predecessor".

The module's new change log opens with one line naming 1.2's value-stream release 1.2.0 and the migration map, as HC-3 asks.

## Question 10

The manifest lists question 10, and check V9 in module mode runs its two queries: `q10a-capability-processes` (the core processes each capability supports) and `q10b-value-stream-processes` (the core processes each stream realizes, in order). Each query moves from the `vs:` prefix to `dsbp:`. The answers are 1.2's rows on the new IRIs plus Crude to Customer's rows.

## Known limits

- **Definitions from internal slides.** 1.2 took the two streams' and their processes' definitions from its internal slides and taxonomy deck. The batch keeps those definitions unchanged; check V6 reads an unchanged definition as keeping its predecessor's sources. The citation leaves, and each process rests on the public sources of the core processes it realizes. Rewording a definition would need its own evidence.
- **"Backcasting" stays in two places.** MV-S-5 renames the capability, but the core still has "Regional Backcasting" (DSBP-P-000156) and "Distribution Backcasting" (DSBP-P-000208), and the Commercial Hydrocarbon Lifecycle's definition uses the word. This batch leaves them: they are the core's, or would need a definition change. The integrator decides whether the core's two labels follow MV-S-5.
- **Two taxonomy check findings.** `skills/ontology/scripts/check_taxonomy.py` reports two kinds of finding on the module that the core alone does not have. Each stream's `trigger` and `outcome` are typed `xsd:string`, as 1.2's shape requires, so the check reads them as untagged text. And `measure` has no range until the kpi batch. The batch test allows exactly these two kinds and no other.
- **What the checks cannot see for this module.** In module mode, checks V3 and V7 read the map's approved list and placements; for this module they would not fail on a dropped `feeds` or `alignsToProcessGroup` link, a changed stage order or a changed label (round 1 of the independent review found this with broken copies). The batch test covers each: the links and orders by "nothing else changes", the labels by their rule. Strengthening V3 and V7 for modules is skill gap SG-40.
- **The EIA passages are checked by reading, not by the test.** The test checks that each row is filled in and dated; the independent reviewer opened the three pages and found each passage word for word.
- **Internal wording published under CC BY.** The kept definitions of the two 1.2 streams and their processes are 1.2's internal-slide wording, now under CC BY 4.0. Whether that wording may be published so is the owner's question; it goes in the stand-in's digest.
- **One supporting reading.** Crude to Customer rests on EIA alone; a tier-1 source meets the rule, but the reading of price components as stages is the modeller's.

## Tests

`test_b34_value_stream_module.py` was committed before the build, and each of its tests fails on a broken copy of the module. It checks, among other things, that:

- the build refuses an excluded `realizes` target;
- checks V1 to V9 pass in module mode (`--module value-stream`);
- every map row is right, and nothing else changes;
- no citation names a working file;
- the module adds no taxonomy finding beyond the two above;
- the manifest, change log, files map and this README's figures match the outputs;
- each written file is what the script writes, byte for byte.

`scripts/check.sh` runs it.
