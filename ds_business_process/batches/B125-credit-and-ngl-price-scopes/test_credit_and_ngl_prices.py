"""Verify program, reporting method, delivery assumptions and predecessor boundaries."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions, module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MARKET = PROJECT / "ontology/market-data"
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTION = "q85-credit-and-ngl-price-scopes"
CREDIT_SCOPE = DS["price/opis-lcfs"]
PROPANE_SCOPE = DS["price/propane-mt-belvieu-non-tet"]
CARB = DS["price/carb-lcfs-monthly-transfer-average"]
DEQ = DS["price/oregon-deq-cfp-monthly-transfer-average"]
CALIFORNIA_PROGRAM = DS["price/california-lcfs-credit"]
OREGON_PROGRAM = DS["price/oregon-cfp-credit"]
OREGON_OPIS = DS["price/opis-oregon-cfp-daily-prompt"]
CALIFORNIA_OPIS = DS["price/opis-california-lcfs-daily-prompt"]
NORMAL_BUTANE = DS["price/opis-mont-belvieu-enterprise-normal-butane"]
ISOBUTANE = DS["price/opis-mont-belvieu-enterprise-isobutane"]
NORMAL_BUTANE_PROFILE = DS["quotation-profile/opis-mont-belvieu-enterprise-normal-butane-2026"]


@pytest.fixture()
def graph():
    return Graph().parse(MARKET / "market-data.ttl")


def replay(graph):
    return competency_questions(
        graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [QUESTION],
    )


def assert_no_price_identity(graph):
    prices = (CREDIT_SCOPE, PROPANE_SCOPE, CARB, DEQ, CALIFORNIA_OPIS, OREGON_OPIS,
              NORMAL_BUTANE, ISOBUTANE, CALIFORNIA_PROGRAM, OREGON_PROGRAM)
    predicates = (OWL.sameAs, SKOS.mappingRelation, SKOS.exactMatch, SKOS.closeMatch,
                  SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch,
                  DCTERMS.replaces, DCTERMS.isReplacedBy)
    for term in prices:
        for predicate in predicates:
            assert (term, predicate, None) not in graph
            assert (None, predicate, term) not in graph


def test_credit_and_ngl_prices_have_publisher_specific_scopes(graph):
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes)
    assert conforms, report
    assert replay(graph) == []
    assert_no_price_identity(graph)
    for term in (CREDIT_SCOPE, CARB, DEQ):
        assert not list(graph.subjects(DS.profilePriceDefinition, term))
    assert "excludes zero and near-zero priced transfers" in str(graph.value(DEQ, SKOS.definition, any=False))
    workbook = URIRef("https://www.oregon.gov/deq/ghgp/Documents/CFPCreditTransferActivityReport.xlsx")
    assert (DEQ, DCTERMS.source, workbook) in graph
    assert (workbook, RDF.type, DCTERMS.BibliographicResource) in graph


@pytest.mark.parametrize(("subject", "property_iri", "value"), [
    (DS["quotation-profile/opis-oregon-cfp-daily-prompt-2026"], DS.quotedCommodity, DS["commodity/california-lcfs-credit"]),
    (DS["quotation-profile/propane-mt-belvieu-non-tet-2026"], DS.quotationLocation, DS["region/mont-belvieu-targa-other-non-tet"]),
    (DS["quotation-profile/opis-mont-belvieu-enterprise-normal-butane-2026"], DS.quotedCommodity, DS["commodity/isobutane"]),
    (DS["quotation-profile/opis-mont-belvieu-enterprise-isobutane-2026"], DS.quotationDeliveryTerms, Literal("Prompt within 48 hours.")),
    (NORMAL_BUTANE_PROFILE, DS.quotedSpecification, Literal("Refinery grade butane.")),
    (NORMAL_BUTANE_PROFILE, DS.quotationCurrency, Literal("EUR")),
    (NORMAL_BUTANE_PROFILE, DS.profileMethodologyVersion, Literal("January 2025")),
    (DEQ, SKOS.definition, Literal("The midpoint of the daily high and low bids.", lang="en")),
    (CARB, SKOS.definition, Literal("The monthly average for completed transfers only.", lang="en")),
])
def test_replay_distinguishes_jurisdiction_grade_location_and_method(graph, subject, property_iri, value):
    graph.set((subject, property_iri, value))
    assert replay(graph)


@pytest.mark.parametrize(("subject", "predicate", "obj"), [
    (DEQ, SKOS.exactMatch, OREGON_OPIS),
    (DEQ, DCTERMS.replaces, OREGON_OPIS),
    (URIRef("https://example.org/credit"), DCTERMS.isReplacedBy, CALIFORNIA_PROGRAM),
    (CALIFORNIA_PROGRAM, SKOS.exactMatch, OREGON_PROGRAM),
    (NORMAL_BUTANE, SKOS.broadMatch, ISOBUTANE),
    (URIRef("https://example.org/butane"), OWL.sameAs, NORMAL_BUTANE),
])
def test_refuses_mappings_between_distinct_price_definitions(graph, subject, predicate, obj):
    graph.add((subject, predicate, obj))
    with pytest.raises(AssertionError):
        assert_no_price_identity(graph)


@pytest.mark.parametrize("price", (CARB, DEQ, CREDIT_SCOPE))
@pytest.mark.parametrize("form", ("complete", "location-only", "without-currency", "bare"))
def test_replay_rejects_unexpected_quotation_profiles(graph, price, form):
    example = URIRef("https://example.org/invalid-quotation")
    original = DS["quotation-profile/opis-oregon-cfp-daily-prompt-2026"]
    if form != "bare":
        for predicate, obj in list(graph.predicate_objects(original)):
            graph.add((example, predicate, obj))
    if form == "location-only":
        graph.remove((example, DS.quotationDeliveryTerms, None))
        graph.add((example, DS.quotationLocation, DS["region/mont-belvieu-enterprise-non-tet"]))
    if form == "without-currency":
        graph.remove((example, DS.quotationCurrency, None))
        graph.add((example, DS.currencyNotApplicable, Literal(True)))
    graph.set((example, DS.profilePriceDefinition, price))
    assert replay(graph)


@pytest.mark.parametrize("name", [
    "profilePriceDefinition", "profileMethodologyVersion", "quotedCommodity", "quotedSpecification",
    "quotationLocation", "quotationDeliveryTerms", "quotationCurrency", "currencyNotApplicable", "differentialMarker",
])
def test_shape_checks_an_untyped_subject_of_any_profile_property(graph, name):
    example = URIRef("https://example.org/invalid-quotation")
    graph.add((example, DS[name], CARB))
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, results, report = validate(graph, shacl_graph=shapes)
    assert not conforms, report
    violations = list(results.subjects(SH.focusNode, example))
    assert any(results.value(result, SH.sourceConstraintComponent) == SH.ClassConstraintComponent
               for result in violations)
    assert any(results.value(result, SH.resultPath) == DCTERMS.source for result in violations)


def test_one_source_edition_cannot_reuse_an_assessment_code_for_a_subclass_profile(graph):
    original = DS["quotation-profile/platts-chicago-b100-2026"]
    example = URIRef("https://example.org/duplicate-profile")
    subtype = URIRef("https://example.org/specialised-profile")
    for predicate, value in list(graph.predicate_objects(original)):
        graph.add((example, predicate, value))
    graph.add((subtype, RDFS.subClassOf, DS.MarketQuotationProfile))
    graph.set((example, RDF.type, subtype))
    graph.set((example, DS.profilePriceDefinition, DS["price/platts-chicago-b99"]))
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, results, report = validate(graph, shacl_graph=shapes)
    assert not conforms, report
    messages = {str(results.value(result, SH.resultMessage)) for result in results.subjects(SH.focusNode, original)}
    assert "A publisher methodology edition uses an assessment code for one price definition." in messages


@pytest.fixture()
def frozen():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = verifier["REPO"], verifier["BASELINE"]
    table = verifier["committed_blob"](
        repo, commit, "business_architecture/ontology/market-data/market-prices.csv",
    ).decode()
    archive = verifier["committed_blob"](
        repo, commit, "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl",
    )
    return list(csv.DictReader(table.splitlines(keepends=True))), Graph().parse(data=archive, format="turtle")


def assert_trace(frozen, ledger, graph):
    rows, original = frozen
    with (HERE / "credit-and-ngl-trace.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == [
            "source_row", "row_sha256", "disposition", "target", "public_source", "binding_scope",
        ]
        trace = list(reader)
    assert [int(entry["source_row"]) for entry in trace] == [39, 40, 43, 44]
    by_iri = {row["baseline_iri"]: row for row in ledger}
    assert len(ledger) == len(by_iri)
    dispositions, subset = [], Graph()
    targets = {39: str(CREDIT_SCOPE), 44: str(PROPANE_SCOPE)}
    for entry in trace:
        ordinal = int(entry["source_row"])
        row = rows[ordinal - 1]
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        assert entry["row_sha256"] == sha256(payload).hexdigest()
        legacy = OLD[f"price/{row['slug'].removeprefix('price-')}"]
        disposition = by_iri[str(legacy)]
        assert entry["target"] == disposition["new_iri"] == targets.get(ordinal, "")
        assert entry["disposition"] == disposition["status"] == ("modified" if ordinal in targets else "excluded")
        assert disposition["note"] == entry["binding_scope"] + " DSBP-DEC-0251."
        if ordinal in targets:
            assert (URIRef(entry["target"]), DCTERMS.source, URIRef(entry["public_source"])) in graph
        for triple in original.triples((legacy, None, None)):
            subset.add(triple)
        dispositions.append(disposition)
    assert module_moved(subset, dispositions, graph, [], OLD) == []


def test_four_frozen_price_terms_preserve_the_scope_boundary(frozen, graph):
    ledger = read_map(PROJECT / "migration/market-data-term-map.csv")
    assert_trace(frozen, ledger, graph)
    oregon = next(row for row in ledger if row["baseline_iri"] == str(OLD["price/opis-oregon-cfs"]))
    oregon["new_iri"] = str(OREGON_OPIS)
    with pytest.raises(AssertionError):
        assert_trace(frozen, ledger, graph)
