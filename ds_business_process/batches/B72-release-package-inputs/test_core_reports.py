"""Verify the Core package's graph-derived reports and catalog entries."""

import csv
from io import StringIO
import json

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

import core_reports as reports

DSBP = reports.DSBP
DCAT = reports.DCAT
EX = Namespace("https://example.org/core-report-fixture/")


def data():
    graph = Graph()
    for triple in (
        (EX.current, DSBP.taxonomyLevel, Literal(1)),
        (EX.retired, DSBP.taxonomyLevel, Literal(1)),
        (EX.retired, OWL.deprecated, Literal(True)),
        (EX.fact, RDF.type, DSBP.CanonicalFact),
        (EX.fact, DSBP.factSubject, EX.current),
        (EX.fact, DSBP.factPredicate, DSBP.governedBy),
        (EX.fact, DSBP.factObject, EX.retired),
        (EX.fact, DSBP.evidenceBasis, EX.standard),
        (EX.fact, DSBP.evidenceSource, EX.evidence),
        (EX.fact, DCTERMS.source, EX.citation),
        (EX.current, DSBP.governedBy, EX.retired),
    ):
        graph.add(triple)
    return graph


def test_reports_read_current_facts_and_count_deprecated_processes():
    files = reports.report_bytes(data())
    (fact,) = list(csv.DictReader(StringIO(files["canonical-facts.csv"].decode("utf-8"))))
    assert fact["fact_iri"] == str(EX.fact)
    assert fact["object_iri"] == str(EX.retired)
    assert json.loads(fact["citation_iris"]) == [str(EX.citation)]
    assert json.loads(fact["evidence_source_iris"]) == [str(EX.evidence)]
    assert json.loads(files["counts.json"]) == {
        "process_concepts": 2,
        "deprecated_process_concepts": 1,
        "canonical_facts": 1,
        "canonical_facts_by_predicate": {str(DSBP.governedBy): 1},
        "canonical_fact_evidence_sources": 1,
    }


def test_reports_reject_a_fact_without_its_direct_relationship():
    graph = data()
    graph.remove((EX.current, DSBP.governedBy, EX.retired))
    with pytest.raises(ValueError, match="direct relationship"):
        reports.report_bytes(graph)


def test_a_resealed_report_or_catalog_must_still_match_the_graph():
    graph = data()
    files = reports.report_bytes(graph)
    version = "1.0.0-rc.2"
    manifest = {
        "ontology_iri": str(EX.core), "version": version, "version_iri": f"{EX.core}/{version}",
        "files": dict.fromkeys(files, "new digest"),
    }
    catalog = Graph().add((URIRef(manifest["version_iri"]), RDF.type, DCAT.Dataset))
    for triple in reports.catalog_statements(catalog, manifest):
        catalog.add(triple)
    reports.verify_reports(graph, catalog, manifest, files.__getitem__)

    corrupt = {**files, "counts.json": b'{"canonical_facts": 0}'}
    with pytest.raises(ValueError, match="counts.json differs"):
        reports.verify_reports(graph, catalog, manifest, corrupt.__getitem__)
    catalog.remove((None, DCAT.downloadURL, None))
    with pytest.raises(ValueError, match="omits an expected report"):
        reports.verify_reports(graph, catalog, manifest, files.__getitem__)
