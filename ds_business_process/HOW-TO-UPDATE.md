# Change the downstream ontology

Use a clean checkout and a checked file preview. Keep the starting commit and preview index available for comparison. Keep local source extracts, filled forms, credentials and store settings outside the checkout. [Operator handout](HANDOUT.md)

## Route the request

| Change | Start with |
| --- | --- |
| Add a KPI | Use KPI intake. Identify the process the measure evaluates, the calculation and population where applicable, and its source. List processes that use the result separately. |
| Change a measure | Use Term change for its name, definition, aliases or processes it informs. Send changes to the measured process, formula or population to the KPI maintainer for review. |
| Add a business area, process, step or role | Select that kind on Process map request. For a responsibility assignment, give the process, role and RACI level. Keep company assignments with the deployment. |
| Request a deployed system or table | Use Reference item with a deployment pack built from the deployment records. For a replica, enter the new table name and select its source system and source document. A derived table or view goes to a specialist. With the 1.0 reference preview, send a replica request and its source-system and source-table details to the deployment maintainer. |
| Activate a domain for a deployment | Use Domain activation. The deployment maintainer applies accepted choices to the deployment's settings and rebuilds its pack. |
| Add a vocabulary, reference table or new modeling | Use New module. Select vocabulary, reference table, or new modeling for a class, property or rule. Check whether an existing module owns the shared meaning first. |

The intake checker validates the request and its signatures. Save the checked answers with the proposal. Review requests for a shared system capability or logical concept with the reference maintainer. Deployment details go to the deployment maintainer. The assembled pack includes KPI examples in JSON and Excel. Its process, domain and new-module examples use JSON. [Forms, answer checker and examples](intake/README.md)

## Classify the change before editing

| Change class | Examples |
| --- | --- |
| Patch | Correct a typo, clarify wording while preserving meaning, or add an example or scope note. |
| Minor | Add a concept, alias, reference or constraint the existing content already meets. |
| Major | Change what an existing term means or deprecate it. A module's first release also requires the ontology owner's approval. |

Compare the proposed meaning with the answers and integrations that depend on the current term. Keep existing identifiers stable. If a term is deprecated, keep its statements, mark it deprecated, identify its successor and record the reason. Identify the decision and approval required for the change. The 1.0 build applies the version and deprecation policy in DSBP-DEC-0036. [Decision register](registers/decision-register.md)

## Change the owning graph

1. Find which module owns the term and inspect the module dependencies. Check references to the term in the owning graph, its dependent modules and saved competency cases. Use the consistency graph for decisions, competency questions and files affected by the edit. [Module guide](ontology/MODULES.md) · [Consistency graph](validation/README.md)
2. Record the proposed meaning, its public evidence and the decision that authorizes the change. For a new class or property, write a definition that names the broader kind and the difference that sets it apart. For a controlled list, record how terms are collected, reviewed and mapped. [Decision register](registers/decision-register.md) · [Controlled vocabulary guide](best-practices/controlled-vocabulary.md)
3. Write the expected competency answer or shape result before editing. Include a case that would fail if the change were wrong. Update the graph and its shapes, references and migration trace where affected. [Competency regression guide](regression/README.md) · [Shape checks](validation/SHACL.md)
4. Regenerate the batch outputs that produce the edited graph. Update each changed non-Core module's working manifest, including the ontology and shape hashes. Then run the package dependency report to identify the affected modules. [Package dependency report](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change)
5. Commit the changes and assemble the next preview. Compare its graphs and competency answers with the starting preview. Run the module checks, the rights check with the preview index and the saved questions. Review any unexpected changes and run the repository checks before submitting the pull request. [Assembly and replay](batches/B72-release-package-inputs/README.md) · [Rights check](batches/B75-release-rights/README.md) · [Release checks](validation/README.md)

## Keep deployment changes with the deployment

When a deployed table, column or view changes, resolve the impact in that deployment's logical or technical mapping. Propose a reference ontology change only if the shared meaning or reference contract also changes. Keep the original extract and the mapping evidence with the deployment so the correction can be reproduced. [Logical Model](ontology/logical-model/README.md) · [Technical Graph](ontology/technical-graph/README.md)

To prepare a new environment, keep its settings and data in that environment's operator directory. Use the verified preview packages for a rehearsal. Build the form pack from the same verified reference index and the deployment records. Use the same deployment Turtle file to check filled requests. The working preview has instructions for file-only projection and local Neo4j and Fuseki rehearsals. Target-environment loads require the approved operating instructions. [Build a deployment pack](intake/README.md#build-a-pack-for-a-deployment) · [Projection and Fuseki procedures](projection/README.md)

