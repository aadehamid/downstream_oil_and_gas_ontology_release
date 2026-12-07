"""Verify the two active processes and their agreed parent in the staged Core."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PARENT = DS["process/DSBP-P-000709"]
DESIGN = DS["process/DSBP-P-000893"]
IMPROVEMENT = DS["process/DSBP-P-000894"]

RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}

def replay(graph):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    return competency_questions(prepare(graph), PROJECT / "regression/queries", PROJECT / "regression/answers",
                                ["q87-business-process-excellence"])


def test_business_process_excellence_scopes_and_sources():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    for process in (DESIGN, IMPROVEMENT):
        assert set(graph.objects(process, SKOS.broader)) == {PARENT}
        sources = set(graph.objects(process, DCTERMS.source))
        assert sources
        for source in sources:
            assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
            for field in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DS.accessDate):
                assert graph.value(source, field)
    assert "Process owners and delivery teams implement the changes" in str(graph.value(IMPROVEMENT, SKOS.scopeNote))
    assert replay(graph) == []


def test_business_process_excellence_replay_refuses_moving_improvement_under_it():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    graph.set((IMPROVEMENT, SKOS.broader, DS["process/DSBP-P-000708"]))
    assert any("1 missing" in problem for problem in replay(graph))


def test_business_process_excellence_replay_checks_transformation_program_scope():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scope = graph.value(PARENT, SKOS.scopeNote)
    omitted = "Lead or coordinate approved process transformation programs. "
    graph.set((PARENT, SKOS.scopeNote, Literal(str(scope).replace(omitted, ""), lang="en")))
    assert any("2 missing" in problem for problem in replay(graph))


def test_business_process_excellence_replay_catches_an_unreviewed_child():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    child = DS["process/unreviewed-example"]
    for field in (RDF.type, SKOS.inScheme, SKOS.broader, DS.taxonomyLevel):
        graph.add((child, field, graph.value(DESIGN, field)))
    assert any("1 not expected" in problem for problem in replay(graph))


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
