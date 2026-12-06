"""Rehearse a verified projection in two disposable local Neo4j databases."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import build_index as indexer
import retain_projection_outputs as retention
import run_indexed_projection as indexed

PLUGIN_DIGESTS = {
    "4df40cea7444ea193d08f8a679aa998c498196fe149c8c02badb998f1c9580fb": "apoc.jar",
    "4c461087e08405c7cb472ecfefc043e9e8ed93628ed74988e4fda1f1bac54b3e": "neosemantics.jar",
}
ANSWER = "ds_business_process/regression/answers/q01a-children.csv"
PROCESS_PREFIX = "https://w3id.org/ds-bp/ontology/process/"
STEPS = "load,review,tags,copy"
LOGIN_KEYS = {"NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE"}
SOURCE_PROCEDURES = {"n10s.rdf.import.inline", "n10s.rdf.export.cypher", "apoc.periodic.iterate"}


def checked_file(root, name, expected):
    content = indexer.read_package_file(root, name)
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"The offline projection changed: {name}")
    return content


def verified_inputs(bundle, index_path, run, *, preview):
    index_bytes = indexer.read_operator_file(index_path)
    skill = retention.verify_selection(bundle, index_bytes, preview=preview)
    selection = json.loads(index_bytes)
    receipt = retention.read_receipt(indexer.read_package_file(run, retention.RECEIPT))
    outputs, profile = retention.verify_receipt(receipt, index_bytes, skill)
    _, operator, committed_skill = indexed.committed_projection(selection)
    if receipt["operatorTools"] != operator or indexed.operator_tools() != operator or skill != committed_skill:
        raise ValueError("The offline projection tools and skill receipt must match the indexed commit.")
    if (indexer.read_package_file(run, "package-index.json") != index_bytes
            or indexer.read_package_file(run, "skills-source.json") != skill):
        raise ValueError("The offline projection kept a different index or skill receipt.")
    for name, digest in receipt["packageRecords"].items():
        checked_file(run, name, digest)
    retention.require_exact_directory(run / "projection", set(indexed.OUTPUTS))
    retention.verify_working_evidence(run, bundle, index_bytes, receipt, skill, profile)
    config = json.loads(checked_file(run, "offline-run.json", receipt["runConfigSha256"]))
    if Path(config["out"]) != run / "projection":
        raise ValueError("Use the offline projection in the directory where it ran.")
    derived = json.loads(checked_file(run, "derived/derived-inputs.json", receipt["derivedInputsSha256"]))
    records = {"derived/" + derived["profile"]: derived["profileSha256"],
               **{"derived/" + row["path"]: row["sha256"] for row in derived["files"]},
               **receipt["packageRecords"]}
    return selection["commit"], config, outputs, skill, records


def snapshot_skill(bundle, scratch, skill, *, preview):
    receipt = scratch / indexed.SKILL_SOURCE
    receipt.parent.mkdir()
    receipt.write_bytes(skill)
    for item in json.loads(skill)["files"]:
        destination = scratch / item["path"]
        indexed.checked_copy(bundle, item["path"], item["sha256"], destination)
        if item["mode"] == "100755":
            destination.chmod(0o755)
    indexed.preflight.skills.verify(scratch, receipt, allow_preview=preview)
    return receipt


def snapshot_inputs(run, work, config, records):
    def stage(path):
        name = Path(path).relative_to(run).as_posix()
        destination = work / "indexed-inputs" / name
        indexed.checked_copy(run, name, records[name], destination)
        return str(destination)

    config["projection_config"] = stage(config["projection_config"])
    for key in ("files", "shapes"):
        config[key] = [stage(path) for path in config[key]]


def stage_plugins(source, destination):
    """Keep verified copies of the jars for the projection report."""
    jars = {}
    for path in source.glob("*.jar"):
        content = indexer.read_regular(path)
        digest = sha256(content).hexdigest()
        if digest not in PLUGIN_DIGESTS or digest in jars:
            raise ValueError("Use a plugin folder containing only the two pinned Neo4j jars.")
        jars[digest] = content
    if jars.keys() != PLUGIN_DIGESTS.keys():
        raise ValueError("The pinned APOC and n10s jars are both required.")
    destination.mkdir()
    for digest, content in jars.items():
        (destination / PLUGIN_DIGESTS[digest]).write_bytes(content)


def store_login(content, role):
    values = {}
    for number, line in enumerate(io.StringIO(content.decode("utf-8"), newline=None), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or key not in LOGIN_KEYS or key in values:
            raise ValueError(f"Invalid {role} login entry on line {number}.")
        values[key] = value.strip().strip('"').strip("'")
    if any(not values.get(key) for key in LOGIN_KEYS - {"NEO4J_DATABASE"}):
        raise ValueError(f"The {role} login requires a URI, username and password.")
    address = values["NEO4J_URI"]
    port = re.fullmatch(r"bolt://127\.0\.0\.1:([1-9][0-9]{0,4})", address)
    if not port or int(port[1]) > 65535:
        raise ValueError(f"The {role} login requires a loopback Bolt URI with an explicit port.")
    if values.get("NEO4J_DATABASE", "neo4j") != "neo4j":
        raise ValueError(f"The {role} login must select the disposable neo4j database.")
    return address, (values["NEO4J_USERNAME"], values["NEO4J_PASSWORD"])


def write_login(path, content):
    mode = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    with os.fdopen(os.open(path, mode, 0o600), "wb") as file:
        file.write(content)


def count_nodes(driver):
    return driver.execute_query("MATCH (n) RETURN count(n) AS nodes", database_="neo4j").records[0]["nodes"]


def check_empty_store(driver, role):
    if count_nodes(driver):
        raise ValueError(f"The {role} Neo4j database was not empty at start.")
    procedures = {record["name"] for record in driver.execute_query(
        "SHOW PROCEDURES YIELD name WHERE name STARTS WITH 'n10s.' OR name STARTS WITH 'apoc.' RETURN name",
        database_="neo4j",
    ).records}
    if role == "source" and not SOURCE_PROCEDURES <= procedures:
        raise ValueError("The source Neo4j database requires the n10s import and export procedures and APOC batch processing.")
    if role == "target" and procedures:
        raise ValueError("The target Neo4j database must run without n10s and APOC.")


def verify_taxonomy(driver, expected, separator):
    records = driver.execute_query(
        """MATCH (child:Resource)-[step]->(parent:Resource)
           WHERE type(step) = $broader AND child.uri STARTS WITH $prefix AND parent.uri STARTS WITH $prefix
             AND coalesce(child[$retired], false) = false AND coalesce(parent[$retired], false) = false
           RETURN DISTINCT substring(parent.uri, $length) AS parent, substring(child.uri, $length) AS child""",
        broader=f"skos{separator}broader", retired=f"owl{separator}deprecated",
        prefix=PROCESS_PREFIX, length=len(PROCESS_PREFIX), database_="neo4j",
    ).records
    actual = {(row["parent"], row["child"]) for row in records}
    if actual != expected:
        raise ValueError(f"q01a differs from the indexed answer: {len(expected-actual)} missing, {len(actual-expected)} extra.")
    return len(actual)


def execute(args):
    bundle = indexer.operator_directory(args.bundle)
    run = indexer.operator_directory(args.run)
    plugins = indexer.operator_directory(args.plugins)
    checkout = indexed.preflight.PROJECT.parent
    login_inputs = {}
    for number, role in enumerate(("source", "target"), start=1):
        if args.plan:
            login_inputs[role] = (f"NEO4J_URI=bolt://127.0.0.1:{number}\n"
                                  "NEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=plan-only\n").encode("utf-8")
            continue
        path = getattr(args, f"{role}_env")
        if path is None:
            raise ValueError("A live rehearsal requires --source-env and --target-env.")
        parent = indexer.operator_directory(path.parent)
        if parent.is_relative_to(bundle) or parent.is_relative_to(checkout):
            raise ValueError(f"Keep the {role} login outside the release and checkout.")
        login_inputs[role] = indexer.read_operator_file(path)
    logins = {role: store_login(content, role) for role, content in login_inputs.items()}
    if logins["source"][0] == logins["target"][0]:
        raise ValueError("Use different loopback ports for the source and target.")
    for protected in (bundle, run, plugins, checkout):
        indexer.protect_output_paths([args.work], [args.index], protected)
    work = indexer.operator_directory(args.work.parent) / args.work.name
    commit, config, outputs, skill, records = verified_inputs(bundle, args.index, run, preview=args.preview)
    answer = indexed.committed_files(commit, (ANSWER,))[ANSWER]
    expected = {(row["parent"], row["child"]) for row in csv.DictReader(io.StringIO(answer.decode("utf-8")))}
    if not expected:
        raise ValueError("The indexed Core taxonomy answer has no rows.")
    work.mkdir(mode=0o700)
    stage_plugins(plugins, work / "plugins")
    projected = work / "projection"
    projected.mkdir()
    for name in indexed.OUTPUTS:
        path = f"projection/{name}"
        (projected / name).write_bytes(checked_file(run, path, outputs[path]))
    snapshot_inputs(run, work, config, records)
    config.pop("replace_target", None)
    config.update(out=str(projected), plugins_dir=str(work / "plugins"))
    plan = work / "neo4j-run.json"
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    evidence = {"commit": commit, "preview": args.preview, "planned": args.plan}

    with ExitStack() as resources:
        scratch = Path(resources.enter_context(TemporaryDirectory(prefix="driver-", dir=work)))
        skill_receipt = snapshot_skill(bundle, scratch, skill, preview=args.preview)
        command = [sys.executable, "-B", str(scratch / indexed.DRIVER), "--config", str(plan), "--only", STEPS]
        drivers = {}
        for role, (address, auth) in logins.items():
            if not args.plan:
                from neo4j import GraphDatabase

                driver = resources.enter_context(GraphDatabase.driver(address, auth=auth,
                                                                       connection_timeout=2, max_transaction_retry_time=0))
                check_empty_store(driver, role)
                drivers[role] = driver
            login = work / f"{role}.env"
            write_login(login, login_inputs[role])
            resources.callback(login.unlink, missing_ok=True)
            config["neo4j_env" if role == "source" else "target_env"] = str(login)
        plan.write_bytes(indexer.document_bytes(config))
        subprocess.run(command + ["--plan"], cwd=scratch, env=env, check=True)
        if not args.plan:
            subprocess.run(command, cwd=scratch, env=env, check=True)
        indexed.preflight.skills.verify(scratch, skill_receipt, allow_preview=args.preview)
        if indexer.read_regular(skill_receipt) != skill:
            raise ValueError("The snapshotted skill receipt changed during rehearsal.")
        if not args.plan:
            for role, driver in drivers.items():
                evidence[role] = {"q01a_rows": verify_taxonomy(driver, expected, config["separator"])}
            for role, driver in drivers.items():
                driver.execute_query("MATCH (n) DETACH DELETE n", database_="neo4j")
                if count_nodes(driver):
                    raise ValueError(f"The {role} Neo4j database still has nodes after reset.")
                evidence[role]["after_reset_nodes"] = 0
    (work / "rehearsal.json").write_bytes(indexer.document_bytes(evidence))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", dest="bundle", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--plugins", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source-env", type=Path)
    parser.add_argument("--target-env", type=Path)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--plan", action="store_true", help="Check the file inputs and print the plan without opening a store.")
    try:
        execute(parser.parse_args())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
