"""Exercise the recovered observation shape against the working market graph."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, XSD

PROJECT = Path(__file__).resolve().parents[2]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
OBSERVATION = URIRef("https://example.org/market-data-fixture/observation")


def test_market_observation_requires_assessment_time_and_methodology_version():
    ontology = PROJECT / "ontology"
    graph = Graph()
    for module in ("core", "kpi", "market-data"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "market-data/market-data-shapes.ttl")
    graph.add((OBSERVATION, RDF.type, DS.MarketObservation))
    graph.add((OBSERVATION, DS.observationOf, DS["price/nyh-ulsd"]))
    graph.add((OBSERVATION, DS.assessedFor, Literal("2026-09-15T15:00:00-04:00", datatype=XSD.dateTime)))
    graph.add((OBSERVATION, DS.priceUnit, Literal("US dollars per gallon")))
    graph.add((OBSERVATION, DCTERMS.source,
               URIRef("https://www.argusmedia.com/-/media/Files/methodology/argus-us-products.ashx")))
    graph.add((OBSERVATION, DS.methodologyVersion, Literal("October 2025")))
    assert validate(graph, shacl_graph=shapes, inference="none")[0]

    for field in (DS.assessedFor, DS.methodologyVersion):
        missing = graph + Graph()
        missing.remove((OBSERVATION, field, None))
        assert not validate(missing, shacl_graph=shapes, inference="none")[0]
    graph.add((OBSERVATION, DS.priceValue, Literal("1.23", datatype=XSD.decimal)))
    assert not validate(graph, shacl_graph=shapes, inference="none")[0]
