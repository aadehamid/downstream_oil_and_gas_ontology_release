"""Tests for batch_suite.py: the list of the batches' tests that scripts/check.sh reads, and the frozen batches that
DSBP_FROZEN=1 does not rebuild (DSBP-DEC-0103)."""
from __future__ import annotations

import os
import subprocess
import sys
from itertools import takewhile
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
    frozen = s.frozen_batches(held)
    folders = {p: s.sha256(p) for b in s.batches() if b.name in frozen for p in s.folder_files(b)}
    return {**shared, **folders}


def test_the_manifest_freezes_earlier_batches_and_never_the_newest():
    m = s.read_manifest()
    frozen = s.frozen_batches(m.hashes)
    names = [b.name for b in s.chain()]
    assert frozen and names[-1] not in frozen
    recorded = {Path(path).parts[2] for path in m.hashes
                if path.startswith("ds_business_process/batches/B")}
    assert set(frozen) == recorded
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
    frozen = set(s.frozen_batches(manifest))
    prefix = list(takewhile(frozen.__contains__, (b.name for b in s.chain())))
    assert s.unchanged(manifest) == prefix
    b10 = next(p for p in manifest if p.startswith("ds_business_process/batches/B10-labels/"))
    assert s.unchanged({**manifest, b10: "0" * 64}) == prefix[:prefix.index("B10-labels")]
    assert s.unchanged({**manifest, "ds_business_process/validation/dsbp_checks.py": "0" * 64}) == []
    extra = {**manifest, "ds_business_process/batches/B6-sources/new.csv": "0" * 64}  # a file the folder lacks
    assert s.unchanged(extra) == prefix[:prefix.index("B6-sources")]


def test_the_batch_that_holds_release_files_is_the_newest():
    """The core chain is not in number order (B37, B41, B43, B40, B47, B48, B49, B56): the batch whose test compares the
    release files ends the chain, is never frozen, and none of its tests is listed as one that may be left out."""
    release = s.release_batch()
    assert release and s.newest() == release == s.chain()[-1].name
    m = s.read_manifest()
    assert release not in s.frozen_batches(m.hashes)
    assert not [t for t in m.drops if t.split("/")[2] == release]
    assert not [t for t in m.drops if "test_the_release_file_is_what_the_script_writes" in t]
    order = [b.name for b in s.chain()]
    for b in s.batches():  # each batch after every batch its build script names
        assert all(order.index(d) < order.index(b.name) for d in s.chained_on(b)), b.name


def test_each_batch_on_the_core_chain_names_the_one_below_it():
    names = {b.name: b for b in s.batches()}
    assert "B41-hr-it-additions" in s.chained_on(names["B43-procurement-lubricants"])
    assert "B43-procurement-lubricants" in s.chained_on(names["B40-finance-tax"])
    assert "B37-core-c2-processes" in s.chained_on(names["B41-hr-it-additions"])
    assert "B40-finance-tax" in s.chained_on(names["B47-handoff-chain"])
    assert "B47-handoff-chain" in s.chained_on(names["B48-refining-depth"])
    assert "B48-refining-depth" in s.chained_on(names["B49-renewable-fuels"])
    assert "B49-renewable-fuels" in s.chained_on(names["B56-core-review-corrections"])


def test_a_change_to_a_batch_up_the_core_chain_marks_the_ones_built_on_it_as_changed():
    # Reproduce the state after a fresh freeze, including batches absent from the recorded snapshot.
    chain = s.chain()[:-1]
    order = [b.name for b in chain]
    manifest = fresh()
    manifest.update({p: s.sha256(p) for b in chain for p in s.folder_files(b)})
    assert s.unchanged(manifest) == order
    for upstream, downstream in (("B41-hr-it-additions", "B43-procurement-lubricants"),
                                 ("B37-core-c2-processes", "B41-hr-it-additions")):
        assert {upstream, downstream} <= set(s.unchanged(manifest))
        changed = next(p for p in manifest if p.startswith(f"ds_business_process/batches/{upstream}/"))
        left = s.unchanged({**manifest, changed: "0" * 64})
        assert left == order[:order.index(upstream)]


def _tree(tmp_path, monkeypatch, scripts: dict[str, str], release: str) -> None:
    """A batches folder in tmp_path: each batch with the build script given, and `release` with a test that holds
    RELEASE_FILES."""
    batches = tmp_path / "ds_business_process" / "batches"
    for name, script in scripts.items():
        (batches / name).mkdir(parents=True)
        (batches / name / "build_candidate.py").write_text(script, encoding="utf-8")
        (batches / name / "note.csv").write_text(f"{name}\n", encoding="utf-8")
    (batches / release / "test_x.py").write_text("RELEASE_FILES = {}\n", encoding="utf-8")
    monkeypatch.setattr(s, "ROOT", tmp_path)
    monkeypatch.setattr(s, "HERE", batches)


