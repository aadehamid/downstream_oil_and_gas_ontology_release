"""Check the three reviewed handoff references in the release coverage query."""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def test_q66_carries_exact_handoff_references():
    answer = PROJECT / "regression/answers/q66-area-coverage.csv"
    with answer.open(newline="", encoding="utf-8") as stream:
        rows = [
            row for row in csv.DictReader(stream)
            if row["evidence"].startswith(f"batches/{HERE.name}/")
        ]
    assert len(rows) == 3
    assert {row["status"] for row in rows} == {"Complete"}
    assert {(row["area"].rsplit("/", 1)[-1], row["evidence"].split("#", 1)[-1]) for row in rows} == {
        ("DSBP-P-000001", "fuel-transfer-evidence"),
        ("DSBP-P-000682", "production-site-dispatch"),
        ("DSBP-P-000860", "fuel-transfer-evidence"),
    }
