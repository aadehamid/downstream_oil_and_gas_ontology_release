# Batch B33: the market-data module

This batch brings 1.2's market-data module across to the new namespace, through the ontology skill's `references/new-module.md`, as the lane module did in batch B29. The module defines the market prices, benchmark prices and price spreads downstream companies refer to. It holds definitions only, never prices: what a price is of, where and how it is set, and what a crack spread is built from.

Status: applied as a candidate, DSBP-DEC-0108 (decided, delegated under DSBP-DEC-0040, after two independent review rounds and a quick check, then a fix for stand-in decision pack 8 with its own quick check; the reviews are kept in the project's shared review files for batch B33). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/market-data/`, the module's map, approved list and files map under `../../migration/`, an example observation in this folder, and the queries and answers of competency questions 31, 34 and 67 under `../../regression/`.

## Plain words first

- A **benchmark** is a price the industry uses as a marker: other crude streams or products are priced against it. WTI at Cushing is the best-known crude marker.
- A **crack spread** is the gap between what a basket of refined products sells for and what the crude costs, in a stated ratio of barrels (the NYMEX 3:2:1 is 3 barrels of crude against 2 of gasoline and 1 of diesel). It is a market indicator of refining margin, not any company's actual margin.
- The **price basis** says how a price is set: a spot price for prompt physical delivery, an exchange's futures settlement (from ICE's settlement rule), or a wholesale rack, dealer tank wagon or bulk price (EIA's definitions).
- A **held** term is one the evidence does not yet support. It leaves 1.0 with a note that says why and what would bring it back.

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/market-data/1.1.0/`, which check V1 guards. The baseline's 152 terms and 5 source records each get one row in `../../migration/market-data-term-map.csv`: 11 retained, 24 modified and 122 excluded. Of the 152 terms, 11 are retained, 22 modified and 119 excluded; of the 5 source records, the 2 CME pages move to their web addresses (modified) and the 3 internal ones are excluded. Kept terms move to `https://w3id.org/ds-bp/ontology/` with their local paths, the module segment dropped (DSBP-DEC-0091). Each modified term's map row says what changed in it. The module adds 23 new terms. The module file holds 657 statements.

**Kept, unchanged in meaning (11).** The leg structure (`Leg`, `leg`, `barrels`, `benchmark`), the benchmark-kind code list and its two kept values, the NYMEX WTI future and the three legs of the NYMEX 3:2:1. Each term with a definition drops its citations of 1.2's own decisions and gains a public source; the three legs, which have no definition, cite nothing, as before, and their spread cites the sources.

**Kept, rewritten (22).** Each gets a definition from a public source: EIA's spot-price definitions, the eCFR, the CME and ICE contract pages, the state credit programs and the refiners' 10-Ks.

- `MarketPrice` stays as the general class, labelled "market price", with "price assessment" as another name. The wave-1 hand-back proposed replacing it with a new class; keeping the IRI keeps every kept price's type, so nothing that pointed at it breaks.
- `BenchmarkSeries` is relabelled "crack spread" and becomes a kind of the new `PriceSpread`. Three companies' own regional cracks (CVR's Group 3 2-1-1, Marathon Petroleum's Gulf Coast crack, Delek's Gulf Coast 3-2-1) are quoted as examples on the class, word for word, instead of becoming instances (MV-S-2).
- The kept spot prices (WTI Cushing, Gulf Coast CBOB, ULSD and jet fuel, New York Harbor ULSD, Mont Belvieu propane) each name the spot basis and one pricing location. The futures (NYMEX WTI, RBOB and NY Harbor ULSD) name the futures-settlement basis and no location: a futures price is identified by its contract, and each contract's delivery point is owed. The D4 and D6 RIN prices are compliance credits and name neither.
- `benchmarkKind` loses the compliance cost from its definition, since that kind is held.
- `priceOf` and `seriesOf` keep their IRIs but lose their range: their target, the kpi module's measure class, is owed (see below).

A reader should know that the keep-the-name rule leaves some IRIs under new labels: `BenchmarkSeries` is "crack spread", `Series` is "market prices and spreads", `region` is "pricing location", and the retained `Leg` is still labelled "series leg". The label "NYMEX 3:2:1 crack spread" is the baseline's; CME's page names the RB, HO and CL contracts.

