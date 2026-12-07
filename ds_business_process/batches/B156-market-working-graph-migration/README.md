# Market Data working graph migration

The [working Market Data graph](../../ontology/market-data/market-data.ttl) supplies the editable reference source for package assembly. The earlier Turtle graph at the protected predecessor commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` was generated from CSVs by `build_market_data.py`. Its header says “Do not edit by hand.” The earlier graph contains 1,231 triples. The frozen 1.1.0 publication contains all of them and adds 172. Neither predecessor graph contains blank nodes, so the verifier compares the RDF triples directly. [RDF 1.1 Concepts, graph comparison](https://www.w3.org/TR/rdf11-concepts/#section-graph-isomorphism)

| Frozen source | SHA-256 |
|---|---|
| `business_architecture/ontology/market-data/market-data.ttl` | `d3f10a27910c1a79d7b02a10d11e5619873dd7700206088fcfb8ef3c5a9277b6` |
| `business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl` | `6a1239a3400ac2245873d96b8e91c06db8e9298ff8ef903ef651be843469a98f` |

The [term map](../../migration/market-data-term-map.csv) and [source map](../../migration/market-data-source-map.csv) cover 127 distinct modeled terms and sources in the earlier working graph and 157 in the frozen publication. The verifier checks every applicable mapping against the neutral graph. The scope decisions retain public definitions and keep company bindings in the protected tree.

Perplexity's DSBP-DEC-0272 review assumed the earlier graph was editable source. Independent review checked the frozen header and reopened the disposition. In the follow-up on 7 December 2026, Perplexity said “FIX” and withdrew its approval. It proposed a superseded generated artifact with the exact indexed successor and approval of the exact exclusion list. Its search found a copy at a different commit. The verifier reads the pinned predecessor directly. The ledger separately traces the published graph to the rebuilt package. The next disposition needs to account for the earlier generated file, its inputs and its role in the publication build. [File ledger](../../migration/market-data-files.csv) · [Decisions](../../registers/decision-register.md) · [PROV-O, derivation and revision](https://www.w3.org/TR/prov-o/#wasRevisionOf)

The file audit resolves the published row using the verified index of the selected bundle. Run that audit with V5 against the bundle under review to obtain its path and scan results. The earlier builder, test program and six input tables have proposed archival dispositions. The generated predecessor graph still needs its file disposition. The exact exclusion list and final package selection await approval. [File migration audit](../B66-release-file-map/README.md) · [Market Data build history](../B33-market-data-module/README.md#build-the-current-package)
