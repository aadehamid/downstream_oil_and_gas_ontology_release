"""Check the power trading placement, evidence and forecast handoff."""

from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
POWER_OUTPUTS = HISTORY["CORE_OUTPUTS"]


def test_power_execution_preserves_trade_capture_and_settlement():
    previous, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approved, *_ = BUILDER["build"]()
    process = BUILDER["PROCESS"]
    term = process["DSBP-P-000909"]
    forecast = process["DSBP-P-000237"]
    parent = process["DSBP-P-000229"]
    assert "DSBP-P-000909" in approved
    assert set(graph.objects(term, SKOS.broader)) == {parent}
    assert set(graph.subjects(SKOS.broader, parent)) == set(previous.subjects(SKOS.broader, parent)) | {term}
    assert graph.value(term, SKOS.definition, any=False) == Literal(
        "Buy and sell electric energy through bilateral transactions or organized markets under the applicable "
        "rules. Coordinate trade commitments with the assigned scheduling and settlement functions.",
        lang="en",
    )
    assert {subject for subject, _, _ in previous - graph} == {forecast}
    assert set(previous - graph) == {(forecast, SKOS.scopeNote, previous.value(forecast, SKOS.scopeNote, any=False))}
    after = str(graph.value(forecast, SKOS.scopeNote, any=False))
    for replacement in BUILDER["HANDOFF"].values():
        assert replacement in after
    sources = set(graph.objects(term, DCTERMS.source))
    assert len(sources) == 7
    for source in sources:
        require_public_bibliography(graph, source)


def test_chain_reproduces_working_core_and_migration_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        POWER_OUTPUTS,
        tmp_path,
        expected_commit="b53ff804010d4ffa45b65cd02b16cb5397a63276",
    )
