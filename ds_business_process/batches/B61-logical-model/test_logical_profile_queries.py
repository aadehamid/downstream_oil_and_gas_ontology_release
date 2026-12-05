"""Check the five Logical Model competency questions on one neutral export."""

import importlib.util
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Dataset, Graph, Namespace

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTIONS = (
    "q51a-entities-about-party", "q52a-logical-source-systems", "q53a-logical-customer-keys",
    "q54a-logical-attribute-business-terms", "q55a-logical-implementations",
)


@pytest.fixture(scope="module")
def data():
    ontology = PROJECT / "ontology"
    provenance = Dataset()
    fixture = HERE / "fixtures/customer-keys.ttl"
    provenance.default_graph.parse(fixture)
    validation = Graph().parse(fixture)
    for module in ("core", "party", "system", "logical-model"):
        source = ontology / module / f"{module}.ttl"
        validation.parse(source)
        if module == "party":
            provenance.graph(DS["modules/party"]).parse(source)
    shapes = Graph().parse(ontology / "logical-model/logical-model-shapes.ttl")
    assert validate(validation, shacl_graph=shapes, inference="none")[0]
    return validation, provenance


@pytest.mark.parametrize("question", QUESTIONS)
def test_logical_profile_competency_answers(data, question):
    path = PROJECT / "validation/dsbp_checks.py"
    spec = importlib.util.spec_from_file_location("logical_model_validation", path)
    validation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validation)
    working_graph, scoped_graph = data
    graph = scoped_graph if question == QUESTIONS[0] else working_graph
    assert validation.module_questions(PROJECT / "ontology/logical-model/logical-model.ttl") == list(QUESTIONS)
    assert validation.competency_questions(
        graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [question],
    ) == []
