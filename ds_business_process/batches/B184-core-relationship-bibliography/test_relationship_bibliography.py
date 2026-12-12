"""Check scope, sources and replay for the approved Core bibliography."""

import argparse
import csv
import hashlib
from pathlib import Path
import runpy

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map, require_public_bibliography
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
WRITER = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
RELATIONSHIPS = {DSBP.assuredBy, DSBP.constrainedBy, DSBP.dependsOnOutputOf, DSBP.enabledBy}


def test_core_evidence_preserves_historical_relationships():
    result = BUILDER["build"]()
    after, _, current_approved, _, _, current_facts, *_ = result
    prune_archived_stubs(read_map(ARCHIVE_MAP), current_facts, load(BASELINE_CORE), after)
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
    assert current_approved == approved | {str(term) for term in patch.subjects()} | {str(corrected)}


HISTORICAL_OUTPUT_HASHES = {
    "out": "4317fff07f0482a1449677ea3378758701fdc3216199a39b11d2e9813eea3e5e",
    "approved_out": "5c2cc1ccc6d8698e8008b810f4b02911decd83a2ef8ba15bf0db30a9d86e99ec",
    "map_out": "209eb8254b145329c53c2a7715f7f7e7a8af7e5949075320fbb9ca1c10176523",
    "term_map_out": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
    "source_map_out": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
    "fact_map_out": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
    "removals_out": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
}


def test_b184_reproduces_its_reviewed_core_outputs(tmp_path):
    result = BUILDER["build"]()
    graph, _, _, _, _, facts, *_ = result
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    paths = {key: tmp_path / key for key in HISTORICAL_OUTPUT_HASHES}
    WRITER["write_outputs"](result, argparse.Namespace(**paths), canonical_end=True)
    for key, path in paths.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == HISTORICAL_OUTPUT_HASHES[key], key
