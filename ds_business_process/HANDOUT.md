# Use and maintain the downstream ontology

Start with the source commit or assembled file preview that your team gave you. Keep filled forms, store settings, credentials and rehearsal output outside both directories.

## Choose where to start

| If you need to | Start here |
| --- | --- |
| Look up a process, measure or relationship | Open `viewer/index.html` or `horoi_viewer/index.html` in the assembled bundle. Check the source commit and package versions shown on the page. |
| Request a change | Open the browser form or workbook in `intake/` in the assembled bundle. Start with the offline form guide in that folder. |
| Build a preview from source | Follow [Assemble and check the preview](#assemble-and-check-the-preview). |
| Compare an updated bundle with the one you use | Follow [Check a replacement bundle](HOW-TO-UPDATE.md#check-a-replacement-bundle). |
| Carry intake settings forward from 1.2 | Follow [Carry local settings forward from 1.2](HOW-TO-UPDATE.md#carry-local-settings-forward-from-1-2). |
| Try loading a copy into a dedicated test store | Read [Rehearse a store load](#rehearse-a-store-load). |

## Assemble and check the preview

Use a clean Git checkout of the source commit, uv and Python 3.11 or later. Choose an output directory outside the checkout and set `preview` to that directory. Run the assembly, competency replay and rights check from the checkout root. Use the preview index and pass the rights checker the preview option. [Assembly and replay commands](batches/B72-release-package-inputs/README.md) · [Rights check](batches/B75-release-rights/README.md)

The assembly checks the module packages and their combined shapes and records the selected source commit in `preview-index.json`. The replay compares answers from those packages with the saved answers. If either step fails, keep the error and source commit together. Fix the cause and assemble again from a clean commit.

Build both viewers and the intake pack with the same marked index and the preview option. Build the skills and projection only if the rehearsal or inspection you are running needs them. [Viewer builds](batches/B69-offline-viewer/README.md) · [Intake build](intake/README.md) · [Skill staging](batches/B71-skill-bundle/README.md) · [Projection prerequisites](projection/README.md)

This step is done when the assembly, replay and rights check pass and each viewer and form pack you built verifies against the same index.

## Request an ontology change

Open the form that matches your request. Use the terms and identifiers offered by the form. For deployment choices, build the pack with that deployment’s Turtle file and supply the same file when checking its answers. If the form offers a missing-item option, use it and explain what you need. If a required choice is missing and the form offers no such option, record the requirement with the maintainer. Include the source for the proposed meaning and an example the reviewer can check. Keep any deployment records or internal evidence with the request in the deployment's own workspace. [Offline form guide](intake/how-to-use-the-form.html) · [Build a deployment pack](intake/README.md#build-a-pack-for-a-deployment)

Run the answer checker from the source checkout. Pass the assembled bundle as `--source` and supply the package index, intake pack and answer file. Pass `--preview` for a preview index. Use `--form` to specify an Excel workbook form other than KPI intake. A result of 0 means the form is complete and signed. A result of 1 means the request needs work. A result of 2 means the checker could not read or verify its inputs. Save the report with the form and send both to your ontology maintainer. [Answer check and worked examples](intake/README.md#check-a-filled-form)

For an accepted change, use the module guide to find the owning graph. Record the expected result and the question that checks it before editing. Record the evidence and the decision that authorizes the change. Update the working manifest of a changed non-Core module, then assemble from the changed commit. Run the affected checks, rights check and saved package questions, and submit the change for review. [Module guide](ontology/MODULES.md) · [Modeling guides](best-practices/README.md) · [Release checks](validation/README.md) · [Update guide](HOW-TO-UPDATE.md)

This step is done when the request and its check report are saved. For an accepted change, the maintainer also records the review and validation results against the changed commit.

## Rehearse a store load

Use one verified package selection throughout. Start from the clean checkout that matches the package index. Keep each rehearsal's evidence in its own directory outside the checkout and bundle.

1. Rehearse the RDF load in a fresh in-memory Fuseki dataset. The command checks the first load, repeat load, dataset contents and saved Core answer. It resets the dataset and verifies that it is empty. Save the step reports and server log. [Fuseki procedure](projection/README.md#rehearse-the-release-in-fuseki)
2. Build the file-only projection from the same package index. Keep its output directory and receipt for the Neo4j rehearsal. [Projection build](projection/README.md#build-the-projection-from-the-verified-package-selection)
3. Rehearse the Neo4j load and copy with two fresh test servers. Use the pinned Fuseki jar to compare saved walks before the resets. Save the rehearsal receipt and both walk reports. Confirm that both databases are empty after reset. [Neo4j procedure](projection/README.md#rehearse-the-projection-in-disposable-neo4j-databases)
4. Rehearse the Databricks row encoding offline with the same package index. Save the local result with the other rehearsal reports. [Databricks offline procedure](projection/README.md#rehearse-databricks-row-encoding-offline)

For an already running local Fuseki dataset, verify its URL and reserve it for this operation before any write. A reset drops the matching named graphs. Get authorization for that dataset and stop other writers before reset. [Dedicated dataset instructions](projection/README.md#check-a-dedicated-local-dataset)

Obtain authorization for the selected package and target operations before rehearsing on the owner's stores. Keep the results for final publication approval. The owner runs the first live Databricks load after publication. [Approval sequence](GOAL.md#approval-sequence) [Open store procedures](KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)

## Refresh the files people use

Build and verify the viewers and intake pack from the same preview index. Keep the preview index with the bundle so a reader can identify the source and package versions. Keep any existing filled forms with the pack and index that supplied them. [Viewer checks](batches/B69-offline-viewer/README.md) · [Form pack verification](intake/README.md#build-the-offline-forms)

## Trace to the predecessor handout

The predecessor handout describes the original installation and runner. The 1.0 procedures use an indexed package and separate preview, request and store checks. Use the released instructions for the package you are operating. The older commands and examples remain at the protected predecessor commit. [Migration baseline](GOAL.md)

| Predecessor section | Current procedure |
| --- | --- |
| Start here | Choose the procedure for the package or task you have. [Choose where to start](#choose-where-to-start) |
| What is inside the release | Verify the index and locate the included views, forms, scripts and records. [Bundle contents](README.md#what-the-bundle-contains) |
| The conventions | Start the working commands in the source checkout. Keep operator files and inputs outside the checkout and package. [Preview prerequisites](#assemble-and-check-the-preview) |
| 1. Set up the machine, once | Install the Python and Git prerequisites for the preview, then follow the separate Java and database prerequisites for a rehearsal. [Projection and store prerequisites](projection/README.md) |
| 2. Load the stores for the first time | Rehearse the load with disposable stores. Target-environment access and the first Databricks load belong to the release owner's approved procedure. [Rehearse a store load](#rehearse-a-store-load) |
| 3. Make an everyday change with a form | Choose a form, verify its package and settings, and save the checked request. [Request an ontology change](#request-an-ontology-change) |
| 4. Add a module | Check which module owns the meaning before using the new-module form. [Route the request](HOW-TO-UPDATE.md#route-the-request) |
| 5. Let an AI help | Treat drafted answers as proposals and check the evidence, requested meaning and authority through the intake review. The deployment-specific provider and proposal automation still need migration. [Intake and modeling gaps](KNOWN-OPEN-ITEMS.md#intake-and-modeling-gaps) |
| 6. Check the release and recover | Verify a replacement bundle on its own. Retain the earlier verified bundle and compare both selections before changing what users receive. [Check a replacement bundle](HOW-TO-UPDATE.md#check-a-replacement-bundle) |
| 7. Replace what a store holds, or reset every store | Use the dedicated local Fuseki procedure to compare and replace a named dataset. Follow the scoped reset and discard the test stores when the rehearsal ends. The target reset and recovery procedure needs its own verification. [Replace a dedicated dataset](projection/README.md#replace-a-release-in-the-dedicated-fuseki-dataset) · [Open store procedures](KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps) |
| 8. Upgrade the tools from a newer release | Retain the earlier checkout and reconcile changed deployment settings and requests with the new pack. [Carry local settings forward from 1.2](HOW-TO-UPDATE.md#carry-local-settings-forward-from-1-2) |
| 9. Refresh what people use | Verify that the viewers and intake pack use the same preview index. [Refresh the files people use](#refresh-the-files-people-use) |
