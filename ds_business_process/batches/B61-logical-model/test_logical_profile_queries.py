"""Check the five Logical Model competency questions on one neutral export."""

import importlib.util
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Dataset, Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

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
    shapes.parse(ontology / "system/system-shapes.ttl")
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


@pytest.mark.parametrize(("question", "positive", "missing_column"), (
    ("q54b-no-business-term", "q54a-logical-attribute-business-terms", "term"),
    ("q55b-not-implemented", "q55a-logical-implementations", "implementation"),
))
def test_missing_logical_links_match_the_unbound_answers(data, question, positive, missing_column):
    graph, _ = data
    queries = PROJECT / "regression/queries"
    assert competency_questions(graph, queries, PROJECT / "regression/answers", [question]) == []

    all_rows = graph.query((queries / f"{positive}.rq").read_text(encoding="utf-8"))
    missing_rows = graph.query((queries / f"{question}.rq").read_text(encoding="utf-8"))
    projected = {tuple(row[str(column)] for column in missing_rows.vars)
                 for row in all_rows if row[missing_column] is None}
    assert set(map(tuple, missing_rows)) == projected


def test_fuel_sustainability_example_links_evidence_to_the_same_consignment():
    ontology = PROJECT / "ontology/logical-model"
    graph = Graph().parse(ontology / "logical-model.ttl")
    graph.parse(HERE / "fixtures/fuel-sustainability-evidence.ttl")
    shapes = Graph().parse(ontology / "logical-model-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    question = "q73-fuel-sustainability-evidence"
    queries = PROJECT / "regression/queries"
    answers = PROJECT / "regression/answers"
    assert competency_questions(graph, queries, answers, [question]) == []

    fixture = Namespace("https://example.org/fuel-sustainability-fixture/")
    query = (queries / f"{question}.rq").read_text(encoding="utf-8")
    expected = set(map(tuple, graph.query(query)))

    cross_consignment = graph + Graph()
    cross_consignment.add((fixture.otherConsignment, RDF.type, fixture.FuelConsignment))
    cross_consignment.set((fixture.exampleProof, fixture.declaredFor, fixture.otherConsignment))
    assert not list(cross_consignment.query(query))
    cross_consignment.add((fixture.exampleProof, fixture.declaredFor, fixture.exampleConsignment))
    assert set(map(tuple, cross_consignment.query(query))) == expected

    missing_certificate = graph + Graph()
    certificate = (fixture.exampleProof, fixture.basedOnCertificate, fixture.exampleCertificate)
    assert certificate in missing_certificate
    missing_certificate.remove(certificate)
    assert not list(missing_certificate.query(query))

    # Give the proof the certificate type and issuer so the identity guard is the only difference.
    self_certificate = graph + Graph()
    self_certificate.add((fixture.exampleProof, RDF.type, fixture.OperatorCertificate))
    self_certificate.add((fixture.exampleProof, fixture.issuedBy, fixture.exampleCertificationBody))
    self_certificate.set((fixture.exampleProof, fixture.basedOnCertificate, fixture.exampleProof))
    assert not list(self_certificate.query(query))
    without_identity_guard = query.replace("  FILTER(!sameTerm(?proof, ?certificate))", "")
    assert without_identity_guard != query
    assert len(list(self_certificate.query(without_identity_guard))) == 1
    self_certificate.add(certificate)
    assert set(map(tuple, self_certificate.query(query))) == expected


def test_fuel_sustainability_example_supplies_core_citation_metadata():
    example = Graph().parse(HERE / "fixtures/fuel-sustainability-evidence.ttl")
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    options = dict(shacl_graph=shapes, use_shapes=[f"{DS}modules/core/shapes/CitedSource"], inference="none")
    conforms, _, report = validate(example, **options)
    assert conforms, report

    source = URIRef("https://eur-lex.europa.eu/eli/reg_impl/2022/996/2025-02-24/eng")
    example.remove((source, DCTERMS.title, None))
    conforms, _, report = validate(example, **options)
    assert not conforms
    assert str(source) in report
