"""Check the optional IT strategy process and its source limitations."""

from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_it_strategy_keeps_delivery_and_specialist_authority_separate():
    previous, _, previous_approvals, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approvals, *_ = BUILDER["build"]()
    term = BUILDER["TERM"]
    parent = BUILDER["PARENT"]
    process = BUILDER["PROCESS"]
    assert not set(previous - graph)
    assert set(graph.objects(term, SKOS.broader)) == {parent}
    assert set(graph.subjects(SKOS.broader, parent)) == {
        term, process["DSBP-P-000785"], process["DSBP-P-000907"], process["DSBP-P-000908"],
    }
    assert graph.value(term, SKOS.definition, any=False) == Literal(
        "Translate business direction into IT strategy, technology roadmaps and target architectures. Maintain "
        "architecture guidelines and standards for solution design. Assess proposed solutions and changes for "
        "alignment. Refer decisions and exceptions to the responsible authorities.",
        lang="en",
    )
    assert graph.value(term, SKOS.scopeNote, any=False) == Literal(
        "Provide architectural direction and requirements to Deliver and Change IT Solutions. The enterprise "
        "strategy process sets business direction. Data governance, cybersecurity and physical plant authorities "
        "apply their own requirements and approvals. Each organization assigns architecture approval and "
        "exceptions under its governance arrangements.",
        lang="en",
    )
    citations = set(graph.objects(term, DCTERMS.source))
    assert len(citations) == 3
    assert approvals - previous_approvals == {BUILDER["IDENTIFIER"]} | set(map(str, citations))
    descriptions = {}
    for source in citations:
        require_public_bibliography(graph, source)
        descriptions[str(source).split("/")[2]] = str(graph.value(source, DCTERMS.description, any=False))
    assert "mixed Open and Internal markings" in descriptions["cdn.osisoft.com"]
    assert "this refinery LIMS procurement" in descriptions["www.bharatpetroleum.in"]
    assert "analytics and AI governance guide" in descriptions["www.ecopetrol.com.co"]


def test_chain_reproduces_the_reviewed_and_current_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit="3c034ee8bc713948dd14d56237a50fe40b663829",
        check_current=True,
    )
