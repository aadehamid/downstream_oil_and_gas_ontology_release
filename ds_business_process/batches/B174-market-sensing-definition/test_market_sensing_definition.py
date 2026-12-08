"""Check that the approved definition preserves the Market Sensing boundary."""

from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import DSBP, require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_definition_changes_only_the_market_sensing_evidence_and_wording():
    previous, _, previous_approvals, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approvals, *_ = BUILDER["build"]()
    term = BUILDER["TERM"]
    assert set(previous - graph) == {(term, SKOS.definition, BUILDER["PRIOR_DEFINITION"])}
    assert graph.value(term, SKOS.definition, any=False) == Literal(
        "Maintain an ongoing scan of market, technology, regulatory and competitive signals relevant to downstream "
        "product and service innovation. Capture relevant signals with their sources and reliability assessments "
        "to inform innovation needs identification and planning.",
        lang="en",
    )
    assert graph.value(term, SKOS.broader, any=False) == BUILDER["PREVIOUS"]["PROCESS"]["DSBP-P-000493"]
    assert graph.value(term, DSBP.taxonomyLevel, any=False).toPython() == 3

    source, = set(graph.objects(term, DCTERMS.source)) - set(previous.objects(term, DCTERMS.source))
    assert approvals - previous_approvals == {str(source)}
    assert not previous_approvals - approvals
    require_public_bibliography(graph, source)
    assert "Group-level evidence" in str(graph.value(source, DCTERMS.description, any=False))
    assert {subject for subject, _, _ in graph - previous} == {term, source}
    assert {predicate for _, predicate, _ in (graph - previous).triples((term, None, None))} == {
        SKOS.definition, SKOS.changeNote, DCTERMS.source,
    }


def test_chain_reproduces_current_release_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit="c3867d8335bfbb61aa0c6d5942044d913ce7db1e",
        check_current=True,
    )
