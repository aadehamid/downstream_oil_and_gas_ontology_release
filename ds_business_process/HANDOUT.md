# Use and maintain the downstream ontology

This handout is for the people who use and maintain release 1.0 of the downstream reference ontology: readers of the viewers, people who request a change, the ontology and deployment maintainers, and the release owner. It gives the steps of each task in order. Each step ends with "You are done when". Do not start the next step until that is true.

Every command block in this handout is copied from a detailed guide. The release's tests check that each block still matches its guide. The blocks come from the [assembly guide](batches/B72-release-package-inputs/README.md), the [viewer guide](batches/B69-offline-viewer/README.md), the [intake guide](intake/README.md), the [skill staging guide](batches/B71-skill-bundle/README.md), the [projection guide](projection/README.md) and the [store runbook](projection/ontology-stores-runbook.md). The [update guide](HOW-TO-UPDATE.md) holds the steps for routing a change and checking a replacement bundle. When this handout and a detailed guide seem to differ, the detailed guide is right. Tell the release owner about the difference.

**Warning: a reset deletes the data in a store.** Rehearse a load only on disposable test stores. Before you write to any other store, get the owner's authorization for that store and stop every other writer.

## Choose where to start

Find your case in the table, then follow what its row names, from its first step to its last. Take the first row that fits.

