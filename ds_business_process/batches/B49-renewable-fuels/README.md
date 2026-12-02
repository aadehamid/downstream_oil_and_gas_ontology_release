# Batch B49: the Renewable Fuels area

Status: applied to the working core, DSBP-DEC-0129 (proposed, pending the independent review). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out` applies the batch on top of batch B37 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`. This batch's test takes the byte comparison of those files over from B37's (DSBP-DEC-0050).

## Why

DSBP-DEC-0023 (2026-11-24) made renewable fuels a product line, not a process area, and Crude/Feed Supply Chain Management's note kept renewable fuel production outside the scope. An outside industry review of 2026-12-02 found renewable fuels only a product line, and the coordinator asked the owner whether to "give them their own sub-area for feedstock, pretreatment and carbon-intensity credits". The owner answered "All as recommended" (project chat, 2026-12-02, 17:44 UTC). This batch builds that area, and supersedes DSBP-DEC-0023.

## What changes

The core gains 5 processes: the area at level 1 under Downstream Operations, beside Refining, Lubricants & Specialties and Petrochemicals, as DSBP-DEC-0030 placed those, and 4 processes at level 2 under it. Five threads built batches at once on 2026-12-02, so the IDs are not the next free ones: the integrator reserved DSBP-P-000860 to DSBP-P-000879 for this batch (`wave1/NUMBER-BLOCKS-2026-12-02.md` in the project's files), and the script refuses an ID outside that block or one the core or the migration map holds.

| Working key | Neutral ID | Label | Parent | Level |
|---|---|---|---|---|
| R-AREA | DSBP-P-000860 | Renewable Fuels | DSBP-P-000676 | 1 |
| R-FEED | DSBP-P-000861 | Source Renewable Feedstocks | DSBP-P-000860 | 2 |
| R-PRE | DSBP-P-000862 | Pretreat Renewable Feedstocks | DSBP-P-000860 | 2 |
| R-PROD | DSBP-P-000863 | Produce Renewable Fuels | DSBP-P-000860 | 2 |
| R-CI | DSBP-P-000864 | Certify Renewable Fuel Pathways and Carbon Intensity | DSBP-P-000860 | 2 |

Each new process is a `skos:Concept` in the core's scheme, with its label, definition, scope note, its neutral ID as its one notation (DSBP-DEC-0048), its level as `dsbp:taxonomyLevel`, one `skos:broader` link, the change note "Added by batch B49 under DSBP-DEC-0129." and a `dcterms:source` for each source its rows of `evidence.csv` name.

One existing process moves, as batch B9 moved processes (`moves.csv`): Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence (DSBP-P-000365) leaves Crude/Feed Quality Management (DSBP-P-000360) for Certify Renewable Fuel Pathways and Carbon Intensity, from level 5 to level 3, with its ID, label, definition and sources unchanged. EPA's recordkeeping rule puts its records on the renewable fuel producer (40 CFR 80.1454(b)) and CARB's on the fuel pathway holder (17 CCR 95491.1(a)(2)), so they belong with the producer's registrations and pathways. Its migration-map row gains "moved from DSBP-P-000360 to DSBP-P-000864 (DSBP-DEC-0129)", and it gains the change note "Moved by batch B49 under DSBP-DEC-0129." and one scope-note sentence naming its new parent.

The credit lifecycle does not move. Manage Environmental Credits and Clean-Fuel Incentives (DSBP-P-000347) and its children stay under Supply & Trading: a refiner that makes no renewable fuel still determines its Renewable Fuel Standard obligation and retires RINs there, so the credits are not renewable-fuel work alone. The new area holds the producer's side that comes before a credit exists.

Existing processes otherwise change only in their notes (`scope-notes.csv`, `amendments.csv`):

- Crude/Feed Supply Chain Management (DSBP-P-000359): its note said renewable feedstocks run through its processes and that renewable fuel production stays outside the scope (the decision of 2026-10-18). The note keeps its words and gains a sentence dated 2026-12-02 that records this decision and names the new processes. The script refuses an amendment that does not keep the old text whole at its start.
- Manage Environmental Credits and Clean-Fuel Incentives (DSBP-P-000347), Manage Clean-Fuel Production Tax Credits (DSBP-P-000349) and Operate Refinery Process Units (DSBP-P-000733) gain one sentence each, their side of a boundary below.

Each changed existing process gains one change note: "Scope note revised by batch B49 under DSBP-DEC-0129." for DSBP-P-000359, "Scope note extended by batch B49 under DSBP-DEC-0129." for the others.

## The files

- `expected-changes.csv`: one row per new process in batch B3's columns, with its working key and its reserved ID. The decision column names the owner's answer; Produce Renewable Fuels also names the card below.
- `evidence.csv`: 41 rows in all. Each passage is quoted from the page opened on 2026-12-02, and each was checked word for word against the saved text of that page before the batch was built (a passage with "..." is checked part by part). The pages were EPA's rules at eCFR (40 CFR 80.1426 and 80.1450), CARB's unofficial text of the low carbon fuel standard with the 2025 amendments, the IRS's page on the Section 45Z credit, two EIA pages, and the 2025 10-Ks of Valero, Marathon Petroleum, Phillips 66, HF Sinclair and CVR Energy. Two limits: Cornell LII's copy of 17 CCR 95488.1 still shows the 2019 text (CA-GREET3.0, "rendered tallow"), so the passages come from CARB's 2025 text instead, which reads "rendered animal fat" and CA-GREET4.0; and one passage of CARB's text runs across a page break, where the page's running header is left out. The EIA's biofuels page was read in a reader that returns the page's text, and its passages were copied from that text.
- `sources.csv` lists the 4 sources new to the core: 40 CFR 80.1426 and 80.1450, each as last amended 2026-06-15 by eCFR's versions of title 40, and the EIA's biofuels page and glossary. The batch also cites the 7 sources the core already held, under their records' addresses and unchanged: CARB's 2025 text (`ccr-17-95491-1`), the IRS's 45Z page and the five 10-Ks.
- `scope-notes.csv`: the scope note of each new process, and the sentences existing processes gain (`append`). The script refuses any other mode.
- `amendments.csv`: Crude/Feed Supply Chain Management's dated sentence.
- `moves.csv`: the one move.
- `term-check.csv`: each term of the 5 definitions against its rows, with a verdict. Every term is backed; the test fails a verdict that is not.

## The definitions, and what they leave out

- Renewable Fuels names the fuels and feedstocks in the EIA's words, the two kinds of plant (dedicated plants, on the EIA's glossary, and refineries converted to renewable diesel production, on the EIA's page, with HF Sinclair's Cheyenne refinery as an instance), joint ventures (Marathon Petroleum's with Neste and Valero's DGD), and the program eligibility and carbon intensity the credits rest on (40 CFR 80.1426(a)(1), 17 CCR 95488(a)).
- Source Renewable Feedstocks names soybean oil and other vegetable oils, used cooking oil, animal fats such as tallow, and distillers corn oil, on EPA's Table 1 and its default values for feedstocks ("Tallow or fat"), CARB's Tier 1 pathways and five companies' 10-Ks. It says "arrange the supply of", not "buy", since the 10-Ks name the feedstocks they run and Marathon Petroleum a supply arrangement, not a purchasing process. Valero's preference for waste feedstocks with lower carbon intensity scores, and Marathon Petroleum's soybean processing joint venture, are examples in the scope note, since each rests on one company. No passage names hedging the feedstock price, so the definition does not; the scope note leaves trading and hedges to Trading Management, as Crude/Feed Supply Chain Management's note does for crude.
- Pretreat Renewable Feedstocks rests on three companies (Valero's pre-treatment process ahead of hydroprocessing, Marathon Petroleum's "pretreatment capabilities" and HF Sinclair's pretreatment unit) and on EPA's Table 1 ("Transesterification with or without esterification pre-treatment"). No passage read names the impurities a pretreatment removes, so the definition names none; that is owed. HF Sinclair's unit supplying three renewable diesel units, for feedstock flexibility, is an example in the scope note.
- Produce Renewable Fuels names hydrotreating for renewable diesel, renewable jet fuel and renewable naphtha, and transesterification for biodiesel, on the EIA and EPA's Table 1, with four companies' 10-Ks for the work.
- Certify Renewable Fuel Pathways and Carbon Intensity names, for each program, what comes before a credit: EPA registration with its feedstock list and independent third-party engineering review (40 CFR 80.1450(b), (b)(1) and (b)(2)); a low carbon fuel standard's fuel pathway certification, with the carbon intensity calculated with the program's model (17 CCR 95488.3(a)) and, for renewable diesel, a Tier 1 pathway (95488.1(c)(3)), from site-specific data validated by an accredited verification body (95488.6(a)(1) and (b)(1)); and registration as a producer of clean fuel for the Section 45Z credit, whose amount rests on the fuel's emissions factor (the IRS's page). "A low carbon fuel standard" names California's rule as the case read, not every program.

