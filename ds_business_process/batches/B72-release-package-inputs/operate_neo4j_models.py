"""Load, replace or reset a reviewed Neo4j Logical Model overlay."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys

import build_index as indexer
from check_neo4j_projection import read_login, verified_selection
from neo4j_model_lifecycle import expectation, matches_expectation
from neo4j_observation import observe
from project_logical_model import plan
from sync_store_reports import neo4j_result


TRANSACTION = """
import json
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, str(Path.cwd() / 'skills/ontology-to-lpg/scripts'))
from load_verify import hash_graph
from neo4j import GraphDatabase, unit_of_work
from neo4j_model_lifecycle import ModelRehearsalError, operate

request = json.load(sys.stdin)
login = request['login']
transaction = unit_of_work(timeout=120)(operate)
try:
    with GraphDatabase.driver(login['NEO4J_URI'], auth=(login['NEO4J_USERNAME'], login['NEO4J_PASSWORD']),
                              connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=login['NEO4J_DATABASE']) as session:
            result = session.execute_write(
                transaction, request['action'], request['selection'], previous=request['previous'],
                database_id=request['database_id'], reference_hash=request['reference_hash'],
                observe_reference=hash_graph)
except ModelRehearsalError as error:
    print(json.dumps({'refused': str(error)}))
    sys.exit(1)
except Exception as error:
    print(json.dumps({'unverified': type(error).__name__}))
    sys.exit(2)
print(json.dumps(result))
"""


class RefusedOperation(ValueError):
    """The transaction declined the change."""


class UnconfirmedOperation(RuntimeError):
    """No committed outcome was returned by the worker."""


def apply(scratch, request):
    result = subprocess.run([sys.executable, "-I", "-B", "-c", TRANSACTION, str(Path(__file__).resolve().parent)],
                            cwd=scratch, input=json.dumps(request), capture_output=True, text=True)
    try:
        report = json.loads(result.stdout)
        if not isinstance(report, dict):
            raise ValueError("Expected one transaction result.")
    except ValueError:
        report = {}
    if result.returncode == 1 and isinstance(report.get("refused"), str):
        raise RefusedOperation(report["refused"])
    if request["action"] == "reset":
        confirmed = (report.get("state") == "empty" and report.get("empty") is True
                     and report.get("inbound") is False and report.get("marker") is None
                     and all(type(report.get(key)) is int and report[key] == 0
                             for key in ("node_count", "edge_count")))
    else:
        confirmed = (report.get("state") == "current"
                     and matches_expectation(report, expectation(request["selection"])))
    if result.returncode or not confirmed or not isinstance(report.get("changed"), bool):
        error_type = report.get("unverified")
        diagnosis = f" ({error_type})" if isinstance(error_type, str) and error_type.isidentifier() else ""
        raise UnconfirmedOperation(f"Neo4j did not confirm the operation{diagnosis}. "
                                   "Run a fresh read-only check before retrying.")
    return report


def run(bundle, index, projection, load_report, *, action, model_dataset, model_sha256,
        previous_dataset=None, previous_sha256=None, login_path=None, check_report=None, preview=False):
    if action not in {"load", "replace", "reset"}:
        raise ValueError("Select load, replace or reset.")
    if ((previous_dataset is None) != (previous_sha256 is None)
            or (action == "replace") != (previous_dataset is not None)):
        raise ValueError("Replacement requires both previous model inputs. Omit them for other actions.")
    if (login_path is None) != (check_report is None):
        raise ValueError("Supply a login and a saved reference check together to apply the operation.")
    if preview and login_path is not None:
        raise ValueError("Use a marked preview only for a file-only plan.")
    with verified_selection(bundle, index, projection, load_report, preview=preview) as verified:
        scratch, manifest, report, commit, separator, _ = verified
        reference = observe(scratch, manifest, report, commit=commit, separator=separator, login=None)
        selection = plan(bundle, index, model_dataset, model_sha256, preview=preview)
        previous = None if previous_dataset is None else plan(
            bundle, index, previous_dataset, previous_sha256, preview=preview)
        if selection["source_commit"] != commit or (previous is not None and previous["source_commit"] != commit):
            raise ValueError("The model and Neo4j projection use different source commits.")
        outcome = {"action": action, "planned": login_path is None, "reference": reference,
                   "selection": expectation(selection), "previous": expectation(previous) if previous else None}
        if login_path is None:
            return outcome
        checked = json.loads(indexer.read_operator_file(check_report))
        if not isinstance(checked, dict) or neo4j_result(checked, reference) != "current":
            raise ValueError("Supply a successful read-only reference check for this projection.")
        login = read_login(login_path, bundle, projection)
        request = {"login": login, "database_id": checked["databaseId"],
                   "reference_hash": reference["expectedGraphHash"], "action": action,
                   "selection": selection, "previous": previous}
        return dict(outcome, database_id=request["database_id"], result=apply(scratch, request))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("load", "replace", "reset"))
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    parser.add_argument("--model-dataset", type=Path, required=True)
    parser.add_argument("--model-sha256", required=True)
    parser.add_argument("--previous-model-dataset", type=Path)
    parser.add_argument("--previous-model-sha256")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--login", type=Path)
    parser.add_argument("--reference-check", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        report = run(args.release_tree, args.index, args.projection, args.load_report, action=args.action,
                     model_dataset=args.model_dataset, model_sha256=args.model_sha256,
                     previous_dataset=args.previous_model_dataset, previous_sha256=args.previous_model_sha256,
                     login_path=args.login, check_report=args.reference_check, preview=args.preview)
    except RefusedOperation as error:
        parser.exit(1, f"{error}\n")
    except UnconfirmedOperation as error:
        parser.exit(3, f"{error}\n")
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
