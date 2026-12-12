# Goal: DS_Business_Process 1.0

Status: approved by the decision owner on 2026-11-24 ("goal yes"), recorded in `registers/decision-register.md` as DSBP-DEC-0014. Done lines 15 and 16 were added on 2026-11-27 by DSBP-DEC-0042.

## The goal, in the owner's words

- "Let us make this a goal." (decision owner, 2026-11-24, project chat)
- The brief's aim, as the decision owner set it: a company-agnostic but industry-validated downstream oil and gas business process ontology, generalized from `kpi-store/1.2`, that keeps downstream specificity, preserves IDs and traceability, and cites high-quality public evidence.
- "basiacally we should migrate over all business areas in 1.2 and expand on them in this generic release" (decision owner, 2026-11-23)
- "Validation is very important. we must test that every chnages works this way it should. So before chnages we wotk out what the validation should be." (decision owner, 2026-11-23)

## Done means

Each line ends **Met**, with the command or file that shows it, run against the final release commit, or **Blocked**, with the open question that stops it. A line that is neither is not done.

1. **The audited baseline is intact.** The 1,004-file migration snapshot is commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0`, as confirmed in DSBP-DEC-0414. Check V1 verifies the pinned predecessor package hashes. The migration audit accounts for every tracked file in that snapshot.
2. **All nine release checks pass.** `dsbp_checks.py` prints `pass` for V1 to V9 and exits 0 on the release candidate, with no check skipped. The test file shows each check failing on a deliberately broken copy.
3. **Nothing is lost.** The migration map has exactly one row for each of the 707 baseline process IRIs, each with one status (retained, relabeled, modified, deprecated or excluded), and the counts add to 707 (check V2). The same holds for every term of the other 11 migrated modules, in that module's own map.
4. **No company is left in the reference layer.** Check V5 passes against `registers/company-terms.csv`, in every migrated module. No concept is an MPC-built system, an MPC org unit or an MPC role title. Exceptions: none. A company name may appear only in `skos:example` or in the migration map.
5. **All of 1.2 is migrated, not only the ontology.** The decision owner: "when I say all of 1.2 i eant everything including the guides, playbooks, runbooks, viewer and so on." (2026-11-24). Every one of the 1,004 files tracked at `ddf6b68` has one row in `migration/files.csv`: migrated (with its new path) or excluded (with its reason). That covers the 12 ontology modules (`core`, `data-product`, `integration`, `kpi`, `lane`, `logical-model`, `market-data`, `organization`, `party`, `system`, `technical-graph`, `value-stream`), each with a manifest, conforming SHACL shapes and the new namespace; every script (the builders, checks, store loaders and everything under `scripts/`), as the decision owner added: "and also the scripts of course" (2026-11-24); the KPI Store and intake pack; the README, handout, `HOW-TO-UPDATE` guide, best practices, playbooks and runbooks; the skills shipped with the release; and both viewers, rebuilt from the new release. Exclusions are allowed only for `ref-mpc` and MPC-only reference material, and the decision owner approves the list of excluded rows. Every migrated text file passes check V5.
6. **Every L0 to L2 node has a decided place and name.** Each one has a row in the decision register with the decision owner's recorded words, and an evidence row in `research/peer-hierarchy-evidence.csv` that cites a standard or 3 or more independent companies. That includes where supply chain sits.
7. **The thin areas are complete.** Refining, Midstream and logistics, Supply chain, Commercial, Finance, HR and every other area in the approved coverage table (`registers/coverage.md`) are marked complete in that table, and the decision owner has approved the table. Every new concept has an evidence class other than "unsupported", and every claim of industry-wide practice cites a standard or 3 or more independent companies.
8. **Every source is logged.** Every new or changed definition cites a public source with title, publisher, URL, version and access date (check V6), and `registers/source-log.csv` lists every source used.
9. **The licence is stated.** Each module states CC BY 4.0 in `dcterms:rights`, and the release carries the APQC notice.
10. **The repository's checks pass.** `scripts/check.sh` exits 0 and CI is green on the final commit. The tests that need a live store also run, against throwaway Neo4j and Fuseki test servers started outside the release, and none of them is skipped. (1.2 removed its own container stores, and `scripts/check_standalone.py` keeps them out, so the test servers are never part of the release.) Databricks has no local stand-in, so its load stays an owner's step.
11. **The loads into the stores run with no issues.** The decision owner: "the load to stores must also be tested to make sure they run. You can always delete what we have in the store when the testing is done." (2026-11-24). On fresh, throwaway Neo4j and Fuseki test servers started outside the release (a second Neo4j server stands in for Enterprise), and then on the decision owner's own stores, the migrated loaders load the release, the sync check reports every store current, the questions return their expected answers, and the reset then empties every store. The saved log shows each step's exit status 0. Exception: Databricks, which has no local stand-in; its steps are proven only by the tests and a dry run.
12. **The runbook works as written.** The decision owner: "when i get to the target environment i am able to run thensame thing by following the runbook and no issues." (2026-11-24). In a clean container that starts with only what the runbook's prerequisites list, every command is copied from the runbook in its order, nothing is typed that the runbook does not say, and every step ends as the runbook says it should. Any step that needed a fix is fixed in the runbook, and the rehearsal is rerun from the start. The rehearsal log is saved with the release. The same exception for Databricks applies.
13. **the decision owner has approved the release.** The release pull request into `ds-business-process/1.0` has an independent review with every finding fixed or answered, and the decision owner's approval. Every material change in it has an approved decision in the register with the decision owner's recorded words. Nothing is merged without the decision owner's approval.
14. **The method is reusable.** The decision owner: "As we do this we must update all of the ontology skill so that anyone in the future can take those skills and build a solid company agnostic ontology for any industry or sector that have none." (2026-11-24). The `ontology` skill in personal-agent-skills has a method for building a company-agnostic industry reference ontology and for specializing it to one company later, merged with the decision owner's approval, and it names no company or DSBP decision (DSBP-DEC-0035).

15. **The ontology is well designed, by published practice.** The decision owner: "this has to be a well designed ontology using all of the available best practices and publicly available information for Downstream oil and gas companies" (2026-11-27). On the release candidate: every class and property has a label, a definition in genus-and-difference form and a cited public source; every competency question has a SPARQL test that returns its expected answer; every standard in the survey register that fits a module is reused or mapped, with the mapping in that module's SSSOM file; the OOPS! pitfall scan reports no critical pitfall and FOOPS! runs with its result saved; qSKOS reports no error on the code lists; and the reasoner finds no unsatisfiable class. Each deviation from a published practice has a decision in the register saying why.
16. **The skills were improved as we went, and checked.** Every skill gap in `registers/skill-gaps.csv` ends merged into the skills, deferred with a reason, or rejected with a reason. Each skill change was proposed with its reason, reviewed by Gemini Neon, and merged under DSBP-DEC-0040, and the updated skills were used for the later modules of this build.

## Notes on the done lines (2026-11-24, after the goal was approved)

These notes record how the checks read three lines. They change no line; the decision owner can confirm or correct them.

- Line 3 and the brief's "preserves IDs": since DSBP-DEC-0031, IDs are preserved in the migration map. Each row pairs the old IRI with one new neutral ID (`DSBP-P-000123`), and no old code stays on a concept. Check V2 tests both.
- Line 4: a company name may appear in `skos:example`, but a company-built system may not, even there (DSBP-DEC-0006). Check V5 reads examples for the systems in the register and lets company names through. It also lets a company name stand in the title or description of a cited source, such as a peer's 10-K, since that is the publisher's own wording (DSBP-DEC-0002).
- Line 8: check V6 accepts a version or an issue date, because a filing or a report has a date and no version. Every other field is as the line says.

Note of 2026-11-29: since DSBP-DEC-0055 the independent review is given by Claude Fable 5.2 in the cloud thread. Line 16's "reviewed by Gemini Neon" and the Target's "Independent review runs on Mac-Studio-4" read as that review; reviews Gemini gave before then stand.

Note of 2026-12-09. DSBP-DEC-0405 records the owner's coverage approval for all 16 Level 1 areas in preview `981187ef`. DSBP-DEC-0406 amends the qSKOS requirement in line 15. The owner accepted the 230 orphan concepts in flat code lists, 17 disconnected concept clusters and 19 missing out-links listed in the exception record. The owner deferred the Broken Links and Missing In-Links online checks. Any change to the recorded scope or findings needs review. [Decision register](registers/decision-register.md) · [qSKOS exception record](research/qskos-1.0-exceptions.json)

DSBP-DEC-0407 advances shared skill revision `92493de` to final independent review. DSBP-DEC-0408 authorizes the load, query and reset rehearsal on disposable Neo4j and Fuseki targets once the prerequisites pass. This includes the regular and Enterprise Neo4j projections. Final release approval follows independent review, CI and the store rehearsal. [Owner answer](registers/owner-answers/DSBP-DEC-0405-to-0408.md)

DSBP-DEC-0409 names Kimi 3.1 Pro for the shared review. DSBP-DEC-0410 records the approved shared pull request and maintained source pin. [Shared skills approval](registers/owner-answers/DSBP-DEC-0409-to-0410.md)

DSBP-DEC-0412 recorded Kimi 3.1 Pro as the downstream release reviewer. DSBP-DEC-0415 supersedes that designation with Claude Opus 5.5. DSBP-DEC-0414 confirms the audited 1,004-file migration snapshot after the 1.2 maintenance branch advanced. [Owner answers](registers/owner-answers/DSBP-DEC-0414-to-0415.md)

DSBP-DEC-0417 changes the Windows target for the repository checks and the store runbook rehearsal. Run the Windows validation on GitHub with disposable stores. The owner will run the final load on a different Windows machine after publication. DSBP-DEC-0418 supplies the conditional publication approval. Record the release checks and independent review before publishing. [Owner direction](registers/owner-answers/DSBP-DEC-0417-to-0418.md)

## Approval sequence

1. Obtain the owner's approval of the exact preview before cutting the
   issued selection. Obtain authorization for the specific target
   rehearsal and its permitted writes and reset scope before using the
   owner's stores.
2. Record the authorized target rehearsal results required by line 11.
   Verify Databricks through tests and an offline dry run for this gate.
3. Obtain the owner's final publication approval under line 13 once the
   release evidence is complete. The owner runs the first live Databricks
   load after publication.

## Owner's steps after the release

- Following the runbook in the target environment, including the first Databricks load, which no test here can stand in for.

## Target

This repository only (the downstream oil and gas ontology release), folder `ds_business_process/` on branch `ds-business-process/1.0`. Independent review runs on Mac-Studio-4 (decision of 2026-11-23).

## How decisions are made on the way

- **Grill-with-docs round 1** is Q1 to Q11 of the Phase 1 report, already answered.
- **Round 2** ran on 2026-11-24, once the peer research came back: one question per L0 to L2 node that the research put in doubt (keep, rename, move, split or merge), including supply chain. Its answers are decisions DSBP-DEC-0012 and 0016 to 0031.
- Each later batch starts with its expected-results file, which the decision owner approves before the change is made.
