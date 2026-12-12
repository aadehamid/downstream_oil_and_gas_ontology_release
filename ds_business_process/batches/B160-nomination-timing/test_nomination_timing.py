"""Exercise the distinctions between planning, nominations and carrier scheduling."""

import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import evidence, require_public_bibliography

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
REVIEWED_BATCH = "eedbe7aa95b16f141642d9268c43fbb6e47eabca"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


@pytest.fixture(scope="module")
def predecessor():
    graph, _, approved, *_ = BUILDER["PREVIOUS"]["build"]()
    return graph, approved


def test_scope_and_cadence_keep_the_carrier_and_shipper_boundaries(predecessor):
    prior, approved = predecessor
    graph = Graph() + prior
    BUILDER["apply"](graph, approved)
    planning, shipper, carrier = (BUILDER[name] for name in ("PLANNING", "SHIPPER", "CARRIER"))
    ds = BUILDER["DS"]
    assert not list(graph.objects(shipper, ds.cadence))
    assert (shipper, ds.operatingMode, BUILDER["PERIODIC"]) in graph
    planning_scope = str(graph.value(planning, SKOS.scopeNote))
    assert "The carrier allocates or apportions that capacity" in planning_scope
    assert "The operating functions run refinery units" in planning_scope
    assert "closing dates published by the carrier" in str(graph.value(shipper, SKOS.scopeNote))
    carrier_scope = str(graph.value(carrier, SKOS.scopeNote))
    assert "separately from the movement schedule" in carrier_scope
    assert "when the carrier reflects it in an update" in carrier_scope
    for process in (planning, shipper, carrier):
        for predicate in (SKOS.prefLabel, SKOS.definition, SKOS.broader, SKOS.notation, ds.taxonomyLevel):
            assert set(graph.objects(process, predicate)) == set(prior.objects(process, predicate))
        assert (process, SKOS.changeNote, BUILDER["NOTE"]) in graph
    new_sources = set(graph.objects(shipper, DCTERMS.source)) - set(prior.objects(shipper, DCTERMS.source))
    assert len(new_sources) == 2
    assert new_sources == set(graph.objects(carrier, DCTERMS.source)) - set(prior.objects(carrier, DCTERMS.source))
    for source in new_sources:
        require_public_bibliography(graph, source)
    assert not evidence(prior, graph, [])
    assert set(prior - graph) == {
        (shipper, ds.cadence, BUILDER["MONTHLY"]),
        *((process, SKOS.scopeNote, prior.value(process, SKOS.scopeNote)) for process in (planning, shipper, carrier)),
    }
    for subject, predicate, _ in graph - prior:
        assert subject in new_sources or (
            subject in {planning, shipper, carrier} and predicate in {SKOS.scopeNote, SKOS.changeNote, DCTERMS.source}
        )
    fact_map = (PROJECT / "migration/core-fact-map.csv").read_text(encoding="utf-8")
    assert "DSBP-P-000105" not in fact_map and "cadence/monthly" not in fact_map


def test_builder_refuses_changed_predecessor_cadence_without_writing(predecessor):
    prior, approved = predecessor
    graph = Graph() + prior
    graph.set((BUILDER["SHIPPER"], BUILDER["DS"].cadence, Literal("unexpected")))
    original = set(graph)
    with pytest.raises(ValueError, match="periodic monthly predecessor setting"):
        BUILDER["apply"](graph, approved)
    assert set(graph) == original


REVIEWED_FILES = {
    "--out": CORE,
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_reviewed_nomination_batch_reproduces(tmp_path):
    args = [part for option, path in REVIEWED_FILES.items() for part in (option, str(tmp_path / path.name))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    manifest = HERE.parent / "B161-external-affairs/core-replay-sha256.json"
    expected = json.loads(manifest.read_text(encoding="utf-8"))[REVIEWED_BATCH]
    assert set(expected) == {path.name for path in REVIEWED_FILES.values()}
    for path in REVIEWED_FILES.values():
        generated = (tmp_path / path.name).read_bytes()
        assert hashlib.sha256(generated).hexdigest() == expected[path.name], path.name
