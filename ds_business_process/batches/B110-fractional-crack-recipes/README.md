# Crack spread recipe evidence

A crack spread is a price-based indicator of refining margin. The publisher's price definitions, quantities and method identify a particular series. The examples use the same 3:2:1 convention with different prices, product legs or aggregation.

| Published example | Recipe or reporting method |
| --- | --- |
| CME futures | Two RBOB and one ULSD against three WTI futures contracts. Convert the product quotes to barrels and divide the spread by three for a per-barrel result. [CME Trading Crack Spreads](https://www.cmegroup.com/articles/2024/trading-crack-spreads.html) |
| EIA Gulf Coast spot | Two barrels of conventional gasoline and one of ULSD against three of Light Louisiana Sweet crude. EIA uses Gulf Coast spot prices and states the conversion and per-barrel calculation. [EIA 3:2:1 Crack Spread](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php) |
| West Coast refinery benchmark | Three barrels of ANS, two barrels of gasoline, a quarter barrel of diesel and three quarters of a barrel of jet fuel. The product prices are San Francisco CARBOB, CARB diesel and jet fuel. The published name is “ANS (West Coast) 3-2-1 benchmark refining margin.” [FY2025 Form 10-K, Benchmark Refining Margins](https://www.sec.gov/Archives/edgar/data/1534504/000153450426000010/pbf-20251231.htm) |
| Regional and blended reporting spreads | Gulf Coast uses MEH, Gulf Coast CBOB and ULSD. Mid-Continent uses WTI, Chicago CBOB and ULSD. West Coast uses ANS, Los Angeles CARBOB and CARB diesel. The reporting blend's capacity weights are 42%, 40% and 18% beginning in Q2 2024. The filing says the benchmark spreads “do not reflect the market cost of RINs” for attributable products. [FY2025 Form 10-K, Refining and Marketing benchmark crack spreads](https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/0001510295-26-000009-index.htm) |

The protected predecessor distinguishes its planning series, which deduct an RVO cost under their internal methods, from the public reporting series. Apply a cost treatment only with the publisher's applicable methodology. The public examples here establish the stated price legs and reporting method. Regional weights use a separate dated composite profile. [Regional blend](../B111-weighted-crack-series/README.md)

Q80 checks the published West Coast refinery recipe using a fixture. The filing names its component markets and quantities. The fixture uses price definitions at that level of detail. Exchange instruments, individual cash assessment codes, proprietary pricing identifiers and recorded price values require separate evidence. [Q80](../../regression/queries/q80-fractional-crack-recipe.rq)

Perplexity Context request `93ec9828-3933-402a-babb-bcc45896460e` opened the exchange and refiner publications. The delegated review approved the fractional profile as the first of two increments. [Decision register](../../registers/decision-register.md) · [Expected results](expected-results.md)
