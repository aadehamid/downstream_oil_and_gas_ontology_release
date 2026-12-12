"""Check the strategy boundary and reproduce the working release artifacts."""

from pathlib import Path
import runpy

from rdflib import Graph
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))


def test_opportunity_evaluation_is_separate_from_the_plan_and_commitment_approval():
    before, _, approved, *_ = BUILDER["PREVIOUS"]["build"]()
    graph = Graph() + before
    BUILDER["apply"](graph, approved)
    parent, plan, opportunity = (BUILDER[key] for key in ("PARENT", "PLAN", "OPPORTUNITY"))
    assert set(graph.subjects(SKOS.broader, parent)) == {plan, opportunity}
    assert graph.value(plan, SKOS.definition) == before.value(plan, SKOS.definition)
    assert "The designated authorities approve commitments and execute transactions" in str(graph.value(parent, SKOS.scopeNote))
    scope = str(graph.value(opportunity, SKOS.scopeNote))
    assert "Prepare the case for the assigned decision authority" in scope
    assert "refer further diligence, commitment approval, transaction execution" in scope
    sources = set(graph.objects(opportunity, DCTERMS.source))
    assert len(sources) == 3
    for source in sources:
        require_public_bibliography(graph, source)


def test_chain_reproduces_reviewed_strategy_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py", HISTORY["CORE_OUTPUTS"], tmp_path,
        expected_commit="13cc7f1b8a35bca9fee7bcbeacc846d374d8f06e",
    )
