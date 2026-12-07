# Data domain register

Use this register to decide where a downstream data definition belongs and which records it references. The domains describe responsibilities for data. The process tree describes work, and each deployment assigns that work to its teams and systems. The protected 1.2 baseline retains the earlier domain register and its dated decisions. [Business glossary](BUSINESS-GLOSSARY.md) · [Process and module guide](ontology/MODULES.md) · [Migration baseline](GOAL.md)

See how the predecessor proposal maps to current definitions and deployment responsibilities. [Market Data and Commercial Risk](MARKET-DATA-AND-COMMERCIAL-RISK.md)

## Evidence rule

Use legislation and regulator definitions for claims about their scope. Use publisher specifications for the meaning, timing and use of a published market series. Use issuer filings or public agreements to establish that a commercial arrangement exists, and check independent operators before generalizing it. Use cross-industry sources for the part of the model they substantiate. The model's domain assignments and each deployment's stewardship decisions need their own record. [Source register](registers/sources.md) · [Decision register](registers/decision-register.md)

## Domains

| Domain | Responsibility | How the current reference represents it |
| --- | --- | --- |
| Customer | Party identity, customer-facing roles, customer accounts and dated account classifications. Treat brand, contract, geography, product, delivery and purchase purpose as distinct facets where evidence supports them. | Party covers the reusable roles, accounts and classifications. A dated class can use evidence of qualifying purchases. Determine an individual transaction's purpose from its own records. [Party guide](ontology/party/README.md) · [Decisions DSBP-DEC-0279 and DSBP-DEC-0282](registers/decision-register.md) |
| Commercial Pricing & Price Realization | Offered, contracted, adjusted and realized prices. Include feedstock and purchased-product prices, product and quality premiums, regional and logistics differentials, tariff components, customer terms, incentives, promotions, rebates and price-list governance where they affect commercial pricing. | The value streams locate commercial pricing activities. A deployment defines its price schedules, rules and data products. Distinguish a quoted or invoiced unit price, a settlement price and an aggregate realized price. [Commercial lifecycle](ontology/value-stream/README.md) · [Data Product guide](ontology/data-product/README.md) |
| Market Data | Benchmark and quotation definitions, source observations, location and delivery basis, assessment methods, publication and revision times, rights, and reusable curve inputs and construction metadata. | Market Data represents sourced prices, spreads, definitions and observation metadata. Use the supported profile for these records. A forward curve or volatility series needs its own source, method and permitted use. [Market Data guide](ontology/market-data/README.md) |
| Commercial Risk | Commercial positions and exposures, hedges, limits, trading-counterparty credit, and the parameters and methods used in risk measurements. | Core and the commercial lifecycle define the work. A deployment owns its books, exposures, parameters, controls and results. A risk record can refer to trade, collateral and market data records from other domains. [Commercial lifecycle review](batches/B58-commercial-hydrocarbon-lifecycle/README.md) |

Measure definitions cover benchmark margin indicators and margin capture where the population, grain and calculation basis are defined. Link market inputs through the applicable definition. The consuming platform holds observed values. [KPI guide](ontology/kpi/README.md) · [Market Data guide](ontology/market-data/README.md)

## Boundary rules

1. Use an agreement, an eligibility record or the specific quote to connect a customer account to pricing. A customer class can inform eligibility. The applicable terms establish which price or formula applies. Sales can also use a quote at the time of sale. [Filing evidence](batches/B159-domain-register-evidence/README.md)
2. Record a company's offered or realized price in Commercial Pricing and refer to the publisher's series or observation when it supplies an input. Keep the commodity, location, method, issue time and use rights with Market Data. Even when the same volatility value appears in both domains, distinguish the published observation from a parameter selected or calibrated for a risk calculation. [Market Data guide](ontology/market-data/README.md) · [Risk Management Program for covered swap participants, 17 CFR 23.600(c)(4)](https://www.ecfr.gov/current/title-17/chapter-I/part-23/subpart-J/section-23.600)
3. A commercial price or trade can create an exposure. Commercial Risk measures and controls the exposure. Keep trade confirmation and customer receivables credit distinct from trading-counterparty credit. Share the relevant confirmed terms or credit records with risk when needed. [Commercial lifecycle review and sources](batches/B58-commercial-hydrocarbon-lifecycle/README.md)
4. Determine the role a counterparty plays from the agreement and transaction. An exchange or matching purchase and sale can serve a different purpose from a customer sale. The same party can act as a supplier, customer or trading counterparty in different transactions. Use the applicable accounting policy when identifying sales and receivables. [Party roles and agreements](ontology/party/README.md)
5. Determine who sets posted pump prices from the site's operating and commercial agreements. For example, a fuel supplier can retain pricing control at a site run by an independent commission agent. Independently operated sites can have different pricing arrangements. [Filing evidence](batches/B159-domain-register-evidence/README.md)
6. Preserve when a commercial price applies and when it was recorded or corrected where the deployment needs both times. Market observation time and publication time answer different questions. Use the relevant fields for the record being described. [Market observation and issue times](ontology/market-data/README.md#observation-and-issue-types-in-projection)

## Deployment checks

- Check pricing data-product assignments, including master price schedules and rack price feeds, against the sources, agreements and consumers in that deployment.
- Define the market-data steward, licence controls and independent validation responsibilities. Assign Commercial Risk controls and account-credit responsibilities under the relevant rules and local governance.
- Before comparing utilization or regional per-barrel margins, record the capacity basis, numerator, denominator and aggregation period for each measure. Use the definitions provided for the selected packages. [KPI guide](ontology/kpi/README.md)
- Add or change packages through the approved change process. The earlier proposals for classification schemes and organization-specific ownership remain in the protected source and decisions. [Update guide](HOW-TO-UPDATE.md) · [Migration baseline](GOAL.md)
