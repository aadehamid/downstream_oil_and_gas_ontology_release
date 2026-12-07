"""Verify the definition and public citations without moving the process or rewriting its scope."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Literal, URIRef, namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import evidence

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
RELEASE_FILES = {
    "out": CORE,
    "map-out": MIGRATION / "core-process-map.csv",
    "approved-out": MIGRATION / "core-approved.txt",
    "term-map-out": MIGRATION / "core-term-map.csv",
    "source-map-out": MIGRATION / "core-source-map.csv",
    "fact-map-out": MIGRATION / "core-fact-map.csv",
    "removals-out": MIGRATION / "core-removals.txt",
}


def test_a_sourced_definition_preserves_the_process_boundary():
    before, *_ = BUILDER["PRECEDING"]["build"]()
    after, *_ = BUILDER["build"]()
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


def test_latest_core_and_map_replay(tmp_path):
    arguments = [arg for name, source in RELEASE_FILES.items() for arg in (f"--{name}", str(tmp_path / source.name))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for path in RELEASE_FILES.values():
        assert (tmp_path / path.name).read_bytes() == path.read_bytes()
