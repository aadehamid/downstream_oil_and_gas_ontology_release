# Read and build the downstream ontology

Use the package index that came with the bundle. It identifies the source commit, each selected module version and the files that belong to it. The two offline viewers read that selection. Start with a process ID, a measure ID or a label and follow its recorded links into the modules that own the corresponding definitions. [Bundle contents](README.md#what-the-bundle-contains) · [Offline viewers](batches/B69-offline-viewer/README.md)

## Find the right graph

| Question | Where to start |
| --- | --- |
| Where does the work sit? | Follow the active Core hierarchy. Read the Commercial Hydrocarbon Lifecycle and Order to Cash exports to see which capabilities and processes realize their stages. Use Lane to identify the office context. [Process authority](process-authority/README.md) · [Value Stream](ontology/value-stream/README.md) |
| What does a measure mean? | Read the KPI definition, population, unit and primary process. Use Market Data for the definition of a published assessment or a series recipe. [KPI](ontology/kpi/README.md) · [Market Data](ontology/market-data/README.md) |
| Which roles and data products are involved? | Read Organization for role types and reference responsibilities. Read Data Product and System for the design and supporting capabilities. Trace ownership through the declared relationship in Integration. [Module guide](ontology/MODULES.md) · [Process placement](ontology/integration/placement.md) |
| Which system actually produced the data? | Consult the deployment's Technical Graph for its assets, versions, lineage and builds. Use a Logical Model graph for its modeled entities, attributes and keys. Use deployment records to verify the link from the design to a physical asset. [Technical Graph](ontology/technical-graph/README.md) · [Logical Model](ontology/logical-model/README.md) |
| Which source supports the definition? | Follow the source links on the term or fact. Check the adopted authority and the reasons for any competing evidence in Integration. [Evidence authority](ontology/integration/authority.md) · [Source register](registers/sources.md) |

Reference modules hold the classes, properties and definitions, along with industry-neutral instances such as the process hierarchy and controlled terms. A deployment holds its named organization, local settings, actual system installations, observations and data bindings. Its business systems hold transaction records and measured values. [Modeling policies](foundations/policies.md) · [Change scope](HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment)

RDF identifies statements and their resources. SKOS supplies labels, concept schemes and hierarchy links. SHACL tests constraints that the ontology expects data to satisfy. The package includes RDF in Turtle and JSON-LD and keeps the shapes and catalog beside each version. [RDF 1.1](https://www.w3.org/TR/rdf11-concepts/) · [SKOS](https://www.w3.org/TR/skos-reference/) · [SHACL](https://www.w3.org/TR/shacl/)

## Follow a measure into the process tree

Search for **Refinery throughput** or its ID, `DSBP-M-000004`. The definition counts crude oil and other feedstocks processed in a period. Its unit is barrels per day. KPI classifies it as operational and records analysis and input roles. Its `isMeasureOf` link leads to **Perform Production Accounting** (`DSBP-P-000217`). Its `informsProcess` link leads to **Refining** (`DSBP-P-000684`), where the aggregate supports interpretation of per-barrel economics. [KPI definitions](ontology/kpi/kpi.ttl) · [EIA refinery inputs](https://www.eia.gov/tools/glossary/index.php?id=Refinery) · [Placement evidence](batches/B35-kpi-module/inputs/measure-process-links.csv)

Follow the measure's source links before comparing it across deployments. Confirm the period, unit and included feedstocks. Use the source query to find evidence in the selected graph, then run the saved competency answers from the package index. The deployment owner can use the intake form to identify the physical inputs and the owner of their production. [Measure source query](regression/queries/q44-sources.rq) · [Competency replay](regression/README.md) · [Intake pack](intake/README.md)

## Review and change the model

1. Establish the scope, competency questions and evidence policy. Use the question to choose the owning module or deployment. [Foundations](foundations/requirements.yaml) · [Scope](foundations/scope-review.md)
2. Record the original wording and source location for each incoming field. Assign the predecessor identity, proposed successor and evidence disposition in the working trace. Keep raw source evidence available for review. [Source intake](batches/B6-sources/README.md) · [Fact dispositions](batches/B22-fact-dispositions/README.md)
3. Check the type of claim. Distinguish taxonomy parents from workflow sequence, a process from a capability or measure, and a primary measurement from a link used for analysis. Use qualified records when a fact needs its own evidence, condition, scope or other detail. [Placement](ontology/integration/placement.md) · [Source-to-process trace](registers/core-source-trace.csv)
4. Record the proposed change, evidence and maintainer decision. Edit the owning graph, and use the source and term maps to detect duplicates, retired identifiers and pending decisions when another module depends on the change. [Decision register](registers/decision-register.md) · [Change procedure](HOW-TO-UPDATE.md)
5. Build the selected packages and run the competency, shape, rights and release checks. Build the intake pack and both viewers from that index. Save the exact candidate and the check results for the release owner. [Assembly](batches/B72-release-package-inputs/README.md) · [Validation](validation/README.md) · [Rights](batches/B75-release-rights/README.md)

Use the [ontology build playbook](../skills/ontology/references/playbook.md) for the reusable gated method. Use the [build status](BUILD-STATUS.md) and [coverage register](registers/coverage.md) for the current state and the closeout evidence.

## Carry forward the architecture review distinctions

The predecessor playbook captured the source wording and review decisions in batches. These distinctions explain how to read the evidence and where to raise a change. Check the 1.0 decision register and the deployment's authority records before applying them as operating controls.

| Review area | Distinctions to retain |
| --- | --- |
| Submission and stewardship | The accountable process decides the business content. Stewardship verifies the authority and completeness of the submission. Controlled inputs, traceable decisions and an exception owner preserve the record. |
| Billing, cash application and collection | Billing uses validated commercial and transaction evidence. A correction retains the link to its predecessor. Cash application follows remittance evidence with a separate record for exceptions. Dispute adjudication and collection recovery have separate responsibilities. |
| Accounting and credit | Finance and Tax establish accounting policy and delegated authorities. The applicable Credit authority decides exposure limits and holds. A commercial instruction for settlement or reimbursement has its own approval and execution evidence. |
| Service, release and exceptions | Service coordinates the customer request and routes substantive decisions to their owners. Released work carries its approval into execution. An exception goes through its governing authority independently of the process applying the control. |
| Planning and measurement | Analysis informs decisions, strategy establishes direction within delegated authority, and execution follows the approved plan. A forecast estimates an outcome, a target expresses a commitment, and a plan sets operating intent. Use the KPI intake to agree a measure's definition and its role. |
| Consent and physical operation | Contact uses permission evidence from the consent framework. The physical operation produces custody and measurement evidence. Commercial validation links that evidence to the commercial record. |
| Trading and loading | Book ownership and the system of record distinguish trading capture from terminal sales capture. Loading authorization draws on the approved controls for identity, credit, tax, allocation and safety. Track the owner and evidence of each control. |

[Current decisions](registers/decision-register.md) · [Data responsibilities](DATA-DOMAIN-REGISTER.md) · [Market Data and Commercial Risk](MARKET-DATA-AND-COMMERCIAL-RISK.md)

## Follow a logical model into deployment

Keep the source export associated with its tool and version. Check that the export parses in its original format, identify its entities and keys, and review the links to business definitions. Verify the model and the links together before recording a build. Keep downstream instances and physical names in the deployment. [Logical Model procedure](ontology/logical-model/README.md) · [Technical Graph guide](ontology/technical-graph/README.md)

## Use the stores and check their agreement

Fuseki receives the selected RDF graphs. Neo4j receives the checked projection, including qualified relations and retained inference when it is selected. Databricks encodes the selected RDF data in rows and the load check reconstructs the dataset to compare hashes. Keep the index, exact run reports and saved graph walks together. Use disposable rehearsal servers for the validation before release. The deployment owner approves target loads. [Store procedures](projection/README.md) · [Operator handout](HANDOUT.md) · [Open validation and deployment items](KNOWN-OPEN-ITEMS.md)

## Find the successor to a predecessor guide

The protected 1.2 tree at `ddf6b68` holds the original hierarchy, figures, examples, review logs and deployment assumptions. This guide links to the current 1.0 sources for each subject group.

| Predecessor document | Current material |
| --- | --- |
| Ontology folder README | The [release overview](README.md) and [module map](ontology/MODULES.md) identify the active graphs, file contents, conventions and status. |
| Business Process Architecture Playbook | [Model review](#review-and-change-the-model) and [architecture distinctions](#carry-forward-the-architecture-review-distinctions) preserve the review workflow and rules. The [source trace](registers/core-source-trace.csv) points to the records that implement decisions. The concept dispositions are in the migration records, which stay with the release owner ([why](README.md#change-the-ontology)). |
| Ontology guide | [Find the right graph](#find-the-right-graph) and the [worked measure](#follow-a-measure-into-the-process-tree) explain how to move across modules. The [competency suite](regression/README.md), [model build](ontology/logical-model/README.md) and [store guide](projection/README.md) supply the executable checks. |
| End-to-end walkthrough | The current [process map and value streams](process-authority/README.md), [build method](../skills/ontology/references/playbook.md), [change procedure](HOW-TO-UPDATE.md) and [operator handout](HANDOUT.md) cover navigation, build, change and store rehearsal. The [package index](batches/B72-release-package-inputs/README.md) and [open items](KNOWN-OPEN-ITEMS.md) identify the exact selected inputs and remaining work. |
