from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

import rehearse_neo4j as rehearsal


def test_stages_only_pinned_plugins(tmp_path, monkeypatch):
    source = tmp_path / "downloads"
    source.mkdir()
    jars = {sha256(b"apoc").hexdigest(): "apoc.jar", sha256(b"n10s").hexdigest(): "n10s.jar"}
    monkeypatch.setattr(rehearsal, "PLUGIN_DIGESTS", jars)
    (source / "download-apoc.jar").write_bytes(b"apoc")
    (source / "download-n10s.jar").write_bytes(b"n10s")
    rehearsal.stage_plugins(source, tmp_path / "pinned")
    assert {file.name: file.read_bytes() for file in (tmp_path / "pinned").iterdir()} == {
        "apoc.jar": b"apoc", "n10s.jar": b"n10s",
    }
    (source / "extra.jar").write_bytes(b"other")
    with pytest.raises(ValueError, match="only the two pinned"):
        rehearsal.stage_plugins(source, tmp_path / "unexpected")
    assert not (tmp_path / "unexpected").exists()


def sample_login(address):
    return f"NEO4J_URI={address}\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=sample\nNEO4J_DATABASE=neo4j\n".encode()


def test_committed_login_example_requires_and_accepts_the_disposable_password():
    example = Path(rehearsal.indexed.preflight.PROJECT) / "projection" / "neo4j-login.example"
    template = example.read_bytes()
    with pytest.raises(ValueError, match="requires NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD"):
        rehearsal.store_login(template, "source")
    filled = template + b"NEO4J_PASSWORD=example-only\n"
    assert rehearsal.store_login(filled, "source") == (
        "bolt://127.0.0.1:7687", ("neo4j", "example-only"),
    )


@pytest.mark.parametrize("address", [
    "bolt://example.com:7687", "neo4j://127.0.0.1:7687", "bolt://127.0.0.1:65536",
    "bolt://127.0.0.1", "bolt://127.0.0.1:7687/path",
])
def test_refuses_unverified_bolt_addresses(address):
    with pytest.raises(ValueError, match="requires a loopback Bolt URI"):
        rehearsal.store_login(sample_login(address), "source")


def test_refuses_duplicate_login_keys_and_non_rehearsal_database():
    content = sample_login("bolt://127.0.0.1:7687")
    with pytest.raises(ValueError, match="Invalid target login entry"):
        rehearsal.store_login(content + b"NEO4J_URI=bolt://127.0.0.1:7688\n", "target")
    with pytest.raises(ValueError, match="disposable neo4j database"):
        rehearsal.store_login(content.replace(b"NEO4J_DATABASE=neo4j", b"NEO4J_DATABASE=other"), "target")


@pytest.mark.parametrize("value", [b" secret", b"secret ", b'"secret', b"secret'"])
def test_refuses_ambiguous_credentials(value):
    login = sample_login("bolt://127.0.0.1:7687").replace(b"PASSWORD=sample", b"PASSWORD=" + value)
    with pytest.raises(ValueError, match="nonempty unquoted"):
        rehearsal.store_login(login, "source")


def test_refuses_login_without_explicit_database():
    login = sample_login("bolt://127.0.0.1:7687").replace(b"NEO4J_DATABASE=neo4j\n", b"")
    with pytest.raises(ValueError, match="and NEO4J_DATABASE"):
        rehearsal.store_login(login, "source")


def test_taxonomy_checks_the_indexed_answer(monkeypatch):
    pairs = {("DSBP-P-000001", "DSBP-P-000002")}

    class Driver:
        def execute_query(self, _, **params):
            assert params["broader"] == "skos_broader"
            assert params["retired"] == "owl_deprecated"
            assert params["inScheme"] == "skos_inScheme" and params["notation"] == "skos_notation"
            assert params["core"] == rehearsal.CORE_SCHEME
            assert params["database_"] == "neo4j"
            return SimpleNamespace(records=[{"parent": parent, "child": child} for parent, child in pairs])

    assert rehearsal.verify_taxonomy(Driver(), pairs, "_") == 1
    with pytest.raises(ValueError, match="1 missing, 1 extra"):
        rehearsal.verify_taxonomy(Driver(), {("DSBP-P-000002", "DSBP-P-000001")}, "_")


