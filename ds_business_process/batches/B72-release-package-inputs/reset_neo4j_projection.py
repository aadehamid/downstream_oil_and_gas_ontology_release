"""Inspect or reset the reviewed contents of a dedicated Neo4j database."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import build_index as indexer
from check_neo4j_projection import read_login, verified_selection
from neo4j_observation import observe
from sync_store_reports import neo4j_result


class RefusedReset(ValueError):
    """The database did not match the selected reset scope."""


class UnconfirmedReset(RuntimeError):
    """The worker did not return a confirmed result."""


def fields_hash(values):
    return sha256(json.dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inventory(tx, hash_graph, dump, *, reference_only=False):
    identity = tx.run("CALL db.info() YIELD id, name RETURN id, name").single(strict=True)
    reference_hash, reference_nodes, reference_edges, _ = hash_graph(tx)
    nodes, edges = dump(tx)
    counts = Counter(tuple(node["labels"]) for node in nodes)
    constraints = tx.run("""SHOW CONSTRAINTS YIELD name, type, entityType, labelsOrTypes, properties, propertyType
                            RETURN name, type, entityType, labelsOrTypes, properties, propertyType ORDER BY name""").data()
    indexes = tx.run("""SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties, owningConstraint, options
                        RETURN name, type, entityType, labelsOrTypes, properties, owningConstraint, options ORDER BY name""").data()
    result = {
        "databaseId": identity["id"], "databaseName": identity["name"],
        "actualGraphHash": reference_hash, "nodes": reference_nodes, "relationships": reference_edges,
        "totalNodes": len(nodes), "totalRelationships": len(edges),
        "labelCounts": [{"labels": list(labels), "count": count} for labels, count in sorted(counts.items())],
        "databaseContentSha256": fields_hash([nodes, edges]),
        "databaseSchemaSha256": fields_hash([constraints, indexes]),
    }
    if reference_only:
        reference = {node["id"] for node in nodes if "Resource" in node["labels"]}
        other_nodes = [node for node in nodes if node["id"] not in reference]
        other_edges = [edge for edge in edges if edge["s"] not in reference and edge["o"] not in reference]
        boundary = sum((edge["s"] in reference) != (edge["o"] in reference) for edge in edges)
        result.update(referenceOnly=True, nonReferenceContentSha256=fields_hash([other_nodes, other_edges]),
                      referenceBoundaryRelationships=boundary)
    return result


def transact(tx, *, action, name, expected_hash, previous, hash_graph, dump, reference_only=False):
    scope = {"reference_only": True} if reference_only else {}
    before = inventory(tx, hash_graph, dump, **scope)
    if before["databaseName"] != name or not before["databaseId"]:
        raise RefusedReset("The connection does not identify the configured Neo4j database.")
    if action == "inspect":
        return before

    identity = ("databaseName", "databaseId", "databaseSchemaSha256")
    if any(before[key] != previous[key] for key in identity):
        raise RefusedReset("The database identity or schema differs from the saved inspection.")
    if reference_only:
        if before["referenceBoundaryRelationships"]:
            raise RefusedReset("A relationship crosses the reference boundary. Review the deployment overlay before resetting.")
        if before["nonReferenceContentSha256"] != previous["nonReferenceContentSha256"]:
            raise RefusedReset("The content outside the reference differs from the saved inspection.")
        if not before["nodes"] and not before["relationships"]:
            return {"changed": False, "after": before}
    elif not before["totalNodes"] and not before["totalRelationships"]:
        return {"changed": False, "after": before}

    if (before["actualGraphHash"] != expected_hash
            or before["databaseContentSha256"] != previous["databaseContentSha256"]):
        raise RefusedReset("The database content differs from the saved inspection.")
    if reference_only:
        tx.run("MATCH (:Resource)-[edge]->(:Resource) DELETE edge").consume()
        # Plain DELETE refuses any relationship that still connects a reference node.
        tx.run("MATCH (node:Resource) DELETE node").consume()
    else:
        tx.run("MATCH (node) DETACH DELETE node").consume()
    after = inventory(tx, hash_graph, dump, **scope)
    if any(after[key] != before[key] for key in identity) or not reset_verified(after, before, reference_only):
        raise RefusedReset("The reset did not preserve the selected data boundaries and original schema.")
    return {"changed": True, "after": after}


def reset_verified(after, before, reference_only):
    if any(type(after.get(key)) is not int or after[key] != 0 for key in ("nodes", "relationships")):
        return False
    if reference_only:
        return (after.get("referenceOnly") is True
                and after.get("nonReferenceContentSha256") == before["nonReferenceContentSha256"]
                and type(after.get("referenceBoundaryRelationships")) is int
                and after["referenceBoundaryRelationships"] == 0
                and all(type(after.get(total)) is int and after[total] == before[total] - before[count]
                        for total, count in (("totalNodes", "nodes"), ("totalRelationships", "relationships"))))
    return all(type(after.get(key)) is int and after[key] == 0 for key in ("totalNodes", "totalRelationships"))


WORKER = """
import json
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, str(Path.cwd() / 'skills/ontology-to-lpg/scripts'))
from load_verify import dump, hash_graph
from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from reset_neo4j_projection import RefusedReset, transact

