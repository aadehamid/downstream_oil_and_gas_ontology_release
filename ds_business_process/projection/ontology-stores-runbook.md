# Ontology store runbook

Use this runbook to rehearse a release against disposable stores. Record the
evidence under the same source commit and package index throughout the run.
The release owner approves the release before work begins on the target
stores. [Release acceptance criteria](../GOAL.md)

## Prepare the checkout and operator workspace

1. Start with a clean checkout of the source commit named in the package
   index. Install Git, Python 3.11 or later and uv. Use a separate directory
   for the assembled bundle and another for operator files and run outputs.
2. Assemble and verify the package. Choose the index for that assembly and
   keep it with the bundle. Use the preview option only with a marked preview
   and the candidate option where the projection command requires it for
   prerelease packages. [Assembly and validation](../batches/B72-release-package-inputs/README.md)
3. Stage and verify the skills receipt for the exact package. Use the
   checked-in projection profile from the same source commit.
   [Skill staging](../batches/B71-skill-bundle/README.md)
4. Obtain the pinned ROBOT jar, Java 21 or later, the pinned Fuseki jar and
   the Neo4j and plugin versions named in the projection guide. Install the
   Python dependencies listed with each command.
   [Projection prerequisites](README.md#build-the-projection-from-the-verified-package-selection)
   · [Fuseki prerequisites](README.md#rehearse-the-release-in-fuseki)
   · [Neo4j prerequisites](README.md#rehearse-the-projection-in-disposable-neo4j-databases)
5. Record the source commit, index hash, runtime versions, command arguments
   and exit status for each step. Keep login settings outside the checkout,
   bundle and evidence files.

### Prepare a Windows workstation

The Windows procedure still needs a clean workstation rehearsal. Use Git
Bash for the commands on this page. Keep the checkout, release bundle and
operator files in separate directories you can write to. Keep the
checkout's `.gitattributes` file. It preserves LF line endings for
hash checks. Keep the original indexed package and skills receipt when
copying a bundle.

1. Install Git for Windows or extract its Portable Git archive for your
   processor. Open Git Bash from that copy. [Git for Windows](https://gitforwindows.org/)
2. Install uv for your user or extract the Windows release archive into
   the operator folder. If you use the archive, add the directory containing
   `uv.exe` to this shell's `PATH`. Run `uv python install 3.12` and set
   `UV_PYTHON` to `3.12` in this shell to select that interpreter. The
   rehearsal commands invoke Python through `uv run`. On a restricted
   workstation, point `UV_PYTHON` to the full path of an approved local
   Python executable. Stage the pinned packages in the uv cache before
   attempting an offline run.
   [Install uv](https://docs.astral.sh/uv/getting-started/installation/)
   · [Select a Python version](https://docs.astral.sh/uv/reference/environment/#uv_python)
3. Install Java 21 or extract the Temurin 21 JDK archive for Windows.
   If you use the archive, set `JAVA_HOME` to the extracted JDK and add
   its `bin` directory to this shell's `PATH`.
   [Install Temurin from an archive](https://adoptium.net/installation/archives/)
4. Run `git --version`, `uv --version` and `java -version` from that shell.
   Verify that Java reports version 21 for this setup. From the source
   checkout, run the setup check below against the selected package before
   opening the disposable stores. Save its report with the rehearsal log.
5. Download the Neo4j Community 2025.06.2 Windows ZIP and extract two
   copies. Start each copy from its own folder, in a separate terminal.
   If you set `NEO4J_HOME`, set it to that copy's folder in that terminal.
   Use separate local Bolt and HTTP ports. Install the pinned plugins
   on the source copy only. The Fuseki rehearsal starts and stops its
   own JVM using the verified jar.
   [Neo4j Windows ZIP](https://neo4j.com/docs/operations-manual/current/installation/windows/#_install_neo4j_using_a_zip_archive)
   · [Neo4j setup](README.md#rehearse-the-projection-in-disposable-neo4j-databases)
   · [Fuseki setup](README.md#rehearse-the-release-in-fuseki)

Keep portable tools outside the checkout and release bundle. In Git Bash,
use Windows drive paths with forward slashes when supplying file paths to
native programs, such as `C:/ontology-work/bundle`. Save the setup report
and command logs with the Windows rehearsal. [Open platform checks](../KNOWN-OPEN-ITEMS.md#release-checks-and-rehearsals)

### Check the local rehearsal setup

From the clean checkout set `bundle` and `index` to the assembled preview and
its index. Set `robot`, `fuseki_jar` and `plugins` to the pinned tools in the
operator directory. Confirm that Java, Git and uv are on the command path.
Run this command and save its JSON output with the rehearsal log.

```sh usage=ds_business_process/batches/B72-release-package-inputs/check_store_rehearsal_setup.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/check_store_rehearsal_setup.py \
    --release-tree "$bundle" --index "$index" --robot-jar "$robot" --fuseki-jar "$fuseki_jar" \
    --plugins "$plugins" --preview
```

The result records the exact package index, runtime versions and tool hashes.
It checks the staged tools before the rehearsal opens any store. The later
rehearsal checks the server versions and database identities. The source and
copy logins stay in their separate operator files.

## Rehearse in order

| Step | Procedure | Evidence to keep |
| --- | --- | --- |
| 1. Build the projection | Run the file-only projection on the verified package. Keep the output in the directory where it ran. [Indexed build](README.md#build-the-projection-from-the-verified-package-selection) | A passing run and its indexed projection receipt. Keep the manifest and output files with the receipt. |
| 2. Test the Neo4j load and copy | Start two distinct, empty disposable databases. Run the rehearsal with the pinned plugins and the saved walks. [Neo4j rehearsal](README.md#rehearse-the-projection-in-disposable-neo4j-databases) | The validated load report, source and copy check receipts, saved-walk reports, competency question results and empty post-reset database counts. |
| 3. Test the Fuseki load and reset | Start a fresh in-memory dataset using the rehearsal command. [Fuseki rehearsal](README.md#rehearse-the-release-in-fuseki) | First-load and repeat-load results, the dataset check, the saved Core question result, reset to zero and server shutdown. |
| 4. Test Databricks row encoding | Run the local rehearsal for the same package. [Databricks offline rehearsal](README.md#rehearse-databricks-row-encoding-offline) | Matching RDF hashes for the package and reconstructed Delta rows. |
| 5. Compare available observations | Use the original index, offline projection and Neo4j load report. Pass the saved Neo4j source, Neo4j copy and Fuseki checks. These show the contents before reset. [Content sync](README.md#compare-the-store-check-reports) | The original observations and sync summary. Expect the three disposable stores to read `current` and Databricks to read `missing-observation`. The offline Databricks test supplies no live observation, so the summary exits 1. |

After a failed step, keep its log and check the reported package, store and
action. Use a new workspace for a restarted file-only run. Check each
disposable Neo4j store's state after an interrupted write. The Fuseki rehearsal
stops its own in-memory server. Start a new disposable Fuseki run after a
failure.

## Copy the rehearsal commands

Run from the source checkout. For the commands below set `bundle` to the
assembled preview, `index` to its index, and `robot` and `fuseki_jar` to the
pinned jars. Set `authority` to the HTTPS authority for generated
identifiers. Use new operator directories for `output`, `neo4j_work` and
`fuseki_work`. For the Neo4j step prepare two distinct disposable servers
and their separate login files using the prerequisites above. Set
`source_env` and `target_env` to those files, and `plugins` to the directory
with the pinned APOC and n10s jars.

```sh usage=ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py \
    --release-tree "$bundle" --index "$index" --profile ds_business_process/projection/reference-profile.json \
    --skolem-authority "$authority" --robot-jar "$robot" --out "$output" --preview
```

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_neo4j.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_neo4j.py \
    --release-tree "$bundle" --index "$index" --run "$output" --plugins "$plugins" --work "$neo4j_work" \
    --source-env "$source_env" --target-env "$target_env" --fuseki-jar "$fuseki_jar" --preview
```

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_fuseki.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_fuseki.py \
    --release-tree "$bundle" --index "$index" --jar "$fuseki_jar" --work "$fuseki_work" --preview
```

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py \
    --release-tree "$bundle" --index "$index" --preview
```

After the disposable Neo4j run, set `load_report` to
`$neo4j_work/projection/projection-report.json`. Compare the saved Neo4j and Fuseki
checks with that selection. These checks show what the stores held before
reset. The command exits 1 because the Databricks observation is omitted.

```sh usage=ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --neo4j-source "$neo4j_work/neo4j-source-check.json" \
    --neo4j-copy "$neo4j_work/neo4j-copy-check.json" --fuseki "$fuseki_work/check.json" --preview
```

## After approval

Use the approved selection and the owner's recorded target identities.
Run the read-only checks and resolve any discrepancy before an approved
write. The owner runs the first Databricks load from the indexed notebook.
[Neo4j content check](README.md#check-the-neo4j-projection-without-writing)
· [Fuseki content check](README.md#check-a-dedicated-local-dataset)
· [Databricks content check](README.md#check-replace-or-reset-the-databricks-table)
· [First Databricks load](README.md#first-databricks-load)

Keep the new and previous verified selections with the load and check
reports. After a load, replacement or reset, make fresh read-only
observations before using the sync summary as evidence. The dedicated Fuseki
replacement and reset commands compare the live dataset with the applicable
verified selection before making changes.
[Fuseki replacement](README.md#replace-a-release-in-the-dedicated-fuseki-dataset)
· [Dedicated Neo4j inspection and reset](README.md#inspect-and-clear-a-dedicated-neo4j-database-after-approval)
· [Neo4j reference replacement](README.md#replace-a-verified-neo4j-reference-copy-after-approval)

The target runbook still needs verified Windows setup, sign-in and setup
checks, the first approved Enterprise load, and recovery verification in the target configuration. The clean-environment replay
and owner-environment evidence are release requirements.
[Open store procedures](../KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)
