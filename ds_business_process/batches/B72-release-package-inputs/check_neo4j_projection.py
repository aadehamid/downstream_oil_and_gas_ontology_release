"""Compare a Neo4j projection with the verified load report for an indexed package."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import build_index as indexer
from rehearse_neo4j import checked_file, snapshot_skill, verified_inputs

MANIFEST = "projection/projection-manifest.json"
LOGIN_KEYS = {"NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE"}

# The pinned skill modules and operator evidence are read from the verified snapshot.
# Login data travels over stdin so the command line and reports contain no credentials.
CHECK = """
import json
from pathlib import Path
import sys

root = Path.cwd()
sys.path.insert(0, str(root / 'skills/ontology-to-lpg/scripts'))
from build import check_report
from load_verify import hash_graph

inputs = json.load(sys.stdin)
manifest = json.loads((root / 'manifest.json').read_bytes())
report = json.loads((root / 'load-report.json').read_bytes())
expected = report.get('determinism_hash_sorted')
valid_hash = isinstance(expected, str) and len(expected) == 64 and all(c in '0123456789abcdef' for c in expected)
if (not valid_hash or check_report(manifest, report)
        or report.get('separator') != inputs['separator']
        or report.get('versions') != manifest.get('versions')):
    sys.exit(2)
login = inputs['login']
if login is None:
    print(json.dumps({'expectedGraphHash': expected, 'planned': True}))
    sys.exit(0)

from neo4j import GraphDatabase, READ_ACCESS

def observe(tx):
    graph = hash_graph(tx)
    identity = tx.run('CALL db.info() YIELD id RETURN id').single(strict=True)['id']
    if not isinstance(identity, str) or not identity:
        raise ValueError('missing database identity')
    return graph, identity

try:
    with GraphDatabase.driver(login['NEO4J_URI'],
                              auth=(login['NEO4J_USERNAME'], login['NEO4J_PASSWORD']),
                              connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=login['NEO4J_DATABASE'], default_access_mode=READ_ACCESS) as session:
            (actual, nodes, relationships, _), database_id = session.execute_read(observe)
except Exception:
    sys.exit(3)
print(json.dumps({'expectedGraphHash': expected, 'actualGraphHash': actual, 'nodes': nodes,
                  'relationships': relationships, 'databaseId': database_id, 'matches': actual == expected, 'planned': False}))
"""


def login_values(raw):
    values = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if (not sep or key not in LOGIN_KEYS or key in values or not value or value != value.strip()
                or any(ord(char) < 32 for char in value)):
            raise ValueError("Use one nonempty value for each Neo4j login key.")
        values[key] = value
    if set(values) != LOGIN_KEYS or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", values["NEO4J_DATABASE"]):
        raise ValueError("Name the Neo4j database and provide all four login keys.")

    try:
        address = urlsplit(values["NEO4J_URI"])
        port = address.port
        valid = (address.hostname and port != 0 and address.username is None and address.password is None
                 and not (address.path or address.query or address.fragment))
    except ValueError:
        valid = False
    if not valid or (address.scheme not in {"bolt+s", "neo4j+s"}
                     and not (address.scheme == "bolt" and address.hostname in {"localhost", "127.0.0.1", "::1"})):
        raise ValueError("Use a verified TLS Neo4j URI or a loopback Bolt URI without credentials or parameters.")
    return values


def check(bundle, index, run, report_path, *, preview=False, login_path=None):
    if preview and login_path is not None:
        raise ValueError("Use a marked preview only for a file-only plan.")
    bundle, run = map(indexer.operator_directory, (bundle, run))
    commit, config, outputs, skill, _ = verified_inputs(bundle, index, run, preview=preview)
    manifest = checked_file(run, MANIFEST, outputs[MANIFEST])
    report = indexer.read_operator_file(report_path)
    if login_path is None:
        login = None
    else:
        protected = [bundle, run, Path(__file__).resolve().parents[3]]
        if any(indexer.selector.path_uses_root(login_path, root) for root in protected):
            raise ValueError("Keep Neo4j login settings outside the release, projection and source checkout.")
        login = login_values(indexer.read_operator_file(login_path))

    with TemporaryDirectory(prefix="verified-neo4j-check-") as folder:
        scratch = Path(folder)
        snapshot_skill(bundle, scratch, skill, preview=preview)
        (scratch / "manifest.json").write_bytes(manifest)
        (scratch / "load-report.json").write_bytes(report)
        result = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK], cwd=scratch,
                                input=json.dumps({"separator": config["separator"], "login": login}),
                                capture_output=True, text=True)
    if result.returncode == 2:
        raise ValueError("The load report did not pass validation against the verified projection.")
    if result.returncode:
        raise ValueError("The read-only Neo4j comparison could not complete.")
    return dict(json.loads(result.stdout), sourceCommit=commit, loadReportSha256=sha256(report).hexdigest())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--load-report", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--login", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.preview and not args.plan:
        parser.error("Use --preview only for a file-only plan.")
    try:
        result = check(args.release_tree, args.index, args.projection, args.load_report,
                       preview=args.preview, login_path=args.login)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["planned"] or result["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
