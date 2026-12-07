"""Check the Market Data vocabulary migration against the frozen release."""

import csv
from io import StringIO
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

from ds_business_process.validation.dsbp_checks import module_moved

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
FROZEN = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
DEPLOYMENT_TERMS = {
    "SeriesEnumeration", "enumerates", "sourceView", "idColumn", "nameColumn", "groupColumn",
    "rowFilter", "priceMasterId",
}
KINDS = {"benchmark-kind/crude-marker", "benchmark-kind/product-benchmark"}
SCHEMES = {"Series", "BenchmarkKind"}
MARKET = PROJECT / "ontology/market-data"
BASELINE_SERIES = "The benchmark series, benchmark prices and market prices the market-data module defines."
CURRENT_SERIES = "The benchmark prices, market prices and price spreads the market-data module defines."
MAPPING_PROPERTIES = (
    OWL.sameAs, OWL.equivalentClass, OWL.equivalentProperty, SKOS.exactMatch, SKOS.closeMatch,
    SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch, SKOS.mappingRelation,
    DCTERMS.replaces, DCTERMS.isReplacedBy,
)


@pytest.fixture(scope="module")
def graphs():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    frozen = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], FROZEN)
    original = Graph().parse(data=frozen, format="turtle")
    working = Graph().parse(MARKET / "market-data.ttl")
    return original, working


def checked_csv(stream, fields):
    reader = csv.DictReader(stream)
    assert reader.fieldnames == fields, "Unexpected CSV header"
    rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows), "Malformed CSV row"
    return rows


