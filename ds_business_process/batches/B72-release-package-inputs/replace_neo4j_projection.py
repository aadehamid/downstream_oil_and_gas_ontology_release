"""Copy a verified Neo4j reference graph in one target transaction."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha1
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import build_index as indexer
from check_neo4j_projection import read_login, verified_selection
from neo4j_observation import observe
from reset_neo4j_projection import RefusedReset, UnconfirmedReset, apply, fields_hash, inventory, is_digest, validate_inspection
from sync_store_reports import neo4j_result

SIZE = 1000
REPO_ROOT = Path(__file__).resolve().parents[3]
CHECK_SCRIPT = "ds_business_process/batches/B72-release-package-inputs/check_neo4j_projection.py"


def resource_rows(tx, neo):
    nodes = [row for page in neo.batches(tx, neo.NODES, SIZE) for row in page]
    edges = [row for page in neo.batches(tx, neo.EDGES, SIZE) for row in page]
    return nodes, edges


def source_rows(tx, *, observation, name, copy, load):
    database = tx.run("CALL db.info() YIELD id, name RETURN id, name").single(strict=True)
    if database["id"] != observation["databaseId"] or database["name"] != name:
        raise RefusedReset("The source connection differs from the saved database observation.")
    nodes, edges = resource_rows(tx, copy)
    expected = load.graph_hash(nodes, [{**edge, "u": edge["props"].get("uri")} for edge in edges])
    if expected != observation["expectedGraphHash"]:
        raise RefusedReset("The source projection differs from the verified incoming package.")
    return nodes, edges


def verify_source_tags(nodes, edges, tags, inputs, build):
    from rdflib import Graph

    packages = tags.read_packages(inputs["files"])
    inferred = Graph().parse("inferred.nt", format="nt")
    expected_nodes, expected_edges = tags.expected_tags(packages, inferred)
    prefixes = dict(build.load_config(inputs["config"]).prefixes)
    separator = inputs["separator"]
    build.check_prefixes(prefixes, separator)
    tagged_nodes = [{"uri": node["uri"], "tag": node["props"].get(tags.TAG)} for node in nodes]
    tagged_edges = [{**edge, "tag": edge["props"].get(tags.TAG)} for edge in edges]
    problems = tags.compare(tagged_nodes, tagged_edges, expected_nodes, expected_edges, prefixes, separator)
    if any(problems.values()):
        raise RefusedReset("The source module tags differ from the verified incoming package.")


def copy_digest(nodes, edges, load):
    # Use reference URIs for cross-database identity and preserve module tags and
    # native property types in this comparison as well as in the Bolt rows.
    copied = [{"id": node["uri"], "labels": node["labels"], "props": node["props"]} for node in nodes]
    return fields_hash(load.canonical_dump(copied, edges))


def same_reference_only(observed):
    return (observed["totalNodes"] == observed["nodes"]
            and observed["totalRelationships"] == observed["relationships"])


def empty_database(observed):
    return all(type(observed.get(key)) is int and observed[key] == 0
               for key in ("totalNodes", "totalRelationships", "nodes", "relationships"))


def validate_empty_inspection(receipt, expected, name):
    fields = ("sourceCommit", "loadReportSha256", "expectedGraphHash")
    if (not isinstance(receipt, dict) or receipt.get("planned") is not False
            or any(receipt.get(key) != expected[key] for key in fields)
            or receipt.get("databaseName") != name
            or not isinstance(receipt.get("databaseId"), str) or not receipt["databaseId"].strip()
            or not all(is_digest(receipt.get(key)) for key in ("databaseContentSha256", "databaseSchemaSha256"))
            or not empty_database(receipt)):
        raise ValueError("Supply the saved empty target inspection for the incoming reference projection.")


def replace(tx, *, inspection, incoming, name, nodes, edges, copy, load, first_copy=False):
    expected = incoming["expectedGraphHash"]
    before = inventory(tx, load.hash_graph, load.dump)
    if before["databaseId"] == incoming["databaseId"]:
        raise RefusedReset("The source and target identify the same database.")
    identity = ("databaseId", "databaseName", "databaseSchemaSha256")
    if name != inspection["databaseName"] or any(before[key] != inspection[key] for key in identity):
        raise RefusedReset("The target identity or schema differs from the saved inspection.")
    if not same_reference_only(before):
        raise RefusedReset("The target must hold only the reference projection. Check its deployment contents first.")

    digest = copy_digest(nodes, edges, load)
    if before["actualGraphHash"] == expected and copy_digest(*resource_rows(tx, copy), load) == digest:
        return {"changed": False, "target": before, "copySha256": digest}
    if first_copy:
        if not empty_database(before) or before["databaseContentSha256"] != inspection["databaseContentSha256"]:
            raise RefusedReset("The target is not the inspected empty database.")
    else:
        if (before["actualGraphHash"] != inspection["expectedGraphHash"]
                or before["databaseContentSha256"] != inspection["databaseContentSha256"]):
            raise RefusedReset("The target content differs from the inspected previous release.")
        tx.run("MATCH (node:Resource) DETACH DELETE node").consume()
    for start in range(0, len(nodes), SIZE):
        tx.run(copy.WRITE_NODES, rows=nodes[start:start + SIZE]).consume()
    for start in range(0, len(edges), SIZE):
        tx.run(copy.WRITE_EDGES, rows=edges[start:start + SIZE]).consume()
    after = inventory(tx, load.hash_graph, load.dump)
    if (after["actualGraphHash"] != expected or not same_reference_only(after)
            or (after["nodes"], after["relationships"]) != (len(nodes), len(edges))
            or any(after[key] != before[key] for key in identity)
            or copy_digest(*resource_rows(tx, copy), load) != digest):
        raise RefusedReset("The replacement failed verification. The target transaction was rolled back.")
    return {"changed": True, "target": after, "copySha256": digest}


WORKER = """
from contextlib import ExitStack
from hashlib import sha1
import json
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, str(Path.cwd() / 'skills/ontology-to-lpg/scripts'))
import build
import copy_graph
import load_verify
import module_tags
from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from replace_neo4j_projection import RefusedReset, replace, source_rows, verify_source_tags

