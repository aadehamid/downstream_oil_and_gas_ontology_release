# Gap report: supporting documents of the downstream ontology 1.0

**Status:** Approved by the release owner (DSBP-DEC-0419). Later changes are listed under [Changes after approval](#changes-after-approval) · **Prepared:** 2026-12-13 · **Compares:** the shared KPI Store 1.2 folder (the model) with release `downstream-ontology-1.0.0` (tag commit `8faef34e`, branch `ds-business-process/1.0`)

This report compares the supporting documents of two releases. The model is the shared folder of an earlier, company-specific release. The target is this generalized release. The report copies the model's kinds of document and its standard. It copies none of the model's company content.

The approved report compares documents only. A code block is tested when a change adds or edits it. Code blocks that stay as released are not run again. The owner later added the ontology fixes and rebuilt packages to release 1.0.1 (DSBP-DEC-0431, item 1), as [Changes after approval](#changes-after-approval) records.

## What the target is

The target has two copies, and readers get the first one:

1. **The issued ZIP**, `downstream-ontology-1.0.zip`, attached to the GitHub release. It holds 318 files in eight folders `releases/` (13 module packages), `viewer/`, `horoi_viewer/`, `intake/`, `process-authority/`, `projection/`, `migration/`, `skills/`, and three files at the top (`package-index.json`, `release-approval.json` and `APQC-NOTICE.txt`).
2. **The source branch** `ds-business-process/1.0`. The release's documents live in `ds_business_process/`.

The 13 modules are core, data-product, integration, kpi, lane, logical-model, market-data, organization, party, system, technical-graph, transport-mode and value-stream. Core holds 622 processes. The kpi module holds 176 measures. These counts come from the packages.

## The largest gap: the ZIP has no guides

The model's shared folder ships its guides beside its packages: the entry page, the handout, the update guide, the folder walkthrough, the module guide and a page for most modules. The issued ZIP ships none of them. Its only reading documents are the intake guides, 13 package changelogs, the skill files and the two viewers. The intake guide's commands also call scripts that are not in the ZIP.

No committed script makes the ZIP. The tree is assembled by the B72 package scripts, the B69 viewer build, the B71 skill staging and the intake pack builder. The archive step is recorded only in `validation-receipt.json` and decision DSBP-DEC-0418.

## Gaps, one row per kind of document

"Source" paths are relative to `ds_business_process/`. "Add" means a new file. "Update" means a change to an existing file.

| Kind of document (the model's file) | Target's file | Gaps | Proposed action |
| --- | --- | --- | --- |
| Entry page (`README.md`) | `README.md` (source); none in the ZIP | Line 5 says release 1.0 "is in development"; release 1.0.0 was issued. Its 13 package manifests carry the issue date 2026-12-10, and the GitHub release `downstream-ontology-1.0.0` was published on 2026-12-12. Line 38 says "four retained tools"; the skill-bundle receipt names three. The bundle table leaves out `process-authority/` and `release-approval.json`, and names `package-index.json` only inside the preview index's row. It has no tested "Run the checks" block. The section "Trace to the predecessor release overview" uses the model's headings ("What KPI Store does"). | Update. Put a copy in the ZIP (see decision 1). |
| Folder walkthrough (`CODE-WALKTHROUGH.md`) | missing | No page says what each folder holds, what it does, which command uses it and whether a reader edits it. | Add `CODE-WALKTHROUGH.md`, one section per folder with the model's four labels, and build its HTML page. |
| Handout: first run on a new machine (`HANDOUT.md`) | `HANDOUT.md` | 70 lines, mostly routing paragraphs. It has one four-item list, no commands and no "You are done when" lines. The model has a "Start here" table, a conventions list and numbered sections for each kind of run. Its two links to `#carry-local-settings-forward-from-1-2`, and four links in `HOW-TO-UPDATE.md` to headings that contain "1.2", work on the HTML page but break on GitHub, which spells those anchors without the hyphen. The section "Trace to the predecessor handout" points readers at the model's release. | Update. Rewrite as numbered steps that quote the tested commands from the runbook and the update guide (each block tested where it lives). |
| Update guide (`HOW-TO-UPDATE.md`) | `HOW-TO-UPDATE.md` | 145 lines and 4 code blocks. It routes each kind of change to a batch or a skill, but gives no worked steps. The model covers each kind of change with numbered steps: patch, minor or major; deprecate a term; change a definition; add a concept or property; add a controlled list; add a process; register a module in every place; keep the stores in step. Three sections trace the model's release ("Carry local settings forward from 1.2", "Trace the predecessor upgrade program", "Trace to the predecessor update guide"). | Update. Add a words table and the patch, minor or major test. Add numbered steps for each kind of change, using this release's own commands. Test every new block. |
| Store runbook (`projection/ontology-stores-runbook.md`) | `projection/ontology-stores-runbook.md` | It has the setup, rehearsal order and commands. It has no "What the run writes", "When a step fails" or "How to undo" sections. Five sections trace the model's runner, setup checker and settings. | Update. Add the three missing sections for this release's rehearsal. Keep the predecessor trace sections (see Changes after approval). |
| Ontology folder entry (the model's `README.md` in its ontology folder) | `ONTOLOGY-GUIDE.md` covers this | ONTOLOGY-GUIDE routes the reader by task, as the model's page does. It has a section "Find the successor to a predecessor guide". | Update lightly: add a "Your question / Read" table. No new file, so this fact keeps one home. |
| Module guide (`ontology/MODULES.md`) | `ontology/MODULES.md` | It has the same purpose and 13 tested Turtle examples, one per module. It groups the modules into sections of one to three ("Lane, Transport Mode and System"), where the model gives one section per module. | Not needed. It meets the model's standard. Its grouping suits this release. |
| Module pages (`ontology/<module>/README.md`) | 10 of 13 | No page for `core`, `integration` or `transport-mode`. The 10 existing pages use different shapes. Some have a "Files and checks" section and some have no file table. | Add the three missing pages. Give all 13 one shape: a title naming the module's purpose, an opening paragraph, a `File / What` table and the release line. The page builder finds each module by its `manifest.json`. Core has none, so add Core to the builder's list. |
| Competency questions (`competency-questions.md`) | `foundations/competency-questions.md` | It says "The Step 11 regression will run each locked question". The regression is built: `regression/` holds the queries and expected answers. | Update the status lines. |
| Open items (`OPEN-ITEMS.md`) | `KNOWN-OPEN-ITEMS.md` | Still reads as a checklist before the release. It does not use the model's `Item / What is needed / Record` tables. Two sections trace the model's guides. | Update. Rewrite as items that stay open after 1.0, each with the record that holds it. |
| Changelog (`release/CHANGELOG.md`, the model's record of each core release) | 13 package changelogs in the ZIP; 4 source changelogs | The source changelogs for kpi, organization, system and value-stream still call 1.0.0 a release candidate that is not released. No page lists what the whole 1.0.0 release contains. | Add `CHANGELOG.md` for the release. Leave the source changelogs as they are: frozen tests compare three of them byte for byte with their builders' output. The release changelog and the module pages say what was issued. Do not edit package manifests. |
| Business glossary (`business-glossary.md`) | `BUSINESS-GLOSSARY.md` | Two columns (`Term`, `Meaning and use in 1.0`). The model also has `Avoid`, `Source` and `Status` columns. Some rows define terms by the model's release ("In 1.2, a module for facts about a named organization"). | Update. Add the `Avoid` and `Status` columns. A frozen test fixes the terms in the first column and their order, so those stay. |
| Decision records (`kpi-store-decisions/`) | `registers/decision-register.md` (one file with over 400 decisions) and `registers/owner-answers/` | It is a different shape, one register instead of one file per record. It keeps the owner's words and is complete. There is no index page for the `registers/` folder. | Not needed for the records: reshaping them would change the record of past decisions. Add a `README.md` index to `registers/` that says what each register holds. |
| Source register and evidence notes (`reference/`) | `registers/sources.md` (built by `build_source_register.py`) and 20 notes in `research/` | The source register meets the model's standard. The evidence notes do not share one stamp line, and `research/` has no index. | Add a `README.md` index to `research/`, listing each note with its status and the module it supports. Leave the notes' text as it is. |
| Change forms and guides (`kpi-intake/`) | `intake/` (source and ZIP) | The ZIP's `intake/README.md` says its paths are "relative to the 1.0 source checkout". Its 7 command blocks hold 8 commands that call `ds_business_process/...` scripts that a ZIP reader does not have. | Update. Say at the top that the commands need the source checkout, and how to get it at the tag. The forms stay as they are. |
| Build order and why (`best-practices/`) | `best-practices/README.md` and `controlled-vocabulary.md` | Same structure. It does not use the model's product name. | Not needed. |
| Viewer page (`viewer/README.md`) | none in the ZIP | The ZIP's viewers have no page saying what each shows or how to rebuild it. | Add `viewer/README.md` to the ZIP's source, from the B69 batch's own guide. |
| Check script (`scripts/check.sh`) | `scripts/check.sh` and `scripts/check-dsbp.sh` | Both exist. The target's check is stricter than the shared folder's: it runs every tagged code block, checks links and checks that HTML pages match their Markdown. | Not needed. The code-block and link checks find every Markdown file on their own. The check must pass before each push. |
| HTML page builder (`scripts/build_docs_html.py`) | `scripts/build_docs_html.py` | Exists. `--check` passes. | Not needed. New pages are added to its page list. |
| Release stamp (`release.json`) | `package-index.json` and `release-approval.json` in the ZIP | The repo-root `release.json` describes the model's release, not this one. | Not needed in `ds_business_process/`. See decision 4 for the repo root. |

## Model documents that do not apply

| Model document | Why it does not apply |
| --- | --- |
| The runbook's Databricks steps (volume, notebook, SQL warehouse, Genie, service principal) | This release names no data platform. Its runbook rehearses against disposable stores. |
| The `kpi_store` command guides (runner, sync check, reset, upgrade) | This release has no `kpi_store` package. Its commands are the batch scripts and the skills. |
| The KPI intake pack's own forms and catalogue | This release has its own intake pack in `intake/`. Only the guides' shape carries over. |
| The company reference module page and its source register (`ref-mpc`, `reference/mpc/`) | A generalized release records no company facts. Deployments keep those facts. |
| Company fact sheets and the company's internal KPI definition | These are company records. |
| `business-closeout.md` | Its points are one company's questions for its business teams. |
| `discovery-runs/` and the step 4 label report | These record how the model was built. |
| The hand-made explainer pages `epm-ontology-guide.html` and `epm-walkthrough.html` | They explain the model's company graph. This release's two viewers do this job. |
| `check-pinned.sh` and `pinned-tests.txt` as a separate document | The repo already has them. They are not reader documents. |

## Personal data and names found

- The ZIP's `skills/ontology-to-lpg/SOURCES.md` names the owner (line 9) and an account name in a GitHub URL and a `gh api` path (lines 9 and 14). Several skill files contain paths under the home folder, such as the agent's settings folder. The skills are copied from another repository at a pinned commit, so the fix belongs there.
- The ZIP's `release-approval.json` quotes the owner's message word for word.
- `ds_business_process/` has no personal data. Its only matches are test-fixture email addresses.
- The model's product name "KPI Store" appears in 20 ZIP files. Most are in the module packages (69 times in `core.ttl`), which this work does not change. The others are in the two viewers, built from the packages, and in the `ontology-change` skill, which decision 5 covers. The model's company names do not appear in the guides. One made-up company name appears in a writing-skill test prompt.

## A limit on the rewrite

The batch records listed in `batches/frozen.sha256` cannot change, and they link to sections of the current guides. Frozen files link to 4 sections of `HANDOUT.md`, 7 of `HOW-TO-UPDATE.md`, 2 of `KNOWN-OPEN-ITEMS.md` and 22 of `intake/README.md`. One of them is `KNOWN-OPEN-ITEMS.md#trace-to-the-predecessor-operator-guide`. Every heading that another file links to keeps its exact text. The checks catch only some missing headings. The HTML check catches a missing anchor between built pages, and some B66 tests check the trace headings. The link check reads the path before a `#` and skips the anchor, so most links from batch records, and links into pages the builder does not build, such as `intake/README.md`, go unchecked. Each pull request in this work therefore lists the linked headings it touches and confirms each one still exists.

## Decisions needed before the work starts

1. **Put the guides in the ZIP?** Recommended: yes. Add `README.md`, `CODE-WALKTHROUGH.md`, `HANDOUT.md`, `HOW-TO-UPDATE.md`, `CHANGELOG.md`, `ONTOLOGY-GUIDE.md`, the module guide, the module pages and their HTML pages. This changes the checksums and the validation receipt. The package index lists the packages and a fixed set of bundle files (`batches/B72-release-package-inputs/build_index.py`), so the guides do not enter it. It also records the source commit, and the rehearsal checks compare the bundle's skill receipt with the receipt at that commit. Restaged skills (decision 5) therefore need an index built for the 1.0.1 commit. Its package entries and hashes stay the same. The packages stay as they are.
2. **How to issue the refreshed ZIP?** Recommended: a documents-only patch release, `downstream-ontology-1.0.1`, with a new tag. This leaves the 1.0.0 ZIP and its checksum as issued. The other option replaces the ZIP on the 1.0.0 release, which changes a published checksum.
3. **Remove the predecessor trace sections?** Many documents have sections that map the model's release to this one, among them `README.md`, `HANDOUT.md`, `HOW-TO-UPDATE.md`, `KNOWN-OPEN-ITEMS.md`, `ONTOLOGY-GUIDE.md`, the store runbook, `projection/README.md`, `projection/discovery-records.md`, `intake/README.md`, `regression/README.md` and two module pages. Recommended: move their content into one page, `PREDECESSOR-TRACE.md`, so the guides describe 1.0 alone. A heading that another file links to stays in place, with one sentence pointing to the new page.
4. **The repo root.** The root `README.md`, `HANDOUT.md`, `HOW-TO-UPDATE.md` and `release.json` on this branch describe the model's release, and `AGENTS.md` sends people there first. Recommended: leave the root alone and point `AGENTS.md` at `ds_business_process/README.md`. The owner chose a variant: one line at the top of the root `README.md` as well (DSBP-DEC-0423).
5. **Personal data in the staged skills.** Recommended: fix the skills in their own repository, then stage them again at the new commit for the refreshed ZIP.

## Order of the work, after approval

Each item is one pull request into `ds-business-process/1.0`. A check runs before each push. `scripts/lane.sh` picks it: `scripts/check-dsbp.sh` when every changed file is under `ds_business_process/`, except files directly in `batches/` and pytest settings files; `scripts/check.sh` otherwise.

1. Entry page and release changelog.
2. Folder walkthrough.
3. Module pages (3 new, 10 reshaped).
4. Handout.
5. Update guide.
6. Store runbook.
7. Open items, competency question status, glossary.
8. Register and research indexes, intake guide note, viewer page.
9. Predecessor trace page (if decision 3 is yes).
10. ZIP refresh (after decisions 1, 2 and 5).

## Changes after approval

The agent made these changes under the owner's delegation for the unattended run (DSBP-DEC-0426). The owner can reverse each one.

- **The predecessor trace tables stay in their guides.** Frozen tests in `batches/B66-release-file-map/` require the trace sections of `README.md`, `HANDOUT.md`, `HOW-TO-UPDATE.md`, `KNOWN-OPEN-ITEMS.md`, `projection/README.md` and `regression/README.md` to stay in those files. The other guides keep theirs too, so every trace section stays where readers already find it. `PREDECESSOR-TRACE.md` becomes one index page that links to every trace section, so a reader still finds them in one place.
- **The source changelogs stay as they are.** See the changelog row above.
- **The glossary keeps its first column.** See the glossary row above.
- **The viewer page goes in the ZIP with the guides.** This is not forced by a test. Decision 1 put the guides in the ZIP, and the viewer page is a guide that this work adds.

The owner made one later change (DSBP-DEC-0431, item 1):

- **The 1.0.1 packages are rebuilt.** Release 1.0.1 also ships the ontology fixes merged into the release branch on 2026-12-15, so its module packages are rebuilt with them. Decision 1 said the package entries and hashes stay the same and the packages stay as they are, and decision 2 made 1.0.1 a documents-only release. Neither holds now.