**Excluded (119).** One company's internal price IDs and economics series, its platform listings and column properties, its refining regions, the true-or-false RIN flag and the legs-unstated flag, the refiner-specific crude differentials and duplicate prices. Three internal-ID prices continue under new public names: ICE Brent futures, the California LCFS credit and the Oregon Clean Fuels Program credit. The fourth, 1.2's natural gas futures settlement price, is excluded because no page defining that contract was read; the module defines instead the Henry Hub natural gas spot price, a different price, and the map's note says so. 29 of the excluded terms are held; their reasons are in the map's notes.

**Held after a second search (stand-in pack 2, MV-S-2, and review round 1).** The stand-in asked for one more search before the final hold. On 2026-12-02 this batch searched EIA and the PADD 2 refiners' 10-Ks (HF Sinclair, CVR, PBF, Calumet), and re-read Valero's 10-K for the region each of its rows sits under:

| Item | What the search found | Result |
|---|---|---|
| Alaska North Slope | EIA publishes only a monthly first purchase price, a lease price, not the West Coast spot marker; Marathon Petroleum and PBF define ANS | held |
| Magellan East Houston | Marathon Petroleum defines it, Calumet lists it; two older upstream filings name it; no tier-1 source | held |
| Chicago CBOB and ULSD | Marathon Petroleum and PBF name them; the CME contract pages did not load their text | held |
| Group 3 CBOB and ULSD | CVR names them; EIA defines Group 3 only as a trading hub | held |
| Los Angeles CARBOB and CARB diesel | Marathon Petroleum and PBF name them; Valero reports both under "U.S. West Coast:", not Los Angeles; EIA's definitions name neither product | held |
| New York Harbor CBOB | PBF names New York Harbor product values in general; Valero reports CBOB under "North Atlantic:" | held |
| U.S. Gulf Coast CBOB | Marathon Petroleum, Delek and Valero (under "U.S. Gulf Coast:") name it | kept |

