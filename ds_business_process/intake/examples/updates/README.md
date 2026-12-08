# Worked ontology updates

Use these five exercises to see how a proposed change affects validation and competency answers. Each exercise builds a fictional change in memory using the current ontology files. The results are for review and training. For a project change, follow the [change and approval procedure](../../../HOW-TO-UPDATE.md#change-the-owning-graph).

Run all five exercises from the source checkout or a copy of its files. Use Python and uv.

```sh run=release-copy status-only
PYTHONDONTWRITEBYTECODE=1 uv run --no-project --with pytest==9.2.0 \
  --with rdflib==7.6.0 --with pyshacl==0.40.2 --with owlrl==7.6.2 \
  --with pyyaml==6.0.3 --with openpyxl==3.1.5 python -m pytest -v -p no:cacheprovider \
  ds_business_process/batches/B83-intake-pack/test_worked_graph_updates.py
```

| Exercise | Change class in the 1.2 example | Change and expected result |
| --- | --- | --- |
| Retire a role | Organization major | Keep the role IRI and its statements. Add the deprecation and the successor link. The Organization shape rejects the live assignment until it points to the successor. The responsibility question then returns the successor for the same process. |
| Add a system kind | System major | In memory, rehearse a reference change by adding a kind to the System scheme. The loaded System shape rejects the same fictional system under the new kind until the allowed list also changes. A real change to the shared kinds requires an approved System vocabulary change. |
| Reclassify a catalog entry | Data Product major | Keep the entry IRI, title and evidence when moving it from the data product class to a deployment portfolio class. Resolve product-only links. The [training shape](portfolio-shape.ttl) checks the portfolio records. The data product question omits the reclassified entry and still returns a separate product. |
| Change responsibility | Organization minor | Stage two local roles through the process-map proposal and assign them to one Core process at different RACI levels. Validate with Organization and recover the process, roles and levels for review. Use the [signed process-map procedure](../../README.md#stage-roles-and-responsibilities-from-a-process-map-request) for a live request. |
| Add a controlled list | KPI minor | Read the two training domains from the [source table](domains.csv). Validate the measure with the KPI shapes and the [training shapes](domain-shapes.ttl). Replay the [domain question](domains.rq). A domain from another scheme fails the measure's link check. For choices that exist only in an intake pack, use [deployment activation settings](../../README.md#stage-a-domain-activation). |

The [exercise source](../../../batches/B83-intake-pack/test_worked_graph_updates.py) shows the proposed edits, shape checks and expected answers. Compare the state before and after each change. The exercises demonstrate the graph edits and their checks. For release versions, signed decisions, dependency pins and builders, use the project change procedure linked above. If a real change affects a reference module, rebuild its manifest and preview, run the affected questions and record the decision before applying the change to an approved release.
