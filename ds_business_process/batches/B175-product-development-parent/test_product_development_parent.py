"""Check the parent scope against the existing portfolio of work."""

from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_definition_and_scope_cover_the_six_existing_children():
    previous, _, prior_approvals, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approvals, *_ = BUILDER["build"]()
    term = BUILDER["TERM"]
    process = BUILDER["PROCESS"]
    children = {
        process["DSBP-P-000493"]: "Visioning And Implementation Planning",
        process["DSBP-P-000497"]: "Concept & Feasibility Study",
        process["DSBP-P-000501"]: "Product & Service Development",
        process["DSBP-P-000505"]: "Manage Licensing & IP",
        process["DSBP-P-000512"]: "Lifecycle Management",
        process["DSBP-P-000517"]: "R&D Collaboration",
    }
    assert set(graph.subjects(SKOS.broader, term)) == children.keys()
    assert set(graph.objects(term, SKOS.broader)) == {process["DSBP-P-000676"]}
    scope = graph.value(term, SKOS.scopeNote, any=False)
    for child, label in children.items():
        assert label in scope
        assert graph.value(child, SKOS.prefLabel, any=False) == Literal(label, lang="en")
    assert graph.value(term, SKOS.definition, any=False) == Literal(
        "Guide innovation for downstream products and services. Set research and development priorities, evaluate "
        "concepts, and develop and qualify new or improved offerings. Coordinate research partnerships and the business "
        "work for technology licensing and intellectual assets. Assess existing offerings and research initiatives to "
        "recommend development, change or retirement.",
        lang="en",
    )
    assert "Legal & External Affairs handles legal work on intellectual property." in scope
    assert "decisions stay with the assigned authorities." in scope

    licensing = BUILDER["LICENSING"]
    removed = {(term, SKOS.definition, BUILDER["PRIOR_DEFINITION"])}
    for predicate in (SKOS.definition, SKOS.scopeNote, SKOS.note):
        before = previous.value(licensing, predicate, any=False)
        after = graph.value(licensing, predicate, any=False)
        removed.add((licensing, predicate, before))
        assert after == Literal(str(before).replace("Legal & Corporate Communications", "Legal & External Affairs"), lang="en")
    assert set(previous - graph) == removed

    citations = set(graph.objects(term, DCTERMS.source))
    assert len(citations) == 5
    new_sources = citations - previous.all_nodes()
    assert approvals - prior_approvals == set(map(str, new_sources))
    assert {subject for subject, _, _ in graph - previous} == {term, licensing} | new_sources
    for source in citations:
        require_public_bibliography(graph, source)


def test_chain_reproduces_current_release_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit="7f97b085afb6a9a2b3c7cf497d830b085fbfe353",
        check_current=True,
    )