def test_the_chain_follows_the_build_scripts_not_the_batch_number(tmp_path, monkeypatch):
    """B4 holds RELEASE_FILES and builds on B8, which builds on B6, which builds on B2; B9 is a module on no batch.
    A batch's docstring that names another batch adds no link."""
    _tree(tmp_path, monkeypatch, {
        "B2-base": '"""Comes before B9-module."""\n',
        "B6-mid": 'BELOW = load("B2-base")\n',
        "B8-top": 'PREVIOUS = "B6-mid"\n',
        "B4-end": 'BELOW = load("B8-top")\n',
        "B9-module": 'X = 1\n',
    }, release="B4-end")
    assert [b.name for b in s.chain()] == ["B2-base", "B6-mid", "B8-top", "B9-module", "B4-end"]
    assert s.newest() == "B4-end"
    hashes = {p: s.sha256(p) for b in s.batches() for p in s.folder_files(b)}
    assert s.frozen_batches(hashes) == ["B2-base", "B6-mid", "B8-top", "B9-module"]
    assert s.unchanged(hashes) == ["B2-base", "B6-mid", "B8-top", "B9-module"]
    mid = "ds_business_process/batches/B6-mid/note.csv"
    assert s.unchanged({**hashes, mid: "0" * 64}) == ["B2-base"]  # B8 builds on B6, so it counts as changed


def test_an_inserted_unfrozen_batch_disables_skips_for_later_batches(tmp_path, monkeypatch):
    _tree(tmp_path, monkeypatch, {
        "B2-base": "X = 1\n",
        "B3-new-module": "X = 2\n",
        "B5-later": 'BELOW = "B2-base"\n',
        "B6-end": 'BELOW = "B5-later"\n',
    }, release="B6-end")
    hashes = {p: s.sha256(p) for b in s.batches() if b.name in {"B2-base", "B5-later"}
              for p in s.folder_files(b)}
    early = "ds_business_process/batches/B2-base/test_base.py::test_build"
    late = "ds_business_process/batches/B5-later/test_later.py::test_build"
    assert s.frozen_batches(hashes) == ["B2-base", "B5-later"]
    assert s.droppable(s.Manifest(hashes, drops={early: [], late: []})) == {early}


def test_a_batch_built_on_the_one_that_holds_release_files_is_refused(tmp_path, monkeypatch):
    _tree(tmp_path, monkeypatch, {"B2-base": "X = 1\n", "B3-end": 'B = "B2-base"\n', "B4-late": 'B = "B3-end"\n'},
          release="B3-end")
    with pytest.raises(SystemExit, match="B3-end holds RELEASE_FILES but a batch builds on it: B4-late"):
        s.chain()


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
    recorded = s.read_manifest()
    dependencies = recorded.drops[DECISION_ROW_TEST]
    assert REGISTER in dependencies  # freeze saw the test read the register
    hashes = {p: s.sha256(p) for b in s.chain()[:-1] for p in s.folder_files(b)}
    fresh = s.Manifest(hashes, {p: s.sha256(p) for p in dependencies}, {DECISION_ROW_TEST: dependencies})
    assert DECISION_ROW_TEST in s.droppable(fresh)

    def changed(path):
        return "0" * 64 if path == REGISTER else s.sha256(path)

    assert DECISION_ROW_TEST not in s.droppable(fresh, sha=changed)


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
    path.write_text('''import pytest, runpy, subprocess, sys

@pytest.fixture
def built():
    return b.build()

@pytest.fixture
def rules():
    return b.read_rules()

@pytest.fixture
def replayed():
    return runpy.run_path("build_candidate.py")["build"]()

@pytest.fixture
def fresh(tmp_path):
    subprocess.run([sys.executable, "build_candidate.py", "--out", str(tmp_path)])

def test_one(built):
    pass

def test_two():
    assert b.B9.build()

def test_rebuilding_is_named_here(rules):
    pass

def test_calls_unrelated_lookup():
    return fixtures["build"]()

def test_only_loads_a_script():
    return runpy.run_path("build_candidate.py")["build"]
''', encoding="utf-8")
    assert s.rebuilding(path) == ({"built", "fresh", "replayed"}, {"test_two"})


@pytest.mark.parametrize("folder", [b.name for b in s.batches() if int(s.FOLDER.match(b.name).group(1)) <= 17])
def test_each_early_batch_test_has_a_rebuilding_fixture(folder):
    fixtures, _ = s.rebuilding(next((HERE / folder).glob("test_*.py")))
    assert "built" in fixtures
