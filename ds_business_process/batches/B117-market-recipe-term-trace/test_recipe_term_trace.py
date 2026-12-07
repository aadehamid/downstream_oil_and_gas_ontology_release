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


def test_all_frozen_recipe_terms_have_their_reviewed_dispositions(graphs):
    original, working, qualification = graphs
    terms = {term for term in module_terms(original, OLD)
             if str(term).startswith((str(OLD["series/"]), str(OLD["leg/"])))}
    assert len(terms) == 43
    names = set(map(str, terms))
    ledger = read_map(PROJECT / "migration/market-data-term-map.csv")
    rows = [row for row in ledger if row["baseline_iri"] in names]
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

    graph = working + qualification
    used_iris = {node for triple in graph for node in triple if isinstance(node, URIRef)}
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
                assert f"Qualification example {target}." in row["note"]
                assert (target, RDF.type, None) in qualification
                assert not any((target, relation, None) in graph or (None, relation, target) in graph
                               for relation in (OWL.sameAs, SKOS.exactMatch))
            else:
                assert "protected predecessor" in row["note"]
