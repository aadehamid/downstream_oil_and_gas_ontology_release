# A walk through the release folder

This page explains each folder of the release: what it holds, what it does, which command uses it, and whether you ever edit it by hand. Read it once before your first change, or present it section by section to a new team member. The steps themselves are in the handout, [`HANDOUT.md`](HANDOUT.md). This page gives no steps.

The page describes the shared folder of the release: a smaller copy that the release's maintainers make from the full release. The full release holds more, and the page says where.

## The map

A change moves through the folders in one order. A business analyst fills a form. Two commands turn the signed form into a new release of the ontology. A check proves the release is valid, and the runner loads it into the stores.

```text skip reason="illustration: the folders a change moves through, in order"
kpi-intake/                       1. A form, filled in and signed
   |
kpi_store/  propose               2. The form becomes a proposal: the change, in plain lines
   |
kpi_store/  apply                 3. The proposal is applied in a temporary copy:
   |           business_architecture/ontology/<module>/     the module's source tables change
   |           business_architecture/ontology/release/      the builders rebuild the module
   |           business_architecture/ontology/releases/     the new package is written
   |           the module's tests run; then the copy replaces the release
   |
scripts/check.sh                  4. The full check proves the whole release is valid
   |
kpi_store/  runner                5. The runner loads the release into Databricks, Fuseki and Neo4j
   |
kpi_store/  sync_check            6. The sync check says whether each store is current
```

Each section below is one stop on this map, or a folder beside it.

## Three kinds of folder

Most of the release is never opened by hand. Knowing which folders those are is most of what a new team member needs.

| Kind | Folders | What you do with them |
|---|---|---|
| Folders you work in | `kpi-intake/`, the guides at the top of the folder, the viewers | You fill forms, read the guides and look at the ontology |
| Folders the commands work in for you | `kpi_store/`, `business_architecture/ontology/` and its module folders, `release/`, `releases/`, `regression/`, `validation/`, `projection/`, `scripts/` | You run the commands. They read and write these folders, and they refuse a change that breaks a check |
| Folders you never touch | `releases/previous/`, `build/`, `step4/`, `business_architecture/reference/`, `business_architecture/domain/`, `skills/` | Nothing. The builders and the checks read them |

## 1. The top of the folder

**What is in it:**

- `README.md`: what the release is and what each store holds.
- `HANDOUT.md`: every step, from the zip to loaded stores, and every kind of change. Start there.
- `HOW-TO-UPDATE.md`: the detail of each kind of change. The handout sends you to its sections.
- `CODE-WALKTHROUGH.md`: this page.
- `release.json`: the release's name, such as `"release": "KPI Store 1.2"`, and its build date.
- `conftest.py`: tells the tests which of them to leave out after a change. Some tests compare the folder with the release as it was shipped, so they cannot pass once you have changed the ontology.
- `.gitattributes` and `.gitignore`: tell Git how to store line ends on Windows and which files to leave out.

The handout, the update guide and this page each have an `.html` copy beside them, for reading in a browser. When `apply` adds a module, it rebuilds every `.html` copy from its `.md` file.

**Which command uses it:** none directly. The commands read `release.json` to name the release.

**Do you edit it?** No. The release folder is kept in Git. A change made through a form is a commit that `apply` makes. The one file you edit by hand, `kpi-intake/settings.toml`, you commit yourself, as the handout says.

## 2. `kpi-intake/`: the change forms

**What is in it:**

- `kpi-intake-form.html`: the forms, as one page that works offline in a browser. It has a tab for each of the six forms: a new KPI, a domain activation, a process map request, a term change, a reference item and a new module. Two more tabs are for reading: the roles, and the questions the forms ask.
- `kpi-intake-form.xlsx`: the same forms as an Excel workbook, for people who prefer Excel.
- `examples/`: filled examples of four of the forms: two new KPIs, a domain activation, two process map requests and two new modules. The guides use them, and you can load one into the page to see a finished form.
- `README.md` and `how-to-use-the-form.html`: what each form asks and how to fill it in.
- `catalogue.toml`: the questions, as data. The page and the workbook are built from it.
- `settings.toml`: your organization's choices, such as which data domains are active.
- `pick-lists.json`: the lists the forms offer, read from the released ontology.
- `answers.schema.json`: the shape of a saved answers file.

