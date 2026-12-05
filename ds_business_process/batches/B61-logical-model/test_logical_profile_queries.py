"""Check the five Logical Model competency questions on one neutral export."""

import importlib.util
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Dataset, Graph, Namespace

from ds_business_process.validation.dsbp_checks import competency_questions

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


def test_fuel_sustainability_example_links_evidence_to_the_same_consignment():
    ontology = PROJECT / "ontology/logical-model"
    graph = Graph().parse(ontology / "logical-model.ttl")
    graph.parse(HERE / "fixtures/fuel-sustainability-evidence.ttl")
    shapes = Graph().parse(ontology / "logical-model-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    question = "q55b-fuel-sustainability-evidence"
    queries = PROJECT / "regression/queries"
    answers = PROJECT / "regression/answers"
    assert competency_questions(graph, queries, answers, [question]) == []

    fixture = Namespace("https://example.org/fuel-sustainability-fixture/")
    query = (queries / f"{question}.rq").read_text(encoding="utf-8")
    graph.set((fixture.exampleProof, fixture.declaredFor, fixture.otherConsignment))
    assert not list(graph.query(query))

    graph.set((fixture.exampleProof, fixture.declaredFor, fixture.exampleConsignment))
    graph.remove((fixture.exampleProof, fixture.basedOnCertificate, fixture.exampleCertificate))
    assert not list(graph.query(query))
