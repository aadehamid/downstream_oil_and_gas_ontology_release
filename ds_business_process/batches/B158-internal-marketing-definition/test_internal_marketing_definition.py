"""Verify the definition and public citations without moving the process or rewriting its scope."""

import csv
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef, namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import evidence

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
BUILDER = runpy.run_path(str(HERE / "build_proposal.py"))


def test_a_sourced_definition_preserves_the_process_boundary():
    before, *_ = BUILDER["PRECEDING"]["build"]()
    after = BUILDER["build"]()
    process = BUILDER["PROCESS"]
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = list(csv.DictReader(stream, strict=True))
    citations = {URIRef(row["url"]) for row in sources}
    assert len(sources) == len(citations) == 3
    assert set(after.objects(process, DCTERMS.source)) == citations
    for row in sources:
        iri = URIRef(row["url"])
        fields = {
            RDF.type: DCTERMS.BibliographicResource,
            DCTERMS.title: Literal(row["title"], lang="en"),
            DCTERMS.publisher: Literal(row["publisher"], lang="en"),
            DCTERMS.hasVersion: Literal(row["version"], lang="en"),
            DCTERMS.issued: Literal(row["issued"], datatype=namespace.XSD.date),
            BUILDER["SHARED"]["DS"].accessDate: Literal(row["access_date"], datatype=namespace.XSD.date),
        }
        for predicate, expected in fields.items():
            assert set(after.objects(iri, predicate)) == {expected}
    assert set(after.objects(process, SKOS.definition)) == {BUILDER["DEFINITION"]}
    assert set(before.objects(process, BUILDER["APQC_DECISION"])) == {BUILDER["ADOPTED"]}
    assert set(after.objects(process, BUILDER["APQC_DECISION"])) == {BUILDER["REVIEW_LINK"]}
    for predicate in (SKOS.scopeNote, SKOS.broader, SKOS.inScheme, SKOS.notation, SKOS.prefLabel, DCTERMS.references):
        old = set(before.objects(process, predicate))
        assert old and set(after.objects(process, predicate)) == old
    assert citations.isdisjoint(after.objects(process, DCTERMS.references))
    assert not evidence(before, after, [])


def test_open_proposal_stays_out_of_the_working_core():
    graph = Graph().parse(CORE)
    process = BUILDER["PROCESS"]
    assert set(graph.objects(process, SKOS.definition)) == {BUILDER["EARLIER"]}
    assert set(graph.objects(process, BUILDER["APQC_DECISION"])) == {BUILDER["ADOPTED"]}
    assert not set(graph.objects(process, DCTERMS.source))
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        proposal_sources = {URIRef(row["url"]) for row in csv.DictReader(stream, strict=True)}
    assert not proposal_sources & graph.all_nodes()
