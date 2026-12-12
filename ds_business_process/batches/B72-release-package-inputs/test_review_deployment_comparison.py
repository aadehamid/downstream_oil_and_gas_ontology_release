import csv
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest

import review_deployment_comparison as review


def comparison(*, note="sample"):
    return json.dumps({
        "expectedSha256": "a" * 64, "observedSha256": "b" * 64,
        "rows": [
            {"kind": "table", "status": "verified", "table": "sample.data.orders"},
            {"kind": "column", "status": "not_observed", "table": "sample.data.orders", "column": note},
            {"kind": "columns", "status": "evidence_unavailable", "table": "sample.data.revenue"},
        ],
    }).encode()


def csv_rows(data):
    return list(csv.DictReader(io.StringIO(review.export_decisions(data))))


def write_csv(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=review.COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def test_review_preserves_evidence_and_requires_only_unresolved_differences():
    original = comparison(note="=not a spreadsheet formula")
    rows = csv_rows(original)
    assert [row["id"] for row in rows] == ["R002", "R003"]
    assert rows[0]["finding"].startswith("{")
    receipt = review.record_decisions(original, write_csv(rows))
    assert receipt["unresolvedRequiredRows"] == ["R002"]
    rows[0].update(decision="environment setting", decided_by="Operator", note="vérifié")
    saved = write_csv(list(reversed(rows)))
    receipt = review.record_decisions(original, saved)
    assert receipt["comparisonSha256"] == review.digest(original)
    assert receipt["reviewCsvSha256"] == review.digest(saved)
    assert receipt["unresolvedRequiredRows"] == []
    assert receipt["rows"][0]["note"] == "vérifié"
    assert receipt["rows"][0]["finding"]["column"] == "=not a spreadsheet formula"
    assert receipt["rows"][1]["decision"] == ""


@pytest.mark.parametrize(("field", "value"), [
    ("comparison_sha256", "a" * 64), ("row_sha256", "a" * 64),
    ("finding", '{"kind":"column","status":"verified"}'), ("status", "verified"),
])
def test_import_rejects_edits_to_the_comparison_and_findings(field, value):
    original = comparison()
    rows = csv_rows(original)
    rows[0][field] = value
    with pytest.raises(ValueError, match="evidence differs"):
        review.record_decisions(original, write_csv(rows))


def test_rejects_a_different_report_with_the_same_row_ids():
    original = comparison()
    spreadsheet = write_csv(csv_rows(original))
    with pytest.raises(ValueError, match="evidence differs"):
        review.record_decisions(comparison(note="different"), spreadsheet)


def test_rejects_duplicate_removed_and_unattributed_decisions():
    original = comparison()
    rows = csv_rows(original)
    with pytest.raises(ValueError, match="unknown or duplicate"):
        review.record_decisions(original, write_csv(rows + [rows[0]]))
    with pytest.raises(ValueError, match="Keep all"):
        review.record_decisions(original, write_csv(rows[:1]))
    rows[0]["decision"] = "accept"
    with pytest.raises(ValueError, match="reviewer's name"):
        review.record_decisions(original, write_csv(rows))


def test_cli_rehearses_export_record_and_rejects_an_invalid_spreadsheet(tmp_path):
    original = tmp_path / "comparison.json"
    original.write_bytes(comparison())
    csv_path = tmp_path / "review.csv"
    cmd = [sys.executable, str(Path(review.__file__))]
    result = subprocess.run(cmd + ["export", "--comparison", str(original)], check=True, capture_output=True)
    csv_path.write_bytes(result.stdout)
    import_cmd = cmd + ["record", "--comparison", str(original), "--decisions", str(csv_path)]
    result = subprocess.run(import_cmd, check=True, capture_output=True)
    assert json.loads(result.stdout)["unresolvedRequiredRows"] == ["R002"]
    saved = tmp_path / "review.json"
    saved.write_bytes(result.stdout)
    verify_cmd = cmd + ["verify", "--comparison", str(original), "--decisions", str(csv_path),
                        "--review", str(saved)]
    verified = subprocess.run(verify_cmd, check=True, capture_output=True)
    assert verified.stdout == result.stdout
    altered = json.loads(saved.read_bytes())
    altered["rows"][0]["decided_by"] = "Unrecorded Reviewer"
    saved.write_text(json.dumps(altered))
    failed = subprocess.run(verify_cmd, check=False, capture_output=True)
    assert failed.returncode == 2
    assert failed.stdout == b""
    csv_path.write_text("id,decision\nR002,accept\n")
    failed = subprocess.run(import_cmd, check=False, capture_output=True)
    assert failed.returncode == 2
    assert failed.stdout == b""


def test_carry_prefills_only_rejected_findings_with_the_same_evidence(tmp_path):
    original = comparison()
    rows = csv_rows(original)
    rows[0].update(decision="reject", decided_by="Reviewer", note="Confirmed earlier")
    rows[1].update(decision="accept", decided_by="Reviewer")
    saved = review.record_decisions(original, write_csv(rows))
    next_report = json.loads(original)
    next_report["observedSha256"] = "c" * 64
    next_report["rows"].insert(0, {"kind": "table", "status": "verified", "table": "sample.data.extra"})
    next_bytes = json.dumps(next_report).encode()
    carried = list(csv.DictReader(io.StringIO(review.export_decisions(next_bytes, prior=saved))))
    assert [row["id"] for row in carried] == ["R003", "R004"]
    assert carried[0]["decision"] == "reject" and carried[0]["decided_by"] == "Reviewer"
    assert saved["comparisonSha256"] in carried[0]["note"]
    assert carried[1]["decision"] == ""

    artifacts = {
        "comparison": next_bytes, "previous-comparison": original,
        "previous-decisions": write_csv(rows), "previous-review": json.dumps(saved).encode(),
    }
    command = [sys.executable, str(Path(review.__file__)), "carry"]
    for name, data in artifacts.items():
        path = tmp_path / name
        path.write_bytes(data)
        command.extend((f"--{name}", str(path)))
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    assert list(csv.DictReader(io.StringIO(result.stdout))) == carried
    (tmp_path / "previous-review").write_bytes(b"{}")
    refused = subprocess.run(command, check=False, capture_output=True, text=True)
    assert refused.returncode == 2 and not refused.stdout

    next_report["rows"][2]["column"] = "Different"
    changed = list(csv.DictReader(io.StringIO(review.export_decisions(json.dumps(next_report).encode(), prior=saved))))
    assert not any(row["decision"] for row in changed)
    next_report["expectedSha256"] = "d" * 64
    with pytest.raises(ValueError, match="different expected deployment"):
        review.export_decisions(json.dumps(next_report).encode(), prior=saved)
