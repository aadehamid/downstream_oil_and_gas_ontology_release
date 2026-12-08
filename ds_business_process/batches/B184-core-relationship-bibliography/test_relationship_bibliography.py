"""Check scope, sources and replay for the approved Core bibliography."""

import csv
from pathlib import Path
import runpy

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map, require_public_bibliography
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
RELATIONSHIPS = {DSBP.assuredBy, DSBP.constrainedBy, DSBP.dependsOnOutputOf, DSBP.enabledBy}


def test_core_evidence_preserves_historical_relationships():
    after = Graph().parse(RELEASE_FILES["--out"])
    patch = Graph().parse(HERE / "relationship-evidence.ttl")
    prior = BUILDER["PREVIOUS"]["build"]()
    historical, _, approved, _, _, facts, _, _ = prior
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), historical)

    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    correction, = (row for row in records if row["key"] == BUILDER["PUBLISHER_CORRECTION"])
    corrected = URIRef(correction["url"])
    publisher = Literal(correction["publisher"], lang="en")
    old_publisher = historical.value(corrected, DCTERMS.publisher, any=False)
    assert str(old_publisher) == "U.S. Government Publishing Office"
    assert set(historical - after) == {(corrected, DCTERMS.publisher, old_publisher)}
    assert set(after - historical) == set(patch) | {(corrected, DCTERMS.publisher, publisher)}

    assert set(patch.subjects(DCTERMS.source)) == RELATIONSHIPS
    assert len(set(patch.triples((None, DCTERMS.source, None)))) == 5
    assert len(set(patch.subjects(RDF.type, DCTERMS.BibliographicResource))) == 2
    for relationship in RELATIONSHIPS:
        assert (relationship, RDF.type, OWL.ObjectProperty) in historical
        assert after.value(relationship, SKOS.definition, any=False) == historical.value(
            relationship, SKOS.definition, any=False,
        )
        for predicate in (DCTERMS.bibliographicCitation, RDFS.domain, RDFS.range):
            assert set(after.objects(relationship, predicate)) == set(historical.objects(relationship, predicate))
        scope, = patch.objects(relationship, SKOS.scopeNote)
        assert after.value(relationship, SKOS.scopeNote, any=False) == scope
        for source in after.objects(relationship, DCTERMS.source):
            require_public_bibliography(after, source)

    for row in records:
        source = URIRef(row["url"])
        require_public_bibliography(after, source)
        for column, predicate in (("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
                                  ("version", DCTERMS.hasVersion)):
            assert after.value(source, predicate, any=False) == Literal(row[column], lang="en")
        assert after.value(source, DSBP.accessDate, any=False) == Literal(row["access_date"], datatype=XSD.date)
    current_approved = set(RELEASE_FILES["--approved-out"].read_text().splitlines())
    assert current_approved == approved | {str(term) for term in patch.subjects()} | {str(corrected)}


def test_b184_reproduces_the_current_core_outputs(tmp_path):
    graph, rows, approved, terms, sources, facts, removals, _ = BUILDER["build"]()
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    assert RELEASE_FILES["--out"].read_text() == graph.serialize(format="turtle").rstrip() + "\n"
    assert RELEASE_FILES["--approved-out"].read_text().splitlines() == sorted(approved)
    for option, expected in (("--map-out", rows), ("--term-map-out", terms),
                             ("--source-map-out", sources), ("--fact-map-out", facts)):
        with RELEASE_FILES[option].open(newline="") as stream:
            assert list(csv.DictReader(stream)) == expected, option
    recorded = RELEASE_FILES["--removals-out"].read_text().splitlines()
    assert [line for line in recorded if line and not line.startswith("#")] == list(removals)
