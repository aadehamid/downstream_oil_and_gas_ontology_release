"""Verify the definition and public citations without moving the process or rewriting its scope."""

from pathlib import Path
import runpy

import pytest

from rdflib import Graph, Literal, URIRef, namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import company_neutral, evidence, structure

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
BUILDER = runpy.run_path(str(HERE / "build_proposal.py"))


@pytest.fixture(scope="module")
def release_inputs():
    earlier = HERE.parent / "B175-product-development-parent/build_candidate.py"
    graph, rows, *_ = runpy.run_path(str(earlier))["build"]()
    return graph, rows


def test_a_sourced_definition_preserves_the_process_boundary(release_inputs):
    before, rows = release_inputs
    snapshot = set(before)
    after = BUILDER["build"](before, rows)
    assert set(before) == snapshot
    process = BUILDER["PROCESS"]
    sources = BUILDER["read_sources"]()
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
            BUILDER["DS"].accessDate: Literal(row["access_date"], datatype=namespace.XSD.date),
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
    assert set(after.objects(process, SKOS.changeNote)) == (
        set(before.objects(process, SKOS.changeNote)) | {BUILDER["CHANGE_NOTE"]}
    )
    assert not evidence(before, after, [])
    prepare_core = runpy.run_path(str(HERE.parent / "B268-core-source-identity/release_identity.py"))["stage_history"]
    staged = prepare_core(after)
    assert not structure(staged, CORE.with_name("core-shapes.ttl"))
    # B158 built for release 1.0.0, so V5 applies that release's company-terms register (DSBP-DEC-0427).
    assert not company_neutral(staged, register="1.0.0")


def test_earlier_replay_precedes_the_approved_proposal(release_inputs):
    graph, rows = release_inputs
    citations = {URIRef(row["url"]) for row in BUILDER["read_sources"]()}
    BUILDER["check_held"](graph, rows, citations)


@pytest.mark.parametrize(("predicate", "value"), [
    (SKOS.definition, BUILDER["DEFINITION"]),
    (SKOS.broader, URIRef("urn:unapproved-parent")),
    (BUILDER["APQC_DECISION"], BUILDER["REVIEW_LINK"]),
    (DCTERMS.references, URIRef("urn:unapproved-comparison")),
    (SKOS.changeNote, BUILDER["CHANGE_NOTE"]),
])
def test_held_proposal_rejects_drift_or_leakage(release_inputs, predicate, value):
    before, rows = release_inputs
    broken = Graph() + before
    broken.add((BUILDER["PROCESS"], predicate, value))
    with pytest.raises(ValueError, match="held definition"):
        BUILDER["build"](broken, rows)


def test_held_proposal_rejects_a_changed_disposition_or_existing_source(release_inputs):
    before, rows = release_inputs
    changes = [dict(row, status="modified") if row["new_iri"] == str(BUILDER["PROCESS"]) else row
               for row in rows]
    with pytest.raises(ValueError, match="held definition"):
        BUILDER["build"](before, changes)
    source = URIRef(BUILDER["read_sources"]()[0]["url"])
    broken = Graph() + before
    broken.add((source, RDF.type, DCTERMS.BibliographicResource))
    with pytest.raises(ValueError, match="held definition"):
        BUILDER["build"](broken, rows)


@pytest.mark.parametrize(("field", "value"), [("issued", "2026-02-31"), ("access_date", "20261207")])
def test_proposal_rejects_invalid_bibliography_dates(release_inputs, field, value):
    before, rows = release_inputs
    sources = BUILDER["read_sources"]()
    sources[0][field] = value
    with pytest.raises(ValueError, match="ISO calendar date"):
        BUILDER["build"](before, rows, sources)


def test_proposal_rejects_duplicate_citations_and_evidence_check_fails_without_sources(release_inputs):
    before, rows = release_inputs
    sources = BUILDER["read_sources"]()
    with pytest.raises(ValueError, match="distinct bibliography records"):
        BUILDER["build"](before, rows, [*sources[:2], sources[0]])
    broken = BUILDER["build"](before, rows)
    broken.remove((BUILDER["PROCESS"], DCTERMS.source, None))
    assert any(BUILDER["NOTATION"] in finding and "without a complete public source" in finding
               for finding in evidence(before, broken, []))
