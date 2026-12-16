# DS_Business_Process

DS_Business_Process is a reference ontology for downstream oil and gas. It describes common business processes, the measures used to understand them, and the roles, systems, data products and market definitions they use. A deployment supplies its own organization, operating rules, system installations and data bindings.

Release 1.0.0 was issued from tag `downstream-ontology-1.0.0`. Its 13 module packages carry the issue date 2026-12-10. The GitHub release was published on 2026-12-12. The [changelog](CHANGELOG.md) lists what each release contains. The [release goal](GOAL.md) records the checks and approval behind 1.0.0. The protected KPI Store 1.2 commit, `ddf6b68`, supplies the migration baseline.

To run or change the release, follow the [operator handout](HANDOUT.md). To see the ontology first, open one of the offline viewers. To request a measure or a change, start in the bundle's `intake/` folder. For a tour of what each folder holds, read the [folder walkthrough](CODE-WALKTHROUGH.md).

## Use the ontology

- Follow a measure across modules and find the evidence and build steps behind it. [Ontology guide](ONTOLOGY-GUIDE.md)
- Open `viewer/index.html` or `horoi_viewer/index.html` in an assembled bundle. Both pages work offline and show which packages and source commit they use. [Viewer guide](batches/B69-offline-viewer/README.md)
- Browse the modules to find the graph that owns a term and check its dependencies. [Module guide](ontology/MODULES.md)
- Check terms used in requests and guides. [Business glossary](BUSINESS-GLOSSARY.md)
- Find the data responsibilities and boundaries for commercial pricing, market data, risk and customers. [Data domain register](DATA-DOMAIN-REGISTER.md)
- Open the browser form or Excel workbook in the bundle's `intake/` folder to request a measure or ontology change. The offline form guide explains how to complete it. The build guide explains how to rebuild the pack, validate answers and run its examples. [Form guide](intake/how-to-use-the-form.html) · [Intake build](intake/README.md)
- List the competency questions or run an individual question against the selected packages. [Competency regression guide](regression/README.md)
- Use Logical Model for entities, attributes and declared keys. A deployment keeps its original source export and owns its links to business terms and implementation. [Logical Model guide](ontology/logical-model/README.md)

## What the bundle contains

| Path | Contents |
| --- | --- |
| `releases/` | Versioned RDF packages, shapes, module catalogs and the collection catalog. Each package manifest names its files, hashes and dependencies. |
| `preview-index.json` | The file inventory and source commit for a preview. |
| `package-index.json` | The file inventory, hashes and source commit of an issued bundle. |
| `release-approval.json` | The owner's approval of the issued bundle, with the decision that records it. |
| `process-authority/` | The process map, office lanes and value streams exported as JSON, with the schema of the value-stream files. |
| `viewer/` and `horoi_viewer/` | The two offline viewers. Horoi's licence and notice sit beside its page. |
| `intake/` | The browser form, workbook, answer schema, and guides for users and architects. |
| `projection/offline/` | The retained inference output and its build receipt from the file-only projection run. |
| `projection/neo4j-spec.json` | The advisory graph design generated from the selected packages and their shapes. |
| `skills/` | The reusable method, review and operator files selected by the skill-bundle receipt. |
| `migration/skills-source.json` | The reviewed source commit, file hashes and modes for the staged skills. |
| `APQC-NOTICE.txt` | Attribution and licence notice for the APQC process classification material. |

The RDF packages are the reference copy. A store holds a validated copy or projection of those packages. The [projection guide](projection/README.md) covers file-only RDF and property graph preparation and two local store rehearsals. The Neo4j rehearsal loads the projection, checks the copy and clears both databases. The Fuseki rehearsal loads the indexed RDF, compares it with the selection and clears its test dataset. Target-environment procedures still need migration and rehearsal. Use the working [operator handout](HANDOUT.md) and [update guide](HOW-TO-UPDATE.md) for the supported preview steps. Use the [store runbook](projection/ontology-stores-runbook.md) for the ordered disposable rehearsal. The [known open items](KNOWN-OPEN-ITEMS.md) track release and deployment gaps. The release owner runs the first Databricks load in the target environment after release approval.

## Build and check a preview

Use a clean checkout of the source commit, Git, uv and Python 3.11 or later. Keep store settings, credentials and run outputs outside the source checkout and assembled bundle. The assembly instructions pin the Python dependencies. The assembly checks the module packages and the combined shapes. The replay checks the selected graphs against the saved competency answers. Both steps run without a graph store. [Assembly and replay commands](batches/B72-release-package-inputs/README.md)

The preview assembler writes `preview-index.json`. Pass that index and `--preview` to the [viewer builds](batches/B69-offline-viewer/README.md), [intake builds](intake/README.md) and [file-only projection and retention](projection/README.md). For the projection, use the Java and pinned ROBOT version documented in that guide. Stage the skills first from a separate checkout of the maintained skills repository at the pinned commit. Copy the staged skills and the matching receipt into the preview. The skill bundle also stages three tools carried over from the predecessor. [Skill staging](batches/B71-skill-bundle/README.md)

