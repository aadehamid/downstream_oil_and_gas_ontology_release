# Projection preflight

The reference ontology uses RDF as its master format. The Neo4j projection uses qualified-relation nodes under Rule 4a (DSBP-DEC-0036). Run the projection design checks before preparing a store load.

The [reference profile](reference-profile.json) lists the required ends for each qualified record it checks. The profile uses the exact-one endpoints from the Market Data and Party shapes for series legs, party roles, party relationships and site brand assignments (DSBP-DEC-0177). It also uses the Party and Technical Graph shapes for customer classifications, reported measures and check observations (DSBP-DEC-0182).

The profile reads the object class for `consumes` and `produces` from the pinned Data Product shape. The checker verifies that the active shape targets all subjects of each link and requires an IRI of the expected class. It checks the types already in the RDF graph and leaves the global ranges absent (DSBP-DEC-0186).

Use an assembled bundle with its [staged skill files and receipt](../batches/B71-skill-bundle/README.md). Run this command from the source checkout. Set `preview` to the assembled preview folder.

```sh usage=ds_business_process/batches/B72-release-package-inputs/projection_preflight.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview
```

For a reviewed prerelease selection, use its unmarked index and pass `--candidate`. For issued packages, omit both phase flags. The check verifies the package files and skill receipt. It runs the bundled checker against copies of the verified inputs in a temporary directory outside the bundle and source checkout. The version pins come from the index. The command checks that each Turtle graph names the ontology and version in its pin. The command examines files and never opens a store connection.

Exit status 0 means the selected packages pass the projection design rules. Status 1 reports design findings. Status 2 reports invalid inputs or a check that could not run to completion. A passing preflight is required before the projection rehearsal. Inference, Neo4j projection and store comparison are later rehearsal steps.

## What each store receives

| Target | Package material | Verification |
| --- | --- | --- |
| Fuseki | The indexed package's Turtle files, including module content, shapes, catalogs and additional Turtle graphs. | Compare the dataset hash with the selected package. Replay the saved Core taxonomy answer. |
| Neo4j | An indexed projection of RDF content and retained inferences. The projection uses the packaged shapes for validation. | Compare source and target graph hashes and replay the saved Core taxonomy answer on both servers. |
| Databricks | Rows that encode the indexed RDF dataset. | Reconstruct the dataset from the rows and compare canonical hashes offline. |

Keep the package index with the results. It identifies the exact selection used to compute each reported hash. The procedures below describe the reports to retain from each run.

## Derived projection inputs

Set `authority` to your project's HTTPS authority for the generated identifiers. Set `derived` to a new directory beside the bundle. The RDF store tool assigns identifiers under `/.well-known/genid/` using RDF Dataset Canonicalization. [W3C RDF 1.1, replacing blank nodes with IRIs](https://www.w3.org/TR/rdf11-concepts/#section-skolemization) · [W3C RDF Dataset Canonicalization](https://www.w3.org/TR/rdf-canon/)

```sh usage=ds_business_process/batches/B72-release-package-inputs/projection_preflight.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview --skolem-authority "$authority" --derived-out "$derived"
```

