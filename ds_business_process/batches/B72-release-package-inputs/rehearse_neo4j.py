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
from rehearse_fuseki import disposable_server, verify_jar
import run_indexed_projection as indexed
from neo4j_model_lifecycle import TECHNICAL, expectation, matches_expectation
from neo4j_observation import observe
from rehearse_neo4j_models import rehearse_models, selected_plans, selected_technical_plans

PLUGIN_DIGESTS = {
    "4df40cea7444ea193d08f8a679aa998c498196fe149c8c02badb998f1c9580fb": "apoc.jar",
    "4c461087e08405c7cb472ecfefc043e9e8ed93628ed74988e4fda1f1bac54b3e": "neosemantics.jar",
}
ANSWER = "ds_business_process/regression/answers/q01a-children.csv"
WALKS = "ds_business_process/projection/exploration-walks.json"
CORE_SCHEME = "https://w3id.org/ds-bp/ontology/modules/core"
STEPS = "load,review,tags,copy"
SERVER_VERSION = "2025.06.2"
N10S_VERSION = "2025.06.1"
APOC_VERSION = "2025.06.2"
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
    snapshots = {}

    def stage(path):
        name = Path(path).relative_to(run).as_posix()
        destination = work / "indexed-inputs" / name
        indexed.checked_copy(run, name, records[name], destination)
        snapshots[destination.relative_to(work).as_posix()] = records[name]
        return str(destination)

    config["projection_config"] = stage(config["projection_config"])
    for key in ("files", "shapes"):
        config[key] = [stage(path) for path in config[key]]
    return snapshots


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
        line = line.removesuffix("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or key not in LOGIN_KEYS or key in values:
            raise ValueError(f"Invalid {role} login entry on line {number}.")
        if not value or value != value.strip() or value[0] in "'\"" or value[-1] in "'\"" or any(ord(char) < 32 for char in value):
            raise ValueError(f"Use a nonempty unquoted {role} login value without edge whitespace on line {number}.")
        values[key] = value
    if LOGIN_KEYS - values.keys():
        raise ValueError(f"The {role} login requires NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD and NEO4J_DATABASE.")
    address = values["NEO4J_URI"]
    port = re.fullmatch(r"bolt://127\.0\.0\.1:([1-9][0-9]{0,4})", address)
    if not port or int(port[1]) > 65535:
        raise ValueError(f"The {role} login requires a loopback Bolt URI with an explicit port.")
    if values["NEO4J_DATABASE"] != "neo4j":
        raise ValueError(f"The {role} login must select the disposable neo4j database.")
    return address, (values["NEO4J_USERNAME"], values["NEO4J_PASSWORD"])


def write_login(path, address, auth):
    user, password = auth
    content = (f"NEO4J_URI={address}\nNEO4J_USERNAME={user}\n"
               f"NEO4J_PASSWORD={password}\nNEO4J_DATABASE=neo4j\n").encode("utf-8")
    mode = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    with os.fdopen(os.open(path, mode, 0o600), "wb") as file:
        file.write(content)


def count_nodes(driver):
    return driver.execute_query("MATCH (n) RETURN count(n) AS nodes", database_="neo4j").records[0]["nodes"]


def schema(driver):
    constraints = driver.execute_query(
        "SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties RETURN name, type, labelsOrTypes, properties",
        database_="neo4j",
    ).records
    indexes = driver.execute_query(
        "SHOW INDEXES YIELD name, type, owningConstraint WHERE type <> 'LOOKUP' "
        "AND owningConstraint IS NULL RETURN name", database_="neo4j",
    ).records
    return constraints, indexes


def check_empty_store(driver, role):
    info = driver.execute_query("CALL db.info() YIELD id, name RETURN id, name", database_="neo4j").records
    if len(info) != 1 or info[0]["name"] != "neo4j" or not info[0]["id"]:
        raise ValueError(f"The {role} server must identify its disposable neo4j database.")
    constraints, indexes = schema(driver)
    if count_nodes(driver) or constraints or indexes:
        raise ValueError(f"The {role} Neo4j database was not empty at start.")
    procedures = {record["name"] for record in driver.execute_query(
        "SHOW PROCEDURES YIELD name WHERE name STARTS WITH 'n10s.' OR name STARTS WITH 'apoc.' RETURN name",
        database_="neo4j",
    ).records}
    if role == "source" and not SOURCE_PROCEDURES <= procedures:
        raise ValueError("The source Neo4j database requires the n10s import and export procedures and APOC batch processing.")
    if role == "target" and procedures:
        raise ValueError("The target Neo4j database must run without n10s and APOC.")
    components = driver.execute_query(
        "CALL dbms.components() YIELD name, versions, edition RETURN name, versions, edition", database_="neo4j",
    ).records
    kernel = [component for component in components if component["name"] == "Neo4j Kernel"]
    if len(kernel) != 1 or kernel[0]["edition"] != "community" or kernel[0]["versions"] != [SERVER_VERSION]:
        raise ValueError(f"The {role} server must run Neo4j Community {SERVER_VERSION}.")
    if role == "source":
        plugins = driver.execute_query(
            "RETURN n10s.version() AS n10s, apoc.version() AS apoc", database_="neo4j",
        ).records
        if len(plugins) != 1 or (plugins[0]["n10s"], plugins[0]["apoc"]) != (N10S_VERSION, APOC_VERSION):
            raise ValueError(f"The source server must run n10s {N10S_VERSION} and APOC Core {APOC_VERSION}.")
    return info[0]["id"]


def verify_reset_scope(driver, role):
    constraints, indexes = schema(driver)
    if indexes or any((row["name"], row["type"], row["labelsOrTypes"], row["properties"])
                      != ("n10s_unique_uri", "UNIQUENESS", ["Resource"], ["uri"]) for row in constraints):
        raise ValueError(f"The {role} Neo4j database has unexpected schema. Inspect the disposable database.")


def reset_store(driver, role):
    driver.execute_query("MATCH (n) DETACH DELETE n", database_="neo4j")
    driver.execute_query("DROP CONSTRAINT n10s_unique_uri IF EXISTS", database_="neo4j")
    constraints, indexes = schema(driver)
    if count_nodes(driver) or constraints or indexes:
        raise ValueError(f"The {role} Neo4j database still has data or user schema after reset.")


def verify_taxonomy(driver, expected, separator):
    records = driver.execute_query(
        """MATCH (child:Resource)-[step]->(parent:Resource),
                 (child)-[childScheme]->(scheme:Resource {uri: $core}),
                 (parent)-[parentScheme]->(scheme)
           WHERE type(step) = $broader AND type(childScheme) = $inScheme AND type(parentScheme) = $inScheme
           WITH child[$notation] AS childIds, parent[$notation] AS parentIds,
                child[$retired] AS childRetired, parent[$retired] AS parentRetired
           WHERE NOT (true IN CASE WHEN valueType(childRetired) STARTS WITH 'LIST<' THEN childRetired
                                    ELSE [coalesce(childRetired, false)] END)
             AND NOT (true IN CASE WHEN valueType(parentRetired) STARTS WITH 'LIST<' THEN parentRetired
                                    ELSE [coalesce(parentRetired, false)] END)
           UNWIND CASE WHEN valueType(parentIds) STARTS WITH 'LIST<' THEN parentIds ELSE [parentIds] END AS parent
           UNWIND CASE WHEN valueType(childIds) STARTS WITH 'LIST<' THEN childIds ELSE [childIds] END AS child
           WITH parent, child WHERE parent IS NOT NULL AND child IS NOT NULL
           RETURN DISTINCT parent, child""",
        broader=f"skos{separator}broader", inScheme=f"skos{separator}inScheme",
        notation=f"skos{separator}notation", retired=f"owl{separator}deprecated",
        core=CORE_SCHEME, database_="neo4j",
    ).records
    actual = {(row["parent"], row["child"]) for row in records}
    if actual != expected:
        raise ValueError(f"q01a differs from the indexed answer: {len(expected-actual)} missing, {len(actual-expected)} extra.")
    return len(actual)


def verify_plan(command, *, cwd, env, steps=STEPS):
    plan = subprocess.run(command + ["--plan"], cwd=cwd, env=env, check=True, capture_output=True, text=True)
    planned = [line.split(":", 1)[0] for line in plan.stdout.splitlines() if line.endswith(": runs")]
    if planned != steps.split(","):
        raise ValueError("The driver plan does not schedule the expected rehearsal steps.")
    print(plan.stdout, end="")


def run_driver(command, *, cwd, env):
    result = subprocess.run(command, cwd=cwd, env=env, check=True, capture_output=True, text=True)
    print(result.stdout, end="")
    return result.stdout


def verified_reports(projected, stdout, *, scratch, env):
    report_name = "projection-report.json"
    manifest = projected / "projection-manifest.json"
    report_path = projected / report_name
    report_bytes = indexer.read_package_file(projected, report_name)
    report = json.loads(report_bytes)
    subprocess.run([sys.executable, "-B", str((scratch / indexed.DRIVER).with_name("build.py")),
                    "check-report", "--manifest", str(manifest), "--report", str(report_path)],
                   cwd=scratch, env=env, check=True)
    expected_plugins = {name: digest for digest, name in PLUGIN_DIGESTS.items()}
    if report["plugin_jars_sha256"] != expected_plugins:
        raise ValueError("The load report must record the verified plugin hashes.")
    hashes = re.findall(r"^the target hash equals the source hash: ([a-f0-9]{64})$", stdout, re.MULTILINE)
    if hashes != [report["determinism_hash_sorted"]]:
        raise ValueError("The copy did not confirm the same graph hash on both stores.")
    reports = {report_name: sha256(report_bytes).hexdigest()}
    for name in ("model-review.json", "model-review-target.json"):
        content = indexer.read_package_file(projected, name)
        review = json.loads(content)
        if type(review.get("errors")) is not int or review["errors"] != 0 or review.get("offenders_capped") is not False:
            raise ValueError(f"The model review did not complete without errors: {name}")
        reports[name] = sha256(content).hexdigest()
    return {"graphHash": hashes[0], "reports": reports}


def save_store_checks(work, projected, scratch, *, commit, separator, logins, database_ids):
    manifest = indexer.read_package_file(projected, "projection-manifest.json")
    report = indexer.read_package_file(projected, "projection-report.json")
    checks = {}
    for role, name in (("source", "neo4j-source-check.json"), ("target", "neo4j-copy-check.json")):
        address, (user, password) = logins[role]
        login = {"NEO4J_URI": address, "NEO4J_USERNAME": user,
                 "NEO4J_PASSWORD": password, "NEO4J_DATABASE": "neo4j"}
        observed = observe(scratch, manifest, report, commit=commit, separator=separator, login=login)
        if observed["matches"] is not True or observed["databaseId"] != database_ids[role]:
            raise ValueError(f"The {role} store check differs from the verified rehearsal graph or database.")
        checks[name] = indexer.document_bytes(observed)
    for name, content in checks.items():
        with (work / name).open("xb") as stream:
            stream.write(content)
    return {name: sha256(content).hexdigest() for name, content in checks.items()}


def verify_technical_reports(reports, expected, companion):
    for role, report in reports.items():
        if not matches_expectation(report["replacement_check"], expected):
            raise ValueError(f"The {role} Technical Graph check differs from the selected overlay.")
        if companion is not None:
            loaded, reset = report["companion_load"], report["companion_reset"]
            if (not matches_expectation(loaded, companion) or loaded.get("changed") is not True
                    or reset.get("changed") is not True or reset.get("state") != "empty" or reset.get("empty") is not True):
                raise ValueError(f"The {role} Logical Model companion observations differ from the rehearsal.")


def save_technical_store_checks(work, reports, expected, companion, reference_digests):
    checks = {}
    for role, stem in (("source", "neo4j-source"), ("target", "neo4j-copy")):
        reference_name = f"{stem}-check.json"
        reference = json.loads(checked_file(work, reference_name, reference_digests[reference_name]))
        report = reports[role]
        observed = report["replacement_check"]
        if reference["databaseId"] != observed["database_id"] or reference["databaseId"] != report["database_id"]:
            raise ValueError(f"The {role} Technical Graph observation came from a different database.")
        if reference["actualGraphHash"] != observed["reference_hash"] or reference["expectedGraphHash"] != observed["reference_hash"]:
            raise ValueError(f"The {role} Technical Graph observation used a different reference graph.")
        model_observed = observed["model_companion"]
        if not matches_expectation(observed, expected):
            raise ValueError(f"The {role} Technical Graph observation differs from the selected overlay.")
        if (companion is None and model_observed.get("empty") is not True
                or companion is not None and not matches_expectation(model_observed, companion)):
            raise ValueError(f"The {role} Logical Model observation differs from the fixed companion.")
        content_keys = ("empty", "marker", "content_sha256", "node_count", "edge_count", "inbound")
        reference["technicalOverlay"] = {
            "expected": expected, "observed": {key: observed[key] for key in content_keys}, "matches": True,
        }
        if companion is not None:
            reference["modelOverlay"] = {"expected": companion, "observed": model_observed, "matches": True}
        checks[f"{stem}-technical-check.json"] = indexer.document_bytes(reference)
    for name, content in checks.items():
        with (work / name).open("xb") as stream:
            stream.write(content)
    return {name: sha256(content).hexdigest() for name, content in checks.items()}


def save_model_store_checks(work, model_reports, replacement):
    expected = expectation(replacement)
    checks = {}
    for role, stem in (("source", "neo4j-source"), ("target", "neo4j-copy")):
        reference = json.loads((work / f"{stem}-check.json").read_bytes())
        model_report = model_reports[role]
        observed = model_report["replacement_check"]
        if reference["databaseId"] != model_report["database_id"] or not matches_expectation(observed, expected):
            raise ValueError(f"The {role} model check differs from the selected database or overlay.")
        reference["modelOverlay"] = {"expected": expected, "observed": observed, "matches": True}
        checks[f"{stem}-model-check.json"] = indexer.document_bytes(reference)
    for name, content in checks.items():
        with (work / name).open("xb") as stream:
            stream.write(content)
    return {name: sha256(content).hexdigest() for name, content in checks.items()}


def verify_walk_reports(projected, queries):
    expected = {(row["name"], row["iri"], row["hops"]) for row in queries}
    if not expected or len(expected) != len(queries) or len({name for name, _, _ in expected}) != len(expected):
        raise ValueError("The committed saved walks must have distinct names.")
    receipts = {}
    for name in ("explore-report.json", "explore-report-target.json"):
        content = indexer.read_package_file(projected, name)
        report = json.loads(content)
        rows = report["walks"]
        actual = {(row["name"], row["iri"], row["hops"]) for row in rows}
        module_map = report["module_map"]
        module_rows = module_map["rows"]
        if (report["agree"] is not True or module_map["equal"] is not True
                or len(module_rows) != 2 or module_rows[0] != module_rows[1]
                or type(module_rows[0]) is not int or module_rows[0] <= 0
                or len(rows) != len(expected) or actual != expected
                or any(row["equal"] is not True or len(row["edges"]) != 2
                       or row["edges"][0] != row["edges"][1]
                       or any(type(count) is not int or count <= 0 for count in row["edges"]) for row in rows)):
            raise ValueError(f"The saved walk comparison did not verify all walks: {name}")
        receipts[name] = sha256(content).hexdigest()
    return receipts


def execute(args):
    bundle = indexer.operator_directory(args.bundle)
    run = indexer.operator_directory(args.run)
    plugins = indexer.operator_directory(args.plugins)
    checkout = indexed.preflight.PROJECT.parent
    protected_trees = (bundle, run, plugins, checkout)
    if args.fuseki_jar is not None:
        verify_jar(args.fuseki_jar)
    if args.plan and (args.source_env is not None or args.target_env is not None):
        raise ValueError("Omit --source-env and --target-env for --plan.")
    logins = {}
    for number, role in enumerate(("source", "target"), start=1):
        if args.plan:
            logins[role] = (f"bolt://127.0.0.1:{number}", ("neo4j", "plan-only"))
            continue
        path = getattr(args, f"{role}_env")
        if path is None:
            raise ValueError("A live rehearsal requires --source-env and --target-env.")
        if any(indexer.selector.path_uses_root(path, root) for root in protected_trees):
            raise ValueError(f"Keep the {role} login outside the release, checkout and other inputs.")
        logins[role] = store_login(indexer.read_operator_file(path), role)
    if logins["source"][0] == logins["target"][0]:
        raise ValueError("Use different loopback ports for the source and target.")
    protected_files = [args.index] if args.fuseki_jar is None else [args.index, args.fuseki_jar]
    for protected in protected_trees:
        indexer.protect_output_paths([args.work], protected_files, protected)
    work = indexer.operator_directory(args.work.parent) / args.work.name
    commit, config, outputs, skill, records = verified_inputs(bundle, args.index, run, preview=args.preview)
    model_fields = ("model_dataset", "model_sha256", "replacement_model_dataset", "replacement_model_sha256")
    model_plans = selected_plans(bundle, args.index, tuple(getattr(args, field, None) for field in model_fields),
                                 preview=args.preview)
    if model_plans and any(plan["source_commit"] != commit for plan in model_plans):
        raise ValueError("The model plans and Neo4j projection must use the same reference selection.")
    technical_fields = ("technical_dataset", "technical_sha256", "replacement_technical_dataset",
                        "replacement_technical_sha256")
    technical_plans = selected_technical_plans(
        bundle, args.index, run, commit, outputs, tuple(getattr(args, field, None) for field in technical_fields),
        preview=args.preview,
    )
    names = (ANSWER,) if args.fuseki_jar is None else (ANSWER, WALKS)
    committed = indexed.committed_files(commit, names)
    answer = committed[ANSWER]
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
    snapshots = snapshot_inputs(run, work, config, records)
    snapshots.update(outputs)
    snapshots.update({f"plugins/{name}": digest for digest, name in PLUGIN_DIGESTS.items()})
    steps = STEPS
    if args.fuseki_jar is not None:
        walks = work / "walks.json"
        walks.write_bytes(committed[WALKS])
        snapshots[walks.name] = sha256(committed[WALKS]).hexdigest()
        config["queries"] = str(walks)
        steps += ",explore"
    config.pop("replace_target", None)
    config.update(out=str(projected), plugins_dir=str(work / "plugins"))
    plan = work / "neo4j-run.json"
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    evidence = {"commit": commit, "preview": args.preview, "planned": args.plan}
    if model_plans:
        evidence["modelDatasets"] = [plan["model_dataset_sha256"] for plan in model_plans]

    if technical_plans:
        evidence["technicalDatasets"] = [plan["technical_dataset_sha256"] for plan in technical_plans]

    with ExitStack() as resources:
        scratch = Path(resources.enter_context(TemporaryDirectory(prefix="driver-", dir=work)))
        skill_receipt = snapshot_skill(bundle, scratch, skill, preview=args.preview)
        command = [sys.executable, "-B", str(scratch / indexed.DRIVER), "--config", str(plan), "--only", steps]
        drivers, database_ids = {}, {}
        for role, (address, auth) in logins.items():
            if not args.plan:
                from neo4j import GraphDatabase

                driver = resources.enter_context(GraphDatabase.driver(address, auth=auth,
                                                                       connection_timeout=2, max_transaction_retry_time=0))
                database_id = check_empty_store(driver, role)
                if database_id in database_ids.values():
                    raise ValueError("The loopback ports lead to the same Neo4j database.")
                database_ids[role] = database_id
                drivers[role] = driver
            login = scratch / f"{role}.env"
            write_login(login, address, auth)
            config["neo4j_env" if role == "source" else "target_env"] = str(login)
        if args.fuseki_jar is not None:
            config["explore_fuseki"] = ("http://127.0.0.1:1/plan" if args.plan else
                                        resources.enter_context(disposable_server(args.fuseki_jar, work)))
        plan_bytes = indexer.document_bytes(config)
        plan.write_bytes(plan_bytes)
        snapshots[plan.name] = sha256(plan_bytes).hexdigest()
        verify_plan(command, cwd=scratch, env=env, steps=steps)
        stdout = "" if args.plan else run_driver(command, cwd=scratch, env=env)
        for name, expected_digest in snapshots.items():
            checked_file(work, name, expected_digest)
        indexed.preflight.skills.verify(scratch, skill_receipt, allow_preview=args.preview)
        if indexer.read_regular(skill_receipt) != skill:
            raise ValueError("The snapshotted skill receipt changed during rehearsal.")
        if not args.plan:
            evidence.update(verified_reports(projected, stdout, scratch=scratch, env=env))
            if args.fuseki_jar is not None:
                queries = json.loads(committed[WALKS])["queries"]
                evidence["walks"] = {
                    "count": len(queries), "queriesSha256": snapshots[walks.name],
                    "reports": verify_walk_reports(projected, queries),
                }
            evidence["neo4jVersion"] = SERVER_VERSION
            evidence["sourceN10sVersion"] = N10S_VERSION
            evidence["sourceApocVersion"] = APOC_VERSION
            for role, driver in drivers.items():
                evidence[role] = {"q01a_rows": verify_taxonomy(driver, expected, config["separator"])}
            for role, driver in drivers.items():
                verify_reset_scope(driver, role)
            evidence["storeChecks"] = save_store_checks(
                work, projected, scratch, commit=commit, separator=config["separator"],
                logins=logins, database_ids=database_ids)
            if model_plans:
                evidence["modelRehearsal"] = rehearse_models(scratch, model_plans, logins,
                                                            database_ids, evidence["graphHash"])
                evidence["modelStoreChecks"] = save_model_store_checks(
                    work, evidence["modelRehearsal"], model_plans[1])
            if technical_plans:
                companion = model_plans[1] if model_plans else None
                evidence["technicalRehearsal"] = rehearse_models(
                    scratch, technical_plans, logins, database_ids, evidence["graphHash"],
                    technical=True, model_companion=companion,
                )
                evidence["technicalExpected"] = expectation(technical_plans[1], overlay=TECHNICAL)
                evidence["technicalModelCompanion"] = expectation(companion) if companion else None
                verify_technical_reports(evidence["technicalRehearsal"], evidence["technicalExpected"],
                                         evidence["technicalModelCompanion"])
                evidence["technicalStoreChecks"] = save_technical_store_checks(
                    work, evidence["technicalRehearsal"], evidence["technicalExpected"],
                    evidence["technicalModelCompanion"], evidence["storeChecks"],
                )
            for role, driver in drivers.items():
                reset_store(driver, role)
                evidence[role]["after_reset_nodes"] = 0
                evidence[role]["after_reset_constraints"] = 0
                evidence[role]["after_reset_user_indexes"] = 0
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
    parser.add_argument("--fuseki-jar", type=Path, help="Compare saved walks with a disposable Fuseki dataset.")
    parser.add_argument("--model-dataset", type=Path)
    parser.add_argument("--model-sha256")
    parser.add_argument("--replacement-model-dataset", type=Path)
    parser.add_argument("--replacement-model-sha256")
    parser.add_argument("--technical-dataset", type=Path)
    parser.add_argument("--technical-sha256")
    parser.add_argument("--replacement-technical-dataset", type=Path)
    parser.add_argument("--replacement-technical-sha256")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--plan", action="store_true", help="Check the file inputs and print the plan without opening a store.")
    args = parser.parse_args()
    driver_errors = ()
    if not args.plan:
        try:
            from neo4j.exceptions import DriverError, Neo4jError
        except ImportError:
            parser.exit(1, "The live rehearsal requires the pinned Neo4j Python driver.\n")
        driver_errors = (DriverError, Neo4jError)
    try:
        execute(args)
    except driver_errors as error:
        parser.exit(1, f"Neo4j rejected or interrupted the rehearsal ({type(error).__name__}).\n")
    except (KeyError, TypeError):
        parser.exit(1, "A rehearsal input or driver report is missing an expected field or value.\n")
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
