"""Require each observed store to match an independently verified package."""

import json
import sys
from pathlib import Path

import pytest

import sync_store_reports as sync


COMMIT = "release-commit"
RDF_HASH = "1" * 64
GRAPH_HASH = "2" * 64
REPORT_HASH = "3" * 64


@pytest.fixture
def reports(tmp_path, monkeypatch):
    rdf = {"expected_hash": RDF_HASH, "actual_hash": RDF_HASH, "hashes_equal": True,
           "expected_quads": 2, "actual_quads": 2, "graph_counts": {"urn:graph": [2, 2]}}
    neo = {"sourceCommit": COMMIT, "loadReportSha256": REPORT_HASH, "expectedGraphHash": GRAPH_HASH,
           "actualGraphHash": GRAPH_HASH, "planned": False, "matches": True, "nodes": 2, "relationships": 1}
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
    return sync.reconcile(Path("bundle"), Path("index"), Path("run"), Path("load"), paths)


def test_reconciliation_requires_each_store_on_the_same_verified_selection(reports):
    result = reconcile(reports)
    assert result["passed"]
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
                            model_dataset=Path("model.nq"), model_sha256=digest)
    assert result["modelOverlay"] == expected
    assert result["passed"] is (role is None)
    if role is not None:
        assert result["stores"][role]["status"] == reason
