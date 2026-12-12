"""Require each observed store to match an independently verified package."""

from hashlib import sha256
import json
import sys
from pathlib import Path

import pytest

import sync_store_reports as sync
from neo4j_model_lifecycle import TECHNICAL
from project_technical_graph import project as project_technical
from rehearse_neo4j import save_technical_store_checks
from technical_rdf_stores import read_technical_dataset
from test_load_fuseki import rdfstore, write_model_selection
from test_technical_deployment_mapping import approved
from test_technical_execution_evidence import recorded
from test_technical_rdf_stores import selection


COMMIT = "release-commit"
RDF_HASH = "1" * 64
GRAPH_HASH = "2" * 64
REPORT_HASH = "3" * 64


@pytest.fixture
def reports(tmp_path, monkeypatch):
    rdf = {"expected_hash": RDF_HASH, "actual_hash": RDF_HASH, "hashes_equal": True,
           "expected_quads": 2, "actual_quads": 2, "graph_counts": {"urn:graph": [2, 2]}}
    neo = {"sourceCommit": COMMIT, "loadReportSha256": REPORT_HASH, "expectedGraphHash": GRAPH_HASH,
           "actualGraphHash": GRAPH_HASH, "planned": False, "matches": True, "nodes": 2, "relationships": 1,
           "overlayPresence": {"logicalModel": False, "technicalGraph": False}}
    values = {"neo4j-source": dict(neo, databaseId="source-db"),
              "neo4j-copy": dict(neo, databaseId="copy-db"),
              "fuseki": dict(rdf, commit=COMMIT, action="check", preview=False),
              "databricks": dict(rdf, source_commit=COMMIT, action="check", present=True, published=False)}

    class RDFStore:
        @staticmethod
        def compare(expected, actual):
            assert expected is actual
            return True, rdf

    monkeypatch.setattr(sync, "release_dataset", lambda *a, **kw: (object(), COMMIT, RDFStore()))
    monkeypatch.setattr(sync.check_neo4j_projection, "check", lambda *a, **kw: neo)
    paths = {role: tmp_path / f"{role}.json" for role in values}
    for role, path in paths.items():
        path.write_text(json.dumps(values[role]))
    return paths


def reconcile(paths):
    return sync.reconcile(Path("bundle"), Path("index"), Path("run"), Path("load"), paths,
                          without_logical_model=True, without_technical_graph=True)


def test_reconciliation_requires_each_store_on_the_same_verified_selection(reports):
    result = reconcile(reports)
    assert result["passed"]
    assert result["overlaySelection"] == {"logicalModel": "excluded", "technicalGraph": "excluded"}
    assert result["sourceCommit"] == COMMIT and result["preview"] is False
    assert set(result["stores"]) == set(sync.ROLES)
    assert all(row["status"] == "current" and len(row["reportSha256"]) == 64
               for row in result["stores"].values())


@pytest.mark.parametrize(("role", "change", "reason"), [
    ("neo4j-copy", {"loadReportSha256": "wrong"}, "different-selection"),
    ("neo4j-source", {"actualGraphHash": "same counts, different edges"}, "different-content"),
    ("neo4j-source", {"planned": True}, "missing-observation"),
    ("neo4j-copy", {"databaseId": "source-db"}, "same-database-as-source"),
    ("neo4j-copy", {"databaseId": " source-db "}, "missing-observation"),
    ("neo4j-copy", {"databaseId": " "}, "missing-observation"),
    ("fuseki", {"commit": "older"}, "different-selection"),
    ("fuseki", {"expected_hash": "different-pins"}, "different-selection"),
    ("fuseki", {"action": "load"}, "missing-observation"),
    ("fuseki", {"expected_quads": 3}, "different-content"),
    ("fuseki", {"actual_quads": 2.0}, "different-content"),
    ("fuseki", {"graph_counts": {"urn:graph": [2.0, 2]}}, "different-content"),
    ("databricks", {"published": True}, "missing-observation"),
    ("databricks", {"graph_counts": {"urn:other-graph": [2, 2]}}, "different-content"),
])
def test_matching_counts_or_success_flags_do_not_mask_store_drift(reports, role, change, reason):
    path = reports[role]
    previous = json.loads(path.read_text())
    path.write_text(json.dumps(previous | change))
    result = reconcile(reports)
    assert not result["passed"]
    assert result["stores"][role]["status"] == reason


