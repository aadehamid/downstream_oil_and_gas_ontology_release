# Change the downstream ontology

This guide is for the people who change the downstream reference ontology after release 1.0: the reference maintainer, the deployment maintainer, the KPI maintainer and the operators who check a new bundle. Each section is one kind of change. Do its steps in order. The [operator handout](HANDOUT.md) covers first use of the release.

Before any change, start from a clean checkout and a checked file preview. Keep the starting commit and the preview index available for comparison. Keep local source extracts, filled forms, credentials and store settings outside the checkout.

## Words this guide uses

| Word | Meaning |
| --- | --- |
| Module | One part of the ontology with its own version, manifest and dependencies, such as `kpi`. [Module guide](ontology/MODULES.md) |
| Package | One version of a module: its RDF files, its shapes and a manifest that names each file's hash and the modules it depends on. A released package never changes. A change makes a new package. |
| Preview index | The file inventory and source commit of a preview, in `preview-index.json`. The assembly command writes it and selects the exact package versions that go together. An issued package uses `package-index.json`. |
| Bundle | The folder that readers use: the selected packages, the index, the offline viewers, the intake pack and the projection files. [Bundle contents](README.md#what-the-bundle-contains) |
| Deployment | One organization's use of the reference ontology. It supplies its own organization, operating rules, system installations and data bindings. |
| Change form | The intake document for one of six requests: KPI intake, process map, domain activation, term change, reference item or new module. |
| Proposal | A planned ontology change with a recorded meaning, evidence and expected result. |
| Route | The release classification of a change as patch, minor or major. This guide calls it the change class. The section "Route the request" uses the word in its everyday sense, for sending a form to its maintainer. |
| Decision owner | The person authorized to decide a question. Cite the decision record when you state that a proposal has approval. [Decision register](registers/decision-register.md) |

The [business glossary](BUSINESS-GLOSSARY.md) defines more terms of the reference model.

## Find your change

| Your change | Go to |
| --- | --- |
| A request on a change form: a KPI, a measure, a process, a role, a deployed system or table, a domain or a new module | [Route the request](#route-the-request) |
| Decide whether a change is a patch, a minor or a major | [Classify the change before editing](#classify-the-change-before-editing) |
| An edit to a term, its shapes or its competency answers | [Change the owning graph](#change-the-owning-graph) |
| A deployed table, column or view changed, or a new environment | [Keep deployment changes with the deployment](#keep-deployment-changes-with-the-deployment) |
| New viewers and an intake pack for a new preview index | [Refresh the preview](#refresh-the-preview) |
| A new bundle that replaces the one readers use | [Check a replacement bundle](#check-a-replacement-bundle) |
| Local settings and forms from a 1.2 copy | [Carry local settings forward from 1.2](#carry-local-settings-forward-from-12) |
| Any change, before you push it | [Check a change before you push](#check-a-change-before-you-push) |
| A change you want to take back before it is released | [Withdraw a change that is not released](#withdraw-a-change-that-is-not-released) |
| A section of the 1.2 update guide or upgrade program | [Trace the predecessor upgrade program](#trace-the-predecessor-upgrade-program) and [Trace to the predecessor update guide](#trace-to-the-predecessor-update-guide) |

## Route the request

Each request starts on a change form. The table gives the form for each change.

| Change | Start with |
| --- | --- |
| Add a KPI | Use KPI intake. Identify the process the measure evaluates, the calculation and population where applicable, and its source. List processes that use the result separately. |
| Change a measure | Use Term change for its name, definition, aliases or processes it informs. Send changes to the measured process, formula or population to the KPI maintainer for review. |
| Add a business area, process, step or role | Select that kind on Process map request. For a responsibility assignment, give the process, role and RACI level. Keep company assignments with the deployment. |
| Request a deployed system or table | Use Reference item with a deployment pack built from the deployment records. For a replica, enter the new table name and select its source system and source document. A derived table or view goes to a specialist. With the 1.0 reference preview, send a replica request and its source-system and source-table details to the deployment maintainer. |
| Activate a domain for a deployment | Use Domain activation. The deployment maintainer applies accepted choices to the deployment's settings and rebuilds its pack. |
| Add a vocabulary, reference table or new modeling | Use New module. Select vocabulary, reference table, or new modeling for a class, property or rule. Check whether an existing module owns the shared meaning first. |

1. Find your change in the table.
2. Fill in the change form that the table names.
3. Check the filled form with the intake checker. It validates the request and its signatures. [Check a filled form](intake/README.md#check-a-filled-form)
4. Save the checked answers with the proposal.
5. If the request is for a shared system capability or a logical concept, review it with the reference maintainer.
6. If the request holds deployment details, send them to the deployment maintainer.

You are done when the intake checker accepts the request and the maintainer who owns it has the checked answers.

The assembled pack includes KPI examples in JSON and Excel. Its process, domain and new-module examples use JSON. [Forms, answer checker and examples](intake/README.md)

## Classify the change before editing

| Change class | Examples |
| --- | --- |
| Patch | Correct a typo, clarify wording while preserving meaning, or add an example or scope note. |
| Minor | Add a concept, alias, reference or constraint the existing content already meets. |
| Major | Change what an existing term means or deprecate it. A module's first release also requires the ontology owner's approval. |

Use this test to choose the change class. Would every query, report and answer made under the old definition still be correct under the new one? If yes, the change is a patch or a minor. If no, or if you are unsure, it is a major. The table and the test come from rules 3 and 4 of the [ontology skill's release rules](../skills/ontology/references/release.md). The term-change form asks the same question in T8.

Keep existing identifiers stable. A deprecated term keeps its statements and its identifier.

1. Compare the proposed meaning with the answers and integrations that depend on the current term.
2. Choose the change class with the test, then check it against the examples in the table.
3. If the change deprecates a term, mark the term deprecated, identify its successor and record the reason.
4. Identify the decision and the approval that the change requires. The 1.0 build applies the version and deprecation policy in DSBP-DEC-0036. [Decision register](registers/decision-register.md)

You are done when the change has a class and you know which decision and approval it needs.

## Change the owning graph

Do the steps in order. Write the expected result in step 8 before you edit the graph in step 9, so that a wrong edit fails a check.

1. Find which module owns the term. [Module guide](ontology/MODULES.md)
2. Inspect the module dependencies.
3. Check references to the term in the owning graph, its dependent modules and saved competency cases.
4. Use the consistency graph to find the decisions, competency questions and files that the edit affects. [Consistency graph](validation/README.md)
5. Record the proposed meaning, its public evidence and the decision that authorizes the change. [Decision register](registers/decision-register.md)
6. For a new class or property, write a definition that names the broader kind and the difference that sets it apart.
7. For a controlled list, record how terms are collected, reviewed and mapped. [Controlled vocabulary guide](best-practices/controlled-vocabulary.md)
8. Write the expected competency answer or shape result. Include a case that would fail if the change were wrong. [Competency regression guide](regression/README.md) · [Shape checks](validation/SHACL.md)
9. Update the graph and its shapes, references and migration trace where affected.
10. Regenerate the batch outputs that produce the edited graph.
11. Update each changed non-Core module's working manifest, including the ontology and shape hashes.
12. Run the package dependency report to identify the affected modules. [Package dependency report](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change)
13. Commit the changes.
14. Assemble the next preview. [Assembly and replay](batches/B72-release-package-inputs/README.md)
15. Compare its graphs and competency answers with the starting preview.
16. Run the module checks. [Release checks](validation/README.md)
17. Run the rights check with the preview index. [Rights check](batches/B75-release-rights/README.md)
18. Replay the saved questions.
19. Review any unexpected changes.
20. Run the repository checks. [Check a change before you push](#check-a-change-before-you-push)
21. Submit the pull request.

You are done when the new preview gives the expected answers, the repository checks pass and the pull request is open.

## Keep deployment changes with the deployment

A deployment keeps its own systems, tables and assignments. Propose a reference ontology change only if the shared meaning or reference contract also changes. [Logical Model](ontology/logical-model/README.md) · [Technical Graph](ontology/technical-graph/README.md)

When a deployed table, column or view changes:

1. Resolve the impact in that deployment's logical or technical mapping.
2. If the shared meaning or reference contract also changes, start a request. [Route the request](#route-the-request)
3. Keep the original extract and the mapping evidence with the deployment.

You are done when the correction can be reproduced from the extract and mapping evidence kept with the deployment.

Target-environment loads require the approved operating instructions. These steps prepare a rehearsal only. To prepare a new environment:

1. Keep its settings and data in that environment's operator directory.
2. Use the verified preview packages for a rehearsal.
3. Build the form pack from the same verified reference index and the deployment records. [Build a deployment pack](intake/README.md#build-a-pack-for-a-deployment)
4. Check filled requests with the same deployment Turtle file.
5. Rehearse the projection and the stores. The working preview has instructions for file-only projection and local Neo4j and Fuseki rehearsals. [Projection and Fuseki procedures](projection/README.md)

You are done when the rehearsal used only the verified preview packages and the environment's operator directory.

## Refresh the preview

The issued release build and target-environment runbook are pending. The release owner runs the first Databricks load after release approval.

1. Build the viewers against the new preview index.
2. Verify the viewers. [Viewer build and verification](batches/B69-offline-viewer/README.md)
3. Build the intake pack against the new preview index.
4. Verify the intake pack. [Intake build and verification](intake/README.md)
5. Keep the earlier index with forms already in progress.

You are done when the viewers and the intake pack pass verification against the new index, and forms in progress still have their earlier index.

## Check a replacement bundle

Use this section when a new bundle replaces the one readers use. Keep the previous bundle and its package index available until every check passes. If a check fails, readers keep the previous verified bundle.

You need Git, Python 3.11 or later and uv. The commands need access to the package registry or a uv cache with the pinned dependencies.

1. Open the replacement in a separate directory.
2. Keep local settings, filled forms and deployment graphs in the operator directory.
3. Finish open requests with their original forms and index, or enter them on the replacement pack and check them again.
4. If a deployment has its own ontology edits, record those edits and review them against the replacement reference graph before carrying them forward.
5. Start from a clean Git checkout for the proposed bundle's source commit.
6. Set `previous` and `proposed` to the two assembled bundle directories. Use the package index that arrived with each bundle.
7. Compare the bundles. For a forward upgrade, add `--upgrade` to require every changed package to advance in version. For an approved rollback, compare without that flag and follow the store-specific recovery procedure.

```sh usage=ds_business_process/batches/B72-release-package-inputs/compare_bundles.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B72-release-package-inputs/compare_bundles.py \
  --previous "$previous" --proposed "$proposed"
```

8. Compare the reported index hashes with the reviewed values supplied with those bundles.
9. Read the report. It lists the source commits and changed packages and files.
10. If a package has a new manifest with the same content and shape files, only its dependencies or metadata changed. Review that change with the package maintainer.
11. If an issued version has different package bytes, stop. Obtain a bundle with a new version for that package. [Semantic Versioning 2.0.0, rule 3](https://semver.org/spec/v2.0.0.html) · [DCAT 3, checksum](https://www.w3.org/TR/vocab-dcat-3/#Property:distribution_checksum)
12. Set `index` to `$proposed/package-index.json`. For a rehearsal with two complete marked previews, use `$proposed/preview-index.json` and add `--preview` to the comparison and all three checks.
13. Run the rights check.

```sh usage=ds_business_process/batches/B75-release-rights/check_rights.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B75-release-rights/check_rights.py \
  --source "$proposed" --index "$index"
```

14. Run the combined SHACL check.

```sh usage=ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py \
  --release-tree "$proposed" --index "$index"
```

15. Run the question check.

```sh usage=ds_business_process/batches/B72-release-package-inputs/replay_questions.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py \
  --release-tree "$proposed" --index "$index"
```

16. If a check fails, keep the failed report with the proposed index and stop here.
17. Verify the viewer and intake files for the proposed index. [Viewer verification](batches/B69-offline-viewer/README.md) · [Intake verification](intake/README.md#build-the-offline-forms)
18. Provide the verified viewer and intake files to readers.

You are done when the three checks pass and readers have viewer and intake files verified for the proposed index.

Store replacement and recovery require their own target-environment instructions. This procedure compares bundles built with the 1.0 package index. For a move from 1.2, follow [Carry local settings forward from 1.2](#carry-local-settings-forward-from-12).

## Carry local settings forward from 1.2

Keep your 1.2 checkout and its last working bundle available. Record the source commit and the changes your team made since it received the release. Keep working forms with their original tool version and settings. Use a separate directory for the new reference bundle and a separate operator directory for local settings and records.

1. Review your changes to the old `kpi-intake/settings.toml` against the shipped 1.2 file.
2. Copy the 1.0 [settings template](intake/settings.toml) to your operator directory.
3. Apply the local changes that still belong in the forms, such as a display title for the `architect` role. Keep the 1.0 role ID.
4. For each changed pick list, match the old choice to a current term before using its label or identifier.
5. Review changes to questions and routing with the reference maintainer.
6. Review any local graph edits using the [module guide](ontology/MODULES.md) and the [migration evidence](batches/B66-release-file-map/README.md).
7. Record a source and decision for each edit you carry forward.
8. Put deployed systems, tables and assignments in deployment records.
9. Send changes to shared meaning through the owning graph. [Change the owning graph](#change-the-owning-graph)
10. Build the new forms with `--settings` pointing to your settings file. If you use deployment records, also pass `--deployment` with the deployment Turtle file. [Build and check a customized pack](intake/README.md#change-the-form)
11. Verify the new pack with the same inputs.
12. Check a signed practice request.
13. Confirm that the browser and workbook show the intended roles and choices.
14. Keep the two packs until the requests opened on 1.2 have been checked there or entered and signed again on 1.0.
15. Refresh the shared intake folder after the new pack passes verification. [Shared intake folders](intake/README.md#set-up-a-shared-intake-folder)

You are done when the new pack passes verification with your settings, and every request opened on 1.2 is either checked there or signed again on 1.0.

The 1.2 upgrade command applies to newer versions of the 1.2 tool layout. Use the new directory to bring the approved changes forward into the 1.0 layout. Review store settings with the deployment maintainer before switching any connection.

## Check a change before you push

Run these checks for every change, after the steps of its own section. The pre-push hook and CI pick the same check script by the files the change touches (`scripts/lane.sh`).

1. If you changed a document of the build, run `python3 ds_business_process/validation/dsbp_graph.py check`. It must print `dsbp_graph: the sources agree`. [Consistency graph](validation/README.md)
2. If every file the change touches is under `ds_business_process/`, run `scripts/check-dsbp.sh`. A file straight in `ds_business_process/batches/`, such as `ds_business_process/batches/frozen.sha256`, or a pytest setting file such as a `conftest.py` makes the change take the full check in step 3 instead.
3. For any other change, run `scripts/check.sh`. It runs every test and ends with `all checks passed`.
4. Confirm that the decision register holds the decision that authorizes the change. A decision counts when it quotes the decision owner or an authorized stand-in. A merge alone decides nothing. [Decision register](registers/decision-register.md)
5. If the change gives a package a new version, record its dependency pins and changes in the preview changelog record. [Rehearse a version change](batches/B72-release-package-inputs/README.md#rehearse-a-version-change)

You are done when the check script ends without a failure and the decision register cites the decision for the change.

## Withdraw a change that is not released

Issued packages keep their bytes. Use this section only for a change that is in no issued bundle. To take back an issued change, issue a new version, or follow an approved rollback in [Check a replacement bundle](#check-a-replacement-bundle) without `--upgrade`.

If the pull request is still open:

1. Close the pull request.
2. Keep the checked answers and evidence with the request.

You are done when the pull request is closed and the request keeps its evidence.

If the pull request has merged, a revert changes files that later batches may build on. `ds_business_process/batches/frozen.sha256` holds the SHA-256 of each frozen batch's files. `python ds_business_process/batches/batch_suite.py freeze` writes it, after a batch has merged and the full check has passed. Change it only with that command. A frozen batch counts as changed when one of its files, a file it reads or a batch before it changes. The scoped check then runs that batch's test again.

1. Open a pull request that reverts the merged change.
2. Run `python ds_business_process/batches/batch_suite.py status`. It lists which frozen batches have changed since the freeze.
3. If the change added a decision, ask the decision owner whether the decision itself is withdrawn. A decision counts only when it quotes the decision owner or an authorized stand-in.
4. Run the checks. [Check a change before you push](#check-a-change-before-you-push)
5. If a preview was assembled with the change, assemble a new preview and compare it with the starting preview. [Change the owning graph](#change-the-owning-graph)
6. Keep readers on the previous verified bundle until the new preview passes its checks.

You are done when the revert has merged, its checks pass and readers use a verified bundle without the change.

## Trace the predecessor upgrade program

The upgrade file ledger in the migration records, which stay with the
release owner ([why](README.md#change-the-ontology)), traces the
1.2 upgrade program, tool path list and tests at `ddf6b68`. The old program
merged updated tools and preserved selected local content in a Git
checkout. Its tests verified the merge, temporary worktree, local tags,
ZIP input and failure recovery. Keep those original tests with the
predecessor. Use the following checks for a 1.0 replacement.

| 1.2 upgrade behavior | Current procedure |
| --- | --- |
| Verify archive contents, reject unsafe names and compare from the shipped version | Open the approved assembled package in a separate directory. Verify the reviewed index and package files before testing it. Keep the prior selection and compare the proposed package versions with it. Preserve the checked bytes when transferring the bundle. Include the intended platform in the clean rehearsal before distributing it. [Replacement check](#check-a-replacement-bundle) · [Indexed package tests](batches/B72-release-package-inputs/test_b72_release_package_inputs.py) |
| Classify changed files as tools or local content, and merge changes | Record the differences from the delivered 1.2 source to the team's checkout. Keep this inventory with the previous bundle. For each local difference, record whether it belongs to the deployment, a proposed reference change, or the retained historical copy. Check changed fields or columns with the maintainer before bringing corresponding data or settings forward. The earlier wildcard list describes the 1.2 tool layout. [Local carry-forward](#carry-local-settings-forward-from-12) · [Change classification](#classify-the-change-before-editing) |
| Plan without changing the checkout and check the proposed result | Review the version plan, affected dependency pins and bundle comparison before publishing. Build the candidate separately. Run the full release and read-only checks on the proposed selection. Keep the current issued bundle available throughout. [Version and dependency plan](batches/B72-release-package-inputs/README.md#rehearse-a-version-change) |
| Resume from a tool tag or restore after a failed check | Keep the original checkout and previous verified package. Use the reviewed source commit and package index as the start of the next comparison. After a failed plan or assembly, retain the evidence and keep readers on their verified bundle. Use the approved recovery procedure if a target already changed. The old automatic merge and local upgrade tags remain part of the frozen workflow. [Store recovery](projection/ontology-stores-runbook.md#trace-the-12-store-runner) |

## Trace to the predecessor update guide

The protected 1.2 commit keeps the original commands and worked examples. The trace below points to the 1.0 procedures for the same tasks. Where the current tools stop at a review or rehearsal, keep the resulting evidence with the request or package. The [known open items](KNOWN-OPEN-ITEMS.md) track the deployment and release steps still to implement. [Migration baseline](GOAL.md)

| Predecessor section | Current procedure |
| --- | --- |
| The words this guide uses | Use the current module and change-type names. A preview selects exact versioned packages by index. A deployment keeps its own systems, tables and assignments. [Words this guide uses](#words-this-guide-uses) · [Module guide](ontology/MODULES.md) · [Change classification](#classify-the-change-before-editing) |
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
| Upgrade the tools from a newer release | Keep the original working copy and compare both selections. Reconcile the approved local settings and in-progress forms. [Carry local settings forward from 1.2](#carry-local-settings-forward-from-12) |
| The optional check against this release | Keep the older verified package index and compare package contents to the replacement. Save the comparison before rollout. [Check a replacement bundle](#check-a-replacement-bundle) |
| The namespace | Retain stable reference identifiers and use the deployment's own namespace for local data. Hosting decisions stay with the release owner. [Change the ontology](README.md#change-the-ontology) |
| What you can ignore | Use the package index to identify required files for each operation. Keep related receipts and preserve older packages needed for recovery. [Bundle contents](README.md#what-the-bundle-contains) |
