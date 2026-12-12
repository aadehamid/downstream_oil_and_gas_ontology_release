"""The lane and trading processes cite the source held by the core."""
import hashlib
import importlib.util
from pathlib import Path

import pytest
from rdflib import Graph
from rdflib.namespace import DCTERMS, RDF

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b39_lane", HERE / "build_lane.py")
lane_builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lane_builder)
d = lane_builder.b29.d
CCRO = lane_builder.b29.CCRO


def test_source_record_has_one_owner_and_all_citing_uses_remain():
    before = Graph().parse(data=lane_builder.b52.build()["module"], format="turtle")
    core = d.load(d.WORKING_CORE)
    current = lane_builder.build(core)
    lane = Graph().parse(data=current["module"], format="turtle")
    description = set(before.triples((CCRO, None, None)))
    assert set(before) - set(lane) == description
    assert set(lane) <= set(before)
    assert set(lane.subjects(DCTERMS.source, CCRO))
    assert not list(lane.predicate_objects(CCRO))
    assert (CCRO, RDF.type, DCTERMS.BibliographicResource) in core
    assert {(statement[1], statement[2]) for statement in description} <= set(core.predicate_objects(CCRO))
    assert d._public(core, CCRO) == []
    historical = {
        "module": "369231854b2640238f7b8fb0b974c3e0c51c522892bff8465365377fab1fcb0d",
        "manifest": "65978b63f8c17ef6d3df399b0411efb51f15d3ed63e97acb7043027ed5e3c969",
    }
    for key, digest in historical.items():
        assert hashlib.sha256(current[key].encode("utf-8")).hexdigest() == digest


def test_builder_requires_the_canonical_description():
    with pytest.raises(ValueError, match="core must describe"):
        lane_builder.build(Graph())
