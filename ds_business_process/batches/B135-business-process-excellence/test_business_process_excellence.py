"""Verify the two active processes and their agreed parent in the staged Core."""

from pathlib import Path
import runpy

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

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
    for process in (DESIGN, IMPROVEMENT):
        assert set(graph.objects(process, SKOS.broader)) == {PARENT}
        for source in graph.objects(process, DCTERMS.source):
            assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
    assert "Process owners and delivery teams implement the changes" in str(graph.value(IMPROVEMENT, SKOS.scopeNote))
    assert replay(graph) == []


def test_business_process_excellence_replay_refuses_moving_improvement_under_it():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    graph.set((IMPROVEMENT, SKOS.broader, DS["process/DSBP-P-000708"]))
    assert any("1 missing" in problem for problem in replay(graph))
