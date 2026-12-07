import csv
import io
import json

import pytest

from compare_deployment import comparison
import plan_deployment_corrections as corrections
from review_deployment_comparison import COLUMNS, digest, export_decisions, record_decisions


def encode(document):
    return json.dumps(document).encode()


def inputs():
    expected = {
        "tables": [{"name": "sample.data.orders", "type": "MANAGED",
                    "columns": [{"name": "Item", "data_type": "STRING"}, {"name": "Price"}]},
                   {"name": "sample.data.summary"}],
        "managed_schemas": ["sample.data"],
    }
    def inventory(name, kind):
        return {"table_catalog": "sample", "table_schema": "data", "table_name": name, "table_type": kind}

    observed = {
        "schemas": ["sample.data"],
        "tables": {"sample.data.orders": inventory("Orders", "VIEW"), "sample.data.summary": inventory("summary", "METRIC_VIEW"),
                   "sample.data.history": inventory("history", "MANAGED")},
        "columns": {"sample.data.orders": [inventory("Orders", "VIEW") | {"column_name": "item", "data_type": "LONG"}]},
        "table_edges": [{"source": "sample.data.orders", "target": "sample.data.summary"}],
        "metric_views": {"sample.data.summary": {
            "status": "observed", "view_text": "version: 1.1\nsource: sample.data.orders\n",
            "measure_columns": [], "source_name": "sample.data.orders",
        }},
    }
    return expected, observed


def documents(expected, observed, mutate_report=None):
    wanted, found = encode(expected), encode(observed)
    report = comparison(expected, observed)
    report.update(expectedSha256=digest(wanted), observedSha256=digest(found))
    if mutate_report is not None:
        mutate_report(report)
    report_bytes = encode(report)
    rows = list(csv.DictReader(io.StringIO(export_decisions(report_bytes))))
    for row in rows:
        finding = json.loads(row["finding"])
        row["decision"] = "environment setting" if finding["kind"] == "table_type" else "accept"
        row["decided_by"] = "Reviewer"
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = out.getvalue().encode()
    review_bytes = encode(record_decisions(report_bytes, csv_bytes))
    return wanted, found, report_bytes, csv_bytes, review_bytes


def test_plan_preserves_decisions_and_reasons_without_inferred_deletions():
    expected, observed = inputs()
    docs = documents(expected, observed)
    report = corrections.plan(*docs)
    assert report["expectedSha256"] == digest(docs[0])
    assert report["reviewSha256"] == digest(docs[-1])
    actions = {entry["change"]["operation"]: entry for entry in report["actions"]}
    assert set(actions) == {"set_table_spelling", "set_column_spelling", "set_column_type", "add_table", "add_table_edge"}
    assert actions["set_column_type"]["change"]["previous"] == "STRING"
    assert actions["set_column_type"]["change"]["value"] == "LONG"
    assert len(actions["add_table_edge"]["rowIds"]) == 2
    assert len(report["environmentSettingRows"]) == 1
    assert len(report["followUpRows"]) == 1  # not observed is not evidence of a deleted column
    assert not report["unresolvedRequiredRows"]


def test_plan_replays_the_original_evidence_even_after_a_forged_report_has_its_own_review():
    expected, observed = inputs()
    docs = documents(expected, observed, lambda report: report["rows"][0].update(observed="sample.data.Forged"))
    with pytest.raises(ValueError, match="comparison does not match"):
        corrections.plan(*docs)


def test_plan_refuses_a_modified_review_or_different_expected_deployment():
    docs = list(documents(*inputs()))
    changed = json.loads(docs[-1])
    changed["rows"][0]["decided_by"] = "Different"
    with pytest.raises(ValueError, match="review record differs"):
        corrections.plan(*docs[:-1], encode(changed))
    wanted = json.loads(docs[0])
    wanted["managed_schemas"] = []
    with pytest.raises(ValueError, match="comparison does not match"):
        corrections.plan(encode(wanted), *docs[1:])


def test_cli_writes_only_the_reconstructed_plan_and_refuses_tampering(tmp_path, capsys, monkeypatch):
    import sys

    docs = documents(*inputs())
    command = [str(corrections.__file__)]
    for key, data in zip(("expected", "observed", "comparison", "decisions", "review"), docs, strict=True):
        path = tmp_path / key
        path.write_bytes(data)
        command.extend((f"--{key}", str(path)))
    monkeypatch.setattr(sys, "argv", command)
    corrections.main()
    result = capsys.readouterr()
    assert json.loads(result.out) == corrections.plan(*docs) and not result.err
    assert {path.name for path in tmp_path.iterdir()} == {"expected", "observed", "comparison", "decisions", "review"}
    approved = tmp_path / "approved-plan"
    approved.write_bytes(result.out.encode())
    monkeypatch.setattr(sys, "argv", command + ["--approved-plan", str(approved)])
    corrections.main()
    staged = capsys.readouterr()
    assert json.loads(staged.out) == corrections.stage(*docs, approved.read_bytes()) and not staged.err
    (tmp_path / "review").write_bytes(b"{}")
    with pytest.raises(SystemExit) as error:
        corrections.main()
    assert error.value.code == 2
    assert capsys.readouterr().out == ""


def test_approved_plan_stages_the_expected_metadata_and_preserves_follow_up():
    docs = documents(*inputs())
    proposal = corrections.plan(*docs)
    approved = encode(proposal)
    result = corrections.stage(*docs, approved)
    assert result == corrections.stage(*docs, approved)
    updated = result["expected"]
    assert result["approvedPlanSha256"] == digest(approved)
    assert result["previousExpectedSha256"] == digest(docs[0])
    assert result["stagedExpectedSha256"] == digest(corrections.document(updated).encode())
    assert updated["tables"][0] == {
        "name": "sample.data.Orders", "type": "MANAGED",
        "columns": [{"name": "item", "data_type": "LONG"}, {"name": "Price"}],
    }
    assert updated["table_edges"] == [{"source": "sample.data.Orders", "target": "sample.data.summary"}]
    assert updated["tables"][-1] == {"name": "sample.data.history", "type": "MANAGED"}
    assert result["followUpRows"] == proposal["followUpRows"]
    assert result["environmentSettingRows"] == proposal["environmentSettingRows"]
    proposal["actions"][0]["change"]["value"] = "Bad Edit"
    with pytest.raises(ValueError, match="approved plan differs"):
        corrections.stage(*docs, encode(proposal))


def test_stage_refuses_unresolved_required_rows():
    expected, observed, report, _, _ = documents(*inputs())
    open_decisions = export_decisions(report).encode()
    review = encode(record_decisions(report, open_decisions))
    docs = (expected, observed, report, open_decisions, review)
    approved = encode(corrections.plan(*docs))
    with pytest.raises(ValueError, match="unresolved required rows"):
        corrections.stage(*docs, approved)
