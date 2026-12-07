# Market Data working graph migration

The [working Market Data graph](../../ontology/market-data/market-data.ttl) supplies the editable reference source for package assembly. The earlier Turtle graph at the protected predecessor commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` was generated from CSVs by `build_market_data.py`. Its header says “Do not edit by hand.” The earlier graph contains 1,231 triples. The frozen 1.1.0 publication contains all of them and adds 172. Neither predecessor graph contains blank nodes, so the verifier compares the RDF triples directly. [RDF 1.1 Concepts, graph comparison](https://www.w3.org/TR/rdf11-concepts/#section-graph-isomorphism)

| Frozen source | SHA-256 |
|---|---|
| `business_architecture/ontology/market-data/market-data.ttl` | `d3f10a27910c1a79d7b02a10d11e5619873dd7700206088fcfb8ef3c5a9277b6` |
| `business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl` | `6a1239a3400ac2245873d96b8e91c06db8e9298ff8ef903ef651be843469a98f` |

The [term map](../../migration/market-data-term-map.csv) and [source map](../../migration/market-data-source-map.csv) cover 127 distinct modeled terms and sources in the earlier working graph and 157 in the frozen publication. The verifier checks every applicable mapping against the neutral graph. The scope decisions retain public definitions and keep company bindings in the protected tree.

Perplexity's first review assumed the earlier graph was editable source. Independent review checked the frozen header and reopened the disposition. Perplexity then proposed superseding the generated artifact and tracing it to the indexed successor. The verifier reads the pinned predecessor directly because the search found a copy at a different commit. The file ledger records two dispositions. The earlier generated file is proposed for supersession. The frozen publication maps to the rebuilt package. Both rows point to the same indexed Market Data Turtle. [File ledger](../../migration/market-data-files.csv) · [Decisions](../../registers/decision-register.md) · [PROV-O, derivation and revision](https://www.w3.org/TR/prov-o/#wasRevisionOf)

The file audit resolves both rows using the verified index of the selected bundle. In the preview at `01e829a6bdf0a7858b7aa7f96ee700583775b27c`, both rows resolved to `releases/market-data/1.0.0-rc.3/market-data.ttl` with SHA-256 `83d7b6160d155ff0baf4a09c21dfb9c80529c0470a5ffe6c2b004d5ea7d7ab59`. The rebuilt package file passed V5. The earlier builder, test program and six input tables have separate proposed archival dispositions. The exact exclusion list and final package selection await approval. [File migration audit](../B66-release-file-map/README.md) · [Market Data build history](../B33-market-data-module/README.md#build-the-current-package)