request = json.load(sys.stdin)
try:
    with ExitStack() as stack:
        source, target = (request[k] for k in ('source', 'target'))
        source_login, target_login = source['login'], target['login']
        def session(login, **options):
            driver = stack.enter_context(GraphDatabase.driver(login['NEO4J_URI'],
                auth=(login['NEO4J_USERNAME'], login['NEO4J_PASSWORD']),
                connection_timeout=5, max_transaction_retry_time=0))
            return driver.session(database=login['NEO4J_DATABASE'], **options)
        with session(source_login, default_access_mode=READ_ACCESS) as reader:
            nodes, edges = reader.execute_read(unit_of_work(timeout=120)(source_rows),
                observation=source['check'], name=source_login['NEO4J_DATABASE'], copy=copy_graph, load=load_verify)
        tag_inputs = json.loads(Path("tag-inputs.json").read_bytes())
        verify_source_tags(nodes, edges, module_tags, tag_inputs, build)
        with session(target_login) as writer:
            report = writer.execute_write(unit_of_work(timeout=120)(replace), inspection=target['inspection'],
                incoming=source['check'], name=target_login['NEO4J_DATABASE'], nodes=nodes, edges=edges,
                copy=copy_graph, load=load_verify, first_copy=target['firstCopy'])
except RefusedReset as error:
    print(json.dumps({'refused': str(error)}))
    sys.exit(1)
except Exception:
    sys.exit(2)
print(json.dumps(report))
"""


def checked_projection(verified):
    scratch, manifest, report, commit, separator, _ = verified
    check = observe(scratch, manifest, report, commit=commit, separator=separator, login=None)
    return scratch, check


CHECK_PREVIOUS = """
from pathlib import Path
import runpy
import sys

