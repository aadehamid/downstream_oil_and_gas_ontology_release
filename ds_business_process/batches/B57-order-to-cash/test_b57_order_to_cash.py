"""Definition checks for the Order to Cash public-evidence rewrite."""
import csv
import importlib.util
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
MODULE = DSBP_ROOT / "ontology" / "value-stream" / "value-stream.ttl"
NS = "https://w3id.org/ds-bp/ontology/"

# These expectations are taken from the domain decision, independently of the build inputs.
ORDER_AND_FULFILMENT = [
    (
        "capability/otc-order-management",
        "Ability to capture and validate customer orders, manage changes and commercial release, coordinate "
        "fulfilment, track order status and forecasts, and manage returns when the applicable terms allow them.",
    ),
    (
        "stage/otc-order-fulfilment",
        "Manage customer orders from capture and acceptance through commercial release and coordination of "
        "fulfilment, including order changes, order status and forecasts, and any returns the terms provide for. "
        "The sequence describes the stream's arrangement. The applicable agreement and the seller's controls "
        "determine what applies to each order.",
    ),
    (
        "value-stream-process/otc-capture-validate-order",
        "Record a buyer's order and check whether it can be accepted under the applicable terms and controls.",
    ),
    (
        "value-stream-process/otc-allocate-release-order",
        "Apply any allocation that the applicable agreement or allocation program places on the order, and "
        "commercially release the quantities the seller will fulfil.",
    ),
    (
        "value-stream-process/otc-change-cancel-order",
        "Act on a buyer's request to change or cancel an existing order under the applicable agreement.",
    ),
    (
        "value-stream-process/otc-manage-fulfillment",
        "Coordinate fulfilment of accepted orders, and use despatch and receipt information to reconcile ordered, "
        "despatched and received quantities and identify shortages and rejected quantities. "
        "Physical execution belongs to its accountable processes.",
    ),
    (
        "value-stream-process/otc-manage-returns",
        "Where the sale terms allow returns, review requests, determine whether a return is authorized and "
        "coordinate the authorized return.",
    ),
    (
        "value-stream-process/otc-track-forecast-order",
        "Track order status, and maintain forecast quantities and timing for expected orders separately from "
        "firm ordered quantities and dates.",
    ),
]


MASTER_DATA_MANAGEMENT = [
    (
        "stage/otc-master-data",
        "Maintain the customer, price and discount, product, and tax reference data used in Order to Cash, and "
        "maintain the definitions of the workflows that support its transactions.",
    ),
    (
        "capability/otc-master-data-management",
        "Ability to maintain the reference data and workflow definitions used to carry out Order to Cash transactions.",
    ),
    (
        "value-stream-process/otc-maintain-customer-master",
        "Create and update customer reference records that identify the customer and describe the party information "
        "used in commercial transactions.",
    ),
    (
        "value-stream-process/otc-maintain-price-discount-master",
        "Maintain the reference prices and discounts offered for products and the standing conditions under which "
        "they apply.",
    ),
    (
        "value-stream-process/otc-maintain-product-master",
        "Create and maintain the reference data used to identify and describe the products offered to customers.",
    ),
    (
        "value-stream-process/otc-maintain-tax-master",
        "Maintain the tax types, categories, rates and exemptions held as reference data for Order to Cash transactions.",
    ),
    (
        "value-stream-process/otc-maintain-workflows",
        "Maintain the definitions of the workflows that support Order to Cash transactions, including their activities, "
        "sequence and branching points.",
    ),
]

DEFINITIONS = ORDER_AND_FULFILMENT + MASTER_DATA_MANAGEMENT


@pytest.fixture(scope="module")
def module():
    return Graph().parse(MODULE, format="turtle")


@pytest.mark.parametrize(("term", "definition"), DEFINITIONS)
def test_definition_matches_the_domain_decision(module, term, definition):
    assert set(module.objects(URIRef(NS + term), SKOS.definition)) == {Literal(definition, lang="en")}


@pytest.fixture(scope="module")
def builder():
    spec = importlib.util.spec_from_file_location("b57_build_candidate", HERE / "build_candidate.py")
    candidate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    return candidate


@pytest.fixture(scope="module")
def baseline(builder):
    return Graph().parse(data=builder.b34.build()["module"], format="turtle")


def test_only_rewritten_annotations_and_public_records_change(module, baseline):
    terms = {URIRef(NS + term) for term, _ in DEFINITIONS}
    annotations = {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
    old, new = set(baseline), set(module)
    assert {subject for subject, predicate, _ in old - new if predicate == SKOS.definition} == terms
    assert all(subject in terms and predicate == SKOS.definition for subject, predicate, _ in old - new)
    source_records = set(module.subjects(RDF.type, DCTERMS.BibliographicResource))
    new_records = source_records - set(baseline.subjects(RDF.type, DCTERMS.BibliographicResource))
    assert all(
        (subject in terms and predicate in annotations) or subject in new_records
        for subject, predicate, _ in new - old
    )
    assert new_records.isdisjoint(baseline.subjects())


def test_the_rewritten_terms_have_complete_public_provenance(module, baseline, builder):
    d = builder.b34.d
    core = d.load(d.WORKING_CORE)
    for term, _ in DEFINITIONS:
        sources = set(module.objects(URIRef(NS + term), DCTERMS.source))
        assert sources
        assert all("apqc" not in str(source).lower() for source in sources)
    assert d.evidence(baseline, module, [], records=module + core) == []


def test_only_rewritten_terms_change_map_disposition(builder):
    expected = {NS + term for term, _ in DEFINITIONS}
    order_and_fulfilment = {term for term, _ in ORDER_AND_FULFILMENT}
    inherited = list(csv.DictReader(builder.b34.build()["map"].splitlines()))
    with builder.OUT["map"].open(newline="", encoding="utf-8") as source:
        current = list(csv.DictReader(source))
    assert [(r["baseline_iri"], r["new_iri"]) for r in current] == [
        (r["baseline_iri"], r["new_iri"]) for r in inherited
    ]
    for before, after in zip(inherited, current, strict=True):
        if after["new_iri"] in expected:
            assert after["status"] == "modified"
            decision = "DSBP-DEC-0137" if after["new_iri"][len(NS):] in order_and_fulfilment else "DSBP-DEC-0138"
            assert decision in after["note"]
        else:
            assert after == before


def test_q10_answers_are_unchanged(module, builder):
    d = builder.b34.d
    graph = module + d.load(d.WORKING_CORE)
    regression = DSBP_ROOT / "regression"
    assert d.competency_questions(
        graph, regression / "queries", regression / "answers", list(builder.b34.QUERIES)
    ) == []


def test_the_written_module_and_manifest_match_a_fresh_build(builder):
    output = builder.build()
    for key, path in builder.OUT.items():
        assert path.read_bytes() == output[key].encode("utf-8")
