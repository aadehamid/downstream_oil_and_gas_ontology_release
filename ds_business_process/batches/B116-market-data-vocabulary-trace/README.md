# Market Data vocabulary trace

The Market Data term map records 12 inherited terms in this batch. It compares the working graph with Market Data 1.1.0 at the frozen predecessor commit.

The Series label changes from "market series and prices" to "market prices and spreads". Its current definition is "The benchmark prices, market prices and price spreads the market-data module defines." The predecessor definition named benchmark series in place of price spreads. The current Series roster has 31 members, including the two canonical crack-spread recipes. The scope includes other price-spread definitions, such as the Argus differentials in Q82, beyond the current roster. The BenchmarkKind label changes from "benchmark kind" to "benchmark kinds". Its definition and the definitions of its crude marker and product benchmark remain as recorded in the predecessor. [Current scheme membership](scheme-members.csv) · [Term map](../../migration/market-data-term-map.csv) · [Market Data graph](../../ontology/market-data/market-data.ttl) · [SKOS Reference, §4](https://www.w3.org/TR/skos-reference/#schemes)

The frozen release keeps the exact eight terms that described the deployed view, columns, filter, enumeration and price-master identifier. The reference keeps public series definitions. Catalog standards distinguish a dataset or series from a particular means of access. Perplexity checked the original W3C standards in Context request `72334ada-e8aa-475c-88c0-41474d2688fb`. [DCAT 3, Vocabulary specification](https://www.w3.org/TR/vocab-dcat-3/#vocabulary-specification) · [Expected results](expected-results.md) · [Decision register](../../registers/decision-register.md)

The owner retains final artifact and release approval.
