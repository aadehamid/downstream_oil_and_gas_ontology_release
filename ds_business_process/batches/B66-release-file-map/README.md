# Predecessor file migration

The inventory reads the pinned KPI Store 1.2 Git tree and the current file ledgers. It reports missing or duplicate predecessor entries, invalid dispositions, and missing or unsafe targets. Files marked as-is must match the frozen predecessor byte for byte and keep its Git file mode.

For a package target, record `releases/<module>/<artifact>` in the ledger. The builder resolves it to the exact version and bytes from the verified package index. Older ledgers that point from a versioned package to the corresponding module-local artifact use the same package resolution. Use `--inventory` to inspect partial coverage and `--preview` to audit an explicitly marked preview index.

The final file map requires full coverage and an assembled release with a verified index for the same source commit. The migration review checks the semantic equivalence of each replacement. File existence alone does not prove that a migration preserves behavior.

Add `--scan-text` to an inventory to run V5 on the available migrated successors. A final audit always runs this check. Install `rdflib` in the Python environment for the scan. In final mode the scan reads the source successors, checker and term registers from the selected Git commit. The audit verifies and scans the same private bundle snapshot. It compares that snapshot with the supplied bundle and index before it accepts the result. The four scan columns record company and internal-system terms, predecessor environment names, old namespace IRIs, and credential patterns. Zero means the scanner ran with no matches. XLSX scans read cell text, XML metadata and relationships from the workbook. PNG and WOFF2 files with the expected signatures, exclusions and supersessions have blank scan columns. Files that fail to decode or parse block the final map. The output names the file and counts without displaying matched text.

A superseded row may identify a successor. The inventory verifies that successor like any other target. In final-map mode the builder reads the migration ledgers from regular files in the selected Git commit. It verifies that each source-tree target is a regular file in that commit. For files carried as is, it compares the committed bytes and Git mode with the predecessor. A successor path is a trace of the replacement. Release approval follows the migration review.

After the full inventory passes, run it with `--inventory --exclusions-out PATH` to prepare the exact rows for the owner's review. The export includes both exclusions and supersessions, with their reasons, evidence and resolved successor paths from the selected package. Record the owner's decision in the decision register. After approval, commit the exact approved CSV as `owner-approved-exclusions.csv` in the migration folder and rebuild the candidate from that commit. The final-map check reads the approved list from the indexed Git commit and compares it byte for byte with the resolved rows. If a reason, decision basis, successor or disposition changes, obtain approval of the changed list. The owner may cover a verified version-path change for the same ontology graph in the cut approval instead.

Pass `--approved-preview PATH` when a supersession in the approved CSV names a preview ontology graph that moves to its issued version path. The audit verifies the preview against the issued cut record and compares the ontology graphs. The audit checks the original approval and writes the issued path in the final file map.

The audit reads skill targets from the assembled bundle. The final map reads the skill receipt from the indexed commit. The bundle carries a matching copy that pins the staged paths, bytes and Git modes.

