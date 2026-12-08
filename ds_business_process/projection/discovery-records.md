# Keep the evidence for deployment corrections

Keep each deployment review with the deployment owner. Store its records beside the approved deployment description in an access-controlled operator directory. Record the revision of that description and the package index it refers to. Use the exact comparison files when proposing a correction. [Deployment comparison](README.md#compare-intended-and-observed-deployment-metadata)

## Keep one set of inputs for each review

- Save the expected deployment and read-only observations. Keep the comparison JSON and the original exported CSV with those files. The comparison records the hashes of the expected and observed JSON.
- Record decisions in the CSV and retain the reviewed JSON. Use the deployment's approved reviewer name or role. Keep contact details and free text unrelated to the review out of the author field. The reviewer can accept a finding, reject it or identify an environment setting. Keep undecided rows visible. The verification command rebuilds the saved review from its source files. [Record a review](README.md#record-a-review-of-the-deployment-findings)
- Save the reconstructed plan, the owner's approval of that exact plan and the staged deployment description. Record the revision and before-and-after values of any change applied to the deployment. Keep timestamps, connection details and authored query text with the local evidence. [Plan deployment corrections](README.md#plan-deployment-corrections)
- Carry forward a rejected finding by checking the earlier comparison, CSV and review. This requires the same expected deployment and the same finding. Keep the earlier files with the new review. A changed observation or scope can call for a fresh decision. [Carry forward decisions](README.md#record-a-review-of-the-deployment-findings)

The staging command applies supported changes to a copy of the expected deployment. The staged JSON keeps the hash of the approved plan, the original expected file and the revised expected object. It gives the original row IDs for the changes it staged and the accepted findings that still need follow-up. Preserve the unmodified review to establish why a row was carried, staged or referred.

## Decide whether the correction changes a release

A changed local column spelling, asset or lineage description goes to the deployment owner. Check any affected queries and loaders against the staged description. A changed name or removed link can break an existing consumer. Confirm the compatibility and scope of an accepted change before applying it. [Keep deployment changes with the deployment](../HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment)

If the discovery supports a change to a reference definition, relationship or module contract, file and review that change through the ontology procedure. Use the current issued package index to plan a correction and find the affected dependency pins. A correction to a plain version advances to the next patch with the suffix `-correction.1`. A correction on the same patch increases the correction number. The next ordinary patch advances beyond that correction sequence. [Change procedure](../HOW-TO-UPDATE.md#classify-the-change-before-editing) · [Correction version planner](../batches/B72-release-package-inputs/README.md#plan-a-correction-to-an-issued-bundle)

Record the approved change, old and proposed package versions, exact artifact hashes and affected dependents. Validate the staged packages, replay the saved answers and rebuild the intake pack and viewers from the reviewed index. Include the approved reference decision in the changelog and package record. Keep prior package bytes so the operator can identify the previous selection. Release approval and rollout use the 1.0 release gates. [Replacement checks](../HOW-TO-UPDATE.md#check-a-replacement-bundle) · [Release acceptance](../GOAL.md)

## Trace the predecessor records

The 1.2 cut enforced a role-or-initials format in its reviewer field. The current review verifies attribution and binds the decision to the finding. It accepts a nonempty reviewer value. Before distributing a review outside the deployment, confirm the identifying information may be shared.

The 1.2 discovery-runs guide tied a report, decision CSV, settings hash and release archive to a cut record. It listed the prior and resulting versions, the disposition and reason for every row, and the files that changed. Its standing-decision file carried forward rejected findings. Those original records remain in the sealed predecessor at `ddf6b68`. The 1.0 comparison, review, staged description and package index supply the evidence for their respective parts of the workflow. [Migration baseline](../GOAL.md)

## Trace the predecessor comparison

The [comparison file ledger](../migration/databricks-comparison-files.csv) traces the 1.2 program and its tests at `ddf6b68`. These checks use saved deployment descriptions and read-only observations.

| Predecessor behavior | Current procedure and evidence |
| --- | --- |
| Translate environment names and compare objects and columns | Declare the expected deployed names and managed schemas for each environment. The comparison refuses duplicate identities and reports table and column spelling, type, scope and inventory gaps. Keep environment choices with the deployment. [Comparison tests](../batches/B72-release-package-inputs/test_compare_deployment.py) |
| Find probable table and column renames | Review the table candidates from incoming lineage and names that differ only in punctuation and case. The report keeps competing candidates. Column candidates use matching historical source sets. If history is unavailable, inspect the schema and dependent SQL before proposing a correction. Review spelling and suffix similarity with the maintainer. [Comparison tests](../batches/B72-release-package-inputs/test_compare_deployment.py) |
| Distinguish unchecked lineage from a missing or unexpected source | Review the scope and evidence status. The report shows unobserved and unmodeled edges and unreadable metric-view definitions. If lineage supports an expected edge while the saved definition names other sources, review the recorded difference. Record a replacement only after confirming both asset identities and the replacement with the maintainer. [Comparison tests](../batches/B72-release-package-inputs/test_compare_deployment.py) · [Binding tests](../batches/B72-release-package-inputs/test_technical_deployment_mapping.py) |
| Use a Genie filter title to suggest measure links and possible second sources | Retain the title and SQL, resolve the configured view and check the metric formula against the reference definition. Compare the candidate with the recorded bindings, check other configured views with no reviewed match, and keep ambiguous suggestions open. The former title score and inferred table are review cues in the frozen baseline. The current collector retains the underlying evidence and the reviewed binding records a confirmed implementation. [Genie review steps](README.md#review-a-genie-measure-suggestion) · [Genie tests](../batches/B72-release-package-inputs/test_discover_genie.py) |
| Report the age of the latest observed incoming event and allow the check to be omitted | Set the age limit and comparison time when the deployment needs the check. Compare UTC epoch microseconds. Keep missing evidence and inconsistent timestamps visible. [Freshness procedure](README.md#compare-intended-and-observed-deployment-metadata) · [Comparison tests](../batches/B72-release-package-inputs/test_compare_deployment.py) |
| Carry rejected findings forward and propose corrections | Keep per-row status and evidence in the comparison. The reviewer records each decision. Carry a rejection into the review only when the earlier record verifies and the expected deployment and finding match. Keep unsupported corrections for follow-up. The planner stages supported changes against the approved plan. [Review tests](../batches/B72-release-package-inputs/test_review_deployment_comparison.py) · [Correction tests](../batches/B72-release-package-inputs/test_plan_deployment_corrections.py) |

## Rehearse discovery in a practice workspace

Generate a file-only plan for two approved practice catalogs. Set `source_catalog` and `output_catalog` to their names. Set `run_token` to a fresh identifier of 12 to 24 lowercase letters or digits. Save the output in the private operator directory.

```sh usage=ds_business_process/batches/B72-release-package-inputs/plan_workspace_rehearsal.py
python -B ds_business_process/batches/B72-release-package-inputs/plan_workspace_rehearsal.py \
    --source-catalog "$source_catalog" --output-catalog "$output_catalog" --run-token "$run_token"
```

The plan prints the exact new schemas, expected deployment and three groups of SQL statements. It opens no workspace connection. Before any approved rehearsal, verify the workspace identity, SQL warehouse and two practice catalogs. Verify that neither generated schema exists. Use an identity authorized for these schemas and save the plan with the operation approval.

1. Run the `setup` statements in order on the approved warehouse. Stop on any failed statement and save its result.
2. Collect a [scoped discovery report](README.md#collect-deployment-metadata-and-lineage) for those two schemas with metric definitions. Save the `expected` object from the plan as a separate JSON file and compare it with that report.
3. Run the `rename` statement to replace the synthetic summary using the new column name. Collect discovery again after the catalog reports both historical column names and their source-column edges. Compare the new observations against the original expected JSON and review the rename candidate. Save both observations and comparison results.
4. Before cleanup, inspect both schemas and confirm the objects belong to this rehearsal. Run the approved `cleanup` statements in order. If setup stopped early, verify the completed objects and review the cleanup scope first. The schema drops use `RESTRICT`. Save a fresh inventory confirming which planned objects and schemas are gone.

The planner replaces the former fixed catalog names and client-shaped practice inventory with neutral synthetic tables and one metric view. File-only tests check statement scope, restrictive cleanup and the expected comparison result when historical lineage is present or absent. The first approved workspace replay still needs to establish what Databricks records and when. [Workspace helper ledger](../migration/workspace-rehearsal-files.csv) · [Create views and metric views](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-view) · [Create or replace tables](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-table-using) · [Drop schema](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-drop-schema)

## Trace the predecessor cut and its fixtures

The [cut file ledger](../migration/databricks-deployment-cut-files.csv)
traces the 1.2 cut program, tests and fixtures at `ddf6b68`. The older
program combined deployment review, changes to the Data Product source,
package rebuild, and a local commit and tag. Use the following procedures
for the same kinds of work.

| 1.2 cut behavior | Current procedure and evidence |
| --- | --- |
| Read the comparison and decision spreadsheet, preserve rejections and stop on unresolved required rows | Export the review from the exact comparison. Keep every row with its evidence. Record the reviewer and decision, verify the saved review, and carry a matching rejection from verified earlier files. The correction stage refuses unresolved required rows. [Review tests](../batches/B72-release-package-inputs/test_review_deployment_comparison.py) · [Plan and stage tests](../batches/B72-release-package-inputs/test_plan_deployment_corrections.py) |
| Apply accepted column or table changes | Stage the correction against the exact comparison and approved plan. A column rename needs acceptance of the missing name and its single candidate, and keeps the original declared metadata. A table rename updates its declared direct links. The stage writes the replacement description as a separate result. It does not change the Spark table or the published ontology. [Correction procedure](README.md#plan-deployment-corrections) |
| Remove old objects, record replacements, change a measure link or follow up a missing decision | Examine the original finding and recorded decision. Keep corrections the plan cannot apply in the follow-up list. Review replacement and measure bindings with the exact deployment inputs. Route reference changes through the owning module and release review. [Reviewed deployment bindings](../ontology/technical-graph/README.md#add-reviewed-deployment-bindings) · [Change procedure](../HOW-TO-UPDATE.md#classify-the-change-before-editing) |
| Choose a version, rebuild the packages and intake pack, and record the cut | Keep the source change and exact approval together. Use the reviewed version plan and dependency pins, assemble the candidate in its own directory, and rebuild the intake pack and viewers from the verified index. Retain the comparison, decision, build results and prior package. Use the project's approval and publication process for release commits and tags. [Release version and dependency checks](../batches/B72-release-package-inputs/README.md#rehearse-a-version-change) |
| Refuse stale inputs or partial success and recover from Git or packaging failure | Start a new candidate output with the same verified inputs after diagnosing the failure. Keep the original expected deployment and prior package selection. Verify the current target when a write may have occurred. The approved comparison and plan must replay against their exact inputs. The old cut's in-place restoration and tag retry remain part of the historical workflow. [Replacement evidence](../HOW-TO-UPDATE.md#check-a-replacement-bundle) · [Recovery](ontology-stores-runbook.md#trace-the-12-store-runner) |

The original report fixture contains 28 findings. Its four accepted decisions
cover two column spelling changes, one column rename and one proposed
second measure source. The current tests generate review inputs for table
and column spelling differences, unique and ambiguous renames, unmodeled
objects and edges, and refused changes. Keep the old report and spreadsheet
at their pinned paths for historical replay. The proposal to supersede
these fixtures needs approval in the exact release exclusion list.
