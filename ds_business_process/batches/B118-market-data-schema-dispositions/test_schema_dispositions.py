"""Check the final schema group against the frozen and current RDF."""

import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDFS, SKOS

from ds_business_process.validation.dsbp_checks import module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
ARCHIVE = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
MARKET = PROJECT / "ontology/market-data"
DEFINITION_REVIEW = HERE.parent / "B264-reference-class-definitions/definitions.json"
MARKET_PRICE_DEFINITION, = (
    row["approved_wording"]
    for row in json.loads(DEFINITION_REVIEW.read_text(encoding="utf-8"))
    if row["class"] == str(DS.MarketPrice)
)
MODIFIED = {
    "Benchmark": "A market price that the industry uses as a reference, or marker, for pricing other crude streams or products, or as a leg of a price spread.",
    "BenchmarkSeries": "A price spread between a basket of refined-product prices and a crude price, in a stated ratio of barrels, used across the industry as a market indicator of refining margin; it is not a realized margin. Two crack spreads with the same name and different legs or ratios are different spreads.",
    "MarketPrice": MARKET_PRICE_DEFINITION,
    "MarketRegions": "Locations used to identify where a commodity price applies, as specified by a publisher, contract, law or statistical series.",
    "benchmarkKind": "Whether the benchmark is a crude marker or a refined-product benchmark.",
    "priceOf": "The measure of the kpi module that presents this market price.",
    "region": "The delivery or transfer location specified by the method that defines a quoted price.",
    "seriesOf": "The measure of the kpi module that this crack spread is one published form of.",
}
EXCLUDED = {"RefiningRegions", "benchmark-kind/compliance-cost", "blendOf", "excludesRINCost", "legsUnstated", "reportedAs"}
IDENTITY = (OWL.sameAs, OWL.equivalentClass, OWL.equivalentProperty, SKOS.exactMatch, SKOS.closeMatch)


@pytest.fixture(scope="module")
def graphs():
    verifier = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    archive = verifier["committed_blob"](verifier["REPO"], verifier["BASELINE"], ARCHIVE)
    return (Graph().parse(data=archive, format="turtle"), Graph().parse(MARKET / "market-data.ttl"),
            Graph().parse(MARKET / "market-data-shapes.ttl"))


@pytest.fixture()
def rows():
    selected = {str(OLD[name]) for name in MODIFIED.keys() | EXCLUDED}
    return [row for row in read_map(PROJECT / "migration/market-data-term-map.csv") if row["baseline_iri"] in selected]


def assert_schema_trace(graphs, rows):
    original, working, shapes = graphs
    source = Graph()
    for name in MODIFIED.keys() | EXCLUDED:
        for statement in original.triples((OLD[name], None, None)):
            source.add(statement)
    assert module_moved(source, rows, working, [], OLD) == []
    assert {row["baseline_iri"] for row in rows if row["status"] == "modified"} == {
        str(OLD[name]) for name in MODIFIED
    }
    assert {row["baseline_iri"] for row in rows if row["status"] == "excluded"} == {
        str(OLD[name]) for name in EXCLUDED
    }
    shape_terms = {node for statement in shapes for node in statement}
    assert not shape_terms & {ns[name] for ns in (OLD, DS) for name in EXCLUDED}
    for term, definition in MODIFIED.items():
        assert set(working.objects(DS[term], SKOS.definition)) == {Literal(definition, lang="en")}
        assert set(original.objects(OLD[term], SKOS.definition)) != set(working.objects(DS[term], SKOS.definition))
        for relation in IDENTITY:
            assert (DS[term], relation, None) not in working
            assert (None, relation, DS[term]) not in working
    assert set(working.objects(DS.benchmarkKind, RDFS.domain)) == {DS.Benchmark}
    assert set(working.objects(DS.seriesOf, RDFS.domain)) == {DS.BenchmarkSeries}
    for prop in (DS.priceOf, DS.seriesOf):
        assert set(working.objects(prop, RDFS.range)) == {DS.MeasureDefinition}
    for prop in (DS.benchmarkKind, DS.region):
        assert set(working.objects(prop, RDFS.range)) == {SKOS.Concept}
    assert all("DSBP-DEC-0244" in row["note"] for row in rows)


def test_schema_dispositions_match_the_public_scope(graphs, rows):
    assert_schema_trace(graphs, rows)


@pytest.mark.parametrize("defect", ["missing row", "old scope", "retired term in shapes", "scope equivalence"])
def test_schema_dispositions_reject_a_broken_copy(graphs, rows, defect):
    original, reference, reference_shapes = graphs
    working, shapes = Graph() + reference, Graph() + reference_shapes
    if defect == "missing row":
        rows.pop()
    elif defect == "old scope":
        definition, = original.objects(OLD.region, SKOS.definition)
        working.set((DS.region, SKOS.definition, definition))
    elif defect == "retired term in shapes":
        shapes.add((URIRef("https://example.org/shape"), RDFS.seeAlso, DS.reportedAs))
    else:
        working.add((DS.BenchmarkSeries, OWL.equivalentClass, DS.CrackSpreadSeries))
    with pytest.raises(AssertionError):
        assert_schema_trace((original, working, shapes), rows)