Use the [dependency report](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change) to see which packages a module change affects. Follow the lane selected by `scripts/lane.sh`. [Run the checks](#run-the-checks) says which script each lane runs. Run the full release checks on the final source commit. CI's `stores` input runs the predecessor's store procedures only. The [store runbook](projection/ontology-stores-runbook.md) rehearses the stores for this release. The [open items](KNOWN-OPEN-ITEMS.md) record checks and rehearsals still due. The source checkout includes the protected predecessor needed by the migration tests. [Release checks](validation/README.md)

## Run the checks

Two scripts check the repository. CI runs the same scripts on Linux and on Windows.

| Script | When to run it |
| --- | --- |
| `scripts/check-dsbp.sh` | Before you push a change for which `scripts/lane.sh` prints `dsbp`. Every file of such a change is under `ds_business_process/`, none is straight in `ds_business_process/batches/`, and none is a pytest setting. |
| `scripts/check.sh` | Before you push a change for which `scripts/lane.sh` prints `full`, and on the final commit of a release. |

Run the script for your change from the top folder of a Git checkout. `bash scripts/check-dsbp.sh` ends with `the scoped DS_Business_Process checks passed; the full check is scripts/check.sh`. `bash scripts/check.sh` ends with `all checks passed`. Both need the protected predecessor commit in the checkout's history, because the migration tests compare against it. [Release checks](validation/README.md)

## Change the ontology

Start with the [build and vocabulary guides](best-practices/README.md) and the current [module guide](ontology/MODULES.md). Record the evidence, the expected result, and the question that checks it. Each batch under `batches/` keeps its expected changes and validation alongside the implementation. Link changes to the [decision register](registers/decision-register.md) and the migration ledgers (`migration/`). The migration ledgers stay on the release owner's machine (DSBP-DEC-0431, item 5). Git ignores the folder and the repository does not publish it, because it carries the predecessor's company namespace. The one tracked file in it is the skill bundle's receipt, `migration/skills-source.json`. Tests and checks that need the ledgers are skipped in a copy without them, and the intake steps that change the Core or KPI source stop with the reason. Send release decisions and guide defects to the release owner.

The reference term namespace uses `https://w3id.org/ds-bp/ontology/`. These working identifiers establish term identity. The release owner approves namespace hosting. The identifiers stay stable through changes of label or placement.

The [source inventory](registers/sources.csv) lists the publications and publishers. The [source summary](registers/sources.md) explains the remaining flags. Module graphs carry the rights statements and the bundle includes the APQC and viewer notices. [Rights check](batches/B75-release-rights/README.md)

## Who to ask

Send questions about a reference term to the maintainer of the module that owns it. Send questions about a deployment to that deployment's maintainer. Send release decisions and guide defects to the release owner.

## Sources and research

Working research cited under `research/` stays in the project's working files because it discusses the internal 1.2 baseline. The reference graphs carry the public sources the build uses. The definition batch includes its company-neutral [evidence register](batches/B5-definitions/changes.csv).


## Trace to the predecessor release overview

Use this trace when moving from the original release overview to the indexed reference package. Consult the protected predecessor for the original files and deployment commands. [Migration baseline](GOAL.md)

| Predecessor section | Current reference |
| --- | --- |
| What KPI Store does | The reference packages, forms and offline viewers are described above. [Use the ontology](#use-the-ontology) |
| The two step-by-step guides | Use the [operator handout](HANDOUT.md) and [update guide](HOW-TO-UPDATE.md) for the current procedures. |
| What is in this folder | Read the selected package index for the files and their hashes. [Bundle contents](#what-the-bundle-contains) |
| Before you run anything | Check the source commit, package index and prerequisites for the operation you will run. [Build and check a preview](#build-and-check-a-preview) |
| The commands | Use the assembly, form, competency and projection commands linked above. The production runner and deployment-specific commands remain on the [open-items guide](KNOWN-OPEN-ITEMS.md). |
| Run the checks | Save the scope, source commit, index and result of each check. Run the full release gates and store rehearsals on the release candidate. [Release checks](validation/README.md) |
| The logical models | Locate a logical entity or key in the reference model. Check deployed schema and lineage in its deployment records. [Logical Model guide](ontology/logical-model/README.md) |
| Names, namespaces and terms | Use the stable reference identifiers from the selected graph. [Module guide](ontology/MODULES.md) |
| Licences and sources | Verify the packaged licence and notices against the selected index. [Rights check](batches/B75-release-rights/README.md) |
| Who to ask | Send reference questions to the owning module maintainer, deployment questions to the deployment's maintainer, and release decisions to the release owner. [Change the ontology](#change-the-ontology) |
