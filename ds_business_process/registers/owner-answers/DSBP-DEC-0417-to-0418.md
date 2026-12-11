# Windows validation and conditional 1.0 publication

Date: 2026-12-10

## Windows validation

The owner wrote:

> the final load on windows will be done on a different machine when we are done here. you juts need to make sure you validate all windows run using github so that we know everything runs on windows.

Run the repository checks and the downstream store rehearsal on GitHub Windows runners. Use disposable Neo4j and Fuseki stores. Databricks coverage is limited to the offline conversion. Record the tested commit, workflow run IDs and results before publishing. The final load on the other Windows machine follows publication. [Store runbook](../../projection/ontology-stores-runbook.md)

## Publication

The owner wrote:

> if you fiish before I wake up you sgould publish. That is what I am saying you not have anything blocking you to complete the goal which is to make sure the o tology is gerenalized and validated, all documents are validated, the skills are generalized, and the genralized ontology is published

Publication depends on the recorded release checks and review. [Release acceptance criteria](../../GOAL.md)
