"""Check that the reference distinguishes requests, schedules and conditional capacity decisions."""

import csv
from pathlib import Path

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SHIPPER = DS["process/DSBP-P-000105"]
CARRIER = DS["process/DSBP-P-000692"]
CARRIER_GROUP = DS["process/DSBP-P-000690"]
DOE = URIRef("https://www.energy.gov/sites/default/files/2023-08/Pipeline%20Backgrounder_FINAL_508.pdf")


@pytest.fixture(scope="module")
def core():
    return Graph().parse(PROJECT / "ontology/core/core.ttl")


def test_nomination_record_passes_from_shipper_to_carrier(core):
    shipper_output = str(core.value(SHIPPER, DS.primaryOutputFlow, any=False))
    carrier_output = str(core.value(CARRIER, DS.primaryOutputFlow, any=False))
    assert shipper_output.startswith("Submitted shipment nominations")
    assert (CARRIER, DS.keyInputFlow, Literal("shipper shipment nominations", lang="en")) in core
    assert carrier_output.startswith("Carrier-issued movement schedule")
    assert "where applicable, a separate capacity" in carrier_output
    assert (SHIPPER, DS.keyInputFlow, Literal("carrier-issued movement schedule", lang="en")) in core
    assert (SHIPPER, DS.keyInputFlow,
            Literal("carrier confirmation of allocated capacity, where applicable", lang="en")) in core
    assert (CARRIER, SKOS.broader, CARRIER_GROUP) in core
    assert core.value(CARRIER_GROUP, DS.primaryOutputFlow) is None
    assert "applicable nomination and scheduling period" in str(core.value(CARRIER, SKOS.definition, any=False))
    assert "separately from the movement schedule" in str(core.value(CARRIER, SKOS.scopeNote, any=False))


def test_source_records_match_the_cited_primary_documents(core):
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    urls = {URIRef(row["url"]) for row in rows}
    assert len(urls) == len(rows) == 3
    for process in (SHIPPER, CARRIER):
        assert urls | {DOE} <= set(core.objects(process, DCTERMS.source))
    for row in rows:
        source = URIRef(row["url"])
        assert (source, RDF.type, DCTERMS.BibliographicResource) in core
        for column, predicate in (("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
                                  ("version", DCTERMS.hasVersion)):
            assert str(core.value(source, predicate, any=False)) == row[column]
        date = Literal(row["access_date"], datatype=URIRef("http://www.w3.org/2001/XMLSchema#date"))
        assert (source, DS.accessDate, date) in core
