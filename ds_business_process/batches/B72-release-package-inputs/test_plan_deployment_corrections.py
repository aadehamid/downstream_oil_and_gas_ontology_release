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


def documents(expected, observed, mutate_report=None, *, decide=None):
    wanted, found = encode(expected), encode(observed)
    report = comparison(expected, observed)
    report.update(expectedSha256=digest(wanted), observedSha256=digest(found))
    if mutate_report is not None:
        mutate_report(report)
    report_bytes = encode(report)
    rows = list(csv.DictReader(io.StringIO(export_decisions(report_bytes))))
    for row in rows:
        finding = json.loads(row["finding"])
        row["decision"] = (decide(finding) if decide is not None else
                           "environment setting" if finding["kind"] == "table_type" else "accept")
        row["decided_by"] = "Reviewer" if row["decision"] else ""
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


def rename_inputs():
    expected, observed = inputs()
    source, old, new, target = ("sample.data.raw", "sample.data.orders", "sample.data.daily_orders", "sample.data.summary")
    expected["tables"].append({"name": source})
    expected["table_edges"] = [{"source": source, "target": old}, {"source": old, "target": target}]
    observed["tables"][source] = {
        "table_catalog": "sample", "table_schema": "data", "table_name": "raw", "table_type": "MANAGED",
    }
    observed["tables"][new] = observed["tables"].pop(old) | {"table_name": "daily_orders", "table_type": "MANAGED"}
    observed["columns"] = {}
    observed["table_edges"] = [{"source": source, "target": new}, {"source": new, "target": target}]
    observed["metric_views"] = {}
    return expected, observed, (source, old, new, target)


def test_stage_applies_one_explicit_rename_and_rewrites_both_link_endpoints():
    expected, observed, (source, old, new, target) = rename_inputs()
    docs = documents(expected, observed, decide=lambda finding:
                     "accept" if finding.get("table") == old else "")
    proposal = corrections.plan(*docs)
    rename, = proposal["actions"]
    assert rename["change"] == {"operation": "rename_table", "table": old, "value": new}
    assert len(rename["rowIds"]) == 2
    assert not proposal["unresolvedRequiredRows"]
    staged = corrections.stage(*docs, encode(proposal))
    assert staged["expected"]["tables"][0] == expected["tables"][0] | {"name": new}
    assert staged["expected"]["table_edges"] == [{"source": source, "target": new}, {"source": new, "target": target}]
    assert staged["appliedReviewRows"] == rename["rowIds"]


def test_rename_accounts_for_accepted_lineage_rows_when_the_same_edge_is_observed():
    expected, observed, (source, _, new, target) = rename_inputs()
    docs = documents(expected, observed, decide=lambda finding:
                     "" if finding["kind"] == "table" and finding["status"] == "unmodeled" else "accept")
    proposal = corrections.plan(*docs)
    rename, = proposal["actions"]
    assert len(rename["rowIds"]) == 5
    review_rows = {row["id"]: row["finding"]["kind"] for row in json.loads(docs[-1])["rows"]}
    assert [review_rows[row_id] for row_id in proposal["followUpRows"]] == ["metric_view_definition"]
    staged = corrections.stage(*docs, encode(proposal))
    assert staged["expected"]["table_edges"] == [{"source": source, "target": new}, {"source": new, "target": target}]
    assert staged["appliedReviewRows"] == rename["rowIds"]


@pytest.mark.parametrize("skip", ["missing", "candidate", "ambiguous"])
def test_plan_does_not_infer_a_table_rename_from_incomplete_or_ambiguous_decisions(skip):
    expected, observed, (source, old, new, _) = rename_inputs()
    if skip == "ambiguous":
        twin = "sample.data.alternate"
        observed["tables"][twin] = observed["tables"][new] | {"table_name": "alternate"}
        observed["table_edges"].append({"source": source, "target": twin})

    def decision(finding):
        if finding["status"] == "unmodeled":
            return ""
        if skip == "missing" and finding["kind"] == "table" and finding["table"] == old:
            return ""
        if skip == "candidate" and finding["kind"] == "table_rename_candidate":
            return ""
        return "accept"

    docs = documents(expected, observed, decide=decision)
    proposal = corrections.plan(*docs)
    assert not any(entry["change"]["operation"] == "rename_table" for entry in proposal["actions"])
    assert bool(proposal["unresolvedRequiredRows"]) == (skip == "missing")
    if skip == "ambiguous":
        finding, = [row for row in json.loads(docs[-1])["rows"]
                    if row["finding"]["kind"] == "table_rename_candidate"]
        assert finding["decision"] == "accept" and len(finding["finding"]["candidates"]) == 2
        assert finding["id"] in proposal["followUpRows"]


