"""Check the historical identities and exercise their current editing and validation routes."""

import csv
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SH, SKOS

from ds_business_process.intake import answers, build_picklists, catalogue, checker, classification, picklist_settings
from ds_business_process.validation.dsbp_checks import (
    BASELINE_CORE, facts_dispositioned, load, read_map, read_removals, read_terms, relationships_kept,
)

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HELPER = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = HELPER["REPO"], HELPER["BASELINE"]
SCRIPT_DIR = "business_architecture/ontology/build/scripts/"
SCRIPTS = {
    "relation-correct.py", "scope-note-append.py", "step3c-workbook-validate.py",
    "test_relation_correct.py", "test_scope_note_append.py", "test_step3c_workbook_validate.py",
}
DS = Namespace("https://w3id.org/ds-bp/ontology/")
FACT = DS["fact/DSBP-F-000001"]
CORRECTED_FACT = DS["fact/DSBP-F-999999"]
OTHER_TARGET = DS["process/DSBP-P-000217"]
CORE = PROJECT / "ontology/core"
LEDGER = PROJECT / "migration/workbook-authoring-history-files.csv"
SUCCESSOR = (HERE / "README.md").relative_to(REPO).as_posix()


def check_history(receipts):
    originals = {SCRIPT_DIR + file for file in SCRIPTS}
    assert len(receipts) == len(originals)
    assert {row["predecessor_path"] for row in receipts} == originals, "Incorrect predecessor paths"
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


def check_ledger(ledger, originals):
    assert len(ledger) == len(originals) and {row["path"] for row in ledger} == originals, "Incorrect workbook ledger paths"
    for row in ledger:
        assert row["target_path"] == SUCCESSOR and row["reason"].strip(), "Incorrect successor or reason"
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded"), "Incorrect workbook disposition"
        assert row["basis"] == "DSBP-DEC-0260 (file exclusion awaits owner approval)", "Incorrect workbook approval basis"
        assert not any(row[field] for field in HELPER["COLUMNS"][-4:]), "Workbook ledger has a scan finding"


def test_workbook_tool_history_has_one_ledger_row_per_original(receipts):
    check_history(receipts)
    ledger = HELPER["collect"]([LEDGER])
    originals = {row["predecessor_path"] for row in receipts}
    check_ledger(ledger, originals)
    resolved, missing, findings = HELPER["audit"](ledger, originals, REPO)
    assert not missing and not findings
    assert resolved == ledger


@pytest.mark.parametrize(("field", "value", "message"), [
    ("sha256", "0" * 64, "Incorrect predecessor digest"),
    ("git_mode", "100755", "Incorrect predecessor mode"),
    ("predecessor_path", SCRIPT_DIR + "unrelated.py", "Incorrect predecessor paths"),
])
def test_workbook_tool_history_refuses_changed_receipts(receipts, field, value, message):
    if field == "git_mode" and receipts[0][field] == value:
        value = "100644"
    receipts[0][field] = value
    with pytest.raises(AssertionError, match=message):
        check_history(receipts)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("path", SCRIPT_DIR + "unrelated.py", "Incorrect workbook ledger paths"),
    ("target_path", "missing.md", "Incorrect successor or reason"),
    ("disposition", "exclude", "Incorrect workbook disposition"),
    ("basis", "approved", "Incorrect workbook approval basis"),
    ("env_names", "unexpected-name", "Workbook ledger has a scan finding"),
])
def test_workbook_tool_history_refuses_changed_ledger(receipts, field, value, message):
    ledger = HELPER["collect"]([LEDGER])
    ledger[0][field] = value
    with pytest.raises(AssertionError, match=message):
        check_ledger(ledger, {row["predecessor_path"] for row in receipts})


def test_workbook_history_preserves_the_original_boundary():
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    assert BASELINE in readme
    assert "for the owner's exclusion review" in readme
    assert "The current form uses its own request schema" in readme
    report = readme + LEDGER.read_text(encoding="utf-8") + (HERE / "history.csv").read_text(encoding="utf-8")
    assert not any(pattern.search(report) for _, pattern, _ in read_terms()), "Company term in workbook history"


def test_history_links_reach_the_documented_current_routes():
    navigation = runpy.run_path(str(HERE.parent / "B128-kpi-decision-history/test_kpi_decision_history.py"))
    report = (HERE / "README.md").read_text(encoding="utf-8")
    links = navigation["history_links"](report)
    fragments = {link.partition("#")[2] for link in links if "#" in link}
    assert {"predecessor-core-facts", "change-the-owning-graph", "check-a-filled-form"} <= fragments
    for link in links:
        navigation["check_link"](REPO, SUCCESSOR, link)


def test_partial_workbook_exclusion_receipt_fails_the_release_gate(monkeypatch):
    ledger = HELPER["collect"]([LEDGER])
    verify = HELPER["verify_owner_exclusions"]
    approved = HELPER["APPROVED_EXCLUSIONS"]
    selected = HELPER["baseline_git"](REPO, "rev-parse", "HEAD").decode().strip()
    partial = HELPER["map_text"](HELPER["excluded_rows"](ledger[:-1])).encode("utf-8")
    monkeypatch.setitem(verify.__globals__, "committed_blob", lambda *_: partial)
    with pytest.raises(ValueError, match="approved exclusion list differs"):
        verify(ledger, REPO, selected, {approved})



def test_published_fact_history_links_the_inherited_identifier_to_the_current_fact():
    cli = HERE.parent / "B66-release-file-map/verify_core_fact_history.py"
    result = subprocess.run([sys.executable, str(cli)], capture_output=True, text=True, check=True)
    assert "640" in result.stdout
    with (PROJECT / "migration/core-fact-map.csv").open(newline="", encoding="utf-8") as stream:
        row, = [row for row in csv.DictReader(stream) if row["new_iri"] == str(FACT)]
    assert row["status"] == "retained" and row["baseline_iri"].endswith("CM-1-3-7-3--governedBy--CM-1-3-7-4")


