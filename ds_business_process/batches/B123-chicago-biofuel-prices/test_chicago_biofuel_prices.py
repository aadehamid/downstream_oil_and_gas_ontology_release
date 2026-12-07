"""Check publisher quotation terms and the predecessor evidence boundary."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SH, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions, module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MARKET = PROJECT / "ontology/market-data"
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTION = "q83-chicago-biofuel-price-profiles"
BIODIESEL = {
    "argus-chicago-b100", "platts-chicago-b100", "platts-chicago-b99", "opis-chicago-sme",
}
ETHANOL = {"argus-chicago-argo-ethanol-prompt", "opis-chicago-ethanol-prompt"}


@pytest.fixture()
def graph():
    return Graph().parse(MARKET / "market-data.ttl")


def replay(graph):
    return competency_questions(
        graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [QUESTION],
    )


def test_the_six_physical_prices_replay_with_distinct_publisher_terms(graph):
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes)
    assert conforms, report
    assert replay(graph) == []
    assert set(graph.objects(DS["price/argus-chicago-b100"], DS.priceBasis)) == {
        DS["price-basis/derived-fixed-price"],
    }
    for price in BIODIESEL | ETHANOL:
        concept = DS[f"price/{price}"]
        assert set(graph.objects(concept, SKOS.inScheme)) == {DS.Series}
        assert set(graph.objects(concept, RDF.type)) == {SKOS.Concept, DS.MarketPrice}
    assert_no_identity_mappings(graph)


def assert_no_identity_mappings(graph):
    predicates = (OWL.sameAs, SKOS.mappingRelation, SKOS.closeMatch, SKOS.exactMatch,
                  SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch,
                  DCTERMS.replaces, DCTERMS.isReplacedBy)
    for price in BIODIESEL | ETHANOL:
        concept = DS[f"price/{price}"]
        for predicate in predicates:
            assert (concept, predicate, None) not in graph
            assert (None, predicate, concept) not in graph


@pytest.mark.parametrize("predicate", (DCTERMS.replaces, SKOS.broadMatch))
def test_chicago_price_guard_rejects_replacement_or_mapping(graph, predicate):
    graph.add((DS["price/argus-chicago-b100"], predicate, DS["price/platts-chicago-b100"]))
    with pytest.raises(AssertionError):
        assert_no_identity_mappings(graph)


@pytest.mark.parametrize("defect", ("swapped ethanol terms", "wrong B99 symbol", "missing credit conditions", "wrong price source"))
def test_replay_detects_changed_published_terms(graph, defect):
    argus = DS["quotation-profile/argus-chicago-argo-ethanol-prompt-2026"]
    opis = DS["quotation-profile/opis-chicago-ethanol-prompt-2026"]
    if defect == "swapped ethanol terms":
        graph.set((argus, DS.quotationDeliveryTerms, graph.value(opis, DS.quotationDeliveryTerms, any=False)))
    elif defect == "wrong B99 symbol":
        graph.set((DS["quotation-profile/platts-chicago-b99-2026"], DCTERMS.identifier, Literal("BIODD00")))
    elif defect == "missing credit conditions":
        profile = DS["quotation-profile/platts-chicago-b100-2026"]
        graph.set((profile, DS.quotedSpecification, Literal("100% biodiesel meeting ASTM D6751")))
    else:
        graph.set((DS["price/argus-chicago-argo-ethanol-prompt"], DCTERMS.source,
                   URIRef("https://example.org/another-methodology")))
    assert replay(graph)


def test_chicago_query_excludes_another_delivery_region(graph):
    chicago_price = DS["price/platts-chicago-b99"]
    chicago_profile = DS["quotation-profile/platts-chicago-b99-2026"]
    another_price = URIRef("https://example.org/non-chicago-price")
    another_profile = URIRef("https://example.org/non-chicago-profile")
    region = DS["region/usgc"]
    for predicate, obj in list(graph.predicate_objects(chicago_price)):
        graph.add((another_price, predicate, obj))
    for predicate, obj in list(graph.predicate_objects(chicago_profile)):
        graph.add((another_profile, predicate, obj))
    graph.set((another_profile, DS.profilePriceDefinition, another_price))
    graph.set((another_profile, DS.quotationLocation, region))
    graph.set((another_price, DS.region, region))
    assert replay(graph) == []


@pytest.mark.parametrize("variant", ("foreign source", "bare profile", "different location", "no currency"))
def test_chicago_query_detects_an_extra_profile_even_when_its_fields_differ(graph, variant):
    original = DS["quotation-profile/platts-chicago-b99-2026"]
    profile = URIRef("https://example.org/extra-chicago-profile")
    if variant != "bare profile":
        for predicate, value in list(graph.predicate_objects(original)):
            graph.add((profile, predicate, value))
    graph.set((profile, DS.profilePriceDefinition, DS["price/platts-chicago-b99"]))
    if variant == "foreign source":
        graph.set((profile, DCTERMS.source, URIRef("https://example.org/unrelated-methodology")))
    elif variant == "different location":
        graph.set((profile, DS.quotationLocation, DS["region/usgc"]))
    elif variant == "no currency":
        graph.remove((profile, DS.quotationCurrency, None))
        graph.add((profile, DS.currencyNotApplicable, Literal(True)))
    assert any("0 missing, 1 not expected" in problem for problem in replay(graph))


def test_one_profile_cannot_carry_two_publisher_assessment_codes(graph):
    profile = DS["quotation-profile/platts-chicago-b99-2026"]
    graph.add((profile, DCTERMS.identifier, Literal("BIODD00")))
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    assert not validate(graph, shacl_graph=shapes)[0]


def test_profile_code_cannot_name_two_prices_in_one_methodology(graph):
    source = DS["quotation-profile/platts-chicago-b99-2026"]
    other = DS["quotation-profile/platts-chicago-b100-2026"]
    assert graph.value(source, DCTERMS.source, any=False) == graph.value(other, DCTERMS.source, any=False)
    assert graph.value(source, DS.profileMethodologyVersion, any=False) == graph.value(
        other, DS.profileMethodologyVersion, any=False,
    )
    graph.set((other, DCTERMS.identifier, graph.value(source, DCTERMS.identifier, any=False)))
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, report, _ = validate(graph, shacl_graph=shapes)
    assert not conforms
    assert any("uses an assessment code for one price definition" in str(message)
               for message in report.objects(None, SH.resultMessage))


def test_profile_code_is_a_single_token(graph):
    profile = DS["quotation-profile/platts-chicago-b99-2026"]
    graph.set((profile, DCTERMS.identifier, Literal("two tokens")))
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, report, _ = validate(graph, shacl_graph=shapes)
    assert not conforms
    assert any(
        (result, SH.sourceConstraintComponent, SH.PatternConstraintComponent) in report
        for result in report.subjects(SH.focusNode, profile)
    )


def test_frozen_chicago_shorthand_terms_remain_in_the_company_layer(graph):
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = verifier["REPO"], verifier["BASELINE"]
    table_path = "business_architecture/ontology/market-data/market-prices.csv"
    table = verifier["committed_blob"](repo, commit, table_path).decode()
    frozen_rows = list(csv.DictReader(table.splitlines(keepends=True)))
    with (HERE / "chicago-price-trace.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["source_row", "row_sha256", "public_analogues", "public_sources", "binding_gap"]
        trace = list(reader)
    assert all(None not in row and None not in row.values() for row in trace)
    selected = {
        ordinal: row
        for ordinal, row in enumerate(frozen_rows, 1)
        if row["slug"] in {"price-chi-biodiesel", "price-chi-ethanol"}
    }
    assert list(selected) == [int(row["source_row"]) for row in trace] == [33, 36]
    archive = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
    original = Graph().parse(data=verifier["committed_blob"](repo, commit, archive), format="turtle")
    ledger = read_map(PROJECT / "migration/market-data-term-map.csv")
    by_iri = {row["baseline_iri"]: row for row in ledger}
    source = Graph()
    dispositions = []
    for trace_row in trace:
        ordinal = int(trace_row["source_row"])
        row = selected[ordinal]
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        assert trace_row["row_sha256"] == sha256(payload).hexdigest()
        names = BIODIESEL if ordinal == 33 else ETHANOL
        assert trace_row["public_analogues"].split() == sorted(str(DS[f"price/{name}"]) for name in names)
        old = OLD[f"price/{row['slug'].removeprefix('price-')}"]
        for triple in original.triples((old, None, None)):
            source.add(triple)
        disposition = by_iri[str(old)]
        assert disposition["status"] == "excluded" and not disposition["new_iri"]
        assert disposition["note"] == (
            "Retains the exact report binding in the protected predecessor. "
            f"{trace_row['binding_gap']} See B123 under DSBP-DEC-0249."
        )
        assert set(trace_row["public_sources"].split()) == {
            str(url)
            for analogue in trace_row["public_analogues"].split()
            for url in graph.objects(URIRef(analogue), DCTERMS.source)
        }
        dispositions.append(disposition)
    assert module_moved(source, dispositions, graph, [], OLD) == []
