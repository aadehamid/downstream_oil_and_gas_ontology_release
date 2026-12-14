# Known open items

The release pull request carries the acceptance record for its candidate.
Match the source commit and index SHA-256 to each package, design and
rehearsal report. Use the source commit to match the repository checks and
independent review. Record a requirement as met when its matching evidence
passes. Keep missing, failed or differently bound results open. Resolve
the review findings before requesting release approval. Record any owner
exception against the affected requirement and the candidate it covers.
[Operator handout](HANDOUT.md) · [Update guide](HOW-TO-UPDATE.md) · [Release acceptance criteria](GOAL.md)

## Release checks and rehearsals

| Area | Release evidence to verify |
| --- | --- |
| File and package acceptance | Verify the approved list from DSBP-DEC-0365 against the final package, including the assembled successors. Retain the final file map with the V5 text scan results. Rebuild both viewers and the intake pack and retain the verified output and receipts for the same candidate. [Migration and approval checks](batches/B66-release-file-map/README.md) |
| Repository and ontology checks | Run the full repository check and hosted CI on the candidate. Run the downstream store rehearsal against isolated Neo4j and Fuseki targets using the candidate's package and index. Execute the Enterprise composite fixture with its disposable read-only login. Retain the evidence for both the hosted checks and the release's live tests. The hosted `stores` job exercises the predecessor Windows procedures. Supply the Java prerequisites for V8 and retain the no-skip V1–V9 output, including Core V9 with its release question list. Packaged preview replay provides separate evidence. Keep the exact successful package, rights, shape, competency and taxonomy reports. [Release acceptance criteria](GOAL.md) · [Ontology checks](validation/README.md) |
| Standards and design checks | Save the OOPS! report with zero critical findings, the FOOPS! result and the reasoner's unsatisfiable-class result. Verify the qSKOS findings against DSBP-DEC-0406 on the final candidate. The decision defers the two online checks. Complete the module SSSOM mappings and record reasons for departures from applicable practice. [qSKOS exception record](research/qskos-1.0-exceptions.json) · [Design acceptance criteria](GOAL.md) · [Survey register](foundations/survey-register.md) |
| Shared skills and release review | Resolve each skill-gap row and merge the accepted reusable updates after independent review and owner approval. Stage the approved source of the skills and verify their receipt. Apply DSBP-DEC-0051 when cutting the release. Complete independent review of the release pull request, close or answer every finding, and obtain the owner's approval. [Skill gaps](registers/skill-gaps.csv) · [Skill staging](batches/B71-skill-bundle/README.md) · [Decision register](registers/decision-register.md) |
| Target runbook | Rehearse the [store runbook](projection/ontology-stores-runbook.md) and finish any missing target tools. In a clean container with only the listed prerequisites, copy every command in order and record the result. If any step needs a fix, rerun from the beginning and save the log with the release. Capture the owner's target-platform checks where they differ from the clean container. [Runbook acceptance criteria](GOAL.md) |
| Local stores | Verify the required load, sync, questions, repeat-load and reset steps against the exact candidate. The current Fuseki procedure compares named graphs, tests a repeat without a write, runs one hierarchy question and resets its disposable dataset. The Neo4j procedure rehearses a load, copy verification, a hierarchy question and reset across two test databases. Complete any remaining scenarios before recording the release acceptance result. [Current rehearsals](projection/README.md) |
| Owner's stores and Databricks | Confirm the approved package and authorized target operations. Retain exit-status logs for the applicable load, sync, question and reset steps before final publication approval. Verify Databricks with tests and an offline dry run. The owner runs the first live Databricks load after publication. [Approval sequence](GOAL.md#approval-sequence) Test the target composite-database questions and enterprise copy with the intended plugin configuration. [Store acceptance criteria](GOAL.md) |
| Platform and browser coverage | Record each supported platform and browser used in a rehearsal. Rehearse the documented [Windows store setup](projection/ontology-stores-runbook.md#prepare-a-windows-workstation) on a clean workstation. Verify install, sign-in, file-mode and stopped-process cleanup behavior. Rebuild both viewers and exercise them with the indexed package. Migrate the intake browser check and test the form and workbook on the intended clients. [Viewer checks](batches/B69-offline-viewer/README.md) · [Current intake pack checks](intake/README.md) |

## Store and deployment gaps

- Before any approved write, verify the intended database, selected graph names and ownership of the data. The current procedures cover local test stores. The target update, interruption and recovery procedures still need implementation and rehearsal. Verify stale-node handling, ownership markers, partial reset, concurrent runs and validation of a resumed load. Prove the edges of each subgraph and replay the questions on the applicable composite view. [Local procedures](projection/README.md) · [Store acceptance criteria](GOAL.md)
- The [scoped discovery collector](projection/README.md#collect-deployment-metadata-and-lineage) reads table and column observations and lineage. Migrate the remaining target loader, discovery, notebook and cross-graph mapping functions. Test lineage, job and pipeline discovery, external measure-link proposals, and their approval route on representative deployment data. Verify each mapping against its declared authority. Keep credentials, settings and run outputs in the operator directory. [Migration inventory](batches/B66-release-file-map/README.md) · [Logical model](ontology/logical-model/README.md) · [Technical graph](ontology/technical-graph/README.md)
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
- The intake command checks authorization, verifies proposals against approval records and stages source patches for supported measure and Core process changes. It also prepares vocabulary proposals and stages domain settings, deployment reference items, and roles and responsibilities from process-map requests. The predecessor's remaining intake routes, including new-module authoring and applying linked requests in prerequisite order, still need migration. Name checks catch spelling conflicts. A reviewer checks for duplicate meanings. [Intake procedure](intake/README.md#save-a-checked-request-for-proposal-review) · [Migration evidence](batches/B66-release-file-map/README.md)
- The release owner approved publication after the candidate passes the required checks and review. The issued-package builder uses the approved preview and records the cut plan by hash. The automated rehearsal uses a synthetic approval and writes its test packages to a temporary directory. [Publication decision](registers/owner-answers/DSBP-DEC-0417-to-0418.md) · [Issued-package procedure](batches/B72-release-package-inputs/README.md#build-the-approved-issued-selection) · [Rehearsal test](batches/B72-release-package-inputs/test_assemble_issued.py)
- Review a requested benchmark measure independently of the published price it uses. Document its meaning, population and process placement. Keep an external analytics link as a proposal until its source identifier, filter, business meaning and authority are checked. [Market Data](ontology/market-data/README.md) · [KPI](ontology/kpi/README.md) · [Data Product](ontology/data-product/README.md)
- Confirm a role or system with the deployment owner before adding, moving or retiring it. Reconcile local form options with the selected ontology. Distinguish platforms from source systems and portfolios from data products. Confirm domain ownership and governance responsibilities. Check dependent modules and any intake requests in progress before replacing a bundle. [Intake pack](intake/README.md) · [Update guide](HOW-TO-UPDATE.md)

## Remaining ontology decisions

The release candidate applies the approved definition and scope for Define Internal Marketing Communications Strategy. APQC element 16852 remains a Review Link. Commercial & Marketing coverage still needs validation of the regional planning and Value Stream boundaries. [Applied decision and evidence](batches/B176-internal-marketing-strategy/README.md) · [Coverage register](registers/coverage.md)

The definition of BusinessDomain, the scheme of business domains, still cites a reviewer of the predecessor's documents. Batch B270 removed that kind of citation everywhere else, but V6 needs a public source for a changed definition, so this rewrite waits until one is found. [History move](batches/B270-history-out-of-graph/README.md)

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

The numbers refer to the points in the predecessor's business closeout package. The dispositions describe the predecessor decisions. Use the current reference and deployment records for any new decision.

| Point | Earlier disposition | What to check and who can answer |
| --- | --- | --- |
| 1 | Parked in the predecessor | For each concept scheme, identify who owns its meaning, who stewards the data and who maintains the systems. Have the scheme's accountable owner confirm any concept that follows a different assignment. [Organization](ontology/organization/README.md) |
| 2 | Provisional mandate | Ask the deployment governance owner to confirm the accountable group for market data and the scope of its mandate. [Organization](ontology/organization/README.md) · [Market Data](ontology/market-data/README.md) |
| 3 | Closed with four fields undefined | Keep the local field codes in the deployment. Reopen an individual definition when a consumer needs it and the system owner can verify its meaning. [Technical Graph](ontology/technical-graph/README.md) |
| 4 | Local terminal identifier reading retained | Ask the deployment owner to validate the identifier's scope and the site it identifies before reusing the mapping in another deployment. [Party](ontology/party/README.md) |
| 5 | Product list settled, family codes open | Have the deployment owner confirm the traded product families and their code edition with the code publisher. Record the source before mapping the codes to the reference product scheme. [Party](ontology/party/README.md) |
| 6 | Role equivalence open | Have the planning owner compare the duties and scope of the two forecasting assignments. If they confirm equivalence, review the impact on consumers and trace the old role identifier to its successor. [Organization](ontology/organization/README.md) · [Change classification](HOW-TO-UPDATE.md#classify-the-change-before-editing) |
| 7 | Local role name confirmed | Keep the confirmed expansion with that assignment. Use the role's responsibilities to assess whether it maps to a reference role. [Organization](ontology/organization/README.md) |
| 8 | Local safety assignment confirmed | Keep the confirmed process safety management expansion with that assignment. Ask the role owner to verify the scope before transferring the mapping to another deployment. [Organization](ontology/organization/README.md) |
| 9 | Business planning definition confirmed, three open | Ask the role owners to verify the boundaries of each working definition. Retain the earlier confirmation in its own deployment record. [Organization](ontology/organization/README.md) |
| 10 | Measure scopes open where evidence was missing | Ask the measure owner what the population includes and excludes. Use the predecessor measure map for earlier identifiers and verify benchmark terms separately from measure definitions. [KPI](ontology/kpi/README.md) · [Market Data](ontology/market-data/README.md) |
| 11 | Three vendor definitions documented, interfaces open | Ask the system owners to verify the remaining application description, which records each interface supplies and where they go. [Technical Graph](ontology/technical-graph/README.md) |
| 12 | Two internal capabilities open | Ask each system owner to document the capability and the process that uses it. Keep application identities and their evidence with the deployment. [System](ontology/system/README.md) |
| 13 | Two descriptions remained provisional | Ask the system owners to verify capabilities as well as inputs and outputs. Confirm whether the allocation application allocates product. [System](ontology/system/README.md) · [Technical Graph](ontology/technical-graph/README.md) |
| 14 | Exact products open | Ask application owners to identify the exact products in use, with their editions when known. Keep the deployment evidence with each product identification. [System](ontology/system/README.md) |
| 15 | Product origin tentative, function open | Ask the scheduling system owner to confirm its capabilities and whether it was built or bought. If purchased, verify the vendor and product. [System](ontology/system/README.md) |
| 16 | Local descriptions accepted for the predecessor | Have each owner confirm or correct its description against what the application does today. Record the evidence in the deployment. [System](ontology/system/README.md) |
| 17 | Billing customer key relationship open | Ask the billing and customer system owners whether their keys are identical, mapped or independent. Test the mapping before relying on it for a join. [Logical Model](ontology/logical-model/README.md) |
| 18 | Fuel volume data flow unconfirmed | Ask the application and data platform owners whether fuel volumes reach the recipient platform. Verify the route and evidence of delivery. [Technical Graph](ontology/technical-graph/README.md) |

The predecessor also named three conditions for reopening work.

| Earlier item | When to reopen it |
| --- | --- |
| Supply Chain ontology mapping | Reassess when logistics assets or movements enter scope or a consumer needs the external terms. Check the current survey and mappings first. [Standards survey](foundations/survey-register.md) |
| Resolvable identifiers | Resume when the release owner approves hosting and namespace registration. [URI policy](foundations/policies.md) |
| Held process rows | Reassess when the source is corrected. Record the new evidence and disposition before changing the reference hierarchy. [Core coverage](registers/coverage.md) · [Decision register](registers/decision-register.md) |

### Earlier module changelog questions

| Earlier area | What to check |
| --- | --- |
| Market Data changelog, price definitions and series legs | Check each series and component against publisher evidence. Record the terms, recipe and issue that apply to the selected series. [Market Data](ontology/market-data/README.md) |
| Data Product changelogs, local portfolio and benchmark lineage | Verify the deployed products, data windows, scaling, source joins, measures and lineage. Keep their implementation records with the deployment and apply the reference profile to shared concepts. [Data Product](ontology/data-product/README.md) |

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