**What it does:** it collects a change request in a form that the commands can read. The page saves a JSON answers file, and the workbook is saved as it is.

**Which command uses it:** `python -m kpi_store.intake check <file>` says whether a filled form is complete and signed. `propose` reads the form. `apply` rebuilds the page, the workbook and the pick lists after every change, so the forms always offer what the ontology holds.

**Do you edit it?** You fill the forms, and keep filled forms outside the release folder. You may change `settings.toml`, as the handout's section "Refresh what people use" says. The release's maintainers keep `catalogue.toml`, `README.md`, `how-to-use-the-form.html`, `answers.schema.json` and `examples/examples.toml`. The page, the workbook, the pick lists and the filled examples are built.

## 3. `kpi_store/`: the commands

**What is in it:** the Python code of every command you run, one file per command. The ones you meet in the handout:

| Command | What it does |
|---|---|
| `python -m kpi_store.setup_check` | Checks the machine's one-time setup, and prints the fix for each item that fails |
| `python -m kpi_store.intake` | Checks a filled form, and builds the forms |
| `python -m kpi_store.propose` | Turns a signed form into a proposal folder: the change as KGCL lines (`change.kgcl`), its facts and a `summary.txt` to read |
| `python -m kpi_store.apply` | Applies a proposal in a temporary copy, rebuilds and tests the changed modules, and writes and commits the release only when every step passed |
| `python -m kpi_store.runner` | Runs the whole chain, step by step: the full check, the zip, the Databricks load, the Fuseki load, the Neo4j load, the copy to Neo4j Enterprise and the sync check |
| `python -m kpi_store.sync_check` | Says whether each store holds this release: `current` or `behind` |
| `python -m kpi_store.reset` | Empties the stores, so the next run loads them from nothing |
| `python -m kpi_store.upgrade` | Brings a newer release's tools into your folder and keeps your changes |

Its folders:

- `change/`: what each kind of change does to the ontology's tables. `propose` and `apply` call it.
- `intake/`: the code of the forms: the check, and the builders of the page and the workbook.
- `ai/`: the optional AI help of `propose`. It is off until your IT approves a provider.
- `notebook/`: the Databricks notebook that loads the release on the Databricks side.
- `examples/cut/`: a made-up discovery report and the decisions that clear it. The guides run the cut tool on them.

The full release also holds the tests of these commands, in the folder `tests`, and the build team's own questions, in the folder `questions`.

The other files are the steps the runner calls, such as `load_fuseki.py` and `load_neo4j.py`, and two settings examples: `kpi_store.example.toml` and `stores.example.toml`. Your own settings files live outside the release folder.

**Do you edit it?** No. You run it.

## 4. `business_architecture/ontology/`: the modules

**What is in it:** one folder per module, holding the module's source tables and vocabulary, the script that builds it, its shapes and its tests. The ontology is split into modules so that each one can change and be released on its own. Read [`MODULES.md`](business_architecture/ontology/MODULES.md) for the full account.

| Module | What it describes | Its sources are in |
|---|---|---|
| `core` | The process map: business areas, processes and steps | `business_architecture/business_process/`, through the core builders in `release/` |
| `organization` | Who does what: roles and RACI assignments | `organization/` |
| `ref-mpc` | The company's own facts: its entities, their control and its brands | `ref-mpc/` |
| `party` | The customer domain: parties, their roles and their lifecycle | `party/` |
| `kpi` | What each measure means, and what it counts | `kpi/` and `population/` |
| `market-data` | The crack-spread recipes | `market-data/` |
| `data-product` | The data-product portfolio | `data-product/` |
| `value-stream` | How value flows, step by step | `value-stream/` |
| `system` | Which system each process uses | `system/` |
| `lane` | Where a trading process sits | `lane/` |
| `integration` | Rules that apply across modules: which source wins, what a placement claims, what a reader may answer | `authority/`, `placement/` and `consumer/` |
| `technical-graph` | The kinds of thing built on the data platform: tables, views, pipelines, checks | `technical-graph/` |
| `logical-model` | Logical data models and their links to the ontology | `logical-model/` |