script = Path(sys.argv[1])
sys.path.insert(0, str(script.parent))
sys.argv = sys.argv[1:]
runpy.run_path(str(script), run_name="__main__")
"""


def verify_staged_tree(checkout, entries):
    for record in entries.split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, kind, expected = metadata.split()
        if kind != b"blob" or mode not in {b"100644", b"100755", b"120000"}:
            raise ValueError("The private historical checkout contains an unsupported Git entry.")
        # Symlinks are deliberately checked out as regular pointer files. The
        # verifier reads committed bytes, without following historical links.
        content = indexer.read_package_file(checkout, os.fsdecode(name))
        header = f"blob {len(content)}\0".encode("ascii")
        digest = sha1(header, usedforsecurity=False)
        digest.update(content)
        if digest.hexdigest().encode("ascii") != expected:
            raise ValueError(f"The private historical checkout differs from Git: {os.fsdecode(name)}")


def historical_check(paths, *, preview):
    commit = json.loads(indexer.read_operator_file(paths[1]))["commit"]
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("The previous package index must identify an exact Git commit.")
    git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    git_env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1",
                   GIT_NO_REPLACE_OBJECTS="1")
    settings = {"core.hooksPath": os.devnull, "core.autocrlf": "false",
                "core.symlinks": "false", "core.attributesFile": os.devnull}
    git_env["GIT_CONFIG_COUNT"] = str(len(settings))
    for index, (key, value) in enumerate(settings.items()):
        git_env[f"GIT_CONFIG_KEY_{index}"] = key
        git_env[f"GIT_CONFIG_VALUE_{index}"] = value
    git = ["git", "--no-replace-objects"]
    trusted = subprocess.run(git + ["-C", str(REPO_ROOT), "ls-tree", "-r", "-z", commit],
                             capture_output=True, env=git_env)
    if trusted.returncode or not any(record.endswith(b"\t" + CHECK_SCRIPT.encode())
                                    for record in trusted.stdout.split(b"\0")):
        raise ValueError("The previous projection checker must belong to a commit in the source repository.")

    arguments = ["--release-tree", str(paths[0].resolve()), "--index", str(paths[1].resolve()),
                 "--projection", str(paths[2].resolve()), "--load-report", str(paths[3].resolve()), "--plan"]
    if preview:
        arguments.append("--preview")
    with TemporaryDirectory(prefix="previous-neo4j-check-") as folder:
        checkout = Path(folder) / "checkout"
        cloned = subprocess.run(git + ["clone", "--shared", "--no-checkout", "--quiet", str(REPO_ROOT), str(checkout)],
                                capture_output=True, env=git_env)
        if cloned.returncode:
            raise ValueError("Could not stage the previous commit in a private checkout.")
        staged = subprocess.run(git + ["-C", str(checkout), "checkout", "--quiet", "--detach", commit],
                                capture_output=True, env=git_env)
        if staged.returncode:
            raise ValueError("The private checkout did not produce the previous committed projection checker.")
        verify_staged_tree(checkout, trusted.stdout)
        result = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK_PREVIOUS, str(checkout / CHECK_SCRIPT),
                                 *arguments], cwd=checkout, capture_output=True, text=True, env=git_env)
    if result.returncode:
        raise ValueError("The previous checkout could not verify the retained package and projection.")
    previous = json.loads(result.stdout)
    if (not isinstance(previous, dict) or previous.get("sourceCommit") != commit or previous.get("planned") is not True
            or not all(is_digest(previous.get(key)) for key in ("expectedGraphHash", "loadReportSha256"))):
        raise ValueError("The previous checkout did not return a verified file-only check.")
    return previous


def login_for_both(path, current, previous):
    if previous is not None and any(indexer.selector.path_uses_root(path, previous[position].resolve())
                                    for position in (0, 2)):
        raise ValueError("Keep both Neo4j logins outside both package trees and offline projections.")
    return read_login(path, current[0], current[2])


def run(current, previous, *, source_login=None, target_login=None, source_check=None, target_inspection=None,
        historical_previous=False, preview=False):
    inputs = (source_login, target_login, source_check, target_inspection)
    live = any(value is not None for value in inputs)
    if live and (not all(inputs) or preview):
        raise ValueError("A replacement needs both logins and observations. Marked previews are file-only.")
    if previous is None and historical_previous:
        raise ValueError("A first copy has no previous package to verify.")
    with ExitStack() as stack:
        options = {"stage_tags": True} if live else {}
        scratch, incoming = checked_projection(
            stack.enter_context(verified_selection(*current, preview=preview, **options)),
        )
        if previous is None:
            outgoing = None
        elif historical_previous:
            outgoing = historical_check(previous, preview=preview)
        else:
            _, outgoing = checked_projection(stack.enter_context(verified_selection(*previous, preview=preview)))
        planned = {"planned": not live, "incoming": incoming, "previous": outgoing}
        if not live:
            return planned

        source_report = json.loads(indexer.read_operator_file(source_check))
        inspected = json.loads(indexer.read_operator_file(target_inspection))
        if not isinstance(source_report, dict) or neo4j_result(source_report, incoming) != "current":
            raise ValueError("Supply the successful read-only source check for the incoming projection.")
        src = login_for_both(source_login, current, previous)
        if previous is None:
            dst = read_login(target_login, current[0], current[2])
            validate_empty_inspection(inspected, incoming, dst["NEO4J_DATABASE"])
        else:
            dst = login_for_both(target_login, previous, current)
            validate_inspection(inspected, outgoing, dst["NEO4J_DATABASE"])
        if source_report["databaseId"] == inspected["databaseId"]:
            raise ValueError("Use observations from different source and target databases.")
        if not same_reference_only(inspected):
            raise ValueError("The target inspection must show only the previous reference projection.")
        request = {
            "source": {"login": src, "check": source_report},
            "target": {"login": dst, "inspection": inspected, "firstCopy": previous is None},
        }
        result = apply(scratch, request, worker=WORKER)
        target = result.get("target")
        if (not isinstance(result.get("changed"), bool) or not isinstance(target, dict)
                or not is_digest(result.get("copySha256"))
                or any(type(target.get(key)) is not int or target[key] <= 0
                       for key in ("totalNodes", "nodes", "totalRelationships", "relationships"))
                or not same_reference_only(target)
                or target.get("actualGraphHash") != incoming["expectedGraphHash"]
                or any(target.get(key) != inspected[key]
                       for key in ("databaseId", "databaseName", "databaseSchemaSha256"))):
            raise UnconfirmedReset("Neo4j did not confirm the replacement. Check the database before retrying.")
        return {**planned, "sourceDatabaseId": source_report["databaseId"], "result": result}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    parser.add_argument("--previous-release-tree", type=Path)
    parser.add_argument("--previous-index", type=Path)
    parser.add_argument("--previous-projection", type=Path)
    parser.add_argument("--previous-load-report", type=Path)
    parser.add_argument("--historical-previous", action="store_true")
    parser.add_argument("--first-copy", action="store_true", help="copy into an inspected empty database")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--target-login", type=Path)
    parser.add_argument("--source-login", type=Path)
    parser.add_argument("--source-check", type=Path)
    parser.add_argument("--target-inspection", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    current = args.release_tree, args.index, args.projection, args.load_report
    previous = args.previous_release_tree, args.previous_index, args.previous_projection, args.previous_load_report
    if args.first_copy and any(path is not None for path in previous):
        parser.error("A first copy does not take previous-release inputs.")
    if not args.first_copy and not all(previous):
        parser.error("Supply all previous-release inputs or select --first-copy.")
    try:
        report = run(current, None if args.first_copy else previous, source_login=args.source_login, target_login=args.target_login,
                     source_check=args.source_check, target_inspection=args.target_inspection, historical_previous=args.historical_previous, preview=args.preview)
    except RefusedReset as error:
        parser.exit(1, f"{error}\n")
    except UnconfirmedReset as error:
        parser.exit(3, f"{error}\n")
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
