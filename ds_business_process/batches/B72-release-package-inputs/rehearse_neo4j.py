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
import secrets
import subprocess
import sys
import time

import build_index as indexer
import retain_projection_outputs as retention
import run_indexed_projection as indexed

# Neo4j 2025.06.2 Community. The copy target is a stand-in for Enterprise.
IMAGE = "neo4j@sha256:0347fe5b1126dd328cc68a54449c2cf83636e348e2da1547abf62b2dbfad67f2"
PLUGIN_DIGESTS = {
    "4df40cea7444ea193d08f8a679aa998c498196fe149c8c02badb998f1c9580fb": "apoc.jar",
    "4c461087e08405c7cb472ecfefc043e9e8ed93628ed74988e4fda1f1bac54b3e": "neosemantics.jar",
}
ANSWER = "ds_business_process/regression/answers/q01a-children.csv"
PROCESS_PREFIX = "https://w3id.org/ds-bp/ontology/process/"
STEPS = "load,review,tags,copy"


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
    return selection["commit"], config, outputs


def stage_plugins(source, destination):
    """Copy only the two pinned jars into the folder Docker will mount."""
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


def docker(*args, **kwargs):
    return subprocess.check_output(["docker", *args], text=True, **kwargs).strip()


def require_local_docker():
    endpoint = os.environ.get("DOCKER_HOST")
    if os.environ.get("DOCKER_CONTEXT") or not endpoint:
        endpoint = docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    if not endpoint.startswith(("unix://", "npipe://")):
        raise ValueError("The rehearsal requires a local Docker socket.")
    docker("image", "inspect", IMAGE)


def stop_container(container, role, work):
    try:
        (work / f"{role}-neo4j.log").write_text(docker("logs", "--tail", "100", container, stderr=subprocess.STDOUT),
                                              encoding="utf-8")
    finally:
        docker("stop", container)


def start_store(role, plugins, work, resources):
    name = f"dsbp-rehearsal-{role}-{secrets.token_hex(8)}"
    password = secrets.token_urlsafe(30)
    env = dict(os.environ, NEO4J_AUTH=f"neo4j/{password}")
    args = ["run", "--pull=never", "--rm", "-d", "--name", name, "-p", "127.0.0.1::7687",
            "-e", "NEO4J_AUTH", "-e", "NEO4J_server_memory_heap_initial__size=512m",
            "-e", "NEO4J_server_memory_heap_max__size=1g", "-e", "NEO4J_server_memory_pagecache_size=256m"]
    if role == "source":
        args += ["-e", "NEO4J_dbms_security_procedures_unrestricted=apoc.*,n10s.*",
                 "-e", "NEO4J_dbms_security_procedures_allowlist=apoc.*,n10s.*", "-v", f"{plugins}:/plugins:ro"]
    container = docker(*args, IMAGE, env=env)
    resources.callback(stop_container, container, role, work)
    listener = docker("port", container, "7687/tcp")
    if not re.fullmatch(r"127\.0\.0\.1:[1-9][0-9]{0,4}", listener):
        raise ValueError(f"Docker did not assign a loopback listener to {role}.")
    return f"bolt://{listener}", password


def write_login(path, address, password):
    mode = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    with os.fdopen(os.open(path, mode, 0o600), "w", encoding="utf-8") as file:
        file.write(f"NEO4J_URI={address}\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD={password}\nNEO4J_DATABASE=neo4j\n")


def ready(driver):
    from neo4j.exceptions import ServiceUnavailable

    deadline = time.monotonic() + 120
    while True:
        try:
            return driver.execute_query("MATCH (n) RETURN count(n) AS nodes", database_="neo4j").records[0]["nodes"]
        except ServiceUnavailable:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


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
    for protected in (bundle, run, plugins, indexed.preflight.PROJECT.parent):
        indexer.protect_output_paths([args.work], [args.index], protected)
    work = indexer.operator_directory(args.work.parent) / args.work.name
    commit, config, outputs = verified_inputs(bundle, args.index, run, preview=args.preview)
    answer = indexed.committed_files(commit, (ANSWER,))[ANSWER]
    expected = {(row["parent"], row["child"]) for row in csv.DictReader(io.StringIO(answer.decode("utf-8")))}
    if not expected:
        raise ValueError("The indexed Core taxonomy answer has no rows.")
    if not args.plan:
        require_local_docker()
    work.mkdir(mode=0o700)
    stage_plugins(plugins, work / "plugins")
    projected = work / "projection"
    projected.mkdir()
    for name in indexed.OUTPUTS:
        path = f"projection/{name}"
        (projected / name).write_bytes(checked_file(run, path, outputs[path]))
    config.update(out=str(projected), plugins_dir=str(work / "plugins"))
    plan = work / "neo4j-run.json"
    driver_script = bundle / indexed.DRIVER
    command = [sys.executable, "-B", str(driver_script), "--config", str(plan), "--only", STEPS]
    evidence = {"commit": commit, "image": IMAGE, "preview": args.preview, "planned": args.plan}

    with ExitStack() as resources:
        drivers = {}
        for number, role in enumerate(("source", "target"), start=1):
            if args.plan:
                address, password = f"bolt://127.0.0.1:{number}", "plan-only"
            else:
                from neo4j import GraphDatabase

                address, password = start_store(role, work / "plugins", work, resources)
                driver = resources.enter_context(GraphDatabase.driver(address, auth=("neo4j", password),
                                                                       connection_timeout=2, max_transaction_retry_time=0))
                if ready(driver):
                    raise ValueError(f"The {role} Neo4j database was not empty at start.")
                drivers[role] = driver
            login = work / f"{role}.env"
            write_login(login, address, password)
            resources.callback(login.unlink, missing_ok=True)
            config["neo4j_env" if role == "source" else "target_env"] = str(login)
        plan.write_bytes(indexer.document_bytes(config))
        subprocess.run(command + ["--plan"], check=True)
        if not args.plan:
            subprocess.run(command, check=True)
            for role, driver in drivers.items():
                evidence[role] = {"q01a_rows": verify_taxonomy(driver, expected, config["separator"])}
            for role, driver in drivers.items():
                driver.execute_query("MATCH (n) DETACH DELETE n", database_="neo4j")
                if ready(driver):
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
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--plan", action="store_true", help="Check the file inputs and print the plan without opening a store.")
    try:
        execute(parser.parse_args())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
