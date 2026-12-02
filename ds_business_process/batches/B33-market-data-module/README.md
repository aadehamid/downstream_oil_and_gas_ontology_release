# Batch B33: the market-data module

This batch brings 1.2's market-data module across to the new namespace, through the ontology skill's `references/new-module.md`, as the lane module did in batch B29. The module defines the market prices, benchmark prices and price spreads downstream companies refer to. It holds definitions only, never prices: what a price is of, where and how it is set, and what a crack spread is built from.

Status: applied as a candidate, DSBP-DEC-0108 (proposed, delegated under DSBP-DEC-0040, pending the independent review). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/market-data/`, the module's map, approved list and files map under `../../migration/`, an example observation in this folder, and the queries and answers of competency questions 31, 34 and 67 under `../../regression/`.

## Plain words first

- A **benchmark** is a price the industry uses as a marker: other crude streams or products are priced against it. WTI at Cushing is the best-known crude marker.
- A **crack spread** is the gap between what a basket of refined products sells for and what the crude costs, in a stated ratio of barrels (the NYMEX 3:2:1 is 3 barrels of crude against 2 of gasoline and 1 of diesel). It is a market indicator of refining margin, not any company's actual margin.
- The **price basis** says how a price is set: a spot price for prompt physical delivery, an exchange's futures settlement, or a wholesale rack, dealer tank wagon or bulk price (EIA's own definitions).
- A **held** term is one the evidence does not yet support. It leaves 1.0 with a note that says why and what would bring it back.

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/market-data/1.1.0/`, which check V1 guards. The baseline's 152 terms and 5 source records each get one row in `../../migration/market-data-term-map.csv`: 13 retained, 28 modified and 116 excluded. Kept terms move to `https://w3id.org/ds-bp/ontology/` with their local paths, the module segment dropped (DSBP-DEC-0091). The module adds 23 new terms. The module file holds 703 statements.

**Kept, unchanged in meaning (13).** The leg structure (`Leg`, `leg`, `barrels`, `benchmark`, `blendOf`), the benchmark kinds, the NYMEX WTI future and the three legs of the NYMEX 3:2:1. Each drops its citations of 1.2's own decisions and gains a public source.

**Kept, rewritten (28).** Each gets a definition from a public source, mostly EIA's spot-price definitions, the eCFR, the CME and ICE contract pages, the state credit programs and the refiners' 10-Ks:

- `MarketPrice` stays as the general class, labelled "market price", with "price assessment" as another name. The wave-1 hand-back proposed replacing it with a new class; keeping the IRI keeps every kept price's type, so nothing that pointed at it breaks.
- `BenchmarkSeries` is relabelled "crack spread" and becomes a kind of the new `PriceSpread`. Three companies' own regional cracks (CVR's Group 3 2-1-1, Marathon Petroleum's Gulf Coast crack, Delek's Gulf Coast 3-2-1) are quoted as examples on the class, word for word, instead of becoming instances (MV-S-2).
- The kept benchmarks and prices (WTI Cushing, Gulf Coast CBOB and ULSD, Los Angeles CARBOB and CARB diesel, New York Harbor CBOB and ULSD, Gulf Coast jet, Mont Belvieu propane, the NYMEX RBOB and heating-oil futures, the D4 and D6 RINs and the RVO) each name their price basis and, for a spot price, one pricing location.
- `priceOf` and `seriesOf` keep their IRIs but lose their range: their target, the kpi module's measure class, is owed (see below).

**Excluded (116).** One company's internal price IDs and economics series, its platform listings and column properties, its refining regions, the true-or-false RIN flag and the legs-unstated flag, the refiner-specific crude differentials and duplicate prices. Four internal-ID prices continue under new public names: ICE Brent futures, the Henry Hub natural gas spot price, the California LCFS credit and the Oregon Clean Fuels Program credit. 23 of the excluded terms are held; their reasons are in the map's notes.