| Your case | How you know it | Follow |
| --- | --- | --- |
| Look up a process, measure or relationship | You have an assembled bundle with the folders `viewer/` and `horoi_viewer/` | Open `viewer/index.html` or `horoi_viewer/index.html` in a browser. Check the source commit and package versions that the page shows. [Viewer guide](batches/B69-offline-viewer/README.md) |
| Request a change | You have the bundle's `intake/` folder or your team's shared intake folder | [Request an ontology change](#request-an-ontology-change), steps 1 to 5. Step 1 needs the update guide from the source checkout. Steps 2 and 4 need the source checkout and the assembled bundle. If you have only the shared intake folder, choose your form from `how-to-use-the-form.html` in its `the-form` folder, and do step 3. Then move the filled form to `2-ready-for-check` for the architect to check, as the folder's `READ-ME.txt` says |
| Build a preview from source | You have a clean Git checkout of the source commit, and no assembled preview of it | [Assemble and check the preview](#assemble-and-check-the-preview) |
| Compare an updated bundle with the one you use | You received a new bundle, and you still have the bundle that you use | [Check a replacement bundle](HOW-TO-UPDATE.md#check-a-replacement-bundle) |
| Carry intake settings forward from 1.2 | Your team changed the intake settings of a 1.2 checkout | [Carry local settings forward from 1.2](HOW-TO-UPDATE.md#carry-local-settings-forward-from-1-2) |
| Try loading a copy into a test store | You have a checked preview and test servers that you may empty | [Rehearse a store load](#rehearse-a-store-load) |
| Give readers the viewers and forms of a new preview | A new preview passed every step of [Assemble and check the preview](#assemble-and-check-the-preview) | [Refresh the files people use](#refresh-the-files-people-use) |

You are done when you know which row is yours. If no row fits, ask the release owner before you run anything.

## What is inside the release

An assembled bundle holds these parts. The facts come from the bundle table of the [release overview](README.md#what-the-bundle-contains).

| Part | What it is | Do you open it? |
| --- | --- | --- |
| The packages, in `releases/` | Versioned RDF packages, shapes, module catalogs and the collection catalog. Each package manifest names its files, hashes and dependencies. | No. The commands read them |
| The index, `preview-index.json` | The file inventory and source commit of a preview. An issued package uses `package-index.json` instead. | No. You give its path to the commands |
| The viewers, in `viewer/` and `horoi_viewer/` | The two offline viewers. Horoi's licence and notice sit beside its page. | Yes. You open each `index.html` in a browser |
| The forms, in `intake/` | The browser form, the workbook, the answer schema, and the guides for users and architects | Yes. You fill the forms |
| The projection output, in `projection/offline/` | The retained inference output and its build receipt from the file-only projection run | No. It is release evidence |
| The graph design, `projection/neo4j-spec.json` | The advisory graph design generated from the selected packages and their shapes | Only to read the advisory design |
| The skills, in `skills/`, and their receipt, `migration/skills-source.json` | The reusable method, review and operator files, and the reviewed source commit, file hashes and modes of the staged skills | No. The checks compare them with the receipt |
| `APQC-NOTICE.txt` | The attribution and licence notice for the APQC process classification material | When you reuse APQC material |

The detailed guides are in the source checkout, under `ds_business_process/`.

## The conventions

- Run the commands in a POSIX shell, such as bash. On Windows, use Git Bash, as the runbook's [Prepare a Windows workstation](projection/ontology-stores-runbook.md#prepare-a-windows-workstation) says.
- Two commands start with `python3`. If your shell has no `python3`, as on a Windows workstation that gets Python through uv, write `uv run --no-project python` in place of `python3`.
- Start every command in the top folder of the clean source checkout. The commands name their scripts from there, for example `ds_business_process/intake/check_answers.py`.
- The commands use shell variables, such as `"$preview"`. Set each variable that a step names before you run its command, for example `preview=<your preview directory>`.
- Where this handout shows text in angle brackets, such as `<your preview directory>`, write your own value.
- Keep credentials, store settings, login files, filled forms and run outputs outside the source checkout and outside the assembled bundle.

## Assemble and check the preview

These steps build a file preview from the source commit and check it. No step opens a graph store.

1. Get a clean Git checkout of the source commit. Install Git, uv and Python 3.11 or later.

   You are done when the checkout has no local changes and the three programs run.

2. Choose a new output directory outside the checkout. Set `preview` to that directory. Do not create the directory. The assembly command refuses a directory that already exists.

   You are done when `preview` names a path outside the checkout where nothing exists yet.

3. Assemble the preview. The command checks the module packages and their combined shapes, and it records the source commit in `preview-index.json`.

   ```sh excerpt=ds_business_process/batches/B72-release-package-inputs/README.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/assemble_preview.py --out "$preview"
   ```

   If the command fails, keep the error with the source commit. Fix the cause, and assemble again from a clean commit into a new directory.

   You are done when the command ends without an error and `$preview/preview-index.json` exists.

4. Replay the competency questions on the preview. The replay compares the answers from the packages with the saved answers.

   ```sh excerpt=ds_business_process/batches/B72-release-package-inputs/README.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py --release-tree "$preview" --index "$preview/preview-index.json" --preview
   ```

   If the replay fails, keep the error with the source commit, fix the cause and start again at step 3.

   You are done when the replay ends without an error. To inspect one question, follow [Verify or inspect the answers](regression/README.md#verify-or-inspect-the-answers).

5. Run the rights check with the preview index and the preview option, as the [rights check guide](batches/B75-release-rights/README.md) says.

   You are done when the rights check passes.

6. Set `bundle` to the same directory as `preview`. Build the two viewers. The commands below are written for an unmarked index, `package-index.json`. For a preview, write `preview-index.json` in place of `package-index.json` in each command, and add `--preview` to each command.

   ```sh excerpt=ds_business_process/batches/B69-offline-viewer/README.md
   uv run --with rdflib python ds_business_process/batches/B69-offline-viewer/build_candidate.py \
     --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/viewer/index.html"
   ```

   ```sh excerpt=ds_business_process/batches/B69-offline-viewer/README.md
   uv run --with rdflib python ds_business_process/batches/B69-offline-viewer/build_reference.py \
     --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/horoi_viewer"
   ```

   Run each command again with `--check`. The first check compares its page. The second compares `index.html`, `build.json`, `LICENSE.txt` and `NOTICE.txt`. Neither check rewrites those files.

   You are done when both builds and both checks end without an error.

7. Build the intake pack into the bundle's `intake` folder. For a preview, write `preview-index.json` in place of `package-index.json`, and add `--preview`. The builder refuses an `intake` path that already exists, even an empty folder.

   ```sh excerpt=ds_business_process/intake/README.md
   uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/render_pack.py \
     --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/intake"
   ```

   Run the command again with `--verify`. The check compares the pack with a fresh build.

   You are done when the build and the check end without an error. [Build the offline forms](intake/README.md#build-the-offline-forms)

This task is done when the assembly, the replay and the rights check pass, and each viewer and form pack that you built verifies against the same index. This task does not stage the skills or build the projection. [Rehearse a store load](#rehearse-a-store-load) does both. A complete bundle also holds the staged skills and the projection output, as the [release overview](README.md#what-the-bundle-contains) lists.

## Request an ontology change

Steps 1 to 5 are for the person who requests the change. Steps 6 to 9 are for the ontology maintainer, after the request is accepted.

1. Find your change in the table of [Route the request](HOW-TO-UPDATE.md#route-the-request). It names the change form to use.

   You are done when you know the form's name.

2. If your request needs a deployment's choices, such as its systems or tables, build a pack for that deployment. Keep the deployment Turtle file outside the reference bundle and the source checkout. Set `deployment` to that file, `pack` to a new directory in the deployment workspace, and `preview` to the reference preview directory.

   ```sh excerpt=ds_business_process/intake/README.md
   uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 --with pyshacl==0.40.2 python ds_business_process/intake/render_pack.py \
     --source "$preview" --index "$preview/preview-index.json" --out "$pack" --preview --deployment "$deployment"
   ```

   You are done when the command ends without an error. Use this pack, and the same deployment file, in steps 3 and 4. [Build a pack for a deployment](intake/README.md#build-a-pack-for-a-deployment)

3. Open the form, as the browser form or the workbook, from the bundle's `intake/` folder, from the `the-form` folder of your team's shared intake folder, or from your deployment's pack. Fill it as the [offline form guide](intake/how-to-use-the-form.html) says. In short:

   - Follow the question prompts, and give the evidence that the form asks for.
   - If a local system, table or data product is missing, choose **Not in the list** when the form offers it. Give its name and supporting details.
   - If your request needs an earlier reference item, record that item first.
   - Save the answers as a file. Keep it in your team's agreed folder.
   - Ask the relevant owners to review the business answers. The architect checks the record before any proposed ontology change.

   You are done when every answer the form requires is filled in and the form is signed.

4. Check the filled form. Set `bundle` to the assembled bundle and `answers` to your filled form.

   ```sh excerpt=ds_business_process/intake/README.md
   uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/check_answers.py \
     --source "$bundle" --index "$bundle/package-index.json" --pack "$bundle/intake" "$answers"
   ```

   Change the command where your case needs it:

   - Always add `--report`. It saves the report beside the answer file.
   - For a preview, give its `preview-index.json` and add `--preview`.
   - For an Excel workbook of a form other than KPI intake, add `--form` and the form's identifier: `domain-activation`, `process-map-request`, `term-change`, `reference-item` or `new-module`.
   - For a deployment pack, write `--pack "$pack"` in place of `--pack "$bundle/intake"`. Give the same `--source` and `--index` that built the pack. Add `--with pyshacl==0.40.2` to the uv options and `--deployment "$deployment"` to the checker.

   Exit status 0 means the form is complete and signed. Status 1 means the request needs work: correct the form and check it again. Status 2 means the checker could not read or verify its inputs.

   You are done when the checker ends with status 0 and the report is saved. [Check a filled form](intake/README.md#check-a-filled-form)

5. Send the form and its report to your ontology maintainer.

   You are done when the maintainer has both files.

6. Find the module that owns the term. Check its dependencies and the references to the term in the owning graph, its dependent modules and the saved competency cases, as step 1 of [Change the owning graph](HOW-TO-UPDATE.md#change-the-owning-graph) says. [Module guide](ontology/MODULES.md)

   You are done when you know the owning graph and the modules that depend on it.

7. Before you edit, record the proposed meaning, its public evidence, the decision that authorizes the change, the expected answer and the question that checks it. [Update guide](HOW-TO-UPDATE.md) · [Modeling guides](best-practices/README.md)

   You are done when the expected answer includes a case that would fail if the change were wrong.

8. Edit the owning graph. Update its shapes, references and migration trace where the change affects them. Regenerate the batch outputs, and update the working manifest of each changed non-Core module. Run the package dependency report to find the affected modules. [Check the impact of a module change](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change)

   You are done when the dependency report lists every module that the change affects.

9. Commit the change. Follow [Assemble and check the preview](#assemble-and-check-the-preview) from the changed commit. Compare the graphs and answers with the starting preview. Review any unexpected change, and run the repository checks. Then submit the change for review, as step 5 of [Change the owning graph](HOW-TO-UPDATE.md#change-the-owning-graph) says. [Release checks](validation/README.md)

   You are done when the review and the check results are recorded against the changed commit.

## Rehearse a store load

These steps load one checked preview into disposable test stores, check each copy and empty the stores again. Use one package selection throughout, and keep each rehearsal's evidence in its own directory outside the checkout and the bundle. The order and the evidence to keep come from the runbook's [Rehearse in order](projection/ontology-stores-runbook.md#rehearse-in-order).

**Warning: the Neo4j and Fuseki rehearsals reset the stores that they load.** Use servers reserved for this rehearsal, and never a store that holds data you need.

1. Prepare the checkout, the bundle and the operator directory, as the runbook's [Prepare the checkout and operator workspace](projection/ontology-stores-runbook.md#prepare-the-checkout-and-operator-workspace) says. It lists the tools: Java 21 or later, the pinned ROBOT and Fuseki jars, and Neo4j with its plugins. It points to the [projection guide](projection/README.md) for the pinned versions.

   You are done when Java 21 or later, Git and uv run from the command path, the pinned jars are in the operator directory, and the checkout matches the source commit of the index.

2. Stage the skills from the reviewed commit of the maintained skills repository. Set `shared_skills_repo` to your local checkout of it, `reviewed_skills_commit` to the reviewed commit, and `skill_stage` to a new directory.

   ```sh excerpt=ds_business_process/batches/B71-skill-bundle/README.md
   python3 ds_business_process/batches/B71-skill-bundle/stage_skills.py \
     --source "$shared_skills_repo" --commit "$reviewed_skills_commit" --out "$skill_stage" --reviewed-source
   ```

   Copy the staged `skills/` tree and `migration/skills-source.json` into the bundle.

   You are done when the bundle holds both. [Skill staging](batches/B71-skill-bundle/README.md)

3. Run the projection preflight on derived inputs. The package data holds blank nodes. The projection rules fail on a blank node that is the subject or object of a statement in the package data. The derived inputs replace those blank nodes with generated identifiers. The shape files keep theirs. Set `preview` to the assembled preview. Set `authority` to the HTTPS authority for generated identifiers, such as `https://example.org` for a disposable rehearsal. Set `derived` to a new directory beside the bundle. The preflight checks the package files and the skill receipt, and it never opens a store connection.

   ```sh excerpt=ds_business_process/projection/README.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview --skolem-authority "$authority" --derived-out "$derived"
   ```

   Exit status 1 reports design findings. Status 2 reports invalid inputs, a check that could not finish, or a derived graph that fails the packaged shapes.

   You are done when the preflight ends with status 0. [Derived projection inputs](projection/README.md#derived-projection-inputs)

4. Check the rehearsal setup. Set `bundle` and `index` to the preview and its index. Set `robot` and `fuseki_jar` to the pinned jars in the operator directory. Set `plugins` to a directory that holds only the pinned APOC and n10s jars, such as the source server's plugin directory. The check refuses a directory that holds any other jar.

   ```sh excerpt=ds_business_process/projection/ontology-stores-runbook.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
       ds_business_process/batches/B72-release-package-inputs/check_store_rehearsal_setup.py \
       --release-tree "$bundle" --index "$index" --robot-jar "$robot" --fuseki-jar "$fuseki_jar" \
       --plugins "$plugins" --preview
   ```

   You are done when the command ends without an error and its JSON output is saved with the rehearsal log.

5. Build the file-only projection. Use the same `authority` as step 3. Set `output` to a new operator directory.

   ```sh excerpt=ds_business_process/projection/ontology-stores-runbook.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
       ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py \
       --release-tree "$bundle" --index "$index" --profile ds_business_process/projection/reference-profile.json \
       --skolem-authority "$authority" --robot-jar "$robot" --out "$output" --preview
   ```

   If the build fails, keep its log and use a new output directory for the retry.

   You are done when the command ends without an error. Keep the output in the directory where it ran. [Build the projection](projection/README.md#build-the-projection-from-the-verified-package-selection)

6. Rehearse the Neo4j load and copy. First follow steps 1 to 3 of [Rehearse the projection in disposable Neo4j databases](projection/README.md#rehearse-the-projection-in-disposable-neo4j-databases). They prepare two fresh, disposable servers. They install the pinned n10s and APOC jars on the source server only, and apply the source server settings before it starts. They leave both plugins off the target server, and write the two login files. The rehearsal checks the plugin versions on the source server. Set `source_env` and `target_env` to the two login files, and `neo4j_work` to a new operator directory.

   ```sh excerpt=ds_business_process/projection/ontology-stores-runbook.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
       ds_business_process/batches/B72-release-package-inputs/rehearse_neo4j.py \
       --release-tree "$bundle" --index "$index" --run "$output" --plugins "$plugins" --work "$neo4j_work" \
       --source-env "$source_env" --target-env "$target_env" --fuseki-jar "$fuseki_jar" --preview
   ```

   The command loads the source, copies it to the target, compares the two graph hashes, and then deletes the rehearsal data from both databases.

   You are done when the command ends without an error, and `rehearsal.json`, the projection reports, `neo4j-source-check.json` and `neo4j-copy-check.json` are kept in `$neo4j_work`. Step 9 needs the two check files. Then dispose of both test servers.

7. Rehearse the Fuseki load and reset. Set `fuseki_work` to a new operator directory. The command starts and stops its own in-memory dataset.

   ```sh excerpt=ds_business_process/projection/ontology-stores-runbook.md
   uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
       ds_business_process/batches/B72-release-package-inputs/rehearse_fuseki.py \
       --release-tree "$bundle" --index "$index" --jar "$fuseki_jar" --work "$fuseki_work" --preview
   ```

   You are done when the command ends without an error, and the four step reports and the Fuseki log are kept. [Rehearse the release in Fuseki](projection/README.md#rehearse-the-release-in-fuseki)

8. Rehearse the Databricks row encoding offline. The command runs only on local files.

   ```sh excerpt=ds_business_process/projection/ontology-stores-runbook.md
   uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
       ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py \
       --release-tree "$bundle" --index "$index" --preview
   ```

   You are done when the command ends with status 0, which means the row count and the dataset hashes agree. Save its JSON output with the rehearsal evidence.

9. Compare the store reports. Set `load_report` to `$neo4j_work/projection/projection-report.json`.

   ```sh excerpt=ds_business_process/projection/ontology-stores-runbook.md
   uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
       ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py \
       --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
       --neo4j-source "$neo4j_work/neo4j-source-check.json" \
       --neo4j-copy "$neo4j_work/neo4j-copy-check.json" --fuseki "$fuseki_work/check.json" \
       --without-logical-model --without-technical-graph --preview
   ```

   The command ends with status 1, because the offline Databricks rehearsal gives no live observation.

   You are done when the summary reads `current` for the three test stores and `missing-observation` for Databricks.

If a step fails, keep its log and check the package, store and action that it reports. Use a new workspace for a restarted file-only run. Start a new Fuseki rehearsal after a failure. Check each Neo4j test store's state after an interrupted write.

For a running local Fuseki dataset that is not disposable, check its URL and reserve it for this work before any write. A reset drops the matching named graphs. Get authorization for that dataset and stop the other writers first. [Check a dedicated local dataset](projection/README.md#check-a-dedicated-local-dataset)

Before you rehearse on the owner's stores, get authorization for the selected package and the target operations. Keep the results for the final publication approval. The owner runs the first live Databricks load after publication. [Approval sequence](GOAL.md#approval-sequence) · [Open store procedures](KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)

## Refresh the files people use

These steps give readers the viewers and forms of a new preview that passed [Assemble and check the preview](#assemble-and-check-the-preview).

1. Find the viewers and the intake pack that steps 6 and 7 of [Assemble and check the preview](#assemble-and-check-the-preview) built from the new preview index. If you skipped those steps, run them now. Do not build the pack again into an `intake` folder that already exists. The builder refuses it.

   You are done when both viewers and the pack exist and were built from the same index.

2. Verify them. Run the viewer commands again with `--check`, and the pack command again with `--verify`. [Viewer checks](batches/B69-offline-viewer/README.md) · [Form pack verification](intake/README.md#build-the-offline-forms)

   You are done when every check passes.

3. If your team uses a shared intake folder, copy the new forms and guide to it. Set `pack` to the verified pack. Set `place` to the existing directory on the team's shared drive that holds the `KPI-intake` folder, not to `KPI-intake` itself. The command writes into `$place/KPI-intake`.

   ```sh excerpt=ds_business_process/intake/README.md
   python3 ds_business_process/intake/folders.py "$place" --pack "$pack"
   ```

   You are done when the command ends without an error and prints the path of the team's existing `KPI-intake` folder. It also refreshes `READ-ME.txt`. [Set up a shared intake folder](intake/README.md#set-up-a-shared-intake-folder)

4. Keep the preview index with the bundle, so that a reader can find the source commit and package versions. Keep the earlier pack and its index for the forms that are still in progress.

   You are done when the new bundle holds its index and the earlier pack and index are kept.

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
| 5. Let an AI help | Treat drafted answers as proposals and check the evidence, requested meaning and authority through the intake review. The suggestion and specialist-draft commands use the current provider adapter. Their live endpoint and authentication rehearsal is still open. [Earlier AI intake workflows](intake/README.md#trace-the-earlier-ai-intake-workflows) · [Intake and modeling gaps](KNOWN-OPEN-ITEMS.md#intake-and-modeling-gaps) |
| 6. Check the release and recover | Verify a replacement bundle on its own. Retain the earlier verified bundle and compare both selections before changing what users receive. [Check a replacement bundle](HOW-TO-UPDATE.md#check-a-replacement-bundle) |
| 7. Replace what a store holds, or reset every store | Use the dedicated local Fuseki procedure to compare and replace a named dataset. Follow the scoped reset and discard the test stores when the rehearsal ends. The target reset and recovery procedure needs its own verification. [Replace a dedicated dataset](projection/README.md#replace-a-release-in-the-dedicated-fuseki-dataset) · [Open store procedures](KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps) |
| 8. Upgrade the tools from a newer release | Retain the earlier checkout and reconcile changed deployment settings and requests with the new pack. [Carry local settings forward from 1.2](HOW-TO-UPDATE.md#carry-local-settings-forward-from-1-2) |
| 9. Refresh what people use | Verify that the viewers and intake pack use the same preview index. [Refresh the files people use](#refresh-the-files-people-use) |
