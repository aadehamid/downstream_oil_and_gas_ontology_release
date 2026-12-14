# Ontology store runbook

Use this runbook to rehearse a release against disposable stores. Record the
evidence under the same source commit and package index throughout the run.
Obtain approval of the exact preview for the issued cut and authorization
for the target rehearsal before writing to the owner's stores. Record
the required rehearsal results before final publication approval. [Approval sequence](../GOAL.md#approval-sequence)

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
   Python dependencies listed with each command. For an offline rehearsal,
   pre-stage the projection driver's Python dependencies in the uv cache.
   The driver runs its Python scripts with
   `uv run -q --no-project --with rdflib --with pyshacl --with neo4j python`
   and the RDF store script with
   `uv run -q --no-project --with pyoxigraph python`. To stage them, run
   `uv run --no-project --with rdflib --with pyshacl --with neo4j python -c 'import rdflib, pyshacl, neo4j'`
   and `uv run --no-project --with pyoxigraph python -c 'import pyoxigraph'`.
   [Projection prerequisites](README.md#build-the-projection-from-the-verified-package-selection)
   · [Fuseki prerequisites](README.md#rehearse-the-release-in-fuseki)
   · [Neo4j prerequisites](README.md#rehearse-the-projection-in-disposable-neo4j-databases)
5. Record the source commit, index hash, runtime versions, command arguments
   and exit status for each step. Keep login settings outside the checkout,
   bundle and evidence files.

### Prepare a Windows workstation

The Windows procedure still needs a clean workstation rehearsal. Use Git
Bash for the commands on this page. Keep the checkout, release bundle and
operator files in separate local directories you can write to. Use folders
outside OneDrive and any other sync service, including synced Desktop and
Documents folders. Keep the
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

The JSON output records the source commit, the index's SHA-256, the
phase, the first line that `java -version`, `git --version` and
`uv --version` each print, the Python version, the pinned Python package
versions, and the SHA-256 of the ROBOT, Fuseki and plugin jars. The check
opens no store. The Neo4j rehearsal later checks each server's version,
edition and database ID before it loads. The source and copy logins stay
in their separate operator files.

## Rehearse in order

| Step | Procedure | Evidence to keep |
| --- | --- | --- |
| 1. Build the projection | Run the file-only projection on the verified package. Keep the output in the directory where it ran. [Indexed build](README.md#build-the-projection-from-the-verified-package-selection) | A passing run and its indexed projection receipt. Keep the manifest and output files with the receipt. |
| 2. Test the Neo4j load and copy | Start two distinct, empty disposable databases. Run the rehearsal with the pinned plugins and the saved walks. [Neo4j rehearsal](README.md#rehearse-the-projection-in-disposable-neo4j-databases) | `projection/projection-report.json`, `neo4j-source-check.json`, `neo4j-copy-check.json`, the explore reports in `projection/`, and `rehearsal.json`, which records the q01a row count and the post-reset counts for each database. |
| 3. Test the Fuseki load and reset | Start a fresh in-memory dataset using the rehearsal command. [Fuseki rehearsal](README.md#rehearse-the-release-in-fuseki) | `first-load.json`, `check.json`, `repeat-load.json` and `reset.json` from `--work`, and the lines the command prints for the Core question, the reset to zero and the server shutdown. |
| 4. Test Databricks row encoding | Run the local rehearsal for the same package. [Databricks offline rehearsal](README.md#rehearse-databricks-row-encoding-offline) | The JSON report the command prints. |
| 5. Compare available observations | Use the original index, offline projection and Neo4j load report. Pass the saved Neo4j source, Neo4j copy and Fuseki checks. These show the contents before reset. [Content sync](README.md#compare-the-store-check-reports) | The original observations and sync summary. Expect the three disposable stores to read `current` and Databricks to read `missing-observation`. The offline Databricks test supplies no live observation, so the summary exits 1 even when the other three stores match. |

After a failed step, keep its log and check the reported package, store and
action. Use a new workspace for a restarted file-only run. Check each
disposable Neo4j store's state after an interrupted write. The Fuseki rehearsal
stops its own in-memory server. Start a new disposable Fuseki run after a
failure.

[When a step fails](#when-a-step-fails) lists many of the messages these commands print. For a message it does not list, read the script that printed it. [How to undo a rehearsal](#how-to-undo-a-rehearsal) says what to clear before a retry.

## Copy the rehearsal commands

Run from the source checkout. For the commands below set `bundle` to the
assembled preview, `index` to its index, and `robot` and `fuseki_jar` to the
pinned jars. Set `authority` to the HTTPS authority for generated
identifiers. Use new operator directories for `output`, `neo4j_work` and
`fuseki_work`. For the Neo4j step prepare two distinct disposable servers
and their separate login files using the prerequisites above. Set
`source_env` and `target_env` to those files, and `plugins` to the directory
with the pinned APOC and n10s jars.

[What each rehearsal writes](#what-each-rehearsal-writes) lists the stores and files each command changes.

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
reset. The `--without-logical-model` and `--without-technical-graph`
options mark both overlays as excluded, and each Neo4j report must then
record that the store holds neither overlay. The command omits the Databricks observation,
so it exits 1 even when the other three stores read `current`.

```sh usage=ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --neo4j-source "$neo4j_work/neo4j-source-check.json" \
    --neo4j-copy "$neo4j_work/neo4j-copy-check.json" --fuseki "$fuseki_work/check.json" \
    --without-logical-model --without-technical-graph --preview
```

## After approval

Use the owner's authorization for the selected package, target identities
and permitted writes before following this section in the target
environment. Record the required rehearsal evidence before final
publication approval. [Approval sequence](../GOAL.md#approval-sequence)

If the target operator uses the Databricks CLI, install it on the approved
workstation. On Windows, use the Databricks WinGet package or an approved
CLI binary. Check the CLI version before using the workspace profile.
Sign in with `databricks auth login --host "$workspace_url" --profile "$profile"`.
Set the workspace URL and profile from the approved target settings. Use a
browser to finish sign-in. Keep the profile outside the checkout and
bundle. Verify permissions for the specific operation before running it.
[Install the Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install)
· [Databricks CLI authentication](https://docs.databricks.com/aws/en/dev-tools/cli/authentication)

If the operator uses that CLI profile, run
`databricks current-user me --profile "$profile" --output json`
and confirm it identifies the intended workspace principal. A successful
identity check gives no evidence of access to a specific catalog or table.
Keep the identity response with private operator records. Record the
workspace, approved target and result of the permissions check in the run evidence.

Use the approved selection and the owner's recorded target identities.
Run the read-only checks and resolve any discrepancy before an approved
write. After publication, the owner runs the first live Databricks load
from the indexed notebook.
[Neo4j content check](README.md#check-the-neo4j-projection-without-writing)
· [Fuseki content check](README.md#check-a-dedicated-local-dataset)
· [Databricks content check](README.md#check-replace-or-reset-the-databricks-table)
· [First Databricks load](README.md#first-databricks-load)

Keep the new and previous verified selections with the load and check
reports. After a load, replacement or reset, make fresh read-only
observations before using the sync summary as evidence. Before it changes
the dedicated Fuseki dataset, the replacement checks that the dataset
matches the verified previous selection, and the reset checks that it
matches the selected package. Each stops without a change when the
dataset already holds the result.
[Fuseki replacement](README.md#replace-a-release-in-the-dedicated-fuseki-dataset)
· [Dedicated Neo4j inspection and reset](README.md#inspect-and-clear-a-dedicated-neo4j-database-after-approval)
· [Neo4j reference replacement](README.md#replace-a-verified-neo4j-reference-copy-after-approval)

The target runbook still needs verified Windows setup, sign-in and setup
checks, the first approved Enterprise load, and recovery verification in the target configuration. The clean-environment replay
and owner-environment evidence are release requirements.
[Open store procedures](../KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)

## What each rehearsal writes

The projection and the Neo4j and Fuseki rehearsals refuse an `--out` or
`--work` path inside the bundle or the checkout. Each command that
takes `--out` or `--work` creates that directory itself and stops if it
already exists. Its parent directory must exist. The setup check, the
Databricks rehearsal and the comparison print a JSON report on standard
output and leave no files. Save that output with the rehearsal log. The
Databricks rehearsal writes nothing to disk. The setup check and the
comparison copy files to a temporary folder and delete it when they end.

| Step | Writes to | Files it leaves |
| --- | --- | --- |
| Check the local setup | Standard output only. The check copies the plugin jars to a temporary folder to hash them, and deletes that folder when it ends. | None. |
| Build the projection | The new `--out` directory. The build runs only the projection driver's `project` and `graph-type` steps, which open no store connection. It also uses a temporary `indexed-projection-tools-` folder beside `--out` and deletes it when it ends. | `package-index.json`, `skills-source.json`, `derived/`, `source-records/`, `offline-run.json` and `projection/`. `projection/` holds `merged.ttl`, `reasoned.ttl`, `loadable.nt`, `inferred.nt`, `projection-manifest.json`, `run-manifest.json`, `shapes-in-graph.ttl` and `graph-type.cypher`. The build writes `indexed-projection.json` last, only after both projection steps pass. |
| Rehearse Neo4j | The `neo4j` database on the source server and on the target server, and the new `--work` directory. With `--fuseki-jar`, it also starts a disposable in-memory Fuseki dataset for the saved walks. The command copies the staged skills and the two login files to a temporary `driver-` folder in `--work` and deletes that folder when it ends. | `plugins/`, `indexed-inputs/`, `neo4j-run.json`, `neo4j-source-check.json`, `neo4j-copy-check.json` and `projection/`. `projection/` holds copies of the build's projection files and the reports the projection driver writes, including `projection-report.json`, `model-review.json` and `model-review-target.json`. With `--fuseki-jar`, the command also leaves `walks.json`, `fuseki.log` and any files the Fuseki server writes under `runtime/`, and the driver adds `explore-roundtrip.json`, `explore-report.json` and `explore-report-target.json` to `projection/`. It writes `rehearsal.json` last, after it resets both databases. |
| Rehearse Fuseki | An in-memory dataset named `dsbp-test-` and a random suffix, on a free loopback port. The server uses `runtime/` in `--work` as its base folder. | `fuseki.log`, `first-load.json`, `check.json`, `repeat-load.json`, `reset.json` and any files the server writes under `runtime/`. |
| Rehearse Databricks row encoding | Standard output only. The command reads local files and opens no connection. | None. |
| Compare the store check reports | Standard output only. The command compares saved reports and opens no store connection. It copies the staged skills and their receipt to a temporary `verified-neo4j-check-` folder, and deletes that folder when it ends. | None. |

## When a step fails

When a command catches an error, its last line on standard error names
the error, and it exits 1. Where a row says the command prints a JSON
report or gives another exit status, follow that row. A
missing or unknown option prints the command's usage and exits 2. Keep
the message, the exit status and the step's log. The second column names
the function and file that raise each message or return each status.
Read that function for the exact condition. In the messages, `<role>` is `source` or
`target`, and the other angle brackets mark a value the command fills in.

| What you see | Raised in | What to do |
| --- | --- | --- |
| `Install <package>==<version> for the store rehearsals.` or `Use <package>==<version> for the store rehearsals. Found <version>.` | `python_package_versions` in [`check_store_rehearsal_setup.py`](../batches/B72-release-package-inputs/check_store_rehearsal_setup.py) | The first message means the package is not installed. The second means another version is installed. Run the setup check with the `--with` pins in [Check the local rehearsal setup](#check-the-local-rehearsal-setup). |
| `Use Python 3.11 or later.` | `verify_setup` in [`check_store_rehearsal_setup.py`](../batches/B72-release-package-inputs/check_store_rehearsal_setup.py) | The setup check ran under a Python older than 3.11. Set `UV_PYTHON` to Python 3.11 or later, as [Prepare a Windows workstation](#prepare-a-windows-workstation) step 2 describes. |
| `Use Java 21 or later for the store rehearsals.` | `verify_setup` in [`check_store_rehearsal_setup.py`](../batches/B72-release-package-inputs/check_store_rehearsal_setup.py) | Put Java 21 on the command path. [Prepare a Windows workstation](#prepare-a-windows-workstation) step 3 covers Windows. |
| `<tool> did not report a version.`, `Command failed with exit <status>: <tool>.` or `Timed out while checking <tool>.` | `tool_version` in [`check_store_rehearsal_setup.py`](../batches/B72-release-package-inputs/check_store_rehearsal_setup.py) and `main` in the same file | Run `java -version`, `git --version` or `uv --version`, whichever the message names, in the same shell and repair that installation. |
| `The projection tools and skills must match the source commit selected by the index.` | `verify_setup` in [`check_store_rehearsal_setup.py`](../batches/B72-release-package-inputs/check_store_rehearsal_setup.py) | Use a clean checkout of the source commit named in the index. |
| `The projection tools differ from the selected source commit.`, `The skill recipe differs from the selected source commit.` or `Use the projection reference profile committed with the package index.` | `run` in [`run_indexed_projection.py`](../batches/B72-release-package-inputs/run_indexed_projection.py) | Use a clean checkout of the source commit named in the index, and pass `ds_business_process/projection/reference-profile.json` from that checkout. |
| `The Fuseki jar hash differs from the pinned Jena Fuseki 6.2.0 download.` | `verify_jar` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py) | The jar's SHA-256 differs from the pin. Download the pinned jar again. [Fuseki prerequisites](README.md#rehearse-the-release-in-fuseki) |
| `Use a plugin folder containing only the two pinned Neo4j jars.` or `The pinned APOC and n10s jars are both required.` | `stage_plugins` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Point `plugins` at a folder that holds only the pinned APOC and n10s jars. |
| `Expected an existing directory: <path>` | `operator_directory` in [`build_index.py`](../batches/B72-release-package-inputs/build_index.py) | The named path is not an existing directory. Create it or correct the path. |
| `Output would replace a protected input: <path>` | `protect_output_paths` in [`build_index.py`](../batches/B72-release-package-inputs/build_index.py) | Choose a new `--out` or `--work` directory outside the checkout, the bundle and the other inputs. |
| An operating system error that the directory already exists | `run` in [`run_indexed_projection.py`](../batches/B72-release-package-inputs/run_indexed_projection.py), `execute` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) or `rehearse` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py) | The `--out` or `--work` directory already exists. Use a new directory. Keep the old one with the failed step's log. |
| `The derived RDF did not pass the projection design checks.` | `run` in [`run_indexed_projection.py`](../batches/B72-release-package-inputs/run_indexed_projection.py) | Keep `--out` and the log. Report the package. The selection needs review before a retry. |
| `Use the offline projection in the directory where it ran.` | `verified_inputs` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Pass the original `--out` directory of the file-only run as `--run`. |
| `A live rehearsal requires --source-env and --target-env.` or `Keep the <role> login outside the release, checkout and other inputs.` | `execute` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Pass both login files from a private folder outside the checkout and inputs. |
| `Invalid <role> login entry on line <number>.`, `Use a nonempty unquoted <role> login value without edge whitespace on line <number>.`, `The <role> login requires NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD and NEO4J_DATABASE.`, `The <role> login requires a loopback Bolt URI with an explicit port.` or `The <role> login must select the disposable neo4j database.` | `store_login` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Copy the [Neo4j login example](neo4j-login.example) and write each of the four entries once, as `KEY=value` without quotes. Set `NEO4J_URI` to `bolt://127.0.0.1:` and the server's port, and `NEO4J_DATABASE` to `neo4j`. |
| `Use different loopback ports for the source and target.` or `The loopback ports lead to the same Neo4j database.` | `execute` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Start two separate disposable servers on different Bolt ports, and give each login file its own server's port. |
| `The <role> server must identify its disposable neo4j database.` | `check_empty_store` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Check that the login file reaches the disposable server prepared for this rehearsal. Replace the server if it does. |
| `The <role> Neo4j database was not empty at start.` | `check_empty_store` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Replace the server as [How to undo a rehearsal](#how-to-undo-a-rehearsal) describes. |
| `The source Neo4j database requires the n10s import and export procedures and APOC batch processing.` or `The target Neo4j database must run without n10s and APOC.` | `check_empty_store` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Install the pinned plugins on the source server only, then restart both servers. |
| `The <role> server must run Neo4j Community 2025.06.2.` or `The source server must run n10s 2025.06.1 and APOC Core 2025.06.2.` | `check_empty_store` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Install the versions named in the message. |
| `The live rehearsal requires the pinned Neo4j Python driver.` | `main` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | The `neo4j` Python package could not be imported. Run the command with the `--with neo4j==6.4.1` pin shown above. |
| `Neo4j rejected or interrupted the rehearsal (<error type>).` | `main` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Check that both servers run and that the login files are correct. Then undo the rehearsal as [How to undo a rehearsal](#how-to-undo-a-rehearsal) describes. |
| `q01a differs from the indexed answer: <count> missing, <count> extra.` | `verify_taxonomy` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Keep the log and the `--work` directory. The command stopped before its reset, so undo the rehearsal as [How to undo a rehearsal](#how-to-undo-a-rehearsal) describes. |
| `The <role> Neo4j database has unexpected schema. Inspect the disposable database.` | `verify_reset_scope` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Inspect the database, keep the log, then undo the rehearsal as [How to undo a rehearsal](#how-to-undo-a-rehearsal) describes. |
| `The <role> Neo4j database still has data or user schema after reset.` | `reset_store` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Inspect the database, keep the log, then undo the rehearsal as [How to undo a rehearsal](#how-to-undo-a-rehearsal) describes. |
| `A rehearsal input or driver report is missing an expected field or value.` | `main` in [`rehearse_neo4j.py`](../batches/B72-release-package-inputs/rehearse_neo4j.py) | Check that `--run` is the unchanged output of the file-only run. |
| `Fuseki stopped during startup with exit <status>.` or `The throwaway Fuseki dataset did not answer.` | `wait_until_ready` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py). The Neo4j rehearsal prints these too when it runs with `--fuseki-jar`. | Read `fuseki.log` in the work directory. Check the Java version. |
| `Fuseki <name> report conflicts with the observed <key>.` | `save_report` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py) | Keep the log and the `--work` directory, and report the package. The selection needs review before a retry. |
| `Fuseki <step> failed. Read <step>.json.` | `rehearse` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py) | Read the named report in `--work`. |
| `The live Core taxonomy question differs from its saved answer.` | `check_core_taxonomy` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py) | Keep the reports and the log. The server stops when the command ends. |
| `Reset did not prove that it emptied the loaded dataset. Read reset.json.` | `rehearse` in [`rehearse_fuseki.py`](../batches/B72-release-package-inputs/rehearse_fuseki.py) | Read `reset.json`. The dataset is in memory and goes when the server stops. |
| The Databricks rehearsal prints its JSON report and exits 1. | `main` in [`rehearse_databricks.py`](../batches/B72-release-package-inputs/rehearse_databricks.py) | Keep the report. Its `comparison` field holds the RDF comparison result. |
| The Databricks rehearsal prints one line and exits 2. | `main` in [`rehearse_databricks.py`](../batches/B72-release-package-inputs/rehearse_databricks.py) | Check `bundle`, `index` and the `--preview` choice. |
| The comparison exits 1, `neo4j-source`, `neo4j-copy` and `fuseki` read `current`, and `databricks` reads `missing-observation`. | `reconcile` (the statuses) and `main` (the exit) in [`sync_store_reports.py`](../batches/B72-release-package-inputs/sync_store_reports.py) | This is the expected result, because the command passes no Databricks report. Keep the summary. |
| The comparison exits 1 and `neo4j-source`, `neo4j-copy` or `fuseki` reads any status other than `current`. | `neo4j_result`, `excluded_overlay_result`, `rdf_result` and `reconcile` (the statuses) and `main` (the exit) in [`sync_store_reports.py`](../batches/B72-release-package-inputs/sync_store_reports.py) | Check that each report path is the one this run saved. Rerun the store's rehearsal in new directories when the report is wrong. |
| The comparison prints one line and exits 2. | `main` in [`sync_store_reports.py`](../batches/B72-release-package-inputs/sync_store_reports.py) | Check the paths of the reports, the projection and the load report. |

## How to undo a rehearsal

The rehearsals write to disposable stores and to new operator directories.
To undo one, clear the stores it used and delete the directories it made.
Keep the reports first. The release review needs them.

**Warning: deleting an operator directory deletes the evidence in it.** Copy
the reports and logs that [Rehearse in order](#rehearse-in-order) lists
before you delete a directory. The Neo4j rehearsal reads the projection
from `--out`, and the comparison reads it too. Keep `--out` until the
comparison has run.

The projection, the setup check, the Databricks rehearsal and the comparison
change no store. Delete
the `--out` directory to rerun the projection, or choose a new one. The
setup check, the Databricks rehearsal and the comparison leave no files.

A passing Neo4j rehearsal clears both databases itself. It deletes every
node and relationship, drops the `n10s_unique_uri` constraint, and checks
that each database has no nodes, no constraints and no index other than
lookup indexes and indexes that back constraints.
What a failed run leaves depends on where it stopped:

- A run that stops before the projection driver loads data, for example
  on an input, login or empty-database check, leaves both databases as
  they were.
- A run that stops while the projection driver runs can leave part of
  the load. The Neo4j rehearsal does not print the driver's output when
  the driver fails.
- A run that stops after the load and before the reset leaves the loaded
  data in the databases.
- A run that stops with `The <role> Neo4j database still has data or user schema after reset.`
  ran the reset on that database, and the reset left data or schema. The
  other database can still hold the load.
- A run that stops after both resets, while it writes `rehearsal.json`,
  leaves both databases empty.

When a database still holds nodes, constraints or such indexes, the next
run stops with `The <role> Neo4j database was not empty at start.`

**Warning: deleting a Neo4j server folder deletes its database.** Before
you delete one, check that the login file names a disposable server
prepared for this rehearsal and no other store.

To clear the Neo4j stores after a failed run that left data or schema,
do these steps:

1. Stop both disposable servers.
2. Delete both server folders. Extract two new copies, as step 5 of
   [Prepare a Windows workstation](#prepare-a-windows-workstation)
   describes, or prepare two fresh servers as the
   [Neo4j rehearsal](README.md#rehearse-the-projection-in-disposable-neo4j-databases)
   describes.
3. Install the pinned plugins on the new source server only.
4. If the command was stopped by force, look for a `driver-` folder in
   `--work`. It can hold copies of both login files. Delete it.
5. Use a new `--work` directory for the retry.

The Fuseki rehearsal keeps its dataset in memory. When it passes, it resets
the dataset and checks through SPARQL that it is empty. When it ends, it
stops its own server, and force-stops it if it has not stopped within 15
seconds. The dataset is in memory, so it goes when the server process
stops. If you stopped the command by force,
check that its Java process has stopped. Delete the `--work` directory after
you keep its four reports and `fuseki.log`.

## Trace the 1.2 store runbook

The earlier runbook walked a single sandbox through setup, the first
report, loading, sync and recovery. Use the following steps for the 1.0
package. Keep the old runbook and its example counts with the pinned 1.2
commit. The new counts come from the verified package and its store reports.

| Earlier step | Current procedure |
| --- | --- |
| Set up the workstation, create settings and run the setup check | Use the preparation steps above. Keep the bundle separate from the operator workspace. Keep separate [Neo4j login files](README.md#rehearse-the-projection-in-disposable-neo4j-databases) for the two disposable databases. Prepare the target identities and any Databricks workspace profile under [After approval](#after-approval). |
| Identify what the load can write | Record the exact package and target identity before each write. The [projection guide](README.md#what-each-store-receives) lists the store contents. Use the approved scope for each store. Use verified package indexes and readback reports to identify the reference selection. Use the separate markers and procedures for [Logical Model](README.md#operate-a-logical-model-overlay-after-approval) and [Technical Graph](README.md#change-a-reviewed-technical-graph-overlay) deployments. |
| Make the cut, run the checks, package and replace a release | [Assemble and verify the package](../batches/B72-release-package-inputs/README.md). Keep the verified current and incoming indexes. [Check a replacement bundle](../HOW-TO-UPDATE.md#check-a-replacement-bundle) before replacing the selected reference. |
| Prepare the Databricks volume and notebook, run the report, then load | The release owner runs the [first Databricks load](README.md#first-databricks-load). Use its staging, target verification and readback steps. The [offline rehearsal](README.md#rehearse-databricks-row-encoding-offline) checks that the package's RDF converts to Delta rows and back unchanged, with one row per statement. [Collect deployment metadata and lineage](README.md#collect-deployment-metadata-and-lineage) separately. |
| Clear the discovery report and plan a correction | [Record a review of the deployment findings](README.md#record-a-review-of-the-deployment-findings). Keep every row and its original finding. Enter the decision, reviewer and note in the current form. Use the verified review to [plan deployment corrections](README.md#plan-deployment-corrections) or [plan a correction to an issued bundle](../batches/B72-release-package-inputs/README.md#plan-a-correction-to-an-issued-bundle) when the release needs a change. |
| Load Fuseki and the two Neo4j stores, repeat, and check sync | Use the store-specific checks and saved reports above. Rehearse the first Neo4j copy with two disposable databases. For the target, verify each approved database and use the [empty-target copy](README.md#copy-the-reference-to-an-empty-neo4j-database-after-approval) or verified replacement. [Compare the four observations](README.md#compare-the-store-check-reports) using fresh readbacks taken after the target writes. |
| Recover from failure, retain reports, and empty stores | Keep the failed step and the last successful report for each store. Read the affected store before retrying. Use the [per-store reset procedures](../batches/B66-release-file-map/README.md#store-procedures-in-the-predecessor) and each target's documented replacement or prior verified package. Keep the operator reports with the saved observations. [Retain the indexed inference outputs](README.md#retain-the-indexed-inference-outputs-with-the-release) as release evidence. Keep connection settings and store data outside the bundle. |

The earlier sandbox's volume names, report expectations and execution
locations describe that deployment. Verify workstation setup and any
pipeline account or in-workspace execution in the intended environment.
The local rehearsal covers the listed disposable stores and files. Target
sign-in, target recovery and the live loads require separate evidence.

### Trace the 1.2 setup checker

The [setup file ledger](../migration/kpi-store-setup-files.csv) traces the
1.2 program and its tests at `ddf6b68`. The old command checked the
workstation, both TOML files and named live connections in one run. The
current commands check each part when its evidence is available.

| 1.2 check | Current procedure and evidence |
| --- | --- |
| Check Python, libraries, Bash and uv | Follow [Windows workstation setup](#prepare-a-windows-workstation) or the local prerequisites for the operator's platform. Use the exact uv dependency pins specified for each step. Run the [local setup check](#check-the-local-rehearsal-setup) to verify the Python version, the rehearsal packages and the Java version. It records the first line of `git --version` and `uv --version`, and fails if either command fails, prints no version line or runs longer than 10 seconds. It requires no particular Git or uv version. Keep the Windows host rehearsal open until its own checks run. |
| Validate the settings and bind them to the release archive | Verify the selected package index and skills receipt against the checkout. Keep runtime inputs outside the bundle and bind each operation to the verified package and its own target identity. [Setup verification tests](../batches/B72-release-package-inputs/test_check_store_rehearsal_setup.py) |
| Check Java, ROBOT, Fuseki and the Neo4j plugin archives | The local setup check checks the ROBOT, Fuseki and plugin jars against their pins and records the Java version line and each jar's SHA-256. [Setup verification tests](../batches/B72-release-package-inputs/test_check_store_rehearsal_setup.py) |
| Check the local and Enterprise Neo4j versions, logins and databases | At the rehearsal, check the two named disposable databases, their identity and relevant runtime versions before writing. Verify the approved Enterprise database in its own [read-only inspection](README.md#inspect-and-clear-a-dedicated-neo4j-database-after-approval) after approval. [Rehearsal tests](../batches/B72-release-package-inputs/test_rehearse_neo4j.py) · [First copy](README.md#copy-the-reference-to-an-empty-neo4j-database-after-approval) |
| Check the Databricks CLI and profile | If the approved workflow uses the CLI, check the profile's identity as described in [After approval](#after-approval). The indexed notebook uses the workspace session. The offline encoding test and local setup report give no evidence of sign-in, workspace privileges or a live Databricks load. |

Keep each failing check's name and diagnostic with its step. The earlier
`--list` and `--only` options selected rows of one checker. Use each
current command for its own prerequisites and retain its output separately.

### Trace the 1.2 local settings

The [local settings file ledger](../migration/kpi-store-local-settings-files.csv)
traces the machine-level program, example and tests at `ddf6b68`. The older
`--stores` option and its environment override selected one TOML file.
Use each current command's inputs and keep the operator files and outputs
in directories separate from the checkout and bundle.

| 1.2 settings | Current procedure |
| --- | --- |
| `[release]` and `[projection]` | Select the verified bundle and index. Supply the checked ROBOT jar, profile and an explicit output path. Record the package, tools and run result. The projection refuses an `--out` path inside the bundle or the checkout, and checks the hashes of its indexed inputs after its preflight and again after the run. Use absolute or operator-resolved paths to avoid depending on the old TOML file's directory. [Projection procedure](README.md#build-the-projection-from-the-verified-package-selection) · [Input and output tests](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) |
| `[fuseki]` | Use the checked jar to start the disposable dataset under the rehearsal's operator directory. Specify the dedicated loopback dataset explicitly when running a store check or an approved operation. The operator manages the server's Java and persistent storage separately when the target uses them. [Fuseki procedures](README.md#rehearse-the-release-in-fuseki) · [Rehearsal tests](../batches/B72-release-package-inputs/test_rehearse_fuseki.py) |
| `[neo4j.local]` and `[neo4j.enterprise]` | Create a separate private copy of the [Neo4j login example](neo4j-login.example) for each approved database. Use each command's named login option and the exact database name. Each login file holds the four keys of the example, each once. The old `password_env` option has no field in the new login file. Use your local secret-handling procedure to prepare the private file and keep it outside the checkout, bundle and projection. Never include credentials in a URI or a run report. [Neo4j rehearsal](README.md#rehearse-the-projection-in-disposable-neo4j-databases) · [Target login and read-only check](README.md#check-the-neo4j-projection-without-writing) · [Login tests](../batches/B72-release-package-inputs/test_check_neo4j_projection.py) |
| `[databricks]` and `[tools]` | Prepare the workstation and choose Git Bash on Windows. Set paths for the approved tool installation in that shell. If the target workflow uses the Databricks CLI, verify the selected profile. The earlier runner selected the import folder and timeout and defaulted to serverless environment version 2. Set the approved compute environment in the workspace. Follow the notebook procedure to record the selected environment, Python and Spark versions. [Windows setup](#prepare-a-windows-workstation) · [Sign-in and target checks](#after-approval) · [Notebook](README.md#first-databricks-load) |
| `[ai]` and `[ai_reviewer]` | Model use is optional and belongs to the intake review. Use an authorized assistant when requesting suggestions, retain the evidence and record human decisions. Record the provider approval and approved execution. When two model actors are used for specialist design, use distinct families. Keep keys with the approved provider's configuration and outside the release and proposal records. [Suggestion evidence](../intake/README.md#check-saved-suggestion-evidence) · [Specialist design review](../intake/README.md#bind-a-specialist-design-review-to-its-proposal) |

When preparing a run, check the package identity and each input supplied to
the operation. Keep operator inputs outside the release and resolve any
unrecognized, incomplete or conflicting values before proceeding. The
local setup report covers the tools it records. Use the read-only store
checks for evidence of a particular database or target table.


### Verify the repository before rehearsing the release

From the checkout for the selected source commit, run
`bash scripts/check.sh` with the release check prerequisites. Save the log
and the command's exit status. Require exit 0 and the final
`all checks passed` line. Check the release's separate no-skip acceptance
requirements against their own results. Use the approved disposable
test-store setup for checks that need a server.

### Keep evidence after an interrupted notebook operation

Keep the package index, operation approval and any run or query identifier.
Ask the workspace operator to establish whether the recorded operation is
still running, failed, or finished. Preserve the workspace status and the
last operation report. Use the read-only check with the appropriate previous
and proposed selections to establish the target content. If the status or
target remains uncertain, leave the operation open and defer dependent
writes. Repeat a write only under the approved recovery procedure.
Automated resume, repeat-submission detection and the target-environment
recovery rehearsal remain open. [Target recovery checks](../KNOWN-OPEN-ITEMS.md#checks-for-the-target-deployment-tools)

### Trace the 1.2 store runner

The [runner file ledger](../migration/kpi-store-runner-files.csv) traces
the runner and its tests at `ddf6b68`. The old runner started from a
cleared discovery report when one was pending, built a ZIP, submitted a
Databricks run and continued through the other store steps. The current
runbook uses a verified package and explicit operations.

| 1.2 runner behavior | Current procedure |
| --- | --- |
| Review a blocked report, cut the release and run the checks | Retain the exact expected and observed files, comparison and review. Resolve required differences before staging a correction. For a reference correction, approve the source and build the intended package version with its dependency changes. Run and save the [repository check](#verify-the-repository-before-rehearsing-the-release) and package checks. [Discovery records](discovery-records.md) · [Version and dependency checks](../batches/B72-release-package-inputs/README.md#rehearse-a-version-change) |
| Create a reproducible ZIP without local settings, caches or secrets | Assemble the selected package from its checked source and keep its index and skills receipt. Audit the release contents and file map before distribution. Keep login files, workstation data and temporary outputs outside the package. The indexed tree supplies the checked inputs. The former all-files ZIP and the runner's local secret scan remain part of the 1.2 workflow. [Release inventory](../batches/B66-release-file-map/README.md) · [Package assembly](../batches/B72-release-package-inputs/README.md) |
| Create a workspace volume, upload the archive and launch a serverless run | The owner supplies the approved workspace, package and dedicated target. Import and run the indexed notebook through the approved workspace procedure. Workspace provisioning and archive upload are outside the indexed notebook. Save any workspace run ID and its result with the operator evidence. [First Databricks load](README.md#first-databricks-load) |
| Stop on blocked or failed work, retry a run and retain its reports | Keep the original input files, step, exit result and report. Stop before a dependent write when a prerequisite fails or the state is unknown. Use the manual [interruption evidence steps](#keep-evidence-after-an-interrupted-notebook-operation). The old runner stored its job and step IDs locally and could resume polling. The current process still needs target-environment recovery implementation and rehearsal. [Databricks recovery](README.md#check-replace-or-reset-the-databricks-table) |
| Run Fuseki, local Neo4j, Enterprise copy and sync in order | Use the file-only plan and disposable rehearsals first. After approval, use the dedicated store procedures for their exact selections and targets. Save an observation for each target and compare the four reports. Any omitted check remains outstanding. [Rehearsal order](#rehearse-in-order) · [Store report comparison](README.md#compare-the-store-check-reports) |
| Run selected steps or a dry run, then give a summary | Use each documented file-only plan to check its inputs. Record which steps ran, passed, failed or were deferred, and keep their original logs. A successful plan covers its declared inputs. Read-only checks of saved reports cover their observed stores and scopes. [Projection evidence](README.md#retain-the-indexed-inference-outputs-with-the-release) · [Saved report tests](../batches/B72-release-package-inputs/test_sync_store_reports.py) |

The operator evidence replaces the old combined runner summary. Keep
reviewed package versions, the operation approval, observed store identity,
and before-and-after evidence together. Verify the failed operation and
its effects before resuming dependent steps. Use the approved store
replacement or recovery procedure for rollback.

### Trace the 1.2 local Neo4j loader

The [Neo4j loader ledger](../migration/kpi-store-neo4j-loader-files.csv) records the old loader and its tests at `ddf6b68`. The old command selected the newest packages, ran the reference load and model steps, then wrote one store marker after checking the graph and release records.

| 1.2 loader behavior | Current procedure |
| --- | --- |
| Select inputs and prepare the projection | [Build from the verified index](README.md#build-the-projection-from-the-verified-package-selection). Keep the completion receipt, source records and reversible RDF. [Projection tests](../batches/B72-release-package-inputs/test_indexed_projection.py) |
| Protect the local database and verify a load | [Rehearse on two disposable databases](README.md#rehearse-the-projection-in-disposable-neo4j-databases). Before loading, the rehearsal checks that the two login URIs differ, and checks each database's ID, emptiness, Neo4j version and edition, and plugin procedures. Its projection driver steps write and check module tags on the source and check them on the copy. The rehearsal checks that the copy reported the graph hash recorded in the load report, and checks the q01a answer on both databases before the reset. Keep the source and target model reviews, load report and both read-only checks. The rehearsal keeps its copies of the login files in a `driver-` folder in `--work` and deletes it when it ends. [Rehearsal tests](../batches/B72-release-package-inputs/test_rehearse_neo4j.py) |
| Use the store marker and reports to decide whether to load again | Use the [read-only reference check](README.md#check-the-neo4j-projection-without-writing) and retain its graph hash and load report. After approval, [copy to an empty database](README.md#copy-the-reference-to-an-empty-neo4j-database-after-approval) or [replace a verified copy](README.md#replace-a-verified-neo4j-reference-copy-after-approval). Each procedure says what it checks before it writes. Use the [indexed module provenance](README.md#read-module-provenance-and-copy-evidence) for the earlier release records. [Replacement tests](../batches/B72-release-package-inputs/test_replace_neo4j_projection.py) |
| Load Logical Model and Technical Graph records and recover after failure | Use the [approved model overlay procedures](README.md#operate-a-logical-model-overlay-after-approval) for the Logical Model and the [reviewed Technical Graph procedure](README.md#change-a-reviewed-technical-graph-overlay) for the Technical Graph. Keep their evidence with the reference check. If a target write is interrupted, use the recovery steps for the copy or replacement above. Verify the dedicated database and save its inspection before any separately approved reset. |

Keep the 1.2 force flag and store marker with the frozen workflow. A passing disposable rehearsal resets its source and target. Record how the approved target operation will obtain a verified source graph before attempting its first copy. The first approved target load and recovery rehearsal remain open.
