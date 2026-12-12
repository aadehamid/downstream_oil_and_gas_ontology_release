"""Check the copied skill content, preserved modes and exact predecessor coverage."""

import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b71_skills", HERE / "stage_skills.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


def test_stage_copies_pinned_blobs_and_maps_every_predecessor_skill_file(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    bundle.git(shared, "init", "-q")
    bundle.git(shared, "config", "core.autocrlf", "false")
    baseline = bundle.tracked(bundle.REPO, bundle.BASELINE, "skills")
    changed = "skills/ontology/SKILL.md"
    for source, target in bundle.SKILL_ROOTS.items():
        for path, (mode, blob) in baseline.items():
            if not path.startswith(target + "/") or path in bundle.LOCAL_COPIES:
                continue
            output = shared / (source + path.removeprefix(target))
            output.parent.mkdir(parents=True, exist_ok=True)
            contents = bundle.git(bundle.REPO, "cat-file", "blob", blob)
            output.write_bytes(contents + b"\nChanged in the approved example.\n" if path == changed else contents)
            output.chmod(int(mode, 8) & 0o777)
    copier = shared / bundle.PORTABLE_COPIER
    copier.parent.mkdir()
    copier.write_text(
        """from argparse import ArgumentParser
from pathlib import Path
import subprocess

parser = ArgumentParser()
parser.add_argument("--source")
parser.add_argument("--commit")
parser.add_argument("--out", type=Path)
parser.add_argument("--skill", action="append")
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
for skill in args.skill:
    root = "skills/writing/" if skill == "clear-writing" else "skills/data/"
    origin = root + skill
    entries = subprocess.check_output(
        ["git", "-C", args.source, "ls-tree", "-rz", args.commit, "--", origin]
    ).split(b"\\0")
    for entry in filter(None, entries):
        details, path = entry.decode().split("\\t")
        if path.endswith("/maintainer-only.txt"):
            continue
        mode, _, blob = details.split()
        data = subprocess.check_output(["git", "-C", args.source, "cat-file", "blob", blob])
        output = args.out / skill / path.removeprefix(origin + "/")
        if args.check:
            assert output.read_bytes() == data
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
            output.chmod(int(mode, 8) & 0o777)
""",
        encoding="utf-8",
    )
    (shared / "skills/data/rdf-store/maintainer-only.txt").write_text("fixture marker")
    bundle.git(shared, "add", "skills", str(copier.relative_to(shared)))
    for source, target in bundle.SKILL_ROOTS.items():
        for path, (mode, _) in baseline.items():
            if mode == "100755" and path.startswith(target + "/") and path not in bundle.LOCAL_COPIES:
                bundle.git(shared, "update-index", "--chmod=+x", source + path.removeprefix(target))

    bundle.git(shared, "-c", "user.name=fixture", "-c", "user.email=fixture@example.org",
               "commit", "-qm", "Fixture skill source")
    head = bundle.git(shared, "rev-parse", "HEAD").decode().strip()
    hex_ref = "a" * 40
    bundle.git(shared, "update-ref", "refs/heads/" + hex_ref, head)
    with pytest.raises(ValueError, match="must identify (a|the) commit"):
        bundle.stage(shared, hex_ref, tmp_path / "false-pin")
    assert not (tmp_path / "false-pin").exists()
    # The selected commit must supply the tool, even if its working copy has changed.
    copier.write_text('raise SystemExit("uncommitted change")')
    out = tmp_path / "bundle"
    assert bundle.stage(shared, head, out) == len(baseline)
    receipt_bytes = (out / "migration/skills-source.json").read_bytes()
    parsed = json.loads(receipt_bytes)
    assert parsed["preview"] is True
    assert b"\r\n" not in receipt_bytes
    manifest = parsed["files"]
    with (out / "migration/skills-files.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["path"]: row for row in csv.DictReader(stream)}
    assert rows.keys() == baseline.keys()
    assert not (out / "skills/rdf-store/maintainer-only.txt").exists()
    assert rows[changed]["disposition"] == "migrate-generalized"
    assert {path for path, row in rows.items() if row["disposition"] != "migrate-as-is"} == {changed}
    for entry in manifest:
        file = out / entry["path"]
        assert hashlib.sha256(file.read_bytes()).hexdigest() == entry["sha256"]
        if os.name != "nt":
            assert file.stat().st_mode & 0o777 == int(entry["mode"], 8) & 0o777
    with pytest.raises(ValueError, match="already exists"):
        bundle.stage(shared, head, out)

    receipt = tmp_path / "expected-source.json"
    receipt.write_bytes((out / "migration/skills-source.json").read_bytes())
    with pytest.raises(ValueError, match="only in a preview package"):
        bundle.verify(out, receipt)
    assert bundle.verify(out, receipt, allow_preview=True) == {
        entry["path"]: entry["mode"] for entry in manifest
    }

    bundle.git(shared, "restore", bundle.PORTABLE_COPIER)
    guide_test = "skills/ontology/scripts/test_playbook_guide.py"
    old_test = "skills/data/ontology/scripts/test_playbook_guide.py"
    bundle.git(shared, "rm", old_test)
    bundle.git(shared, "-c", "user.name=fixture", "-c", "user.email=fixture@example.org",
               "commit", "-qm", "Omit a predecessor check without a replacement")
    missing = bundle.git(shared, "rev-parse", "HEAD").decode().strip()
    with pytest.raises(ValueError, match="explicit disposition: " + guide_test):
        bundle.stage(shared, missing, tmp_path / "missing")
    assert not (tmp_path / "missing").exists()
    for old, new in bundle.MAINTAINER_TESTS.items():
        content = bundle.git(shared, "show", f"{head}:{old_test}") if old == guide_test else (
            bundle.git(bundle.REPO, "show", f"{bundle.BASELINE}:{old}")
        )
        (shared / new).write_bytes(content)
        bundle.git(shared, "add", new)
    bundle.git(shared, "-c", "user.name=fixture", "-c", "user.email=fixture@example.org",
               "commit", "-qm", "Move project-specific check to maintainer CI")
    moved = bundle.git(shared, "rev-parse", "HEAD").decode().strip()
    reviewed = tmp_path / "reviewed"
    assert bundle.stage(shared, moved, reviewed, reviewed_source=True) == len(baseline)
    reviewed_receipt = reviewed / "migration/skills-source.json"
    assert bundle.MAINTAINER_TESTS.keys().isdisjoint(bundle.verify(reviewed, reviewed_receipt))
    with (reviewed / "migration/skills-files.csv").open(encoding="utf-8", newline="") as stream:
        superseded = {row["path"]: row for row in csv.DictReader(stream) if row["disposition"] == "superseded"}
    assert superseded.keys() == bundle.MAINTAINER_TESTS.keys()
    for old, row in superseded.items():
        assert row["target_path"] == bundle.BUNDLE_AUDITOR
        assert moved in row["basis"]
        assert bundle.MAINTAINER_TESTS[old] in row["basis"]

    changed_maintainer_path = bundle.MAINTAINER_TESTS[guide_test]
    changed_maintainer_file = shared / changed_maintainer_path
    changed_maintainer_file.write_bytes(changed_maintainer_file.read_bytes() + b"\n# Changed in source CI.\n")
    bundle.git(shared, "add", changed_maintainer_path)
    bundle.git(shared, "-c", "user.name=fixture", "-c", "user.email=fixture@example.org",
               "commit", "-qm", "Update one maintainer check")
    updated_pin = bundle.git(shared, "rev-parse", "HEAD").decode().strip()
    refreshed = tmp_path / "refreshed"
    approved_ledger = reviewed / "migration/skills-files.csv"
    assert bundle.stage(shared, updated_pin, refreshed, approved_exclusions=approved_ledger) == len(baseline)
    with (refreshed / "migration/skills-files.csv").open(encoding="utf-8", newline="") as stream:
        refreshed_rows = {row["path"]: row for row in csv.DictReader(stream)}
    assert refreshed_rows[guide_test]["basis"] == (
        f"DSBP-DEC-0035; source commit {updated_pin}; {changed_maintainer_path}"
    )
    html_test = "skills/scripts/test_playbook_html.py"
    assert refreshed_rows[html_test] == superseded[html_test]
    refreshed_receipt = json.loads((refreshed / "migration/skills-source.json").read_bytes())
    assert any(file["source_commit"] == updated_pin for file in refreshed_receipt["files"])

    changed_file = out / changed
    original = changed_file.read_bytes()
    changed_file.write_bytes(original + b"unreviewed content")
    with pytest.raises(ValueError, match="differs from its receipt"):
        bundle.verify(out, receipt, allow_preview=True)
    changed_file.write_bytes(original)

    unexpected = out / "skills" / "unrecorded.py"
    unexpected.touch()
    with pytest.raises(ValueError, match="Unrecorded files: skills/unrecorded.py"):
        bundle.verify(out, receipt, allow_preview=True)
    unexpected.unlink()

    if os.name != "nt":
        changed_file.chmod(0o755 if changed_file.stat().st_mode & 0o111 == 0 else 0o644)
        with pytest.raises(ValueError, match="wrong Git mode"):
            bundle.verify(out, receipt, allow_preview=True)


def test_checked_in_skill_dispositions_match_the_source_receipt():
    migration = bundle.REPO / "ds_business_process/migration"
    receipt = json.loads((migration / "skills-source.json").read_bytes())
    assert type(receipt["preview"]) is bool
    files = {row["path"]: row for row in receipt["files"]}
    with (migration / "skills-files.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    predecessor = bundle.tracked(bundle.REPO, bundle.BASELINE, "skills")
    assert len(rows) == len(predecessor)
    assert {row["path"] for row in rows} == predecessor.keys()
    for row in rows:
        if row["disposition"] == "superseded":
            assert row["path"] in bundle.MAINTAINER_TESTS
            assert row["target_path"] == bundle.BUNDLE_AUDITOR
            assert row["path"] not in files
            continue
        assert row["target_path"] == row["path"]
        entry = files[row["path"]]
        assert entry["mode"] in {"100644", "100755"}
        assert entry["source_commit"] in row["basis"]


def test_verify_refuses_a_symbolic_link_as_the_source_receipt(tmp_path):
    receipt = tmp_path / "original.json"
    receipt.write_text("{}")
    alias = tmp_path / "linked.json"
    try:
        alias.symlink_to(receipt)
    except (NotImplementedError, OSError):
        pytest.skip("creating a symlink requires filesystem support")
    with pytest.raises(ValueError, match="source skill receipt must be a regular file"):
        bundle.verify(tmp_path, alias)
