# Review priority for cited sources

Q44b lists named sources cited by the loaded graphs and the tier and rank statements in those graphs. The saved Integration replay includes two sources from a synthetic fixture. It runs on the same shape-checked graphs as Q44a and Q44c. The expected results contain the sources with and without a tier assignment. A blank tier means the loaded graph has no tier triple for that source. A blank rank can also mean that a loaded tier lacks its rank triple. The source register has its own classification column. The separate Q44a answer supplies a selected definition source only when a conformant decision records that choice. [Source authority guide](../../ontology/integration/authority.md) · [Query](../../regression/queries/q44b-evidence-priority.rq)

The protected predecessor's authority suite checked the 106 assignments against its five-tier table, released Core, working module graphs and examples. DSBP-DEC-0002 changes the priority categories. DSBP-DEC-0180 distinguishes a priority assignment from a decision to adopt a source. The current replay uses the four-tier Integration policy. The trace below accounts for the archived source identities. The migration ledger records the four predecessor paths. Exclusion of the old table, generated RDF and builder still needs the owner's approval. [Decision register](../../registers/decision-register.md)

## Trace the archived assignments

Run the trace from a Git checkout that contains the protected predecessor. Save the CSV outside the release tree.

```sh usage=ds_business_process/batches/B88-source-tier-replay/trace_predecessor_sources.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B88-source-tier-replay/trace_predecessor_sources.py
```

The trace checks that the predecessor table and RDF record the same assignments and resource types. It prints each module migration row separately, including exclusions, and joins mapped identifiers to the saved Q44b answer. A source can stay as an example without supplying a current citation. The supplemental rows connect two public filings and PROV-O to the exact publications cited in Core. They also identify the GLEIF snapshot cited by the excluded company reference module and two private answers cited by archived scoped sequences. The PROV-O record keeps its separate Data Product exclusion and shows the citation and current priority recorded elsewhere in the reference. The three archived records add no citation to the reference replay. [Supplemental dispositions](source-identity-dispositions.csv)

Integration assigns both Mont Belvieu publications to the sector tier under DSBP-DEC-0196. Market Data supplies their bibliography. Neither assignment records an adopted definition source.