@pytest.fixture
def rehearsal_args(tmp_path, monkeypatch):
    for name in ("run", "pack", "plugins"):
        (tmp_path / name).mkdir()
    args = SimpleNamespace(bundle=tmp_path / "pack", run=tmp_path / "run", index=tmp_path / "index.json",
                           plugins=tmp_path / "plugins", work=tmp_path / "work", preview=True, plan=True,
                           source_env=tmp_path / "input-source.env", target_env=tmp_path / "input-target.env",
                           fuseki_jar=None)
    args.source_env.write_bytes(sample_login("bolt://127.0.0.1:7687"))
    args.target_env.write_bytes(sample_login("bolt://127.0.0.1:7688"))

    monkeypatch.setattr(rehearsal, "verified_inputs",
                        lambda *args, **kwargs: ("a" * 40, {"separator": "_", "replace_target": True},
                                                {"projection/run-manifest.json": "hash"}, b"receipt", {}))
    monkeypatch.setattr(rehearsal, "stage_plugins", lambda *args: None)
    monkeypatch.setattr(rehearsal.indexed, "OUTPUTS", ("run-manifest.json",))
    monkeypatch.setattr(rehearsal.indexed, "committed_files",
                        lambda *args: {rehearsal.ANSWER: b"parent,child\nDSBP-P-000001,DSBP-P-000002\n"})
    monkeypatch.setattr(rehearsal, "checked_file", lambda *args: b"manifest")
    monkeypatch.setattr(rehearsal, "snapshot_inputs", lambda *args: {})
    monkeypatch.setattr(rehearsal.indexed.preflight.skills, "verify", lambda *args, **kwargs: None)

    def snapshot(bundle, scratch, content, *, preview):
        receipt = scratch / "receipt.json"
        receipt.write_bytes(content)
        return receipt

    monkeypatch.setattr(rehearsal, "snapshot_skill", snapshot)
    monkeypatch.setattr(rehearsal, "verified_reports", lambda *args, **kwargs: {"graphHash": "a" * 64})
    monkeypatch.setattr(rehearsal, "save_store_checks", lambda *args, **kwargs: {"check.json": "b" * 64})
    return args


def test_plan_checks_files_without_opening_stores(rehearsal_args, monkeypatch):
    args = rehearsal_args
    work = args.work
    args.source_env = args.target_env = None
    monkeypatch.setitem(sys.modules, "neo4j", None)

    def checked_plan(command, *, cwd, env, check, capture_output, text):
        assert command[-3:] == ["--only", rehearsal.STEPS, "--plan"] and check and capture_output and text
        assert (cwd / "source.env").is_file() and (cwd / "target.env").is_file()
        driver = Path(command[2])
        assert driver.name == "run_projection.py" and driver.is_relative_to(cwd)
        assert cwd.parent == work
        assert env["PYTHONDONTWRITEBYTECODE"] == "1" and "PYTHONPATH" not in env and "PYTHONHOME" not in env
        return SimpleNamespace(stdout="load: runs\nreview: runs\ntags: runs\ncopy: runs\n")

    monkeypatch.setattr(rehearsal.subprocess, "run", checked_plan)
    rehearsal.execute(args)
    assert not list(work.glob("*.env"))
    assert (work / "projection" / "run-manifest.json").read_bytes() == b"manifest"
    assert (work / "rehearsal.json").is_file()



def test_live_rehearsal_refuses_the_same_port(rehearsal_args):
    args = rehearsal_args
    args.plan = False
    args.target_env.write_bytes(args.source_env.read_bytes())
    with pytest.raises(ValueError, match="different loopback ports"):
        rehearsal.execute(args)
    assert not args.work.exists()


