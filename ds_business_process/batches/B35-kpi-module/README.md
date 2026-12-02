# Batch B35: the kpi module, built from downstream industry evidence

This batch builds the kpi module, the second module after the core, through the ontology skill's `references/new-module.md`. 1.2's kpi module (release 1.3.0) held 41 measure definitions in 8 kinds, most from one planning team's list. The owner asked for more than a move: every downstream measure the public evidence supports, each with one nature and one or more roles and a reason for each, each sitting in its process. So this batch builds the module from the KPI research's tables and maps 1.2's terms onto it.

Status: applied as a candidate, DSBP-DEC-0110 (Proposed (delegated under DSBP-DEC-0040), pending the independent review). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/kpi/`, the term map, approved list, files rows, measure IDs and process links under `../../migration/`, six competency-question queries and their answers under `../../regression/`, and `pending-repoint.csv` here.

## The owner's rules this batch applies

- **KPI is a role, not a kind.** Each measure has one nature (what kind of number it is) and one or more roles (what people use it for), with a reason for each (DSBP-DEC-0039; the owner's card of 2026-12-01, "Keep KPI a role").
- **Exposure shares count as risk** (HC-4, 2026-12-02).
- **All measures the evidence supports**, not only 1.2's: "dont limit yourself to the existing measure . please include all other industry measure mapped to their category as long as evidence supports i".
- **Clear category definitions aligned with industry frameworks**: "let us make sure we have a clear definitions for the catgory of measures and align them with industry catrgories and reasons".
- **Each measure at the right level of the process tree**: "I will leave it for you to lood for the most efficient way to attach measure at the right level of the process tree."

## What the module holds

The batch builds 166 measures. Each is a `dsbp:MeasureDefinition` at a neutral IRI, `dsbp:measure/DSBP-M-000001` and on (stand-in KPI-S-1, as DSBP-DEC-0031 set for processes), with its name, definition, unit (in words), nature, roles, direction, construction kind, additivity, components, public formula where one exists, sources, and process links.

By nature: 115 operational, 19 financial, 13 observation, 12 market, 6 risk and 1 forecast. Data quality has no member yet and stays in the list for later modules (stand-in, KPI-S). By role (a measure can have several): analysis 123, input 81, benchmark 26, typical KPI 14, decision support 10. Of the 166, 14 play the typical-KPI role, each with its direction; a market measure never does, because no company controls a market price. The market nature covers any statistic a market forms as a whole, open interest as well as prices and spreads (CFTC's glossary, D26).

The code lists and their public anchors (from `wave1/kpi/CATEGORIES.md`, re-graded under SRC-1 below). Each list's label is plural ("measure natures"), so that it does not share a label with the property that takes its values:

| List | Values | Anchors |
|---|---|---|
| Nature | forecast, market, risk, observation, data quality, financial, operational metric, tested in that order | SEC and EIA (forecast), IOSCO (market), S-K Item 305 (risk), W3C SOSA (observation), W3C DQV (data quality), Regulation G (financial), S-K Item 10(e)(4) (operational) |
| Role | input, analysis, decision support, benchmark, typical KPI | SASB activity metrics (input), CCPS leading and lagging metrics (analysis, no framework names it), SEC's MD&A guidance (decision support, typical KPI), APQC's measure categories (benchmark) |
| Direction | higher is better, lower is better, within a range | SEC's MD&A guidance |
| Construction kind | base, aggregate, ratio, derived | SASB normalization |
| Additivity | additive, semi-additive, non-additive | Kimball Group (a practitioner source, tier 4; a tier 1 anchor is owed) |
| Component role | numerator, denominator, minuend, subtrahend, addend, factor, aggregated input | SASB normalization |

The nature labelled "Operational metric", the owner's own name for it, since the core's "Operational" is a planning level (one name, one meaning, TECH-Q5).

## Measures and processes (decision pack 4, K-1 and K-2)

Each measure has exactly one `dsbp:isMeasureOf` link: the process whose work it counts, or, where the core has no such process yet, the nearest existing process that contains that work. It also keeps 1.2's `dsbp:informsProcess` for the other processes that use it. Of the 166 links, 82 are exact, 10 roll up to a parent on purpose, and 74 wait for a missing process.

**K-1.** 90 links of 82 measures wait for a process the core does not have yet: 26 missing processes: 25 with a proposed level and parent, and one, rail transportation safety, that K-2 names without proposing it. The research labels some of them in two ways, such as "Operate refinery process units (L2 under Refining)" and "Operate Refinery Process Units (proposed C2-UNITS, L2 under Refining)"; the build merges them by name, so each missing process has one name, in title case as the core's labels are, with the proposed ID, level and parent any of its labels gives; a missing process sits one level below its parent, and the build sets its level so. Each has an editorial note on the measure that starts "Waiting link" and a row in `pending-repoint.csv` with the missing process's proposed level and parent. No placeholder process goes into the module. The release fails while a row remains, unless the owner declined that process; the integrator re-points the rows by script once the core batches land.

**K-2.** Ten links move to existing processes: the retail measures to Retail (DSBP-P-000714), the severe vehicle crash rate to Manage Fleet (DSBP-P-000397), equipment availability and refinery downtime to Refinery Asset Reliability and Turnaround Coordination (DSBP-P-000688), and the toxic releases measure to Regulatory Reporting (DSBP-P-000715) only. Gasoline dispensing facility throughput, which the research added after pack 4, goes to Retail by K-2's own reasoning, and waits for the site fuel inventory process the research proposes under Retail. The rail hazardous-materials releases measure goes to Environment, Health & Safety (DSBP-P-000678) and waits for rail transportation safety, a process the research proposes no home for, so its row in `pending-repoint.csv` says "none" in the proposal column. A secondary link that lands on the measure's own process folds into its primary link.

**C2-S-7** (decision pack 5), applied in the research's links table: the SCADA safety point measure loses its Regulatory Reporting link and waits for the control-room process; the maintenance production loss waits for the maintenance process, with a secondary link waiting for the units process.

`migration/kpi-measure-process-links.csv` gives each link its match and the research's reason.

## Corrections the build makes to the research tables

- **SASB** (decision pack 3, W1). Each measure whose only tier 1 evidence was an ISSB proposal needed a quote from the current SASB text, else held. The batch opened the current standards (Refining and Marketing, and Midstream, version 2023-12) and quotes the passages each rests on (`quotes.csv`, the B35-S rows; `opened-rows.csv` holds the ones added in review round 1). The fatality count rests on BLS's census of fatal injuries instead, since the current SASB text asks for a rate, not a count. Spill volume in sensitive locations is held: EM-MD-160a.4 asks for the Arctic and sites of high biodiversity significance, not the locations its definition names. The pipeline legal-losses definition drops "federal", which the current text does not say, and the price-manipulation definition names price gouging, price fixing and price manipulation, as the current text does.
- **The evidence rule** (KPI-S-7). A measure rests on a tier 1 row or on rows from three or more companies, a partnership counting with its parent; a typical KPI rests on a standard or regulator that presents it as a performance indicator, or on three or more companies' headline reports. The build checks every measure and fails otherwise. Refining margin and refining margin per barrel had too few companies, so the batch opened three refiners' earnings releases and quotes them (the B35-R and B35-U rows in `opened-rows.csv`). Crude unit utilization keeps its other roles but loses the typical-KPI role: two companies' headline reports are quoted, a third company's page would not open, and a fourth reports no rate.
- **Formulas.** Each public formula cites the row that states it (`FORMULA_SOURCE` in the script), and the build fails if the measure does not cite that row.
- **Construction kinds.** Four measures change kind where the research's own definitions say otherwise: refiner acquisition cost and refiner product sales price are ratios (revenue or cost over volume), and refinery energy use and refinery throughput are derived (sums of different measures, not aggregates of one input). The sulfur and benzene annual averages multiply each batch's content by its volume, and the complexity index weights each unit's capacity and divides by crude capacity.
- **SRC-1** (decision pack 5). ISO text a distributor hosts may not be used, as ISO's licence forbids AI use. Rows WJ7 to WJ12, WG24 to WG26, WG30, B34 and B35 are not in `quotes.csv`, and the research holds the five measures whose only evidence was ISO 22400-2: time between failures, time to repair, failure event count, corrective maintenance time and preventive maintenance time. The input, decision-support and typical-KPI roles cite SASB and the SEC instead of ISO 22400-1, and the build fails if `quotes.csv` holds an excluded row.
- **HC-6** (owner, "Link only, no quotes"). The iso.org rows (B33, WE29, WE30, WE32, and WG33, an iso.org white paper quoting ISO 8000-2) keep a link and title only and back no measure; each measure they backed has regulator rows.
- **W7-F** (decision pack 4). Commodity derivative gain or loss and fair value stay out, as the LIFO reserve and the inventory lower-of-cost-or-market adjustment do (KPI-S-9).
- **Neutral words.** Company names from the company-terms register in the research's reasons become "one company" or "three companies", a benchmarking firm's name becomes "a benchmarking firm", and evidence IDs, decision labels and pointers to the research's own working notes and sweeps leave the module's text (the build fails if one stays); the evidence IDs stay, except one whose ID carries a company's ticker, which takes a neutral ID (`ID_ALIAS` in the script) here, in `quotes.csv` and in the module.

## Evidence

`quotes.csv` holds every evidence row a measure or a code-list value cites, with its address, title, publisher, version, access date, verdict, tier, passage and read method. A measure cites the rows checked word for word on the opened page (verified or corrected); a measure with none cites its search snippets, allowed and marked (H-6): minimum volume commitment, third-party purchase volume and futures open interest. Failed rows are never cited. The quotations are each publisher's text, so `quotes.csv` stays out of the package.

`sources.csv` holds one record for each of the 216 sources the module describes; 21 more it cites are described by the core already, so it cites them by address and adds nothing, and one source has one record. Several records still name a third-party host, as the address or in the publisher's name (filings.tools, EDGAR Online, Cornell LII, Business Wire, Yahoo Finance, Seeking Alpha, MarketScreener, The Motley Fool); they are owed a swap to the SEC, regulator or company address at release. APQC's measure pages are tier 2.

## The map

1.2's 16 terms, 41 measures, 8 kinds, 4 personas and 3 internal sources each have one row; the map has 72 rows. Six 1.2 measures keep their meaning and move to their successor's neutral IRI (crude utilization, interregional volumes, margin per barrel, margin capture, refining operating expense per barrel and crack spreads). 1.2's crude prices measure counted something different from its successor (its benchmark instruments become grades and sources, and benchmark prices belong to market data), so it is excluded with its successor named. The other 35 measures counted something else than their successor, or were trackers and reports, so they are excluded with the reason and the successor named. Check V2 accepts a neutral measure IRI as a kept measure's new IRI (`dsbp_checks.new_iri_allowed`), and check V6, in module mode, reads a source's record in the core too. `migration/kpi-files.csv` holds the module's 35 rows of the files map.

## Deviations from the approved measure design

- **Components owed.** Of 166 measures, 52 have component records; 30 aggregates, 15 derived measures and 3 ratios have none yet, since the research names their parts in words only. The shapes require a ratio that has parts to have one numerator and one denominator, a derived measure not to be just one ratio, an aggregate that has parts to have one aggregated input, and a base measure to have none.
- **Component labels.** A part that is not yet a measure is named by `dsbp:componentLabel`, a new property the approved design did not have.
- **Units in words.** QUDT unit IRIs are owed.
- **No qualified process links.** The link's reason is in the links file, not on a node in the module.
- **Reasons that cover several roles.** Where the research wrote one sentence for several roles, each role carries that sentence. For the pipeline significant incidents measure the research's sentence names benchmark and input, while its roles are benchmark and analysis.

## Owed

QUDT units; the missing components; a tier 1 anchor for the additivity list; grain as a dimension set per measure; the third-party hosts swapped for primary addresses; the waiting links, re-pointed after the core batches; the held measures, each back only on evidence that meets the rule; the module's IRI, provisional until the release batch; and the 1.0.0 release, which is the owner's.

## Held

The research's table, as copied, holds 76 measures, the five SRC-1 measures among them, and leaves out 5 more as reference values that a statute, regulator, tariff or company policy sets rather than measures (decision pack 6, K-3: the two excise tax rates, the oil pipeline index ceiling, the pipeline loss allowance and the customer credit limit); none of them is in the module. One held measure, spill volume in sensitive locations, the research holds on this batch's reading of the SASB text above; the build still keeps it out by name (`SASB_HELD` in the script), so it cannot come back without a new quote. The module's 166 measures are the research's 166 ready keys (`wave1/kpi/ready-keys.txt`) as copied on 2026-12-02 at 02:12, after decision pack 6. Since the first copy, refiner acquisition cost moved to the market nature, since it is an EIA survey average of what all refiners paid for crude, not one company's result (the research's reason), and planning model yield accuracy was added and then held again, on two companies only.

Three of the newest measures, employee count, employees covered by collective bargaining and rack vapor emission rate, rest on rows an earlier research sweep quoted from the opened page (a regulation and four 10-K filings) and the KPI research did not check again. The build cites those rows, since each was read on its opened page, and puts an editorial note on each measure saying so; a row checked word for word, where a measure has one, always comes first.

`refresh_inputs.py` copies the research's tables into `inputs/` and rewrites `quotes.csv` and `sources.csv` from them, adding the rows in `opened-rows.csv`; with `--keep-inputs` it rewrites the two files from the copy already in `inputs/`, which keeps this batch on the 02:12 copy. Its docstring gives the order of the commands. The research has since marked a further measure ready (octane giveaway); it is not in this batch, and reaches the module by a follow-up refresh. The consistency graph skips `inputs/`, since the research's tables name decisions the register does not hold. An ID once given never moves, so a refresh adds new measures at the end.

## Tests

`test_b35_kpi_module.py` was written before the module and committed first. Each rule has a test on the module and a test that a broken copy fails it. Run: `python3 -m pytest ds_business_process/batches/B35-kpi-module/test_b35_kpi_module.py`.
