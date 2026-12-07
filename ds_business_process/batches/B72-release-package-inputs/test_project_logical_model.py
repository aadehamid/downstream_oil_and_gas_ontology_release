"""Check the separate Logical Model projection against the ER Studio fixture."""

from hashlib import sha256
from pathlib import Path
import sys

import pyoxigraph as ox
import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH

from project_logical_model import DS, ER, add_model, main, plan
from test_load_fuseki import package, rdfstore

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
    assert nodes[ACCOUNT]["props"]["erstudio_id"] == "101"
    model = nodes[MODEL]["props"]
    assert model["slug"] == "example-logical-model"
    assert model["name"] == "An example logical model"
    assert model["created"].startswith("2026-01-01")
    assert "erstudio_id" not in model
    assert nodes[ID]["props"]["datatypes"] == ["http://www.w3.org/2001/XMLSchema#string"]
    attribute = nodes[ER.example_core_Example_Account_Dim_Account_Name]["props"]
    assert (attribute["datatype"], attribute["business_term"]) == ("string", str(ER.Term_Example_Account_Name))
    keys = [row["props"] for row in nodes.values() if row["labels"][1] == "Key"]
    assert sorted(key["key_type"] for key in keys) == ["AlternateKey", "PrimaryKey", "PrimaryKey"]
    assert all(key["message"] for key in keys)
    assert (str(ACCOUNT), "IN_MODEL", str(MODEL), False, ()) in edges
    assert (str(ACCOUNT), "DESCRIBES", str(DS.CustomerAccount), True, ()) in edges
    assert DS.CustomerAccount not in nodes
    relationship, = [edge for edge in edges if edge[1] == "RELATES_TO"]
    assert relationship[0] == str(ACCOUNT)
    assert dict(relationship[4])["name"] == "connected by Account_Id"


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
    shape = ER.example_core_Example_Account_Dim_PK
    field = BNode()
    export.add((shape, SH.property, field))
    export.add((field, SH.path, NUMBER))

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


def test_rejects_blank_node_datatype(source):
    export, layer = source
    export.set((ID, RDFS.range, BNode()))
    with pytest.raises(ValueError, match="requires named IRIs"):
        add_model(export, layer, MODEL, {}, set())


def test_rejects_cyclic_list_and_orphaned_key(source):
    export, layer = source
    key = next(layer.objects(ACCOUNT, DS.logicalKey))
    head = layer.value(key, DS.keyAttributes)
    layer.set((head, RDF.rest, head))
    with pytest.raises(ValueError, match="cyclic key list"):
        add_model(export, layer, MODEL, {}, set())
    layer.remove((ACCOUNT, DS.logicalKey, key))
    with pytest.raises(ValueError, match="annotation keys differ"):
        add_model(export, layer, MODEL, {}, set())


def test_shared_entities_keep_two_memberships_but_keys_are_scoped(source):
    export, layer = source
    second = URIRef("https://example.org/logical-model/second")
    second_layer = Graph()

    def rebase(term):
        if isinstance(term, URIRef) and (term == MODEL or str(term).startswith(f"{MODEL}/")):
            return URIRef(str(second) + str(term)[len(str(MODEL)):])
        return term

    for subject, predicate, obj in layer:
        second_layer.add((rebase(subject), predicate, rebase(obj)))
    second_layer.set((second, DCTERMS.identifier, Literal("second")))
    nodes, edges = {}, set()
    add_model(export, layer, MODEL, nodes, edges)
    add_model(export, second_layer, second, nodes, edges)
    assert nodes[ACCOUNT]["props"]["models"] == ["example-logical-model", "second"]
    assert len([node for node in nodes.values() if node["labels"][1] == "Key"]) == 6

    export.set((ACCOUNT, RDFS.label, Literal("Changed")))
    with pytest.raises(ValueError, match="Conflicting projection"):
        add_model(export, second_layer, second, nodes, edges)


@pytest.fixture
def reviewed_model(source, rdfstore, tmp_path):
    graphs = ox.Dataset()
    for part, graph in zip(("export", "annotations"), source):
        for triple in ox.parse(graph.serialize(format="nt"), format=ox.RdfFormat.N_TRIPLES):
            graphs.add(ox.Quad(triple.subject, triple.predicate, triple.object, ox.NamedNode(f"{MODEL}/{part}")))
    raw = "".join(rdfstore.canonical_lines(graphs)).encode()
    model_file = tmp_path / "model.nq"
    model_file.write_bytes(raw)
    return model_file, sha256(raw).hexdigest()


def test_plan_checks_model_digest_and_emits_no_rows_on_cli_error(reviewed_model, package, monkeypatch, capsys):
    model_file, digest = reviewed_model
    result = plan(*package, model_file, digest, preview=True)
    assert (result["model_dataset_sha256"], len(result["nodes"]), len(result["edges"])) == (digest, 14, 20)
    assert result == plan(*package, model_file, digest, preview=True)
    monkeypatch.setattr(sys, "argv", ["project_logical_model.py", "--release-tree", str(package[0]),
                                    "--index", str(package[1]), "--model-dataset", str(model_file),
                                    "--model-sha256", "0" * 64, "--preview"])
    with pytest.raises(SystemExit) as error:
        main()
    captured = capsys.readouterr()
    assert error.value.code == 2
    assert not captured.out
    assert "reviewed SHA-256" in captured.err