def test_plan_refuses_login_arguments(rehearsal_args):
    with pytest.raises(ValueError, match="Omit --source-env"):
        rehearsal.execute(rehearsal_args)
    assert not rehearsal_args.work.exists()


def test_rehearsal_refuses_login_path_that_passes_through_bundle(rehearsal_args, make_symlink):
    args = rehearsal_args
    args.plan = False
    link = args.bundle / "login-directory"
    make_symlink(link, args.source_env.parent, target_is_directory=True)
    args.source_env = link / args.source_env.name
    with pytest.raises(ValueError, match="outside the release"):
        rehearsal.execute(args)
    assert not args.work.exists()


@pytest.mark.parametrize("target_state", [
    "populated", "plugin", "different", "matches", "alias", "schema", "extra-schema", "old-server",
    "missing-kernel", "duplicate-kernel", "enterprise", "old-source", "wrong-n10s", "wrong-apoc",
])
def test_live_rehearsal_checks_both_stores_before_load_and_reset(rehearsal_args, monkeypatch, target_state):
    args = rehearsal_args
    args.plan = False
    stores = {}
    commands = []

    class Driver:
        def __init__(self, source):
            self.source = source
            self.nodes = int(not source and target_state == "populated")
            self.reset = False
            self.constraints = [] if source or target_state != "schema" else [
                {"name": "already_exists", "type": "UNIQUENESS", "labelsOrTypes": ["Data"], "properties": ["id"]}]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def execute_query(self, query, **params):
            assert params["database_"] == "neo4j"
            if query.startswith("CALL db.info"):
                records = [{"id": "source-id" if self.source or target_state == "alias" else "target-id", "name": "neo4j"}]
            elif query.startswith("CALL dbms.components"):
                assert query == "CALL dbms.components() YIELD name, versions, edition RETURN name, versions, edition"
                old = (self.source and target_state == "old-source") or (not self.source and target_state == "old-server")
                edition = "enterprise" if target_state == "enterprise" else "community"
                kernel = {"name": "Neo4j Kernel", "versions": ["4.4" if old else rehearsal.SERVER_VERSION],
                          "edition": edition}
                records = [{"name": "Cypher", "versions": ["5", "25"], "edition": ""}]
                if target_state != "missing-kernel":
                    records.append(kernel)
                if target_state == "duplicate-kernel":
                    records.append(kernel)
            elif query == "RETURN n10s.version() AS n10s, apoc.version() AS apoc":
                assert self.source
                records = [{"n10s": "2025.05.0" if target_state == "wrong-n10s" else rehearsal.N10S_VERSION,
                            "apoc": "2025.05.0" if target_state == "wrong-apoc" else rehearsal.APOC_VERSION}]
            elif query.startswith("SHOW CONSTRAINTS"):
                records = self.constraints
            elif query.startswith("SHOW INDEXES"):
                records = []
            elif query.startswith("DROP CONSTRAINT"):
                self.constraints = []
                records = []
            elif query.startswith("SHOW PROCEDURES"):
                procedures = rehearsal.SOURCE_PROCEDURES if self.source or target_state == "plugin" else []
                records = [{"name": name} for name in procedures]
            elif query.startswith("MATCH (child"):
                records = [] if not self.source and target_state == "different" else [
                    {"parent": "DSBP-P-000001", "child": "DSBP-P-000002"}]
            elif "DELETE" in query:
                self.reset = True
                self.nodes = 0
                records = []
            elif query == "MATCH (n) RETURN count(n) AS nodes":
                records = [{"nodes": self.nodes}]
            else:
                raise AssertionError(f"Unexpected rehearsal query: {query}")
            return SimpleNamespace(records=records)

    def connect(address, *, auth, **_):
        assert auth == ("neo4j", "sample")
        driver = Driver(source=address.endswith(":7687"))
        stores[address] = driver
        return driver

    def run(command, *, cwd, env, check, **kwargs):
        commands.append(command[-1])
        config = json.loads((args.work / "neo4j-run.json").read_bytes())
        assert "replace_target" not in config
        for role, key in (("source", "neo4j_env"), ("target", "target_env")):
            assert Path(config[key]).read_bytes() == getattr(args, f"{role}_env").read_bytes()
        if command[-1] == "--plan":
            return SimpleNamespace(stdout="load: runs\nreview: runs\ntags: runs\ncopy: runs\n")
        else:
            for store in stores.values():
                store.nodes = 2
                label = "Data" if target_state == "extra-schema" and not store.source else "Resource"
                store.constraints = [{"name": "n10s_unique_uri", "type": "UNIQUENESS",
                                      "labelsOrTypes": [label], "properties": ["uri"]}]
        return SimpleNamespace(stdout="")

    monkeypatch.setitem(sys.modules, "neo4j", SimpleNamespace(GraphDatabase=SimpleNamespace(driver=connect)))
    monkeypatch.setattr(rehearsal.subprocess, "run", run)
    if target_state == "matches":
        rehearsal.execute(args)
        assert all(store.reset for store in stores.values())
        receipt = json.loads((args.work / "rehearsal.json").read_bytes())
        assert receipt["sourceN10sVersion"] == rehearsal.N10S_VERSION
        assert receipt["sourceApocVersion"] == rehearsal.APOC_VERSION
        assert receipt["storeChecks"] == {"check.json": "b" * 64}
        assert receipt["source"] == receipt["target"] == {
            "q01a_rows": 1, "after_reset_nodes": 0, "after_reset_constraints": 0, "after_reset_user_indexes": 0,
        }
    else:
        failure = {"populated": "not empty at start", "plugin": "must run without", "different": "q01a differs",
                   "alias": "same Neo4j database", "schema": "not empty at start", "extra-schema": "unexpected schema",
                   **dict.fromkeys(("old-server", "old-source", "missing-kernel", "duplicate-kernel", "enterprise"),
                                   "must run Neo4j Community"),
                   **dict.fromkeys(("wrong-n10s", "wrong-apoc"), "must run n10s")}
        with pytest.raises(ValueError, match=failure[target_state]):
            rehearsal.execute(args)
        assert not any(store.reset for store in stores.values())
        assert not (args.work / "rehearsal.json").exists()
    assert commands == (["--plan", rehearsal.STEPS] if target_state in {"different", "matches", "extra-schema"} else [])
    assert not list(args.work.rglob("*.env"))
    assert args.source_env.is_file() and args.target_env.is_file()


