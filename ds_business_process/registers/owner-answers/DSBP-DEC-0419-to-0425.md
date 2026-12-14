# Owner answers for the 1.0.1 documents

Date: 2026-12-13

The agent compared the supporting documents of this release with the shared KPI Store 1.2 folder and wrote the [gap report](../../GAP-REPORT.md). The report closed with five questions, each with a recommendation:

1. Put the guides in the ZIP. Recommended: yes.
2. Issue the refreshed ZIP as a documents-only patch release, `downstream-ontology-1.0.1`, with a new tag, and leave the 1.0.0 ZIP as issued.
3. Move the predecessor trace sections into one page, `PREDECESSOR-TRACE.md`.
4. Leave the repository root alone and point `AGENTS.md` at `ds_business_process/README.md`.
5. Fix the personal data in the skills in their own repository, then stage them again.

The owner replied:

> I am aligned with your recommendations. It looks like with these chages we will need to do a thorough validation.

The agent then explained the fourth question and proposed one more line at the top of the root `README.md`, pointing readers at `ds_business_process/README.md`. The owner replied:

> I am aligned with your recommendation for item 4.

The owner asked:

> So when we say ZIP we will build the zip from 1.0.1 Does this also mean we will have a new branch with 1.0.1?

The agent answered:

> No, 1.0.1 doesn't need a new branch. It will be a tag on `ds-business-process/1.0`, the same way 1.0.0 is.

The owner then asked for validation on Windows:

> We should also validate that things run on Windows as well. Since Windows is the target system. Makes sesne?

The agent asked three questions:

> 1. **Who merges the pull requests.** My standard is that a reviewer merges, and I don't merge on my own. If you want me to merge each pull request once its checks and an independent review pass, say so in the goal. Otherwise the run stops at the first open pull request. Before any merge I'll also make sure the merge commit doesn't carry your personal email.
> 2. **Publishing 1.0.1.** Pushing the tag and creating the GitHub release are public and hard to undo. Say whether I may do both once everything passes, or should stop and show you first.
> 3. **The skills fix.** Removing your name and paths from the skills means a pull request in `personal-agent-skills`, a second repo. Say whether that's in scope.

The owner set this goal:

> you have my approval for the three things above that you ask for
> Bring the supporting documents of ds-business-process/1.0 up to the shared KPI Store 1.2 folder's standard, following the approved GAP-REPORT.md and decisions 1 to 5. Docs only; no ontology changes. One pull request per document type. Each must pass CI on Linux and Windows and an independent review; then merge it. Fix the personal data in the skills through a pull request in personal-agent-skills. When all rows are done, run the full check by hand, then stop and show me the 1.0.1 ZIP comparison before tagging or publishing.

The approval covers the three questions as the goal answers them. The agent merges each pull request after its checks and review. The skills fix is in scope. For publication, the goal says to stop and show the ZIP comparison before tagging or publishing 1.0.1.

## The unattended run

The owner then said they were going to bed and asked for an unattended run:

> I am heading to bed. That is why I am suggesting /night-run

The agent wrote a brief for the run. It lists the order of the pull requests, what done means, and when the agent stops. On decisions, the brief says:

> Decide unless the evidence leaves the choice unclear. Evidence order:
> 1. Recorded, approved decisions (`registers/decision-register.md`).
> 2. Project documents, AGENTS.md first.

The owner approved the brief:

> yes

DSBP-DEC-0426 is a decision of this kind. Frozen tests showed that three parts of the approved plan could not be done as written: moving the trace sections, editing the source changelogs and changing the glossary's first column. The agent also added the viewer page to the ZIP. The gap report lists the four changes. The approved plan did not foresee them, so the owner should confirm or reverse DSBP-DEC-0426.
