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
    """The manifest as `freeze` would write it now: the shared files it names, and every frozen folder's files."""
    held = s.read_manifest()
    shared = {p: s.sha256(p) for p in held if not p.startswith("ds_business_process/batches/B")}
    folders = {p: s.sha256(p) for b in s.batches() if b.name in s.frozen_batches(held) for p in s.folder_files(b)}
    return {**shared, **folders}


def test_the_manifest_freezes_earlier_batches_and_never_the_newest():
    frozen = s.frozen_batches(s.read_manifest())
    names = [b.name for b in s.batches()]
    assert frozen and frozen == names[:len(frozen)] and names[-1] not in frozen
    everything = {f"ds_business_process/batches/{n}/x": "0" for n in names}
    assert s.frozen_batches(everything) == names[:-1]
    assert "ds_business_process/validation/dsbp_checks.py" in s.read_manifest()


def test_a_changed_file_unfreezes_its_batch_and_every_later_one():
    manifest = fresh()
    frozen = s.frozen_batches(manifest)
    assert s.unchanged(manifest) == frozen
    b10 = next(p for p in manifest if p.startswith("ds_business_process/batches/B10-labels/"))
    assert s.unchanged({**manifest, b10: "0" * 64}) == frozen[:frozen.index("B10-labels")]
    assert s.unchanged({**manifest, "ds_business_process/validation/dsbp_checks.py": "0" * 64}) == []
    extra = {**manifest, "ds_business_process/batches/B6-sources/new.csv": "0" * 64}  # a file the folder lacks
    assert s.unchanged(extra) == frozen[:frozen.index("B6-sources")]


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


def test_under_dsbp_frozen_the_rebuilds_of_an_unchanged_frozen_batch_are_left_out():
    if "B6-sources" not in s.unchanged(s.read_manifest()):
        pytest.skip("B6 changed since frozen.sha256 was written; `batch_suite.py freeze` after the full check")
    test = "ds_business_process/batches/B6-sources/test_b6_sources.py"
    root = str(s.ROOT)

    def collected(frozen):
        env = dict(os.environ, DSBP_FROZEN=frozen)
        out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
                              "--rootdir", root, "--confcutdir", root, test], cwd=root, env=env, capture_output=True,
                             text=True, encoding="utf-8")
        assert out.returncode == 0, out.stdout + out.stderr
        return [line for line in out.stdout.splitlines() if "::" in line]

    every, frozen = collected("0"), collected("1")
    assert frozen and len(frozen) < len(every) and set(frozen) < set(every)
