# KPI-DEC-0007: A shared folder of KPI Store 1.2 for colleagues, made by a script, with no path from 1.1

| Field | Value |
|---|---|
| Status | Decided (the owner, 2026-12-09 and 2026-12-10) |
| Date | 2026-12-10 |
| Source | The owner's words, saved in `answers/2026-12-09-kpi-store-1.2-shared-folder.md` |

## Question

What should the owner share with colleagues who have never built an ontology, so that they can load the stores and
change the ontology without the build team's tools and records?

## Context

The agent wrote this section. It is not the owner's words.

- 1.2 holds 1,004 files. Most are the build team's tests, CI and records.
- Rehearsals on copies of 1.2 removed each part that looked optional, one at a time, and ran the check, the
  handout's example KPI change, a new module and the check again. Without `releases/previous/`, `build/`, `step4/`,
  `reference/`, the ontology's own tests or the Markdown source of each page, a step failed. Without the tests of the
  commands, scripts and skills, the CI, `kpi_store/questions/`, the viewer builders and the other decision records,
  every step passed. The set that passed holds 730 files, and its check took 7 minutes against 34 for the full 1.2.
- A review of that set found guides in it that link to, or tell the reader to run, files it left out. The set
  gained the eight files they point at: `scripts/epm_facts.py`, `scripts/check-pinned.sh`, four method pages of the
  `ontology` skill, and the best-practices guide's README and Markdown. The script writes the decision records' index
  with KPI-DEC-0001's row only, and the folder's check without the comments of the checks it leaves out. The other
  left-out files (the open-items list, the document-test guide, the build team's questions) are named in some
  guides, which the README's folder table explains.
- The owner tested 1.1 on one work machine only. No colleague holds a 1.1 folder.

## Decision

1. `scripts/make_share_bundle.py` makes the shared folder from a clean copy of the release. The folder and its zip
   are made outside the repository, in the folder above it. The same script makes the shared folder of a later
   release, so the list lives in one place.
2. The shared folder keeps the release's check step: its `scripts/check.sh` runs every check whose files it holds.
3. Colleagues change the ontology, so the folder holds everything the change commands need, `releases/previous/`
   included.
4. The folder starts from KPI Store 1.2.
5. It leaves out `kpi_store/questions/`, the viewer builders and every decision record but KPI-DEC-0001, which a
   package names as its approval record.
6. The README's folder table is true for the full release and the shared folder.
7. The handout drops its path from KPI Store 1.1. This narrows KPI-DEC-0006, item 4a. The CI job of item 4b stays,
   as a test of the commands on a 1.1 folder.
8. `CODE-WALKTHROUGH.md` explains each folder for a new team member, and ships in both copies.
9. The HTML intake form shows the required questions first, and the optional ones on request. The saved answers file
   does not change, and the Excel workbook stays as it is.

## Consequences

- Items 1 to 8 land in one change, with four small fixes found in a dry run of the 1.2 zip. Item 9 lands in a second one.
- Before the shared folder is handed over, it is rehearsed again, with the handout's examples and the store loads.
