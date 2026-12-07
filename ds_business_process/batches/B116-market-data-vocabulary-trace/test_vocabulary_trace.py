"""Check the Market Data vocabulary migration against the frozen release."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace
from rdflib.namespace import RDF, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, read_map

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


@pytest.fixture(scope="module")
def graphs():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    frozen = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], FROZEN)
    original = Graph().parse(data=frozen, format="turtle")
    working = Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")
    return original, working


def test_mapped_vocabulary_resolves_against_frozen_terms(graphs):
    original, working = graphs
    selected = DEPLOYMENT_TERMS | KINDS | SCHEMES
    baseline_iris = {str(OLD[name]) for name in selected}
    rows = [row for row in read_map(PROJECT / "migration/market-data-term-map.csv")
            if row["baseline_iri"] in baseline_iris]
    source = Graph()
    for name in selected:
        for statement in original.triples((OLD[name], None, None)):
            source.add(statement)
    assert module_moved(source, rows, working, [], OLD) == []
    by_name = {row["baseline_iri"].removeprefix(str(OLD)): row for row in rows}
    assert {name for name, row in by_name.items() if row["status"] == "excluded"} == DEPLOYMENT_TERMS
    assert {name for name, row in by_name.items() if row["status"] == "retained"} == KINDS
    assert {name for name, row in by_name.items() if row["status"] == "modified"} == SCHEMES


def test_two_benchmark_kinds_keep_their_definitions_and_scheme(graphs):
    original, working = graphs
    for kind in KINDS:
        baseline_definition = set(original.objects(OLD[kind], SKOS.definition))
        assert len(baseline_definition) == 1
        assert set(working.objects(DS[kind], SKOS.definition)) == baseline_definition
        assert set(working.objects(DS[kind], SKOS.inScheme)) == {DS.BenchmarkKind}


def test_current_schemes_index_their_public_terms(graphs):
    _, working = graphs
    series_members = set(working.subjects(SKOS.inScheme, DS.Series))
    assert series_members == {
        term
        for kind in (DS.Benchmark, DS.BenchmarkSeries, DS.MarketPrice)
        for term in working.subjects(RDF.type, kind)
    }
    kind_members = set(working.subjects(SKOS.inScheme, DS.BenchmarkKind))
    assert kind_members == {DS[name] for name in KINDS}
    for scheme, members in ((DS.Series, series_members), (DS.BenchmarkKind, kind_members)):
        assert members
        assert members == set(working.subjects(SKOS.topConceptOf, scheme))
        assert all((term, RDF.type, SKOS.Concept) in working for term in members)
