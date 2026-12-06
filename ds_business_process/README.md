# DS_Business_Process

A company-agnostic, industry-validated business process ontology for downstream oil and gas. It is generalized from KPI Store 1.2 (branch `kpi-store/1.2`, commit `ddf6b68`), which stays unchanged as the baseline.

Status: 66 of the 70 competency questions are locked and the other 4 moved to the company layer, all 10 policies (Step 1) and the scope review (Step 8) are decided, Step 0 is drafted, and batch B3, the first change to the process hierarchy, is applied under its Step 3 gate (DSBP-DEC-0045, 0048 and 0050): the working core is `ontology/core/core.ttl`, with its migration map in `migration/`. No release has been made yet. `BUILD-STATUS.md` has the detail.

- `GOAL.md`: what "done" means for release 1.0.
- `registers/decision-register.md`: every decision, with the owner's words.
- `registers/company-terms.csv`: the company terms that must not appear in the reference layer, and `company-terms-allowed.csv`, the generic phrases that share their letters.
- `registers/sources.md` and `registers/sources.csv`: the sources the build lists and cites, in one place, with the sources to confirm or replace flagged. `registers/build_source_register.py` writes both from the batches' source lists, the survey register and the working core; its test fails when they are stale.
- `registers/baseline-manifests.csv`: the KPI Store 1.2 release manifests that check V1 keeps unchanged.
- `validation/`: the release checks and their tests.
- [Build and vocabulary guides](best-practices/README.md) explain how shared meanings become verified packages.
- [Module guide](ontology/MODULES.md) lists the packages and shows how their graphs connect.
- [Projection preflight](projection/README.md) checks whether the selected packages meet the Neo4j projection design rules.
- `batches/`: one folder per batch, with its tests and any scripts it needs. `batches/batch_suite.py` lists the tests for `scripts/check.sh`, so a new batch adds its test in its own folder. `scripts/check-dsbp.sh` is the check before you push a change to this folder only. It leaves out a frozen batch's test only when `batches/frozen.sha256` lists it and every file the test read, the decision register and BUILD-STATUS among them, is unchanged; the newest batch's test still rebuilds the whole chain from B3 (DSBP-DEC-0103).

The plan and the baseline assessment were shared privately with the decision owner. What later work needs from them is in `registers/decision-register.md` and `foundations/`.

The working research that the decisions and batch files cite under `research/` (the peer hierarchy findings and their evidence table, the registry searches of Step 0, and the catalogue comparison) is kept in the project's working files, outside this public repository, because it discusses the internal structure of the 1.2 baseline. Its public evidence enters the release only as source records on the concepts, which check V6 reads. A company-neutral evidence table for the hierarchy comes with batch B5.
