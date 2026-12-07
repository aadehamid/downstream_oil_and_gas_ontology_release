"""Compare four saved store checks with one verified package and projection."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import build_index as indexer
import check_neo4j_projection
from load_fuseki import release_dataset

ROLES = ("neo4j-source", "neo4j-copy", "fuseki", "databricks")


def read_reports(paths):
    reports = {}
    for role in ROLES:
        path = paths[role]
        raw = indexer.read_operator_file(path)
        reports[role] = (json.loads(raw), sha256(raw).hexdigest())
    return reports


def neo4j_result(report, expected):
    expected_identity = {key: expected[key] for key in ("sourceCommit", "loadReportSha256", "expectedGraphHash")}
    if any(report.get(key) != value for key, value in expected_identity.items()):
        return "different-selection"
    if report.get("planned") is not False or not isinstance(report.get("databaseId"), str) or not report["databaseId"]:
        return "missing-observation"
    if (report.get("matches") is not True or report.get("actualGraphHash") != expected["expectedGraphHash"]
            or any(type(report.get(key)) is not int or report[key] <= 0 for key in ("nodes", "relationships"))):
        return "different-content"
    return "current"


def rdf_result(role, report, *, commit, preview, expected):
    if role == "fuseki":
        selection = report.get("commit") == commit and report.get("preview") is preview
        checked = report.get("action") == "check"
    else:
        selection = report.get("source_commit") == commit
        checked = report.get("action") == "check" and report.get("published") is False and report.get("present") is True
    if not selection or report.get("expected_hash") != expected["expected_hash"]:
        return "different-selection"
    if not checked:
        return "missing-observation"
    if (report.get("hashes_equal") is not True or report.get("actual_hash") != expected["expected_hash"]
            or report.get("actual_quads") != expected["expected_quads"]
            or report.get("graph_counts") != expected["graph_counts"]):
        return "different-content"
    return "current"


def reconcile(bundle, index, run, load_report, reports, *, preview=False):
    if set(reports) != set(ROLES):
        raise ValueError("Supply one check report for each of the four stores.")
    selected, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    _, rdf_expected = rdfstore.compare(selected, selected)
    neo_expected = check_neo4j_projection.check(bundle, index, run, load_report, preview=preview)
    if neo_expected["sourceCommit"] != commit:
        raise ValueError("The verified RDF and projection checks use different source commits.")
    observations = read_reports(reports)
    status = {}
    for role, (report, digest) in observations.items():
        if not isinstance(report, dict):
            raise ValueError(f"Use an object for the {role} check report.")
        if role.startswith("neo4j"):
            result = neo4j_result(report, neo_expected)
        else:
            result = rdf_result(role, report, commit=commit, preview=preview, expected=rdf_expected)
        status[role] = {"status": result, "reportSha256": digest}
    source, copy = ("neo4j-source", "neo4j-copy")
    if (status[source]["status"] == status[copy]["status"] == "current"
            and observations[source][0]["databaseId"] == observations[copy][0]["databaseId"]):
        status[copy]["status"] = "same-database-as-source"
    passed = all(item["status"] == "current" for item in status.values())
    return {"sourceCommit": commit, "preview": preview, "stores": status, "passed": passed}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    parser.add_argument("--neo4j-source", type=Path, required=True)
    parser.add_argument("--neo4j-copy", type=Path, required=True)
    parser.add_argument("--fuseki", type=Path, required=True)
    parser.add_argument("--databricks", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    reports = {role: getattr(args, role.replace("-", "_")) for role in ROLES}
    try:
        result = reconcile(args.release_tree, args.index, args.projection, args.load_report, reports,
                           preview=args.preview)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
