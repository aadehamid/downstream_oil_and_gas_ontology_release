"""Check the separate Logical Model projection against the ER Studio fixture."""

from pathlib import Path

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from project_logical_model import DS, ER, add_model

FIXTURE = Path(__file__).resolve().parents[1] / "B61-logical-model/fixtures/er-studio"
MODEL = URIRef("https://example.org/logical-model/example-logical-model")
ACCOUNT = ER.example_core_Example_Account_Dim
ID = ER.example_core_Example_Account_Dim_Account_Id
NUMBER = ER.example_core_Example_Account_Dim_Account_Number


@pytest.fixture
def source():
    return (Graph().parse(FIXTURE / "example-export.ttl"),
            Graph().parse(FIXTURE / "example-logical-model.layer.ttl"))


def test_projects_fixture_with_external_links_and_membership(source):
    nodes, edges = {}, set()
    add_model(*source, MODEL, nodes, edges)
    assert len(nodes) == 14
    assert len(edges) == 20
    assert {node["labels"][0] for node in nodes.values()} == {"LogicalModel"}
    assert nodes[ACCOUNT]["props"]["models"] == ["example-logical-model"]
    assert nodes[ID]["props"]["datatypes"] == ["http://www.w3.org/2001/XMLSchema#string"]
    assert nodes[ER.example_core_Example_Account_Dim_Account_Name]["props"]["business_terms"]
    assert (str(ACCOUNT), "IN_MODEL", str(MODEL), False, ()) in edges
    assert (str(ACCOUNT), "DESCRIBES", str(DS.CustomerAccount), True, ()) in edges
    assert DS.CustomerAccount not in nodes
    assert len([edge for edge in edges if edge[1] == "RELATES_TO"]) == 1


def test_reciprocal_inverse_has_one_relationship_and_key_order_is_preserved(source):
    export, layer = source
    inverse, forward = next(export.subject_objects(OWL.inverseOf))
    export.add((forward, OWL.inverseOf, inverse))
    key = next(key for key in layer.objects(ACCOUNT, DS.logicalKey)
               if layer.value(layer.value(key, DS.keyAttributes), RDF.first) == ID)
    head = layer.value(key, DS.keyAttributes)
    tail = URIRef(f"{key}/2")
    layer.set((head, RDF.first, NUMBER))
    layer.set((head, RDF.rest, tail))
    layer.add((tail, RDF.first, ID))
    layer.add((tail, RDF.rest, RDF.nil))

    nodes, edges = {}, set()
    add_model(export, layer, MODEL, nodes, edges)
    assert len([edge for edge in edges if edge[1] == "RELATES_TO"]) == 1
    assert (str(key), "ON_ATTRIBUTE", str(NUMBER), False, (("position", 1),)) in edges
    assert (str(key), "ON_ATTRIBUTE", str(ID), False, (("position", 2),)) in edges


def test_rejects_key_attribute_belonging_to_another_entity(source):
    export, layer = source
    key = next(layer.objects(ACCOUNT, DS.logicalKey))
    head = layer.value(key, DS.keyAttributes)
    outside = next(prop for prop, owner in export.subject_objects(RDFS.domain)
                   if owner != ACCOUNT and (prop, RDF.type, OWL.DatatypeProperty) in export)
    layer.set((head, RDF.first, outside))
    with pytest.raises(ValueError, match="key must name distinct attributes of its entity"):
        add_model(export, layer, MODEL, {}, set())


def test_rejects_membership_omissions(source):
    export, layer = source
    layer.remove((ACCOUNT, DS.inModel, MODEL))
    with pytest.raises(ValueError, match="membership differs"):
        add_model(export, layer, MODEL, {}, set())
