"""Check the frozen inventory and successor-file requirements."""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("file_migration", HERE / "build_files_map.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def row(old, target, disposition="migrate-generalized", kind="generalized"):
    return {
        **dict.fromkeys(builder.COLUMNS, ""),
        "path": old,
        "target_path": target,
        "disposition": disposition,
        "kind": kind,
        "reason": "Tested predecessor disposition.",
        "basis": "Release criterion.",
    }


def test_known_tree_and_unique_working_dispositions():
    before = builder.baseline_paths(builder.REPO)
    rows = builder.collect(sorted((builder.PROJECT / "migration").glob("*-files.csv")))
    paths = [entry["path"] for entry in rows]
    assert len(before) == 1004
    assert len(paths) == len(set(paths))
    assert set(paths) <= before


def test_package_alias_resolves_only_to_the_verified_target(tmp_path):
    relative = "releases/core/1.0.0-rc.2/shapes.ttl"
    file = tmp_path / relative
    file.parent.mkdir(parents=True)
    file.write_text("shapes")
    rows = [row("old.ttl", "releases/core/shapes.ttl")]
    resolved, missing, findings = builder.audit(
        rows, {"old.ttl"}, tmp_path, tmp_path, {"releases/core/shapes.ttl": relative})
    assert not missing and not findings
    assert resolved[0]["target_path"] == relative
    assert builder.audit(rows, {"old.ttl"}, tmp_path, tmp_path)[2]


def test_reports_each_missing_duplicate_and_unexpected_path(tmp_path):
    target = tmp_path / "valid.txt"
    target.write_text("target")
    (tmp_path / "copy.txt").symlink_to(target)
    rows = [row("one", "valid.txt"), row("one", "copy.txt"), row("unknown", "../outside.txt")]
    _, missing, findings = builder.audit(rows, {"one", "two"}, tmp_path)
    assert missing == ["two"]
    assert findings == [
        "Unknown predecessor path: unknown",
        "Duplicate disposition: one",
        "Missing or unsafe target: one -> copy.txt",
        "Missing or unsafe target: unknown -> ../outside.txt",
    ]


def test_as_is_uses_the_frozen_blob_bytes(monkeypatch, tmp_path):
    target = tmp_path / "current.txt"
    target.write_bytes(b"frozen\n")
    original = bytes(target.read_bytes())
    monkeypatch.setattr(builder, "baseline_git", lambda *args: original)
    rows = [row("old.txt", "current.txt", "migrate-as-is", "as-is")]
    assert not builder.audit(rows, {"old.txt"}, tmp_path)[2]
    target.write_bytes(b"different\n")
    assert builder.audit(rows, {"old.txt"}, tmp_path)[2] == [
        "As-is target differs from the predecessor: old.txt",
    ]


def test_older_ledger_resolves_its_shapes_by_selected_package():
    old = "business_architecture/ontology/releases/lane/1.1.0/shapes.ttl"
    target = "ds_business_process/ontology/lane/lane-shapes.ttl"
    assert builder.package_alias(row(old, target)) == "releases/lane/shapes.ttl"
    assert builder.package_alias(row(old, "ds_business_process/ontology/core/core.ttl")) is None
    assert builder.package_alias(row(old, target, "migrate-as-is")) is None


def test_superseded_rows_can_reference_a_successor_but_exclusions_cannot(tmp_path):
    target = "ds_business_process/migration/current.txt"
    counterpart = tmp_path / target
    counterpart.parent.mkdir(parents=True)
    counterpart.write_text("successor")
    rows = [
        row("one", target, "superseded", "excluded"),
        row("two", "", "superseded", "excluded"),
    ]
    resolved, missing, findings = builder.audit(rows, {"one", "two"}, tmp_path)
    assert not missing and not findings
    assert resolved[0]["target_path"] == target
    counterpart.unlink()
    assert builder.audit(rows, {"one", "two"}, tmp_path)[2] == [f"Missing or unsafe target: one -> {target}"]
    assert builder.audit([row("one", target, "exclude", "excluded")], {"one"}, tmp_path)[2] == [
        "Invalid exclusion: one",
    ]


def test_final_audit_checks_committed_targets_for_migrations_and_supersessions(tmp_path):
    target = "ds_business_process/current.txt"
    artifact = tmp_path / target
    artifact.parent.mkdir()
    artifact.write_text("successor")
    rows = [row("one", target), row("two", target, "superseded", "excluded")]
    assert builder.audit(rows, {"one", "two"}, tmp_path, tracked_targets=set())[2] == [
        f"Target not recorded at the source commit: one -> {target}",
        f"Target not recorded at the source commit: two -> {target}",
    ]
    assert not builder.audit(rows, {"one", "two"}, tmp_path, tracked_targets={target})[2]
