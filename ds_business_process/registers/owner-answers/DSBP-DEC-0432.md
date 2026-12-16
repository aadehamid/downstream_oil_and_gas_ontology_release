# Owner approval of 2026-12-15: publish 1.0.1 once validated

Date: 2026-12-15

The owner sent this message in the project thread before leaving the agent to work overnight. It is quoted as sent:

> please continue to publishing once everything is validated. you can share the comparison in an HTML to review when I wake up. I am going to bed.

The message amends DSBP-DEC-0421 and DSBP-DEC-0425. Those decisions held the tag `downstream-ontology-1.0.1` until the owner had seen the 1.0.1 ZIP comparison. Now the agent publishes once 1.0.1 is validated and shares the comparison as an HTML page for the owner to review afterwards. Validation is what DSBP-DEC-0425 already requires: each pull request passes CI on Linux and Windows and an independent review before it merges, and the full check runs by hand before the tag.

The agent reads the message as also covering step 1 of the approval sequence in [the goal](../../GOAL.md#approval-sequence) for 1.0.1: the owner reviews the comparison after publication, not the exact preview before the cut. This reading is the agent's, made under the owner's delegation, and the owner can reverse it.

## The agent's plan

The agent gave the owner this plan in reply to the message. The plan is the agent's, not the owner's words. The decision's gate is the validation DSBP-DEC-0425 requires; the plan adds steps the agent runs on its own account while it does that work:

1. Each open 1.0.1 pull request passes CI on Linux and Windows and an independent review, then merges.
2. The 1.0.1 preview packages are rebuilt from the merged branch, and every competency question passes on them.
3. The issued 1.0.1 packages are cut with a cut plan that quotes the owner's message above, and the issued-package build confirms that their graphs match the preview. The competency questions then run on the issued index, and their results are saved with the release evidence, as the [package inputs guide](../../batches/B72-release-package-inputs/README.md) directs.
4. The store rehearsal that DSBP-DEC-0417 requires runs once on a GitHub Windows runner, as it did for 1.0.0: it loads the 1.0.1 packages into disposable Neo4j and Fuseki stores, checks the query results, resets the stores to empty, limits Databricks to the offline conversion, and records the tested commit, the workflow run IDs and the results.
5. The full repository check, `scripts/check.sh`, passes when run by hand.
6. A scan of the 1.0.1 ZIP finds no personal data, no predecessor names and no pointer to a file that does not ship.

Under its plan, the agent tags `downstream-ontology-1.0.1` and publishes the GitHub release with the ZIP and its checksums when all six steps hold. If a step fails and the evidence cannot settle the fix, the agent stops without publishing and puts the question in the comparison page.
