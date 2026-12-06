"""Check the supplier monitoring scope and the unchanged qualification evidence."""

import csv
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
MANAGEMENT = DS["process/DSBP-P-000823"]
SELECTION = DS["process/DSBP-P-000822"]


RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_working_core_and_migration_reproduce(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in RELEASE_FILES.items()}
    args = [arg for flag, file in paths.items() for arg in (flag, str(file))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, file in paths.items():
        assert file.read_bytes() == RELEASE_FILES[flag].read_bytes(), file.name


def builder():
    return runpy.run_path(str(HERE / "build_candidate.py"))


@pytest.fixture(scope="module")
def predecessor():
    return builder()["previous_batch"]().build()[0]


def test_working_core_replaces_only_the_supplier_scope(predecessor):
    after = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert set(after - predecessor) == set(Graph().parse(HERE / "add.ttl"))
    assert set(predecessor - after) == set(Graph().parse(HERE / "remove.ttl"))
    note = str(after.value(MANAGEMENT, SKOS.scopeNote, any=False))
    assert "periodic evaluation" in note
    assert all(ident in note for ident in ("DSBP-P-000396", "DSBP-P-000678", "DSBP-P-000721"))
    assert all(label not in note for label in ("quality and delivery", "invoice", "payment", "stop-work"))


def test_management_keeps_qualification_and_monitoring_sources(predecessor):
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert set(graph.objects(SELECTION, DCTERMS.source)) == set(predecessor.objects(SELECTION, DCTERMS.source))
    references = set(graph.objects(MANAGEMENT, DCTERMS.source))
    prior = HERE.parent / "B94-supplier-performance"
    with (prior / "sources.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    monitored = {URIRef(row["url"]) for row in rows}
    assert len(monitored) == 3
    qualification = {
        URIRef("https://careers.hfsinclair.com/job/El-Dorado-Strategic-Sourcing-Specialist-KS-67042/1439850200/"),
        URIRef("https://supplierdiversity.phillips66.com/"),
        URIRef("https://www.mpcsupplierrelations.com/"),
    }
    assert references == monitored | qualification
    assert len({row["publisher"] for row in rows}) == 3
    for row in rows:
        source = URIRef(row["url"])
        assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
        for field, predicate in (
            ("title", DCTERMS.title), ("publisher", DCTERMS.publisher), ("version", DCTERMS.hasVersion),
        ):
            assert graph.value(source, predicate, any=False) == Literal(row[field], lang="en")
        assert graph.value(source, DS.accessDate, any=False) == Literal(row["access_date"], datatype=XSD.date)
        issued = Literal(row["issued"], datatype=XSD.gYearMonth) if row["issued"] else None
        assert graph.value(source, DCTERMS.issued, any=False) == issued


@pytest.mark.parametrize("conflicting", [False, True])
def test_builder_refuses_an_incorrect_predecessor_scope(predecessor, conflicting):
    graph = predecessor + Graph()
    if conflicting:
        graph.add((MANAGEMENT, SKOS.scopeNote, Literal("Another scope.", lang="en")))
    else:
        graph.remove((MANAGEMENT, SKOS.scopeNote, None))
    with pytest.raises(ValueError, match="Unexpected preceding supplier scope note"):
        builder()["apply"](graph)