def test_plan_removes_credentials_after_a_partial_write(rehearsal_args, monkeypatch):
    args = rehearsal_args
    args.source_env = args.target_env = None

    def interrupted_write(path, *_):
        path.write_bytes(b"partial test credential")
        raise OSError("write interrupted")

    monkeypatch.setattr(rehearsal, "write_login", interrupted_write)
    with pytest.raises(OSError, match="write interrupted"):
        rehearsal.execute(args)
    assert not list(args.work.rglob("*.env"))



def test_zero_exit_does_not_accept_a_plan_that_skips_a_step(tmp_path, monkeypatch):
    monkeypatch.setattr(rehearsal.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        stdout="load: runs\nreview: runs\ntags: runs\ncopy: skipped, missing inputs\n"))
    with pytest.raises(ValueError, match="does not schedule the expected"):
        rehearsal.verify_plan(["driver"], cwd=tmp_path, env={})



def test_snapshot_inputs_detects_changes_to_indexed_bytes(tmp_path):
    run, work = tmp_path / "run", tmp_path / "work"
    original = run / "derived" / "profile.json"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"checked profile")
    config = {"projection_config": str(original), "files": [], "shapes": []}
    expected = sha256(original.read_bytes()).hexdigest()
    snapshots = rehearsal.snapshot_inputs(run, work, config, {"derived/profile.json": expected})
    name = "indexed-inputs/derived/profile.json"
    assert snapshots == {name: expected}
    assert Path(config["projection_config"]) == work / name
    (work / name).write_bytes(b"changed")
    with pytest.raises(ValueError, match="offline projection changed"):
        rehearsal.checked_file(work, name, snapshots[name])


