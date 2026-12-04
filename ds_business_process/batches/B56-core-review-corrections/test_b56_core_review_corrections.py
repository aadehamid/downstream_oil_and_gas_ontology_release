"""The current core omits the held card-credit assertion and preserves the order fulfilment assertion."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("b56_build_candidate", HERE / "build_candidate.py")
b56 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b56)
d = b56.d

RELEASE_FILES = b56.OUT


@pytest.fixture(scope="module")
def built():
    return b56.build()


def test_card_relationship_is_held_in_the_graph_and_migration(built):
    graph, _, process_rows, rows, removals, *_ = built
    assert b56.CARD_EDGE not in graph
    assert not any(graph.triples((b56.FACT, None, None)))
    ledger_row, = (row for row in rows if row["note"].startswith(b56.SCOPE))
    assert ledger_row["status"] == "excluded" and ledger_row["new_iri"] == ""
    assert " ".join(d.local_id(ledger_row["baseline_iri"]).split("--")) in removals
    assert (URIRef(f"{d.NEW_PROC}DSBP-P-000611"), d.DSBP.governedBy, b56.CREDIT_PROCESS) in graph
    baseline = d.load(d.BASELINE_CORE)
    assert d.facts_dispositioned(baseline, rows, graph, process_rows) == []


def test_current_references_use_neutral_ids(built):
    graph, *_ = built
    assert not any(b56.REFERENCE.search(str(text))
                   for predicate in (SKOS.scopeNote, SKOS.definition) for text in graph.objects(None, predicate))
    plan = URIRef(f"{d.NEW_PROC}DSBP-P-000128")
    scope = str(graph.value(plan, SKOS.scopeNote))
    assert "plan premise (input assumptions)" in scope
    assert "DSBP-P-000154" in scope
    assert "CM-1-1-4-1" not in scope



def test_training_has_a_general_label_and_public_evidence(built):
    graph, _, process_rows, *_ = built
    row, = (row for row in process_rows if row["new_iri"] == str(b56.TRAINING))
    assert row["status"] == "modified"
    assert b56.DECISION in row["note"]
    assert graph.value(b56.TRAINING, SKOS.prefLabel) == Literal("Train Franchise Site Managers", lang="en")
    assert len(set(graph.objects(b56.TRAINING, DCTERMS.source))) == 3
    assert not any("ampm" in str(text).lower()
                   for predicate in (SKOS.prefLabel, SKOS.altLabel, SKOS.scopeNote, SKOS.definition)
                   for text in graph.objects(None, predicate))


def test_franchise_certification_is_conditional_in_every_training_field(built):
    graph, *_ = built
    training = b56.TRAINING
    parent = graph.value(training, SKOS.broader, any=False)
    requirement = "where the franchise agreement requires certification"
    scope = str(graph.value(training, SKOS.scopeNote, any=False))
    assert requirement in str(graph.value(training, SKOS.definition, any=False))
    assert "administers any certification or recertification the franchise agreement requires" in scope
    assert "administer any certification or recertification the franchise agreement requires" in scope
    assert requirement in str(graph.value(training, d.DSBP.primaryOutputFlow, any=False))
    assert requirement in str(graph.value(training, d.DSBP.primaryPurpose, any=False))
    assert {str(value) for value in graph.objects(training, d.DSBP.keyInputFlow)} == {
        "Brand and operating standards (DSBP-P-000590, DSBP-P-000490)",
        "agreement training obligations",
        f"certification records {requirement}",
    }
    assert (
        f"training franchise site managers and certifying them {requirement} (DSBP-P-000554)"
        in str(graph.value(parent, SKOS.scopeNote, any=False))
    )


def test_b49_coprocessing_boundary_still_applies(built):
    graph, *_ = built
    term = URIRef(f"{d.NEW_PROC}DSBP-P-000863")
    scope = " ".join(map(str, graph.objects(term, SKOS.scopeNote)))
    assert "co-processed" in scope and "Operate Refinery Process Units" in scope


def test_fact_transformation_refuses_partial_predecessor():
    graph, _, _, _, _, rows, removals, _ = b56.b49.build()
    graph.remove(b56.CARD_EDGE)
    with pytest.raises(ValueError, match="absent from the predecessor"):
        b56.hold_card_fact(graph, rows, removals)


def test_the_built_core_passes_v3_approval_check(built):
    graph, approved, process_rows, *_ = built
    baseline = d.load(d.BASELINE_CORE)
    assert d.only_approved_changed(baseline, graph, process_rows, approved, frozenset({SKOS.notation})) == []


def test_the_release_file_is_what_the_script_writes(tmp_path):
    b56.write(tmp_path)
    for path in RELEASE_FILES.values():
        assert path.read_bytes() == (tmp_path / path.name).read_bytes()
