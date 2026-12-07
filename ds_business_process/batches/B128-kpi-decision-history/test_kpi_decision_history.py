"""Verify the file migration of the protected KPI Store governance records."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import re
import runpy

import pytest

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HELPER = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = HELPER["REPO"], HELPER["BASELINE"]
PREDECESSOR = "business_architecture/domain/kpi-store-decisions/"


@pytest.fixture(scope="module")
def modes():
    return {
        path: mode for path, mode in HELPER["baseline_modes"](REPO).items()
        if path.startswith(PREDECESSOR)
    }


@pytest.fixture()
def receipts():
    with (HERE / "history.csv").open(encoding="utf-8", newline="") as handle:
        data = csv.DictReader(handle)
        assert data.fieldnames == ["predecessor_path", "sha256", "git_mode"]
        rows = list(data)
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


def check_history(rows, modes):
    assert len(rows) == len(modes) == 14
    assert {row["predecessor_path"] for row in rows} == modes.keys(), "Incorrect predecessor inventory"
    assert Counter(
        "answer" if "/answers/" in path else "index" if path.endswith("/README.md") else "decision"
        for path in modes
    ) == {"answer": 7, "decision": 6, "index": 1}
    for row in rows:
        path = row["predecessor_path"]
        assert row["git_mode"].encode("ascii") == modes[path], f"Incorrect Git mode: {path}"
        content = HELPER["committed_blob"](REPO, BASELINE, path)
        assert row["sha256"] == sha256(content).hexdigest(), f"Incorrect file digest: {path}"


def test_history_matches_the_pinned_git_tree(receipts, modes):
    check_history(receipts, modes)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("predecessor_path", PREDECESSOR + "other.md", "Incorrect predecessor inventory"),
    ("sha256", "0" * 64, "Incorrect file digest"),
    ("git_mode", "100755", "Incorrect Git mode"),
])
def test_history_rejects_tampered_records(receipts, modes, field, value, message):
    receipts[0][field] = value
    with pytest.raises(AssertionError, match=message):
        check_history(receipts, modes)


def test_every_proposed_supersession_points_to_current_documentation(modes):
    ledger = HELPER["collect"]([PROJECT / "migration/kpi-decision-history-files.csv"])
    assert len(ledger) == len(modes)
    assert {row["path"] for row in ledger} == modes.keys()
    successor = (HERE / "README.md").relative_to(REPO).as_posix()
    assert HELPER["regular_target"](REPO, successor)
    text = (REPO / successor).read_text(encoding="utf-8")
    historical_ids = {Path(path).stem for path in modes if Path(path).stem.startswith("KPI-DEC-")}
    assert set(re.findall(r"^\| (KPI-DEC-\d{4})\.", text, re.MULTILINE)) == historical_ids
    assert BASELINE in text
    for target in re.findall(r"\]\(([^)]+)\)", text):
        file_part = target.partition("#")[0]
        path = (HERE / file_part).resolve().relative_to(REPO).as_posix()
        assert HELPER["regular_target"](REPO, path), target
    for row in ledger:
        assert row["target_path"] == successor and row["reason"].strip()
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0257 (file exclusion awaits owner approval)"
    with pytest.raises(ValueError, match="needs the owner's approved exclusion list"):
        HELPER["verify_owner_exclusions"](ledger, REPO, BASELINE, set())
