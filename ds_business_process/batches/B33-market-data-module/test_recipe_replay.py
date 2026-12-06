"""Replay published recipe identity and concept retrieval against the current graph."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import re

import pytest
from pyshacl import validate

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SH, SKOS, XSD

from ds_business_process.validation.dsbp_checks import (
    competency_questions,
    module_questions,
    read_map,
    sources_moved,
    terms_moved,
)

PROJECT = Path(__file__).resolve().parents[2]
REGRESSION = PROJECT / "regression"
MODULE = PROJECT / "ontology/market-data/market-data.ttl"
SHAPES = MODULE.with_name("market-data-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
POSITIONS = "q31b-same-ratio-different-series"
QUERIES = ["q31a-series-of-one-measure", POSITIONS, "q34a-quantified-market-concepts"]
NYMEX = DS["series/crack-nymex-3-2-1"]
GULF = DS["series/crack-usgc-lls-3-2-1"]


def market_graph():
    return Graph().parse(MODULE)


def assert_conforms(graph):
    conforms, _, report = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert conforms, report


def changed_positions(graph):
    assert_conforms(graph)
    question = (REGRESSION / "queries" / f"{POSITIONS}.rq").read_text()
    rows = list(graph.query(question))
    assert all((row.seriesA, row.seriesB) == (NYMEX, GULF) for row in rows)
    return [int(row.position) for row in rows]


def test_saved_recipe_competency_answers():
    cases = json.loads((REGRESSION / "cases.json").read_bytes())
    registered = module_questions(MODULE)
    assert registered == sorted(QUERIES)
    assert cases["market-recipes"]["queries"] == QUERIES
    assert cases["market-issuance"]["queries"] == ["q74-issued-assessment-at-cutoff"]
    assert cases["market-issuance"]["fixtures"]
    graph = market_graph()
    assert_conforms(graph)
    assert competency_questions(graph, REGRESSION / "queries", REGRESSION / "answers", registered) == []


def test_pair_comparison_uses_common_measure_and_exact_ratio():
    graph = market_graph()
    assert changed_positions(graph) == [1, 2, 3]
    measure = graph.value(GULF, DS.seriesOf)
    graph.set((GULF, DS.seriesOf, URIRef("urn:example:different-measure")))
    assert changed_positions(graph) == []
    graph.set((GULF, DS.seriesOf, measure))
    graph.set((GULF, DS.recipeRatio, Literal("6:4:2", datatype=XSD.string)))
    for leg in graph.objects(GULF, DS.leg):
        barrels = int(graph.value(leg, DS.barrels))
        graph.set((leg, DS.barrels, Literal(barrels * 2)))
    assert changed_positions(graph) == []


def test_pair_comparison_identifies_reordered_benchmarks_at_their_positions():
    graph = market_graph()
    left = {int(graph.value(leg, DS.recipeLegPosition)): leg for leg in graph.objects(NYMEX, DS.leg)}
    right = {int(graph.value(leg, DS.recipeLegPosition)): leg for leg in graph.objects(GULF, DS.leg)}
    for position in (1, 2, 3):
        graph.set((right[position], DS.benchmark, graph.value(left[position], DS.benchmark)))
    assert changed_positions(graph) == []

    gasoline = graph.value(right[2], DS.benchmark)
    distillate = graph.value(right[3], DS.benchmark)
    graph.set((right[2], DS.benchmark, distillate))
    graph.set((right[3], DS.benchmark, gasoline))
    assert changed_positions(graph) == [2, 3]



@pytest.mark.parametrize("property_iri", [DS.benchmark, DS.barrels, DS.recipeLegPosition])
def test_incomplete_recipe_reports_the_missing_position_or_leg_value(property_iri):
    graph = market_graph()
    leg = next(leg for leg in graph.objects(GULF, DS.leg)
               if int(graph.value(leg, DS.recipeLegPosition)) == 2)
    graph.remove((leg, property_iri, None))
    conforms, report, _ = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert not conforms
    if property_iri == DS.recipeLegPosition:
        focus, component = GULF, SH.SPARQLConstraintComponent
    else:
        focus, component = leg, SH.MinCountConstraintComponent
    assert any((result, SH.sourceConstraintComponent, component) in report
               for result in report.subjects(SH.focusNode, focus))


@pytest.fixture(scope="module")
def frozen_market():
    predecessor = PROJECT.parent / "business_architecture/ontology"
    graph = predecessor / "releases/market-data/1.1.0/market-data.ttl"
    with graph.with_name("manifest.json").open(encoding="utf-8") as manifest:
        assert sha256(graph.read_bytes()).hexdigest() == json.load(manifest)["files"][graph.name]
    roster = (predecessor / "market-data/sources.csv").read_bytes()
    assert sha256(roster).hexdigest() == "610178986f7e925e3089e2a89073c886ec11b875912c71efab712d2959ef0b41"
    return Graph().parse(graph), list(csv.DictReader(roster.decode().splitlines()))


def assert_source_identity(rows, roster):
    expected = {}
    for source in roster:
        public = re.search(r"https://www\.cmegroup\.com/[^,\s]+", source["title"])
        expected["https://w3id.org/mpc/ontology/source/" + source["slug"]] = (
            (public.group(), "retained") if public else ("", "excluded")
        )
    assert len(rows) == len(expected)
    assert {row["baseline_iri"]: (row["new_iri"], row["status"]) for row in rows} == expected


def test_market_source_map_covers_the_frozen_source_roster(frozen_market):
    old_graph, roster = frozen_market
    rows = read_map(PROJECT / "migration/market-data-source-map.csv")
    assert_source_identity(rows, roster)
    graph = market_graph()
    assert sources_moved(old_graph, rows, graph) == []
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as source_file:
        registered_urls = {row["address"] for row in csv.DictReader(source_file)}
    assert {row["new_iri"] for row in rows if row["new_iri"]} <= registered_urls


@pytest.mark.parametrize("corruption", ("swap", "unrelated", "exclude public", "retain private"))
def test_market_source_crosswalk_rejects_an_incorrect_replacement(frozen_market, corruption):
    _, roster = frozen_market
    rows = read_map(PROJECT / "migration/market-data-source-map.csv")
    public = [row for row in rows if row["status"] == "retained"]
    if corruption == "swap":
        public[0]["new_iri"], public[1]["new_iri"] = public[1]["new_iri"], public[0]["new_iri"]
    elif corruption == "unrelated":
        public[0]["new_iri"] = "https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp"
    elif corruption == "exclude public":
        public[0].update(status="excluded", new_iri="")
    else:
        private = next(row for row in rows if row["status"] == "excluded")
        private.update(status="retained", new_iri="https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp")
    with pytest.raises(AssertionError):
        assert_source_identity(rows, roster)


def test_owned_market_bibliography_matches_the_source_register():
    graph = market_graph()
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as source_file:
        register = {row["address"]: row for row in csv.DictReader(source_file)}
    used = set(graph.objects(None, DCTERMS.source))
    assert used
    assert {str(source) for source in used} <= register.keys()
    fields = {"title": DCTERMS.title, "publisher": DCTERMS.publisher, "version": DCTERMS.hasVersion,
              "issued": DCTERMS.issued, "access_date": DS.accessDate}
    for subject in graph.subjects(RDF.type, DCTERMS.BibliographicResource):
        assert subject in used
        row = register[str(subject)]
        for field, predicate in fields.items():
            expected = {row[field]} if row[field] else set()
            assert {str(value) for value in graph.objects(subject, predicate)} == expected, (subject, field)


def test_market_term_dispositions_match_the_candidate_for_reviewed_rows(frozen_market):
    baseline, _ = frozen_market
    namespace = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
    rows = read_map(PROJECT / "migration/market-data-term-map.csv")
    reviewed = Graph()
    for row in rows:
        for triple in baseline.triples((URIRef(row["baseline_iri"]), None, None)):
            reviewed.add(triple)
    assert terms_moved(reviewed, rows, market_graph(), namespace) == []


def test_mont_belvieu_propane_definitions_keep_the_published_locations_distinct():
    graph = market_graph()
    eia = DS["price/propane-mt-belvieu-eia-fob"]
    locations = {
        "non-tet": "enterprise-non-tet",
        "tet": "energy-transfer-tet",
        "other-non-tet": "targa-other-non-tet",
    }
    source = URIRef("https://www.opis.com/wp-content/uploads/2026/08/OPIS-North-America-NGL-Market-Methodology.pdf")
    for price, site in locations.items():
        definition = DS[f"price/propane-mt-belvieu-{price}"]
        location = DS[f"region/mont-belvieu-{site}"]
        assert (definition, RDF.type, DS.MarketPrice) in graph
        assert set(graph.objects(definition, DS.region)) == {location}
        assert (definition, DCTERMS.source, source) in graph
        assert (location, SKOS.broader, DS["region/mont-belvieu"]) in graph
    assert set(graph.objects(eia, DS.region)) == {DS["region/mont-belvieu"]}
    assert (eia, DCTERMS.source, source) not in graph


@pytest.mark.parametrize(("child", "parent"), [
    ("price-basis/spot", "region/mont-belvieu"),
    ("region/mont-belvieu-enterprise-non-tet", "price-basis/spot"),
])
def test_a_broader_pricing_location_stays_inside_the_location_scheme(child, parent):
    graph = market_graph()
    graph.set((DS[child], SKOS.broader, DS[parent]))
    conforms, _, report = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert not conforms
    assert "Only a pricing location can name a broader pricing location" in report


@pytest.mark.parametrize(("price", "region"), [
    ("benchmark/chicago-cbob", "chicago"),
    ("benchmark/chicago-ulsd", "chicago"),
    ("price/chi-cbob-wolvy-cash", "chicago-wolverine"),
    ("price/chi-ulsd-wolvy-cash", "chicago-wolverine"),
    ("price/group-3-ulsd-cash", "group-3"),
    ("price/group-3-suboctane-cash", "group-3"),
    ("benchmark/usgc-cbob", "usgc"),
    ("benchmark/usgc-colonial-cbob", "usgc-colonial-pasadena"),
])
def test_cash_assessments_keep_their_published_location(price, region):
    graph = market_graph()
    definition = DS[price]
    assert set(graph.objects(definition, DS.priceBasis)) == {DS["price-basis/physical-assessment"]}
    assert set(graph.objects(definition, DS.region)) == {DS[f"region/{region}"]}
    assert (definition, RDF.type, DS.SimplePriceDifferential) not in graph