def test_plan_refuses_an_accepted_rename_and_addition_for_the_same_table():
    expected, observed, _ = rename_inputs()
    with pytest.raises(ValueError, match="competing accepted changes"):
        corrections.plan(*documents(expected, observed))


def test_plan_refuses_two_accepted_renames_with_the_same_observed_target():
    expected, observed, (source, _, _, _) = rename_inputs()
    second = "sample.data.other_orders"
    expected["tables"].append({"name": second, "type": "MANAGED"})
    expected["table_edges"].append({"source": source, "target": second})
    docs = documents(expected, observed, decide=lambda finding: "" if finding["status"] == "unmodeled" else "accept")
    with pytest.raises(ValueError, match="competing accepted changes"):
        corrections.plan(*docs)



def column_rename_inputs():
    expected, observed = inputs()
    target = expected["tables"][0]["name"]
    source = "sample.data.history"
    observed["columns"][target].append(
        observed["tables"][target] | {"column_name": "NetPrice", "data_type": "DECIMAL"}
    )
    observed["column_edges"] = [
        {"source": source, "source_column": "UnitPrice",
         "target": target, "target_column": column}
        for column in ("Price", "NetPrice")
    ]
    expected["tables"][0]["columns"][1].update(data_type="DECIMAL", description="Reviewed column meaning")
    return expected, observed, target


def test_stage_preserves_a_column_definition_when_both_rename_findings_are_accepted():
    expected, observed, table = column_rename_inputs()
    docs = documents(expected, observed, decide=lambda finding:
                     "accept" if finding["kind"] == "column_rename_candidate"
                     or finding.get("column") == "Price" else "")
    proposal = corrections.plan(*docs)
    rename, = proposal["actions"]
    assert rename["change"] == {"operation": "rename_column", "table": table,
                                "column": "Price", "value": "NetPrice"}
    assert len(rename["rowIds"]) == 2
    assert not proposal["followUpRows"]
    staged = corrections.stage(*docs, encode(proposal))
    columns = staged["expected"]["tables"][0]["columns"]
    assert columns == [expected["tables"][0]["columns"][0],
                       expected["tables"][0]["columns"][1] | {"name": "NetPrice"}]
    assert staged["appliedReviewRows"] == rename["rowIds"]
    assert expected["tables"][0]["columns"][1]["name"] == "Price"


@pytest.mark.parametrize("undecided", ("column", "column_rename_candidate"))
def test_column_rename_needs_both_decisions(undecided):
    expected, observed, _ = column_rename_inputs()
    docs = documents(expected, observed, decide=lambda finding:
                     "accept" if finding["kind"] in {"column", "column_rename_candidate"}
                     and finding["kind"] != undecided and finding["status"] != "case_difference" else "")
    plan = corrections.plan(*docs)
    assert not plan["actions"]
    assert len(plan["followUpRows"]) == 1



def test_plan_leaves_an_ambiguous_column_rename_for_follow_up():
    expected, observed, target = column_rename_inputs()
    observed["columns"][target].append(observed["columns"][target][-1] | {"column_name": "LastPrice"})
    observed["column_edges"].append(observed["column_edges"][-1] | {"target_column": "LastPrice"})
    docs = documents(expected, observed, decide=lambda finding:
                     "accept" if finding["kind"] == "column_rename_candidate"
                     or finding.get("column") == "Price" else "")
    plan = corrections.plan(*docs)
    assert not plan["actions"]
    assert len(plan["followUpRows"]) == 2


def test_plan_refuses_two_approved_column_renames_to_the_same_target():
    expected, observed, _ = column_rename_inputs()
    expected["tables"][0]["columns"].append({"name": "PriorPrice"})
    edge = observed["column_edges"][0]
    observed["column_edges"].append(edge | {"target_column": "PriorPrice"})
    docs = documents(expected, observed)
    with pytest.raises(ValueError, match="same observed column"):
        corrections.plan(*docs)


def test_stage_refuses_unresolved_required_rows():
    expected, observed, report, _, _ = documents(*inputs())
    open_decisions = export_decisions(report).encode()
    review = encode(record_decisions(report, open_decisions))
    docs = (expected, observed, report, open_decisions, review)
    approved = encode(corrections.plan(*docs))
    with pytest.raises(ValueError, match="unresolved required rows"):
        corrections.stage(*docs, approved)