@pytest.mark.parametrize("outcome", ["matched", "missing", "different", "review-error"])
def test_verify_live_reports_binds_copy_to_the_validated_load(tmp_path, monkeypatch, outcome):
    def write(name, data):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")

    calls = []

    def checker(command, **kwargs):
        calls.append(command)
        assert "check-report" in command and kwargs["check"]

    monkeypatch.setattr(rehearsal.subprocess, "run", checker)
    digest = "a" * 64
    write("projection-manifest.json", {})
    write("projection-report.json", {
        "plugin_jars_sha256": {name: key for key, name in rehearsal.PLUGIN_DIGESTS.items()},
        "determinism_hash_sorted": digest,
    })
    write("model-review.json", {"errors": 0, "offenders_capped": False})
    if outcome != "missing":
        write("model-review-target.json", {"errors": int(outcome == "review-error"), "offenders_capped": False})
    graph_hash = ("b" * 64) if outcome == "different" else digest
    stdout = f"the target hash equals the source hash: {graph_hash}\n"
    if outcome == "matched":
        receipt = rehearsal.verified_reports(tmp_path, stdout, scratch=tmp_path, env={})
        assert receipt["graphHash"] == digest
        assert len(receipt["reports"]) == 3
    else:
        with pytest.raises(ValueError, match="Expected a regular file|same graph hash|model review"):
            rehearsal.verified_reports(tmp_path, stdout, scratch=tmp_path, env={})
    assert len(calls) == 1


@pytest.mark.parametrize("broken", [None, "empty-start", "incorrect-hops", "duplicate", "empty-map"])
def test_reports_cover_every_walk_in_both_stores(tmp_path, broken):
    queries = [{"name": "Core walk", "iri": "https://example.org/start", "hops": 2}]
    report = {"agree": True, "module_map": {"equal": True, "rows": [1, 1]},
              "walks": [{**queries[0], "equal": True, "edges": [2, 2]}]}
    (tmp_path / "explore-report.json").write_text(json.dumps(report))
    if broken == "empty-start":
        report["walks"][0]["edges"] = [0, 0]
    elif broken == "incorrect-hops":
        report["walks"][0]["hops"] = 3
    elif broken == "duplicate":
        report["walks"] *= 2
    elif broken == "empty-map":
        report["module_map"]["rows"] = [0, 0]
    target = tmp_path / "explore-report-target.json"
    target.write_text(json.dumps(report))
    if broken:
        with pytest.raises(ValueError, match="did not verify all walks: explore-report-target"):
            rehearsal.verify_walk_reports(tmp_path, queries)
    else:
        assert rehearsal.verify_walk_reports(tmp_path, queries)["explore-report-target.json"] == (
            sha256(target.read_bytes()).hexdigest()
        )


def test_walk_plan_checks_jar_and_uses_no_live_fuseki(rehearsal_args, monkeypatch):
    args = rehearsal_args
    args.source_env = args.target_env = None
    args.fuseki_jar = args.work.parent / "fuseki.jar"
    verified = []
    monkeypatch.setattr(rehearsal, "verify_jar", verified.append)

    def unexpected_server(*args):
        raise AssertionError("Plan started Fuseki")

    monkeypatch.setattr(rehearsal, "disposable_server", unexpected_server)
    walks = b'{"queries": [{"name": "Walk", "iri": "https://example.org/start", "hops": 2}]}'
    monkeypatch.setattr(rehearsal.indexed, "committed_files", lambda *args: {
        rehearsal.ANSWER: b"parent,child\nDSBP-P-000001,DSBP-P-000002\n",
        rehearsal.WALKS: walks,
    })

    def verify(command, *, cwd, env, steps):
        assert steps == rehearsal.STEPS + ",explore"
        assert command[-1] == steps
        config = json.loads((args.work / "neo4j-run.json").read_bytes())
        assert config["explore_fuseki"] == "http://127.0.0.1:1/plan"
        assert Path(config["queries"]).read_bytes() == walks

    monkeypatch.setattr(rehearsal, "verify_plan", verify)
    rehearsal.execute(args)
    assert verified == [args.fuseki_jar]
    assert (args.work / "walks.json").read_bytes() == walks


