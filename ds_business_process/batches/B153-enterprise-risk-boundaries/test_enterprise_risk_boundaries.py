"""Replay the approved risk scopes and verify their evidence and preconditions."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESSES = Namespace(DS + "process/")
PARENT = PROCESSES["DSBP-P-000711"]
SITE = PROCESSES["DSBP-P-000146"]
GOVERNANCE = PROCESSES["DSBP-P-000897"]
ASSESSMENT = PROCESSES["DSBP-P-000898"]
STANDARD = URIRef("https://www.iso.org/standard/65694.html")
PREVIEW = URIRef("https://preview.sist.si/sist-preview/65694/60673072317a4b96bd36efb910b68926/ISO-31000-2018.pdf")

CORE = PROJECT / "ontology/core/core.ttl"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


@pytest.fixture
def core():
    return Graph().parse(CORE)


def replay(core):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(core), regression / "queries", regression / "answers",
                                ["q89-enterprise-risk-governance"])


def check_sources(core):
    governance = set(core.objects(GOVERNANCE, DCTERMS.source))
    assessment = set(core.objects(ASSESSMENT, DCTERMS.source))
    assert {STANDARD, PREVIEW} <= governance
    assert STANDARD in assessment
    shared_operator_evidence = governance - {STANDARD, PREVIEW}
    assert len(shared_operator_evidence) == 3
    assert shared_operator_evidence <= assessment
    for source in governance | assessment:
        assert (source, RDF.type, DCTERMS.BibliographicResource) in core
        for field in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DS.accessDate):
            assert core.value(source, field, any=False), (source, field)


def test_reviewed_risk_boundaries_and_evidence(core):
    assert replay(core) == []
    check_sources(core)


@pytest.mark.parametrize("failure", ["revised definition", "extra scope", "unapproved assessment"])
def test_builder_rejects_a_stale_predecessor_without_writing(failure):
    graph, _, approved, *_ = BUILDER["PRECEDING"]["build"]()
    if failure == "revised definition":
        graph.set((PARENT, SKOS.definition, Literal("Unexpected definition.", lang="en")))
    elif failure == "extra scope":
        graph.add((GOVERNANCE, SKOS.scopeNote, Literal("Unexpected scope.", lang="en")))
    else:
        approved = approved - {"DSBP-P-000898"}
    original = set(graph)
    with pytest.raises(ValueError, match="approved predecessor risk text differs"):
        BUILDER["apply"](graph, approved)
    assert set(graph) == original


@pytest.mark.parametrize(("process", "field"), [
    (PARENT, SKOS.definition), (PARENT, SKOS.scopeNote), (SITE, SKOS.scopeNote),
    (GOVERNANCE, SKOS.scopeNote), (ASSESSMENT, SKOS.scopeNote), (ASSESSMENT, SKOS.inScheme),
])
def test_replay_rejects_invalid_responsibilities_or_identity(core, process, field):
    core.set((process, field, Literal("Reviewable counterexample", lang="en")))
    assert replay(core)


def test_replay_rejects_an_unreviewed_child_without_metadata(core):
    core.add((PROCESSES["DSBP-P-999999"], SKOS.broader, PARENT))
    assert any("1 not expected" in result for result in replay(core))


@pytest.mark.parametrize(("process", "field", "value"), [
    (GOVERNANCE, DCTERMS.source, PREVIEW),
    (ASSESSMENT, DCTERMS.source, STANDARD),
    (STANDARD, DS.accessDate, None),
])
def test_evidence_check_rejects_a_missing_criteria_source_or_metadata(core, process, field, value):
    core.remove((process, field, value))
    with pytest.raises(AssertionError):
        check_sources(core)


def test_evidence_check_rejects_losing_shared_operator_evidence(core):
    governance_sources = set(core.objects(GOVERNANCE, DCTERMS.source))
    source = min(governance_sources - {STANDARD, PREVIEW})
    core.remove((ASSESSMENT, DCTERMS.source, source))
    with pytest.raises(AssertionError):
        check_sources(core)
