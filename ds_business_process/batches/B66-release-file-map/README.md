# Predecessor file migration

The inventory reads the pinned KPI Store 1.2 Git tree and the current file ledgers. It reports missing or duplicate predecessor entries, invalid dispositions, and missing or unsafe targets. Files marked as-is must match the frozen predecessor byte for byte and keep its Git file mode.

For a package target, record `releases/<module>/<artifact>` in the ledger. The builder resolves it to the exact version and bytes from the verified package index. Older ledgers that point from a versioned package to the corresponding module-local artifact use the same package resolution. Use `--inventory` to inspect partial coverage and `--preview` to audit an explicitly marked preview index.

The final file map requires full coverage and an assembled release with a verified index for the same source commit. The migration review still needs to confirm exclusion decisions and the semantic equivalence of each replacement. File existence alone does not prove that a migration preserves behavior.

A superseded row may identify a successor. The inventory verifies that successor like any other target. In final-map mode the builder checks that the migration ledgers and source-tree targets belong to the selected Git commit. A successor path is a trace of the replacement. Release approval follows the migration review.

The audit reads skill targets from the assembled bundle. The source checkout's skill receipt pins the expected paths, file bytes and Git modes, and the bundle carries its own matching copy.

The package inventory also checks the migrated release files against the source commit named by the index. It compares the ontology and shapes with the committed graphs and checks the packaged ontology's identity, dependency pins and JSON-LD. It rebuilds the collection catalog from the selected package records. A matching file hash alone does not establish that an artifact came from the declared source.

## Predecessor Core facts

The [history check](verify_core_fact_history.py) verifies the predecessor's published fact table and counts against their release manifest. It joins every fact row to one approved disposition. The optional CSV keeps the predecessor's mentions, row IDs, raw verbs and notes for the internal migration audit. Keep that CSV outside the release tree.

```sh usage=ds_business_process/batches/B66-release-file-map/verify_core_fact_history.py
python3 ds_business_process/batches/B66-release-file-map/verify_core_fact_history.py
```

The Core package includes two [reports from its neutral graph](../B72-release-package-inputs/core_reports.py). `canonical-facts.csv` gives one row for each canonical fact, including its relationship, evidence basis, evidence source IRIs and citation IRIs. `counts.json` counts concepts with a taxonomy level, the deprecated subset, canonical facts by predicate and distinct evidence sources across the facts. These are counts of the current graph. The predecessor's exact report files stay at the pinned baseline. [DCAT distributions](https://www.w3.org/TR/vocab-dcat-3/#Class:Distribution)
