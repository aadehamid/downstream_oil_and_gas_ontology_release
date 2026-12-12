"""Verify the scoped wording and evidence changes without altering assignments."""

from hashlib import sha256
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
HISTORICAL_LANE_DIGESTS = {
    "migration/lane-approved.txt": "199197808598bd285fa17b604179df0b6b29c2b7341836b82918bfe2df5f8b29",
    "ontology/lane/manifest.json": "b33c0edb707fb1ca59a5e3c99b7a6674f3673ea770a0bdcb02fbc08ed5b12e1f",
    "migration/lane-term-map.csv": "faf9f6b07ab481e05bc5811e63526d5e51302027dd6d7ff051f84704ae1f4a9d",
    "ontology/lane/lane.ttl": "42c58be54fe86d0ec93015e98be233925aeff6aa76132d4119663ac26ed506e2",
}

HISTORICAL_KPI_DIGESTS = {
    "migration/kpi-approved.txt": "b35604a7a224bbf1acee3b8d3165fb869eded206233f64cbf6af36d207e05475",
    "ontology/kpi/manifest.json": "0f19fec0eada11d68ba83af15cb502ed4127ea9e7b984bcd69b2d1a2fb6f1c87",
    "migration/kpi-term-map.csv": "3f92921b7b09ed380bfa581c37c4f5937957a1011f2e4587698a2d54da3b1d22",
    "ontology/kpi/kpi.ttl": "14901e642df034f645e4519b27a165a30e9f9c8eb1bc1aec30bfb7f275858a82",
}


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
        if module == "lane":
            assert sha256(content).hexdigest() == HISTORICAL_LANE_DIGESTS[relative.as_posix()], relative
        else:
            assert sha256(content).hexdigest() == HISTORICAL_KPI_DIGESTS[relative.as_posix()], relative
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