The RVO compliance cost (one company's published measure), the compliance-cost benchmark kind (no passage says a spread deducts it) and the `blendOf` property (no passage describes a blended spread, and the only blend is excluded) are held too.

**Two calls on exchanges (stand-in decision pack 8).** MD-1: "An exchange's contract specification or rulebook defines that contract's terms, and only that contract's; whether a contract belongs in the reference needs a tier-1 source or 3 companies naming it (decision pack 8, MD-1). An exchange's article counts as one company's page." All four futures pass on EIA, a tier-1 statistical agency. EIA's Today in Energy of 2016-01-26 names Brent on ICE and WTI on NYMEX as "two of the most important crude oil futures benchmarks". EIA's page on financial markets for petroleum products says gasoline and distillate "both have futures contracts for delivery in New York Harbor" on NYMEX, and that the distillate contract's underlying commodity has been ULSD since the spring of 2013. So none is held, and the NYMEX 3:2:1 keeps its three legs. Each contract's own terms rest on its exchange's page: ICE's Brent page, and CME's specification pages for WTI (CL), RBOB (RB) and NY Harbor ULSD (HO), each keyed for its price quotation. CME's WTI and RBOB tables were read on 2026-12-02 through the TinyFish browser agent, since the fetch tool rendered both pages without them; `quotes.csv` says so. CME's article on crack spreads still defines the NYMEX 3:2:1, with CME's 2026 newsletter (tier 4) as support only. Soybean oil futures stay held on the same two tests. MD-2: "ICE's daily settlement rule is quoted as an example of the futures-settlement basis, not as its definition; a tier-1 definition is owed (decision pack 8, MD-2)". The basis now reads "The price at which a futures contract settles at the end of a trading day, as the exchange that lists it determines it.", ICE's rule is its attributed `skos:example`, and the code-value shape lets a value carry such an example. The lead for the tier-1 definition, the CFTC glossary's entry, refused automated reads on 2026-12-02. Records: MD-1, decided by stand-in under DSBP-DEC-0104 (decision pack 8); MD-2, decided by stand-in under DSBP-DEC-0104 (decision pack 8). For `barrels`, CME Group's article counts as the third company beside CVR and Marathon Petroleum.

**New (23).** `PriceSpread`, `CrudeDifferential` (with Delek's WTI Cushing less WTI Midland as a quoted example), `MarketObservation` and its fields (`observationOf`, `assessedFor`, `deliveryPeriod`, `priceUnit`, `methodologyVersion`) from competency question 67 (DSBP-DEC-0057), the `PriceBasis` code list and its 5 values with `priceBasis`, 4 pricing locations (New York Harbor, Mont Belvieu, Cushing, Henry Hub), and the 3 successor prices and the Henry Hub spot price above.

**Shapes.** `NoPrices` keeps its message word for word, "A series or benchmark carries its definition, never a price.", and now covers the new price spread class and so the crude differential. The `Series` shape asks that a crack spread state its legs. New shapes check that a spot price names exactly one pricing location, that a futures price names none, and that a market observation carries question 67's fields and no price; an observation may be of a price or of a spread, and the delivery period is optional, since a credit price has none. The `MarketPrice` and `SeriesEnumeration` shapes leave with what they checked.

## What is owed

- **kpi module:** the range of `priceOf` and `seriesOf` and every link from a price or a crack spread to a measure. 1.2's links pointed at the kpi module's measure class, which is not built yet. They are left out and listed as owed in the manifest, not invented. The two properties cite a 10-K each only for the definition's use of market indicators and crack spreads, since every defined term needs a source.
- **Question 67's commodity and marker:** two of its fields, the commodity with its specification and the marker a differential is set against, have no property yet; they are stated only in each price's definition. The grade link (`assessesGrade`) goes in the integration module (decision pack 1, decision 2).
- **Futures:** the delivery point of each futures contract; the NYMEX WTI and RBOB contract specifications beyond their unit and quotation, and the NYMEX settlement rules, for each NYMEX contract's own terms (the rulebook chapters did not open); and a tier-1 definition of a futures settlement price, such as the CFTC glossary's (decision pack 8).
- **Question 67's sources:** its fields rest on DSBP-DEC-0057's record of the IOSCO principles and three agencies' methodologies (Argus, OPIS, Platts), read on 2026-11-29. The IOSCO PDF did not open on 2026-12-02, so this batch quotes none of the four; it checks the fields against that decided record instead.
- **Held terms:** each returns as a new term when a tier-1 source or a third company is found.
- The module's own IRI is provisional until the release batch settles it with the core's.

## Evidence

Every defined term cites a public source with its title, publisher, version and access date, and each source a term cites has a passage in `quotes.csv` keyed to that term by its local path in the `terms` column; `build_candidate.py` stops if a term cites a source without such a passage, or a keyed passage goes uncited. `sources.csv` lists the batch's 19 new sources; the 10-Ks, CARB and EPA pages are already in the combined register. `quotes.csv` records each quotation word for word with where it sits and how it was read: passages opened on 2026-12-02 through the TinyFish fetch tool (or, for CME's WTI and RBOB tables, its browser agent), or carried from the wave-1 research thread's read of 2026-12-01 with its `evidence.csv` row. Valero's rows name the table and region heading they sit under. The CME newsletter of 2026-07-14 is tier 4, supporting only.

## The files map

`migration/market-data-files.csv` holds the module's 27 rows of the files map, in the columns of the wave-1 draft: 8 migrate-generalized, 18 superseded and 1 excluded. 1.2's release history (7 rows) is excluded by the owner's card HC-3 ("Exclude, note the predecessor"), and the new change log opens by naming 1.2's release 1.1.0 and the migration map. 1.2's domain draft is excluded by card HC-2.

## Tests

`test_b33_market_data_module.py`, committed before the build, holds M-1 to M-10 (from section 6 of the module research for market data, in the project's shared research files, and the wave-1 hand-back), each shown failing on a broken copy, plus: the held terms and successors, a naming test that fails when a term is declared both here and in the core or the lane module, checks V1 to V9 in module mode, the queries' answers row for row, the manifest, the files map, the records, and a byte-for-byte rerun of `build_candidate.py`. Review round 1 tightened M-4 (the spread classes), M-5 (legs), M-6 (each source a term cites has a passage keyed to that term), M-7 (the exact ratio), M-8 (an observation of a spread), M-10 (futures name no location), the held list and the figures.
