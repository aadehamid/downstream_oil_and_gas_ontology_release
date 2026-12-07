"""Derive a file-only correction plan from a replayed deployment comparison and review."""

from argparse import ArgumentParser
import csv
import json
from pathlib import Path

from compare_deployment import comparison, spelling
from review_deployment_comparison import digest, verify_record


def document(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def replay(expected_bytes, observed_bytes, comparison_bytes):
    expected = json.loads(expected_bytes)
    observed = json.loads(observed_bytes)
    original = json.loads(comparison_bytes)
    report = comparison(expected, observed, as_of_us=original.get("asOfUs"))
    report.update(expectedSha256=digest(expected_bytes), observedSha256=digest(observed_bytes))
    if document(report) != document(original):
        raise ValueError("The saved comparison does not match the supplied deployment evidence.")
    return expected, observed


def proposed_action(finding, declared, observed):
    kind, status = finding["kind"], finding["status"]
    if status == "case_difference":
        if kind == "table":
            return {"operation": "set_table_spelling", "table": finding["table"], "value": finding["observed"]}
        if kind == "column":
            return {"operation": "set_column_spelling", "table": finding["table"],
                    "column": finding["column"], "value": finding["observed"]}
    if status == "type_difference":
        if kind == "table_type":
            return {"operation": "set_table_type", "table": finding["table"],
                    "previous": finding["expected"], "value": finding["observed"]}
        if kind == "column_type":
            return {"operation": "set_column_type", "table": finding["table"], "column": finding["column"],
                    "previous": finding["expected"], "value": finding["observed"]}
    if status == "unmodeled":
        if kind == "table":
            key = finding["table"].lower()
            if key in declared or key not in observed["tables"]:
                return None
            table = observed["tables"][key]
            return {"operation": "add_table", "table": spelling(table), "value": table["table_type"]}
        if kind in {"table_edge", "metric_view_source"}:
            source, target = finding["source"].lower(), finding["target"].lower()
            if source in declared and target in declared:
                return {"operation": "add_table_edge", "source": declared[source], "target": declared[target]}
    return None


def plan(expected_bytes, observed_bytes, comparison_bytes, decision_bytes, review_bytes):
    """Check source evidence, then derive proposals without writing deployment records."""
    expected, observed = replay(expected_bytes, observed_bytes, comparison_bytes)
    review = verify_record(comparison_bytes, decision_bytes, review_bytes)
    declared = {table["name"].lower(): table["name"] for table in expected["tables"]}
    actions = {}
    follow_up = []
    environment_settings = []
    for row in review["rows"]:
        if row["decision"] == "environment setting":
            environment_settings.append(row["id"])
        if row["decision"] != "accept":
            continue
        action = proposed_action(row["finding"], declared, observed)
        if action is None:
            follow_up.append(row["id"])
        else:
            entry = actions.setdefault(document(action), {"change": action, "rowIds": []})
            entry["rowIds"].append(row["id"])

    return {
        "format": 1,
        "expectedSha256": digest(expected_bytes),
        "observedSha256": digest(observed_bytes),
        "comparisonSha256": digest(comparison_bytes),
        "decisionCsvSha256": digest(decision_bytes),
        "reviewSha256": digest(review_bytes),
        "unresolvedRequiredRows": review["unresolvedRequiredRows"],
        "actions": list(actions.values()),
        "environmentSettingRows": environment_settings,
        "followUpRows": follow_up,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    for argument in ("expected", "observed", "comparison", "decisions", "review"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = plan(*(getattr(args, name).read_bytes()
                        for name in ("expected", "observed", "comparison", "decisions", "review")))
    except (AttributeError, csv.Error, KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