@pytest.fixture()
def delta(tmp_path):
    working = Graph().parse(CORE / "core.ttl")
    graph = working
    process = graph.value(FACT, DS.factSubject, any=False)
    predicate = graph.value(FACT, DS.factPredicate, any=False)
    old_target = graph.value(FACT, DS.factObject, any=False)
    note = graph.value(process, SKOS.scopeNote, any=False)
    revised_note = Literal(f"{note} Record discrepancies.", lang=note.language)
    previous_fact = set(graph.triples((FACT, None, None)))
    replacement = {(CORRECTED_FACT, key, OTHER_TARGET if key == DS.factObject else value)
                   for _, key, value in previous_fact}
    old = previous_fact | {(process, predicate, old_target), (process, SKOS.scopeNote, note)}
    new = replacement | {(process, predicate, OTHER_TARGET), (process, SKOS.scopeNote, revised_note)}
    for name, statements in (("remove.ttl", old), ("add.ttl", new)):
        patch = Graph()
        for statement in statements:
            patch.add(statement)
        patch.serialize(tmp_path / name, format="turtle")
    return graph, process, old, new


def test_current_delta_records_replacement_fact_and_validates_migration(delta, tmp_path):
    graph, process, old, new = delta
    before = set(graph)
    apply = runpy.run_path(str(HERE.parent / "B87-nomination-information-flow/build_candidate.py"))["apply_changes"]
    assert apply(graph, tmp_path, "editorial test") == {str(FACT), str(CORRECTED_FACT), str(process)}
    expected = (before - old) | new
    assert set(graph) == expected

    baseline = load(BASELINE_CORE)
    migration = PROJECT / "migration"
    process_map = read_map(migration / "core-process-map.csv")
    fact_map = read_map(migration / "core-fact-map.csv")
    removals = set(read_removals(migration / "core-removals.txt"))
    assert any("retained but its" in item for item in facts_dispositioned(baseline, fact_map, graph, process_map))
    assert any("CM-1-3-7-3 governedBy CM-1-3-7-4 is gone" in item
               for item in relationships_kept(baseline, graph, process_map, removals))
    inherited, = [row for row in fact_map if row["new_iri"] == str(FACT)]
    inherited.update(status="excluded", new_iri="", note="Example reviewed correction. The replacement has its own fact ID.")
    removals.add("CM-1-3-7-3 governedBy CM-1-3-7-4")
    assert facts_dispositioned(baseline, fact_map, graph, process_map) == []
    assert relationships_kept(baseline, graph, process_map, removals) == []

    stage = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    shapes = Graph().parse(CORE / "core-shapes.ttl")
    okay, _, report = validate(stage(graph), shacl_graph=shapes, focus_nodes=[str(CORRECTED_FACT), str(process)])
    assert okay, report
    with pytest.raises(ValueError, match="does not match"):
        apply(graph, tmp_path, "editorial test")
    assert set(graph) == expected


def test_validation_refuses_a_direct_relationship_without_its_matching_fact(delta):
    graph, process, _, new = delta
    new_direct, = [triple for triple in new if triple[0] == process and triple[1] != SKOS.scopeNote]
    graph.add(new_direct)
    okay, results, report = validate(graph, shacl_graph=Graph().parse(CORE / "core-shapes.ttl"),
                                     focus_nodes=[str(FACT), str(process)])
    assert not okay, report
    assert any("Every canonical relationship triple has a canonical fact node" in str(message)
               for message in results.objects(None, SH.resultMessage))


def test_current_delta_refuses_a_stale_predecessor_without_editing(delta, tmp_path):
    graph, _, old, _ = delta
    statement, = [triple for triple in old if triple[:2] == (FACT, DS.factObject)]
    graph.remove(statement)
    before = set(graph)
    apply = runpy.run_path(str(HERE.parent / "B87-nomination-information-flow/build_candidate.py"))["apply_changes"]
    with pytest.raises(ValueError, match="does not match"):
        apply(graph, tmp_path, "editorial test")
    assert set(graph) == before


def test_current_delta_refuses_an_already_present_addition(delta, tmp_path):
    graph, process, old, new = delta
    addition, = [triple for triple in new if triple[0] == process and triple[1] != SKOS.scopeNote]
    graph.add(addition)
    before = set(graph)
    assert old <= before
    apply = runpy.run_path(str(HERE.parent / "B87-nomination-information-flow/build_candidate.py"))["apply_changes"]
    with pytest.raises(ValueError, match="does not match"):
        apply(graph, tmp_path, "editorial test")
    assert set(graph) == before


def test_current_intake_checker_uses_its_own_fields_and_signatures():
    intake_dir = PROJECT / "intake"
    cat = classification.apply(catalogue.load(intake_dir))
    request = answers.read_json(intake_dir / "examples/sample-blend-planning.process-map-request.json")
    working = Graph().parse(CORE / "core.ttl")
    kpi = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    lists = {name: [] for name in cat.ontology_lists}
    lists.update(build_picklists.pick_lists(working, kpi))
    picklist_settings.apply_settings({"lists": lists}, cat.pick_lists)
    data = {"lists": lists}
    assert checker.check(cat, data, request).complete
    request.answers["stage3c_status"] = ["complete"]
    request.sign_offs.pop("architect")
    report = checker.check(cat, data, request)
    assert not report.complete
    assert any("stage3c_status is not an answer field" in item for item in report.blocking)
    assert any("Architect has not signed" in item for item in report.blocking)
