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

## Predecessor release history

The [release history inventory](release-history.csv) identifies the earlier Core, Integration, Market Data and Technical Graph packages by path and SHA-256. It also identifies the lineage changelogs and the predecessor's archive instructions. Use the [protected 1.2 tree](https://github.com/aadehamid/downstream_oil_and_gas_ontology_release/tree/ddf6b68b614c8ae5cdaeb935fe435562bf2678d0/business_architecture/ontology/releases) to recover the exact bytes, version identifiers and original dependency pins. The 1.0 package index selects the current files for projection, regression and store loading.

Verify the history from a Git checkout that has the pinned predecessor commit.

```sh usage=ds_business_process/batches/B66-release-file-map/verify_release_history.py
python3 ds_business_process/batches/B66-release-file-map/verify_release_history.py
```

The verifier compares the protected files with their package manifests and the checked-in inventory. It reads Git objects so a working-tree copy cannot substitute for a historical file. Some historical dependency versions have their own release history. The inventory verifies the files held in these archives.

| Module and earlier versions | Changes recorded in 1.2 | Where to inspect the equivalent 1.0 capability |
| --- | --- | --- |
| Core 2.0.0–2.1.0 | Introduced business-domain code lists and planned flow fields. Added canonical facts with evidence rows and constraints over code lists and facts. | [Core graph](../../ontology/core/core.ttl), [Core shapes](../../ontology/core/core-shapes.ttl), and the predecessor fact trace above. |
| Core 2.2.0–2.4.0 | Expanded process coverage, applied APQC review and added customer onboarding. Qualified shared process names by context and recorded earlier labels. | [Core process migration map](../../migration/core-process-map.csv) and [shared-name regression](../../regression/README.md#shared-names). |
| Integration 1.0.0–2.5.0 | Brought placement, authority and consumer rules into one module. Version 2.0.0 tightened ranges and cardinalities. Later versions added source records and a rule for reading values through a bound view. | [Source authority](../../ontology/integration/authority.md) and [placement](../../ontology/integration/placement.md). Deployment-specific consumer rules belong to the company layer under DSBP-DEC-0061. |
| Logical Model 1.0.0 | Shipped a logical-model vocabulary, shapes, an exported customer model and a separate annotation layer. | [Logical Model guide](../../ontology/logical-model/README.md) and its linked synthetic model. A consuming project keeps its original export and binds its own references. |
| Market Data 1.0.0–1.1.0 | Published benchmark series and later added quoted prices and series enumerations. Some series were known only through pricing views, and two recipes lacked their component legs. | [Market Data guide](../../ontology/market-data/README.md) for the released recipe and observation profiles. Use their evidence and scope to select public series. |
| Technical Graph 1.0.0–1.1.0 | Shipped technical lineage and accountability terms. Added platform replacement links and the job or pipeline that writes a data object. | [Technical Graph guide](../../ontology/technical-graph/README.md) and its linked lineage and replacement regressions. |

The older Core fact table matches the 2.4.0 fact table byte for byte. The two releases record different counts files. Use the exact version's counts when interpreting historical figures.