@pytest.mark.parametrize(("presence", "reason"), [
    (None, "missing-model-presence-observation"),
    ({"logicalModel": False}, "missing-technical-presence-observation"),
    ({"logicalModel": True, "technicalGraph": False}, "unexpected-model-content"),
    ({"logicalModel": False, "technicalGraph": True}, "unexpected-technical-content"),
])
def test_refuses_excluded_overlay_content_or_unobserved_presence(reports, presence, reason):
    path = reports["neo4j-copy"]
    payload = json.loads(path.read_text())
    payload["overlayPresence"] = presence
    path.write_text(json.dumps(payload))
    result = reconcile(reports)
    assert not result["passed"]
    assert result["stores"]["neo4j-copy"]["status"] == reason


def test_requires_all_four_store_receipts(reports):
    reports.pop("neo4j-copy")
    with pytest.raises(ValueError, match="four stores"):
        reconcile(reports)


def test_missing_observation_preserves_the_other_results(reports):
    reports["neo4j-copy"] = None
    result = reconcile(reports)
    assert not result["passed"]
    assert result["stores"]["neo4j-copy"] == {"status": "missing-observation", "reportSha256": None}
    assert all(result["stores"][role]["status"] == "current" for role in
               ("neo4j-source", "fuseki", "databricks"))


def test_no_observations_never_passes(reports):
    result = reconcile(dict.fromkeys(reports))
    assert not result["passed"]
    assert all(row == {"status": "missing-observation", "reportSha256": None}
               for row in result["stores"].values())


def test_cli_omitted_report_exits_with_an_unpassed_summary(reports, monkeypatch, capsys):
    command = ["sync_store_reports.py", "--release-tree", "bundle", "--index", "index",
               "--projection", "run", "--load-report", "load"]
    for role in ("neo4j-source", "fuseki", "databricks"):
        command.extend(("--" + role, str(reports[role])))
    monkeypatch.setattr(sys, "argv", command)
    assert sync.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["passed"]
    assert result["stores"]["neo4j-copy"]["status"] == "missing-observation"
    assert result["stores"]["databricks"]["status"] == "current"


def test_cli_needs_each_overlay_selected_or_excluded_even_when_all_stores_are_current(
        reports, monkeypatch, capsys):
    command = ["sync_store_reports.py", "--release-tree", "bundle", "--index", "index",
               "--projection", "run", "--load-report", "load"]
    for role, path in reports.items():
        command.extend(("--" + role, str(path)))
    monkeypatch.setattr(sys, "argv", command)
    assert sync.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["overlaySelection"] == {"logicalModel": "not-selected", "technicalGraph": "not-selected"}
    assert all(row["status"] == "current" for row in result["stores"].values())

    monkeypatch.setattr(sys, "argv", [*command, "--without-logical-model"])
    assert sync.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["overlaySelection"] == {"logicalModel": "excluded", "technicalGraph": "not-selected"}

    monkeypatch.setattr(sys, "argv", [*command, "--without-logical-model", "--without-technical-graph"])
    assert sync.main() == 0
    assert json.loads(capsys.readouterr().out)["passed"]


@pytest.mark.parametrize(("name", "prefix"), [
    ("without_logical_model", "model"), ("without_technical_graph", "technical"),
])
def test_reconciliation_refuses_to_select_and_exclude_the_same_overlay(reports, name, prefix):
    options = {name: True, f"{prefix}_dataset": Path("overlay.nq"), f"{prefix}_sha256": "f" * 64}
    with pytest.raises(ValueError, match="Select or exclude"):
        sync.reconcile(Path("bundle"), Path("index"), Path("run"), Path("load"), reports, **options)


