# Keep the evidence for deployment corrections

Keep each deployment review with the deployment owner. Store its records beside the approved deployment description in an access-controlled operator directory. Record the revision of that description and the package index it refers to. Use the exact comparison files when proposing a correction. [Deployment comparison](README.md#compare-intended-and-observed-deployment-metadata)

## Keep one set of inputs for each review

- Save the expected deployment and read-only observations. Keep the comparison JSON and the original exported CSV with those files. The comparison records the hashes of the expected and observed JSON.
- Record decisions in the CSV and retain the reviewed JSON. The reviewer can accept a finding, reject it or identify an environment setting. Keep undecided rows visible. The verification command rebuilds the saved review from its source files. [Record a review](README.md#record-a-review-of-the-deployment-findings)
- Save the reconstructed plan, the owner's approval of that exact plan and the staged deployment description. Record the revision and before-and-after values of any change applied to the deployment. Keep timestamps, connection details and authored query text with the local evidence. [Plan deployment corrections](README.md#plan-deployment-corrections)
- Carry forward a rejected finding by checking the earlier comparison, CSV and review. This requires the same expected deployment and the same finding. Keep the earlier files with the new review. A changed observation or scope can call for a fresh decision. [Carry forward decisions](README.md#record-a-review-of-the-deployment-findings)

The staging command applies supported changes to a copy of the expected deployment. The staged JSON keeps the hash of the approved plan, the original expected file and the revised expected object. It gives the original row IDs for the changes it staged and the accepted findings that still need follow-up. Preserve the unmodified review to establish why a row was carried, staged or referred.

## Decide whether the correction changes a release

A changed local column spelling, asset or lineage description goes to the deployment owner. Check any affected queries and loaders against the staged description. A changed name or removed link can break an existing consumer. Confirm the compatibility and scope of an accepted change before applying it. [Keep deployment changes with the deployment](../HOW-TO-UPDATE.md#keep-deployment-changes-with-the-deployment)

If the discovery supports a change to a reference definition, relationship or module contract, file and review that change through the ontology procedure. Use the current issued package index to plan a correction and find the affected dependency pins. A correction to a plain version advances to the next patch with the suffix `-correction.1`. A correction on the same patch increases the correction number. The next ordinary patch advances beyond that correction sequence. [Change procedure](../HOW-TO-UPDATE.md#classify-the-change-before-editing) · [Correction version planner](../batches/B72-release-package-inputs/README.md#plan-a-correction-to-an-issued-bundle)

Record the approved change, old and proposed package versions, exact artifact hashes and affected dependents. Validate the staged packages, replay the saved answers and rebuild the intake pack and viewers from the reviewed index. Include the approved reference decision in the changelog and package record. Keep prior package bytes so the operator can identify the previous selection. Release approval and rollout use the 1.0 release gates. [Replacement checks](../HOW-TO-UPDATE.md#check-a-replacement-bundle) · [Release acceptance](../GOAL.md)

## Trace the predecessor records

The 1.2 discovery-runs guide tied a report, decision CSV, settings hash and release archive to a cut record. It listed the prior and resulting versions, the disposition and reason for every row, and the files that changed. Its standing-decision file carried forward rejected findings. Those original records remain in the sealed predecessor at `ddf6b68`. The 1.0 comparison, review, staged description and package index supply the evidence for their respective parts of the workflow. [Migration baseline](../GOAL.md)