The command proves that reversing the generated identifiers recovers the source graph. It treats plain strings as `xsd:string` and compares language tags in lowercase. It preserves lexical forms for numbers and other typed values. [RDF 1.1 literal terms](https://www.w3.org/TR/rdf11-concepts/#section-Graph-Literal) It checks the derived graphs with the packaged shapes and records the source and output hashes in `derived-inputs.json`. The manifest records the package phase and the projection design check's exit status. The directory includes the effective `projection-config.json` used for the check and the manifest records its hash. Use status 0 as the gate for projection design readiness.

The [Neo4j JSON Schema](neo4j-spec-schema-1.1.0.json) is the publisher's version 1.1.0, retained byte for byte for offline verification of the graph specification export. [Neo4j Ontology Graph Specification](https://neo4j.com/docs/ontology-graph-spec/)

## Export the Neo4j graph specification

Use the selected package tree, its index and the staged skills receipt. Set `spec_file` to a new file outside the bundle and checkout. The example uses a marked preview.

```sh usage=ds_business_process/batches/B72-release-package-inputs/export_neo4j_spec.py
uv run --no-project --with rdflib==7.6.0 --with jsonschema==4.26.0 python -B \
    ds_business_process/batches/B72-release-package-inputs/export_neo4j_spec.py \
    --release-tree "$bundle" --index "$index" --out "$spec_file" --preview
```

The export runs the shipped projection skill's class mapping in a separate Python process. It records node labels, typed properties, relationship endpoints and any RDF identifiers and annotations the mapping can carry. A relationship type can have several endpoint pairs. The export uses the loader's array rule over the original packaged shapes and data. The export follows active targets and checks unconditional prohibitions and class restrictions on a predicate's subjects and objects. The omission notes flag constraints such as alternatives and complex paths that require SHACL validation. Use packaged SHACL for validation and the disposable database rehearsal to see what a load creates. [SHACL targets and constraints](https://www.w3.org/TR/shacl/) · [Neo4j model and schema](https://neo4j.com/docs/ontology-graph-spec/format/reference/model/)

The JSON records the source commit and the digests of the index, skill receipt, effective profile, exporter, helper files and schema. The mapper omits `xsd:dateTime` when it cannot choose one Neo4j temporal type. RDF dates and times can carry an explicit timezone or omit it. [XML Schema dateTime](https://www.w3.org/TR/xmlschema11-2/#dateTime) · [Neo4j temporal values](https://neo4j.com/docs/cypher-manual/current/values-and-types/temporal/)

Repeat the command with `--verify` to compare the existing file with a fresh export. Exit status 1 means the files differ. Use the checkout and package selection that produced the file.

To include the design in the release assembly, use `--stage` in place of `--out "$spec_file"`. This writes `projection/neo4j-spec.json` under the bundle directory and refuses to overwrite an existing file. The exporter must match the source commit in the index. Run again with `--stage --verify` to check the staged file. The [file migration audit](../batches/B66-release-file-map/README.md) checks the staged bytes before crediting the predecessor's graph specification.

## Inspect the package-based run plan

Inspect the plan for the complete package selection. The pin file gives one module and version per line. The commit identifies the source of the assembled selection. Keep the template, generated configuration and outputs in an operator directory outside the checkout and the assembled release. Use a scratch copy of the assembled tree for this inspection. Use Python's `-B` option to avoid writing bytecode files into that copy. [Skill receipt and assembly](../batches/B71-skill-bundle/README.md)

For a file-only plan, prepare `plan-template.json` in the operator directory. Put the effective projection profile from the preflight beside the template. Compare the profile pins with the pin file before you run the command. The index builder fills the run configuration from the pin file. It does not compare the profile. The runner resolves the template paths against the directory of the generated run configuration. Set `robot_jar` to include `project` in the plan. The plan checks the presence of the setting. The actual run checks the jar hash and needs Java. [ROBOT prerequisite](../../skills/ontology-to-lpg/references/running.md)

```json parse
{
  "projection_config": "projection-config.json",
  "robot_jar": "robot.jar",
  "separator": "_",
  "out": "outputs"
}
```

Set `bundle` to the scratch copy of the assembled package directory, `work` to the operator directory, `pins` to the reviewed pin file and `commit` to the source commit. Use the source checkout to generate the run configuration.

```sh usage=ds_business_process/batches/B72-release-package-inputs/build_index.py
python3 -B ds_business_process/batches/B72-release-package-inputs/build_index.py \
    --source "$bundle" --pins "$pins" --commit "$commit" \
    --out "$work/package-index.json" --store-template "$work/plan-template.json" \
    --store-run "$work/run.json"
```

Use the copy of the driver from the staged skill receipt to inspect the two file-producing steps. The driver defaults to external store mode when the template gives no store mode.

```sh usage=skills/ontology-to-lpg/scripts/run_projection.py
uv run --no-project --with rdflib==7.6.0 python -B "$bundle/skills/ontology-to-lpg/scripts/run_projection.py" \
    --config "$work/run.json" --only project,graph-type --plan
```

Expect `project` and `graph-type` to be marked to run. The plan skips every other step and leaves the output directory absent. Use the indexed projection command below to check whether the data can project.

## Build the projection from the verified package selection

From the checkout for the commit named in the package index, set `index` to the index for the selected bundle, `authority` to the HTTPS authority for generated identifiers, `robot` to the pinned ROBOT jar and `output` to a new directory outside the checkout and package. Pass `--preview` for an explicitly marked preview. Use `--candidate` for an unmarked prerelease selection. Omit both flags for issued packages.

Use a Python package registry or prepare uv's cache before working offline. Cache the command's pinned dependencies and the projection driver's Python environment. The driver uses RDFLib, PySHACL and the Neo4j Python driver during the file-only build. The build opens no store connection. [Projection skill prerequisites](../../skills/ontology-to-lpg/references/running.md)

Set `authority` to a scheme and host, such as `https://example.org` for a disposable rehearsal. Use the same authority in each run that compares generated identifiers. The command appends `/.well-known/genid/` to form the identifier prefix.

```sh usage=ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py \
    --release-tree "$bundle" --index "$index" --profile ds_business_process/projection/reference-profile.json \
    --skolem-authority "$authority" --robot-jar "$robot" --out "$output" --preview
```

The command copies the verified index to `package-index.json`. It keeps the original manifests, catalogs and shapes under `source-records/` and writes the reversible RDF copy under `derived/`. The two projection steps use that copy with the original shapes.

Read `indexed-projection.json` for the source commit, the input and output hashes, and the tools used. The projection manifest records the ROBOT and ELK versions specified in the reference profile. The completion receipt binds the effective profile, the committed operator scripts, the exact jar, and the receipt for the staged driver. The command writes it after both steps pass and their manifests agree with the selected inputs. Retention checks the profile and script hashes against the indexed Git tree. A failed run can leave diagnostic files without this record. Use a new directory for each retry. The live procedures below check loading, comparison and reset against the selected package.

The driver writes an advisory statement and an omission list in `projection/graph-type.cypher`. It generates that file without sending the statement to Neo4j. Applying graph types requires Neo4j Enterprise Edition with Cypher 25. Neo4j introduced graph types in 2026.02 and made them generally available in 2026.06. A graph type constrains only its listed elements. Check the omissions before you rely on a constraint in the graph. [Neo4j Graph Type reference](https://neo4j.com/docs/cypher-manual/25/schema/graph-types/)

## Replace predecessor projection inputs

Use the package index to see which graphs the projection reads. Each selected module names its content, shapes, catalog and manifest, with hashes. The preflight checks the reference profile against that selection and creates the effective configuration. The indexed runner saves the index, original package records, derived RDF and generated run configuration. Use the index to verify the original content files in the input bundle.

| Predecessor role | 1.0 location |
| --- | --- |
| Print the module, shapes and package paths | [Package index builder](../batches/B72-release-package-inputs/build_index.py) and the verified index it writes. |
| Configure Rule 4a for the reference ontology | [Reference profile](reference-profile.json) and the effective configuration the preflight derives from it. |
| Generate the file-only run settings | [Indexed projection driver](../batches/B72-release-package-inputs/run_indexed_projection.py) and its saved `offline-run.json`. |
| Verify that the runner reads the pinned inputs | [Package index and driver-plan tests](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) and [indexed projection tests](../batches/B72-release-package-inputs/test_indexed_projection.py). The file-only rehearsal also runs the staged driver against the verified package. |

Use the file-only steps above to rehearse the RDF transformation, inference and advisory property graph statement. The procedures below rehearse local Neo4j and Fuseki. Use the [Databricks notebook steps](#first-databricks-load) for the dedicated Delta table. Target settings, store markers and deployment recovery still need migration. The Fuseki rehearsal below verifies the indexed RDF selection in a fresh local dataset. The [migration ledger](../migration/projection-files.csv) records the predecessor projection overview and its HTML edition. The [store runbook](ontology-stores-runbook.md) traces the predecessor setup and use. The clean runbook rehearsal and target checks remain open. The file-only command writes its results outside both the source checkout and the input bundle.

## Trace to the predecessor skill run

The protected 1.2 baseline retains the earlier inputs, run settings, tests and operator guide. Use the verified package index for inputs in 1.0. Keep run settings and outputs in the operator directory. [Migration baseline](../GOAL.md)

| Predecessor section | Current procedure |
| --- | --- |
| What is here | The reference profile supplies the projection rules, the package index supplies the graph paths and versions, and the indexed runner saves the effective run configuration. The saved walks and the login example are separate inputs. [Replace predecessor projection inputs](#replace-predecessor-projection-inputs) · [Saved graph walks](#saved-graph-walks) · [Login example](neo4j-login.example) |
| Running it | Inspect the file-only plan, then build from the verified selection. For a store rehearsal, use separate test endpoints and check the receipts before reset. The first Databricks load uses the indexed package in the owner's notebook. [Inspect the plan](#inspect-the-package-based-run-plan) · [Build the projection](#build-the-projection-from-the-verified-package-selection) · [Store rehearsals](#rehearse-the-projection-in-disposable-neo4j-databases) |

The [index tests](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) prove that the selected graph, shapes, catalog and manifest paths resolve and match their recorded hashes. They pass the selected files to the actual driver and verify that inspecting a plan creates no output. The [projection tests](../batches/B72-release-package-inputs/test_indexed_projection.py) check the saved file-only configuration and the graph relationships that each reference walk exercises. The protected baseline retains the company-specific walk.

The file-only build checks that the derived graphs can be reversed back to the verified source. For recovery from a store export, retain the source package and compare the export with it before rebuilding any projection. The full target recovery procedure still needs a rehearsal. [Derived inputs](#derived-projection-inputs) · [Store and deployment gaps](../KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)

## Saved graph walks

The [saved walks](exploration-walks.json) give the projection skill's comparison command a starting IRI and hop limit for each question. Each walk follows relationships in both directions. Use the same projected RDF files, graph names, prefixes and retained inferences on both stores. Capture the comparison before resetting either store. [Projection skill run configuration](../../skills/ontology-to-lpg/references/run-config.md)

| Earlier walk | Reference starting point |
| --- | --- |
| Process across modules | Regional Optimization has incoming links from KPI measures. |
| Value stream end to end | Order to Cash has links to its stages. |
| Measure back to its processes | Refined product spot price has the successor measure's process links. |
| Core process | The migrated Core process still has its taxonomy parent. |
| Organization role | Credit analyst is a defined role type. |
| KPI measure | Refinery throughput is a defined measure. |
| Data product | The Data Product profile links to its standard vocabulary. Individual company products belong in the company layer. |
| Value-stream step | Deal negotiation and capture links to the Core processes it realizes. |
| System | Terminal automation is a capability in the reference model. Individual system deployments belong in the company layer. |
| Lane | Front office is a member of the office lane scheme. |
| Customer lifecycle stage | Onboarding links to its processes. |
| Market-data series | The NYMEX crack spread series links to its legs. |
| Integration rule | The measure relationship carries a process placement rule. |
| Company reference fact | The pinned predecessor retains that walk and its start. |

The tests verify that every reference start has a relationship of the kind the walk is meant to examine. Use the [Neo4j rehearsal](#rehearse-the-projection-in-disposable-neo4j-databases) with its `--fuseki-jar` option to compare both Neo4j databases with a fresh in-memory Fuseki dataset before resetting them. Use the pinned jar from the [Fuseki procedure](#rehearse-the-release-in-fuseki). The run reads the saved walks from the indexed Git commit and writes two comparison reports in the rehearsal output. Each report must show matching nonempty walks and a matching module map. The rehearsal receipt records both report hashes. With `--plan`, check the jar and verify that the plan includes `explore` without connecting to a store.

## Retain the indexed inference outputs with the release

After the offline driver completes, set `output` to its result directory. Run the retention command against the same assembled package and index. Pass `--preview` only when using a preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/retain_projection_outputs.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/retain_projection_outputs.py \
    --run "$output" --release-tree "$bundle" --index "$index" --preview
```

Use the same source checkout as the offline run. The retention command checks the staged skill, original package records, reversible RDF, run configuration and both driver manifests. It copies the completion receipt and kept inferred triples into a new `projection/offline/` folder. Keep the working run directory. It contains the evidence needed to repeat the transfer checks. The file migration audit checks the retained receipt and inference bytes against the selected package and staged skills.

## Rehearse the projection in disposable Neo4j databases

Use the source checkout, bundle, index and output directory from the verified file-only run. Keep that output in its original directory. Install Python 3.11 or later and uv.

1. Prepare two fresh, disposable Neo4j Community 2025.06.2 servers outside the checkout and package. Bind each to `127.0.0.1` on a different Bolt port. Reserve both servers for this rehearsal.
2. Install the pinned n10s and APOC Core jars on the source server. Apply the source server settings in the plugin instructions before starting it. Leave both plugins off the target server. [Plugin downloads, checksums and server settings](../../skills/ontology-to-lpg/references/running.md)
3. Make two private copies of the [Neo4j login example](neo4j-login.example) outside the checkout and package. Set each server's port and username. Add a line that assigns its password to `NEO4J_PASSWORD`. Use unquoted values without leading or trailing spaces. Set `source_env` and `target_env` to their paths.
4. Set `bundle`, `index` and `output` to the inputs from the file-only run. Set `plugins` to the source server's plugin directory and `neo4j_work` to a new directory outside the checkout and inputs.
5. To compare saved walks across both databases and Fuseki, install Java 21 or later and set `fuseki_jar` to the pinned jar. Omit the entire `--fuseki-jar` option if you only need the Neo4j load, copy, competency question and reset. [Fuseki prerequisites](#rehearse-the-release-in-fuseki)
6. Run the command. Add `--preview` for a marked preview. For a file-only plan, omit both login options and add `--plan`.

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_neo4j.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_neo4j.py \
    --release-tree "$bundle" --index "$index" --run "$output" --plugins "$plugins" --work "$neo4j_work" \
    --source-env "$source_env" --target-env "$target_env" --fuseki-jar "$fuseki_jar"
```

The command checks that the endpoints lead to two distinct databases with no data, constraints or user indexes. It checks the running Neo4j kernel on both servers and the n10s and APOC versions on the source. It loads and checks the source graph, verifies its module tags and copies it to the target. The driver compares the source and target graph hashes. The rehearsal records the matching hash, the checked versions and the hashes of the load and model review reports. Both databases must return the saved answer for the Core parent-child question. The command then deletes the rehearsal data and removes the URI uniqueness constraint it created. It verifies that each database has no data, constraints or user indexes. Keep `rehearsal.json` and the projection reports for release review. Dispose of both test servers after the run.

The second local database rehearses the copy step for an enterprise environment. The target environment and Databricks have their own operating procedures.

### Rehearse a Logical Model overlay

Build two distinct canonical N-Quads datasets with the [Logical Model adapter](../ontology/logical-model/README.md) and review their SHA-256 digests. Add `--model-dataset "$model_dataset" --model-sha256 "$model_sha256" --replacement-model-dataset "$replacement_model_dataset" --replacement-model-sha256 "$replacement_model_sha256"` to the disposable Neo4j command above. Set each variable to the reviewed file path or digest. With `--plan`, the command verifies both model selections from files and records their digests.

In each disposable database, the command checks that the overlay is empty, loads the initial selection, repeats the load, and checks the replacement selection. It detects a duplicate marker and refuses a reset for a different selection. It replaces only an overlay that matches the reviewed previous selection, then checks the result and resets it to empty. Repeating a load, replacement or reset leaves the graph as it was. The command checks the reference graph hash and database identity before and after each change. Keep `rehearsal.json` and the two `*-model-check.json` reports. They capture the replacement selection before the reset.

### Rehearse a Technical Graph overlay

Prepare two distinct [reviewed Technical Graph selections](../ontology/technical-graph/README.md#plan-the-technical-graph-projection-for-neo4j) for the same deployment namespace and reference package. Add `--technical-dataset "$technical_dataset" --technical-sha256 "$technical_sha256" --replacement-technical-dataset "$replacement_technical_dataset" --replacement-technical-sha256 "$replacement_technical_sha256"` to the disposable Neo4j command. Add `--with sqlglot==30.31.0 --with pyyaml==6.0.3` to the uv dependency options for the Technical Graph validator.

The command rehearses load, check, replacement and reset in both disposable databases. Each write checks the database identity, reference content and Logical Model before and after the change. If you also supply the Logical Model selections, it uses the replacement Logical Model as the fixed companion for these checks. Keep `rehearsal.json` and both `*-technical-check.json` reports with the release evidence. The two check reports capture the replacement overlay and its selected companion before reset. Target-store operations follow owner approval.

### Check the Neo4j projection without writing

Use the package index, the verified offline projection and the saved Neo4j load report. The check verifies the report against the projection's input fingerprints, runtime versions and separator before opening a store session. Set `bundle` and `index` to the selected package and its index, `output` to the verified offline projection directory and `load_report` to the report retained from the load.

```sh usage=ds_business_process/batches/B72-release-package-inputs/check_neo4j_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/check_neo4j_projection.py \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" --preview --plan
```

The plan returns the expected graph hash without opening a store connection. Use `--preview` only with a marked preview. After approval, select the reviewed package and use `--login "$login_file"` in place of `--preview --plan`. Set `login_file` to the operator's settings file outside the checkout, bundle and projection folder. Use its four Neo4j settings to name the database and a read-only account. Use a verified TLS URI for a remote server and keep the target free of writes during the comparison.

To check a Logical Model overlay as well, add `--model-dataset "$model_dataset" --model-sha256 "$model_sha256"` using the reviewed dataset and digest. The same read transaction checks the reference graph and the overlay.

To include a Technical Graph, add `--technical-dataset "$technical_dataset" --technical-sha256 "$technical_sha256"`. Add `--with sqlglot==30.31.0 --with pyyaml==6.0.3` to the uv options. The same read transaction checks the reference and each selected overlay. Run the check during a window without writes. Keep the complete JSON report with the load evidence so the overlay result stays with the database identity and reference check.

The check compares the live `:Resource` graph, including relationship endpoints and properties, with the saved graph hash. It returns 0 for a match, 1 for different graph content and 2 when verification cannot complete. Use it for both projection copies. Check the separate [Fuseki](#check-a-dedicated-local-dataset) and [Databricks](#check-replace-or-reset-the-databricks-table) procedures for RDF content. [Python driver read transactions](https://neo4j.com/docs/python-manual/current/transactions/)


### Operate a Logical Model overlay after approval

Use this procedure for one Neo4j database at a time. Use the rehearsed Neo4j 2025.06.2 server, which supports dynamic labels and relationship types. Obtain an exclusive writer window for the database and take a backup under the site's recovery procedure. Save a fresh reference-only check using the procedure above. Use the verified release, projection and its load report from that check. Keep the backup, both model datasets when replacing, and the checks outside the release.

Set `model_dataset` and `model_sha256` to the selected canonical N-Quads file and its reviewed SHA-256 digest. Use the command below for a first load. With `--plan`, it verifies the files and reports the intended selection without connecting. Add `--preview` only when planning against a marked preview.

```sh usage=ds_business_process/batches/B72-release-package-inputs/operate_neo4j_models.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/operate_neo4j_models.py load \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --model-dataset "$model_dataset" --model-sha256 "$model_sha256" --plan
```

To apply the approved operation, use `--login "$write_login_file" --reference-check "$reference_check"` in place of `--plan`. Set `write_login_file` to the operator's private login file and `reference_check` to the saved reference-only observation. The command checks the live database identity and reference graph hash against that observation. The transaction changes only the model overlay and has a two-minute server timeout. After load or replacement, run the read-only check with the model arguments and retain a matching report. After reset, check with the removed model. Retain the report showing a matching reference graph and `modelOverlay.observed.empty` set to `true`. The check exits 1 because the removed model is absent.

| Operation | Selection |
| --- | --- |
| `load` | Use the model to add. The overlay must be empty or already match that selection. |
| `replace` | Use the new model. Append `--previous-model-dataset "$previous_model_dataset" --previous-model-sha256 "$previous_model_sha256"` for the exact model already present. Both datasets must use the same reference release. |
| `reset` | Use the model to remove. The overlay must be empty or match that selection. |

The operation exits 0 when it confirms the outcome, 1 when the transaction refuses the change, 2 for invalid inputs, and 3 when the result is unconfirmed. If the connection drops or the command cannot confirm the result, check the reference and model contents before retrying. A read-only check can compare the database with the old and new selections. If the old selection matches, retry with the same inputs. If the new selection matches, retain that check as evidence. For a reset, the model check should report an empty overlay. If neither selection matches after a failed replacement, keep the writer window and use the saved reports and the site backup to recover. A model operation refuses an unexpected graph and never deletes it to force a retry.

### Change a reviewed Technical Graph overlay

Use the [same operator command](#operate-a-logical-model-overlay-after-approval) with `--technical-dataset "$technical_dataset" --technical-sha256 "$technical_sha256"`. Add `--with sqlglot==30.31.0 --with pyyaml==6.0.3` to the uv options. For `replace`, add `--previous-technical-dataset "$previous_technical_dataset" --previous-technical-sha256 "$previous_technical_sha256"` for the reviewed graph already present. Both graphs must use the same deployment namespace and reference package. For `reset`, supply the graph to remove.

If a Logical Model is present, pass its path and digest in the current model options. The operation verifies the model around each write. Start with `--plan` and use the saved reference-only check when applying an approved change. After a load or replacement, retain the complete read-only report with both overlays selected. After reset, check with the removed Technical Graph to verify `technicalOverlay.observed.empty`, and keep the reference and Logical Model results with it.

### Inspect and clear a dedicated Neo4j database after approval

Use this procedure to prepare an approved dedicated database for a clean reload. The inspection counts the full database, including deployment overlays and plugin records. The reset clears those records and keeps the database schema. Back up the dedicated database under the deployment's recovery plan and review the inspection, including its database identity, node labels and counts, before authorizing the reset. Keep exclusive write access during inspection and reset.

Set `bundle`, `index`, `output` and `load_report` to the verified package and saved projection evidence. Set `write_login_file` to the operator's private login. Save the inspection in the private operator workspace.

```sh usage=ds_business_process/batches/B72-release-package-inputs/reset_neo4j_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/reset_neo4j_projection.py inspect \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --login "$write_login_file"
```

For a file-only check, keep `inspect`, replace the login option with `--plan` and add `--preview` for a marked preview. For an approved reset, change `inspect` to `reset` and add `--inspection "$inspection"` using the exact saved inspection. The server checks the database identity, full contents and schema in the same transaction that clears the database. The result records zero nodes and relationships and the preserved schema fingerprint. Repeating the same reset returns an empty result when the database identity and schema still match. After a connection failure, inspect the named database before retrying or reloading.

### Reset only the verified Neo4j reference graph

To keep unrelated data in the named database, add `--reference-only` to both
the inspection and the approved reset. The inspection records the complete
database fingerprint and any relationship between reference content and
other nodes. Use only the saved inspection for the same scope and database.

The reset refuses connections between reference content and other nodes.
Remove approved deployment overlays through their own procedures before
making a fresh inspection. Keep other writers stopped through the reset.
The transaction deletes the selected reference's internal relationships
and its nodes, verifies the remaining content, and retains the schema.
If a relationship still attaches to a selected node, Neo4j refuses the
deletion and rolls back the transaction.
[Neo4j DELETE](https://neo4j.com/docs/cypher-manual/current/clauses/delete/)

Choose the recovery procedure before resetting. If the copy database becomes
empty, save a fresh inspection and use the [first copy procedure](#copy-the-reference-to-an-empty-neo4j-database-after-approval).
It can reuse the existing schema. If unrelated data remains, the copy
command refuses the database. Use a separate approved recovery procedure
for that deployment. The projection loader for the source clears the
database before loading. Use it only in a dedicated database under the
approved source-load procedure.

### Copy the reference to an empty Neo4j database after approval

Use a dedicated Neo4j database on the target server and keep other writers
stopped through verification. Save the incoming [source check](#check-the-neo4j-projection-without-writing).
Run the [inspection](#inspect-and-clear-a-dedicated-neo4j-database-after-approval)
with the incoming package and the target login. Save its JSON as
`target_inspection`. The empty database reports zero nodes and relationships
and exits 1 because it does not yet hold the reference graph.

Set `bundle`, `index`, `output` and `load_report` to the verified incoming
selection. Run the file-only plan before applying the approved copy. Add
`--preview` only when planning with a marked preview.

```sh usage=ds_business_process/batches/B72-release-package-inputs/replace_neo4j_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/replace_neo4j_projection.py \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --first-copy --plan
```

For the approved operation, replace `--plan` with `--target-login "$target_login"
--source-login "$source_login" --source-check "$source_check"
--target-inspection "$target_inspection"`. The command checks the source in a
read-only transaction and checks source node and relationship tags against
the indexed packages. In one target transaction it verifies the saved database
identity, schema and empty contents, copies the reference, and checks the
result before it commits. Keep the report and a fresh target check. If the
connection fails, check whether the target holds the exact incoming graph
before retrying. The same inputs can confirm an exact copy without rewriting it.

### Replace a verified Neo4j reference copy after approval

Keep the incoming and previous package indexes, offline projections and validated load reports. Run a [read-only check](#check-the-neo4j-projection-without-writing) on the verified incoming source and an [inspection](#inspect-and-clear-a-dedicated-neo4j-database-after-approval) on the target holding the previous package. Keep both results with the approved operation.

The target must hold only the inspected reference graph. Preserve deployment inputs and use their reviewed overlay procedures to remove those records before inspecting a replacement target. Recheck and load the reviewed overlays for the new reference after a successful replacement. Keep other writers stopped through verification and use the deployment backup procedure before the change.

Set the incoming variables as in the read-only check and the `previous_` variables to the same items for the package currently held by the target. The file-only plan verifies both packages and saved load reports. Add `--preview` when both are marked previews. If the previous package uses different projection tools, add `--historical-previous`. Keep the commit named in the previous index in the source repository. The command stages that commit in a private checkout for the earlier file-only check.

```sh usage=ds_business_process/batches/B72-release-package-inputs/replace_neo4j_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with neo4j==6.4.1 python -B \
    ds_business_process/batches/B72-release-package-inputs/replace_neo4j_projection.py \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --previous-release-tree "$previous_bundle" --previous-index "$previous_index" \
    --previous-projection "$previous_output" --previous-load-report "$previous_load_report" --plan
```

After approval on issued packages, replace `--plan` with `--target-login "$target_login" --source-login "$source_login" --source-check "$source_check" --target-inspection "$target_inspection"`. Use the private logins and the two saved observations. The source is read in a read-only transaction. The command checks source node and relationship tags against the indexed packages. A single target transaction checks the prior content and database identity, replaces the reference graph, and compares the observed result with the incoming graph and its stored properties before committing. It keeps the target schema. Repeating a verified replacement makes no change.

Keep the operation report and the fresh target check for the incoming release. A refusal returns 1, invalid inputs return 2, and an unconfirmed result returns 3. If a connection fails during the change, run the read-only target check for both releases. A confirmed incoming graph completes the change. A confirmed previous graph allows the same operation to be retried after checking the saved inspection. Use the deployment backup procedure if neither report matches.

### Read module provenance and copy evidence

The copy writes the reference graph to a dedicated Neo4j database. Use the
verified package catalog for module version IRIs. Read each indexed package's
manifest and `dcterms:requires` statements for its exact dependency pins.
This is the field mapping from the predecessor's administrative records.

| Predecessor record | Current evidence |
| --- | --- |
| Module identity, version and dependency pin | Use the module RDF's ontology and version IRIs, the version in the index and the exact `dcterms:requires` targets. |
| Per-module release record | Use the individual indexed catalog for the module, version and download URL. The index pins the shapes hash. The validated load report records the overall conformance, constraints, violations and projection method. Use the copy's UTC start and finish from the operator log. |
| Readiness marker | Use the selected catalog for the dataset list and the catalog file hash pinned in the index for file identity. The load report retains the input fingerprint and expected graph hash. The target check records the live graph hash and node and relationship counts. Use the index for the release name and source commit, and the saved check for the target database identity. Record the check time in the operator log. |

Keep the package index, load report, copy operation report, fresh read-only
target check and operator log together in the restricted deployment evidence
directory outside the checkout and package. In the log, record the package
index SHA-256 digest and the database ID from the target check. Make sure
the target check and copy report identify the same database. Use the
workstation's UTC clock to record when the copy command starts and exits.
Run the read-only check after the copy exits. Record when the check command
exits. Add the SHA-256 digests of the two reports to identify the exact files
for those times.

Use this evidence for the release and readiness checks that previously read
an in-database release record and marker. For the predecessor sync check, use
[the saved store comparison](#compare-the-store-check-reports) and its
[readiness tests](../batches/B72-release-package-inputs/test_sync_store_reports.py).
Retain the evidence before directing readers to the new copy. Repeat the
read-only check after any write. Save each repeated check as a new file and
append a log entry with its UTC completion time, digest, package index
digest and verified target database ID. Keep the earlier check and entry. Use the exact-retry procedure if the copy outcome is
uncertain. The target transaction commits the graph. The subsequent read-only
check records the observed result.

Deployment consumer compatibility remains open. Before rollout, inventory
client queries and readiness checks that use the predecessor's administrative
nodes. Move them to the verified package metadata and saved target
observations, or retain their required interface in the deployment. Verify
this with the deployment owner. Use the separate deployment procedures for
Logical Model and Technical Graph overlays. The [overlay operation tests](../batches/B72-release-package-inputs/test_operate_neo4j_models.py)
check their verified reference binding and database scope.

DSBP-DEC-0285 and its [evidence record](../research/neo4j-copy-provenance.md) record the conditional delegated approval
on December 7, 2026. It requires a trace of the old records, verified package
inputs, target-bound evidence, and a check of consumer readiness. DCAT 3
section 1 leaves catalog deployment open. Section 6.5 describes a catalog
record as a registration in a catalog. PROV-O section 1 supports exchange
of provenance across systems. Neo4j documents the database transaction
separately from its default read isolation.
[DCAT 3](https://www.w3.org/TR/vocab-dcat-3/#Class:Catalog_Record) · [PROV-O](https://www.w3.org/TR/prov-o/#introduction) · [Neo4j transactions](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/) · [Neo4j concurrent access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)

## Rehearse the release in Fuseki

Use the assembled package tree with its package index and matching staged skills receipt. Start with the Git checkout for the release, Python 3.11 or later, uv and Java 21 or later. Obtain the [Jena Fuseki 6.2.0 server jar](https://repo.maven.apache.org/maven2/org/apache/jena/jena-fuseki-server/6.2.0/jena-fuseki-server-6.2.0.jar) and keep it outside the checkout and package. The rehearsal verifies the jar's SHA-256 against the pinned value.

Set `bundle` to the assembled package directory, `index` to its index, `fuseki_jar` to the jar and `fuseki_work` to a new directory outside the checkout and package. Supply `--preview` with a complete marked preview and its matching staged preview skills. For a reviewed release selection, use its package index and reviewed skills receipt and omit `--preview`.

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_fuseki.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_fuseki.py \
    --release-tree "$bundle" --index "$index" --jar "$fuseki_jar" --work "$fuseki_work" --preview
```

The command starts a new in-memory dataset on a loopback port. It verifies that the first load writes the package graphs and that the repeat load leaves them in place without a write. It checks the store hash and replays the Core parent-child question and answer from the package index’s Git commit. It resets the matching dataset and verifies through SPARQL that the dataset is empty. The command stops its own server and force-stops it if shutdown times out. Keep the four step reports and the Fuseki log as release evidence.

The version IRI names each primary module graph. A suffix names each shape, catalog or other Turtle file in the package. The collection catalog has its own graph. The command resolves relative Turtle identifiers against those package identifiers.

### Check a dedicated local dataset

The same loader can use a running Fuseki dataset dedicated to this release. Set `fuseki_dataset` to its dataset URL with an explicit loopback port. Run the command with `load`, `check` or `reset` as needed. The example uses a preview. Reserve the dataset for the release during load and reset.

```sh usage=ds_business_process/batches/B72-release-package-inputs/load_fuseki.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/load_fuseki.py check \
    --release-tree "$bundle" --index "$index" --dataset "$fuseki_dataset" --preview
```

The loader reports matching hashes when the store holds the selected release. A load of the same release takes no action. Reset compares the live data with the full selection before dropping the named graphs and checking the result. Any other graph or a different value stops a write.

### Replace a release in the dedicated Fuseki dataset

Keep both indexed packages. Set `previous_bundle` and `previous_index` to the package already loaded. Set `bundle` and `index` to the incoming package. The example uses two previews. Omit `--preview` when both are issued packages.

Reserve the dataset for this command during replacement. The command reads the running dataset and checks its hash against the previous package. This read is a separate request from the write, so other writers must stay stopped through the readback. If the contents match, one update request removes the previous graphs and inserts the incoming graphs. A transactional Fuseki dataset applies those operations together. The command then reads the dataset back and checks the new hash. [W3C SPARQL Update Services](https://www.w3.org/TR/sparql11-update/#updateServices) · [Apache Jena Transactions](https://jena.apache.org/documentation/txn/)

```sh usage=ds_business_process/batches/B72-release-package-inputs/load_fuseki.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/load_fuseki.py replace \
    --release-tree "$bundle" --index "$index" --dataset "$fuseki_dataset" \
    --previous-release-tree "$previous_bundle" --previous-index "$previous_index" --preview
```

Save the JSON report. An already current dataset returns `published: false`. A successful change returns `published: true` with both the previous hash and the new hash. To restore the previous package, swap the two package and index pairs and repeat the command. If a load or readback fails, compare the live dataset against both packages before retrying.

### Trace to the predecessor Fuseki loader

The predecessor combined server management and package loading in one command. The current rehearsal starts and stops its own in-memory Java process. Use the pinned jar, Java 21 or later on the command path, and a new work directory outside the bundle. The rehearsal writes its process log and comparison reports in that directory.

For a dataset that must survive a restart, provision a dedicated Fuseki service on loopback. Start the pinned jar with `--tdb2` and `--loc` pointing to a directory outside the bundle. Keep its service lifecycle with the local operator. Use the same indexed `check` command after restart to verify the data that persisted.

The package selection includes added Turtle graphs from the verified manifests. Reserve a separate dataset for deployment graphs. In the release dataset, the loader checks the full RDF hash before any replacement or reset. A graph outside the verified selection stops the write. To roll back a replacement, supply the installed and prior indexes in reverse order. Preserve both indexes and the reports with the operator's record.

The protected predecessor keeps the process-control and shared-dataset tests for its original command. Current tests cover disposable startup and shutdown, indexed graph names, protection of unexpected named and default graphs, and first load, repeat load, replacement and reset checks.

## Rehearse Databricks row encoding offline

Use the same verified dataset as the Fuseki load. The rehearsal encodes it as seven Delta table columns, reconstructs the RDF from those rows and compares the RDFC-1.0 hashes. The column layout uses Databricks string columns. Datatype and language apply where the RDF term requires them. The package dataset uses named graphs. [Databricks CREATE TABLE](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-table-using) · [RDF Dataset Canonicalization 1.0](https://www.w3.org/TR/rdf-canon/)

Start from the Git checkout and set `bundle` and `index` as for Fuseki. Pass `--preview` only for a marked preview. Save the JSON output in the rehearsal evidence.

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py \
    --release-tree "$bundle" --index "$index" --preview
```

Exit 0 means the row count and dataset hashes agree. The report gives the source commit, column names, row count and graph counts. Exit 1 means the comparison failed. The command runs entirely on local files. The first Databricks load remains an owner step. The first-load procedure below uses these rows. Staging, creation and readback still need verification in the target workspace.

### First Databricks load

The release owner runs this step after approval, from a Databricks notebook with a Spark session. Use the source Git checkout that contains the candidate commit and a local copy of its assembled package and unmarked package index. The notebook Python environment needs the pinned RDFLib and PyOxigraph versions from the dry run. Use an existing Unity Catalog schema and dedicate a table to this package. Keep exclusive write access to the target and this run's staging tables while the operation runs.

Import the [indexed package notebook](databricks-package-notebook.py) into Databricks and start with a fresh Python session. Run the widget cell, fill in the four settings below, and choose the action. The default `check` reads the selected table. The release owner chooses `first-load` after approval. Choose `replace` or `reset` after approving that operation. The notebook runs the selected action once and prints its report. For a replacement, also fill in the previous bundle and index.

To include a Technical Graph, use a notebook `%pip install` cell with the pinned dependencies in the [Technical Graph RDF procedure](../ontology/technical-graph/README.md#rehearse-the-technical-graph-in-rdf-stores). Restart Python in the notebook after installation. Set the notebook's `technical_dataset` and `technical_sha256` to the reviewed N-Quads path and digest. Set the model path and digest as well when the expected table includes a Logical Model overlay. The loader verifies the Technical Graph against the selected reference package before it calls Spark.

When replacing a selection, use the previous technical path and digest in `previous_technical_dataset` and `previous_technical_sha256`. Set the previous model widgets too if the table held that overlay. For `reset`, set `technical_dataset` and `technical_sha256` to the graph to remove. The notebook removes that graph and verifies the exact reference and selected Logical Model rows remain. To check after that reset, clear the two technical widgets and keep the reference and model selection. Keep the digest and operation report with the package evidence.

Record the workspace compute and, for serverless compute, its environment
version from the notebook's Environment panel. In the fresh session,
run `import sys`, `print(sys.version)` and `print(spark.version)`. Keep the results with the
setup record. Confirm that the required package versions are installed in
that session. Save the setup record with the operation report.

You can also run the following cells directly in a notebook.

Set `source_checkout` and `bundle` to their local paths in the notebook. Set `index` to the path to the reviewed package index and `target_table` to the three-part Unity Catalog table name.

```python skip reason="needs-client-server: uses the approved Unity Catalog target"
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(source_checkout) / "ds_business_process/batches/B72-release-package-inputs"))
from load_databricks_first import load_first

passed, report = load_first(spark, Path(bundle), Path(index), target_table)
print(json.dumps(report, indent=2))
if not passed:
    raise RuntimeError("The Delta dataset differs from the reviewed package.")
```

The loader verifies the package and skills receipt before contacting Spark. On retry with an existing table, it verifies the Delta format, absence of partitioning and the seven RDF string columns before comparing the rows. It creates a staging table, checks the reconstructed RDF, and creates the Delta target only if the staging dataset matches. If the target already exists, the entry point compares its RDF without writes. If another operation creates the target during the first load, the final create fails. The loader compares the completed table with the selected package and returns its hash and the source commit. Retain this report with the package index.

If the staging comparison fails, the target stays as it was. If the process stops or the staging drop fails, a staging table can remain. Check the report and confirm the table belongs to this run before removing it. If the final comparison fails, preserve the report and inspect the created table. Use the following steps for content sync, replacement and reset. Store markers, discovery and interrupted-run recovery are tracked separately. [Store and deployment gaps](../KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)

### Check, replace or reset the Databricks table

Use the dedicated unpartitioned Delta table and the notebook settings above. The check compares canonical RDF content with the selected package. Replace and reset require exclusive write access from the first comparison through final readback. Keep the reports and both package indexes when replacing a selection. The standalone statements preserve the table definition. [INSERT OVERWRITE](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-dml-insert-into) · [DELETE FROM](https://docs.databricks.com/aws/en/sql/language-manual/delta-delete-from)

Run the check against the package the table should hold. A missing table or a different hash returns `False`. The report records the comparison without updating a store marker.

```python skip reason="needs-client-server: uses the approved Unity Catalog target"
from load_databricks_first import check_table

passed, report = check_table(spark, Path(bundle), Path(index), target_table)
print(json.dumps(report, indent=2))
if not passed:
    raise RuntimeError("The work table does not hold the selected package.")
```

For an approved replacement, set `previous_bundle` and `previous_index` to the verified package currently held in the table. Set `bundle` and `index` to the approved replacement. Before overwriting, the operation checks the new staging table and checks that the live table still matches the previous package. If the live table already matches the replacement, it returns a check report without writes.

```python skip reason="needs-client-server: uses the approved Unity Catalog target"
from load_databricks_first import replace_verified

passed, report = replace_verified(
    spark, Path(bundle), Path(index), target_table,
    previous_bundle=Path(previous_bundle), previous_index=Path(previous_index),
)
print(json.dumps(report, indent=2))
if not passed:
    raise RuntimeError("The Databricks replacement comparison failed.")
```

To empty the dedicated table during an approved reset, use the exact package currently held. The operator checks all rows against that selection before clearing them and verifies the table is empty afterward. A missing or already empty table requires no write.

```python skip reason="needs-client-server: uses the approved Unity Catalog target"
from load_databricks_first import reset_verified

passed, report = reset_verified(spark, Path(bundle), Path(index), target_table)
print(json.dumps(report, indent=2))
if not passed:
    raise RuntimeError("The Databricks table still contains rows.")
```





### Trace the predecessor Databricks loader

The [loader file ledger](../migration/databricks-loader-files.csv) traces
the 1.2 Spark loader and its tests at `ddf6b68`. Verify the same reviewed
selection and target throughout each operation.

| 1.2 loader behavior | Current procedure and evidence |
| --- | --- |
| Gate Spark statements against read catalogs, system schemas and two write schemas | Scope the read-only discovery and review its findings separately. The loader validates the supplied three-part target name. It generates its own Spark statements for that table and its staging table. Use the approved principal and dedicated target. The 1.2 SQL gate, catalog allowlist and volume creation belong to the predecessor runner. [Discovery scope](#collect-deployment-metadata-and-lineage) · [First load](#first-databricks-load) |
| Select RDF graphs from the release catalog and keep their bases | Verify the complete package index. Read the selected content, shapes and catalogs into named graphs. Keep blank node scopes separate and check the selected files as they are read. Use the selected, verified RDF-store script. [Release and loader tests](../batches/B72-release-package-inputs/test_load_fuseki.py) |
| Stage the rows, compare the hashes, then load and read back | Stage the indexed RDF selection and compare the reconstructed graph before promoting it. On replacement, recheck the target table shape and its RDF contents after staging, before the overwrite. Keep exclusive write access through final readback. If a check fails after a write, save the report and inspect the target before retrying. [Replace and reset](#check-replace-or-reset-the-databricks-table) |
| Retain status, the release marker and table comments | Save the current operation report and a separate content check with the verified package index and target. A retry checks a valid existing table without writing again. The loader creates the seven RDF string columns. The earlier marker table, comment updates and per-run volume files are predecessor behaviors. Keep any approved target annotations with that deployment. [Compare saved checks](#compare-the-store-check-reports) |
| Decline loads on an unresolved discovery report | Before approving a target operation, keep the read-only discovery, reviewed comparison and any correction plan. The notebook does not rerun that workflow when asked to compare an existing table. Resolve required findings through the review before proceeding. [Review deployment findings](#record-a-review-of-the-deployment-findings) |

The loader attempts to remove its own staging table after success or
failure. If the report identifies a staging table it could not remove,
follow the staging recovery step under [First load](#first-databricks-load).
Keep the report and inspect the named table before cleanup.

### Trace the predecessor Databricks notebook

The [notebook file ledger](../migration/databricks-notebook-files.csv) traces
the notebook, tests and TOML compatibility helper at `ddf6b68`. Its
two-stage bootstrap checked and unpacked a release archive. The indexed
notebook reads an assembled selection and uses the operator's Spark
session. The current steps separate discovery, review and target operations.

| 1.2 behavior | Current procedure and evidence |
| --- | --- |
| Validate the TOML settings and unpack the exact hashed ZIP | Before the operation, check that the notebook's source checkout is clean and its commit matches the reviewed package index. Select the assembled package and its unmarked index. The loader verifies the selected package and the staged RDF tool before issuing a Spark request. It checks each indexed RDF file again as it reads the graph. [Indexed package checks](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) · [Store input tests](../batches/B72-release-package-inputs/test_load_fuseki.py) |
| Set up the notebook runtime and read TOML on Python 3.10 or later | Use a fresh session with the pinned packages described above and record the workspace's Python and package versions. The current notebook takes widget inputs and an indexed package. The original TOML fallback and its tests remain at the frozen commit for the old archive workflow. Check the selected target runtime as part of its rehearsal. |
| Discover and compare the deployment before deciding whether to load | Capture scoped inventory, lineage and any approved Genie configuration. Save the original reports. Run the comparison and resolve required decisions through the review procedure. Keep that evidence and the release owner's approval before running a target operation. The notebook's default `check` compares the current table to the package, while the separate deployment comparison checks expected objects and dependencies. [Discovery](#collect-deployment-metadata-and-lineage) · [Review](#record-a-review-of-the-deployment-findings) |
| Load through staging, read back the content and record status | Use the approved `first-load` action for a missing table. A valid existing table is checked without writes. Use the previous verified selection for replacement. Keep the operation report and independent readback with the approved index and target record. The current operation reports the source commit, target and content result instead of writing the old marker table. [Loader tests](../batches/B72-release-package-inputs/test_load_fuseki.py) |
| Build the Technical Graph from discovery, then load it | Export a reviewed Technical Graph separately from the retained evidence. Pass its path and digest when selecting the overlay. Use distinct approval for the overlay and verify its content and the reference content around the operation. [Technical Graph procedures](../ontology/technical-graph/README.md) · [Notebook overlay tests](../batches/B72-release-package-inputs/test_databricks_technical_overlay.py) |

The local notebook fixtures passed with Python 3.10 and 3.12. The
file-only tests and rehearsal cover selection, row encoding and the
operation logic. The intended workspace still needs its own runtime and
permission checks. The release owner runs the first target load after approval.

### Trace the predecessor Databricks settings

The [settings file ledger](../migration/databricks-settings-files.csv) traces
the 1.2 environment settings, example and tests at `ddf6b68`. Record the
approved environment and store target with the operator's private files.
Use the inputs below for the operation you run.

| 1.2 settings | Current procedure and evidence |
| --- | --- |
| `[release]` archive path and SHA-256 | Select the assembled package tree, its reviewed index and the matching source checkout. The index verifies the selected package files and the staged skills receipt supplies the verified RDF tools. Keep the reviewed index with the selection, even when transferring a copy of the tree. [Package checks](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) |
| `[databricks]` write catalog, schemas and volume | Supply the owner's approved dedicated `catalog.schema.table` and compare that value with the target record before running the notebook. Use the current selection's validated graph names to keep reference and overlay content identifiable. When the deployment uses separate tables, record the approved table for each operation. The old archive volume and two-schema convention describe the predecessor deployment. [Notebook settings](#first-databricks-load) · [Loader tests](../batches/B72-release-package-inputs/test_load_fuseki.py) |
| `[databricks]` read catalogs, `[names]` translations and `[skip]` patterns | List each allowed `catalog.schema` for discovery. Leave a schema out of the requested scope when it should not be read. Compare the saved inventory against full deployment table names. Record how an environment's names relate to the reference through the reviewed deployment mappings. The collector selects schemas. The old table-level wildcard exclusions do not run within a selected schema. If a schema contains tables the operator may not read, confirm the authorized visibility for the session before collecting. Leave the schema out and record the coverage gap if the scope is unclear. [Discovery scope](#collect-deployment-metadata-and-lineage) · [Comparison](#compare-intended-and-observed-deployment-metadata) |
| Optional `[databricks]` warehouse ID | The predecessor used this setting for the Databricks SQL statement calls in its sync and reset commands. Use the authorized Spark session for the current notebook's reads and any approved changes. Record its workspace and compute with the run. [Notebook procedures](#check-replace-or-reset-the-databricks-table) |
| `[genie]` selected spaces | Select the approved Genie space IDs for the read-only configuration capture. The current capture reads settings and authored SQL without executing that SQL. Run inventory and lineage collection through the operator's authorized Spark session. [Genie collection](#collect-genie-configuration) |

The predecessor recorded a single settings-file hash. Retain the reviewed
index, the target record and the input reports for each step. The comparison
records the exact expected and observed JSON hashes. Keep the target record
with the load and the read-only comparison. The notebook's qualified table
check validates syntax. The operator verifies that the name identifies the
approved target.

### Collect deployment metadata and lineage

Use the same source checkout with a Spark session that has read access to the two Unity Catalog information-schema views and the table and column lineage system tables. Import `discover` from `discover_databricks.py` and call `discover(spark, schemas)` with a list of explicit `catalog.schema` pairs. Save the returned dictionary as JSON outside the reference bundle. The collector reads metadata and lineage through parameterized SQL. [Databricks parameters](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-parameter-marker) · [Inventory tables](https://docs.databricks.com/aws/en/sql/language-manual/information-schema/tables) · [Lineage system tables](https://docs.databricks.com/aws/en/admin/system-tables/lineage)

The report retains each observed spelling and column position. Table lineage records the latest reported event for each observed source and target pair. The timestamp is in microseconds from the UTC epoch. Associated entity IDs keep their workspace, kind and spelling. Column lineage keeps the reported column names, including earlier names. Review that evidence before treating a name change as a rename. [Column positions](https://docs.databricks.com/aws/en/sql/language-manual/information-schema/columns) · [Timestamp conversion](https://docs.databricks.com/aws/en/sql/language-manual/functions/unix_micros)

On Databricks Runtime 16.2 or later, pass `include_metric_definitions=True` to describe each observed metric view in the selected schemas. The report records the definition as returned, along with the measure column names and the reported source when present. A missing, unreadable or mismatched description gets its own status. Keep the report with the deployment records because definitions can contain SQL, filters and identifiers. [JSON descriptions](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-aux-describe-table) · [Identifier parameters](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-names-identifier-clause)

Pass `include_builders=True` when the Spark session can read the Lakeflow jobs and pipelines system tables. The collector looks up only jobs and pipelines reported on the scoped lineage edges. It uses workspace and entity ID together, retains the most recent record available, and preserves recorded deletions. A missing or unreadable record and competing versions at the latest timestamp each have a report status. [Lakeflow system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs)

Retain the requested scope with the report. Each query observes what the session can read at the time it runs.

### Interpret metric-view definitions

Pass the saved discovery dictionary to `interpret_discovery` from `interpret_metric_views.py`. Use PyYAML 6.0.3 and SQLGlot 30.31.0. The parser reads source names, query dependencies, join sources, authored filters, fields and measures from the observed definition. Common table expressions resolve within their SQL scope. Short table names use the inventoried catalog and schema of the view. Measure calls in SQL expressions carry their qualified references. The result keeps each view's status so a missing or unreadable definition stays visible. Use the original report when reviewing the interpretation. [Metric-view YAML reference](https://docs.databricks.com/aws/en/metric-views/yaml-ref)

The parsed dependency list describes explicitly named assets. Dynamic names and inherited fields need the deployment's source schemas for interpretation. [Remaining deployment checks](../KNOWN-OPEN-ITEMS.md#checks-for-the-target-deployment-tools)

### Collect Genie configuration

Pass the Databricks SDK's `WorkspaceClient().genie` to `read_genie_spaces` from `discover_genie.py`. Provide `space_ids` to select spaces by ID, or pass `all_visible=True` to inventory every space the client can list in that workspace. Databricks requires at least `CAN EDIT` on each space to export its serialized configuration. Save the result with the deployment's access-controlled records. The report includes configured tables and metric views, authored SQL filters, expressions and measures, and example questions with their SQL. The collector uses the SDK's read-only configuration methods. [Get Genie space](https://docs.databricks.com/api/workspace/genie/getspace) · [Genie SDK](https://databricks-sdk-py.readthedocs.io/en/latest/workspace/dashboards/genie.html) · [Serialized configuration](https://docs.databricks.com/aws/en/genie-agents/conversation-api)

The report marks unreadable, missing, invalid and unsupported configurations for follow-up. Review the saved SQL and its dependencies before using it as evidence for a measure proposal. Keep deployment permissions and local business meaning with the proposal. [Remaining deployment checks](../KNOWN-OPEN-ITEMS.md#checks-for-the-target-deployment-tools)

#### Review a Genie measure suggestion

1. Open the saved configuration for the selected space. Pin the space ID and the snippet or example ID when available. Keep the authored SQL and its configured sources with the review.
2. Resolve the referenced view from the SQL and the scoped inventory. If the SQL names several possible views, inspect their observed definitions and ask the deployment maintainer which view the expression uses. Leave the association open until the evidence identifies it.
3. Compare the observed view's named metric and formula with the selected ontology measure. Check the aggregation, unit, grain and filter scope. Compare the candidate view with the measure bindings already on record. If another view implements the same measure, check both definitions independently and record each confirmed implementation separately. Once you confirm a measure in a space, check whether its other configured metric views serve measures that still need review. Record an open question when the saved SQL and definition leave that unclear.
4. For a confirmed metric from a readable view definition, record the full asset name, metric name and reference measure IRI in a [reviewed deployment binding](../ontology/technical-graph/README.md#add-reviewed-deployment-bindings). Keep the Genie evidence and the review with the deployment. If the logic exists only in a Genie snippet, retain it as a proposal with the deployment maintainer.

### Compare intended and observed deployment metadata

Keep the expected deployment in an operator-owned JSON file. List the expected `tables` by their full deployed `name`. A table can also declare its `type` and a list of `columns` with `name` and optional `data_type`. List expected direct `table_edges` as `source` and `target` table names. List any `managed_schemas` where the operator wants the report to flag unmodeled tables. Supply the JSON report from `discover(spark, schemas)` as the observations.

```sh usage=ds_business_process/batches/B72-release-package-inputs/compare_deployment.py
uv run --no-project --with pyyaml==6.0.3 --with sqlglot==30.31.0 python \
  ds_business_process/batches/B72-release-package-inputs/compare_deployment.py \
  --expected "$expected_deployment" --observed "$observed_deployment" > "$comparison_report"
```

The report records the SHA-256 hash of each input. It distinguishes case and type differences, objects outside the requested scope, records the session did not observe and relationships with unavailable evidence. A direct edge can be supported by table lineage, the metric-view definition or both. If the lineage shows an expected source that a readable metric-view definition does not name, the report keeps the lineage evidence and lists the definition's sources for review. Check when the recorded lineage ran and inspect the saved definition before proposing a change. A table absent from the inventory may be outside the session's permissions. Review unmodeled rows with the deployment owner before proposing a change. Use the [remaining deployment checks](../KNOWN-OPEN-ITEMS.md#checks-for-the-target-deployment-tools) for review and correction.

For a missing table in a managed schema, the report lists unmodeled
tables in that schema. Each candidate records the evidence that matched.
A lineage match includes all declared upstream sources in the observed
table lineage. A name match ignores punctuation and case. When both
table types are known, they must agree. The report keeps the missing
table and any competing candidates. Confirm the candidate's meaning
with the deployment owner before changing a declared name.

The comparison can suggest a column name for review when a currently unmodeled column shares the full historical source set of an unobserved declared column. Review the source columns and the candidate's meaning before treating two names as the same column.

To check lineage freshness, add `maximum_lineage_age_seconds` to the expected JSON and pass `--as-of` followed by the timestamp of the comparison with its time zone, for example `2026-01-01T12:00:00Z`. The report measures the time since the latest observed incoming lineage event for each expected target. It records missing or inconsistent timestamps separately. Use the result as lineage evidence. Check the source's freshness guarantee separately. [Databricks lineage timestamps](https://docs.databricks.com/aws/en/admin/system-tables/lineage)

### Record a review of the deployment findings

Export the findings from the saved comparison JSON. The CSV keeps the original row ID, its contents and the hashes that identify both the row and its comparison. Keep the JSON beside the CSV.

```sh usage=ds_business_process/batches/B72-release-package-inputs/review_deployment_comparison.py
python3 ds_business_process/batches/B72-release-package-inputs/review_deployment_comparison.py \
  export --comparison "$comparison_report" > "$decision_csv"
```

Record `accept`, `reject` or `environment setting` in the decision column. Add the reviewer's name to each decision and use the note for their reasoning. Leave undecided rows in the CSV and save it in UTF-8.

```sh usage=ds_business_process/batches/B72-release-package-inputs/review_deployment_comparison.py
python3 ds_business_process/batches/B72-release-package-inputs/review_deployment_comparison.py \
  record --comparison "$comparison_report" --decisions "$decision_csv" > "$review_record"
```

The reviewed record keeps both input hashes, the original findings and any required rows that still need a decision. Use `verify` with the same comparison and decision CSV and add `--review "$review_record"` to check the saved record against those inputs. An unobserved expected table, column or direct edge needs a decision. Rows with unavailable evidence remain visible for follow-up. Use the [remaining deployment checks](../KNOWN-OPEN-ITEMS.md#checks-for-the-target-deployment-tools) before applying a correction.

Use the previous comparison, decision CSV and saved review to carry forward rejected findings. The command checks the prior record against its inputs and pre-fills a rejection only when the expected deployment and finding match. Keep the earlier files with the new review so a maintainer can verify the carried decision.

```sh usage=ds_business_process/batches/B72-release-package-inputs/review_deployment_comparison.py
python3 ds_business_process/batches/B72-release-package-inputs/review_deployment_comparison.py \
  carry --comparison "$comparison_report" --previous-comparison "$previous_comparison" \
  --previous-decisions "$previous_decisions" --previous-review "$previous_review" > "$decision_csv"
```

### Plan deployment corrections

Use the saved comparison, decision CSV and reviewed record with the exact expected and observed files. The planner repeats the comparison, checks the review, and lists supported changes to the deployment description. The plan records the hashes of all five inputs.

```sh usage=ds_business_process/batches/B72-release-package-inputs/plan_deployment_corrections.py
uv run --no-project --with pyyaml==6.0.3 --with sqlglot==30.31.0 python \
  ds_business_process/batches/B72-release-package-inputs/plan_deployment_corrections.py \
  --expected "$expected_deployment" --observed "$observed_deployment" \
  --comparison "$comparison_report" --decisions "$decision_csv" --review "$review_record" \
  > "$correction_plan"
```

Review the planned name and type changes, new table entries and direct relationships. To propose a table rename, accept both the missing-table finding and its rename finding. The rename finding must have exactly one candidate. Competing candidates stay open for follow-up. If two accepted renames target the same table, or the review also accepts adding that table, resolve the conflict before planning.

Staging an approved table rename preserves its metadata and columns. It updates both ends of affected declared links. For a column rename, accept both the missing-column finding and its single candidate before approving the plan. Staging preserves the declared column's type and other metadata. Resolve ambiguous or competing candidates before changing the expected deployment. The plan records environment settings and accepted findings that need further evidence as separate rows. Before any approved change, check the plan against the deployment owner's decision and follow the [update guide](../HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment).

After the deployment owner has approved the exact plan, repeat the command with `--approved-plan "$approved_plan"` and save the staged JSON separately. This stage checks the plan against its original evidence and applies its supported edits to a copy of the expected deployment. The output includes the revised `expected` object, the SHA-256 of its sorted-key JSON serialization, and any review rows that still need follow-up. Keep the stage and the approval together for review before changing the deployment. [Discovery record guide](discovery-records.md)

## Compare the store check reports

After approval and load, save a read-only check report from each Neo4j database, the Fuseki dataset and the Databricks notebook. Use the same selected package for all four checks. The report comparison verifies the RDF hash and named graph counts, or the projection graph hash linked to the verified load report. It requires separate Neo4j database identities. A plan, load message or matching total alone cannot replace a check report.

Set `neo4j_source_report`, `neo4j_copy_report`, `fuseki_report` and `databricks_report` to the four saved check results. Use the same `bundle`, `index`, `output` and `load_report` as the Neo4j check.

```sh usage=ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/sync_store_reports.py \
    --release-tree "$bundle" --index "$index" --projection "$output" --load-report "$load_report" \
    --neo4j-source "$neo4j_source_report" --neo4j-copy "$neo4j_copy_report" \
    --fuseki "$fuseki_report" --databricks "$databricks_report"
```

When the checks include a Logical Model overlay, add `--model-dataset "$model_dataset" --model-sha256 "$model_sha256"` to the comparison. Use the same reviewed dataset and digest in every store check. The Neo4j reports must include the observed overlay content and marker. The Fuseki and Databricks reports must include the overlay digest and the combined RDF graph hash.

When the checks include a Technical Graph, supply the same `--technical-dataset "$technical_dataset" --technical-sha256 "$technical_sha256"` to the comparison and to each store check. Add `--with sqlglot==30.31.0 --with pyyaml==6.0.3` to the uv options. The comparison verifies the saved Neo4j observations against the projected overlay and the saved RDF checks against the combined dataset, including any selected Logical Model.

Choose the scope for both deployment overlays. To compare only the reference
graph, add `--without-logical-model --without-technical-graph`. To compare
one overlay, select its dataset and explicitly exclude the other. A missing
choice is reported as `not-selected` and the comparison exits 1. An explicit
exclusion is reported as `excluded`. A report that includes an overlay
outside the selected scope fails the comparison. Neo4j checks also report
whether either overlay's nodes or markers were present, even for a
reference-only check. Rerun Neo4j checks that predate this field before
comparing a scope that excludes an overlay.

If a store check cannot produce a report, omit its report argument. The
summary identifies that store as missing an observation and still records
the results for the other stores. Keep the failed check's exit status with
your run evidence and rerun the check when the store is available.

Exit 0 means all four reports show the selected contents at the time of the checks. Exit 1 identifies differences or missing observations. Exit 2 means an input could not be verified or read. This command compares files and opens no store connection. Retain the available reports and failed check statuses with the summary. Run a fresh check after a write, failure or reset. Verify the deployment's logical-model mapping and its competency questions separately.
