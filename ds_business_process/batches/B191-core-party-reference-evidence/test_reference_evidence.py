"""Replay the two reviewed vocabularies and check the annotation boundary."""

import argparse
import csv
import hashlib
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDS_ON = ("B189-core-definition-evidence", "B190-party-classification-evidence")
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
CORE_OUTPUTS = runpy.run_path(
    str(HERE.parent / "B161-external-affairs/test_external_affairs.py")
)["CORE_OUTPUTS"]
NS = Namespace("https://w3id.org/ds-bp/ontology/")
# B191 Core bytes before the next Core batch, at 7c84d5a3.
CORE_HASHES = {
    "core.ttl": "d98572071f51a4155c0ef04ae7a7598b1e64ee8b93c8035fe5ce7afee67484b2",
    "core-approved.txt": "18629c94552777cae1fd7136debd818559033737dd84aa6507d5f47bb6286060",
    "core-process-map.csv": "209eb8254b145329c53c2a7715f7f7e7a8af7e5949075320fbb9ca1c10176523",
    "core-term-map.csv": "1dced8b15a7d8477927fafd2a27253fd2ea7e05033161e259b24fb4c04c3147f",
    "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
    "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
    "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
}
PARTY_HASHES = {
    "party-shapes.ttl": "8b67f5835aaeddaebb13373658a14860f6df2e1c0df46be48d380ad9710af190",
    "party.ttl": "8ff1013422a18c72acc13ec4fae39ff3c9249b73feaab1cc489fc3238d6ad5e3",
    "manifest.json": "e3bfc47034b44c9bab1b8e15b19cc23fef56ee004ea933ac15002fdb9e344edc",
    "party-approved.txt": "ea943c9d2814a9c7bab3a99cb6e61144d3845681a061c77fd61575d5b3fd2b98",
    "party-term-map.csv": "384e122a73b02ea748454e9f399f213337c289afb955f6e5be6a36dee7c27637",
}


def test_core_and_historical_party_files_replay(tmp_path):
    paths = {key.lstrip("-").replace("-", "_"): tmp_path / expected.name
             for key, expected in CORE_OUTPUTS.items()}
    BUILDER["WRITER"]["write_outputs"](BUILDER["build"](), argparse.Namespace(**paths), canonical_end=True)
    for key, expected in CORE_OUTPUTS.items():
        data = paths[key.lstrip("-").replace("-", "_")].read_bytes()
        assert hashlib.sha256(data).hexdigest() == CORE_HASHES[expected.name], key
    for path, data in replay("party", *predecessor_outputs("party"), through=HERE.name).items():
        if path.name in PARTY_HASHES:
            assert hashlib.sha256(data).hexdigest() == PARTY_HASHES[path.name], path
        else:
            assert (PROJECT / path).read_bytes() == data, path


@pytest.mark.parametrize(("module", "count"), (("core", 4), ("party", 9)))
def test_only_reviewed_annotations_and_new_bibliography_change(module, count):
    if module == "core":
        predecessor = BUILDER["PREVIOUS"]["build"]()[0]
        current = BUILDER["build"]()[0]
    else:
        outputs, paths = predecessor_outputs("party")
        module_path = paths["module"].relative_to(PROJECT)
        previous = replay("party", outputs, paths, through=BUILDS_ON[1])
        applied = replay("party", outputs, paths, through=HERE.name)
        predecessor = Graph().parse(data=previous[module_path], format="turtle")
        current = Graph().parse(data=applied[module_path], format="turtle")
    patch = Graph().parse(HERE / f"{module}-reviewed-evidence.ttl")
    closure = current if module == "core" else current + Graph().parse(PROJECT / "ontology/core/core.ttl")
    terms = set(patch.subjects(SKOS.definition))
    assert len(terms) == count
    for term in terms:
        for source in patch.objects(term, DCTERMS.source):
            require_public_bibliography(closure, source)
        for predicate in (SKOS.definition, SKOS.scopeNote, DCTERMS.source):
            assert set(current.objects(term, predicate)) == set(patch.objects(term, predicate))
            predecessor.remove((term, predicate, None))
            current.remove((term, predicate, None))
    for source in patch.subjects(RDF.type, DCTERMS.BibliographicResource):
        assert (source, None, None) not in predecessor
        assert set(current.predicate_objects(source)) == set(patch.predicate_objects(source))
        current.remove((source, None, None))
    assert isomorphic(current, predecessor)


def test_each_citation_has_a_publisher_excerpt():
    expected = set()
    for module in ("core", "party"):
        patch = Graph().parse(HERE / f"{module}-reviewed-evidence.ttl")
        expected.update((str(term).removeprefix(str(NS)), str(url))
                        for term, url in patch.subject_objects(DCTERMS.source))
    with (HERE / "quotes.csv").open(newline="", encoding="utf-8") as stream:
        quotes = list(csv.DictReader(stream))
    assert len(quotes) == len(expected)
    assert {(row["term"], row["source"]) for row in quotes} == expected
    assert all(row["section"].strip() and row["quote"].strip() for row in quotes)
