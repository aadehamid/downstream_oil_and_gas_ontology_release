"""Check the reviewed source and atomic target replacement boundaries."""

from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

import replace_neo4j_projection as replacement


def inventory(tx, *callbacks):
    return tx.inventory()


class Graph:
    def __init__(self):
        self.database = {"id": "target", "name": "projection"}
        self.content = "previous"
        self.extra = 0
        self.schema = "schema"
        self.property = "tag copied from source"
        self.calls = []

    def inventory(self):
        size = int(self.content != "empty")
        return {"databaseId": self.database["id"], "databaseName": self.database["name"],
                "actualGraphHash": self.content, "nodes": size, "relationships": size,
                "databaseContentSha256": self.content, "databaseSchemaSha256": self.schema,
                "totalNodes": size + self.extra, "totalRelationships": size}

    def run(self, query, **kwargs):
        if query.startswith("CALL db.info()"):
            return SimpleNamespace(single=lambda strict: self.database)
        self.calls.append(query)
        if query == "write-edges":
            self.content = "incoming"
        return SimpleNamespace(consume=lambda: None)


@pytest.fixture
def selected(monkeypatch):
    monkeypatch.setattr(replacement, "inventory", inventory)

    def batches(tx, query, size):
        assert size == 1000
        if query == "nodes":
            yield [{"uri": "example", "labels": ["Resource"], "props": {"graph": tx.property}}]
        else:
            yield [{"s": "example", "t": "REF", "o": "example", "props": {}}]

    def normalize(nodes, edges):
        return nodes, edges

    copy = SimpleNamespace(batches=batches, NODES="nodes", EDGES="edges",
                           WRITE_NODES="write-nodes", WRITE_EDGES="write-edges")
    load = SimpleNamespace(canonical_dump=normalize, hash_graph=None, dump=None,
                           graph_hash=lambda nodes, edges: "incoming")
    graph = Graph()
    inspection = {**graph.inventory(), "expectedGraphHash": "previous"}
    incoming = {"databaseId": "source", "expectedGraphHash": "incoming"}
    nodes, edges = replacement.resource_rows(graph, copy)
    return graph, dict(inspection=inspection, incoming=incoming, name="projection", nodes=nodes, edges=edges,
                       copy=copy, load=load)


def test_atomic_replacement_writes_nodes_before_edges_and_can_repeat(selected):
    graph, options = selected
    assert replacement.replace(graph, **options)["changed"]
    assert graph.calls == ["MATCH (node:Resource) DETACH DELETE node", "write-nodes", "write-edges"]
    assert not replacement.replace(graph, **options)["changed"]
    assert len(graph.calls) == 3


@pytest.mark.parametrize("drift, message", [
    ("identity", "same database"),
    ("schema", "identity or schema"),
    ("other-graph", "must hold only the reference projection"),
    ("previous", "differs from the inspected previous release"),
])
def test_replacement_refuses_unknown_target_before_any_write(selected, drift, message):
    graph, options = selected
    if drift == "identity":
        graph.database["id"] = "source"
    elif drift == "schema":
        graph.schema = "new-schema"
    elif drift == "other-graph":
        graph.extra = 1
    else:
        graph.content = "new-unrelated"
    with pytest.raises(replacement.RefusedReset, match=message):
        replacement.replace(graph, **options)
    assert graph.calls == []


def test_first_copy_requires_empty_content_and_can_confirm_an_exact_retry(selected):
    graph, options = selected
    graph.content = "empty"
    options.update(first_copy=True, inspection=graph.inventory())
    assert replacement.replace(graph, **options)["changed"]
    assert graph.calls == ["write-nodes", "write-edges"]
    assert not replacement.replace(graph, **options)["changed"]
    assert graph.calls == ["write-nodes", "write-edges"]


@pytest.mark.parametrize("content", ["previous", "unrelated"])
def test_first_copy_refuses_a_target_populated_after_inspection(selected, content):
    graph, options = selected
    graph.content = "empty"
    options.update(first_copy=True, inspection=graph.inventory())
    graph.content = content
    with pytest.raises(replacement.RefusedReset, match="not the inspected empty database"):
        replacement.replace(graph, **options)
    assert graph.calls == []


