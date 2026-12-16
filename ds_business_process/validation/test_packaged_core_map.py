"""Check packaged_core.run() with the migration map present and absent. The package tools, the publisher checks and
the release checks are stubbed: these tests check which gates run and which parts of V2 read the map."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from ds_business_process.validation import dsbp_checks, packaged_core


class Verifier:
    MODULES = {"core", "kpi", "integration"}
    MAPPING_FILE = "mapping.csv"

    def __init__(self, bundle: Path, index: Path):
        self.bundle, self.index = bundle, index

    def operator_directory(self, path):
        return Path(path)

    def read_operator_file(self, path):
        return Path(path).read_bytes()

    def verify_index_bytes(self, copy, index_bytes, allow_preview):
        return {"commit": "c0ffee", "modules": sorted(self.MODULES),
                "inputs": [{"module": m, "path": f"{m}/{m}.ttl"} for m in sorted(self.MODULES)],
                "packageRecords": {"core": {"shapes": {"path": "core/shapes.ttl"}}}}

    def read_package_file(self, copy, path):
        return ""  # an empty Turtle document


@pytest.fixture
def harness(tmp_path, monkeypatch):
    bundle, index = tmp_path / "bundle", tmp_path / "index.json"
    bundle.mkdir()
    (bundle / "receipt").write_text("r\n", encoding="utf-8")
    index.write_text("{}\n", encoding="utf-8")
    audit = SimpleNamespace(
        package_index_builder=lambda: Verifier(bundle, index),
        bundle_receipt=lambda path: "receipt",
        verify_package_artifacts=lambda copy, selection, verifier: None)
    replay = SimpleNamespace(run=lambda copy, index, preview: None)
    monkeypatch.setattr(packaged_core, "import_package_tools", lambda: (audit, replay))
    monkeypatch.setattr(packaged_core, "clean_selection", lambda audit, repo: "c0ffee")
    monkeypatch.setattr(packaged_core, "kpi_catalogue_findings", lambda graph, namespace: ["kpi"])
    monkeypatch.setattr(packaged_core, "fibo_mapping_findings", lambda *args: ["fibo"])
    monkeypatch.setattr(packaged_core.core_iof, "verify", lambda mapping, candidate: ["iof"])
    monkeypatch.setattr(packaged_core, "archived_stubs", lambda *args: set())
    called: list[str] = []
    runs: list[tuple[list[str], list[str]]] = []

    def check(name):
        def fn(*args, **kwargs):
            called.append(name)
            return []
        return fn

    def read_map(path):
        called.append(f"read:{Path(path).name}")
        return []

    def run(gates, skip):
        runs.append((list(gates), list(skip)))
        return dsbp_checks._run(gates, skip)

    checks = SimpleNamespace(
        DSBP="https://example.org/dsbp/", BASELINE_CORE="b", WORKING_CORE="w", RELEASES=Path("releases"),
        load=lambda path: None, read_map=read_map, read_approved=lambda path: set(), read_removals=lambda path: set(),
        _run=run, **{name: check(name) for name in (
            "nothing_lost", "terms_moved", "sources_moved", "facts_dispositioned", "integration_terms_moved",
            "only_approved_changed", "baseline_untouched", "structure", "company_neutral", "evidence",
            "relationships_kept", "logic")})
    return SimpleNamespace(checks=checks, called=called, runs=runs, bundle=bundle, index=index)


def run(harness, monkeypatch, has_map):
    monkeypatch.setattr(packaged_core.migration_map, "present", lambda folder=None: has_map)
    return packaged_core.run(harness.checks, harness.bundle, harness.index, preview=False)


def test_without_the_map_v3_v6_v7_are_skipped_and_v2_keeps_the_packaged_mappings(harness, monkeypatch, capsys):
    result = run(harness, monkeypatch, has_map=False)
    out = capsys.readouterr().out
    assert harness.runs == [(["V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8", "V9"], ["V3", "V6", "V7"])]
    assert packaged_core.migration_map.REASON in out
    for gate in ("V3", "V6", "V7"):
        assert f"{gate}: skipped" in out
    assert "V2: FAIL (5)" in out  # the packaged mappings and publisher checks: iof, kpi, fibo and two qudt notes
    assert not [c for c in harness.called if c.startswith("read:")]
    assert not {"nothing_lost", "terms_moved", "sources_moved", "facts_dispositioned", "integration_terms_moved",
                "only_approved_changed", "evidence", "relationships_kept"} & set(harness.called)
    assert {"baseline_untouched", "structure", "company_neutral", "logic"} <= set(harness.called)
    assert result == 1


def test_with_the_map_all_nine_gates_run_with_the_map_checks(harness, monkeypatch, capsys):
    run(harness, monkeypatch, has_map=True)
    out = capsys.readouterr().out
    assert harness.runs == [(["V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8", "V9"], [])]
    assert "skipped" not in out and packaged_core.migration_map.REASON not in out
    assert {"read:core-process-map.csv", "read:core-term-map.csv", "read:core-source-map.csv",
            "read:core-fact-map.csv", "read:integration-term-dispositions.csv"} <= set(harness.called)
    assert {"nothing_lost", "terms_moved", "sources_moved", "facts_dispositioned", "integration_terms_moved",
            "only_approved_changed", "evidence", "relationships_kept", "baseline_untouched", "structure",
            "company_neutral", "logic"} <= set(harness.called)
