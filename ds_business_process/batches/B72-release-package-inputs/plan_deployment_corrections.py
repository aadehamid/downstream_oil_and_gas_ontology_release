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


def approved_table_renames(rows, declared):
    """Match two explicit review decisions before proposing a declared-name change."""
    accepted = [row for row in rows if row["decision"] == "accept"]
    missing = {row["finding"]["table"]: row["id"] for row in accepted
               if row["finding"]["kind"] == "table" and row["finding"]["status"] == "not_observed"}
    additions = {row["finding"]["table"].lower() for row in accepted
                 if row["finding"]["kind"] == "table" and row["finding"]["status"] == "unmodeled"}
    renames = {}
    used_targets = set()
    for row in accepted:
        finding = row["finding"]
        if finding["kind"] != "table_rename_candidate" or len(finding["candidates"]) != 1:
            continue
        original = finding["table"]
        if original not in missing:
            continue
        candidate = finding["candidates"][0]["name"]
        key = candidate.lower()
        if key in declared or key in used_targets or key in additions:
            raise ValueError("Resolve competing accepted changes for the same observed table before planning.")
        used_targets.add(key)
        action = {"operation": "rename_table", "table": original, "value": candidate}
        renames[row["id"]] = renames[missing[original]] = action
    return renames



def approved_column_renames(rows):
    """Bind a missing column decision to a unique reviewed candidate in its table."""
    accepted = [row for row in rows if row["decision"] == "accept"]
    missing = {(row["finding"]["table"], row["finding"]["column"]): row["id"]
               for row in accepted
               if row["finding"]["kind"] == "column" and row["finding"]["status"] == "not_observed"}
    renames = {}
    used_targets = set()
    for row in accepted:
        finding = row["finding"]
        if finding["kind"] != "column_rename_candidate" or len(finding["candidates"]) != 1:
            continue
        table, column = finding["table"], finding["expected"]
        original = (table, column)
        if original not in missing:
            continue
        candidate, = finding["candidates"]
        target = (table.lower(), candidate.lower())
        if target in used_targets:
            raise ValueError("Resolve competing accepted changes for the same observed column before planning.")
        used_targets.add(target)
        action = {"operation": "rename_column", "table": table, "column": column, "value": candidate}
        renames[row["id"]] = renames[missing[original]] = action
    return renames


def attach_renamed_edges(renames, rows, expected, observed):
    """Associate accepted edge findings with a rename when direct lineage proves the same link."""
    by_table = {action["table"].lower(): action for action in renames.values()}
    observed_pairs = {(edge["source"], edge["target"]) for edge in observed["table_edges"]}
    changed = {}
    matching = {}
    for edge in expected.get("table_edges", []):
        old = (edge["source"].lower(), edge["target"].lower())
        action = by_table.get(old[0]) or by_table.get(old[1])
        if action is None:
            continue
        new = tuple(by_table[name]["value"].lower() if name in by_table else name for name in old)
        if new in observed_pairs:
            changed[old] = matching[new] = action
    for row in rows:
        finding = row["finding"]
        if row["decision"] != "accept" or finding["kind"] != "table_edge":
            continue
        pair = (finding["source"].lower(), finding["target"].lower())
        if finding["status"] == "unmodeled" and pair in matching:
            renames[row["id"]] = matching[pair]
        elif finding["status"] in {"evidence_unavailable", "not_observed"} and pair in changed:
            renames[row["id"]] = changed[pair]


def plan(expected_bytes, observed_bytes, comparison_bytes, decision_bytes, review_bytes):
    """Check source evidence, then derive proposals without writing deployment records."""
    expected, observed = replay(expected_bytes, observed_bytes, comparison_bytes)
    review = verify_record(comparison_bytes, decision_bytes, review_bytes)
    declared = {table["name"].lower(): table["name"] for table in expected["tables"]}
    renames = approved_table_renames(review["rows"], declared)
    if renames:
        attach_renamed_edges(renames, review["rows"], expected, observed)
    renames.update(approved_column_renames(review["rows"]))
    actions = {}
    follow_up = []
    environment_settings = []
    for row in review["rows"]:
        if row["decision"] == "environment setting":
            environment_settings.append(row["id"])
        if row["decision"] != "accept":
            continue
        action = renames.get(row["id"]) or proposed_action(row["finding"], declared, observed)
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


def stage(expected_bytes, observed_bytes, comparison_bytes, decision_bytes, review_bytes, approved_plan_bytes):
    """Prepare a replacement deployment description from an exact approved plan."""
    proposal = plan(expected_bytes, observed_bytes, comparison_bytes, decision_bytes, review_bytes)
    approved = json.loads(approved_plan_bytes)
    if document(approved) != document(proposal):
        raise ValueError("The approved plan differs from the reconstructed correction plan.")
    if proposal["unresolvedRequiredRows"]:
        raise ValueError("The deployment review still has unresolved required rows.")

    expected = json.loads(expected_bytes)
    tables = {table["name"].lower(): table for table in expected["tables"]}
    links = expected.get("table_edges", [])
    # Use the original names for other accepted corrections before changing table identity.
    ordered = sorted(proposal["actions"], key=lambda entry: entry["change"]["operation"] == "rename_table")
    for entry in ordered:
        change = entry["change"]
        operation = change["operation"]
        if operation == "add_table_edge":
            links.append({"source": tables[change["source"].lower()]["name"],
                          "target": tables[change["target"].lower()]["name"]})
            expected["table_edges"] = links
            continue
        key = change["table"].lower()
        value = change["value"]
        if operation == "add_table":
            new_table = {"name": change["table"], "type": value}
            tables[key] = new_table
            expected["tables"].append(new_table)
        elif operation in {"set_table_spelling", "rename_table"}:
            table = tables.pop(key)
            table["name"] = value
            tables[value.lower()] = table
            for link in links:
                for end in ("source", "target"):
                    if link[end].lower() == key:
                        link[end] = value
        elif operation == "set_table_type":
            tables[key]["type"] = value
        elif operation in {"set_column_spelling", "set_column_type", "rename_column"}:
            field = "data_type" if operation == "set_column_type" else "name"
            column, = [column for column in tables[key]["columns"]
                       if column["name"].lower() == change["column"].lower()]
            column[field] = value
        else:
            raise ValueError(f"Unsupported staged operation: {operation}")
    comparison(expected, json.loads(observed_bytes), as_of_us=json.loads(comparison_bytes).get("asOfUs"))
    result_bytes = document(expected).encode()
    return {
        "format": 1,
        "approvedPlanSha256": digest(approved_plan_bytes),
        "previousExpectedSha256": proposal["expectedSha256"],
        "stagedExpectedSha256": digest(result_bytes),
        "appliedReviewRows": [key for entry in proposal["actions"] for key in entry["rowIds"]],
        "followUpRows": proposal["followUpRows"],
        "environmentSettingRows": proposal["environmentSettingRows"],
        "expected": expected,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--observed", type=Path, required=True)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--approved-plan", type=Path, help="stage the correction after comparing this approved plan")
    args = parser.parse_args()
    try:
        inputs = [getattr(args, name).read_bytes() for name in ("expected", "observed", "comparison", "decisions", "review")]
        report = stage(*inputs, args.approved_plan.read_bytes()) if args.approved_plan else plan(*inputs)
    except (AttributeError, csv.Error, KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
