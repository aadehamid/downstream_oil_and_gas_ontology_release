# Known open items

Use this guide to check which operator steps and release decisions still need evidence. Review each report against its source commit and package index before using it for a release decision. [Operator handout](HANDOUT.md) · [Update guide](HOW-TO-UPDATE.md) · [Release acceptance criteria](GOAL.md)

## Release checks and rehearsals

| Area | Evidence still needed |
| --- | --- |
| File and package acceptance | Finish the file inventory, verify the assembled successors, and record the owner's exact approved exclusion list in the migration directory. Resolve the V5 text findings and retain the final file map with the four scan columns. Rebuild both viewers and the intake pack and retain the verified output and receipts for the same candidate. [Migration and approval checks](batches/B66-release-file-map/README.md) |
| Repository and ontology checks | Run the full repository check on the candidate. Start CI on that commit with the `stores` input enabled so the disposable Neo4j and Fuseki tests run. Supply the Java prerequisites for V8 and retain the no-skip V1–V9 output, including Core V9 with its release question list. Packaged preview replay provides separate evidence. Keep the exact successful package, rights, shape, competency and taxonomy reports. [Release acceptance criteria](GOAL.md) · [Ontology checks](validation/README.md) |
| Standards and design checks | Save the OOPS! report with zero critical findings, the FOOPS! result, qSKOS with no errors and the reasoner's unsatisfiable-class result. Complete the module SSSOM mappings and record reasons for departures from applicable practice. [Design acceptance criteria](GOAL.md) · [Survey register](foundations/survey-register.md) |
| Shared skills and release review | Resolve each skill-gap row and merge the accepted reusable updates after independent review and owner approval. Stage the approved source of the skills and verify their receipt. Apply DSBP-DEC-0051 when cutting the release. Complete independent review of the release pull request, close or answer every finding, and obtain the owner's approval. [Skill gaps](registers/skill-gaps.csv) · [Skill staging](batches/B71-skill-bundle/README.md) · [Decision register](registers/decision-register.md) |
| Target runbook | Migrate the target-environment runbook and its missing tools. In a clean container with only the listed prerequisites, copy every command in order and record the result. If any step needs a fix, rerun from the beginning and save the log with the release. Capture the owner's target-platform checks where they differ from the clean container. [Runbook acceptance criteria](GOAL.md) |
| Local stores | Verify the required load, sync, questions, repeat-load and reset steps against the exact candidate. The current Fuseki procedure compares named graphs, tests a repeat without a write, runs one hierarchy question and resets its disposable dataset. The Neo4j procedure rehearses a load, copy verification, a hierarchy question and reset across two test databases. Complete any remaining scenarios before recording the release acceptance result. [Current rehearsals](projection/README.md) |
| Owner's stores and Databricks | Run the applicable load, sync, question and reset steps on the owner's stores in the authorized scope and retain exit-status logs. Verify Databricks with tests and a dry run. The release owner runs the first Databricks load on the target after approval. Test the target composite-database questions and enterprise copy with the intended plugin configuration. [Store acceptance criteria](GOAL.md) |
| Platform and browser coverage | Record each supported platform and browser used in a rehearsal. Carry forward the need to verify Windows install, sign-in, file-mode and stopped-process cleanup behavior. Rebuild both viewers and exercise them with the indexed package. Migrate the intake browser check and test the form and workbook on the intended clients. [Viewer checks](batches/B69-offline-viewer/README.md) · [Current intake pack checks](intake/README.md) |

## Store and deployment gaps

