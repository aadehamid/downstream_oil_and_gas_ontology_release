"""Verify migration of every inherited recipe and leg individual."""

import csv
from decimal import Decimal
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, module_terms, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
FROZEN = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
FIXTURE = HERE.parent / "B111-weighted-crack-series/fixtures/regional-weights.ttl"
SERIES_TABLE = "business_architecture/ontology/market-data/series.csv"
BENCHMARK_TABLE = "business_architecture/ontology/market-data/benchmarks.csv"
PUBLIC_SERIES = "B112-predecessor-series-trace/series-trace.csv"
EXAMPLE_NOTE = "Preserve the issuer-specific recipe evidence with the sourced replay. Qualification example {}. DSBP-DEC-0241."
PROTECTED_NOTE = "Company planning or deployed recipe evidence stays in the protected predecessor under DSBP-DEC-0241."
TERM_PREFIXES = (str(OLD["series/"]), str(OLD["leg/"]))
IDENTITY_PREDICATES = (OWL.sameAs, OWL.equivalentClass, OWL.equivalentProperty, SKOS.exactMatch, SKOS.closeMatch)
PUBLIC_PRICE_DEFINITIONS = "B115-predecessor-benchmark-trace/benchmark-trace.csv"


def frozen_graph(verifier):
    content = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], FROZEN)
    return Graph().parse(data=content, format="turtle")


@pytest.fixture(scope="module")
def graphs():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    return frozen_graph(verifier), Graph().parse(PROJECT / "ontology/market-data/market-data.ttl"), Graph().parse(FIXTURE)


def read_fixture_targets(verifier, table, trace):
    content = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], table).decode("utf-8")
    original = list(csv.DictReader(content.splitlines(keepends=True)))
    with (HERE.parent / trace).open(newline="", encoding="utf-8") as stream:
        return {
            original[int(row["source_row"]) - 1]["slug"]: URIRef(row["target"])
            for row in csv.DictReader(stream)
            if row["disposition"] == "reporting-example"
        }


def public_fixture_targets(original, qualification):
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    recipes = read_fixture_targets(verifier, SERIES_TABLE, PUBLIC_SERIES)
    price_definitions = read_fixture_targets(verifier, BENCHMARK_TABLE, PUBLIC_PRICE_DEFINITIONS)
    targets = {}
    for slug, example in recipes.items():
        series = OLD[f"series/{slug}"]
        targets[series] = example
        for leg in original.objects(series, OLD.leg):
            old_benchmark, = original.objects(leg, OLD.benchmark)
            marker = str(old_benchmark).removeprefix(str(OLD["benchmark/"]))
            price = price_definitions[marker]
            fixture_leg, = qualification.subjects(DS.legPriceDefinition, price)
            kind, = original.objects(old_benchmark, OLD.benchmarkKind)
            role = {
                OLD["benchmark-kind/crude-marker"]: DS.crudeLeg,
                OLD["benchmark-kind/product-benchmark"]: DS.productLeg,
            }[kind]
            assert (example, role, fixture_leg) in qualification
            old_barrels, = original.objects(leg, OLD.barrels)
            new_barrels, = qualification.objects(fixture_leg, DS.legBarrels)
            assert Decimal(str(old_barrels)) == Decimal(str(new_barrels))
            targets[leg] = fixture_leg
    return targets


@pytest.fixture()
def rows():
    return [row for row in read_map(PROJECT / "migration/market-data-term-map.csv")
            if row["baseline_iri"].startswith(TERM_PREFIXES)]


def assert_recipe_trace(graphs, rows):
    original, working, qualification = graphs
    terms = {term for term in module_terms(original, OLD) if str(term).startswith(TERM_PREFIXES)}
    assert len(terms) == 43
    baseline_subset = Graph()
    for term in terms:
        for statement in original.triples((term, None, None)):
            baseline_subset.add(statement)
    assert module_moved(baseline_subset, rows, working, [], OLD) == []

    cme = OLD["series/crack-nymex-3-2-1"]
    reference = {cme, *original.objects(cme, OLD.leg)}
    public_examples = public_fixture_targets(original, qualification)
    assert len(public_examples) == len(set(public_examples.values())) == 13
    assert len(reference) == 4 and not reference & public_examples.keys()
    protected = terms - reference - public_examples.keys()
    assert sum(str(term).startswith(str(OLD["series/"])) for term in protected) == 10
    assert sum(str(term).startswith(str(OLD["leg/"])) for term in protected) == 16

    neutral_reference = {DS[str(term).removeprefix(str(OLD))] for term in reference}
    prices = set(qualification.objects(None, DS.legPriceDefinition))
    graph = working + qualification
    for term in neutral_reference | set(public_examples.values()) | prices:
        for predicate in IDENTITY_PREDICATES:
            assert (term, predicate, None) not in graph
            assert (None, predicate, term) not in graph

    shapes = Graph().parse(PROJECT / "ontology/market-data/market-data-shapes.ttl")
    used_iris = {node for triple in (graph + shapes) for node in triple if isinstance(node, URIRef)}
    for row in rows:
        term = URIRef(row["baseline_iri"])
        neutral = DS[str(term).removeprefix(str(OLD))]
        if term in reference:
            assert row["status"] == "modified"
            assert URIRef(row["new_iri"]) == neutral
        else:
            assert row["status"] == "excluded"
            assert term not in used_iris and neutral not in used_iris
            if term in public_examples:
                target = public_examples[term]
                assert row["note"] == EXAMPLE_NOTE.format(target)
                assert (target, RDF.type, None) in qualification
            else:
                assert row["note"] == PROTECTED_NOTE


def test_all_frozen_recipe_terms_have_their_reviewed_dispositions(graphs, rows):
    assert_recipe_trace(graphs, rows)


@pytest.mark.parametrize("defect", ["missing", "bogus", "private target", "wrong public note", "identity"])
def test_broken_recipe_trace_is_refused(graphs, rows, defect):
    original, working, qualification = graphs
    working = Graph() + working
    if defect == "missing":
        rows.pop()
    elif defect == "bogus":
        rows.append({**rows[0], "baseline_iri": str(OLD["series/fictional"])})
    elif defect == "private target":
        row = next(row for row in rows if row["note"] == PROTECTED_NOTE)
        row["note"] += " Qualification example https://example.org/regional-crack-blend/gulf."
    elif defect == "wrong public note":
        row = next(row for row in rows if row["note"].startswith("Preserve the issuer-specific"))
        row["note"] += " Qualification example https://example.org/regional-crack-blend/unrelated."
    else:
        working.add((DS["series/crack-nymex-3-2-1"], OWL.sameAs, DS["series/crack-usgc-lls-3-2-1"]))
    with pytest.raises(AssertionError):
        assert_recipe_trace((original, working, qualification), rows)
