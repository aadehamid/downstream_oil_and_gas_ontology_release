"""Connect the verified model plans to the disposable reference rehearsal."""

import json
from pathlib import Path
import subprocess
import sys

from project_logical_model import plan


WORKER = """
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).parent))
sys.path.insert(0, str(Path.cwd() / 'skills/ontology-to-lpg/scripts'))
from load_verify import hash_graph
from neo4j import GraphDatabase
from neo4j_model_lifecycle import ModelRehearsalError, TECHNICAL, operate, rehearse

inputs = json.load(sys.stdin)
address, auth = inputs['login']
try:
    with GraphDatabase.driver(address, auth=tuple(auth), connection_timeout=5,
                              max_transaction_retry_time=0) as driver:
        with driver.session(database='neo4j') as session:
            scope = {'database_id': inputs['database_id'], 'reference_hash': inputs['reference_hash'],
                     'observe_reference': hash_graph}
            if inputs['technical']:
                companion = inputs['model_companion']
                if companion is not None:
                    session.execute_write(operate, 'load', companion, **scope)
                result = rehearse(session, *inputs['plans'], overlay=TECHNICAL, model_companion=companion, **scope)
                if companion is not None:
                    report = session.execute_write(operate, 'reset', companion, **scope)
                    if not report['changed'] or report['state'] != 'empty':
                        raise ModelRehearsalError('The fixed Logical Model did not reset after the rehearsal.')
            else:
                result = rehearse(session, *inputs['plans'], **scope)
except ModelRehearsalError as error:
    print(json.dumps({"error": str(error)}))
    sys.exit(1)
except Exception as error:
    print(json.dumps({"error": type(error).__name__}))
    sys.exit(1)
print(json.dumps(result))
"""


def selected_plans(bundle, index, choices, *, preview):
    if not any(choices):
        return None
    if not all(choices):
        raise ValueError("Supply both model datasets and both reviewed SHA-256 digests.")
    initial = plan(bundle, index, *choices[:2], preview=preview)
    replacement = plan(bundle, index, *choices[2:], preview=preview)
    if initial["model_dataset_sha256"] == replacement["model_dataset_sha256"]:
        raise ValueError("Use two different reviewed model datasets.")
    return initial, replacement


def rehearse_models(scratch, plans, logins, database_ids, reference_hash, *, technical=False, model_companion=None):
    reports = {}
    for role, login in logins.items():
        inputs = {"plans": plans, "login": login, "database_id": database_ids[role],
                  "reference_hash": reference_hash, "technical": technical, "model_companion": model_companion}
        result = subprocess.run([sys.executable, "-I", "-B", "-c", WORKER, str(Path(__file__).resolve())],
                                cwd=scratch, input=json.dumps(inputs), capture_output=True, text=True)
        if result.returncode:
            try:
                detail = json.loads(result.stdout)["error"]
            except (ValueError, KeyError, TypeError):
                detail = "No diagnostic was returned."
            overlay = "Technical Graph" if technical else "Logical Model"
            raise ValueError(f"The {role} Neo4j {overlay} rehearsal failed. {detail}")
        reports[role] = {"database_id": database_ids[role], **json.loads(result.stdout)}
    return reports
