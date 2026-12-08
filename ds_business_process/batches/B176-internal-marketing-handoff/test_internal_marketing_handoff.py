"""Check that optional brand direction preserves planning and release controls."""

from pathlib import Path
import runpy

from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_strategy_and_delivery_keep_their_existing_authorities():
    before, _, prior_approvals, *_ = BUILDER["PREVIOUS"]["build"]()
    after, _, approvals, *_ = BUILDER["build"]()
    strategy = BUILDER["STRATEGY"]
    delivery = BUILDER["DELIVERY"]
    draft = BUILDER["DRAFT"]

    assert after.value(strategy, SKOS.definition, any=False) == BUILDER["DEFINITION"]
    assert after.value(strategy, SKOS.scopeNote, any=False) == BUILDER["SCOPE"]
    assert set(after.objects(strategy, SKOS.broader)) == {draft["PARENT"]}
    assert set(after.objects(strategy, DCTERMS.references)) == {draft["APQC_ELEMENT"]}
    assert after.value(strategy, draft["APQC_DECISION"], any=False) == draft["REVIEW_LINK"]
    source, = after.objects(strategy, DCTERMS.source)
    require_public_bibliography(after, source)
    assert "GovS" in str(after.value(source, DCTERMS.title, any=False))
    assert approvals - prior_approvals == {str(source)}

    inputs = BUILDER["DS"].keyInputFlow
    assert set(after.objects(delivery, inputs)) == (
        set(before.objects(delivery, inputs)) - {BUILDER["PRIOR_INPUT"]}
        | {BUILDER["PLAN_INPUT"], BUILDER["STRATEGY_INPUT"]}
    )
    assert set(after.objects(delivery, SKOS.broader)) == {BUILDER["PROCESS"]["DSBP-P-000529"]}
    assert list(after.objects(delivery, SKOS.definition)) == list(before.objects(delivery, SKOS.definition))
    (old_scope,) = set(before.objects(delivery, SKOS.scopeNote)) - set(after.objects(delivery, SKOS.scopeNote))
    (scope,) = set(after.objects(delivery, SKOS.scopeNote)) - set(before.objects(delivery, SKOS.scopeNote))
    assert "The accountable approver authorizes release" in scope
    assert str(scope).split("Out of scope:", 1)[1] == str(old_scope).split("Out of scope:", 1)[1]
    assert {subject for subject, _, _ in after - before} == {strategy, delivery, source}
    assert {subject for subject, _, _ in before - after} == {strategy, delivery}


def test_chain_reproduces_current_release_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit="539a6c01325d03e7551b8c605f7e034c9d9a33f5",
        check_current=True,
    )