@pytest.mark.parametrize("change", [None, {"matches": False}, {"databaseId": "other-db"}])
def test_saves_store_check_reports_only_when_both_are_current(tmp_path, monkeypatch, change):
    work = tmp_path / "evidence"
    projected = tmp_path / "projection"
    work.mkdir()
    projected.mkdir()
    scratch = tmp_path / "scratch"
    manifest = b'{"manifest":true}'
    report = b'{"report":true}'
    (projected / "projection-manifest.json").write_bytes(manifest)
    (projected / "projection-report.json").write_bytes(report)
    logins = {"source": ("bolt://127.0.0.1:18100", ("neo4j", "fixture-source")),
              "target": ("bolt://127.0.0.1:18101", ("neo4j", "fixture-copy"))}
    database_ids = {"source": "source-db", "target": "copy-db"}
    expected = {"sourceCommit": "indexed", "loadReportSha256": sha256(report).hexdigest(),
                "planned": False, "matches": True, "expectedGraphHash": "1" * 64,
                "actualGraphHash": "1" * 64, "nodes": 2, "relationships": 1}

    def observe(path, manifest_bytes, report_bytes, *, commit, separator, login):
        assert (path, manifest_bytes, report_bytes, commit, separator) == (scratch, manifest, report, "indexed", "_")
        role = "source" if login["NEO4J_URI"].endswith(":18100") else "target"
        assert login["NEO4J_PASSWORD"] == logins[role][1][1] and login["NEO4J_DATABASE"] == "neo4j"
        observation = dict(expected, databaseId=database_ids[role])
        return observation | change if role == "target" and change is not None else observation

    monkeypatch.setattr(rehearsal, "observe", observe)
    args = (work, projected, scratch)
    kwargs = dict(commit="indexed", separator="_", logins=logins, database_ids=database_ids)
    if change is not None:
        with pytest.raises(ValueError, match="target store check differs"):
            rehearsal.save_store_checks(*args, **kwargs)
        assert not list(work.iterdir())
    else:
        from sync_store_reports import neo4j_result

        checks = rehearsal.save_store_checks(*args, **kwargs)
        for role, filename in (("source", "neo4j-source-check.json"), ("target", "neo4j-copy-check.json")):
            raw = (work / filename).read_bytes()
            observed = json.loads(raw)
            assert checks[filename] == sha256(raw).hexdigest()
            assert observed == dict(expected, databaseId=database_ids[role])
            assert neo4j_result(observed, expected) == "current"


def test_model_receipts_bind_overlay_observations_to_the_reference_database(tmp_path):
    replacement = {"source_commit": "commit", "model_dataset_sha256": "digest",
                   "nodes": [{"labels": ["LogicalModel", "Model"], "props": {"uri": "urn:model"}}], "edges": []}
    expected = rehearsal.expectation(replacement)
    observed = {**expected, "inbound": False, "empty": False,
                "content_sha256": expected["marker"]["content_sha256"]}
    roles = {"source": "neo4j-source", "target": "neo4j-copy"}
    reports = {}
    for role, stem in roles.items():
        (tmp_path / f"{stem}-check.json").write_text(json.dumps({"databaseId": role, "matches": True}))
        reports[role] = {"database_id": role, "replacement_check": observed}
    reports["target"]["database_id"] = "source"
    with pytest.raises(ValueError, match="selected database or overlay"):
        rehearsal.save_model_store_checks(tmp_path, reports, replacement)
    assert list(tmp_path.glob("*model-check.json")) == []

    reports["target"]["database_id"] = "target"
    digests = rehearsal.save_model_store_checks(tmp_path, reports, replacement)
    for role, stem in roles.items():
        filename = f"{stem}-model-check.json"
        assert len(digests[filename]) == 64
        receipt = json.loads((tmp_path / filename).read_bytes())
        assert receipt["databaseId"] == role
        assert receipt["modelOverlay"] == {"expected": expected, "observed": observed, "matches": True}


