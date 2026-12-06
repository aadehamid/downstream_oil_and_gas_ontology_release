"""Confirm the historical question roster matches the migration and replay records."""

from io import StringIO
import csv
import json

import pytest

from verify_predecessor_questions import BASELINE, PROJECT, REPO, ROSTER, baseline_git, check, collect


def test_each_protected_question_reaches_replay_validation_or_recorded_exclusion():
    legacy = baseline_git(REPO, "cat-file", "blob", f"{BASELINE}:{ROSTER}").decode("utf-8")
    roster = list(csv.DictReader(StringIO(legacy, newline="")))
    cases = json.loads((PROJECT / "regression/cases.json").read_text(encoding="utf-8"))
    rows = collect(sorted((PROJECT / "migration").glob("*-files.csv")))
    counts, parked = check(roster, rows, cases, REPO)
    assert len(roster) == 57
    assert counts == {"package replay": 76, "module or validation check": 3, "excluded": 4}
    assert set(parked) == {"17"}
    assert "the decision of 2026-10-23" in parked["17"]

    changed = [row.copy() for row in rows]
    item = next(row for row in changed if row["path"].endswith("/regression/queries/q01a-children.rq"))
    item["target_path"] = "ds_business_process/regression/queries/unregistered.rq"
    with pytest.raises(ValueError, match="Predecessor query has no registered replay"):
        check(roster, changed, cases, REPO)
