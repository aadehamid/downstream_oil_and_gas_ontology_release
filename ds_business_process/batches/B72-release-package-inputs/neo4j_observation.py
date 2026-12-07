"""Read a Neo4j graph with the staged projection checks and report its identity."""
from hashlib import sha256
import json
from pathlib import Path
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
model_expected = inputs['model_expected']
report = {'expectedGraphHash': expected, 'planned': login is None}
if model_expected is not None:
    report['modelOverlay'] = {'expected': model_expected}
if login is None:
    print(json.dumps(report))
    sys.exit(0)

from neo4j import GraphDatabase, READ_ACCESS

if model_expected is not None:
    sys.path.insert(0, sys.argv[1])
    from neo4j_model_lifecycle import observe as observe_model, matches_expectation

def observe(tx):
    graph = hash_graph(tx)
    identity = tx.run('CALL db.info() YIELD id RETURN id').single(strict=True)['id']
    if not isinstance(identity, str) or not identity:
        raise ValueError('missing database identity')
    models = observe_model(tx) if model_expected is not None else None
    return graph, identity, models

try:
    with GraphDatabase.driver(login['NEO4J_URI'],
                              auth=(login['NEO4J_USERNAME'], login['NEO4J_PASSWORD']),
                              connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=login['NEO4J_DATABASE'], default_access_mode=READ_ACCESS) as session:
            (actual, nodes, relationships, _), database_id, models = session.execute_read(observe)
except Exception:
    sys.exit(3)
report.update(actualGraphHash=actual, nodes=nodes, relationships=relationships,
              databaseId=database_id, matches=actual == expected)
if model_expected is not None:
    report['modelOverlay'].update(observed=models, matches=matches_expectation(models, model_expected))
print(json.dumps(report))
"""


def observe(scratch, manifest, report, *, commit, separator, login, model_expected=None):
    inputs = {"manifest": json.loads(manifest), "report": json.loads(report),
              "separator": separator, "login": login, "model_expected": model_expected}
    result = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK, str(Path(__file__).resolve().parent)], cwd=scratch,
                            input=json.dumps(inputs), capture_output=True, text=True)
    if result.returncode == 2:
        raise ValueError("The load report did not pass validation against the verified projection.")
    if result.returncode:
        raise ValueError("The read-only Neo4j comparison could not complete.")
    return dict(json.loads(result.stdout), sourceCommit=commit, loadReportSha256=sha256(report).hexdigest())
