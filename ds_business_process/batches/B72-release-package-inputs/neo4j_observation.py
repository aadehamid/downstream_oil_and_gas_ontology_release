"""Read a Neo4j graph with the staged projection checks and report its identity."""
from hashlib import sha256
import json
import subprocess
import sys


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
manifest = inputs['manifest']
report = inputs['report']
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


def observe(scratch, manifest, report, *, commit, separator, login):
    inputs = {"manifest": json.loads(manifest), "report": json.loads(report),
              "separator": separator, "login": login}
    result = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK], cwd=scratch,
                            input=json.dumps(inputs), capture_output=True, text=True)
    if result.returncode == 2:
        raise ValueError("The load report did not pass validation against the verified projection.")
    if result.returncode:
        raise ValueError("The read-only Neo4j comparison could not complete.")
    return dict(json.loads(result.stdout), sourceCommit=commit, loadReportSha256=sha256(report).hexdigest())
