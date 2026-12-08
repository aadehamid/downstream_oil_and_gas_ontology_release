"""Replay the two reviewed vocabularies and check the annotation boundary."""

import argparse
import csv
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


def test_current_core_and_party_files_replay(tmp_path):
    paths = {key.lstrip("-").replace("-", "_"): tmp_path / expected.name
             for key, expected in CORE_OUTPUTS.items()}
    BUILDER["WRITER"]["write_outputs"](BUILDER["build"](), argparse.Namespace(**paths), canonical_end=True)
    for key, expected in CORE_OUTPUTS.items():
        assert paths[key.lstrip("-").replace("-", "_")].read_bytes() == expected.read_bytes(), key
    for path, data in replay("party", *predecessor_outputs("party")).items():
        assert (PROJECT / path).read_bytes() == data, path


@pytest.mark.parametrize(("module", "count"), (("core", 4), ("party", 9)))
def test_only_reviewed_annotations_and_new_bibliography_change(module, count):
    if module == "core":
        predecessor = BUILDER["PREVIOUS"]["build"]()[0]
    else:
        outputs, paths = predecessor_outputs("party")
        files = replay("party", outputs, paths, through=BUILDS_ON[1])
        predecessor = Graph().parse(data=files[paths["module"].relative_to(PROJECT)], format="turtle")
    current = Graph().parse(PROJECT / "ontology" / module / f"{module}.ttl")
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
