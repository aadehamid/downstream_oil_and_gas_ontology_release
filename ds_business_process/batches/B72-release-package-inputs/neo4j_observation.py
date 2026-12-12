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
overlays = inputs['overlays']
report = {'expectedGraphHash': expected, 'planned': login is None}
for key, selected in overlays.items():
    report[key] = {'expected': selected}
if login is None:
    print(json.dumps(report))
    sys.exit(0)

from neo4j import GraphDatabase, READ_ACCESS

if overlays:
    sys.path.insert(0, sys.argv[1])
    from neo4j_model_lifecycle import MODEL, TECHNICAL, observe as observe_overlay, matches_expectation

scopes = {}
if overlays:
    scopes = {'modelOverlay': MODEL, 'technicalOverlay': TECHNICAL}

def observe(tx):
    graph = hash_graph(tx)
    identity = tx.run('CALL db.info() YIELD id RETURN id').single(strict=True)['id']
    if not isinstance(identity, str) or not identity:
        raise ValueError('missing database identity')
    observed = {key: observe_overlay(tx, overlay=scopes[key]) for key in overlays}
    presence = tx.run('''
        RETURN EXISTS { MATCH (:LogicalModel|LogicalModelMarker) } AS logicalModel,
               EXISTS { MATCH (:Tech|TechGraphMarker) } AS technicalGraph
    ''').single(strict=True)
    return graph, identity, observed, dict(presence)

try:
    with GraphDatabase.driver(login['NEO4J_URI'],
                              auth=(login['NEO4J_USERNAME'], login['NEO4J_PASSWORD']),
                              connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=login['NEO4J_DATABASE'], default_access_mode=READ_ACCESS) as session:
            (actual, nodes, relationships, _), database_id, observed, presence = session.execute_read(observe)
except Exception:
    sys.exit(3)
report.update(actualGraphHash=actual, nodes=nodes, relationships=relationships,
              databaseId=database_id, matches=actual == expected, overlayPresence=presence)
for key, content in observed.items():
    report[key].update(observed=content, matches=matches_expectation(content, overlays[key]))
print(json.dumps(report))
"""


def observe(scratch, manifest, report, *, commit, separator, login, model_expected=None, technical_expected=None):
    overlays = {key: selected for key, selected in (
        ("modelOverlay", model_expected), ("technicalOverlay", technical_expected)
    ) if selected is not None}
    inputs = {"manifest": json.loads(manifest), "report": json.loads(report),
              "separator": separator, "login": login, "overlays": overlays}
    result = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK, str(Path(__file__).resolve().parent)], cwd=scratch,
                            input=json.dumps(inputs), capture_output=True, text=True)
    if result.returncode == 2:
        raise ValueError("The load report did not pass validation against the verified projection.")
    if result.returncode:
        raise ValueError("The read-only Neo4j comparison could not complete.")
    return dict(json.loads(result.stdout), sourceCommit=commit, loadReportSha256=sha256(report).hexdigest())