request = json.load(sys.stdin)
login = request['login']
action = request['action']
options = {'database': login['NEO4J_DATABASE']}
if action == 'inspect':
    options['default_access_mode'] = READ_ACCESS
try:
    with GraphDatabase.driver(login['NEO4J_URI'], auth=(login['NEO4J_USERNAME'], login['NEO4J_PASSWORD']),
                              connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(**options) as session:
            execute = session.execute_read if action == 'inspect' else session.execute_write
            result = execute(unit_of_work(timeout=120)(transact), action=action, name=login['NEO4J_DATABASE'],
                             expected_hash=request['expected_hash'], previous=request['previous'],
                             hash_graph=hash_graph, dump=dump, reference_only=request.get('reference_only', False))
except RefusedReset as error:
    print(json.dumps({'refused': str(error)}))
    sys.exit(1)
except Exception:
    sys.exit(2)
print(json.dumps(result))
"""


def apply(scratch, request, *, worker=WORKER):
    result = subprocess.run([sys.executable, "-I", "-B", "-c", worker, str(Path(__file__).resolve().parent)],
                            cwd=scratch, input=json.dumps(request), capture_output=True, text=True)
    try:
        report = json.loads(result.stdout)
    except ValueError:
        report = None
    if result.returncode == 1 and isinstance(report, dict) and isinstance(report.get("refused"), str):
        raise RefusedReset(report["refused"])
    if result.returncode or not isinstance(report, dict):
        raise UnconfirmedReset("Neo4j did not confirm the result. Check the database before retrying.")
    return report


def is_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def validate_inspection(receipt, expected, name, *, reference_only=False):
    if (not isinstance(receipt, dict) or neo4j_result(receipt, expected) != "current"
            or receipt.get("databaseName") != name
            or not isinstance(receipt.get("databaseId"), str) or not receipt["databaseId"].strip()
            or not all(is_digest(receipt.get(key)) for key in ("databaseContentSha256", "databaseSchemaSha256"))
            or any(type(receipt.get(total)) is not int or receipt[total] < receipt[reference]
                   for total, reference in (("totalNodes", "nodes"), ("totalRelationships", "relationships")))):
        raise ValueError("Use the saved inspection of this database and verified reference projection.")
    if (receipt.get("referenceOnly", False) is not reference_only
            or reference_only and (type(receipt.get("referenceBoundaryRelationships")) is not int
                                   or receipt["referenceBoundaryRelationships"] != 0
                                   or not is_digest(receipt.get("nonReferenceContentSha256")))):
        raise ValueError("Use an inspection of the selected reset scope with no reference boundary relationships.")


def run(bundle, index, projection, load_report, *, action, login_path=None, inspection=None, preview=False,
        reference_only=False):
    if action not in {"inspect", "reset"}:
        raise ValueError("Select inspect or reset.")
    if (action == "reset") != (inspection is not None) or (action == "reset" and login_path is None):
        raise ValueError("Reset requires the saved inspection and a login.")
    if preview and login_path is not None:
        raise ValueError("Use a marked preview only for a file-only inspection plan.")
    with verified_selection(bundle, index, projection, load_report, preview=preview) as verified:
        scratch, manifest, report, commit, separator, _ = verified
        expected = observe(scratch, manifest, report, commit=commit, separator=separator, login=None)
        if login_path is None:
            return {**expected, "referenceOnly": True} if reference_only else expected
        login = read_login(login_path, bundle, projection)
        previous = None
        if inspection is not None:
            previous = json.loads(indexer.read_operator_file(inspection))
            validate_inspection(previous, expected, login["NEO4J_DATABASE"], reference_only=reference_only)
        result = apply(scratch, {"action": action, "expected_hash": expected["expectedGraphHash"],
                                 "login": login, "previous": previous, "reference_only": reference_only})
        if action == "inspect":
            matches = result["actualGraphHash"] == expected["expectedGraphHash"]
            if reference_only:
                matches = matches and result["referenceBoundaryRelationships"] == 0
            return {**expected, **result, "planned": False, "matches": matches}
        after = result.get("after")
        if (not isinstance(result.get("changed"), bool) or not isinstance(after, dict)
                or not reset_verified(after, previous, reference_only)
                or any(after.get(key) != previous[key]
                       for key in ("databaseId", "databaseName", "databaseSchemaSha256"))):
            raise UnconfirmedReset("Neo4j did not confirm empty contents. Check the database before retrying.")
        return {"action": "reset", "sourceCommit": commit, **result}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inspect", "reset"))
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--login", type=Path)
    parser.add_argument("--inspection", type=Path)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.release_tree, args.index, args.projection, args.load_report,
                     action=args.action, login_path=args.login, inspection=args.inspection, preview=args.preview,
                     reference_only=args.reference_only)
    except RefusedReset as error:
        parser.exit(1, f"{error}\n")
    except UnconfirmedReset as error:
        parser.exit(3, f"{error}\n")
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result.get("matches", True) is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
