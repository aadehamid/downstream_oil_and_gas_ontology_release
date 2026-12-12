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

For a forward upgrade, add `--upgrade` to require every changed package to advance in version. For an approved rollback, compare without that flag and follow the store-specific recovery procedure. The report lists the source commits and changed packages and files. A package can have a new manifest with the same content and shape files if only its dependencies or metadata changed. Review that change with the package maintainer. If an issued version has different package bytes, stop and obtain a bundle with a new version for that package. [Semantic Versioning 2.0.0, rule 3](https://semver.org/spec/v2.0.0.html) · [DCAT 3, checksum](https://www.w3.org/TR/vocab-dcat-3/#Property:distribution_checksum)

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


## Trace the predecessor upgrade program

The [upgrade file ledger](migration/kpi-store-upgrade-files.csv) traces the
1.2 upgrade program, tool path list and tests at `ddf6b68`. The old program
merged updated tools and preserved selected local content in a Git
checkout. Its tests verified the merge, temporary worktree, local tags,
ZIP input and failure recovery. Keep those original tests with the
predecessor. Use the following checks for a 1.0 replacement.

| 1.2 upgrade behavior | Current procedure |
| --- | --- |
| Verify archive contents, reject unsafe names and compare from the shipped version | Open the approved assembled package in a separate directory. Verify the reviewed index and package files before testing it. Keep the prior selection and compare the proposed package versions with it. Preserve the checked bytes when transferring the bundle. Include the intended platform in the clean rehearsal before distributing it. [Replacement check](#check-a-replacement-bundle) · [Indexed package tests](batches/B72-release-package-inputs/test_b72_release_package_inputs.py) |
| Classify changed files as tools or local content, and merge changes | Record the differences from the delivered 1.2 source to the team's checkout. Keep this inventory with the previous bundle. For each local difference, record whether it belongs to the deployment, a proposed reference change, or the retained historical copy. Check changed fields or columns with the maintainer before bringing corresponding data or settings forward. The earlier wildcard list describes the 1.2 tool layout. [Local carry-forward](#carry-local-settings-forward-from-1-2) · [Change classification](#classify-the-change-before-editing) |
| Plan without changing the checkout and check the proposed result | Review the version plan, affected dependency pins and bundle comparison before publishing. Build the candidate separately. Run the full release and read-only checks on the proposed selection. Keep the current issued bundle available throughout. [Version and dependency plan](batches/B72-release-package-inputs/README.md#rehearse-a-version-change) |
| Resume from a tool tag or restore after a failed check | Keep the original checkout and previous verified package. Use the reviewed source commit and package index as the start of the next comparison. After a failed plan or assembly, retain the evidence and keep readers on their verified bundle. Use the approved recovery procedure if a target already changed. The old automatic merge and local upgrade tags remain part of the frozen workflow. [Store recovery](projection/ontology-stores-runbook.md#trace-the-1-2-store-runner) |

## Trace to the predecessor update guide

The protected 1.2 commit keeps the original commands and worked examples. The trace below points to the 1.0 procedures for the same tasks. Where the current tools stop at a review or rehearsal, keep the resulting evidence with the request or package. The [known open items](KNOWN-OPEN-ITEMS.md) track the deployment and release steps still to implement. [Migration baseline](GOAL.md)

| Predecessor section | Current procedure |
| --- | --- |
| The words this guide uses | Use the current module and change-type names. A preview selects exact versioned packages by index. A deployment keeps its own systems, tables and assignments. [Module guide](ontology/MODULES.md) · [Change classification](#classify-the-change-before-editing) |
| Before you change anything | Keep the starting commit, package index, local settings and forms. Start from a clean checkout. [Operator handout](HANDOUT.md) |
| Choose the way a change goes | Choose a form by the task and route company records to the deployment maintainer. [Route the request](#route-the-request) |
| Patch, minor or major | Check whether any saved answer or integration depends on the current meaning. Apply the version and approval rule. [Change classification](#classify-the-change-before-editing) |
| A correction through the loop | Record the defect and its expected result, edit the owning graph, and assemble and compare a new preview. Use the current approval process before cutting a release. [Change the owning graph](#change-the-owning-graph) |
| The release steps | Assemble the new selection, verify its exact files and replay the saved questions. The release owner approves the cut. [Package assembly](batches/B72-release-package-inputs/README.md) · [Release acceptance](GOAL.md) |
| Change a measure with the term-change form | Separate a wording change from a change in measured process, formula or population. [Route the request](#route-the-request) |
| Add a system or a table with the reference-item form | Use deployment evidence and a pack built from the same records. Route shared capabilities to the reference maintainer. [Deployment changes](#keep-deployment-changes-with-the-deployment) |
| Add a KPI with the KPI intake form | Record the process measured, defined population and evidence. Check the filled form before review. [Intake check](intake/README.md#check-a-filled-form) |
| Activate a domain with the domain activation form | Apply an accepted request to the deployment settings and regenerate its pack. [Deployment pack](intake/README.md#build-a-pack-for-a-deployment) |
| Add roles and RACI entries with the process map request | Identify the process, the role and the RACI level. Keep named assignments in the deployment. [Organization guide](ontology/organization/README.md) |
| Use AI to suggest answers (optional) | Verify suggested answers and sources with the assigned reviewer. The earlier provider commands remain in the protected release. The current proposal automation remains open. [Intake and modeling gaps](KNOWN-OPEN-ITEMS.md#intake-and-modeling-gaps) |
| Change a concept's definition | Record the supported meaning and decision, then update the owning graph and affected questions. [Change the owning graph](#change-the-owning-graph) |
| Add a concept or a property | Check existing concepts, evidence, definition and shapes for the proposed difference. [Modeling guides](best-practices/README.md) |
| The worked examples of the next five sections | Rehearse all five changes against the current ontology in memory. The exercises include shape checks and expected competency answers. [Worked ontology updates](intake/examples/updates/README.md) |
| Deprecate a term | Keep its statements and identifier, mark it deprecated and record its successor and approval. [Change classification](#classify-the-change-before-editing) |
| Change the kind of a term | Check whether the new kind changes the meaning or invalidates a dependent answer. Update the owning graph and affected tests together. [Change classification](#classify-the-change-before-editing) |
| Move catalog entries to another class | Check the domain or portfolio mapping against the deployment records. Review consequences for lookups, shapes and saved questions. [Deployment changes](#keep-deployment-changes-with-the-deployment) |
| Change the RACI | Review the process and role assignment with the deployment maintainer. Check its validity in the selected graph. [Organization guide](ontology/organization/README.md) |
| Add a controlled list to a module | Record membership, identifiers, sources and local crosswalk rules. [Controlled vocabulary guide](best-practices/controlled-vocabulary.md) |
| Add a process, a step or a business area with the process map request | Specify the kind and parent in the request. Test its placement and the relationships that depend on it. [Route the request](#route-the-request) |
| Propose a KPI with the forms it waits on | Record missing terms and dependencies as requests. Resolve them against the same package selection before submitting the measure for approval. [Check a filled form](intake/README.md#check-a-filled-form) |
| Change a process | Review its scope, hierarchy and affected flows in the owning graph. Check the corresponding trace and expected answers. [Change the owning graph](#change-the-owning-graph) |
| A new environment | Prepare a separate operator directory and deployment pack. Rehearse first against the indexed preview. [Deployment changes](#keep-deployment-changes-with-the-deployment) |
| Add a module with the new-module form | Select vocabulary, reference table or new modeling and identify existing ownership and dependencies. [Route the request](#route-the-request) |
| Draft new modelling with AI (optional) | Keep evidence and approval with any proposed terms or rules. The current intake checker verifies the request for handoff. Provider and application workflows remain open. [Intake and modeling gaps](KNOWN-OPEN-ITEMS.md#intake-and-modeling-gaps) |
| Onboard another module | Identify dependencies, record working files and package pins, and run the package shape and question checks. Deployment discovery registration is a separate task. [Module registration](ontology/MODULES.md#register-an-approved-module) · [Package dependency report](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change) |
| Add a logical model | Retain the original model export. Declare keys and mapping evidence, then replay the logical-model questions. [Logical Model guide](ontology/logical-model/README.md) |
| Keep the catalog, the regression and the projection current | Assemble the catalog and replay the questions from the same source commit. Regenerate the verified projection for that package selection. [Assembly and replay](batches/B72-release-package-inputs/README.md) · [Projection guide](projection/README.md) |
| Keep every store in step | Compare the indexed package with each dedicated test store. Test repeat load, mismatch and reset. Complete target-platform sync under the approved runbook. [Store rehearsals](projection/README.md) |
| Upgrade the tools from a newer release | Keep the original working copy and compare both selections. Reconcile the approved local settings and in-progress forms. [Carry local settings forward from 1.2](#carry-local-settings-forward-from-1-2) |
| The optional check against this release | Keep the older verified package index and compare package contents to the replacement. Save the comparison before rollout. [Check a replacement bundle](#check-a-replacement-bundle) |
| The namespace | Retain stable reference identifiers and use the deployment's own namespace for local data. Hosting decisions stay with the release owner. [Change the ontology](README.md#change-the-ontology) |
| What you can ignore | Use the package index to identify required files for each operation. Keep related receipts and preserve older packages needed for recovery. [Bundle contents](README.md#what-the-bundle-contains) |
