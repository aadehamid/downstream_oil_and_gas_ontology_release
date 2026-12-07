# Ontology store runbook

Use this runbook to rehearse a release against disposable stores. Record the
evidence under the same source commit and package index throughout the run.
The release owner approves the release before work begins on the target
stores. [Release acceptance criteria](../GOAL.md)

## Prepare the checkout and operator workspace

1. Start with a clean checkout of the source commit named in the package
   index. Install Git, Python 3.11 or later and uv. Use a separate directory
   for the assembled bundle and another for operator files and run outputs.
2. Assemble and verify the package. Choose the index for that assembly and
   keep it with the bundle. Use the preview option only with a marked preview
   and the candidate option where the projection command requires it for
   prerelease packages. [Assembly and validation](../batches/B72-release-package-inputs/README.md)
3. Stage and verify the skills receipt for the exact package. Use the
   checked-in projection profile from the same source commit.
   [Skill staging](../batches/B71-skill-bundle/README.md)
4. Obtain the pinned ROBOT jar, Java 21 or later, the pinned Fuseki jar and
   the Neo4j and plugin versions named in the projection guide. Install the
   Python dependencies listed with each command.
   [Projection prerequisites](README.md#build-the-projection-from-the-verified-package-selection)
   · [Fuseki prerequisites](README.md#rehearse-the-release-in-fuseki)
   · [Neo4j prerequisites](README.md#rehearse-the-projection-in-disposable-neo4j-databases)
5. Record the source commit, index hash, runtime versions, command arguments
   and exit status for each step. Keep login settings outside the checkout,
   bundle and evidence files.

## Rehearse in order

| Step | Procedure | Evidence to keep |
| --- | --- | --- |
| 1. Build the projection | Run the file-only projection on the verified package. Keep the output in the directory where it ran. [Indexed build](README.md#build-the-projection-from-the-verified-package-selection) | A passing run and its indexed projection receipt. Keep the manifest and output files with the receipt. |
| 2. Test the Neo4j load and copy | Start two distinct, empty disposable databases. Run the rehearsal with the pinned plugins and the saved walks. [Neo4j rehearsal](README.md#rehearse-the-projection-in-disposable-neo4j-databases) | The validated load report, source and copy verification, saved-walk reports, competency question results and empty post-reset database counts. |
| 3. Test the Fuseki load and reset | Start a fresh in-memory dataset using the rehearsal command. [Fuseki rehearsal](README.md#rehearse-the-release-in-fuseki) | First-load and repeat-load results, the dataset check, the saved Core question result, reset to zero and server shutdown. |
| 4. Test Databricks row encoding | Run the local rehearsal for the same package. [Databricks offline rehearsal](README.md#rehearse-databricks-row-encoding-offline) | Matching RDF hashes for the package and reconstructed Delta rows. |
| 5. Compare available observations | Use the original index, offline projection and Neo4j load report. Pass the saved store checks from the same selection. [Content sync](README.md#compare-the-store-check-reports) | The original observations and the sync summary. An omitted observation leaves that store pending and makes the comparison exit 1. |

After a failed step, keep its log and check the reported package, store and
action. Use a new workspace for a restarted file-only run. Check each
disposable store's state after an interrupted write. The Fuseki replacement
and reset commands require the dataset to match the verified prior
selection. [Fuseki replacement](README.md#replace-a-release-in-the-dedicated-fuseki-dataset)

## After approval

Use the approved selection and the owner's recorded target identities.
Run the read-only checks and resolve any discrepancy before an approved
write. The owner runs the first Databricks load from the indexed notebook.
[Neo4j content check](README.md#check-the-neo4j-projection-without-writing)
· [First Databricks load](README.md#first-databricks-load)

Keep the new and previous verified selections with the load and check
reports. After a load, replacement or reset, make fresh read-only
observations before using the sync summary as evidence.

The target runbook still needs verified Windows setup, sign-in and setup
checks, the approved Enterprise load and replacement procedure, and
recovery after an interrupted target update. The clean-environment replay
and owner-environment evidence are release requirements.
[Open store procedures](../KNOWN-OPEN-ITEMS.md#store-and-deployment-gaps)
