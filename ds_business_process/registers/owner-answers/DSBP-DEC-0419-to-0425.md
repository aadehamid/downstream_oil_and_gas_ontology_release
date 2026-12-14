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

The agent said that 1.0.1 would be a tag on `ds-business-process/1.0`, with no new branch. The owner then asked for validation on Windows:

> We should also validate that things run on Windows as well. Since Windows is the target system. Makes sesne?

The agent asked who merges the pull requests, whether it may publish 1.0.1, and whether the skills fix in personal-agent-skills is in scope. The owner set this goal:

> you have my approval for the three things above that you ask for
> Bring the supporting documents of ds-business-process/1.0 up to the shared KPI Store 1.2 folder's standard, following the approved GAP-REPORT.md and decisions 1 to 5. Docs only; no ontology changes. One pull request per document type. Each must pass CI on Linux and Windows and an independent review; then merge it. Fix the personal data in the skills through a pull request in personal-agent-skills. When all rows are done, run the full check by hand, then stop and show me the 1.0.1 ZIP comparison before tagging or publishing.

The goal sets the publication step: the agent stops and shows the ZIP comparison before it tags or publishes 1.0.1.

The owner then said they were going to bed and asked for an unattended run:

> I am heading to bed. That is why I am suggesting /night-run

The agent wrote a brief for the run. It lists the order of the pull requests, what done means, and when the agent stops. The owner approved it:

> yes
