"""Verify source scope and metadata for the feedstock branch."""

import csv
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")


def test_primary_evidence_supports_feedstock_planning_without_product_terminal_guidance():
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {row["key"]: row for row in csv.DictReader(stream)}
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    expected = {
        "imo-green-voyage-oil-terminal-call": ("DSBP-P-000373",),
        "src-berth-regulations-2021": ("DSBP-P-000373",),
        "petrobras-petroleum-allocation": ("DSBP-P-000374", "DSBP-P-000376"),
    }
    assert set(sources) == set(expected)
    for key, processes in expected.items():
        row = sources[key]
        source = URIRef(row["url"])
        for process in processes:
            assert (DS[f"process/{process}"], DCTERMS.source, source) in graph
        assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
        for field, predicate in (
            ("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
            ("version", DCTERMS.hasVersion), ("access_date", DS.accessDate),
        ):
            assert str(graph.value(source, predicate, any=False)) == row[field]
    for process in ("DSBP-P-000373", "DSBP-P-000374", "DSBP-P-000376"):
        assert all(
            "hm-32." not in str(source)
            for source in graph.objects(DS[f"process/{process}"], DCTERMS.source)
        )
