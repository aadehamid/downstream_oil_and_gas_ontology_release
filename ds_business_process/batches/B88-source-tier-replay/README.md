# Review priority for cited sources

Q44b lists named sources cited by the selected packages and the review priorities recorded in Integration. It runs on the same shape-checked graphs as Q44a and Q44c. The expected results contain the sources with and without a tier assignment. The columns for tier and rank are empty when the reference has no recorded priority. The separate Q44a answer supplies a selected definition source only when a conformant decision records that choice. [Source authority guide](../../ontology/integration/authority.md) · [Query](../../regression/queries/q44b-evidence-priority.rq)

The protected predecessor's authority suite checked all 106 source entries against the five-tier policy and its published graph. DSBP-DEC-0002 changes the priority categories. DSBP-DEC-0180 distinguishes a priority assignment from a decision to adopt a source. The current replay uses the four-tier Integration policy. Complete the source-by-source trace against the protected tier table before accounting for the old authority files as migrated. [Decision register](../../registers/decision-register.md)

## Trace the archived assignments

Run the trace from a Git checkout that contains the protected predecessor. Save the CSV outside the release tree.

```sh usage=ds_business_process/batches/B88-source-tier-replay/trace_predecessor_sources.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B88-source-tier-replay/trace_predecessor_sources.py
```

The trace checks that the predecessor table and RDF record the same assignments and resource types. It prints each module migration row separately, including exclusions, and joins mapped identifiers to the saved Q44b answer. A source can stay as an example without supplying a current citation. A source with no identity mapping needs further review. Five archived source identifiers currently have no mapping in the module ledgers. Keep the four predecessor authority files pending while those identities and the scope of any retained examples are reviewed.
