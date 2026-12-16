# A walk through the release folder

This page explains each folder of `ds_business_process/`, the source folder of the 1.0 release line of the downstream reference ontology. For each folder it says what the folder holds, what it does, which command uses it, and whether you edit it by hand. Read it once before your first change, or present it section by section to a new team member. The steps are in the [operator handout](HANDOUT.md). This page gives no steps.

The page describes the source folder. An assembled bundle holds more, such as the releases folder and the two offline viewers. The [README](README.md) lists what a bundle contains.

## The map

A change moves through the folders in one order:

1. A change form from the intake pack records the request. The pack is built from `intake/`. The answer checker says whether the form is complete and signed.
2. A maintainer writes a proposal and records the decision that authorizes it in `registers/`.
3. A batch under `batches/` records the change. The batch's build script, its patch files or a direct edit changes the module files under `ontology/`. A batch can also change competency queries under `regression/`, and the migration records the release owner keeps ([why](README.md#change-the-ontology)).
4. The package assembly reads the working modules, builds the module packages and checks them. The replay runs the competency questions against those packages.
5. After the release owner approves the preview, the issued assembly builds the issued packages and their package index.
6. The viewers, the intake pack and the LPG projection are built from the same package index. The projection is rehearsed in two disposable Neo4j databases. A disposable Fuseki store loads the indexed RDF packages.

Each numbered section below is one stop on this map, or a folder beside it.

## Three kinds of folder

Most of the folder is never opened by hand. Knowing which folders those are is most of what a new team member needs.