def test_cli_unreadable_supplied_report_exits_as_an_input_error(reports, monkeypatch, capsys):
    argv = ["sync_store_reports.py", "--release-tree", "bundle", "--index", "index",
            "--projection", "run", "--load-report", "load", "--neo4j-copy", str(reports["neo4j-copy"])]
    reports["neo4j-copy"].unlink()
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as error:
        sync.main()
    assert error.value.code == 2
    assert not capsys.readouterr().out


@pytest.mark.parametrize(("role", "change", "reason"), [
    (None, None, None),
    ("neo4j-copy", {"modelOverlay": None}, "missing-model-observation"),
    ("neo4j-source", {"expected": {}}, "different-model-selection"),
    ("neo4j-copy", {"observed": {"content_sha256": "same count but edited graph"}}, "different-model-content"),
    ("neo4j-source", {"observed": {"inbound": True}}, "different-model-content"),
    ("databricks", {"model_dataset_sha256": "previous selection"}, "different-model-selection"),
])
def test_overlays_require_the_model_digest_and_observed_content(reports, monkeypatch, role, change, reason):
    digest = "d" * 64
    projected = {"nodes": [{"labels": ["LogicalModel", "Model"], "props": {"uri": "urn:model"}}], "edges": []}
    expected = sync.expectation({"source_commit": COMMIT, "model_dataset_sha256": digest, **projected})
    actual = dict(expected, inbound=False, empty=False, content_sha256=expected["marker"]["content_sha256"])
    monkeypatch.setattr(sync, "read_model_dataset", lambda *a: "verified-model")
    monkeypatch.setattr(sync, "with_model_graphs", lambda base, model, library: base if model == "verified-model" else None)
    monkeypatch.setattr(sync, "project", lambda model, library: projected if model == "verified-model" else None)
    for key, path in reports.items():
        data = json.loads(path.read_text())
        if key.startswith("neo4j"):
            overlay = {"expected": expected, "observed": actual, "matches": True}
            if key == role:
                if "modelOverlay" in change:
                    overlay = None
                elif "observed" in change:
                    overlay["observed"] = dict(actual, **change["observed"])
                else:
                    overlay.update(change)
            data["modelOverlay"] = overlay
        else:
            data["model_dataset_sha256"] = digest
            if key == role:
                data.update(change)
        path.write_text(json.dumps(data))
    result = sync.reconcile(Path("bundle"), Path("index"), Path("run"), Path("load"), reports,
                            model_dataset=Path("model.nq"), model_sha256=digest, without_technical_graph=True)
    assert result["modelOverlay"] == expected
    assert result["passed"] is (role is None)
    if role is not None:
        assert result["stores"][role]["status"] == reason