These folders beside them hold no module of their own:

- `apqc/`: the element list of the APQC process framework, which the core module's processes cite.
- `provenance/`: the pattern that links a process to one run of it in a system that uses the ontology.
- `discovery-runs/`: one record of each discovery report that was cut into the ontology. The cut writes it.
- `approvals/`: the approval of each change that `apply` makes and of each release made by hand. A correction cut records its approval in `discovery-runs/` instead. The release does not ship it. `apply` makes it when it writes a form's approval record there, and for a release you make by hand you make it yourself and write the approval in it (`HOW-TO-UPDATE.md`, "The release steps", step 3).

Beside the module folders are also the documents that explain the whole ontology: `epm-ontology-guide.html` (what the ontology is for), `epm-walkthrough.html` (how it was built), `MODULES.md` and `competency-questions.md` (the questions the ontology must answer).

**What it does:** it holds the source of every module. The released packages are built from it.

**Which command uses it:** `apply` changes a module's tables and rebuilds it. The full check runs every module's tests.

**Do you edit it?** Not for a change that a form covers: a form and `apply` make it, so it is checked, versioned and recorded. A few changes have no form, such as a minor version that a discovery report asks for, or new wording of a definition that the term-change form does not take, such as a lane's. For those, `HOW-TO-UPDATE.md` says which source to change by hand ("Change a concept's definition" for a definition) and how to release it ("The release steps").

## 5. `business_architecture/ontology/release/`: the builders

**What is in it:** the scripts that turn a module's sources into a released package, and the shared files they all use:

- `build_module.py` writes a module's package. `build_core*.py` build the core module, one script per core version.
- `next_version.py` works out a module's next version, and moves the old package to `releases/previous/`.
- `register_module.py` adds a new module to every place that lists the modules.
- `build_catalog.py` writes `releases/catalog.ttl`, the list of every package.
- `core-vocabulary.ttl` and `shapes.ttl`: the core terms and the checks every module uses.
- `CHANGELOG.md`: the release's history.

**What it does:** it is the factory. It builds the packages that `releases/` holds.

**Which command uses it:** `apply` runs these scripts for you, in its temporary copy.

**Do you edit it?** No.

## 6. `business_architecture/ontology/releases/`: the packages

**What is in it:** one folder per module, and in it one folder per version, such as `releases/kpi/<version>/`. Each version folder is one package:

- `<module>.ttl`: the module's terms, in Turtle. This is the file the stores load.
- `<module>.jsonld`: the same terms, in JSON-LD.
- `shapes.ttl`: the checks that the module's data must pass.
- `manifest.json`: the package's files, with a checksum of each.
- `catalog.ttl` and `CHANGELOG.md`: what the package holds, and what changed in it.

`releases/catalog.ttl` lists every current package. `releases/previous/` holds the packages that newer versions replaced. It ships because the builders read the earlier packages that the current ones were built against, such as core 2.3.0, which the `system` package still names. A build fails without them.

**What it does:** it is the warehouse. These are the files that are loaded into Databricks, Fuseki and Neo4j.

**Which command uses it:** `apply` writes a new version folder here. The runner loads the current ones. The sync check compares the stores with them.

**Do you edit it?** Never. A package is written once, by `apply` or by the builder that the release steps run.

## 7. The checks: `regression/`, `validation/`, `build/` and `step4/`

**What is in it:**

