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

The Fuseki rehearsal starts its own in-memory test dataset on a loopback port. It loads the selected packages, checks that a repeat load takes no action, compares the stored graphs, replays a Core question and resets the dataset. Follow the prerequisites and use a new output directory outside the checkout and bundle. [Fuseki rehearsal and expected outputs](projection/README.md#rehearse-the-release-in-fuseki)

For an already running local Fuseki dataset, use a dedicated dataset and check that its URL names the intended environment before any write. A reset drops the matching named graphs. Get authorization for that dataset and stop other writers before reset. [Dedicated dataset instructions](projection/README.md#check-a-dedicated-local-dataset)

For Neo4j, use the verified file-only output and two fresh test servers. The rehearsal records the comparison, the Core question results and the empty databases after reset. Target-environment store instructions and the remaining 1.2 tool transition are still in preparation. [Neo4j rehearsal and expected outputs](projection/README.md#rehearse-the-projection-in-disposable-neo4j-databases)

The release owner runs the first Databricks load after release approval.

## Refresh the files people use

Build and verify the viewers and intake pack from the same preview index. Keep the preview index with the bundle so a reader can identify the source and package versions. Keep any existing filled forms with the pack and index that supplied them. [Viewer checks](batches/B69-offline-viewer/README.md) · [Form pack verification](intake/README.md#build-the-offline-forms)
