"""Export deployment findings for review and bind recorded decisions to their evidence."""

from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re


DECISIONS = {"accept", "reject", "environment setting"}
STATES = {
    "verified", "case_difference", "type_difference", "not_observed", "out_of_scope",
    "evidence_unavailable", "unmodeled", "review_required", "inconsistent_timestamp", "older_than_limit",
}
KINDS = {
    "schema", "table", "table_type", "column", "columns", "column_type", "table_edge",
    "metric_view_definition", "metric_view_source", "table_rename_candidate", "column_rename_candidate",
    "lineage_freshness",
}
REQUIRED_DIFFERENCES = {"table", "column", "table_edge"}
COLUMNS = ("id", "comparison_sha256", "row_sha256", "status", "finding", "decision", "decided_by", "note")
EDITABLE = COLUMNS[-3:]


def digest(data):
    return sha256(data).hexdigest()


def review_rows(comparison_bytes):
    report = json.loads(comparison_bytes)
    if not isinstance(report, dict) or not isinstance(report.get("rows"), list):
        raise ValueError("Expected the deployment comparison report with its rows.")
    for key in ("expectedSha256", "observedSha256"):
        if not isinstance(report.get(key), str) or not re.fullmatch(r"[0-9a-f]{64}", report[key]):
            raise ValueError(f"The comparison report needs {key}.")
    result = {}
    comparison_sha = digest(comparison_bytes)
    for offset, row in enumerate(report["rows"], 1):
        if (not isinstance(row, dict) or not isinstance(row.get("kind"), str) or row["kind"] not in KINDS
                or not isinstance(row.get("status"), str) or row["status"] not in STATES):
            raise ValueError(f"Invalid comparison evidence in row {offset}.")
        if row["status"] == "verified":
            continue
        canonical = json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False)
        key = f"R{offset:03d}"
        result[key] = {
            "id": key, "comparison_sha256": comparison_sha, "row_sha256": digest(canonical.encode()),
            "status": row["status"], "finding": canonical,
        }
    return report, result


def export_decisions(comparison_bytes, *, prior=None):
    report, rows = review_rows(comparison_bytes)
    if prior is not None:
        if prior["expectedSha256"] != report["expectedSha256"]:
            raise ValueError("The earlier review used a different expected deployment.")
        counts = Counter(entry["rowSha256"] for entry in prior["rows"])
        rejected = {entry["rowSha256"]: entry for entry in prior["rows"]
                    if entry["decision"] == "reject" and counts[entry["rowSha256"]] == 1}
        for row in rows.values():
            previous = rejected.get(row["row_sha256"])
            if previous is not None:
                row.update(decision="reject", decided_by=previous["decided_by"],
                           note=f"Carried from comparison {prior['comparisonSha256']}. {previous['note']}".rstrip())
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows.values())
    return out.getvalue()


def requires_decision(finding):
    return finding["kind"] in REQUIRED_DIFFERENCES and finding["status"] == "not_observed"


def record_decisions(comparison_bytes, decision_bytes):
    report, originals = review_rows(comparison_bytes)
    reader = csv.DictReader(io.StringIO(decision_bytes.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("Keep the decision CSV's exported columns.")
    decisions = {}
    for entry in reader:
        key = entry["id"]
        if set(entry) != set(COLUMNS) or any(value is None for value in entry.values()):
            raise ValueError(f"The decision CSV has an incomplete or extra field on line {reader.line_num}.")
        if key not in originals or key in decisions:
            raise ValueError(f"The decision CSV has an unknown or duplicate row on line {reader.line_num}.")
        if any(entry[field] != originals[key][field] for field in COLUMNS[:-3]):
            raise ValueError(f"{key}: the row or comparison evidence differs from the original export.")
        decision, decided_by, note = (entry[field].strip() for field in EDITABLE)
        if decision and (decision not in DECISIONS or not decided_by):
            raise ValueError(f"{key}: a decision needs a supported value and the reviewer's name.")
        if decided_by and not decision:
            raise ValueError(f"{key}: add a decision for the named reviewer.")
        decisions[key] = {"decision": decision, "decided_by": decided_by, "note": note}
    if decisions.keys() != originals.keys():
        raise ValueError("Keep all the exported review rows, including rows without a decision.")
    findings = []
    unresolved = []
    for key, original in originals.items():
        finding = json.loads(original["finding"])
        entry = decisions[key]
        if requires_decision(finding) and not entry["decision"]:
            unresolved.append(key)
        findings.append({"id": key, "rowSha256": original["row_sha256"], "finding": finding, **entry})
    return {
        "format": 1,
        "comparisonSha256": digest(comparison_bytes),
        "reviewCsvSha256": digest(decision_bytes),
        "expectedSha256": report["expectedSha256"],
        "observedSha256": report["observedSha256"],
        "unresolvedRequiredRows": unresolved,
        "rows": findings,
    }


def verify_record(comparison_bytes, decision_bytes, stored_bytes):
    reconstructed = record_decisions(comparison_bytes, decision_bytes)
    saved = json.loads(stored_bytes)
    if json.dumps(saved, sort_keys=True, allow_nan=False) != json.dumps(reconstructed, sort_keys=True, allow_nan=False):
        raise ValueError("The saved review record differs from the comparison and decisions.")
    return reconstructed


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    record = commands.add_parser("record")
    verify = commands.add_parser("verify")
    carry = commands.add_parser("carry")
    for command in (export, record, verify, carry):
        command.add_argument("--comparison", type=Path, required=True)
    for command in (record, verify):
        command.add_argument("--decisions", type=Path, required=True)
    verify.add_argument("--review", type=Path, required=True)
    carry.add_argument("--previous-comparison", type=Path, required=True)
    carry.add_argument("--previous-decisions", type=Path, required=True)
    carry.add_argument("--previous-review", type=Path, required=True)
    args = parser.parse_args()
    try:
        comparison = args.comparison.read_bytes()
        if args.command == "export":
            print(export_decisions(comparison), end="")
        elif args.command == "carry":
            prior = verify_record(args.previous_comparison.read_bytes(), args.previous_decisions.read_bytes(),
                                  args.previous_review.read_bytes())
            print(export_decisions(comparison, prior=prior), end="")
        else:
            decisions = args.decisions.read_bytes()
            if args.command == "record":
                report = record_decisions(comparison, decisions)
            else:
                report = verify_record(comparison, decisions, args.review.read_bytes())
            print(json.dumps(report, indent=2, ensure_ascii=False))
    except (csv.Error, OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
