"""Check historical identities and the current Core editing guard."""

import csv
from hashlib import sha256
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HELPER = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = HELPER["REPO"], HELPER["BASELINE"]
SCRIPT_DIR = "business_architecture/ontology/build/scripts/"
SCRIPTS = {
    "relation-correct.py", "scope-note-append.py", "step3c-workbook-validate.py",
    "test_relation_correct.py", "test_scope_note_append.py", "test_step3c_workbook_validate.py",
}
EX = Namespace("https://example.org/editorial-check/")


def check_history(receipts):
    originals = {SCRIPT_DIR + file for file in SCRIPTS}
    assert len(receipts) == len(originals)
    assert {row["predecessor_path"] for row in receipts} == originals
    modes = HELPER["baseline_modes"](REPO)
    for row in receipts:
        predecessor = row["predecessor_path"]
        assert row["git_mode"].encode("ascii") == modes[predecessor], "Incorrect predecessor mode"
        blob = HELPER["committed_blob"](REPO, BASELINE, predecessor)
        assert row["sha256"] == sha256(blob).hexdigest(), "Incorrect predecessor digest"


@pytest.fixture()
def receipts():
    with (HERE / "history.csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["predecessor_path", "sha256", "git_mode"]
        rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


def test_workbook_tool_history_has_one_ledger_row_per_original(receipts):
    check_history(receipts)
    ledger = HELPER["collect"]([PROJECT / "migration/workbook-authoring-history-files.csv"])
    assert len(ledger) == len(receipts)
    successor = (HERE / "README.md").relative_to(REPO).as_posix()
    assert HELPER["regular_target"](REPO, successor)
    assert {row["path"] for row in ledger} == {row["predecessor_path"] for row in receipts}
    for row in ledger:
        assert row["target_path"] == successor and row["reason"].strip()
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0260 (file exclusion awaits owner approval)"
        assert not any(row[field] for field in HELPER["COLUMNS"][-4:])


def test_workbook_tool_history_refuses_a_changed_digest(receipts):
    receipts[0]["sha256"] = "0" * 64
    with pytest.raises(AssertionError, match="Incorrect predecessor digest"):
        check_history(receipts)


@pytest.fixture()
def delta(tmp_path):
    old = {
        (EX.process, SKOS.related, EX.old_target),
        (EX.process, SKOS.scopeNote, Literal("Check the agreed output.", lang="en")),
    }
    new = {
        (EX.process, SKOS.related, EX.correct_target),
        (EX.process, SKOS.scopeNote, Literal("Check the agreed output. Record discrepancies.", lang="en")),
    }
    untouched = (EX.other_process, SKOS.prefLabel, Literal("Other process", lang="en"))
    for name, statements in (("remove.ttl", old), ("add.ttl", new)):
        graph = Graph()
        for statement in statements:
            graph.add(statement)
        graph.serialize(tmp_path / name, format="turtle")
    graph = Graph()
    for statement in old | {untouched}:
        graph.add(statement)
    return graph, new | {untouched}


def test_current_delta_changes_the_relationship_and_scope_once(delta, tmp_path):
    graph, after = delta
    apply = runpy.run_path(str(HERE.parent / "B87-nomination-information-flow/build_candidate.py"))["apply_changes"]
    assert apply(graph, tmp_path, "editorial test") == {str(EX.process)}
    assert set(graph) == after
    with pytest.raises(ValueError, match="does not match"):
        apply(graph, tmp_path, "editorial test")
    assert set(graph) == after


def test_current_delta_refuses_a_stale_predecessor_without_editing(delta, tmp_path):
    graph, _ = delta
    graph.set((EX.process, SKOS.related, EX.intervening_target))
    before = set(graph)
    apply = runpy.run_path(str(HERE.parent / "B87-nomination-information-flow/build_candidate.py"))["apply_changes"]
    with pytest.raises(ValueError, match="does not match"):
        apply(graph, tmp_path, "editorial test")
    assert set(graph) == before
