# technical-graph: deployment evidence

Use Technical Graph to describe the evidence a deployment records about asset versions, executions, reported measures and data quality. Put observed records in the deployment's graph. Data Product describes intended design. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/technical-graph`, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names three dependencies: core, kpi and system. Its manifest lists the competency queries for questions 45, 46 and 47. The [regression cases](../../regression/cases.json) also use the module for other questions. [Vocabulary](technical-graph.ttl) · [Shapes](technical-graph-shapes.ttl) · [Manifest](manifest.json)

Use the [process-run profile](../../profiles/process-run/README.md) when a deployment records a run of a Core process. Technical Graph records execution of data assets and builders.

## Files

| File | What |
|---|---|
| [technical-graph.ttl](technical-graph.ttl) | The vocabulary: technical objects such as tables, views, pipelines, jobs and metric views, their versions, builders and runs, quality checks and their observations, reported measures, and the run status, check result and severity lists. |
| [technical-graph-shapes.ttl](technical-graph-shapes.ttl) | Ten SHACL node shapes. They check builders, replacements, builder runs and their end times, check observations and scopes, reported measures, data versions, metric views and source system links. |
| [manifest.json](manifest.json) | The version, ontology IRI, dependencies, competency queries and file hashes. |
| README.md | This page. The HTML builder makes README.html from it. |

## Record what ran and what it produced

1. Identify the technical object and each observed version. Link a reported measure to its exact definition and the output version from which it was reported.
2. Record the activity that generated an output and link the activity to its builder plan. Use `dsbp:builtBy` for each designated builder. An observed run and a designated plan answer different questions.
3. Record derivations from output versions to the input versions that contributed to them. A run can use several inputs without every input contributing to every output.
4. Give each evaluated quality assertion an observation. Record the completion time of every completed builder run with a UTC offset or Z. The latest refresh query compares all completed writes by an asset's designated builders. If any of those writes lacks one usable completion time, the query leaves the asset's latest write undetermined. It returns that write and its recorded checks. Q46b asks which quality checks were recorded for the exact versions behind each reported measure. Match by asset for current status and read the version IDs before applying a check to a reported measure.
5. If a deployment records a replacement, use `dcterms:replaces` and check the replacement links for cycles.