- Before any approved write, verify the intended database, selected graph names and ownership of the data. The current procedures cover local test stores. The target update, interruption and recovery procedures still need implementation and rehearsal. Verify stale-node handling, ownership markers, partial reset, concurrent runs and validation of a resumed load. Prove the edges of each subgraph and replay the questions on the applicable composite view. [Local procedures](projection/README.md) · [Store acceptance criteria](GOAL.md)
- Migrate the target loader, discovery, notebook and cross-graph mapping tools. Test lineage, job and pipeline discovery, external measure-link proposals, and their approval route on representative deployment data. Verify each mapping against its declared authority. Keep credentials, settings and run outputs in the operator directory. [Migration inventory](batches/B66-release-file-map/README.md) · [Logical model](ontology/logical-model/README.md) · [Technical graph](ontology/technical-graph/README.md)
- Verify published artifacts from their recorded index and receipt. The predecessor flagged sensitivity to the order of inferred statements and stale projection receipts after a new cut. In 1.0 retain fresh projection evidence for each selected index and verify the generated files. Review exact ownership and transactional guarantees when the target procedures are migrated. [Projection inputs and receipts](projection/README.md)
- Review which instructions ran on each platform, which examples received static checks and which checks need a person or external service. Record skipped Windows skill tests and review whether a maintained successor still needs equivalent coverage. Check package changelogs for the applicable known-gap convention. [Command checks and their limits](../scripts/DOC-SNIPPETS.md) · [Skill gaps](registers/skill-gaps.csv)
- Rebuild both offline viewers and the intake forms after an approved change. Keep active requests with their original pack and selection until the maintainer confirms their transition. Schedule unattended runs, service identities, target plugin changes and any backport through their own decisions. [Check a replacement bundle](HOW-TO-UPDATE.md#check-a-replacement-bundle) · [Decision register](registers/decision-register.md)

### Checks for the target deployment tools

Carry these checks into the deployment runbook as its missing procedures are implemented.

- Verify the bundle and its configuration together before load. Detect inconsistent settings and package bytes after a partial transfer. Keep credentials outside the package and inspect the assembled files before distribution. Test database permissions and the operations the loader can execute. [Package and store checks](batches/B72-release-package-inputs/README.md)
- Test a failed submission, an interrupted load and a retry. Confirm that a retry either resumes the recorded operation or starts a new one deliberately. Check that a missing or stale store record remains visible. Compare completed loads using content hashes and exact questions. [Store acceptance criteria](GOAL.md)
- Test a partial reset, a store with other data and a concurrent writer. Confirm that the procedure leaves data outside the release alone. Verify graph identities and the exact edges, including replacement and lineage links. Counts alone cannot detect swapped endpoints. [Store and deployment gaps](#store-and-deployment-gaps)
- Preserve the original discovery report and validate the kind of each row and the scope of each decision before applying a correction. Exercise failed staging, retry and rollback. Match schema and role mappings against the intended deployment and show why a question returns no rows. Verify those mappings again before a subsequent load. [Update guide](HOW-TO-UPDATE.md)
- Check that release archives exclude runtime caches and private settings. Record the tool and dependency versions used for the rehearsal. Static checks can confirm that a document mentions an option or uses balanced Cypher syntax. Rehearse the command to prove its behavior. [Command checks](../scripts/DOC-SNIPPETS.md)

## Intake and modeling gaps

- Confirm deployed systems, roles, domain ownership and responsibility assignments with their maintainer. Classify platform and source-system roles, portfolios and data products against the deployment evidence. Keep local examples in deployment records. [Deployment changes](HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment)
- Use the modeled grain and population for established measures where applicable. Review the catalogue's fields with no ontology target, including domain, quality rule, status, lifecycle and thresholds. Keep these answers in the request until an approved model or deployment record supplies a target. Review certification authority before assigning approval rights. [Intake catalogue](intake/catalogue.toml) · [KPI model](ontology/kpi/README.md)
- The current checker records completeness and authorization for handoff. Migrating automated proposal, application and release-cut workflows is still open. Name checks find spelling conflicts. Semantic duplicates still need model review. [Intake procedure](intake/README.md) · [Migration evidence](batches/B66-release-file-map/README.md)
- Review a requested benchmark measure independently of the published price it uses. Document its meaning, population and process placement. Keep an external analytics link as a proposal until its source identifier, filter, business meaning and authority are checked. [Market Data](ontology/market-data/README.md) · [KPI](ontology/kpi/README.md) · [Data Product](ontology/data-product/README.md)
- Confirm a role or system with the deployment owner before adding, moving or retiring it. Reconcile local form options with the selected ontology. Distinguish platforms from source systems and portfolios from data products. Confirm domain ownership and governance responsibilities. Check dependent modules and any intake requests in progress before replacing a bundle. [Intake pack](intake/README.md) · [Update guide](HOW-TO-UPDATE.md)

## Remaining ontology decisions

The proposed definition of Define Internal Marketing Communications Strategy still needs a downstream evidence decision. The release build carries the inherited definition and APQC adoption. [Proposal and evidence](batches/B158-internal-marketing-definition/README.md)

Use the coverage and decision registers for thin areas, dependencies and owner decisions. The source register and competency suite show support for current definitions and relationships. The trace below connects the predecessor ontology guide to current review and deployment records. Check conflicting reference and deployment claims with the maintainer of each graph. [Coverage](registers/coverage.md) · [Decision register](registers/decision-register.md) · [Scope review](foundations/scope-review.md) · [Reference and deployment edits](HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment)

## Trace to the predecessor operator guide

Commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` retains the predecessor's root `KNOWN-OPEN-ITEMS.md`, including its platform-specific evidence and deployment instructions. Use the current checks below for the corresponding 1.0 work. This trace records the guidance migration. Each task closes when its own evidence or decision is recorded. [Migration baseline](GOAL.md)

| Predecessor section | Current reference |
| --- | --- |
| What has not run yet. What was rehearsed, and what was not. | [Release checks and rehearsals](#release-checks-and-rehearsals) |
| Questions that wait for a person. | [Intake and modeling gaps](#intake-and-modeling-gaps) and [remaining ontology decisions](#remaining-ontology-decisions) |
| Limits of this release. | [Release checks and rehearsals](#release-checks-and-rehearsals), [store and deployment gaps](#store-and-deployment-gaps) and [checks for the target deployment tools](#checks-for-the-target-deployment-tools) |
| The KPI intake pack. Ontology updates to make on the target environment. | [Intake and modeling gaps](#intake-and-modeling-gaps) and [deployment changes](HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment) |
| Gaps in the ontology's content. | [Release checks and rehearsals](#release-checks-and-rehearsals) and [remaining ontology decisions](#remaining-ontology-decisions) |
| Later, not in this release. | [Store and deployment gaps](#store-and-deployment-gaps) and [remaining ontology decisions](#remaining-ontology-decisions) |

## Trace to the predecessor ontology guide

The protected predecessor commit keeps the original ontology open-items guide and its HTML edition. Its questions describe one deployment. Use this trace to find the current reference or deployment record for each group. The linked decisions and checks determine whether an item can close. [Migration baseline](GOAL.md)

| Predecessor section | Current reference |
| --- | --- |
| Decisions for the decision owner | The release owner decides whether, where and under which identity store sync runs. Keep manual and automated runs subject to the same package and store checks. [Store and deployment gaps](#store-and-deployment-gaps) |
| What we need from the business | Carry the questions below to the maintainers who can verify their answers. [Intake and modeling gaps](#intake-and-modeling-gaps) |
| Gaps the process map and value streams still record | Compare each former gap with Core and the two reviewed streams. Use the trace below before closing a gap. |
| Work we can do without the business | Rehearse store drift checks, keep shape messages reproducible and record the process model's decisions. [Local rehearsals](projection/README.md) · [Shape checks](validation/SHACL.md) · [Decision register](registers/decision-register.md) |
| Parked, each until its trigger | Review the scope and trigger in the current coverage and decision registers before restarting the item. Hosted identifiers, publication and target integration still require the owner's decisions. [Scope review](foundations/scope-review.md) · [Coverage](registers/coverage.md) |

### Earlier business closeout questions

| Earlier points or module | Where to take the question |
| --- | --- |
| Points 1 and 2, ownership and mandate | Identify the maintainers of the module, its data and its deployed systems. Record market data accountability in organization and deployment governance. [Organization](ontology/organization/README.md) · [Market Data](ontology/market-data/README.md) |
| Point 5, product codes | Confirm product codes and their traded scope with the deployment owner. Map codes to the Party product scheme with the source and edition recorded. [Party](ontology/party/README.md) |
| Points 6 and 9, local roles | Verify the activities and responsibilities of the roles before proposing a merge or changing a definition. [Organization](ontology/organization/README.md) · [Change classification](HOW-TO-UPDATE.md#classify-the-change-before-editing) |
| Point 10 and KPI changelog, measure scope and earlier identifiers | Verify what each measure counts. Use the predecessor measure map to trace earlier identifiers, and validate the benchmark and measure as separate terms. [KPI](ontology/kpi/README.md) · [Measure migration](migration/kpi-term-map.csv) |
| Points 11 to 18 and System changelogs, systems and interfaces | Verify local system capabilities, source-to-target flows, identifiers, records supplied and product editions with their maintainers. Keep platform names, account key mappings and partner data exchanges in the deployment. [System](ontology/system/README.md) · [Logical Model](ontology/logical-model/README.md) · [Technical Graph](ontology/technical-graph/README.md) |
| Market Data changelog, price definitions and series legs | Check each series and component against publisher evidence. Record the terms, recipe and issue that apply to the selected series. [Market Data](ontology/market-data/README.md) |
| Data Product changelogs, local portfolio and benchmark lineage | Verify the deployed products, data windows, scaling, source joins, measures and lineage. Keep their implementation records with the deployment and apply the reference profile to shared concepts. [Data Product](ontology/data-product/README.md) · [Reference and deployment edits](HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment) |

### Earlier process and stream gaps

| Earlier area | Current evidence to check |
| --- | --- |
| Enabling functions | Review each function's scope, evidence and remaining gaps in the coverage register. A model entry alone does not close its evidence needs. [Coverage](registers/coverage.md) |
| Loss control and the commercial stream | Check the Core movement reconciliation boundaries and prove each claimed stream handoff. [Movement reconciliation evidence](research/loss-gain-and-feedstock-evidence.md) · [Commercial stream flow evidence](batches/B58-commercial-hydrocarbon-lifecycle/flow-evidence.md) |
| Retail transaction capture and payment | Check the level of commercial and marketing coverage and verify any local integration against the deployment records. [Coverage](registers/coverage.md) · [Technical Graph](ontology/technical-graph/README.md) |
| Blending | Check the refining scope and its interfaces to certification and movement. [Refining coverage](registers/coverage.md) |
| Credit, receivables, collections and local data products | Read the Order to Cash process boundaries. Verify data products and their exact sources in the deployment. [Order to Cash](batches/B57-order-to-cash/README.md) · [Data Product](ontology/data-product/README.md) |
| Collections, disputes, receivables close and bad debt | Check the current collection, dispute and close steps against the scope and evidence in Order to Cash. [Collection and dispute coverage](batches/B57-order-to-cash/README.md#collection) |
| Buyer-side intercompany procurement and fees | Check procurement and finance coverage. Review any deployment-specific placement and fee handling with the responsible owners. [Coverage](registers/coverage.md) |