@pytest.mark.parametrize("problem, message", [
    ("technical", "Technical Graph check differs"),
    ("companion_load", "Logical Model companion observations differ"),
    ("companion_reset", "Logical Model companion observations differ"),
])
def test_technical_receipt_rejects_invalid_worker_observations(problem, message):
    def expected(marker):
        return {"marker": {"content_sha256": marker}, "node_count": 2, "edge_count": 1}

    def checked(plan, *, changed):
        return {**plan, "content_sha256": plan["marker"]["content_sha256"],
                "empty": False, "inbound": False, "changed": changed}

    technical, companion = expected("technical"), expected("logical")
    reports = {"source": {
        "replacement_check": checked(technical, changed=False),
        "companion_load": checked(companion, changed=True),
        "companion_reset": {"changed": True, "state": "empty", "empty": True},
    }}
    rehearsal.verify_technical_reports(reports, technical, companion)

    if problem == "technical":
        reports["source"]["replacement_check"]["content_sha256"] = "unexpected"
    else:
        reports["source"][problem]["changed"] = False
    with pytest.raises(ValueError, match=message):
        rehearsal.verify_technical_reports(reports, technical, companion)


@pytest.mark.parametrize("problem, message", [
    (None, None),
    ("database", "different database"),
    ("technical", "differs from the selected overlay"),
    ("companion", "differs from the fixed companion"),
    ("reference-hash", "used a different reference graph"),
    ("reference-report", "projection changed"),
])
def test_technical_rehearsal_saves_bound_results_before_reset(tmp_path, problem, message):
    def marker_plan(name):
        return {"marker": {"content_sha256": name}, "edge_count": 1, "node_count": 2}

    def observation(expectation):
        return {**expectation, "content_sha256": expectation["marker"]["content_sha256"],
                "empty": False, "inbound": False}

    technical, companion = marker_plan("technical"), marker_plan("companion")
    reports, reference_digests = {}, {}
    for role, stem in (("source", "neo4j-source"), ("target", "neo4j-copy")):
        reference = json.dumps({"databaseId": role, "expectedGraphHash": "reference",
                                "actualGraphHash": "reference"}).encode()
        name = f"{stem}-check.json"
        (tmp_path / name).write_bytes(reference)
        reference_digests[name] = sha256(reference).hexdigest()
        reports[role] = {
            "database_id": role,
            "replacement_check": dict(observation(technical), database_id=role, reference_hash="reference",
                                      model_companion=observation(companion)),
        }
    if problem is not None:
        if problem == "database":
            reports["target"]["replacement_check"]["database_id"] = "another"
        elif problem == "reference-hash":
            reports["target"]["replacement_check"]["reference_hash"] = "unexpected"
        elif problem == "technical":
            reports["target"]["replacement_check"]["content_sha256"] = "different"
        elif problem == "companion":
            reports["target"]["replacement_check"]["model_companion"]["content_sha256"] = "different"
        else:
            (tmp_path / "neo4j-copy-check.json").write_text("{}")
        with pytest.raises(ValueError, match=message):
            rehearsal.save_technical_store_checks(tmp_path, reports, technical, companion, reference_digests)
        assert not list(tmp_path.glob("*-technical-check.json"))
        return

    digests = rehearsal.save_technical_store_checks(tmp_path, reports, technical, companion, reference_digests)
    assert len(digests) == 2
    for name, digest in digests.items():
        content = (tmp_path / name).read_bytes()
        assert sha256(content).hexdigest() == digest
        saved = json.loads(content)
        assert saved["technicalOverlay"]["observed"] == observation(technical)
        assert saved["modelOverlay"]["observed"] == observation(companion)
        assert saved["actualGraphHash"] == "reference"
