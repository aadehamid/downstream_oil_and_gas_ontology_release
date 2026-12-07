"""Replay the ER Studio adapter against the 1.0 Logical Model profile."""

import importlib.util
from pathlib import Path

import pytest
from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDF, SH, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
VOCABULARY = PROJECT / "ontology"
FIXTURE = HERE / "fixtures/er-studio"
spec = importlib.util.spec_from_file_location("export_adapter", VOCABULARY / "logical-model/build_logical_model.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
DS, ER = adapter.DS, adapter.ER
BASE = "https://example.org/logical-model/"
SLUG = "example-logical-model"
ACCOUNT = ER.example_core_Example_Account_Dim
REGION = ER.example_core_Example_Region_Ref
ID = ER.example_core_Example_Account_Dim_Account_Id
NUMBER = ER.example_core_Example_Account_Dim_Account_Number
PRIMARY = ER.example_core_Example_Account_Dim_PK


@pytest.fixture(scope="module")
def reference():
    graphs = {
        name: Graph().parse(VOCABULARY / name / f"{name}.ttl")
        for name in ("core", "logical-model", "party", "system", "data-product")
    }
    shapes = Graph().parse(VOCABULARY / "logical-model/logical-model-shapes.ttl")
    shapes.parse(VOCABULARY / "system/system-shapes.ttl")
    return graphs, shapes


def model(export=FIXTURE / "example-export.ttl", links=FIXTURE / "example-links.csv", slug=SLUG):
    return (export, links, slug, "An example logical model")


def test_source_export_is_preserved_and_annotation_replays_reference_questions(reference):
    outputs, reports = adapter.build([model()], BASE, *reference)
    raw = outputs[f"{SLUG}.erstudio.ttl"]
    layer_bytes = outputs[f"{SLUG}.layer.ttl"]
    assert raw == (FIXTURE / "example-export.ttl").read_bytes()
    assert layer_bytes == (FIXTURE / f"{SLUG}.layer.ttl").read_bytes()
    assert adapter.build([model()], BASE, *reference)[0] == outputs
    assert reports[SLUG][0].startswith("103:")
    layer = Graph().parse(data=layer_bytes.decode(), format="turtle")
    assert layer.value(REGION, DS.inModel) == URIRef(BASE + SLUG)
    assert layer.value(REGION, DS.describes) is None
    assert layer.value(REGION, DS.sourceSystem) is None
    dataset = Dataset()
    dataset.default_graph.parse(data=raw.decode(), format="turtle")
    dataset.default_graph += layer
    party = dataset.graph(DS["modules/party"])
    party += reference[0]["party"]
    questions = PROJECT / "regression/queries"
    expected = {"q51a": 2, "q52a": 3, "q53a": 2, "q54a": 7, "q54b": 6, "q55a": 3, "q55b": 3}
    for question, count in expected.items():
        query, = questions.glob(f"{question}-*.rq")
        assert len(list(dataset.query(query.read_text()))) == count


def test_named_dataset_preserves_separate_validated_graphs(reference):
    outputs, _ = adapter.build([model()], BASE, *reference, named_graphs=True)
    named_bytes = outputs.pop("model-dataset.nq")
    assert outputs == adapter.build([model()], BASE, *reference)[0]
    again, _ = adapter.build([model()], BASE, *reference, named_graphs=True)
    assert again["model-dataset.nq"] == named_bytes
    dataset = Dataset().parse(data=named_bytes.decode(), format="nquads")
    names = {str(graph.identifier) for graph in dataset.graphs() if len(graph)}
    assert names == {BASE + SLUG + "/export", BASE + SLUG + "/annotations"}
    assert not len(dataset.default_graph)
    for suffix, filename in (("export", f"{SLUG}.erstudio.ttl"), ("annotations", f"{SLUG}.layer.ttl")):
        graph = dataset.graph(URIRef(BASE + SLUG + "/" + suffix))
        assert isomorphic(graph, Graph().parse(data=outputs[filename].decode(), format="turtle"))
    export = dataset.graph(URIRef(BASE + SLUG + "/export"))
    layer = dataset.graph(URIRef(BASE + SLUG + "/annotations"))
    dataset.default_graph += export
    dataset.default_graph += layer
    query, = (PROJECT / "regression/queries").glob("q53a-*.rq")
    assert len(list(dataset.query(query.read_text()))) == 2


def test_compound_key_needs_explicit_order_and_uses_it(reference, tmp_path):
    export = Graph().parse(FIXTURE / "example-export.ttl")
    property_shape = ER.example_primary_second_attribute
    export.add((PRIMARY, SH.property, property_shape))
    export.add((property_shape, SH.path, NUMBER))
    path = tmp_path / "compound.ttl"
    export.serialize(destination=path, format="turtle")
    with pytest.raises(ValueError, match="supply an order for a compound key"):
        adapter.build([model(export=path)], BASE, *reference)
    order = [{"model": SLUG, "key_shape": str(PRIMARY), "position": str(i), "attribute": str(attribute)}
             for i, attribute in enumerate((NUMBER, ID), 1)]
    outputs, _ = adapter.build([model(export=path)], BASE, *reference, order)
    layer = Graph().parse(data=outputs[f"{SLUG}.layer.ttl"].decode(), format="turtle")
    keys = layer.objects(ACCOUNT, DS.logicalKey)
    key = next(key for key in keys if layer.value(key, DS.logicalKeyKind) == DS["logical-key/primary"])
    assert list(layer.items(layer.value(key, DS.keyAttributes))) == [NUMBER, ID]
    order[1]["attribute"] = str(NUMBER)
    with pytest.raises(ValueError, match="same attributes once each"):
        adapter.build([model(export=path)], BASE, *reference, order)


def test_accepts_typed_deployment_implementation_and_refuses_wrong_kind(reference, tmp_path):
    graphs, shapes = reference
    targets = Graph()
    table = URIRef("https://example.org/data/account-table")
    targets.add((table, RDF.type, DS.Table))
    links = tmp_path / "links.csv"
    original = (FIXTURE / "example-links.csv").read_text()
    links.write_text(original.replace("CustomerAccount,,asserted", f"CustomerAccount,{table},asserted"))
    graph = {**graphs, "deployment": targets}
    outputs, _ = adapter.build([model(links=links)], BASE, graph, shapes)
    layer = Graph().parse(data=outputs[f"{SLUG}.layer.ttl"].decode(), format="turtle")
    assert layer.value(ACCOUNT, DS.implementedBy) == table
    with pytest.raises(ValueError, match="implemented_by target has no matching type"):
        adapter.build([model(links=links)], BASE, graphs, shapes)


@pytest.mark.parametrize("kind,required", [
    (DS.System, "systemKind"),
    (DS.SystemCapability, "skos:definition"),
], ids=["system", "system-capability"])
def test_adapter_validates_deployment_source_system_shapes(reference, tmp_path, kind, required):
    graphs, shapes = reference
    target = URIRef("https://example.org/operations/local-system")
    deployment = Graph().add((target, RDF.type, kind))
    links = tmp_path / "links.csv"
    original = (FIXTURE / "example-links.csv").read_text()
    reference_target = str(DS["system-capability/terminal-automation"])
    links.write_text(original.replace(reference_target, str(target)), encoding="utf-8")

    with pytest.raises(ValueError, match=required):
        adapter.build([model(links=links)], BASE, {**graphs, "deployment": deployment}, shapes)

    if kind == DS.System:
        deployment.add((target, SKOS.prefLabel, Literal("Local system", lang="en")))
        deployment.add((target, DS.systemKind, DS["system-kind/application"]))
    else:
        source = URIRef(reference_target)
        for predicate, value in graphs["system"].predicate_objects(source):
            deployment.add((target, predicate, value))
    outputs, _ = adapter.build([model(links=links)], BASE, {**graphs, "deployment": deployment}, shapes)
    layer = Graph().parse(data=outputs[f"{SLUG}.layer.ttl"].decode(), format="turtle")
    assert layer.value(ACCOUNT, DS.sourceSystem) == target


def test_rejects_missing_link_and_cross_model_entity_collision(reference, tmp_path):
    original = (FIXTURE / "example-links.csv").read_text()
    links = tmp_path / "links.csv"
    links.write_text("\n".join(original.splitlines()[:-1]) + "\n")
    with pytest.raises(ValueError, match="identifiers without a row: \\['103'\\]"):
        adapter.build([model(links=links)], BASE, *reference)
    links.write_text(original.replace(SLUG, "second-model"))
    with pytest.raises(ValueError, match="both define"):
        adapter.build([model(), model(links=links, slug="second-model")], BASE, *reference)
