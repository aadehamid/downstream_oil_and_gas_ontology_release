"""Check manufacturing, commercial purchasing and verified departure boundaries."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESSES = Namespace(DS + "process/")
PARENT = PROCESSES["DSBP-P-000712"]
COMMERCIAL = PROCESSES["DSBP-P-000820"]

CORE = PROJECT / "ontology/core/core.ttl"


@pytest.fixture
def working():
    return Graph().parse(CORE)


def replay(graph):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(graph), regression / "queries", regression / "answers",
                                ["q88-lubricants-manufacturing", "q88b-lubricants-handoffs"])


def test_lubricants_handoffs_and_finished_product_evidence(working):
    assert replay(working) == []
    shared = set(working.objects(PARENT, DCTERMS.source)) & set(working.objects(COMMERCIAL, DCTERMS.source))
    publishers = {str(working.value(source, DCTERMS.publisher, any=False)) for source in shared}
    assert {"RelaDyne", "Parman Energy", "Brenntag"} <= publishers
    for source in shared:
        assert (source, RDF.type, DCTERMS.BibliographicResource) in working
        for prop in (DCTERMS.title, DCTERMS.hasVersion, DS.accessDate):
            assert working.value(source, prop, any=False)


def test_development_scope_and_procurement_preserve_the_existing_boundaries(working):
    development, = (
        str(note) for note in working.objects(PROCESSES["DSBP-P-000503"], SKOS.scopeNote)
        if str(note).startswith("Covers per-product and per-service development execution:")
    )
    positive, separator, excluded = development.partition("\nOut of scope:")
    assert separator and "Coordinate new lubricant formulation trials" in positive
    assert "Coordinate new lubricant formulation trials" not in excluded
    procurement_notes = working.objects(PROCESSES["DSBP-P-000686"], SKOS.scopeNote)
    assert any("Supply & Trading retains the hydrocarbon supply chain" in str(note) for note in procurement_notes)


@pytest.mark.parametrize(("notation", "needle", "replacement"), [
    ("DSBP-P-000712", "A company without this business leaves the branch empty.", ""),
    ("DSBP-P-000820", "assigned commercial purchasing and contracting responsibilities", "mandatory sourcing process"),
    ("DSBP-P-000001", "manage their product-specific marketing and distribution", "only market products they make"),
    ("DSBP-P-000229", "only where explicitly assigned", "in every company"),
    ("DSBP-P-000686", "only where explicitly assigned", "in every company"),
    ("DSBP-P-000890", "records verified departure", "records a shipment upon order confirmation"),
])
def test_replay_refuses_a_broken_handoff(working, notation, needle, replacement):
    term = PROCESSES[notation]
    note, = (value for value in working.objects(term, SKOS.scopeNote) if needle in str(value))
    working.remove((term, SKOS.scopeNote, note))
    working.add((term, SKOS.scopeNote, Literal(str(note).replace(needle, replacement), lang="en")))
    assert any("missing" in result for result in replay(working))