@pytest.mark.parametrize(("key", "value"), [
    ("planned", True), ("databaseId", ""), ("databaseName", "other"),
    ("nodes", False), ("totalNodes", 1), ("totalRelationships", 1),
    ("loadReportSha256", "other"), ("databaseSchemaSha256", "not-a-digest"),
])
def test_first_copy_checks_the_empty_inspection(key, value):
    selected = {"sourceCommit": "a" * 40, "loadReportSha256": "b" * 64, "expectedGraphHash": "c" * 64}
    observed = {**selected, "planned": False, "databaseId": "target", "databaseName": "projection",
                "nodes": 0, "relationships": 0, "totalNodes": 0, "totalRelationships": 0,
                "databaseContentSha256": "d" * 64, "databaseSchemaSha256": "e" * 64}
    replacement.validate_empty_inspection(observed, selected, "projection")
    with pytest.raises(ValueError, match="empty target inspection"):
        replacement.validate_empty_inspection({**observed, key: value}, selected, "projection")


def test_overwriting_only_a_module_tag_fails_the_exact_copy_comparison(selected):
    graph, options = selected
    graph.property = "different tag"
    with pytest.raises(replacement.RefusedReset, match="failed verification"):
        replacement.replace(graph, **options)
    assert graph.calls[-1] == "write-edges"


def test_source_check_verifies_the_database_identity_and_extracted_rows(selected):
    graph, options = selected
    args = dict(observation=options["incoming"], name="projection", copy=options["copy"], load=options["load"])
    with pytest.raises(replacement.RefusedReset, match="source connection"):
        replacement.source_rows(graph, **args)
    graph.database["id"] = "source"
    assert replacement.source_rows(graph, **args) == (options["nodes"], options["edges"])
    options["load"].graph_hash = lambda *a: "drifted"
    with pytest.raises(replacement.RefusedReset, match="source projection differs"):
        replacement.source_rows(graph, **args)
    assert graph.calls == []


@pytest.mark.parametrize(("node_tag", "edge_tag"), [
    ("urn:version:other", "urn:version:expected"),
    ("urn:version:expected", None),
    ("urn:version:expected", "urn:version:expected"),
])
def test_source_tag_validation_checks_both_nodes_and_edges(tmp_path, monkeypatch, node_tag, edge_tag):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "inferred.nt").write_text("")
    expected = "urn:version:expected"
    nodes = [{"uri": "urn:example", "props": {"graph": node_tag}}]
    edges = [{"s": "urn:example", "t": "example_link", "o": "urn:example", "props": {"graph": edge_tag}}]

    def compare(observed_nodes, observed_edges, expected_nodes, expected_edges, prefixes, separator):
        assert expected_nodes == {"urn:example": expected}
        assert expected_edges == {("urn:example", "urn:example:link", "urn:example"): expected}
        assert prefixes == {"example": "urn:example:"} and separator == "_"
        return {"wrong_tag": [item for item in observed_nodes + observed_edges if item["tag"] != expected]}

    tags = SimpleNamespace(TAG="graph", read_packages=lambda files: files, compare=compare,
                           expected_tags=lambda files, inferred: (
                               {"urn:example": expected}, {("urn:example", "urn:example:link", "urn:example"): expected},
                           ))
    build = SimpleNamespace(load_config=lambda path: SimpleNamespace(prefixes={"example": "urn:example:"}),
                            check_prefixes=lambda prefixes, separator: None)
    inputs = {"files": ["selected.ttl"], "config": "projection-config.json", "separator": "_"}
    if node_tag == edge_tag == expected:
        replacement.verify_source_tags(nodes, edges, tags, inputs, build)
    else:
        with pytest.raises(replacement.RefusedReset, match="source module tags differ"):
            replacement.verify_source_tags(nodes, edges, tags, inputs, build)


def test_file_plan_verifies_both_packages_before_any_live_inputs(monkeypatch, tmp_path):
    selected = []

    @contextmanager
    def verify(*args, preview):
        assert preview
        selected.append(args[0])
        yield tmp_path, b"manifest", b"report", str(args[0]), "_", {}

    monkeypatch.setattr(replacement, "verified_selection", verify)
    monkeypatch.setattr(replacement, "observe", lambda *a, **kw: {"sourceCommit": kw["commit"]})
    monkeypatch.setattr(replacement, "apply", lambda *a, **kw: pytest.fail("Connected to Neo4j"))
    current = (Path("incoming"), None, None, None)
    previous = (Path("previous"), None, None, None)
    result = replacement.run(current, previous, preview=True)
    assert result == {"planned": True, "incoming": {"sourceCommit": "incoming"}, "previous": {"sourceCommit": "previous"}}
    assert selected == [current[0], previous[0]]
    with pytest.raises(ValueError, match="both logins and observations"):
        replacement.run(current, previous, preview=True, target_login=Path("login"))
    assert selected == [current[0], previous[0]]