Stage the [Neo4j graph specification](../../projection/README.md#export-the-neo4j-graph-specification) before auditing the bundle. The audit regenerates the design from the verified package and staged skills, checks the exporter against the source commit, and compares the result with the staged file. Include `jsonschema==4.26.0` in the audit environment.

The package inventory also checks the migrated release files against the source commit named by the index. It compares the ontology and shapes with the committed graphs and checks the packaged ontology's identity, dependency pins and JSON-LD. It replays Core staging from committed code. The staging code in the audit checkout must match the code in the indexed source commit. If it differs, run the audit from a checkout of the indexed commit. It rebuilds the collection catalog from the selected package records. A matching file hash alone does not establish that an artifact came from the declared source.

For the two assembled value-stream exports, the audit checks the exact JSON against the generator and indexed graphs before it scans the files. The scan applies the RDF citation rule to external URLs in the generated source lists. It still checks those URLs for company-built systems and scans the rest of each document, including descriptions and modeled identifiers.

The Core source trace can retain a company name in a public citation address. The audit checks that Core cites that address for the same process and that the source register assigns the listed key to the address. It scans source keys, all other trace fields and every internal system name.

For each verified viewer, the scan reconstructs the embedded RDF statements and applies the same rules as it applies to a Turtle graph. A display label may carry the title of a cited publication or the final segment of its URL. The scan also checks the page, its other display text and its metadata.

The RDF scan reads Turtle and N-Triples comments and namespace declarations as well as statements. For JSON-LD it checks local context declarations, named graph identifiers and the statements in each graph. It still verifies RDF syntax when it finds a credential pattern.

An RML mapping in the verified skill bundle can name a sibling source file from the same skill receipt. The scan treats that literal as a local input when it appears in the RML source property. File names in other properties still pass through the working-trace check.

## Pending predecessor files

The [identity and taxonomy checks](../B78-core-structure-regression/README.md#historical-builders-and-file-dispositions) verify both Step 2 snapshots, the old reports' counts and the current process dispositions. The ledger records eight proposed supersessions for the snapshots, reports, builders and two frozen taxonomy copies. The original files remain available at the protected predecessor. The owner approved the exact exclusion and supersession list in [DSBP-DEC-0365](../../registers/decision-register.md).

The [workspace helper ledger](../../migration/workspace-rehearsal-files.csv) traces the former scripts to the neutral plan and its checks. The approved workspace replay remains open. The [published figures ledger](../../migration/published-figure-test-files.csv) traces the figures test to the checks for both viewers. The [facts utility ledger](../../migration/reference-facts-files.csv) traces the remaining reporting functions to the [verified reference reports](../../validation/README.md#report-facts-from-a-verified-reference). The [viewer support ledger](../../migration/viewer-support-files.csv) records the proposed exclusion of the predecessor's private title substitution helper.

### Company anchor records

The [anchor ledger](../../migration/company-anchor-files.csv) proposes keeping the company reference introduction and both issuer fact sheets in the protected predecessor. The fact sheets describe ownership, facilities, reporting segments and the operations of their respective issuers. Use the [reference evidence policy](../../foundations/policies.md) to decide when public issuer evidence supports a reference concept. Read examples and removed scope passages in the [scope-note trace](../B23-scope-note-examples/README.md). The [Core source trace](../../registers/core-source-trace.csv) identifies the cited filings and associated process IDs. The release owner approved the exact exclusions in DSBP-DEC-0365.

## KPI Store package and test helpers

The earlier KPI Store package put intake, deployment and store checks under
one entry point. The current workflow starts from the
[indexed release](../B72-release-package-inputs/README.md). Use the
[intake package](../../intake/README.md) for form and change work, and the
[projection guide](../../projection/README.md) for deployment and store checks.

The [test helper ledger](../../migration/kpi-test-support-files.csv) traces
the earlier support modules to their main successors. Current tests use
synthetic fixtures and verified package inputs. Replay the old fixtures and
client calls at the pinned 1.2 commit.

| Earlier coverage | Current tests |
| --- | --- |
| Intake choices, operator settings and answer files | `test_intake_catalogue_contract.py`, `test_intake_pack.py` and `test_linked_kpi.py` cover the current form and package routes. |
| Neo4j and Fuseki transport and state | `test_check_neo4j_projection.py` verifies selected report and graph identity. `test_rehearse_fuseki.py` exercises package verification, repeat load and reset. |
| Databricks workspace and Genie calls | `test_discover_databricks.py` and `test_discover_genie.py` cover read-only capture and interpretation with isolated substitutes. |
| Composite schema, role mapping and questions | `test_predecessor_composite_fixtures.py` checks all four plans using the pinned schema and role fixtures. `test_run_composite_question.py` exercises current rendering, driver and output boundaries. |

## Operator guide migration

Compare the root handout and update guide at the frozen predecessor with the workflows below. The working guides cover the preview and local rehearsal. Record their predecessor Markdown and HTML dispositions after the remaining workflows have a verified successor or an approved disposition.

The root open-items guide maps to [Known open items](../../KNOWN-OPEN-ITEMS.md#trace-to-the-predecessor-operator-guide). It traces the earlier platform and deployment limitations to the current operator checks. The same successor traces the ontology open-items guide's business questions and scope decisions. Its [business closeout trace](../../KNOWN-OPEN-ITEMS.md#earlier-business-closeout-questions) covers all 18 points and the three parked topics. It retains each predecessor disposition and routes further questions to the current reference or deployment record.

| Predecessor task | Working instructions | Remaining work |
| --- | --- | --- |
| Set up a workstation and refresh readers' files | [Build a preview](../../HANDOUT.md#assemble-and-check-the-preview), [refresh readers' files](../../HANDOUT.md#refresh-the-files-people-use), [shared intake folders](../../intake/README.md#set-up-a-shared-intake-folder) and [form settings](../../intake/README.md#change-the-form) | Write and rehearse issued-bundle setup, non-admin workstation prerequisites, target-store settings and Databricks sign-in. |
| Submit an everyday change or propose a vocabulary | [Route and check requests](../../HOW-TO-UPDATE.md#route-the-request) and [filled examples](../../intake/README.md#practice-with-a-filled-form) | Migrate the automated proposal, waiting-form and apply workflow, its cascading package updates, and optional AI assistance. |
| Make a manual content or deployment change | [Change an owning graph](../../HOW-TO-UPDATE.md#change-the-owning-graph) and [deployment changes](../../HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment) | Trace and verify the predecessor examples for Core, RACI, controlled lists, reclassification, deprecation and namespace changes. Complete new-environment setup and the discovery-report correction workflow. |
| Add a module or logical model | [Module guide](../../ontology/MODULES.md) and [Logical Model adapter](../../ontology/logical-model/README.md) | Provide an end-to-end module onboarding example with package registration, dependency pins, discovery and consumer checks. Rehearse it in the issued bundle. |
| Load, replace and reset store content | [Local preview rehearsals](../../HANDOUT.md#rehearse-a-store-load) and [check a dedicated Fuseki dataset](../../projection/README.md#check-a-dedicated-local-dataset) | Write and rehearse target-environment replacement, reset, sync and recovery. Keep the first Databricks load with the release owner. |
| Replace a reference bundle or upgrade from 1.2 | [Compare and verify two 1.0 bundles](../../HOW-TO-UPDATE.md#check-a-replacement-bundle) and [carry local intake settings forward](../../HOW-TO-UPDATE.md#carry-local-settings-forward-from-12) | Verify the remaining tool configuration and deployment edits. Rehearse the full transition with the issued bundle. |

### Store procedures in the predecessor

The [projection file ledger](../../migration/projection-files.csv) records the generalized projection guide and store tools. The [projection input ledger](../../migration/projection-inputs-files.csv) traces the predecessor driver guide to the updated projection guide. The [store runbook ledger](../../migration/store-runbook-files.csv) traces the predecessor sandbox runbook and reading page to their current editions. The clean runbook rehearsal and target checks remain open. Keep environment names and credentials with the deployment.

The predecessor Neo4j subgraph helper maps to the [shared overlay transaction](../B72-release-package-inputs/neo4j_model_lifecycle.py). It reads and changes the selected Logical Model or Technical Graph overlay and permits links to verified reference nodes. It checks database identity and reference content before and after a write. Unexpected links prevent deletion, and a missing endpoint prevents the transaction from committing. Each overlay has its own marker and content fingerprint. The new marker identifies the verified selection, so deploy it through a checked load with the new package.

The [overlay checks](../B72-release-package-inputs/test_neo4j_model_lifecycle.py) cover changes to labels, node properties, relationship properties and targets. The [Technical Graph row tests](../B72-release-package-inputs/test_project_technical_graph.py) verify predicate names and recover RDF literal types, precision and language from the projected rows. The [disposable Neo4j rehearsal](../../projection/README.md#rehearse-a-technical-graph-overlay) covers a missing endpoint, duplicate marker, mismatched companion and a full replacement and reset.

### Trace the predecessor reset command

The predecessor used one command to select stores, show a dry-run plan, request confirmation and record results in order. Use the following procedures for the same four targets. Confirm each named target and retain its inspection and readback before moving on. Stop if a result cannot be verified. Earlier verified resets stay complete. Review the live state after an uncertain result. An exact Neo4j retry uses the original saved inspection and the same selected scope.

| Target | Inspect and reset |
| --- | --- |
| Neo4j copy and source | To reset both, check and reset the copy before the source, as in 1.2. Use the [reference-only procedure](../../projection/README.md#reset-only-the-verified-neo4j-reference-graph) with a separate saved inspection for each database. It preserves unrelated nodes, relationships and schema and refuses cross-boundary links. On the source, this keeps the n10s configuration nodes and uniqueness constraint. The [dedicated database procedure](../../projection/README.md#inspect-and-clear-a-dedicated-neo4j-database-after-approval) clears those plugin nodes along with all other data when the approved scope is the whole dedicated database. It keeps the constraint. Use a fresh disposable database to rehearse initial plugin setup and load. |
| Fuseki | Use the [dedicated dataset check and reset](../../projection/README.md#check-a-dedicated-local-dataset). Compare the full selection before updating. Drop its named graphs through the update endpoint and verify zero RDF quads through readback. The local operator manages the service and storage directory. The disposable rehearsal ends its own server. |
| Databricks | Use the [indexed notebook procedure](../../projection/README.md#check-replace-or-reset-the-databricks-table). Verify the selected data in the approved dedicated Delta table. The notebook checks the schema before deletion and reads the rows back after it. Keep the table definition and confirm the schema in the approved target rehearsal. The predecessor's marker tables have no table successor. Keep the readback reports and package index as the check record. Local tests and rehearsal cover the notebook contract. The first target load remains the owner's step. |

The operator confirms approval for each target before a write. The Neo4j command requires the saved inspection. The Fuseki and Databricks reset commands check the selected content before a write. The two Neo4j settings can name different databases and credentials. Handle a deployed Logical Model or Technical Graph overlay through its own approved operation. A reset of a Neo4j reference graph keeps the schema for reuse. A separate cleanup step in a disposable rehearsal can remove the owned test service and its schema.

Fuseki uses [SPARQL DROP](https://www.w3.org/TR/sparql11-update/#drop) for each graph named in the verified release. The saved readback verifies RDF content. If a consumer depends on the presence or absence of an empty named graph, verify its graph-name behavior against the deployed implementation before use. The W3C specification allows stores to differ in whether they record empty graphs. [SPARQL CLEAR](https://www.w3.org/TR/sparql11-update/#clear)

The [Neo4j reset tests](../B72-release-package-inputs/test_reset_neo4j_projection.py) check inspection, identity and drift refusal, preservation of unrelated data and schema, and cross-boundary refusal. The [Fuseki loader tests](../B72-release-package-inputs/test_load_fuseki.py) check the endpoint split and refusal of unexpected content. The [disposable Fuseki rehearsal](../B72-release-package-inputs/test_rehearse_fuseki.py) checks readback and process cleanup. The Databricks tests in the [loader test suite](../B72-release-package-inputs/test_load_fuseki.py) check reset, schema protection and refusal of unexpected content or target drift. The protected baseline retains the tests of the exact invocation, interrupt handling, partial completion, per-batch foreign-link checks, plugin and constraint cleanup, process ID and path guards, and table drops. A separate disposable Neo4j check exercised the scoped reset, cross-boundary refusal and exact retry. A forced mid-transaction failure verified rollback. A two-database disposable fixture also verified a fresh copy after a scoped reset left its target empty. The copy matched the incoming graph hash and kept the target constraint. With an unrelated node left after reset, the copy refused and left the node and schema intact. That fixture exercised the reset and copy transactions on synthetic data. Repeat the applicable recovery steps with the exact release package in the release rehearsal. Check any consumer of those earlier behaviors before changing its deployment procedure.

| Predecessor procedure | Current procedure and remaining verification |
| --- | --- |
| Select package graphs and configure the driver | Use the [package-based run plan](../../projection/README.md#inspect-the-package-based-run-plan) and the [indexed file-only build](../../projection/README.md#build-the-projection-from-the-verified-package-selection). Keep target configuration with its operator. |
| Record projection, load and store evidence | [Stage the JSON design](../../projection/README.md#export-the-neo4j-graph-specification), [retain the offline inference receipt](../../projection/README.md#retain-the-indexed-inference-outputs-with-the-release) and [compare saved store checks](../../projection/README.md#compare-the-store-check-reports). The reference check now retains the validated load report digest, observed database identity and live graph hash outside the database. |
| Load a local Neo4j, copy to Enterprise, check and reset | [Rehearse with two disposable Community servers](../../projection/README.md#rehearse-the-projection-in-disposable-neo4j-databases). This rehearses the copy, hash check, Core hierarchy question, saved walks and reset. The command checks all 13 saved walks when given the pinned Fuseki jar. Verify named Enterprise databases, deployment graphs, reference replacement and recovery after interruption in the intended configuration after approval. |
| Load and check the Logical Model overlay | Use the [verified overlay plans and operator procedures](../../projection/README.md#operate-a-logical-model-overlay-after-approval). The [disposable overlay rehearsal](../../projection/README.md#rehearse-a-logical-model-overlay) checks load, replacement, content, rollback and reset. The [four-store comparison](../../projection/README.md#compare-the-store-check-reports) can reconcile the optional model selection. |
| Load, verify and replace the Fuseki graphs | [Use a disposable dataset](../../projection/README.md#rehearse-the-release-in-fuseki) for the first load, repeat, Core hierarchy question and reset. [Use the dedicated-dataset procedure](../../projection/README.md#replace-a-release-in-the-dedicated-fuseki-dataset) for loopback replacement from a known earlier release. Verify target settings, authentication, deployment graphs, the full question suite, concurrent writers and interruption recovery separately. |
| Stage a bundle in Databricks, run the notebook and read the status | [Rehearse the row encoding offline](../../projection/README.md#rehearse-databricks-row-encoding-offline), then use the [owner's notebook procedures](../../projection/README.md#first-databricks-load). Verify workspace setup, staging, promotion, readback and recovery in the intended workspace. The first target load belongs to the owner. |


The former Logical Model `load` command maps to the approved Neo4j operation and the separate Fuseki and Databricks procedures. Its `rows` command maps to the offline Databricks encoding rehearsal. The [Neo4j model planner](../B72-release-package-inputs/project_logical_model.py) checks the model graph pair. The [operator tests](../B72-release-package-inputs/test_operate_neo4j_models.py) cover the approved overlay command.

The former store `expected` step maps to the indexed file-only plan. The `check` step maps to separate read-only observations and their comparison. An omitted report produces a missing observation and prevents a passing comparison. The reference projection uses saved check evidence in place of the former `mark` write. The Logical Model overlay still uses its own marker, and includes it in the content check.

## Predecessor competency questions

The [roster check](verify_predecessor_questions.py) reads the original expected-answer roster from the protected commit. It verifies dispositions for all 83 query files. Seventy-six file dispositions link to registered package queries and their saved answers. Three point to module or validation checks. Four are excluded under the file ledger decisions and the owner approval in DSBP-DEC-0365. Question 17 had no query in the predecessor and retains its recorded reason for waiting in this report. These counts describe predecessor files. Several old files can point to one current query.

Run the roster check to verify the correspondence. Run the [package replay](../B72-release-package-inputs/README.md#run-the-package-questions) to check the current answers.

```sh usage=ds_business_process/batches/B66-release-file-map/verify_predecessor_questions.py
python3 ds_business_process/batches/B66-release-file-map/verify_predecessor_questions.py
```

## Predecessor Core facts

The [history check](verify_core_fact_history.py) verifies the predecessor's published fact table and counts against their release manifest. It joins every fact row to one approved disposition. The optional CSV keeps the predecessor's mentions, row IDs, raw verbs and notes for the internal migration audit. Keep that CSV outside the release tree.

```sh usage=ds_business_process/batches/B66-release-file-map/verify_core_fact_history.py
python3 ds_business_process/batches/B66-release-file-map/verify_core_fact_history.py
```

The Core package includes two [reports from its neutral graph](../B72-release-package-inputs/core_reports.py). `canonical-facts.csv` gives one row for each canonical fact, including its relationship, evidence basis, evidence source IRIs and citation IRIs. `counts.json` counts concepts with a taxonomy level, the deprecated subset, canonical facts by predicate and distinct evidence sources across the facts. These are counts of the current graph. The predecessor's exact report files stay at the pinned baseline. [DCAT distributions](https://www.w3.org/TR/vocab-dcat-3/#Class:Distribution)

## Predecessor release history

The successor to the root release record is the indexed bundle's `package-index.json`. It names the release and source commit and pins each selected package and its file hashes. A preview uses `preview-index.json`. The migration audit credits the record only when the bundled copy is the same index used to verify the package. The predecessor's dated build mode and embedded company augmentation remain in the protected Git tree. The current projection has its own completion receipt, and the Logical Model guide describes separately supplied deployment models. [Package index](../B72-release-package-inputs/README.md) · [Projection procedure](../../projection/README.md) · [Logical Model deployment](../../ontology/logical-model/README.md)

The [release history inventory](release-history.csv) records the paths and SHA-256 digests for the Core changelogs, selected cumulative module changelogs, the predecessor archive guide and four historical packages. The inventory also records the original Markdown and HTML bytes of each historical process proposal. Their migration ledger traces the reference successors. Other module ledgers account for the rest of the archive. Under owner card HC-3, the historical files stay in the protected Git tree at commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0`. The new release selects current packages through its index. The live store rehearsal remains separate.

The same inventory records the six version-specific Core builders, the Core 2.4.0 test, four frozen process maps, their reader, the expected-output fixture for 2.2.0, and the frozen folder placeholder. DSBP-DEC-0194 preserves these files at the protected predecessor. The audit confirms their exact bytes. The [file-only preview procedure](../B72-release-package-inputs/README.md) packages the committed reference graph. The current Core graph comes from the applied candidate batches.

The legacy Core change tool, its builder template and their package lookup tests still depend on the predecessor build chain. Their migration remains open. Keep running their tests in the predecessor lane while that tool remains in the working tree.

DSBP-DEC-0195 preserves ten one-time editing scripts. The naming scripts updated the authoring workbook. Six also updated the identity map and naming queue. The PTC-001 tree script added two Level 2 processes, moved two existing processes, renamed one and recorded a deprecation. The workbook script added the two rows, moved two existing rows from blocked to pending, and added draft definitions and scope notes. The already retired row stayed retired. The inventory records their hashes from the protected tree. The [Core process migration map](../../migration/core-process-map.csv) traces predecessor concept identities to their current dispositions. Read the [parked changes evidence](../B12-parked-changes/README.md) and [step names evidence](../B15-step-names/README.md) for the context kept in Core.

Run the verifier from a Git checkout with the pinned predecessor commit. It reads the exact tree and compares the archived files with their manifests. Some archived packages depended on versions outside the protected tree. For example, Market Data 1.0.0 names KPI 1.0.1, which the tree does not contain.

```sh usage=ds_business_process/batches/B66-release-file-map/verify_release_history.py
python3 ds_business_process/batches/B66-release-file-map/verify_release_history.py
```

| Predecessor versions | Recorded changes | Where to inspect the 1.0 design |
| --- | --- | --- |
| Core 1.0.0–2.1.0 | Published the initial taxonomy and fact model. Introduced the business-domain code list and deprecated the earlier responsible-domain property. Added planned flows and evidence on canonical facts. | [Core graph](../../ontology/core/core.ttl), [Core shapes](../../ontology/core/core-shapes.ttl) and the predecessor fact trace. The current model cites evidence sources and retains old fact-row provenance in the migration audit. |
| Core 2.2.0–2.4.0 | Expanded process coverage and added customer onboarding. Qualified shared process names by context and assigned top concepts across the Core code lists. | [Core process migration map](../../migration/core-process-map.csv) and [shared-name regression](../../regression/README.md#shared-names). |
| Integration 1.0.0–2.5.0 | Combined placement, authority and consumer rules. Version 2.0.0 restricted consumer dependencies to properties. Later versions added authority tier assignments and a rule for reading a value through a bound view. | [Source authority](../../ontology/integration/authority.md) and [placement](../../ontology/integration/placement.md). Company consumer rules belong to deployment under DSBP-DEC-0061. |
| Logical Model 1.0.0 | Published a vocabulary, shapes, a customer model export and a separate annotation layer. | [Logical Model guide](../../ontology/logical-model/README.md) and its linked synthetic model. A deployment retains its own export and mappings. |
| Market Data 1.0.0–1.1.0 | Defined benchmark series, types of market prices and series enumerations. Some series could only be identified through pricing views. Two recipes lacked their component legs. | [Market Data guide](../../ontology/market-data/README.md) for benchmark definitions, recipes and assessment metadata. |
| Technical Graph 1.0.0–1.1.0 | Added technical objects and their links, including replacement and builder links in 1.1.0. | [Technical Graph guide](../../ontology/technical-graph/README.md) and its linked lineage and replacement regressions. |

Use the archived manifest and counts for the exact version you inspect.
