"""Verify the scoped wording and evidence changes without altering assignments."""

from pathlib import Path

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDS_ON = ("B52-actualization-note", "B181-safety-reporting")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
TRAFIGURA = URIRef("https://www.trafigura.com/media/4a5oa3jn/trafigura-emtn-base-prospectus-2025-final.pdf")


@pytest.mark.parametrize(("module", "term", "count"), (
    ("lane", DSBP.officeLane, 7),
    ("kpi", DSBP.notToBeConfusedWith, 4),
))
def test_reviewed_annotations_replay_without_changing_relationships(module, term, count):
    outputs, paths = predecessor_outputs(module)
    before = replay(module, outputs, paths, through=BUILDS_ON[1]) if module == "kpi" else None
    path = paths["module"].relative_to(PROJECT)
    original_turtle = before[path].decode("utf-8") if before else outputs["module"]
    original = Graph().parse(data=original_turtle, format="turtle")
    files = replay(module, outputs, paths, through=HERE.name)
    for relative, content in files.items():
        assert (PROJECT / relative).read_bytes() == content, relative
    graph = Graph().parse(data=files[path], format="turtle")
    assert len(set(graph.subject_objects(term))) == count
    assert set(graph.subject_objects(term)) == set(original.subject_objects(term))
    expected_sources = {URIRef("https://www.w3.org/TR/skos-reference/")}
    if module == "lane":
        expected_sources = {
            TRAFIGURA,
            URIRef("https://www.sec.gov/Archives/edgar/data/67646/000119312503054119/dex991.htm"),
            URIRef("https://www.omg.org/spec/BPMN/2.0.2/PDF"),
        }
    assert set(graph.objects(term, DCTERMS.source)) == expected_sources
    closure = graph + Graph().parse(PROJECT / "ontology/core/core.ttl")
    for source in expected_sources:
        require_public_bibliography(closure, source)
    for predicate in (SKOS.definition, SKOS.scopeNote, DCTERMS.source):
        graph.remove((term, predicate, None))
        original.remove((term, predicate, None))
    if module == "lane":
        graph.remove((TRAFIGURA, None, None))
    assert isomorphic(graph, original)
