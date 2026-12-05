# Market Data

Use Market Data to identify a published benchmark, distinguish price bases, and describe the recipes behind published crack spreads. The module also defines the metadata for an assessment and its publisher-issued versions. Licensed price values stay in the source systems.

## Benchmarks and recipes

A market price definition identifies a price basis and the applicable commodity, location or contract. A spot price needs one pricing location. The price basis can distinguish spot, daily futures settlement, rack, bulk and dealer tank wagon prices. Link a price to a KPI measure only when the measure covers its price basis, commodity and aggregation scope. [Market Data graph](market-data.ttl) · [Market Data shapes](market-data-shapes.ttl)

A benchmark series names its recipe legs. Each leg names its benchmark and the number of barrels. When a series uses a published three-part ratio, record the ratio as published and give each leg its position. The NYMEX and EIA Gulf Coast LLS series both use 3:2:1. They identify different benchmark legs and have separate series identifiers. The recipe identifies the benchmarks used in the calculation. Measure composition separately records the measures used to build another measure. [CME crack spread example](https://www.cmegroup.com/articles/2024/trading-crack-spreads.html) · [EIA Gulf Coast calculation](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php) · [Measure components query](../../regression/queries/q34b-measure-components.rq)

## Assessments and issue history

An observation records the market price or spread, the time it assesses, the source, unit and methodology version. Add the delivery period when the assessment specifies one. The observation contains no issued price value.

An issued version records the publisher, price kind and evidence for one issue of that observation. Keep the assessed time distinct from the time the publisher issued the record. Record a correction link when the publisher's evidence identifies the earlier issue. An external identifier can point to the licensed value. [Issued-version instructions](../../batches/B33-market-data-module/README.md#issued-assessment-versions) · [Cutoff query](../../regression/queries/q74-issued-assessment-at-cutoff.rq)

## Source files and checks

| File | Purpose |
| --- | --- |
| [Market Data graph](market-data.ttl) | Defines benchmarks, price bases, prices, recipes and assessment metadata. |
| [Market Data shapes](market-data-shapes.ttl) | Checks spot locations, recipe legs and ratios, observations and issued versions. |
| [Manifest](manifest.json) | Records working dependencies and file hashes. |
| [Source register](../../batches/B33-market-data-module/sources.csv) | Identifies the public evidence used by this module. |
| [Regression fixtures and tests](../../batches/B33-market-data-module/) | Exercise valid and invalid observations, correction links and publication cutoffs. |

Use the [package rehearsal](../../batches/B72-release-package-inputs/README.md) to assemble the selected version and replay the competency questions.