The lineage tests distinguish recorded direct derivation from downstream reachability. Q47b asks which output versions directly derive from a recorded database version for a source system. Q71 asks which data objects replace other data objects, and which designs the replacements implement. Q72 asks which job or pipeline plans are designated to write each data object. The [asset transition test](../../batches/B62-technical-graph/test_asset_transition.py) runs Q71b on the valid example, which returns no cycle rows. It then adds a self-replacement and two multi-object cycles to the graph in memory. The lineage and refresh fixtures exercise observed runs. [Lineage and refresh fixtures](../../batches/B62-technical-graph/README.md) · [Replacement and builder questions](../../batches/B62-technical-graph/README.md#replacement-and-designated-builders)

## Compare a deployment with its design

Use a qualified DCAT relationship with the deployment-defined design-link role to identify the design. The deployment defines a layer scheme and two layer properties. The properties assign concepts from that scheme to the design and deployed object. Use the design link, a declared production link and a process's RACI Accountable assignment to trace accountability. Questions about which deployed assistant or report serves a measure belong in the company layer under DSBP-DEC-0061. [Layer comparison](../../batches/B62-technical-graph/README.md#deployed-architecture-layers) · [Accountability](../../batches/B62-technical-graph/README.md#deployed-object-accountability) · [Decision register](../../registers/decision-register.md)

Use the Technical Graph vocabulary in the default graph for the asset transition and deployment queries. Load KPI definitions when validating reported measures. The accountability replay also loads Core, Organization, Value Stream and Data Product. To validate its design and placement records, include the Integration vocabulary and shapes. In Q48, Q48b, Q49 and Q71, bind the `profile:` terms to the deployment’s role and layer identifiers before running on deployment data. [Replay inputs](../../regression/cases.json)

Run the [package rehearsal](../../batches/B72-release-package-inputs/README.md#run-the-package-questions) to check the saved answers with synthetic deployment records.

## Export saved table discovery evidence

Use the [scoped Databricks discovery procedure](../../projection/README.md#collect-deployment-metadata-and-lineage). Save the report in the operator directory. Set `discovery_report` to that report, `deployment_namespace` to an HTTPS namespace you control that ends in a slash, and `observation_graph_file` to a new output file. Keep the report with the exported graph. The command reads files and makes no store connection.

```sh usage=ds_business_process/batches/B72-release-package-inputs/export_technical_discovery.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with sqlglot==30.31.0 --with pyyaml==6.0.3 python -B \
    ds_business_process/batches/B72-release-package-inputs/export_technical_discovery.py \
    --discovery "$discovery_report" --namespace "$deployment_namespace" --output "$observation_graph_file"
```

The export creates one named graph under `observations/` in the deployment namespace. Its name identifies the exact input reports. The graph records their digests, observed assets and qualified direct relationships. Each reported table-lineage relationship carries the latest event time in the saved report and any associated entity identifiers. Use a discovery report collected with metric definitions to include their declared dependencies. These use a separate relationship role from reported lineage. If a definition names a source outside the collected inventory, the export retains the unresolved name on the view. [Databricks lineage fields](https://docs.databricks.com/aws/en/admin/system-tables/lineage) · [Databricks metric-view sources](https://docs.databricks.com/aws/en/uc-semantics/metric-views/basic-modeling) · [DCAT qualified relationships](https://www.w3.org/TR/vocab-dcat-3/#Property:resource_qualified_relation)

Keep asset versions, executions, designated builders and measure mappings in the deployment's verified records. The saved table inventory cannot establish those facts. The export keeps reported table and column relationships separate from exact version derivations. [PROV-O entities, activities and derivation](https://www.w3.org/TR/prov-o/)


### Keep column and Genie evidence with the discovery graph

Column lineage retains both reported names. An endpoint links to a column when the inventory resolves it. Otherwise it links to the discovered parent table and records the name and unresolved status. The export creates column records only from the inventory. [Databricks column lineage fields](https://docs.databricks.com/aws/en/admin/system-tables/lineage) · [W3C tabular metadata](https://www.w3.org/TR/tabular-metadata/#columns)

To include a saved [Genie configuration report](../../projection/README.md#collect-genie-configuration), add `--genie-discovery "$genie_report"` to the export command. Use a deployment namespace for the workspace the report describes. The graph records each space's status and its configured table and metric-view sources. A name that does not resolve against the inventory remains a recorded reference. The export leaves authored SQL, example questions and workspace access details in the original operator report. Configured sources describe what the space is set up to use. [Get Genie space](https://docs.databricks.com/api/genie/v1/genie-get-space) · [Set up a Genie space](https://docs.databricks.com/aws/en/genie-agents/set-up)


### Add reviewed deployment bindings

Keep approved bindings in a JSON file with the deployment. Record the discovery file digest in `discovery_sha256`. Set `reference_commit` to the selected index commit and `reference_sha256` to the canonical reference RDF hash from the [offline row rehearsal](../../projection/README.md#rehearse-databricks-row-encoding-offline). Rehearse the reference dataset without an overlay to obtain that hash.

| Optional list | Fields and required evidence |
| --- | --- |
| `designs` | `asset` and `design`. The IRI must identify an active Data Product, one of its identified members, or a declared output dataset or port. |
| `product_memberships` | `asset` and `product`. Use an active Data Product IRI in the reference or reviewed design. Record membership only when the evidence identifies the deployed asset as part of the product. |
| `measures` | `asset`, `metric` and `measure`. The saved metric-view definition must contain the named metric. The selected KPI package's version graph must contain the active measure definition. |
| `builders` | `asset`, `workspace`, `kind` and `id`. The discovery report must include the active Job or Pipeline definition under that identity. |
| `replacements` | `asset` and `previous`. Both assets must appear in the inventory and the replacement links must be acyclic. |

Use the full `catalog.schema.table` name for each asset. Append `--mapping "$mapping_file" --mapping-sha256 "$mapping_sha256" --release-tree "$bundle" --index "$index"` to the export command. The digest must identify the reviewed JSON file. For a preview, also use `--preview`.

When the design belongs to a deployment, supply its reviewed Turtle and digest with `--design-graph "$design_graph" --design-sha256 "$design_sha256"`. Put that same digest in the mapping's `design_sha256` field and omit the field when no design file is supplied. Use absolute IRIs and keep reference terms and outputs outside the deployment design. Keep the Turtle with the deployment and include it when running design and accountability queries. The export checks the design references without copying the design graph or changing reference terms. [Design and accountability queries](../../batches/B62-technical-graph/README.md#deployed-object-accountability)

The export uses the binding file for design, product membership, measure, builder and replacement assertions. Q47c reads the explicit product membership of the deployed asset. Include the verified design Turtle when the product is defined there. Observed lineage alone supplies none of these authorizations. When running the design and replacement questions, bind the query's `profile:` prefix to the deployment namespace followed by `profile/`.

### Record layers, versions and runs with their evidence

Add a `layers` object to the reviewed mapping to compare deployment with design. In `concepts`, give each layer an `id` and `label`. In `actual`, give each assignment an `asset` and `layer` ID. In `declared`, give each assignment a `design` IRI and `layer` ID. The export uses those recorded members of the deployment's layer scheme. The layer comparison queries use the deployment-specific `profile:` prefix. [Layer questions and examples](../../batches/B62-technical-graph/README.md#deployed-architecture-layers) · [SKOS schemes](https://www.w3.org/TR/skos-reference/#schemes)

Add a `runtime` object when reviewed records identify exact versions, runs or check outcomes. Use deployment-local IDs that distinguish different records, including versions in different tables. Keep the underlying evidence with the mapping.

| Optional list | Fields |
| --- | --- |
| `source_databases` | `id` and the active `system` IRI from the reviewed deployment design or the selected reference. The optional `assets` list identifies discovered members of this database inventory. |
| `versions` | `id` and either a discovered `asset` or a recorded `database` ID. |
| `runs` | `id`, `builder` with `workspace`, `kind` and `id`, and a `status` IRI from the reference run-status scheme. Use `ended_at` for the recorded end time with its UTC offset. Completed runs require that time. Add `outputs` with the exact version IDs the run generated. |
| `derivations` | `id`, exact `input` and `output` version IDs, and the `run` that generated the output. |
| `checks` | `id` and either a discovered `asset` or a recorded `database` ID. |
| `observations` | `id`, `check`, `version` of that asset, evaluating `run`, and reference `result` IRI. Optional `severity` uses the reference severity scheme and `observed_at` uses a timestamp with an explicit UTC offset. |
| `reports` | `id`, reported `version`, and the exact `measure` IRI of an active definition in the selected KPI version graph. |

Record a source database only when the reviewed evidence identifies the
system whose records it holds. Name a deployment system under the
deployment namespace followed by `systems/`. Give it type `dsbp:System`,
one English preferred label and one reference system kind. The export
keeps these identifying facts. Inventory membership identifies which
assets the database contains. The same reviewed asset may appear in
more than one inventory. A source snapshot gets its own runtime
version ID. The deployment records any derivation from that snapshot
separately. Q47c and Q46c use these system and version links to report
recorded impact and quality. [Source-system replay](../../batches/B62-technical-graph/README.md#trace-deployment-impact-from-a-source-system)

Only list derivations the underlying record establishes. A run can generate several versions without every input contributing to every output. The export checks the recorded derivation against the generating run, then emits the qualified version link. The layer, refresh and measure-lineage questions read these explicit assertions. [PROV-O derivation and generation](https://www.w3.org/TR/prov-o/#wasDerivedFrom) · [Technical Graph replay examples](../../batches/B62-technical-graph/README.md)


## Ask questions of reviewed deployment evidence

Use the verified package index and the reviewed Technical Graph export.
Set `technical_sha256` to the digest approved for that export. Include the
same design file when the export recorded one. The command checks its hash
and reads the type of products named by reviewed membership links.

```sh usage=ds_business_process/batches/B72-release-package-inputs/ask_deployment_questions.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with pyshacl==0.40.2 --with openpyxl==3.1.5 --with sqlglot==30.31.0 --with pyyaml==6.0.3 python -B \
    ds_business_process/batches/B72-release-package-inputs/ask_deployment_questions.py \
    q47c-source-system-deployment-impact --release-tree "$bundle" --index "$index" \
    --technical-dataset "$technical_dataset" --technical-sha256 "$technical_sha256" \
    --design "$design_turtle" --preview
```

Use `--preview` for a marked preview. Use `--system` or `--measure` with an
exact IRI to restrict the answer. Replacement coverage accepts the system
filter. Choose Q46c for source-chain quality or Q48c for recorded
replacement coverage. JSON records the selected commit, input digests,
filters, time, columns and rows. Use `--format csv` to print the rows for a
spreadsheet.

For Q46d, also supply `--governance` and `--governance-sha256` with the
reviewed N-Quads and its expected digest. Use one named graph under the
deployment namespace followed by `governance/`. Use the deployment's
`profile/governanceReasons` scheme. The command keeps rights statements
and policy topics from that scheme for systems, assets and versions in the
Technical Graph. The original governance graph supplies the policy rules and context
for any separate evaluation. The command works on saved inputs. For a
live composite, use the schema check, role confirmation and question
runner in the sections below.

## Check the schema visible through a live composite

Use an operator login with read-only access to the approved Neo4j
Enterprise composite and both named constituents. Keep that login and the
schema reports outside the checkout and release. The login names the
composite in `NEO4J_DATABASE`. Give each constituent by its unqualified
alias.

Read the visible labels, properties and relationship paths with
`check_composite_schema.py capture`. Save the JSON, confirm the constituent
database identities, and review the schema with the deployment owner.
The approval should pin the exact file digest. Run `check` against that
file before using the live mapping.

```sh usage=ds_business_process/batches/B72-release-package-inputs/check_composite_schema.py
uv run --no-project --with neo4j==6.4.1 --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with pyshacl==0.40.2 --with openpyxl==3.1.5 --with sqlglot==30.31.0 --with pyyaml==6.0.3 python -B \
    ds_business_process/batches/B72-release-package-inputs/check_composite_schema.py check \
    --release-tree "$bundle" --login "$composite_login" \
    --reference-alias "$reference_alias" --governance-alias "$governance_alias" \
    --approved-schema "$approved_schema" --approved-sha256 "$approved_sha256"
```

For capture, replace `check` with `capture` and omit the approved schema
and digest options. A matching check exits 0. A change in a recorded
constituent or its visible schema exits 1. An invalid approval file,
missing access or failed read exits 2. Each capture uses one read
transaction with a 120-second timeout and fixed, parameterized queries.
The capture records visible node labels, property keys by node label and
directed relationship types between labeled nodes. Review relationship
properties, property types, unlabeled nodes, indexes and constraints
separately if the deployment relies on them. Check permissions with the
operator and review the meaning of mapped roles. The two constituents
may have independent update timing.
The schema check reads no answers. The question runner below runs the
questions, and its live Enterprise execution still needs rehearsal.
[Neo4j composite USE](https://neo4j.com/docs/cypher-manual/current/clauses/use/)
· [Neo4j database information](https://neo4j.com/docs/operations-manual/current/procedures/#procedure_db_info)
· [Neo4j read transactions](https://neo4j.com/docs/python-manual/current/transactions/)

### Confirm roles for the earlier composite questions

Use the captured schema and its reviewed SHA-256. The proposal uses
observed label names, keys and directed relationship types. If it finds
more than one plausible name or path, it leaves that role blank. Use
the [role definitions](../../batches/B72-release-package-inputs/composite_question_roles.py)
to verify what each selected item represents in its constituent graph.

Run `confirm_composite_roles.py propose` with `--schema` and
`--schema-sha256`. Save the JSON in the operator directory. Review its
`bindings` against the source evidence. Fill every required role. For a
path, supply the ordered list of observed triples. Each triple gives the
start label, relationship type and end label in that order. When separate
routes are approved, give a list of those paths. The question checks each
candidate path against a whole approved route.

Verify the reviewed map with its recorded digest.

```sh usage=ds_business_process/batches/B72-release-package-inputs/confirm_composite_roles.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python -B \
    ds_business_process/batches/B72-release-package-inputs/confirm_composite_roles.py verify \
    --schema "$approved_schema" --schema-sha256 "$approved_sha256" \
    --mapping "$role_mapping" --mapping-sha256 "$role_mapping_sha256"
```

The command verifies names, label scope and path continuity against the
exact approved capture. The question runner checks the same schema
before it reads an answer.

### Run a predecessor composite question

Use the indexed reference release, the reviewed capture and role map,
and a read-only login for the approved Enterprise composite. Use
`plan` to see the fixed query and parameters before connecting.
Use `q1` for migration coverage, `q4` for source impact, `q6` for
measure lineage and a governance table sample, or `q7` for dependencies
matched by policy or classification search terms. Keep the plan and
answer in the restricted operator directory.

Supply question parameters in a JSON object. Give `system` for Q4 and
`kpi` for Q6. Q1 accepts an optional `system` code. Q6 accepts a
nonnegative `sample` size. Q7 accepts a list of `terms`.

```sh usage=ds_business_process/batches/B72-release-package-inputs/run_composite_question.py
uv run --no-project --with neo4j==6.4.1 --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with pyshacl==0.40.2 --with openpyxl==3.1.5 --with sqlglot==30.31.0 --with pyyaml==6.0.3 python -B \
    ds_business_process/batches/B72-release-package-inputs/run_composite_question.py ask q4 \
    --release-tree "$bundle" --login "$composite_login" \
    --schema "$approved_schema" --schema-sha256 "$approved_sha256" \
    --mapping "$role_mapping" --mapping-sha256 "$role_mapping_sha256" --parameters "$question_parameters"
```

For `plan`, omit the release tree and login. For `ask`, the runner compares
the observed constituent identities and schema with the approved capture
inside the answer's read transaction. It refuses to run the question if they
differ. JSON includes the answer columns, the reviewed file digests and the
query parameters. Use `--format csv` to save the answer rows as a spreadsheet.

The composite templates retain the predecessor's deployment conventions.
Q1's name matches are candidates for replacement review, and Q7's search
matches need a governance review before anyone treats them as policy
applicability. Use the [saved-evidence queries](#ask-questions-of-reviewed-deployment-evidence)
for explicitly reviewed replacements or governance identifiers. Live Enterprise
execution of these templates still needs rehearsal.

The [synthetic integration test](../../batches/B72-release-package-inputs/test_composite_question_integration.py)
expects a disposable Enterprise composite named `dsbp-fixture`, with
`reference` and `governance` aliases to separate fixture databases. In an
approved rehearsal on a fresh disposable server, run the
[setup script](../../batches/B72-release-package-inputs/composite-question-fixtures/setup.cypher)
against the system database. Apply the
[reference fixture](../../batches/B72-release-package-inputs/composite-question-fixtures/reference.cypher)
and [governance fixture](../../batches/B72-release-package-inputs/composite-question-fixtures/governance.cypher)
to their corresponding databases. Point `DSBP_COMPOSITE_TEST_LOGIN` to an
operator file for a read-only login to that composite, then run the
integration test. The test binds two system-to-table routes in the
governance graph and checks the answers to all four questions. It uses the prepared fixture and skips when no login is set.

## Rehearse the Technical Graph in RDF stores

Use the export with a reviewed mapping. Set `technical_dataset` to its N-Quads file and `technical_sha256` to the reviewed file digest. Use the same reference tree and index as the export. The command checks the reference binding, the named graph and the Technical Graph shapes against that package. It checks that implemented and reported measures have active definitions in the selected KPI version graph. A marked preview is for rehearsal.

```sh usage=ds_business_process/batches/B72-release-package-inputs/technical_rdf_stores.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with sqlglot==30.31.0 --with pyyaml==6.0.3 --with pyshacl==0.40.2 python -B \
    ds_business_process/batches/B72-release-package-inputs/technical_rdf_stores.py load \
    --release-tree "$bundle" --index "$index" --technical-dataset "$technical_dataset" \
    --technical-sha256 "$technical_sha256" --plan
```

The file-only plan encodes the selected RDF into Databricks row format, reads it back and compares graph hashes and counts. Add `--preview` for a marked preview. If the reference selection has a fixed Logical Model overlay, supply its `--model-dataset` and reviewed `--model-sha256` in every Technical Graph operation.

For an approved Databricks operation, use the [owner's indexed package notebook](../../projection/README.md#first-databricks-load). The notebook checks, replaces, and resets the selected Technical Graph with the same RDF content comparison. The owner runs the first target load after approval.

For a [disposable Fuseki rehearsal](../../projection/README.md#rehearse-the-release-in-fuseki), load the indexed reference and the fixed model overlay first. Use `--dataset "$dataset"` in place of `--plan`, with `dataset` set to the disposable loopback URL. For an approved operation on the dedicated deployment Fuseki dataset, the named operator runs the same command from the host that exposes its loopback endpoint. Use the saved reviewed selection and keep exclusive write access during the comparison and update. The release owner approves the target and operation before the connection.

| Action | Required state and inputs |
| --- | --- |
| `load` | Use the reviewed graph. The dataset must match the fixed base or already contain the exact selected graph. |
| `check` | Use the reviewed graph. The check compares live content with the base and selected overlay. |
| `replace` | Use the new reviewed graph and add `--previous-technical-dataset` and `--previous-technical-sha256` for the exact overlay already present in the same deployment. |
| `reset` | Use the graph to remove. The result retains the exact reference and fixed Logical Model graphs. |

Save the reports for the live load, check, replacement and reset. If a check fails, compare content with the expected selection before repeating a write. Keep the deployment design file alongside the evidence for design and accountability queries. [Fuseki Graph Store Protocol](https://jena.apache.org/documentation/fuseki2/fuseki-config-endpoint.html)

## Plan the Technical Graph projection for Neo4j

Use the same reviewed Technical Graph selection and the output directory from the [offline reference projection](../../projection/README.md). Set `projection` to the directory containing the projection receipt.

```sh usage=ds_business_process/batches/B72-release-package-inputs/project_technical_graph.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 --with sqlglot==30.31.0 --with pyyaml==6.0.3 --with pyshacl==0.40.2 python -B \
    ds_business_process/batches/B72-release-package-inputs/project_technical_graph.py \
    --release-tree "$bundle" --index "$index" --projection "$projection" \
    --technical-dataset "$technical_dataset" --technical-sha256 "$technical_sha256"
```

Add `--preview` for a marked preview. The command prints the planned nodes and relationships as JSON and uses only local files. Save the JSON with the evidence. The plan can link to reference nodes whose IRIs appear as subjects in the verified projection. It represents other external references as Technical Graph nodes that retain the original IRI. Each RDF relationship keeps its full predicate IRI, and the plan represents a layer assertion about an external design as a separate statement with subject and object links.

The planner reserves `_neo4j/` within the deployment namespace for generated records. The planner exits with status 2 when it refuses a reviewed selection or a projection receipt.

## Trace the predecessor workspace discovery

The [discovery ledger](../../migration/databricks-discovery-files.csv) traces the former workspace reader and tests. The current procedures save table inventory and Genie configuration as separate operator reports. The [workspace collection guide](../../projection/README.md#collect-deployment-metadata-and-lineage) gives the prerequisites and scoped call.

| Earlier coverage | Current procedure and evidence |
| --- | --- |
| Inventory tables and columns, keep spelling and order, and apply catalog and skip settings | List each approved `catalog.schema` pair before collection. Supply both lineage endpoint schemas when a comparison needs both. The [collector tests](../../batches/B72-release-package-inputs/test_discover_databricks.py) cover scope, inventory, column order, lineage endpoints and Spark rows. |
| Capture Genie sources, snippets and example SQL and handle inaccessible spaces | Run the [separate Genie capture](../../projection/README.md#collect-genie-configuration). Use its reported sources to review the inventory scope before collecting any additional schema. The [Genie tests](../../batches/B72-release-package-inputs/test_discover_genie.py) cover explicit IDs, pagination, serialized definitions and unreadable spaces. |
| Read metric-view descriptions and keep failed descriptions visible | Select metric definitions in the scoped collector. The tests distinguish a successful response from malformed definitions, identity mismatches and read failures. Use the [metric interpretation checks](../../batches/B72-release-package-inputs/test_interpret_metric_views.py) before using the reported SQL as dependency evidence. |
| Keep the newest observed event and current builder under the exact identifier | The collector records UTC epoch microseconds. Its tests check distinct workspace and case-sensitive builder identifiers, current names and deletions. The [comparison tests](../../batches/B72-release-package-inputs/test_compare_deployment.py) exercise time zone conversion and microsecond ordering. |
| Identify potential replacements and renamed columns | Review the scoped comparison report and record accepted replacements and corrections. The [mapping tests](../../batches/B72-release-package-inputs/test_technical_deployment_mapping.py) require explicit bindings against the exact saved inputs. The current operator review replaces the historical catalog and layer naming rule. |

The predecessor, its original fixture and the historical report format remain at the pinned Git commit for replay. The release procedures use the current report formats and record the operator's selected scope.

## Trace the predecessor ontology view

The [ontology view ledger](../../migration/kpi-store-ontology-view-files.csv) traces the old package reader and its tests. The 1.2 reader selected the newest package folders, extracted the expected Databricks objects from the Data Product RDF, and supplied KPI labels for the Genie filter comparison.

| Predecessor behavior | Current procedure and checks |
| --- | --- |
| Select package versions and read the release name | Use the exact index for the [selected bundle](../../HOW-TO-UPDATE.md#check-a-replacement-bundle). The [package input tests](../../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) check the index, manifest bytes, bundle identity and version rules. |
| Read platform objects, columns and their sources | Declare expected names, columns and direct table links in the [deployment comparison inputs](../../projection/README.md#compare-intended-and-observed-deployment-metadata). The comparison requires each declared link to connect two distinct declared tables. Review column lineage in the saved observations. The [comparison tests](../../batches/B72-release-package-inputs/test_compare_deployment.py) check identity, column and lineage evidence. |
| Read layers and measure links from Data Product, then look up measure labels by IRI suffix | Record layer assignments in the [reviewed mapping](#record-layers-versions-and-runs-with-their-evidence). In the [deployment bindings](#add-reviewed-deployment-bindings), each measure binding identifies a metric in the saved definition and the full IRI of an active measure in the selected KPI version graph. Review Genie configuration separately as recorded workspace evidence. The [binding tests](../../batches/B72-release-package-inputs/test_technical_deployment_mapping.py) cover active measure resolution and reject a measure typed only in another reference graph. |

The six original tests remain at the frozen commit for replay. Their counts of 33 objects, 40 table links and eight columns describe the 1.2 deployment fixture. Current counts come from the selected deployment inputs and observations.

## Trace the predecessor workspace graph loader

The [migration ledger](../../migration/technical-graph-files.csv) records the successors for the workspace graph loader and its tests. The same deployment capture feeds the store checks.

| Predecessor responsibility | Current procedure and checks |
| --- | --- |
| Inventory tables, views, columns and Genie sources and retain observed lineage | [Export saved discovery](#export-saved-table-discovery-evidence) and [test the scoped capture](../../batches/B72-release-package-inputs/test_export_technical_discovery.py). Set the workspace inventory scope explicitly. The exporter keeps the observed name and time precision and records sources inside that scope. |
| Match design names and record layers, replacement, builders, freshness and measures | [Add reviewed deployment bindings](#add-reviewed-deployment-bindings). The [mapping tests](../../batches/B72-release-package-inputs/test_technical_deployment_mapping.py) and [execution tests](../../batches/B72-release-package-inputs/test_technical_execution_evidence.py) check explicit identities, layer assignments, run times, output versions, designated builders and measure links. Keep deployment choices and evidence with the captured workspace data. |
| Verify exact bytes and shape conformance before storing the graph | [Check the reviewed RDF selection](#rehearse-the-technical-graph-in-rdf-stores). The [RDF store tests](../../batches/B72-release-package-inputs/test_technical_rdf_stores.py) check the named graph, selection hash and shapes against the pinned reference. The predecessor's `jena_apart` identified Technical Graph names so its reference checker could omit them. The indexed check verifies separate graph names and compares the full declared selection, with the Technical Graph included when selected. |
| Project nodes and relationships, load the selected graph and observe its content in Neo4j | [Plan the Neo4j rows](#plan-the-technical-graph-projection-for-neo4j), [rehearse both Neo4j copies](../../projection/README.md#rehearse-a-technical-graph-overlay), and [follow the owner-approved operator procedure](../../projection/README.md#change-a-reviewed-technical-graph-overlay). The [row tests](../../batches/B72-release-package-inputs/test_project_technical_graph.py) check complete reconstruction of the RDF assertions. The rehearsal checks content hashes and endpoints after load, replacement and reset. |
| Write and verify the named graph in Fuseki and Databricks | [Rehearse with disposable Fuseki](#rehearse-the-technical-graph-in-rdf-stores) and [encode and verify the Databricks table in the indexed package notebook](../../projection/README.md#first-databricks-load). The [notebook tests](../../batches/B72-release-package-inputs/test_databricks_technical_overlay.py) check reviewed selection, staging, content comparison and guarded operations. The operator runs approved loads on the dedicated Fuseki host. The first Databricks target load stays with the release owner. |
| Check the same deployment across stores | [Compare the saved store reports](../../projection/README.md#compare-the-store-check-reports). The [comparison tests](../../batches/B72-release-package-inputs/test_sync_store_reports.py) retain the check for each reported store and detect absent observations and changed content or scope. |

The predecessor's archived tests used a fixed workspace inventory, fixed package versions and private environment settings. The release procedure uses the reviewed reference package and explicit deployment inputs. The rehearsal evidence records the selected files and deployment, and distinguishes live disposable store checks from the Databricks simulation.


The frozen `kpi_store/tests/test_tech_graph.py` suite at `ddf6b68` ran 40 tests. The table uses their order in that file to trace the earlier assertions.

| Tests | Current coverage |
| --- | --- |
| 1–2 | The [indexed package tests](../../batches/B72-release-package-inputs/test_indexed_projection.py) validate the selected records and reject altered evidence. Keep earlier issued packages with the predecessor. |
| 3–15, 17–18, 21–22 | The discovery and binding tests linked above cover class and relationship roles, configured scope, case-sensitive builder identity and explicit design, layer, replacement and measure bindings. The named scope replaces the predecessor defaults for selection. Unresolved names remain evidence. |
| 16, 23–25 | [Discovery tests](../../batches/B72-release-package-inputs/test_discover_databricks.py) keep timestamps at microsecond precision. The execution tests and Q46a compare confirmed write times. Malformed reviewed runtime times are refused. A missing time leaves the latest write undetermined for that asset. |
| 19–20, 26–30 | The exporter tests cover Genie sources, explicit scope, original names, deterministic capture and declined or incomplete readings. Workspace configuration text and authored examples stay in the operator reports. Capture identity comes from input digests and observation times. |
| 31–35 | The RDF and Neo4j row tests check shapes, exact file digests and reconstructable projected statements. The disposable Neo4j rehearsal checks the actual overlay marker and rejects a mismatched selection. |
| 36–40 | The notebook tests exercise scoped Delta staging, digest checks, refusal of content drift and overlay-only operations. The indexed notebook binds the verifier to the selected checkout. The report comparison preserves the difference between a simulated Databricks observation and a target check. |

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