@pytest.mark.parametrize(("mode", "kind", "content", "message"), [
    (b"100644", b"blob", b"altered", "differs from Git"),
    (b"100644", b"blob", None, "Expected a regular file"),
    (b"160000", b"commit", None, "unsupported Git entry"),
])
def test_historical_tree_refuses_unverified_entries(tmp_path, mode, kind, content, message):
    from hashlib import sha1

    digest = sha1(b"blob 4\0safe", usedforsecurity=False).hexdigest().encode()
    entries = b" ".join((mode, kind, digest)) + b"\tsupport.py\0"
    if content is not None:
        (tmp_path / "support.py").write_bytes(content)
    with pytest.raises(ValueError, match=message):
        replacement.verify_staged_tree(tmp_path, entries)


@pytest.mark.parametrize("dirty", ["untracked", "ignored", "assume-unchanged", "skip-worktree", "filter", "user-attributes", "committed-attributes"])
def test_staged_history_uses_only_committed_tools(tmp_path, monkeypatch, dirty):
    import json
    import subprocess

    root = tmp_path / "prior-checkout"
    root.mkdir()
    version = root / "ds_business_process/batches/B72-release-package-inputs"
    version.mkdir(parents=True)
    script = version / "check_neo4j_projection.py"
    script.write_text(
        'import json, subprocess, sys\n'
        'from support import VALUE\n'
        'assert VALUE == "safe"\n'
        'from pathlib import Path\n'
        'assert Path(__file__).with_name("support.py").read_bytes() == b"VALUE = \'safe\'\\n"\n'
        'assert subprocess.check_output(["git", "check-attr", "eol", "--", "support.py"], text=True).strip() '
        '== "support.py: eol: unspecified"\n'
        'assert "--plan" in sys.argv and "--preview" in sys.argv\n'
        'assert "--login" not in sys.argv\n'
        'print(json.dumps({"sourceCommit": subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip(),'
        ' "planned": True, "expectedGraphHash": "a"*64, "loadReportSha256": "b"*64}))\n')
    support = version / "support.py"
    support.write_text("VALUE = 'safe'\n")
    (root / ".gitignore").write_text("shadow.py\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                    "commit", "-qm", "Test verifier"], check=True)
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    index = tmp_path / "prior-index.json"
    index.write_text(json.dumps({"commit": commit}))
    paths = tmp_path / "bundle", index, tmp_path / "projection", tmp_path / "report"
    with pytest.raises(ValueError, match="commit in the source repository"):
        replacement.historical_check(paths, preview=True)
    monkeypatch.setattr(replacement, "REPO_ROOT", root)
    assert replacement.historical_check(paths, preview=True)["sourceCommit"] == commit
    if dirty == "untracked":
        subprocess.run(["git", "-C", str(root), "config", "status.showUntrackedFiles", "no"], check=True)
        (root / "dirty.txt").write_text("changed")
    elif dirty == "ignored":
        (version / "shadow.py").write_text("raise AssertionError('ignored Python module')")
    elif dirty == "filter":
        (root / ".git/info/attributes").write_text("support.py filter=hide\n")
        subprocess.run(["git", "-C", str(root), "config", "filter.hide.clean", "cat"], check=True)
        support.write_text("raise AssertionError('filtered tracked edit')")
    elif dirty == "committed-attributes":
        (root / ".gitattributes").write_text("support.py text eol=crlf\n")
        subprocess.run(["git", "-C", str(root), "add", ".gitattributes"], check=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                        "commit", "-qm", "Convert checkout line endings"], check=True)
        commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        index.write_text(json.dumps({"commit": commit}))
        with pytest.raises(ValueError, match="differs from Git:.*support.py"):
            replacement.historical_check(paths, preview=True)
        return
    elif dirty == "user-attributes":
        config = tmp_path / "xdg" / "git"
        config.mkdir(parents=True)
        (config / "attributes").write_text("support.py text eol=crlf\n")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(config.parent))
    else:
        subprocess.run(["git", "-C", str(root), "update-index", f"--{dirty}",
                        support.relative_to(root).as_posix()], check=True)
        support.write_text("raise AssertionError('hidden tracked edit')")
    assert replacement.historical_check(paths, preview=True)["sourceCommit"] == commit