**Held after a second search (stand-in pack 2, MV-S-2).** The stand-in asked for one more search before the final hold. On 2026-12-02 this batch searched EIA and the PADD 2 refiners' 10-Ks (HF Sinclair, CVR, PBF, Calumet):

| Item | What the search found | Result |
|---|---|---|
| Alaska North Slope | EIA publishes only a monthly first purchase price, a lease price, not the West Coast spot marker; Marathon Petroleum and PBF define ANS | held |
| Magellan East Houston | Marathon Petroleum defines it, Calumet lists it; two older upstream filings name it; no tier-1 source | held |
| Chicago CBOB and ULSD | Marathon Petroleum and PBF name them; the CME contract pages did not load their text | held |
| Group 3 CBOB and ULSD | CVR names them; EIA defines Group 3 only as a trading hub | held |

**New (23).** `PriceSpread`, `CrudeDifferential` (with Delek's WTI Cushing less WTI Midland as a quoted example), `MarketObservation` and its fields (`observationOf`, `assessedFor`, `deliveryPeriod`, `priceUnit`, `methodologyVersion`) from competency question 67 (DSBP-DEC-0057), the `PriceBasis` code list and its 5 values with `priceBasis`, 4 pricing locations (New York Harbor, Mont Belvieu, Cushing, Henry Hub), and the 4 successor prices above.

**Shapes.** `NoPrices` keeps its message word for word: "A series or benchmark carries its definition, never a price." The `Series` shape asks for legs or a blend, exactly one, and no longer for the legs-unstated flag. New shapes check that a spot price names exactly one pricing location and that a market observation carries question 67's fields and no price. The `MarketPrice` and `SeriesEnumeration` shapes leave with what they checked.

## What is owed

- **kpi module:** the range of `priceOf` and `seriesOf` and every link from a price or a crack spread to a measure. 1.2's links pointed at the kpi module's measure class, which is not built yet. They are left out and listed as owed in the manifest, not invented.
- **Held prices:** each returns as a new term when a tier-1 source or a third company is found.
- **Question 67's fields** rest on DSBP-DEC-0057's record of the IOSCO principles and three agencies' methodologies (Argus, OPIS, Platts), read on 2026-11-29. The IOSCO PDF did not open on 2026-12-02, so this batch quotes none of the four; it checks the fields against that decided record instead.
- **Grade links** (`assessesGrade`) go in the integration module (decision pack 1, decision 2), so market-data gains no new dependency.
- The module's own IRI is provisional until the release batch settles it with the core's.

## Evidence

Every defined term cites a public source with its title, publisher, version and access date. `sources.csv` lists the batch's 16 new sources; the 10-Ks, CARB and EPA pages are already in the combined register. `quotes.csv` records each quotation word for word with where it sits and how it was read: passages opened on 2026-12-02 through the TinyFish fetch tool, or carried from the wave-1 research thread's read of 2026-12-01 with its `evidence.csv` row. The CME newsletter of 2026-07-14 is tier 4, supporting only.

## The files map

`migration/market-data-files.csv` holds the module's 27 rows of the files map, in the columns of the wave-1 draft: 8 migrate-generalized, 18 superseded and 1 excluded. 1.2's release history (7 rows) is excluded by the owner's card HC-3 ("Exclude, note the predecessor"), and the new change log opens by naming 1.2's release 1.1.0 and the migration map. 1.2's domain draft is excluded by card HC-2.

## Tests

`test_b33_market_data_module.py`, committed before the build, holds M-1 to M-10 (from section 6 of the module research for market data, in the project's shared research files, and the wave-1 hand-back), each shown failing on a broken copy, plus: the held terms and successors, a naming test that fails when a term is declared both here and in the core or the lane module, checks V1 to V9 in module mode, the queries, the manifest, the files map, the records, and a byte-for-byte rerun of `build_candidate.py`.
