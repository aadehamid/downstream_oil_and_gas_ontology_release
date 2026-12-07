# Market Data and Commercial Risk

Use this note to trace the earlier domain proposal to the 1.0 reference. The protected 1.2 baseline retains the proposal, the organization-specific assignments and the dated decisions. The current data domain register describes the responsibilities a deployment needs to assign. [Migration baseline](GOAL.md) · [Data domain register](DATA-DOMAIN-REGISTER.md) · [Public measurement and market evidence](research/measurement-and-market-evidence.md)

## Market Data

The Market Data module provides definitions for benchmarks, quotations, prices, spreads and assessments. It records publication and revision details where the source supports them. A deployment uses those definitions when pricing, valuing positions, benchmarking refinery margins or reporting results. Apply the source's licence and publication terms. [Market Data guide](ontology/market-data/README.md)

| Topic from the earlier proposal | How to use the current reference |
| --- | --- |
| Observations, assessed items and differentials | Use the quotation profile to identify the commodity, delivery basis and applicable period. Use the observation and issue profiles when recording an assessed value and an issued version. A location or quality differential keeps the meaning given by its publisher. [Complete observation metadata](ontology/market-data/README.md#complete-observation-metadata) |
| Benchmarks and recipes | Identify the published price basis. Use the recipe profile when the methodology defines how the inputs form a spread. The 3-2-1 examples have named legs, quantities and source definitions. [Benchmarks and recipes](ontology/market-data/README.md#benchmarks-and-recipes) |
| Forward curves and controls | Core's Setup And Manage Curves process (`DSBP-P-000288`) describes sourcing prices, constructing and validating curves, handling exceptions and publishing the official set. Maintain the actual curve points, tenor rules and construction methods in the deployment. The Market Data module guide defines the supported quotation and observation profiles. [Core graph](ontology/core/core.ttl) · [Market Data guide](ontology/market-data/README.md) |
| Stewardship and consumption | Name the team that stewards sources and published series, the team that manages licence terms, and the role that approves methods or validates results independently. Link commercial pricing, valuations and profitability measures to the series and versions they consume. [Data domain register](DATA-DOMAIN-REGISTER.md) · [KPI definitions](ontology/kpi/README.md) |

## Commercial Risk

Core and the Commercial Hydrocarbon Lifecycle describe the work of monitoring positions and exposure, measuring risk, managing limits, controlling valuations and reporting results. The deployment records books, positions, hedge relationships, limits, collateral, methodology and the control calendar that applies. Regulated swap activities also follow the rules that apply to their participant and transaction type. [Lifecycle review](batches/B58-commercial-hydrocarbon-lifecycle/README.md) · [17 CFR 23.600](https://www.ecfr.gov/current/title-17/chapter-I/part-23/subpart-J/section-23.600)

| Topic from the earlier proposal | How to use the current reference |
| --- | --- |
| Risk measures, valuation and profit and loss | Core identifies risk measurement, commodity valuation, end-of-day and end-of-month risk close, and position and profit-and-loss analysis. State what a measure uses, such as a scenario or an exposure basis, before comparing values. The deployment records model results, approved adjustments and review evidence. [Core graph](ontology/core/core.ttl) · [KPI guide](ontology/kpi/README.md) |
| Trading-counterparty credit and confirmations | Use separate responsibilities for trading credit review, limits and collateral and for confirming the terms of executed trades. Confirmed terms can inform risk records. Customer receivables credit has its own records and may provide related evidence. [Lifecycle review](batches/B58-commercial-hydrocarbon-lifecycle/README.md) · [Confirmation for covered swaps, 17 CFR 23.501](https://www.ecfr.gov/current/title-17/chapter-I/part-23/subpart-I/section-23.501) |
| Volatility, correlations and valuation inputs | Market Data can describe the source and terms of a published input. Commercial Risk records the parameter selected or constructed for an approved model and its lineage back to those inputs. Core defines separate work for managing volatility and correlation parameters (`DSBP-P-000285`) and for managing curves (`DSBP-P-000288`). [Core graph](ontology/core/core.ttl) |
| Policy, reporting and oversight | Record the applicable authority, limits and monitoring duties in the deployment. The cited swap rule requires an independent risk management unit for entities in its scope. The lifecycle source review describes the limits of that evidence. [Lifecycle source passages](batches/B58-commercial-hydrocarbon-lifecycle/source-passages.csv) |

## What the decision owner decides

Record an approval when a deployment adopts or changes a scope, steward, control boundary or reference definition. Include the owners of market-data stewardship and commercial risk controls, the interfaces for credit and confirmation records, and who selects and validates a model parameter. Use current package definitions for the reference terms and the deployment's approved arrangements for assignments. [Update guide](HOW-TO-UPDATE.md) · [Decision register](registers/decision-register.md)
