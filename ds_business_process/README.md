# DS_Business_Process

DS_Business_Process is a reference ontology for downstream oil and gas. It describes common business processes, the measures used to understand them, and the roles, systems, data products and market definitions they use. A deployment supplies its own organization, operating rules, system installations and data bindings.

Release 1.0 is in development. The [release goal](GOAL.md) defines the checks and approval required before issue. The [build status](BUILD-STATUS.md) records the work to date. The protected KPI Store 1.2 commit, `ddf6b68`, supplies the migration baseline.

## Use the ontology

- Open `viewer/index.html` or `horoi_viewer/index.html` in an assembled bundle. Both pages work offline and show which packages and source commit they use. [Viewer guide](batches/B69-offline-viewer/README.md)
- Browse the modules to find the graph that owns a term, check its dependencies, and find the relevant competency questions. [Module guide](ontology/MODULES.md)
- Open the browser form or Excel workbook in the bundle's `intake/` folder to request a measure or ontology change. The intake guide explains the form, evidence and example answers. [Intake guide](intake/README.md)
- Use Logical Model for entities, attributes and declared keys. A deployment keeps its original source export and owns its links to business terms and implementation. [Logical Model guide](ontology/logical-model/README.md)

## What the bundle contains

| Path | Contents |
| --- | --- |
| `releases/` | Versioned RDF packages, shapes, module catalogs and the collection catalog. Each package manifest names its files, hashes and dependencies. |
| `preview-index.json` | The file inventory and source commit for a preview. The release process uses a reviewed `package-index.json` for a candidate. |
| `viewer/` and `horoi_viewer/` | The two offline viewers. Horoi's licence and notice sit beside its page. |
| `intake/` | The browser form, workbook, answer schema, and guides for users and architects. |
| `projection/offline/` | The retained inference output and its build receipt when the projection rehearsal has passed. |
| `skills/` | The reusable method, review and operator files selected by the skill-bundle receipt. |
| `APQC-NOTICE.txt` | Attribution and licence notice for the APQC process classification material. |

The RDF packages are the reference copy. A store holds a validated copy or projection of those packages. The [projection guide](projection/README.md) covers the file-only RDF and property graph preparation. Neo4j and Fuseki load, comparison and reset still need a clean rehearsal. The release owner runs the first Databricks load in the target environment after release approval.

## Build and check a preview

Use a clean checkout of the source commit, Git and uv. The assembly instructions pin the Python dependencies. The assembly checks the module packages and the combined shapes. The replay checks the selected graphs against the saved competency answers. Both steps run without a graph store. [Assembly and replay commands](batches/B72-release-package-inputs/README.md)

After assembly, use the [viewer build](batches/B69-offline-viewer/README.md), [intake build](intake/README.md), [skill staging](batches/B71-skill-bundle/README.md) and [file-only projection](projection/README.md) instructions for the supplementary files. The projection guide gives the Java and ROBOT requirements for its run.

From the source checkout, use `scripts/check-dsbp.sh` for changes confined to `ds_business_process/` and `scripts/check.sh` for the full repository check. Run the complete release checks on the final source commit. The source checkout includes the protected predecessor needed by the migration tests. [Release checks](validation/README.md)

## Change the ontology

Start with the [build and vocabulary guides](best-practices/README.md) and the current [module guide](ontology/MODULES.md). Record the evidence, the expected result, and the question that checks it. Each batch under `batches/` keeps its expected changes and validation alongside the implementation. Link changes to the [decision register](registers/decision-register.md) and the [migration ledgers](migration/). Send release decisions and guide defects to the release owner.

The reference term namespace uses `https://w3id.org/ds-bp/ontology/`. The reference identifiers stay stable through changes of label or placement. The [projection guide](projection/README.md) records how the file-only run represents them. The [source register](registers/sources.md) lists the sources, their publishers, and the flags that still need attention. Module manifests and the bundle notices record licence terms.
