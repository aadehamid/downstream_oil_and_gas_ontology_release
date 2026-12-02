"""Tests for batch_suite.py: the list of the batches' tests that scripts/check.sh reads, and the frozen batches that
DSBP_FROZEN=1 does not rebuild (DSBP-DEC-0103)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import batch_suite as s  # noqa: E402


def test_the_list_holds_each_batch_s_tests_in_batch_order():
    tests = s.tests()
    assert tests[0] == "ds_business_process/batches/B3-structure/test_check_expected.py"
    assert tests[1] == "ds_business_process/batches/B5-definitions/test_build_candidate.py"
    assert tests.index("ds_business_process/batches/B9-process-moves/test_b9_process_moves.py") < \
        tests.index("ds_business_process/batches/B10-labels/test_b10_labels.py")
    assert sorted(set(tests)) == sorted(tests)
    assert {Path(t).parent.name for t in tests} == {b.name for b in s.batches()}


def test_the_command_prints_the_list_with_unix_line_ends():
    out = subprocess.run([sys.executable, str(HERE / "batch_suite.py"), "tests"], capture_output=True, check=True).stdout
    assert b"\r" not in out and out.decode("utf-8").split("\n")[:-1] == s.tests()


def fresh() -> dict[str, str]:
    """The manifest's hashes as `freeze` would write them now: the shared files it names, and every frozen folder's
    files."""
    held = s.read_manifest().hashes
    shared = {p: s.sha256(p) for p in held if not p.startswith("ds_business_process/batches/B")}
    folders = {p: s.sha256(p) for b in s.batches() if b.name in s.frozen_batches(held) for p in s.folder_files(b)}
    return {**shared, **folders}


def test_the_manifest_freezes_earlier_batches_and_never_the_newest():
    m = s.read_manifest()
    frozen = s.frozen_batches(m.hashes)
    names = [b.name for b in s.batches()]
    assert frozen and frozen == names[:len(frozen)] and names[-1] not in frozen
    everything = {f"ds_business_process/batches/{n}/x": "0" for n in names}
    assert s.frozen_batches(everything) == names[:-1]
    assert "ds_business_process/validation/dsbp_checks.py" in m.hashes
    every = list(m.hashes) + list(m.reads) + [p for paths in m.drops.values() for p in paths]
    assert not [p for p in every if "__pycache__" in p or p.endswith(".pyc")]  # the trace opened sources only
    assert set(p for paths in m.drops.values() for p in paths) == set(m.reads)
    newest = f"ds_business_process/batches/{names[-1]}/"
    assert not [t for t in m.drops if t.startswith(newest)] and not [p for p in m.reads if p.startswith(newest)]


def test_a_changed_file_unfreezes_its_batch_and_every_later_one():
    manifest = fresh()
    frozen = s.frozen_batches(manifest)
    assert s.unchanged(manifest) == frozen
    b10 = next(p for p in manifest if p.startswith("ds_business_process/batches/B10-labels/"))
    assert s.unchanged({**manifest, b10: "0" * 64}) == frozen[:frozen.index("B10-labels")]
    assert s.unchanged({**manifest, "ds_business_process/validation/dsbp_checks.py": "0" * 64}) == []
    extra = {**manifest, "ds_business_process/batches/B6-sources/new.csv": "0" * 64}  # a file the folder lacks
    assert s.unchanged(extra) == frozen[:frozen.index("B6-sources")]


def test_a_folder_s_files_are_compared_in_one_order(tmp_path, monkeypatch):
    """A subfolder whose name sorts before a file of its folder: the walk lists the file first."""
    folder = tmp_path / "ds_business_process" / "batches" / "B3-x"
    (folder / "a").mkdir(parents=True)
    (folder / "a" / "z.csv").write_text("1\n", encoding="utf-8")
    (folder / "b.csv").write_text("1\n", encoding="utf-8")
    monkeypatch.setattr(s, "ROOT", tmp_path)
    monkeypatch.setattr(s, "HERE", tmp_path / "ds_business_process" / "batches")
    (tmp_path / "ds_business_process" / "batches" / "B4-newest").mkdir()
    hashes = {p: s.sha256(p) for p in s.folder_files(folder)}
    assert s.folder_files(folder) != sorted(hashes) and s.unchanged(hashes) == ["B3-x"]


DECISION_ROW_TEST = ("ds_business_process/batches/B26-relationship-vocabulary/test_b26_relationship_vocabulary.py"
                     "::test_the_decision_row_holds_the_facts_and_figures")
REGISTER = "ds_business_process/registers/decision-register.md"


def test_a_test_that_read_the_register_runs_again_when_the_register_changes():
    m = s.read_manifest()
    assert REGISTER in m.drops[DECISION_ROW_TEST]  # freeze saw the test read the register
    changed = lambda p: "0" * 64 if p == REGISTER else s.sha256(p)  # noqa: E731
    left_out = s.droppable(m, sha=changed)
    assert DECISION_ROW_TEST not in left_out
    assert not [t for t in left_out if REGISTER in m.drops[t]]


def _copy(tmp_path) -> Path:
    """A copy of what the batches' tests read: ds_business_process/, the other files the manifest names, and the
    top folder's conftest.py with the list it reads."""
    import shutil
    m = s.read_manifest()
    root = tmp_path / "tree"
    shutil.copytree(s.ROOT / "ds_business_process", root / "ds_business_process",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for p in [*m.hashes, *m.reads, "conftest.py", "scripts/pinned-tests.txt"]:
        if not (root / p).exists():
            (root / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(s.ROOT / p, root / p)
    return root


def _run(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env.update(DSBP_FROZEN="1", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(root),
                           "--confcutdir", str(root), *args, DECISION_ROW_TEST], cwd=root, env=env,
                          capture_output=True, text=True, encoding="utf-8")


def test_under_dsbp_frozen_a_changed_decision_row_fails(tmp_path):
    """The reviewer's case of round 1: one clause of the DSBP-DEC-0097 row changed, nothing else."""
    if DECISION_ROW_TEST not in s.droppable(s.read_manifest()):
        pytest.skip("frozen.sha256 is out of date; `batch_suite.py freeze` after the full check")
    root = _copy(tmp_path)
    unchanged = _run(root, "--collect-only")
    assert "1 deselected" in unchanged.stdout, unchanged.stdout + unchanged.stderr
    register = root / REGISTER
    text = register.read_text(encoding="utf-8")
    assert text.count("and stays open") == 1
    register.write_text(text.replace("and stays open", "and is closed"), encoding="utf-8", newline="\n")
    changed = _run(root)
    assert changed.returncode == 1 and "1 failed" in changed.stdout, changed.stdout[-3000:]


def test_the_rebuilding_fixtures_and_tests_are_found(tmp_path):
    path = tmp_path / "test_x.py"
    path.write_text('''import pytest, subprocess, sys

@pytest.fixture
def built():
    return b.build()

@pytest.fixture
def rules():
    return b.read_rules()

@pytest.fixture
def fresh(tmp_path):
    subprocess.run([sys.executable, "build_candidate.py", "--out", str(tmp_path)])

def test_one(built):
    pass

def test_two():
    assert b.B9.build()

def test_rebuilding_is_named_here(rules):
    pass
''', encoding="utf-8")
    assert s.rebuilding(path) == ({"built", "fresh"}, {"test_two"})


@pytest.mark.parametrize("folder", [b.name for b in s.batches() if int(s.FOLDER.match(b.name).group(1)) <= 17])
def test_each_early_batch_test_has_a_rebuilding_fixture(folder):
    fixtures, _ = s.rebuilding(next((HERE / folder).glob("test_*.py")))
    assert "built" in fixtures