- `regression/`: the competency questions, as SPARQL queries, with the answer each must give (`expected.csv`). `run.py` runs them all.
- `validation/`: the shapes check over the whole graph. Every module's shapes run together and must find no violation.
- `build/` and `step4/`: files from the first build of the ontology that are still read, such as the identity map that the organization module's builder reads and the shapes that the projection manifest reads.

**What it does:** it proves that a change did not break what the ontology already answers. A new term that breaks a check in another module fails here.

**Which command uses it:** `apply` runs the shapes check when it adds a module. The full check, `bash scripts/check.sh`, runs the regression and every test.

**Do you edit it?** No. `apply` adds a new module's questions and shapes when you add a module.

## 8. `business_architecture/ontology/projection/`: loading the stores

**What is in it:**

- `ontology-stores-runbook.md`: every detail of setting up, loading and recovering the stores. The handout sends you to its sections.
- `pipeline.py` and `projection-manifest.json`: how the ontology becomes a property graph in Neo4j, and which files go in.
- `sync_stores.py`: what a current store holds. The loads and the sync check read it.
- `empty_stores.py`: a tool to run by hand, for a store that must start empty. The runner never calls it.
- `projection-report.json`: the record of the last projection into Neo4j that the release itself holds.

**What it does:** it turns the packages into what each store holds, and proves each load lost nothing.

**Which command uses it:** the runner's load steps, the sync check and the reset.

**Do you edit it?** No. Read the runbook when the handout sends you there.

## 9. `scripts/`: the full check and the page builder

**What is in it:**

- `check.sh`: the full check. Run it in Git Bash after every change. Its last line must read `all checks passed`.
- `build_docs_html.py` and `docs_template.html`: build each guide's `.html` page from its `.md` file.
- `pinned-tests.txt`: the tests that `conftest.py` leaves out after a change.

**Which command uses it:** you run `bash scripts/check.sh`. `apply` runs the page builder when it adds a module. The runner's `check` step runs `check.sh`.

**Do you edit it?** No.

## 10. `skills/`: the rules the AI follows

**What is in it:** in the shared folder, the parts of five agent skills that this release uses. The full release holds six skills, whole. A skill is a set of written rules that an AI assistant follows for one kind of task.

- `ontology-change/`: how an AI assistant drives a change through these commands, from a form to loaded stores. Point your assistant at it when you ask it to make a change.
- `ontology/` and `clear-writing/`: the modelling and writing rules that the AI help of `propose` reads, and the method pages of `ontology/` that the guides send you to.
- `ontology-to-lpg/` and `rdf-store/`: only their `scripts/` folders ship, with the code that the Neo4j and Fuseki loads run.

**Do you edit it?** No.

## 11. The rest of `business_architecture/`: the sources and the evidence

**What is in it:**

- `business_process/`: the process map, the two value streams, the office lanes and the data-product portfolio, as JSON. The core module is built from the process map.
- `schema/`: the JSON schemas of those files.
- `reference/`: the evidence behind the definitions: the company's public filings, the industry view, the APQC process framework and vendor descriptions.
- `domain/`: the business glossary, and the decision record that this release was built under (`kpi-store-decisions/`). The full release holds every decision record.

**What it does:** it is where the ontology's definitions come from. The builders and the tests read it.

**Do you edit it?** No. A process map request changes the process map through `apply`.

## 12. `viewer/`, `horoi_viewer/` and `best-practices/`: looking at the ontology

**What is in it:**

- `viewer/index.html`: the ontology viewer. Open it in a browser to explore the modules, their terms and how they connect. It works offline.
- `horoi_viewer/index.html`: a reference guide to the same release: its concepts, how the modules connect, the value streams, and a page for each module.
- `best-practices/controlled-vocabulary.html`: a guide to the first stage of the build, the controlled vocabulary, with a made-up example.

**What it does:** it lets anyone see what the ontology holds, without loading a store.

**Do you edit it?** No. The viewers show the release as you received it. They do not change when you apply a change.

## Where to go next

Open [`HANDOUT.md`](HANDOUT.md), section "Start here", and find your case.