## Refresh the preview

Build and verify the viewers and intake pack against the new preview index. Keep the earlier index with forms already in progress. The issued release build and target-environment runbook are pending. The release owner runs the first Databricks load after release approval. [Viewer build and verification](batches/B69-offline-viewer/README.md) · [Intake build and verification](intake/README.md)

## Check a replacement bundle

Keep the previous bundle and its package index available while you check the replacement. Open the replacement in a separate directory. Keep local settings, filled forms and deployment graphs in the operator directory. Finish open requests with their original forms and index, or enter them on the replacement pack and check them again. When a deployment has its own ontology edits, record those edits and review them against the replacement reference graph before carrying them forward.

Use Git, Python 3.11 or later and uv. The commands need access to the package registry or a uv cache with the pinned dependencies. From a clean Git checkout for the proposed bundle's source commit, set `previous` and `proposed` to the two assembled bundle directories. Use the package index that arrived with each bundle. Compare the reported index hashes with the reviewed values supplied with those bundles.

```sh usage=ds_business_process/batches/B72-release-package-inputs/compare_bundles.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B72-release-package-inputs/compare_bundles.py \
  --previous "$previous" --proposed "$proposed"
```

The report lists the source commits and changed packages and files. A package can have a new manifest with the same content and shape files if only its dependencies or metadata changed. Review that change with the package maintainer. If an issued version has different package bytes, stop and obtain a bundle with a new version for that package. [Semantic Versioning 2.0.0, rule 3](https://semver.org/spec/v2.0.0.html) · [DCAT 3, checksum](https://www.w3.org/TR/vocab-dcat-3/#Property:distribution_checksum)

Set `index` to `$proposed/package-index.json`. Run the rights, combined SHACL and question checks with that index. For a rehearsal with two complete marked previews, use `$proposed/preview-index.json` and add `--preview` to the comparison and all three checks.

```sh usage=ds_business_process/batches/B75-release-rights/check_rights.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B75-release-rights/check_rights.py \
  --source "$proposed" --index "$index"
```

```sh usage=ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py \
  --release-tree "$proposed" --index "$index"
```

```sh usage=ds_business_process/batches/B72-release-package-inputs/replay_questions.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py \
  --release-tree "$proposed" --index "$index"
```

After the checks pass, verify the viewer and intake files for the proposed index before providing them to readers. If a check fails, keep using the previous verified bundle for readers and keep the failed report with the proposed index. Store replacement and recovery require their own target-environment instructions. This procedure compares bundles built with the 1.0 package index. For a move from 1.2, follow [Carry local settings forward from 1.2](#carry-local-settings-forward-from-1-2). [Viewer verification](batches/B69-offline-viewer/README.md) · [Intake verification](intake/README.md#build-the-offline-forms)

## Carry local settings forward from 1.2

Keep your 1.2 checkout and its last working bundle available. Record the source commit and the changes your team made since it received the release. Keep working forms with their original tool version and settings. Use a separate directory for the new reference bundle and a separate operator directory for local settings and records.

1. Review your changes to the old `kpi-intake/settings.toml` against the shipped 1.2 file. Copy the 1.0 [settings template](intake/settings.toml) to your operator directory. Apply the local changes that still belong in the forms, such as a display title for the `architect` role. Keep the 1.0 role ID. For each changed pick list, match the old choice to a current term before using its label or identifier. Review changes to questions and routing with the reference maintainer.
2. Review any local graph edits using the [module guide](ontology/MODULES.md) and the [migration evidence](batches/B66-release-file-map/README.md). Record a source and decision for each edit you carry forward. Put deployed systems, tables and assignments in deployment records. Route changes to shared meaning through the owning graph.
3. Build the new forms with `--settings` pointing to your settings file. If you use deployment records, also pass `--deployment` with the deployment Turtle file. Verify the new pack with the same inputs. Check a signed practice request and confirm that the browser and workbook show the intended roles and choices. [Build and check a customized pack](intake/README.md#change-the-form)
4. Keep the two packs until the requests opened on 1.2 have been checked there or entered and signed again on 1.0. Refresh the shared intake folder after the new pack passes verification. [Shared intake folders](intake/README.md#set-up-a-shared-intake-folder)

The 1.2 upgrade command applies to newer versions of the 1.2 tool layout. Use the new directory to bring the approved changes forward into the 1.0 layout. Review store settings with the deployment maintainer before switching any connection.