## The boundaries, written on both sides

1. Credits: the area's note and the pathway process's note give generating, buying, selling and retiring credits, and claiming the tax credit, to Manage Environmental Credits and Clean-Fuel Incentives; its note and Manage Clean-Fuel Production Tax Credits' note give the registrations and pathway certifications to Certify Renewable Fuel Pathways and Carbon Intensity.
2. Feedstock: Source Renewable Feedstocks' note leaves crude oil and the petroleum refineries' other feedstocks to Crude/Feed Supply Chain Management, whose dated sentence names the new processes.
3. Co-processing: renewable feedstock co-processed with petroleum feedstocks in a petroleum refinery's own units is run by Operate Refinery Process Units, which names Produce Renewable Fuels back. This is a judgement call: EIA's glossary says renewable diesel is "co-processed at petroleum refineries", and no passage assigns the unit work.
4. Records: the pathway process names the moved records process below it, and the moved process's new sentence names the pathway process.

## The open question to the owner

Two parts of the batch go beyond the three topics the owner named (feedstock, pretreatment and carbon-intensity credits): Produce Renewable Fuels, and the move of DSBP-P-000365. The batch's thread put them to the owner on a decision card on 2026-12-02, with "Add production, move records" recommended, and the batch builds that answer. The other answers were "Add production, records stay" and "Only the three approved". If the owner picks another, the batch drops the move (and the new sentences that name it) or the production process.

