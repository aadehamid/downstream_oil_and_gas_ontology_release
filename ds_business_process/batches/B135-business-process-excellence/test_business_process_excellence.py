"""Verify the two active processes and their agreed parent in the staged Core."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PARENT = DS["process/DSBP-P-000709"]
DESIGN = DS["process/DSBP-P-000893"]
IMPROVEMENT = DS["process/DSBP-P-000894"]

def replay(graph):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    return competency_questions(prepare(graph), PROJECT / "regression/queries", PROJECT / "regression/answers",
                                ["q87-business-process-excellence"])


def test_business_process_excellence_scopes_and_sources():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert set(graph.subjects(SKOS.broader, PARENT)) == {DESIGN, IMPROVEMENT}
    for process, count in ((PARENT, 4), (DESIGN, 1), (IMPROVEMENT, 3)):
        sources = set(graph.objects(process, DCTERMS.source))
        assert len(sources) == count
        for source in sources:
            assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
            for field in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DS.accessDate):
                assert graph.value(source, field, any=False)
    assert "Process owners and delivery teams implement the changes" in str(graph.value(IMPROVEMENT, SKOS.scopeNote))
    assert replay(graph) == []


def test_business_process_excellence_replay_refuses_moving_improvement_under_it():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    graph.set((IMPROVEMENT, SKOS.broader, DS["process/DSBP-P-000708"]))
    assert any("1 missing" in problem for problem in replay(graph))


def test_business_process_excellence_replay_checks_transformation_program_scope():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scope = graph.value(PARENT, SKOS.scopeNote)
    omitted = "Lead or coordinate approved process transformation programs where assigned. "
    graph.set((PARENT, SKOS.scopeNote, Literal(str(scope).replace(omitted, ""), lang="en")))
    assert any("2 missing" in problem for problem in replay(graph))


def test_business_process_excellence_replay_catches_an_unreviewed_child():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    child = DS["process/unreviewed-example"]
    graph.add((child, SKOS.broader, PARENT))
    assert any("1 not expected" in problem for problem in replay(graph))


@pytest.mark.parametrize("process", [PARENT, DESIGN, IMPROVEMENT])
@pytest.mark.parametrize(("predicate", "value"), [
    (OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)),
    (SKOS.inScheme, DS["modules/example"]),
    (SKOS.scopeNote, Literal("Untranslated scope", lang="fr")),
])
def test_replay_rejects_an_inactive_or_incomplete_process(process, predicate, value):
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    graph.set((process, predicate, value))
    assert replay(graph)


def test_replay_checks_the_parent_definition():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    graph.set((PARENT, SKOS.definition, Literal("Run all technology projects.", lang="en")))
    assert any("2 missing" in problem for problem in replay(graph))


def test_parent_transition_requires_the_reviewed_predecessor():
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    validate = builder["require_parent_transition"]
    graph = Graph()
    for predicate, text in builder["PREDECESSOR_TEXT"].items():
        graph.add((PARENT, predicate, Literal(text, lang="en")))
    approved = {builder["PARENT_ID"]}
    validate(graph, approved, PARENT)
    with pytest.raises(ValueError, match="approved Business Process Excellence identity"):
        validate(graph, set(), PARENT)
    graph.add((PARENT, SKOS.definition, Literal("Unreviewed alternative", lang="en")))
    with pytest.raises(ValueError, match="preceding Business Process Excellence text"):
        validate(graph, approved, PARENT)
