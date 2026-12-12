"""Verify the Value Stream structural review against the B58 replay."""

import csv
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "validation"))
from replay_structural_annotations import replay  # noqa: E402
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SOURCE = URIRef("https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf")
DECISION = "DSBP-DEC-0308"

spec = importlib.util.spec_from_file_location(
    "b177_baseline", HERE.parent / "B58-commercial-hydrocarbon-lifecycle/build_candidate.py"
)
b58 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b58)


def test_only_reviewed_structure_annotations_change():
    outputs = b58.build()
    recorded = replay("value-stream", outputs, b58.OUT, through="B177-value-stream-structure")
    baseline = Graph().parse(data=outputs["module"], format="turtle")
    ontology = PROJECT / "ontology/value-stream/value-stream.ttl"
    rendered = recorded[ontology.relative_to(PROJECT)]
    actual = Graph().parse(data=rendered, format="turtle")
    definitions = {
        DS.ValueStream: "An end-to-end arrangement of work in stages that delivers an outcome for a customer or other stakeholder. The stream references the processes that do the work.",
        DS.Stage: "A part of a value stream that groups related units of work and has a position in the stream's presentation order.",
        DS.sequence: "The stage's presentation position within its value stream, starting at 1.",
    }
    assert {term: actual.value(term, SKOS.definition) for term in definitions} == {
        term: Literal(value, lang="en") for term, value in definitions.items()
    }
    assert set(actual.subjects(DCTERMS.source, SOURCE)) == {*definitions, DS.Capability}
    assert actual.value(SOURCE, DCTERMS.title) == Literal("ArchiMate 3.2 Specification Reference Cards", lang="en")
    annotations = {SKOS.definition, SKOS.scopeNote, DCTERMS.source, DCTERMS.bibliographicCitation}
    terms = {*definitions, DS.Capability, DS.MeasureLink, DS.ValueStreamProcess}
    stripped = Graph()
    for s, p, o in actual:
        if s != SOURCE and not (s in terms and p in annotations):
            stripped.add((s, p, o))
    baseline.remove((SOURCE, None, None))
    for term in terms:
        for predicate in annotations:
            baseline.remove((term, predicate, None))
    assert isomorphic(baseline, stripped)

    map_path = b58.OUT["map"].relative_to(PROJECT)
    current = {row["baseline_iri"]: row for row in csv.DictReader(recorded[map_path].decode("utf-8").splitlines())}
    previous = {row["baseline_iri"]: row for row in csv.DictReader(outputs["map"].splitlines())}
    assert current.keys() == previous.keys()
    for iri, row in current.items():
        term = URIRef(row["new_iri"])
        if term in terms:
            assert row["status"] == ("modified" if term in definitions else "retained")
            assert DECISION in row["note"]
            assert row["new_iri"] == previous[iri]["new_iri"]
        else:
            assert row == previous[iri]

    manifest = json.loads(outputs["manifest"])
    manifest["decisions"].append(DECISION)
    manifest["triples"] = len(actual)
    manifest["files"][ontology.name] = hashlib.sha256(rendered).hexdigest()
    assert json.loads(recorded[ontology.with_name("manifest.json").relative_to(PROJECT)]) == manifest