@pytest.mark.parametrize("role, problem, result", [
    (None, None, "current"),
    (None, "with-model", "current"),
    ("neo4j-source", "missing", "missing-technical-observation"),
    ("neo4j-copy", "different-marker", "different-technical-content"),
    ("neo4j-copy", "different-selection", "different-technical-selection"),
    ("fuseki", "different-digest", "different-technical-selection"),
    ("databricks", "different-counts", "different-content"),
])
def test_reconcile_reviewed_technical_graphs(reports, selection, monkeypatch, tmp_path, role, problem, result):
    path, reference_digest, reference, commit, library = selection
    digest = sha256(path.read_bytes()).hexdigest()
    overlay_graph = read_technical_dataset(path, digest, reference, commit, library)
    base = reference
    model_options = {}
    if problem == "with-model":
        model_path = tmp_path / "model.nq"
        model_options = write_model_selection(model_path, "model value", library)
        model_digest = model_options["model_sha256"]
        models = sync.read_model_dataset(model_path, model_digest, library)
        base = sync.with_model_graphs(reference, models, library)
        model_projection = {"nodes": [{"labels": ["LogicalModel"], "props": {"uri": "urn:model"}}], "edges": []}
        monkeypatch.setattr(sync, "project", lambda dataset, rdf_library: model_projection)
        model_expected = sync.expectation({
            "source_commit": commit, "model_dataset_sha256": model_digest, **model_projection,
        })
        model_observed = dict(model_expected, empty=False, inbound=False,
                              content_sha256=model_expected["marker"]["content_sha256"])
    combined = sync.with_named_overlay(base, overlay_graph, library, label="technical")
    _, rdf_expected = library.compare(combined, combined)
    expected = sync.expectation({
        "source_commit": commit, "technical_dataset_sha256": digest, "reference_sha256": reference_digest,
        "loadable_sha256": "c" * 64, **project_technical(overlay_graph, b""),
    }, overlay=TECHNICAL)
    observed = dict(expected, empty=False, inbound=False, content_sha256=expected["marker"]["content_sha256"])

    def expected_neo4j(*args, preview, technical_dataset, technical_sha256):
        assert (preview, technical_dataset, technical_sha256) == (False, path, digest)
        return {"sourceCommit": commit, "loadReportSha256": REPORT_HASH, "expectedGraphHash": GRAPH_HASH,
                "technicalOverlay": {"expected": expected}}

    monkeypatch.setattr(sync.check_neo4j_projection, "check", expected_neo4j)
    monkeypatch.setattr(sync, "release_dataset", lambda *a, **kw: (reference, commit, library))
    for key, receipt in reports.items():
        payload = json.loads(receipt.read_text())
        if key.startswith("neo4j"):
            payload["sourceCommit"] = commit
            payload["technicalOverlay"] = {"expected": expected, "observed": observed, "matches": True}
            if model_options:
                payload["modelOverlay"] = {"expected": model_expected, "observed": model_observed, "matches": True}
        else:
            payload.update(rdf_expected, technical_dataset_sha256=digest, source_commit=commit, commit=commit)
            if model_options:
                payload["model_dataset_sha256"] = model_digest
        if key == role:
            if problem == "missing":
                payload.pop("technicalOverlay")
            elif problem == "different-marker":
                payload["technicalOverlay"]["observed"] = dict(observed, marker={})
            elif problem == "different-selection":
                payload["technicalOverlay"]["expected"] = {}
            elif problem == "different-digest":
                payload["technical_dataset_sha256"] = "0" * 64
            elif problem == "different-counts":
                payload["actual_quads"] = 0
        receipt.write_text(json.dumps(payload))
    if model_options:
        technical_reports, check_digests = {}, {}
        for side, key in (("source", "neo4j-source"), ("target", "neo4j-copy")):
            original = json.loads(reports[key].read_text())
            del original["modelOverlay"], original["technicalOverlay"]
            content = json.dumps(original).encode()
            filename = f"{key}-check.json"
            (tmp_path / filename).write_bytes(content)
            check_digests[filename] = sha256(content).hexdigest()
            technical_reports[side] = {
                "database_id": original["databaseId"],
                "replacement_check": dict(observed, model_companion=model_observed, changed=False,
                                          state="current", database_id=original["databaseId"],
                                          reference_hash=GRAPH_HASH),
            }
            reports[key] = tmp_path / f"{key}-technical-check.json"
        save_technical_store_checks(tmp_path, technical_reports, expected, model_expected, check_digests)
    status = sync.reconcile(Path("bundle"), Path("index"), Path("run"), Path("load"), reports,
                            technical_dataset=path, technical_sha256=digest,
                            without_logical_model=not model_options, **model_options)
    assert status["technicalOverlay"] == expected and status["passed"] is (role is None)
    for key in reports:
        assert status["stores"][key]["status"] == (result if key == role else "current")


@pytest.mark.parametrize("role, field, kind", [
    ("neo4j-copy", "technicalOverlay", "technical"), ("databricks", "technical_dataset_sha256", "technical"),
    ("neo4j-copy", "modelOverlay", "model"), ("fuseki", "model_dataset_sha256", "model"),
])
def test_unselected_overlay_does_not_pass(reports, role, field, kind):
    path = reports[role]
    payload = json.loads(path.read_text())
    payload[field] = "unexpected"
    path.write_text(json.dumps(payload))
    result = reconcile(reports)
    assert result["stores"][role]["status"] == f"different-{kind}-selection"
    assert not result["passed"]
