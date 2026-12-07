# Known open items

Use this page with the [operator handout](HANDOUT.md) and the [update guide](HOW-TO-UPDATE.md). The release goals give the evidence required to close each item. Check the source commit and package index on a validation report before using it for a release decision. [Release acceptance criteria](GOAL.md)

## What the release still needs to prove

| Area | Evidence still needed |
| --- | --- |
| Candidate and package | Verify the full file migration inventory, the reviewed packages and all release checks on one candidate commit. Retain the rights, shapes, competency, taxonomy and package reports for that commit. [Migration method](batches/B66-release-file-map/README.md) · [Validation guide](validation/README.md) |
| Operator runbook | In a clean environment, run the commands in the final runbook with only its listed prerequisites. Record installation, sign-in, store selection, recovery and the platform used. Capture the result on the owner's target platform when it differs from the test platform. [Runbook acceptance criteria](GOAL.md) |
| Local stores | On the exact candidate, retain evidence of each first load, synchronization, competency replay, repeat load and reset. For Neo4j, use both disposable databases and record the copy's outcome on the enterprise stand-in. For Fuseki, record the selected named graphs and show that reset empties the test dataset. [Test-store procedures](projection/README.md) |
| Target stores | Verify the target operating procedure and connection settings with the release owner. Check the copy in its intended deployment, including plugin availability and any composite-database queries. The release owner approves target writes and runs the first Databricks load. [Store acceptance criteria](GOAL.md) |
| Deployment discovery | Exercise lineage, job and pipeline discovery, external measure-link proposals, and their approval route against representative target data. Check the source and scope of each mapping. Keep deployment-specific columns, links and report settings with the deployment. [Logical model guide](ontology/logical-model/README.md) · [Technical graph guide](ontology/technical-graph/README.md) |
| Platform and browser checks | Record the commands executed on each supported operating system and browser. Review the skipped checks and document what evidence covers each gap. Open both packaged viewers and the intake form with the selected index. [Viewer checks](batches/B69-offline-viewer/README.md) · [Intake checks](intake/README.md) |

## Limits to check before operating a store

- Use the approved procedure for the selected index. Before an update or reset, verify the database, selected graph names, and ownership of the data. Keep other writers away while it runs. If it fails partway, compare what the store holds with the index before trying again. [Test-store procedures and expected results](projection/README.md)
- When preparing the target runbook, prove how its loaders handle an interrupted upload, a duplicate run, an incomplete previous copy, stale model nodes and partial reset. Check how the ownership marker is written and which data a replace or reset can delete. Check the proofs for subgraph edges and for queries on the composite view. [Store and runbook acceptance criteria](GOAL.md)
- Keep credentials, platform settings and run outputs in the operator directory. Verify the source index, build receipt and output hashes. Review the checked SQL, mapping and notebook inputs before using them on the deployment. [Operator handout](HANDOUT.md) · [Projection prerequisites](projection/README.md)
- Use the release's verification report to see which document commands were run, which examples were checked without execution, and which dependency versions were pinned. A syntax or pattern check gives a narrower result than a rehearsal. Review the runbook's execution record before relying on a command in the target environment. [Release checks](validation/README.md)
- The offline viewers and intake forms show the selected package snapshot. After an approved change, rebuild them with the replacement index and verify the contents before handing them to readers. Keep forms already in progress with the index and pack that created them. [Check a replacement bundle](HOW-TO-UPDATE.md#check-a-replacement-bundle)

## Intake and deployment decisions

- Confirm deployed systems, roles, domain ownership, and responsibility assignments with the deployment maintainer. Record who owns and uses each input or result. Treat a system's technical platform role, a business portfolio and a data product as separate site mapping questions. [Intake guide](intake/README.md) · [Deployment changes](HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment)
- Review the owning graph's contract before carrying a form answer into RDF. Verify measure grain, scope, quality, status, lifecycle, thresholds, access, and governance fields where relevant. Keep request details such as named people and local settings in the deployment. Route questions about the authority or effect of a certification to the relevant owner. [KPI guide](ontology/kpi/README.md) · [Change the owning graph](HOW-TO-UPDATE.md#change-the-owning-graph)
- Review a requested benchmark measure independently of the published price it uses. The market-data graph identifies prices and quotation scopes. The KPI branch needs evidence for its measure definition, population and process placement. [Market Data guide](ontology/market-data/README.md) · [KPI guide](ontology/kpi/README.md)
- Keep an analytics measure link as a proposal until its source identifier, filter and business definition are validated. Check technical lineage independently of governed ownership. The owner approves any deployment changes. [Data Product guide](ontology/data-product/README.md) · [Technical Graph guide](ontology/technical-graph/README.md)

## Ontology coverage

Review thin areas and remaining evidence gaps in the coverage register. The source register and competency suite show the support for current definitions and relationships. Check language tags, notations, domain and range, code lists, mappings, and rights against the exact candidate. Record any unmapped comparison or unresolved jurisdictional scope. [Coverage](registers/coverage.md) · [Sources](registers/sources.md) · [Competency questions](foundations/competency-questions.md)

The release and its operational targets each require approval. Schedule unattended runs or service identities, target plugin changes, and any backport to a separate maintained codebase through their own decisions. Check disagreements between reference and deployment graphs with the relevant owner. [Reference and deployment authority](ontology/integration/authority.md) · [Decision register](registers/decision-register.md)