| Kind | Folders |
| --- | --- |
| Folders you work in: you read the guides, and build the intake pack whose forms you fill | `intake/`, `best-practices/`, the guides at the top of the folder |
| Folders the commands work in: you run the commands, which read these folders and write some of them | `ontology/`, `batches/`, `process-authority/`, `regression/`, `validation/`, `projection/`, `profiles/`, `migration/` (on the release owner's machine), `registers/` |
| Folders you rarely touch: the builds and the checks read them | `foundations/`, `research/`, `reference/` |

A maintainer still adds decisions to `registers/` and new competency questions to `foundations/`, and updates `research/peer-hierarchy-evidence.csv` when the Core hierarchy changes, as the sections below say.

## 1. The top of the folder

**What is in it:** the guides for the whole release.

- `README.md`: what the release is, what a bundle contains, and which check to run.
- `HANDOUT.md`: the steps, from a preview to a rehearsed store load. Start there.
- `HOW-TO-UPDATE.md`: how to route, classify and make a change.
- `ONTOLOGY-GUIDE.md`: how to follow a measure across the modules.
- `BUSINESS-GLOSSARY.md`: the terms to use in requests, proposals and guides.
- `DATA-DOMAIN-REGISTER.md` and `MARKET-DATA-AND-COMMERCIAL-RISK.md`: where a data definition belongs, and how the earlier domain proposal maps to 1.0.
- `KNOWN-OPEN-ITEMS.md`: the checks, rehearsals and decisions still due.
- `CHANGELOG.md`: what each release contains.
- `GOAL.md`, `VISION.md`, `BUILD-STATUS.md` and `GAP-REPORT.md`: the release goal, the vision, the build's progress through the ontology skill, and the approved comparison of these guides with the predecessor's.
- `CODE-WALKTHROUGH.md`: this page.

Most guides have an HTML copy beside them, for reading in a browser.

**What it does:** it tells a reader where to start and what each term means.

**Which command uses it:** `scripts/build_docs_html.py` writes each HTML copy from its Markdown file. `ds_business_process/validation/dsbp_graph.py` checks that every decision a guide cites exists, and every repository path it cites in its recognized forms. `scripts/doc_snippets.py` with its `links` command checks the Markdown links.

**Do you edit it?** Only to fix or extend a guide, through a pull request. Never edit an HTML copy. The page builder writes it.

## 2. `intake/`: the change forms

**What is in it:**

- `intake/catalogue.toml`: the questions and routing of the six change forms.
- `intake/settings.toml`: editable examples for workflow roles, domains, deployment layers and product classifications.
- `intake/answers.schema.json`: the shape of a saved answers file.
- `intake/how-to-use-the-form.html`: the offline guide for the person who fills a form.
- `intake/README.md`: how to build the pack, check answers and run the examples.
- `intake/examples/`: filled example forms.
- The Python code that builds the pack and checks answers.

**What it does:** it collects a change request in a form that the commands can read. The browser form and the Excel workbook ask the same questions and offer the same choices.

**Which command uses it:** `ds_business_process/intake/build_picklists.py` builds the choices from a package index. `ds_business_process/intake/render_pack.py` builds the browser form, the workbook and the guides. `ds_business_process/intake/check_answers.py` checks a filled form. `ds_business_process/intake/folders.py` sets up a shared intake folder.

**Do you edit it?** No. Build the intake pack outside the source checkout, fill its forms there, and keep filled forms outside the checkout. A deployment can build its own pack with its own settings file, passed to the pack builder with `--settings`. The maintainers keep the catalogue, the settings examples, the schema, the guides and the code.

## 3. `ontology/`: the modules

**What is in it:** one folder per module, with the module's Turtle file and its shapes. Every module folder except `core` also holds a working manifest, such as `ontology/kpi/manifest.json`. Some hold a README, a changelog or a mapping table. The [module guide](ontology/MODULES.md) says which packages each module needs and how the modules connect.

The folder holds 13 module folders:

| Module | What it describes |
| --- | --- |
| `core` | Company-neutral definitions of downstream business processes: their identity, hierarchy, relationships and lifecycle |
| `data-product` | The datasets and service ports a data product uses or exposes, its lifecycle status and its domain |
| `integration` | Process placement, definition dependencies, official wording and evidence review. Its folder also holds the guides `ontology/integration/placement.md` and `ontology/integration/authority.md` |
| `kpi` | Measures and the processes they describe or inform. A measure's nature says what it measures, and its roles say how people use it |
| `lane` | The four office lanes, Front Office, Middle Office, Operations and Back Office, and the commercial processes each lane performs |
| `logical-model` | The entities, attributes and keys of a logical model, apart from their physical implementation |
| `market-data` | Published benchmarks, price bases and the recipes behind published crack spreads |
| `organization` | Organization role types, and responsibility assignments that give a role a RACI level on a Core process |
| `party` | People and organizations, the dated roles they hold, and the agreements, accounts and sites that give those roles context |
| `system` | The kinds of system capability that support downstream processes, with an ISA-95 level where a source supports one |
| `technical-graph` | The evidence a deployment records about asset versions, executions, reported measures and data quality |
| `transport-mode` | Pipeline, marine, rail and truck transport, the transfer between them at a terminal, and the Core processes placed in a mode |
| `value-stream` | The stages and steps of the Commercial Hydrocarbon Lifecycle and of Order to Cash, and the Core processes each step puts into practice |

**What it does:** it holds the working source of every module. The package assembly builds the module packages from it.

**Which command uses it:** a module's batches change its files: some with a build script, some with patch files, and some by a direct edit. `ds_business_process/batches/B72-release-package-inputs/assemble_preview.py` reads the working modules and their declared dependencies. `ds_business_process/batches/B72-release-package-inputs/package_impact.py` reads the working manifests and lists the modules that a change affects.

**Do you edit it?** Yes, through a batch that records the change. [HOW-TO-UPDATE.md](HOW-TO-UPDATE.md) gives the steps. The maintainer then updates the working manifest of each changed module other than Core.

## 4. `process-authority/`: the process map exports

**What is in it:**

- `process-authority/downstream_process_map.json`: the active Core process hierarchy, with each process's ID, IRI, label, definition and level.
- `process-authority/office_lanes.json`: the approved office lanes.
- `process-authority/value_stream_commercial_lifecycle.json` and `process-authority/value_stream_order_to_cash.json`: the two value streams.
- `process-authority/schema/`: the JSON schema of the value-stream files.
- The scripts that write these exports.

**What it does:** it exports the process map and the value streams from the module graphs as JSON. The bundle carries the exports, and the package index records the SHA-256 hash of each.

**Which command uses it:** `ds_business_process/process-authority/build_process_map.py` writes the process map. `ds_business_process/process-authority/build_value_streams.py` writes the value-stream files. The package assembly builds the same exports from the selected packages and puts them in the bundle.

**Do you edit it?** Not the three JSON exports. They are built from the module graphs: change the graph, and build the exports again. `office_lanes.json` is the lane list that the process-map builder reads, and the schema describes the value-stream files. Change either one only through a recorded decision.

## 5. `batches/`: the changes, one folder each

**What is in it:** 232 batch folders. Each batch is one change to the build, such as a new module, a set of definitions or a body of evidence. Most batch folders hold a README that states the change and its decision. Many also hold a build script, the tables the build reads, and a test, as `batches/B29-lane-module/` does. The folder also holds `ds_business_process/batches/batch_suite.py` and `ds_business_process/batches/frozen.sha256`.

Some batches hold the release tools:

- `batches/B72-release-package-inputs/`: the package assembly, the competency replay, the issued assembly, the dependency report and the store rehearsals.
- `batches/B69-offline-viewer/`: the builders of the two offline viewers.
- `batches/B71-skill-bundle/`: the staging of the reusable skills that ship in the bundle.
- `batches/B75-release-rights/`: the rights check.

**What it does:** it records every change with its evidence and its test. Some batch tests rebuild the chain of earlier batches, to prove that the change still builds on everything before it. The batch's tests show whether it does.

**Which command uses it:** `scripts/check-dsbp.sh` runs the batch tests. It leaves out some rebuilding tests of frozen batches whose inputs have not changed. `ds_business_process/batches/batch_suite.py` decides which tests to leave out and writes `ds_business_process/batches/frozen.sha256`. The release tools have their own commands, such as `ds_business_process/batches/B72-release-package-inputs/assemble_preview.py`, `ds_business_process/batches/B72-release-package-inputs/assemble_issued.py`, `ds_business_process/batches/B69-offline-viewer/build_candidate.py`, `ds_business_process/batches/B71-skill-bundle/stage_skills.py` and `ds_business_process/batches/B75-release-rights/check_rights.py`.

**Do you edit it?** Only a maintainer, who adds a new batch for a new change. `ds_business_process/batches/frozen.sha256` records the files of the frozen batches by hash. A change to a frozen batch makes its own tests run again, and those of the batches after it in the suite's chain order.

## 6. `regression/`: the competency questions

**What is in it:**

- `regression/queries/`: the 156 SPARQL queries. One competency question can have more than one query.
- `regression/answers/`: the expected answer of each query, as a CSV file with the same base name.
- `regression/cases.json`: the case register. It names the package graphs and fixtures each query runs against.
- `regression/fixtures/`: the records that some questions need: synthetic examples, and project records such as the APQC review pairs and the coverage register, written as RDF.
- `regression/control-answers/` and `regression/preparations/`: the expected answers of the control examples for queries whose release answer is empty, and the CONSTRUCT queries that prepare some questions.

**What it does:** it proves that a change did not break what the ontology already answers.

**Which command uses it:** `ds_business_process/batches/B72-release-package-inputs/replay_questions.py` runs every query and compares each result with its saved answer. The replay also loads the APQC edition graph, `ds_business_process/batches/B82-apqc-coverage/apqc-elements.ttl`, for questions 11 and 12.

**Do you edit it?** Only to add or change a question. Keep the query, its expected answer and its case entry in the same change, as the [competency regression guide](regression/README.md) says.

## 7. `validation/`: the release checks

**What is in it:**

- `validation/dsbp_checks.py`: the checks that every change must pass, V1 to V9.
- `validation/dsbp_graph.py`: the consistency graph. It checks that the documents agree with each other.
- `validation/SHACL.md`: how to check the shapes of the selected packages.
- `validation/README.md`: what each check proves and how its tests show it can fail.
- The tests of these checks, and further checks of the packaged modules against pinned public sources, such as `validation/party_fibo.py`.

**What it does:** it catches a change that breaks the migration trace, the hierarchy, the source rules or the documents.

**Which command uses it:** `scripts/check-dsbp.sh` and `scripts/check.sh` run the tests of these checks and the graph check. The checks of an assembled bundle and of the pinned public sources run separately, as [validation/README.md](validation/README.md) says. You can also run `ds_business_process/validation/dsbp_graph.py` with its `check` command on its own.

**Do you edit it?** No. You run it.

## 8. `projection/`: preparing the stores

**What is in it:**

- `projection/README.md`: how to check the projection design, build the LPG projection and rehearse it.
- `projection/ontology-stores-runbook.md`: the ordered rehearsal against disposable stores.
- `projection/reference-profile.json`: the projection rules the preflight checks.
- `projection/exploration-walks.json`: the saved graph walks. Each gives the comparison command a starting IRI and a hop limit.
- `projection/neo4j-spec-schema-1.1.0.json`: the publisher's schema for the graph specification export.
- `projection/neo4j-login.example`: an example login file. Your real login files live outside the checkout.
- `projection/discovery-records.md`: how to keep the evidence for deployment corrections.

**What it does:** it turns a verified package selection into what each store receives, and checks each rehearsed load against the same selection.

**Which command uses it:** `ds_business_process/batches/B72-release-package-inputs/projection_preflight.py`, `ds_business_process/batches/B72-release-package-inputs/export_neo4j_spec.py`, `ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py` and `ds_business_process/batches/B72-release-package-inputs/rehearse_neo4j.py`. The folder's guides also describe the Fuseki rehearsal, `ds_business_process/batches/B72-release-package-inputs/rehearse_fuseki.py`, which reads the packages, not this folder.

**Do you edit it?** Not as an operator. Read the runbook when the handout sends you there. A maintainer edits `projection/reference-profile.json` when a recorded decision changes the projection rules or registers a module.

## 9. `profiles/`: checks for deployment records

**What is in it:** `profiles/process-run/`, the profile for an event record of a process run. It holds `profiles/process-run/run-shapes.ttl`, the shapes that check a run against the Core process it refers to, and `profiles/process-run/example-run.ttl`, a synthetic example.

**What it does:** it checks a deployment's run records against the reference. The deployment owns the records. The reference supplies the process definition.

**Which command uses it:** `ds_business_process/batches/B72-release-package-inputs/check_process_runs.py`.

**Do you edit it?** No. A deployment keeps its own records in its own graph.

## 10. `registers/` and `migration/`: decisions, sources and the trace to 1.2

**What is in it:**

- `registers/decision-register.md`: every decision, with the record that authorizes it.
- `registers/owner-answers/`: the owner's answers behind some decisions.
- `registers/sources.csv` and `registers/sources.md`: the source inventory, with every listed source and how many records cite it, and a summary of its counts and flagged sources.
- `registers/company-terms.csv` and `registers/company-terms-allowed.csv`: the company and internal-system terms that check V5 limits, and the generic phrases that are allowed.
- `registers/baseline-manifests.csv`: the hashes of the protected 1.2 baseline.
- `registers/coverage.md`: the coverage the release owner approved for each business area.
- `migration/`: the maps that record what became of each 1.2 term, process, source and fact in 1.0, kept or excluded, the approved lists of eight modules, and the file ledgers. The folder stays on the release owner's machine and is not in the repository or the release, except the skill receipt `migration/skills-source.json` ([why](README.md#change-the-ontology)).

**What it does:** it records why the ontology is as it is, which sources it rests on, and what became of each 1.2 term in 1.0.

**Which command uses it:** `ds_business_process/validation/dsbp_checks.py` reads the baseline hashes, the company terms and the migration maps. `ds_business_process/validation/dsbp_graph.py` reads the decision register. `ds_business_process/registers/build_source_register.py` writes `registers/sources.md`, `registers/sources.csv`, `registers/source-log.csv` and `registers/core-source-trace.csv`. A module's batches make its migration maps, as the batch's README describes. `ds_business_process/batches/B71-skill-bundle/stage_skills.py` writes the skill receipt `skills-source.json` and a skill file ledger into a staging folder. A maintainer copies the receipt into `migration/`. The ledger and the owner's approved exclusions stay with the release owner.

**Do you edit it?** A maintainer adds each new decision to the decision register. Never edit the four files that `build_source_register.py` writes, or the two that `stage_skills.py` stages. Their builders write them. Change a migration map only through a batch.

## 11. `foundations/`, `research/` and `reference/`: scope and evidence

**What is in it:**

- `foundations/requirements.yaml`: the purpose and scope of the ontology.
- `foundations/policies.md`, `foundations/scope-review.md` and `foundations/survey-register.md`: the policies, the scope review and the survey of reference frameworks.
- `foundations/competency-questions.md`: the question register. It records each question's scope and status.
- `research/`: evidence notes that the module READMEs and batches cite.
- `reference/`: the pinned APQC Process Classification Framework workbook for downstream petroleum, edition 7.2.2.

**What it does:** it is where the scope comes from and where the definitions find their evidence.

**Which command uses it:** `ds_business_process/validation/dsbp_graph.py` reads the question register and checks its counts. `ds_business_process/batches/B82-apqc-coverage/build_apqc_elements.py` reads the APQC workbook. Some batch tests read the research notes.

**Do you edit it?** Not as an operator. A maintainer changes the foundations only under a recorded decision, such as one that locks a new competency question. A maintainer also updates `research/peer-hierarchy-evidence.csv` when an active Level 0 to 2 Core process changes; a test compares the two.

## 12. `best-practices/`: the modelling guides

**What is in it:**

- `best-practices/README.md`: how the six stages of the build fit together, from controlled vocabulary to knowledge graph.
- `best-practices/controlled-vocabulary.md`: how to collect terms, approve meanings and map local keys, with a diagram.

**What it does:** it explains the method behind the modules, for a person who will model a change.

**Which command uses it:** `scripts/build_docs_html.py` writes the HTML copy of each guide.

**Do you edit it?** No. Read it before you model a change.

## Where to go next

- For every step, open the [operator handout](HANDOUT.md).
- For a change, read the [update guide](HOW-TO-UPDATE.md).
- For what each module holds and needs, read the [module guide](ontology/MODULES.md).
- For what a bundle contains and which check to run, read the [README](README.md).
