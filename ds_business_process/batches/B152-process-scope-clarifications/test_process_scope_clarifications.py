"""Check reviewed Core scopes and transition preconditions."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions, read_answer

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESSES = Namespace("https://w3id.org/ds-bp/ontology/process/")
LUBRICANTS = PROCESSES["DSBP-P-000712"]

IMPROVEMENT = PROCESSES["DSBP-P-000894"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


@pytest.fixture
def core():
    return Graph().parse(PROJECT / "ontology/core/core.ttl")


def replay(graph, question):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(graph), regression / "queries", regression / "answers", [question])


@pytest.mark.parametrize("field", [SKOS.definition, SKOS.scopeNote])
def test_q88_checks_sourcing_and_packaging_at_the_parent(core, field):
    question = "q88-lubricants-manufacturing"
    assert set(BUILDER["LUBRICANTS_SOURCES"]) <= set(core.objects(LUBRICANTS, DCTERMS.source))
    assert replay(core, question) == []
    _, expected_rows = read_answer(PROJECT / "regression/answers" / f"{question}.csv")
    changed_rows = len(expected_rows)
    assert changed_rows > 0

    core.set((LUBRICANTS, field, Literal("Package all internally made products.", lang="en")))
    failures = replay(core, question)
    assert len(failures) == 1
    assert failures[0].endswith(f"({changed_rows} missing, {changed_rows} not expected)")


def test_q88_rejects_a_linked_child_without_metadata(core):
    core.add((PROCESSES["DSBP-P-999999"], SKOS.broader, LUBRICANTS))
    assert any("1 not expected" in result for result in replay(core, "q88-lubricants-manufacturing"))


def test_q87_detects_a_change_to_the_improvement_authority(core):
    core.set((IMPROVEMENT, SKOS.scopeNote, Literal("The coordinating team approves and executes all changes.", lang="en")))
    assert any("1 missing" in result for result in replay(core, "q87-business-process-excellence"))


@pytest.mark.parametrize(("defect", "message"), [
    ("unapproved process", "approved process"),
    ("wrong preceding text", "Unexpected preceding"),
    ("missing source", "bibliographic record"),
])
def test_scope_transition_checks_all_preconditions_before_writing(defect, message):
    graph = Graph()
    approved = set(BUILDER["TRANSITIONS"])
    for notation, fields in BUILDER["TRANSITIONS"].items():
        for predicate, (before, _) in fields.items():
            graph.add((PROCESSES[notation], predicate, Literal(before, lang="en")))
    for source in BUILDER["LUBRICANTS_SOURCES"]:
        graph.add((source, RDF.type, DCTERMS.BibliographicResource))
    if defect == "unapproved process":
        approved.remove("DSBP-P-000894")
    elif defect == "wrong preceding text":
        graph.set((IMPROVEMENT, SKOS.scopeNote, Literal("Changed by another batch.", lang="en")))
    else:
        graph.remove((BUILDER["LUBRICANTS_SOURCES"][-1], RDF.type, DCTERMS.BibliographicResource))
    before = set(graph)
    with pytest.raises(ValueError, match=message):
        BUILDER["apply_scopes"](graph, approved)
    assert set(graph) == before
