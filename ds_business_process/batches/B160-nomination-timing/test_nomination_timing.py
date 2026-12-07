"""Exercise the distinctions between planning, nominations and carrier scheduling."""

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
    assert "The carrier allocates or apportions that capacity" in str(graph.value(planning, SKOS.scopeNote))
    assert "sets closing dates for each cycle" in str(graph.value(shipper, SKOS.scopeNote))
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


def test_builder_refuses_changed_predecessor_cadence_without_writing(predecessor):
    prior, approved = predecessor
    graph = Graph() + prior
    graph.set((BUILDER["SHIPPER"], BUILDER["DS"].cadence, Literal("unexpected")))
    original = set(graph)
    with pytest.raises(ValueError, match="periodic monthly predecessor setting"):
        BUILDER["apply"](graph, approved)
    assert set(graph) == original


RELEASE_FILES = {
    "--out": CORE,
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_working_core_and_migration_outputs_reproduce(tmp_path):
    args = [part for option, path in RELEASE_FILES.items() for part in (option, str(tmp_path / path.name))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for path in RELEASE_FILES.values():
        assert (tmp_path / path.name).read_bytes() == path.read_bytes()
