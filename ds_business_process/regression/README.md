# Competency regression

Competency questions state what the ontology must answer. The [question register](../foundations/competency-questions.md) records their scope and status. The [case register](cases.json) assigns each executable query to exactly one set of package graphs and, where needed, synthetic fixtures. It identifies which graphs must be loaded by name. A case can require the replay to check its default graph against selected packaged shapes before it runs any queries. When a case declares a local fixture namespace, the replay checks the fixture against the reference vocabulary before loading it.

Each SPARQL file in [queries](queries/) has a CSV in [answers](answers/) with the same base name. The CSV gives the expected column names and rows. The release replay compares column names and matches rows regardless of order, including duplicate counts. Keep a new or changed query, its expected answer and its case entry in the same change. Record questions that still need data or a decision in the question register.

For a violation query that should return zero rows, save its column names in the answer CSV. Give it an `empty_result_controls` entry in the same case. The full replay applies any packaged shapes to the original case. It adds the synthetic fixture to a fresh copy of the case and checks the exact rows from [control-answers](control-answers/). The fixture can deliberately break a shape. The replay then runs the same query against the original case. Zero rows show that the query found no match in that case. [SPARQL 1.1 Query Language](https://www.w3.org/TR/sparql-query/#queryDataset)

## Verify or inspect the answers

1. [Assemble the preview](../batches/B72-release-package-inputs/README.md) from a clean checkout.
2. Run the full replay from that checkout. Use its [package verification command](../batches/B72-release-package-inputs/README.md#run-the-package-questions).
3. To inspect individual results, list the registered queries. Then run one by name.

```sh usage=ds_business_process/batches/B72-release-package-inputs/replay_questions.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py --list
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py --release-tree "$preview" --index "$preview/preview-index.json" --preview --question q01a-children --limit 5
```

Inspection prints the total row count and displays up to the requested limit. It displays a term's label when the case graphs agree on one, or the IRI when the label is missing or ambiguous. Use the full replay to compare results with the saved answers. For a reviewed release, use its index and omit `--preview`. Run the replay from a clean Git checkout of the exact source commit named in that index.