@pytest.fixture()
def terms():
    names = {str(OLD[name]) for name in DEPLOYMENT_TERMS | KINDS | SCHEMES}
    with (PROJECT / "migration/market-data-term-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = checked_csv(stream, ["baseline_iri", "new_iri", "status", "note"])
    return [row for row in rows if row["baseline_iri"] in names]


def assert_vocabulary_matches_frozen(original, working, rows):
    selected = DEPLOYMENT_TERMS | KINDS | SCHEMES
    source = Graph()
    for name in selected:
        for statement in original.triples((OLD[name], None, None)):
            source.add(statement)
    assert module_moved(source, rows, working, [], OLD) == []
    by_name = {row["baseline_iri"].removeprefix(str(OLD)): row for row in rows}
    assert {name for name, row in by_name.items() if row["status"] == "excluded"} == DEPLOYMENT_TERMS
    assert {name for name, row in by_name.items() if row["status"] == "retained"} == KINDS, "Benchmark kinds retain their status"
    assert {name for name, row in by_name.items() if row["status"] == "modified"} == SCHEMES, "Both schemes are modified"
    assert all("DSBP-DEC-0240" in row["note"] for row in rows), "Original decision is cited"
    assert all("DSBP-DEC-0243" in by_name[name]["note"] for name in KINDS | SCHEMES), "Scheme decisions are cited"


def test_mapped_vocabulary_resolves_against_frozen_terms(graphs, terms):
    assert_vocabulary_matches_frozen(*graphs, terms)
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    assert_no_deployment_terms(shapes)


def assert_no_deployment_terms(shapes):
    used = {term for triple in shapes for term in triple}
    assert not {namespace[name] for name in DEPLOYMENT_TERMS for namespace in (OLD, DS)} & used


@pytest.mark.parametrize("change", ("missing", "duplicate", "old binding", "new binding", "changed definition"))
def test_broken_vocabulary_fails(graphs, terms, change):
    original, candidate = graphs
    working = Graph() + candidate
    if change == "missing":
        terms.pop()
    elif change == "duplicate":
        terms.append(terms[0])
    elif change in {"old binding", "new binding"}:
        field = OLD.sourceView if change == "old binding" else DS.sourceView
        working.add((DS.Series, field, Literal("example_view")))
    else:
        working.set((DS["benchmark-kind/crude-marker"], SKOS.definition, Literal("Changed definition", lang="en")))
    with pytest.raises(AssertionError):
        assert_vocabulary_matches_frozen(original, working, terms)


def assert_benchmark_kinds(original, working):
    for kind in KINDS:
        baseline_definition = set(original.objects(OLD[kind], SKOS.definition))
        assert len(baseline_definition) == 1
        assert set(working.objects(DS[kind], SKOS.definition)) == baseline_definition
        assert set(working.objects(DS[kind], SKOS.inScheme)) == {DS.BenchmarkKind}, "Benchmark kinds belong to BenchmarkKind only"


def assert_scheme_members(working):
    series_members = set(working.subjects(SKOS.inScheme, DS.Series))
    assert {
        term
        for kind in (DS.Benchmark, DS.BenchmarkSeries, DS.MarketPrice)
        for term in working.subjects(RDF.type, kind)
    } <= series_members, "Published prices are indexed"
    price_types = set(working.transitive_subjects(RDFS.subClassOf, DS.MarketPriceDefinition))
    indexed_prices = {resource for kind in price_types for resource in working.subjects(RDF.type, kind)}
    assert series_members <= indexed_prices, "Series indexes price definitions"
    kind_members = set(working.subjects(SKOS.inScheme, DS.BenchmarkKind))
    assert kind_members == {DS[name] for name in KINDS}, "BenchmarkKind has the approved kinds"
    for scheme, members in ((DS.Series, series_members), (DS.BenchmarkKind, kind_members)):
        assert members
        assert members == set(working.subjects(SKOS.topConceptOf, scheme)), "Top concept links are reciprocal"
        assert all((term, RDF.type, SKOS.Concept) in working for term in members), "Indexed terms are SKOS concepts"


def test_current_schemes_index_their_public_terms(graphs):
    original, working = graphs
    assert_benchmark_kinds(original, working)
    assert_scheme_members(working)


def assert_scheme_literals(original, working):
    assert set(original.objects(OLD.Series, RDFS.label)) == {Literal("market series and prices", lang="en")}
    assert set(original.objects(OLD.Series, SKOS.definition)) == {Literal(BASELINE_SERIES, lang="en")}
    assert set(original.objects(OLD.BenchmarkKind, RDFS.label)) == {Literal("benchmark kind", lang="en")}
    assert set(working.objects(DS.Series, SKOS.definition)) == {Literal(CURRENT_SERIES, lang="en")}
    assert set(working.objects(DS.Series, RDFS.label)) == {Literal("market prices and spreads", lang="en")}
    assert set(working.objects(DS.BenchmarkKind, RDFS.label)) == {Literal("benchmark kinds", lang="en")}
    assert set(working.objects(DS.BenchmarkKind, SKOS.definition)) == set(
        original.objects(OLD.BenchmarkKind, SKOS.definition)
    )


def scheme_inventory(stream):
    fields = ["scheme", "concept", "type"]
    return [tuple(URIRef(row[field]) for field in fields) for row in checked_csv(stream, fields)]


@pytest.fixture()
def inventory():
    with (HERE / "scheme-members.csv").open(newline="", encoding="utf-8") as stream:
        return scheme_inventory(stream)


def assert_scheme_inventory(working, inventory):
    assert len(inventory) == len(set(inventory))
    assert {scheme for scheme, _, _ in inventory} == {DS.Series, DS.BenchmarkKind}, "Inventory lists the two approved schemes"
    for scheme in (DS.Series, DS.BenchmarkKind):
        members = {concept for recorded, concept, _ in inventory if recorded == scheme}
        assert members == set(working.subjects(SKOS.inScheme, scheme))
        assert members == set(working.objects(scheme, SKOS.hasTopConcept))
    for _, concept, kind in inventory:
        assert set(working.objects(concept, RDF.type)) == {SKOS.Concept, kind}


def test_modified_schemes_record_current_labels_definitions_and_members(graphs, inventory):
    original, working = graphs
    assert_scheme_literals(original, working)
    assert_scheme_inventory(working, inventory)


def assert_no_semantic_mapping(working):
    for name in KINDS | SCHEMES:
        term = DS[name]
        for predicate in MAPPING_PROPERTIES:
            assert (term, predicate, None) not in working
            assert (None, predicate, term) not in working


def test_trace_adds_no_semantic_mapping_assertions(graphs):
    assert_no_semantic_mapping(graphs[1])


def test_resists_status_change_even_if_the_term_map_is_structurally_valid(graphs, terms):
    row = next(row for row in terms if row["baseline_iri"] == OLD["benchmark-kind/crude-marker"].toPython())
    row["status"] = "modified"
    with pytest.raises(AssertionError, match="Benchmark kinds retain their status"):
        assert_vocabulary_matches_frozen(*graphs, terms)


def test_refuses_a_deployment_field_in_shapes():
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    shapes.add((DS.Series, DS.sourceView, Literal("example_view")))
    with pytest.raises(AssertionError):
        assert_no_deployment_terms(shapes)


@pytest.mark.parametrize(("term", "predicate", "value"), [
    (DS.Series, RDFS.label, Literal("market series and prices", lang="en")),
    (DS.Series, SKOS.definition, Literal(CURRENT_SERIES)),
    (DS.BenchmarkKind, RDFS.label, Literal("benchmark kind", lang="en")),
    (DS.BenchmarkKind, SKOS.definition, Literal("Alternate definition", lang="en")),
])
def test_refuses_changes_to_recorded_scheme_literals(graphs, term, predicate, value):
    original, working = graphs
    broken = Graph() + working
    broken.set((term, predicate, value))
    with pytest.raises(AssertionError):
        assert_scheme_literals(original, broken)


def test_refuses_a_missing_scheme_inventory_row(graphs, inventory):
    inventory.pop()
    with pytest.raises(AssertionError):
        assert_scheme_inventory(graphs[1], inventory)


@pytest.mark.parametrize("predicate", [DCTERMS.replaces, DCTERMS.isReplacedBy, SKOS.mappingRelation])
def test_refuses_a_mapping_between_reference_iris(graphs, predicate):
    broken = Graph() + graphs[1]
    broken.add((DS.Series, predicate, DS.BenchmarkKind))
    with pytest.raises(AssertionError):
        assert_no_semantic_mapping(broken)


@pytest.mark.parametrize(("body", "message"), [
    ("scheme,concept,wrong\n", "Unexpected CSV header"),
    ("scheme,concept,type\na,b,c,d\n", "Malformed CSV row"),
    ("scheme,concept,type\na,b\n", "Malformed CSV row"),
])
def test_refuses_a_malformed_scheme_inventory_csv(body, message):
    with pytest.raises(AssertionError, match=message):
        scheme_inventory(StringIO(body))


@pytest.mark.parametrize(("changes", "message"), (
    ((("add", DS["price-basis/spot"], SKOS.inScheme, DS.Series),
      ("add", DS["price-basis/spot"], SKOS.topConceptOf, DS.Series)),
     "Series indexes price definitions"),
    ((("remove", DS["price/nyh-ulsd"], SKOS.inScheme, DS.Series),
      ("remove", DS["price/nyh-ulsd"], SKOS.topConceptOf, DS.Series)),
     "Published prices are indexed"),
    ((("add", DS["price-basis/spot"], SKOS.inScheme, DS.BenchmarkKind),
      ("add", DS["price-basis/spot"], SKOS.topConceptOf, DS.BenchmarkKind)),
     "BenchmarkKind has the approved kinds"),
    ((("remove", DS["price/nyh-ulsd"], SKOS.topConceptOf, DS.Series),),
     "Top concept links are reciprocal"),
    ((("remove", DS["price/nyh-ulsd"], RDF.type, SKOS.Concept),),
     "Indexed terms are SKOS concepts"),
))
def test_refuses_incorrect_index_membership(graphs, changes, message):
    broken = Graph() + graphs[1]
    for operation, subject, predicate, value in changes:
        if operation == "add":
            broken.add((subject, predicate, value))
        else:
            broken.remove((subject, predicate, value))
    with pytest.raises(AssertionError, match=message):
        assert_scheme_members(broken)


def test_refuses_a_benchmark_kind_in_a_second_scheme(graphs):
    original, working = graphs
    broken = Graph() + working
    broken.add((DS["benchmark-kind/crude-marker"], SKOS.inScheme, DS.PriceBasis))
    with pytest.raises(AssertionError, match="Benchmark kinds belong to BenchmarkKind only"):
        assert_benchmark_kinds(original, broken)


@pytest.mark.parametrize("defect", ("repeated row", "wrong RDF type", "wrong scheme", "missing forward member"))
def test_refuses_corrupted_scheme_inventory(graphs, inventory, defect):
    candidate = Graph() + graphs[1]
    scheme, concept, kind = inventory[0]
    if defect == "repeated row":
        inventory.append(inventory[0])
    elif defect == "wrong RDF type":
        inventory[0] = (scheme, concept, DS.CrudeDifferential)
    elif defect == "wrong scheme":
        inventory[0] = (DS.PriceBasis, concept, kind)
        with pytest.raises(AssertionError, match="Inventory lists the two approved schemes"):
            assert_scheme_inventory(candidate, inventory)
        return
    else:
        candidate.remove((scheme, SKOS.hasTopConcept, concept))
    with pytest.raises(AssertionError):
        assert_scheme_inventory(candidate, inventory)


@pytest.mark.parametrize("defect", ("wrong scope status", "missing amended decision"))
def test_refuses_scope_status_and_decision_drift(graphs, terms, defect):
    row = next(row for row in terms if row["baseline_iri"] == str(OLD.Series))
    if defect == "wrong scope status":
        row["status"] = "relabeled"
        message = "Both schemes are modified"
    else:
        row["note"] = row["note"].replace("DSBP-DEC-0243", "")
        message = "Scheme decisions are cited"
    with pytest.raises(AssertionError, match=message):
        assert_vocabulary_matches_frozen(*graphs, terms)



def test_refuses_a_deployment_trace_without_the_original_decision(graphs, terms):
    row = next(row for row in terms if row["baseline_iri"] == str(OLD.sourceView))
    row["note"] = row["note"].replace("DSBP-DEC-0240", "")
    with pytest.raises(AssertionError, match="Original decision is cited"):
        assert_vocabulary_matches_frozen(*graphs, terms)
