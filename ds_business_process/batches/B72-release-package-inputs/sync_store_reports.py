"""Compare four saved store checks with one verified package and projection."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import build_index as indexer
import check_neo4j_projection
from load_fuseki import read_model_dataset, release_dataset, with_model_graphs, with_named_overlay
from neo4j_model_lifecycle import expectation, matches_expectation
from project_logical_model import project

ROLES = ("neo4j-source", "neo4j-copy", "fuseki", "databricks")


def read_reports(paths):
    reports = {}
    for role in ROLES:
        path = paths[role]
        if path is None:
            continue
        raw = indexer.read_operator_file(path)
        reports[role] = (json.loads(raw), sha256(raw).hexdigest())
    return reports


def overlay_result(report, key, expected, kind):
    overlay = report.get(key)
    if not isinstance(overlay, dict) or not isinstance(overlay.get("observed"), dict):
        return f"missing-{kind}-observation"
    if overlay.get("expected") != expected:
        return f"different-{kind}-selection"
    if overlay.get("matches") is not True or not matches_expectation(overlay["observed"], expected):
        return f"different-{kind}-content"
    return "current"


def neo4j_result(report, expected, model_expected=None, technical_expected=None):
    expected_identity = {key: expected[key] for key in ("sourceCommit", "loadReportSha256", "expectedGraphHash")}
    if any(report.get(key) != value for key, value in expected_identity.items()):
        return "different-selection"
    database = report.get("databaseId")
    if (report.get("planned") is not False or not isinstance(database, str)
            or not database.strip() or database != database.strip()):
        return "missing-observation"
    if (report.get("matches") is not True or report.get("actualGraphHash") != expected["expectedGraphHash"]
            or any(type(report.get(key)) is not int or report[key] <= 0 for key in ("nodes", "relationships"))):
        return "different-content"
    for key, selected, kind in (("modelOverlay", model_expected, "model"),
                                ("technicalOverlay", technical_expected, "technical")):
        if selected is None:
            if key in report:
                return f"different-{kind}-selection"
        else:
            status = overlay_result(report, key, selected, kind)
            if status != "current":
                return status
    return "current"


def excluded_overlay_result(report, without_logical_model, without_technical_graph):
    presence = report.get("overlayPresence", {})
    for name, kind, excluded in (("logicalModel", "model", without_logical_model),
                                 ("technicalGraph", "technical", without_technical_graph)):
        if excluded:
            if not isinstance(presence, dict) or type(presence.get(name)) is not bool:
                return f"missing-{kind}-presence-observation"
            if presence[name]:
                return f"unexpected-{kind}-content"
    return "current"


def rdf_result(role, report, *, commit, preview, expected, model_sha256=None, technical_sha256=None):
    if role == "fuseki":
        selection = report.get("commit") == commit and report.get("preview") is preview
        checked = report.get("action") == "check"
    else:
        selection = report.get("source_commit") == commit
        checked = report.get("action") == "check" and report.get("published") is False and report.get("present") is True
    if report.get("model_dataset_sha256") != model_sha256:
        return "different-model-selection"
    if report.get("technical_dataset_sha256") != technical_sha256:
        return "different-technical-selection"
    if not selection or report.get("expected_hash") != expected["expected_hash"]:
        return "different-selection"
    if not checked:
        return "missing-observation"
    if (report.get("hashes_equal") is not True or report.get("actual_hash") != expected["expected_hash"]
            or not rdf_counts_match(report, expected)):
        return "different-content"
    return "current"


def rdf_counts_match(report, expected):
    for key in ("expected_quads", "actual_quads"):
        count = report.get(key)
        if type(count) is not int or count != expected["expected_quads"]:
            return False
    counts = report.get("graph_counts")
    return (isinstance(counts, dict) and counts == expected["graph_counts"]
            and all(type(count) is int for pair in counts.values() for count in pair))


def reconcile(bundle, index, run, load_report, reports, *, preview=False, model_dataset=None, model_sha256=None,
              technical_dataset=None, technical_sha256=None, without_logical_model=False,
              without_technical_graph=False):
    if set(reports) != set(ROLES):
        raise ValueError("Supply one check report for each of the four stores.")
    if (technical_dataset is None) != (technical_sha256 is None):
        raise ValueError("Supply the Technical Graph dataset and its reviewed SHA-256 together.")
    if (model_dataset is None) != (model_sha256 is None):
        raise ValueError("Supply the model dataset and its reviewed SHA-256 together.")
    if (model_dataset is not None and without_logical_model
            or technical_dataset is not None and without_technical_graph):
        raise ValueError("Select or exclude each overlay, but do not do both.")
    reference, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    selected = reference
    model_expected = None
    if model_dataset is not None:
        models = read_model_dataset(model_dataset, model_sha256, rdfstore)
        selected = with_model_graphs(selected, models, rdfstore)
        model_expected = expectation({"source_commit": commit, "model_dataset_sha256": model_sha256,
                                      **project(models, rdfstore)})
    technical_options = {}
    if technical_dataset is not None:
        from technical_rdf_stores import read_technical_dataset

        technical = read_technical_dataset(technical_dataset, technical_sha256, reference, commit, rdfstore)
        selected = with_named_overlay(selected, technical, rdfstore, label="technical")
        technical_options.update(technical_dataset=technical_dataset, technical_sha256=technical_sha256)
    _, rdf_expected = rdfstore.compare(selected, selected)
    neo_expected = check_neo4j_projection.check(bundle, index, run, load_report, preview=preview, **technical_options)
    technical_expected = neo_expected["technicalOverlay"]["expected"] if technical_options else None
    if neo_expected["sourceCommit"] != commit:
        raise ValueError("The verified RDF and projection checks use different source commits.")
    observations = read_reports(reports)
    status = {}
    for role in ROLES:
        if role not in observations:
            status[role] = {"status": "missing-observation", "reportSha256": None}
            continue
        report, digest = observations[role]
        if not isinstance(report, dict):
            raise ValueError(f"Use an object for the {role} check report.")
        if role.startswith("neo4j"):
            result = neo4j_result(report, neo_expected, model_expected, technical_expected)
            if result == "current":
                result = excluded_overlay_result(report, without_logical_model, without_technical_graph)
        else:
            result = rdf_result(role, report, commit=commit, preview=preview, expected=rdf_expected,
                                model_sha256=model_sha256, technical_sha256=technical_sha256)
        status[role] = {"status": result, "reportSha256": digest}
    source, copy = ("neo4j-source", "neo4j-copy")
    if (status[source]["status"] == status[copy]["status"] == "current"
            and observations[source][0]["databaseId"] == observations[copy][0]["databaseId"]):
        status[copy]["status"] = "same-database-as-source"
    overlay_selection = {
        "logicalModel": "selected" if model_dataset is not None else
                        "excluded" if without_logical_model else "not-selected",
        "technicalGraph": "selected" if technical_dataset is not None else
                          "excluded" if without_technical_graph else "not-selected",
    }
    passed = ("not-selected" not in overlay_selection.values()
              and all(item["status"] == "current" for item in status.values()))
    result = {
        "sourceCommit": commit, "preview": preview, "stores": status, "passed": passed,
        "overlaySelection": overlay_selection,
    }
    if model_expected is not None:
        result["modelOverlay"] = model_expected
    if technical_expected is not None:
        result["technicalOverlay"] = technical_expected
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    parser.add_argument("--neo4j-source", type=Path, help="saved check report, when available")
    parser.add_argument("--neo4j-copy", type=Path, help="saved check report, when available")
    parser.add_argument("--fuseki", type=Path, help="saved check report, when available")
    parser.add_argument("--databricks", type=Path, help="saved check report, when available")
    parser.add_argument("--model-dataset", type=Path)
    parser.add_argument("--model-sha256")
    parser.add_argument("--technical-dataset", type=Path)
    parser.add_argument("--technical-sha256")
    parser.add_argument("--without-logical-model", action="store_true")
    parser.add_argument("--without-technical-graph", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    reports = {role: getattr(args, role.replace("-", "_")) for role in ROLES}
    try:
        result = reconcile(args.release_tree, args.index, args.projection, args.load_report, reports,
                           preview=args.preview, model_dataset=args.model_dataset, model_sha256=args.model_sha256,
                           technical_dataset=args.technical_dataset, technical_sha256=args.technical_sha256,
                           without_logical_model=args.without_logical_model,
                           without_technical_graph=args.without_technical_graph)
    except (ImportError, OSError, KeyError, TypeError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