## What this does not do

- Fuel ethanol production is not modeled; the area's note says so. Valero reports an ethanol segment, and EPA's and the EIA's pages cover ethanol, so it is a candidate for a later batch.
- Downstream Operations' definition and note still list Commercial & Marketing, Refining and Midstream only, as they did when Lubricants & Specialties and Petrochemicals were added (DSBP-DEC-0030); updating the root's wording is left to the batch that reviews it.
- The measures: the KPI module links measures to these processes.
- The party module holds renewable diesel as a product on hold for want of a public definition (`migration/party-term-map.csv`); the EIA glossary passage this batch quotes is a lead for it, which is the integrator's to take up.

## Result

- The core holds 585 processes, up from 580.
- The core gains 108 triples and loses 3: 74 on the 5 new processes, 21 on the 4 new source records and 13 on the 5 existing processes. The 3 that leave are DSBP-P-000365's old parent link and level, and Crude/Feed Supply Chain Management's old note, which returns with its dated sentence.
- The migration map changes in one row, DSBP-P-000365's note. The term, source and fact maps and the removals list are B37's. The approved list for check V3 gains the 5 new IDs, the 4 new source records and the existing processes this batch changes.
- Checks V2 (with the term, source and fact maps) to V4 and V6 to V7 pass, and V5 stays at 3. V8 needs Java and runs in CI. `check_taxonomy.py` fails only where B28's `taxonomy-known.csv` says: 4 failures, TX-3's 2 and TX-4's 2.

## Tests

`test_b49_renewable_fuels.py`:
- The 5 processes get their reserved IDs, labels, parents, levels, scheme, notations, change notes, definitions and scope notes, and cite exactly the sources their evidence rows name; each evidence row names its source's address; each process rests on a tier 1 source or three companies, and pretreatment on three companies and EPA.
- The moved process keeps its label, definition, notation and sources, sits at level 3 under the pathway process, and its map row records the move; no other map row changes.
- Crude/Feed Supply Chain Management's note keeps its old words at its start; each boundary is written on both sides; each existing process changes only in its notes (and, for the moved one, its parent and level).
- The term check covers all 5 definitions, each term rests on rows of its own process, and every verdict is "backed"; no definition names impurities, hedging or the joint venture partners. No new definition, scope note or amended note names a company or a company's plant: the companies are evidence, cited in the sources.
- An ID outside the block or held by the core, a parent that is not a process, a wrong level, a label another process holds, an evidence column that misses a row, a source in no list, a new source the core already holds, an existing process under a wrong label, an amended text the core does not hold, a move from a wrong parent, a new process with no scope note, and a scope-note mode other than new or append are refused, each with a tamper test.
- Nothing else changes; checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
- The README, the decision row, BUILD-STATUS, DSBP-DEC-0023's superseded note and B37's dated notes state what the batch did.
- The release files are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test.
