# market-data: benchmarks and price definitions

Use Market Data to identify a published benchmark, distinguish price bases, and describe the recipes behind published crack spreads. The module also defines the metadata for an assessment and its publisher-issued versions. Licensed price values stay in the source systems. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/market-data`, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names three dependencies: core, kpi and party. Its manifest lists the competency queries for questions 31, 34, 82, 83, 84 and 85. The [regression cases](../../regression/cases.json) also use the module for other questions.

## Source files and checks

| File | What |
| --- | --- |
| [market-data.ttl](market-data.ttl) | The Market Data graph. Defines benchmarks, price bases, prices, recipes and assessment metadata. |
| [market-data-shapes.ttl](market-data-shapes.ttl) | The Market Data shapes. Checks spot and physical cash assessment locations, location hierarchy, recipe legs and ratios, and observations. The issued-version shape also runs when the graph uses its class or a property that triggers it. |
| [manifest.json](manifest.json) | The manifest. Records working dependencies and file hashes. |
| README.md | This page. The HTML builder makes README.html from it. |

Outside this folder, the [Combined source register](../../registers/sources.csv) lists the citations used by Market Data and identifies the batch or module that registered each source. The [Regression fixtures and tests](../../batches/B33-market-data-module/) exercise valid and invalid observations, correction links and publication cutoffs.

Run the [file-only preview rehearsal](../../batches/B72-release-package-inputs/README.md) from a clean source commit. The package regression replays Q74 with the synthetic fixture. For validation, supply the Market Data vocabulary and the graphs that define the referenced terms alongside the records. The shapes use their class and subclass statements to target prices and verify observation references.

## Observation and issue types in projection

A market observation points to a market price or price spread. Both fall under the market price definition class. The shape still requires one of the two specific types. An issued assessment points to a provider's price variant and can point to an external value record. Each link has its own range. The shapes check the identifiers without requiring the provider to declare RDF types (DSBP-DEC-0185). [RDFS range](https://www.w3.org/TR/rdf-schema/#ch_range)

## Benchmarks and recipes

Market price definitions describe the commodity and applicable location or contract in text. The graph can record a price basis, and every Benchmark needs one. A spot price or a physical cash assessment needs one pricing location. A daily futures settlement price carries no pricing location. A complete observation uses the quotation profile below for its commodity, specification and applicable terms. The price basis distinguishes spot, physical cash assessment, daily futures settlement, derived fixed, rack, bulk and dealer tank wagon prices. The `priceOf` and `seriesOf` relations point to measure definitions from the KPI module. Link a price to a measure only when the method establishes that the price fits the measure's timing, commodity and aggregation scope. The OPIS Wolverine cash prices fit the prompt-delivery product spot measure. [Market Data graph](market-data.ttl) · [Market Data shapes](market-data-shapes.ttl)

A pricing location belongs to one scheme. It is a top concept or has one broader location in that scheme. The location hierarchy has no cycles. [Decision DSBP-DEC-0196](../../registers/decision-register.md)

At Mont Belvieu Enterprise, OPIS assesses normal butane and isobutane as separate physical cash prices for in-well transactions. OPIS also publishes aggregate prices that combine assessments from several locations. Use the individual definition and the delivery window specified by the source when recording an Enterprise observation. [OPIS North America NGL Market Methodology, Mont Belvieu and Spot Gas Liquids Aggregate Prices](https://www.opis.com/wp-content/uploads/2026/08/OPIS-North-America-NGL-Market-Methodology.pdf)

A benchmark series names its recipe legs. Each leg names its benchmark and the number of barrels. When a series uses a published three-part ratio, record the ratio as published and give each leg its position. The NYMEX and EIA Gulf Coast LLS series both use 3:2:1. They identify different benchmark legs and have separate series identifiers. The recipe identifies the benchmarks used in the calculation. KPI measure composition describes the measures used to build another measure. Q34b reads KPI components that point to another named measure and returns their roles. The package replay loads Core, Party and KPI for that case. [CME crack spread example](https://www.cmegroup.com/articles/2024/trading-crack-spreads.html) · [EIA Gulf Coast calculation](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php) · [Measure components query](../../regression/queries/q34b-measure-components.rq)

## Fractional crack spread recipes

Use the fractional recipe profile when the publisher specifies a split product leg. Each crude input and product output has a price definition and positive decimal barrels. Record the name the publisher uses, including any ratio in the name. Q80 retrieves the filed Martinez example, which splits the distillate share between diesel and jet fuel. [Benchmark evidence and tests](../../batches/B110-fractional-crack-recipes/README.md) · [Q80](../../regression/queries/q80-fractional-crack-recipe.rq)

## Dated crack spread blends

A composite spread names the contributing series and their decimal weights for each effective period. The weights sum to one and the periods for a composite cannot overlap. Q81 shows which weights apply on either side of a reported change in refinery capacity weights. [Composite evidence and tests](../../batches/B111-weighted-crack-series/README.md) · [Q81](../../regression/queries/q81-dated-crack-blend-weights.rq)

## Publisher quotation profiles

Q82 distinguishes Argus's US pipeline crude differentials by assessment, delivery and pricing reference. Q83 distinguishes Chicago biofuel prices by publisher, grade, delivery, price basis and the published quotation code where verified. Record a confirmed publisher assessment code as `dcterms:identifier` on the quotation profile. For a given publisher methodology edition, a code identifies one price definition. Use the source's code for the specific quote form, such as daily outright, monthly average or differential. [Argus crude profiles](../../batches/B121-argus-crude-differentials/README.md) · [Chicago biofuel profiles](../../batches/B123-chicago-biofuel-prices/README.md)

## Assessments and issue history

An observation records the market price or spread, the time it assesses, the source, unit and methodology version. Add the delivery period when the assessment specifies one. Its closed shape accepts those fields and an optional quotation profile. Keep price values and publication evidence in their separate records.

The optional issued-version profile records the publisher, price kind and evidence for one issue of that observation. Keep the assessed time distinct from the time the publisher issued the record. For an issued version, write `dcterms:issued` as `xsd:string`. Use the profile’s unzoned date or offset timestamp text. Record a correction link when the publisher's evidence identifies the earlier issue. An external identifier can point to the licensed value. The cutoff test uses six synthetic inputs with explicit observations, publishers, price kinds and cutoffs. To adapt Q74, replace its example IRIs and the tuples in its `VALUES` block. An indeterminate result means the supplied timing evidence does not safely identify the latest issue. [Issued-version instructions](../../batches/B33-market-data-module/README.md#issued-assessment-versions) · [Cutoff query](../../regression/queries/q74-issued-assessment-at-cutoff.rq)

## Complete observation metadata

Use `dsbp:CompleteMarketObservation` when the record has a delivery or contract period and an evidenced quotation profile. Link the record to that named profile. The price definition, source and methodology version must agree on both records. Reuse a profile when the terms apply to more than one observation. Record an observation-specific profile when its evidence establishes different terms. [Decision DSBP-DEC-0191](../../registers/decision-register.md)

A profile identifies the commodity and specification. A specification describes the price definition's eligibility or grade rules. Use the source's alternatives when a contract allows several streams. It records the market location, the delivery or settlement terms, or both. Keep a physical delivery instruction separate from a market location. Record a currency code when the price is monetary. For a nonmonetary quote, state that the currency does not apply. Keep the source unit on the observation. A simple differential identifies the referenced price definition. A crack spread continues to describe its recipe legs. [Market evidence and examples](../../batches/B33-market-data-module/README.md#evidence-and-expected-results-for-question-67)

The Q67 replay shows the EIA spot location, CME's contract delivery terms, ICE's settlement alternatives and the Argus marker. The EIA spot record leaves the period blank. The sparse example has no linked quotation profile. Its structured descriptor cells are blank. [Q67](../../regression/queries/q67-market-observation-terms.rq) · [Test fixture](../../batches/B33-market-data-module/fixtures/market-observation-terms.ttl)

A spread with direct input-price links must have at least two inputs. The links can pass through other price definitions, and they must stay acyclic. The input-count shape starts from a present link. Q84 checks that the named Chapter 151 spread keeps both required links even if both are removed. Price spreads carry their calculation and input definitions. For an input price with a quote basis, read the basis from the input. [Financial spread and Q84](../../batches/B124-biofuel-financial-price-definitions/README.md)

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
