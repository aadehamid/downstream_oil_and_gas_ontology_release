"""Verify package graph identity and refusal to overwrite or clear a foreign dataset."""

from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import re
import sys

import pyoxigraph as ox
import pytest

import load_databricks_first
import load_fuseki as loader
import rehearse_databricks


@pytest.fixture
def rdfstore():
    path = loader.PROJECT.parent / "skills/rdf-store/scripts/rdfstore.py"
    spec = importlib.util.spec_from_file_location("test_release_rdfstore", path)
    library = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(library)
    return library


@pytest.fixture
def package(tmp_path, monkeypatch, rdfstore):
    folder = Path("releases/core/1.0.0-rc.2")

    def record(path, content):
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        return {"path": path.as_posix(), "sha256": sha256(content).hexdigest()}

    data = b"""
        <item> <https://example.test/p> _:local,
            "A 'quoted' name"@en, "001"^^<http://www.w3.org/2001/XMLSchema#integer> .
    """
    content = record(folder / "core.ttl", data)
    shapes = record(folder / "shapes.ttl", data)
    manifest = record(folder / "manifest.json", json.dumps({
        "files": {"core.ttl": content["sha256"], "shapes.ttl": shapes["sha256"]},
    }).encode())
    catalog = record(Path("releases/catalog.ttl"), data)
    index = {"preview": True, "commit": "source-commit", "modules": ["core"],
             "inputs": [dict(content, module="core", version="1.0.0-rc.2")],
             "packageRecords": {"core": {"manifest": manifest}},
             "bundleFiles": {"releases/catalog.ttl": catalog["sha256"]}}
    monkeypatch.setattr(loader.build_index, "verify_reviewed_index", lambda *a, **kw: index)
    monkeypatch.setattr(loader.build_index, "MODULES", {"core"})
    monkeypatch.setattr(loader, "rdf_library", lambda *a: rdfstore)
    return tmp_path, tmp_path / "preview-index.json"


def test_named_graphs_keep_package_bases_and_blank_node_scopes(package):
    dataset, commit, library = loader.release_dataset(*package, preview=True)
    base = loader.build_index.MODULE_NAMESPACE
    quads = {q.graph_name.value: q for q in dataset if isinstance(q.object, ox.BlankNode)}
    assert commit == "source-commit"
    assert set(quads) == {base + "catalog", base + "core/1.0.0-rc.2", base + "core/1.0.0-rc.2/shapes"}
    assert quads[base + "core/1.0.0-rc.2/shapes"].subject.value == base + "core/1.0.0-rc.2/item"
    assert len({q.object for q in quads.values()}) == 3
    assert not library.shared_blank_nodes(dataset)


def test_databricks_rehearsal_preserves_named_graphs_and_rdf_terms(package, rdfstore, monkeypatch):
    passed, report = rehearse_databricks.rehearse(*package, preview=True)
    assert passed
    assert report["source_commit"] == "source-commit"
    assert report["preview"] is True
    assert report["row_count"] == 9
    assert report["columns"] == ["subject", "predicate", "object", "object_kind", "datatype", "lang", "graph"]
    assert report["comparison"]["hashes_equal"] is True

    original = rdfstore.from_rows

    def lose_language(rows):
        return original(row[:5] + (None, row[6]) for row in rows)

    monkeypatch.setattr(rdfstore, "from_rows", lose_language)
    passed, report = rehearse_databricks.rehearse(*package, preview=True)
    assert not passed
    assert report["comparison"]["actual_quads"] == report["comparison"]["expected_quads"] == 9
    assert report["comparison"]["hashes_equal"] is False


def test_store_input_changed_after_index_verification_is_refused(package):
    bundle, _ = package
    (bundle / "releases/core/1.0.0-rc.2/shapes.ttl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed after index verification"):
        loader.release_dataset(*package, preview=True)


def test_store_requires_the_complete_index_and_explicit_preview(package, monkeypatch):
    with pytest.raises(ValueError, match="marked preview"):
        loader.release_dataset(*package)
    monkeypatch.setattr(loader.build_index, "MODULES", {"core", "kpi"})
    with pytest.raises(ValueError, match="complete package"):
        loader.release_dataset(*package, preview=True)


@pytest.mark.parametrize("action", ["load", "reset"])
def test_foreign_nonempty_dataset_is_not_written(action, rdfstore):
    def dataset(graph):
        return ox.Dataset(ox.parse(f"<urn:s> <urn:p> <urn:o> <urn:{graph}> .", format=ox.RdfFormat.N_QUADS))

    class ForeignStore:
        def export(self):
            return dataset("foreign")

        def publish(self, _):
            pytest.fail("The loader must preserve unrelated data.")

        def _request(self, *_):
            pytest.fail("Reset must preserve unrelated data.")

    with pytest.raises(ValueError, match="different graph selection|match the selected package"):
        loader.operate(ForeignStore(), dataset("expected"), action, rdfstore)


def test_unknown_operation_is_refused_before_store_access():
    with pytest.raises(ValueError, match="Unknown Fuseki action"):
        loader.operate(None, None, "repeat", None)


def test_replace_removes_retired_graphs_and_reloads_shared_graphs(rdfstore):
    previous = ox.Dataset(ox.parse(
        '<urn:s> <urn:p> <urn:old> <urn:previous> .\n<urn:s> <urn:p> <urn:old> <urn:shared> .',
        format=ox.RdfFormat.N_QUADS,
    ))
    proposed = ox.Dataset(ox.parse(
        '<urn:s> <urn:p> <urn:new> <urn:current> .\n<urn:s> <urn:p> "new"@en <urn:shared> .',
        format=ox.RdfFormat.N_QUADS,
    ))

    class Store:
        update_url = "http://127.0.0.1:1234/test/update"

        def __init__(self):
            self.dataset = previous
            self.updates = []

        def export(self):
            return self.dataset

        def _request(self, url, method, content, headers):
            assert url == self.update_url and method == "POST"
            assert headers == {"Content-Type": "application/sparql-update"}
            self.updates.append(content.decode())
            self.dataset = proposed

    store = Store()
    passed, report = loader.operate(store, proposed, "replace", rdfstore, previous=previous)
    assert passed and report["published"]
    assert report["previous_hash"] == rdfstore.dataset_hash(previous)
    [update] = store.updates
    assert update.startswith("DROP SILENT GRAPH <urn:previous> ;\nDROP SILENT GRAPH <urn:shared>")
    assert "INSERT DATA { GRAPH <urn:current>" in update
    assert 'INSERT DATA { GRAPH <urn:shared> {\n<urn:s> <urn:p> "new"@en .' in update
    passed, report = loader.operate(store, proposed, "replace", rdfstore, previous=previous)
    assert passed and not report["published"]
    assert len(store.updates) == 1


@pytest.mark.parametrize("extra_graph", (ox.DefaultGraph(), ox.NamedNode("urn:example:deployment")))
def test_replace_refuses_a_dataset_with_an_unrelated_graph(rdfstore, extra_graph):
    previous = ox.Dataset(ox.parse('<urn:s> <urn:p> <urn:old> <urn:previous> .', format=ox.RdfFormat.N_QUADS))
    proposed = ox.Dataset(ox.parse('<urn:s> <urn:p> <urn:new> <urn:current> .', format=ox.RdfFormat.N_QUADS))
    actual = ox.Dataset(previous)
    actual.add(ox.Quad(ox.NamedNode("urn:s"), ox.NamedNode("urn:p"), ox.NamedNode("urn:extra"), extra_graph))

    class Store:
        def export(self):
            return actual

        def _request(self, *args):
            pytest.fail("Replacement must preserve unrelated data.")

    with pytest.raises(ValueError, match="match the verified previous package"):
        loader.operate(Store(), proposed, "replace", rdfstore, previous=previous)


def test_rdf_library_uses_the_selected_commit_receipt(tmp_path, monkeypatch):
    script = tmp_path / loader.SKILL
    script.parent.mkdir(parents=True)
    script.write_bytes(b"PROOF = 'indexed bytes'\n")
    receipt = json.dumps({"preview": True, "files": [{
        "path": loader.SKILL, "mode": "100644", "sha256": sha256(script.read_bytes()).hexdigest(),
    }]}).encode()
    path = tmp_path / "migration/skills-source.json"
    path.parent.mkdir()
    path.write_bytes(receipt)

    def indexed_files(commit, names):
        assert commit == "selected-commit" and names == (loader.RECEIPT,)
        return {loader.RECEIPT: receipt}

    monkeypatch.setattr(loader, "committed_files", indexed_files)
    assert loader.rdf_library(tmp_path, True, "selected-commit").PROOF == "indexed bytes"
    script.write_bytes(b"raise RuntimeError('untrusted script ran')\n")
    with pytest.raises(ValueError, match="differs from its receipt"):
        loader.rdf_library(tmp_path, True, "selected-commit")
    path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="assembled skill receipt differs"):
        loader.rdf_library(tmp_path, True, "selected-commit")


@pytest.fixture
def reviewed_package(package, monkeypatch):
    original = loader.build_index.verify_reviewed_index

    def reviewed(*args, **kwargs):
        index = original(*args, **kwargs)
        return {key: value for key, value in index.items() if key != "preview"}

    monkeypatch.setattr(loader.build_index, "verify_reviewed_index", reviewed)
    return package


@pytest.fixture
def spark(rdfstore, monkeypatch):
    monkeypatch.setitem(sys.modules, "rdfstore", rdfstore)
    spec = importlib.util.spec_from_file_location(
        "b72_spark_fixture", Path(rdfstore.__file__).with_name("test_rdf_store.py")
    )
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)

    class Spark(fixture.FakeSpark):
        catalog = property(lambda self: self)
        before_create = None
        on_staging_read = None
        detail = {"format": "delta", "partitionColumns": []}
        dtypes = [(column, "string") for column in rdfstore.COLUMNS]

        def table(self, table):
            assert table in self.tables
            return SimpleNamespace(dtypes=self.dtypes)

        def tableExists(self, table):
            return table in self.tables

        def sql(self, sql):
            create_staging = re.match(r"CREATE TABLE (\S+) \(", sql)
            if create_staging:
                if create_staging[1] in self.tables:
                    raise RuntimeError("Staging already exists")
                result = super().sql(sql.replace("CREATE TABLE ", "CREATE OR REPLACE TABLE ", 1))
                self.statements[-1] = sql
                return result
            detail = re.fullmatch(r"DESCRIBE DETAIL (\S+)", sql)
            if detail:
                assert detail[1] in self.tables
                self.statements.append(sql)
                return fixture.FakeResult([self.detail])
            delete = re.fullmatch(r"DELETE FROM (\S+)", sql)
            if delete:
                self.statements.append(sql)
                self.tables[delete[1]].clear()
                return fixture.FakeResult([])
            columns = ", ".join(rdfstore.COLUMNS)
            escaped = re.escape(columns)
            overwrite = re.fullmatch(rf"INSERT OVERWRITE TABLE (\S+) \({escaped}\) SELECT {escaped} FROM (\S+)", sql)
            if overwrite:
                self.statements.append(sql)
                self.tables[overwrite[1]][:] = self.tables[overwrite[2]]
                return fixture.FakeResult([])
            create = re.fullmatch(rf"CREATE TABLE (\S+) USING DELTA AS SELECT {escaped} FROM (\S+)", sql)
            if not create:
                result = super().sql(sql)
                if sql.startswith("SELECT ") and "__staging_" in sql and self.on_staging_read:
                    self.on_staging_read()
                return result
            self.statements.append(sql)
            table, staging = create.groups()
            if self.before_create:
                self.before_create(table)
            if table in self.tables:
                raise RuntimeError("Target already exists")
            self.tables[table] = list(self.tables[staging])
            return fixture.FakeResult([])

    return Spark()


def test_databricks_first_load_uses_staging_and_rechecks_existing(reviewed_package, spark, rdfstore):
    table = "example_catalog.reference_store.rdf_quads"
    passed, report = load_databricks_first.load_first(spark, *reviewed_package, table)
    assert passed and report["published"] and report["action"] == "first-load"
    assert report["source_commit"] == "source-commit" and report["table"] == table
    assert report["staging"]["hashes_equal"] and report["hashes_equal"]
    assert set(spark.tables) == {table}
    assert spark.statements[0].startswith(f"CREATE TABLE {table}__staging_")
    columns = ", ".join(rdfstore.COLUMNS)
    assert any(statement.startswith(f"CREATE TABLE {table} USING DELTA AS SELECT {columns} FROM ")
               for statement in spark.statements)

    spark.statements.clear()
    passed, report = load_databricks_first.load_first(spark, *reviewed_package, table)
    assert passed and not report["published"] and report["action"] == "check-existing"
    assert len(spark.statements) == 2
    assert spark.statements[0] == f"DESCRIBE DETAIL {table}"
    assert spark.statements[1].startswith("SELECT ")

    spark.tables[table].pop()
    spark.statements.clear()
    passed, report = load_databricks_first.load_first(spark, *reviewed_package, table)
    assert not passed and not report["published"]
    assert len(spark.statements) == 2
    assert spark.statements[0] == f"DESCRIBE DETAIL {table}"
    assert spark.statements[1].startswith("SELECT ")



@pytest.mark.parametrize(("problem", "message"), [
    ("format", "unpartitioned Delta table"),
    ("partition", "unpartitioned Delta table"),
    ("extra_column", "exactly the seven RDF string columns"),
])
def test_databricks_first_load_refuses_existing_rows_in_an_incompatible_table(
    reviewed_package, spark, rdfstore, problem, message,
):
    table = "example_catalog.reference_store.rdf_quads"
    dataset, _, _ = loader.release_dataset(*reviewed_package)
    rows = rdfstore.to_rows(dataset)
    spark.tables[table] = rows
    if problem == "format":
        spark.detail = {"format": "parquet", "partitionColumns": []}
    elif problem == "partition":
        spark.detail = {"format": "delta", "partitionColumns": ["graph"]}
    else:
        spark.dtypes = [*spark.dtypes, ("extra", "string")]

    with pytest.raises(ValueError, match=message):
        load_databricks_first.load_first(spark, *reviewed_package, table)
    assert spark.tables == {table: rows}
    assert spark.statements == [f"DESCRIBE DETAIL {table}"]


def test_databricks_first_load_leaves_a_concurrently_created_target_alone(reviewed_package, spark):
    table = "example_catalog.reference_store.rdf_quads"
    spark.before_create = lambda name: spark.tables.setdefault(name, [("unrelated",)])
    with pytest.raises(RuntimeError, match="Target already exists"):
        load_databricks_first.load_first(spark, *reviewed_package, table)
    assert spark.tables == {table: [("unrelated",)]}
    assert spark.statements[-1].startswith(f"DROP TABLE IF EXISTS {table}__staging_")


def test_databricks_duplicate_rdf_rows_are_refused(reviewed_package, spark, rdfstore):
    table = "example_catalog.reference_store.rdf_quads"
    dataset, _, _ = loader.release_dataset(*reviewed_package)
    rows = rdfstore.to_rows(dataset)
    spark.tables[table] = [*rows, rows[0]]
    with pytest.raises(ValueError, match="more than one row for an RDF quad"):
        load_databricks_first.load_first(spark, *reviewed_package, table)
    assert spark.tables[table] == [*rows, rows[0]]


def test_databricks_first_load_refuses_preview_or_unqualified_target(package, spark):
    with pytest.raises(ValueError, match="fully qualified"):
        load_databricks_first.load_first(spark, *package, "rdf_quads")
    with pytest.raises(ValueError, match="marked preview index"):
        load_databricks_first.load_first(spark, *package, "example.reference.rdf_quads")
    assert not spark.statements


def test_databricks_first_load_refuses_to_promote_a_different_staging_dataset(reviewed_package, spark):
    table = "example_catalog.reference_store.rdf_quads"

    def lose_quad(dataset):
        dataset.discard(next(iter(dataset)))

    spark.fault = lose_quad
    passed, report = load_databricks_first.load_first(spark, *reviewed_package, table)
    assert not passed and not report["published"]
    assert not report["staging"]["hashes_equal"]
    assert not spark.tables
    assert not any(statement.startswith(f"CREATE TABLE {table} USING DELTA")
                   for statement in spark.statements)


@pytest.fixture
def previous_package(reviewed_package, rdfstore, monkeypatch):
    new, commit, _ = loader.release_dataset(*reviewed_package)
    previous = ox.Dataset(list(new)[:-1])
    previous_path = Path("previous-reviewed-index.json")

    def selection(bundle, index):
        if index == previous_path:
            return previous, "previous-commit", rdfstore
        assert (bundle, index) == reviewed_package
        return new, commit, rdfstore

    monkeypatch.setattr(load_databricks_first, "release_dataset", selection)
    return {"previous_bundle": Path("previous-bundle"), "previous_index": previous_path}, previous


def test_databricks_replace_verified_and_reset_round_trip(reviewed_package, previous_package, spark, rdfstore):
    table = "example_catalog.reference_store.rdf_quads"
    previous_args, previous = previous_package
    spark.tables[table] = rdfstore.to_rows(previous)

    passed, report = load_databricks_first.check_table(spark, *reviewed_package, table)
    assert not passed and report["present"] and not report["published"]

    passed, report = load_databricks_first.replace_verified(spark, *reviewed_package, table, **previous_args)
    assert passed and report["published"] and report["staging"]["hashes_equal"]
    assert report["previous_commit"] == "previous-commit"
    assert set(spark.tables) == {table}

    spark.statements.clear()
    passed, report = load_databricks_first.replace_verified(spark, *reviewed_package, table, **previous_args)
    assert passed and not report["published"]
    assert all(sql.startswith(("DESCRIBE DETAIL ", "SELECT ")) for sql in spark.statements)

    passed, report = load_databricks_first.reset_verified(spark, *reviewed_package, table)
    assert passed and report["published"] and report["actual_quads"] == 0
    assert spark.tables == {table: []}

    spark.statements.clear()
    passed, report = load_databricks_first.reset_verified(spark, *reviewed_package, table)
    assert passed and not report["published"]
    assert all(sql.startswith(("DESCRIBE DETAIL ", "SELECT ")) for sql in spark.statements)


def test_databricks_mutations_refuse_drift_without_touching_target(reviewed_package, previous_package, spark, rdfstore):
    table = "example_catalog.reference_store.rdf_quads"
    previous_args, previous = previous_package
    original = rdfstore.to_rows(previous)
    unrelated = original[:-1]
    spark.tables[table] = unrelated

    with pytest.raises(ValueError, match="verified previous package"):
        load_databricks_first.replace_verified(spark, *reviewed_package, table, **previous_args)
    with pytest.raises(ValueError, match="specified verified package"):
        load_databricks_first.reset_verified(spark, *reviewed_package, table)
    assert all(sql.startswith(("DESCRIBE DETAIL ", "SELECT ")) for sql in spark.statements)

    spark.tables[table] = original
    spark.on_staging_read = lambda: spark.tables.update({table: unrelated})
    with pytest.raises(ValueError, match="target changed during staging"):
        load_databricks_first.replace_verified(spark, *reviewed_package, table, **previous_args)
    assert not any(sql.startswith("INSERT OVERWRITE") for sql in spark.statements)
    assert spark.tables == {table: unrelated}



def test_databricks_replacement_refuses_a_schema_change_during_staging(
    reviewed_package, previous_package, spark, rdfstore,
):
    table = "example_catalog.reference_store.rdf_quads"
    previous_args, previous = previous_package
    original = rdfstore.to_rows(previous)
    spark.tables[table] = list(original)

    def add_column():
        spark.dtypes = [*spark.dtypes, ("unrelated_note", "string")]

    spark.on_staging_read = add_column
    with pytest.raises(ValueError, match="exactly the seven RDF string columns"):
        load_databricks_first.replace_verified(spark, *reviewed_package, table, **previous_args)
    assert not any(sql.startswith("INSERT OVERWRITE") for sql in spark.statements)
    assert spark.tables == {table: original}


def test_databricks_mutations_refuse_an_extra_column_or_partition(reviewed_package, previous_package, spark, rdfstore):
    table = "example_catalog.reference_store.rdf_quads"
    previous_args, previous = previous_package
    spark.tables[table] = rdfstore.to_rows(previous)
    spark.dtypes = [*spark.dtypes, ("private_note", "string")]
    with pytest.raises(ValueError, match="exactly the seven RDF string columns"):
        load_databricks_first.reset_verified(spark, *reviewed_package, table)
    spark.detail = {"format": "delta", "partitionColumns": ["graph"]}
    with pytest.raises(ValueError, match="unpartitioned Delta table"):
        load_databricks_first.replace_verified(spark, *reviewed_package, table, **previous_args)
    assert all(sql.startswith("DESCRIBE DETAIL ") for sql in spark.statements)


def test_documented_databricks_notebook_cells_run_in_sequence(reviewed_package, previous_package, spark):
    readme = loader.PROJECT / "projection/README.md"
    notebook = readme.read_text(encoding="utf-8").split("### First Databricks load", 1)[1]
    cells = re.findall(r"```python skip [^\n]+\n(.+?)\n```", notebook, re.S)
    assert len(cells) == 4

    previous, _ = previous_package
    bundle, index = reviewed_package
    table = "example_catalog.reference_store.rdf_quads"
    context = {"source_checkout": loader.PROJECT.parent, "spark": spark, "target_table": table,
               "bundle": previous["previous_bundle"], "index": previous["previous_index"], **previous}
    for number, cell in enumerate(cells):
        if number == 2:
            context.update(bundle=bundle, index=index)
        exec(compile(cell, str(readme), "exec"), context)
        assert context["passed"]
    assert spark.tables == {table: []}


def test_indexed_databricks_notebook_dispatches_one_action(reviewed_package, previous_package, spark, capsys, tmp_path, rdfstore):
    from types import SimpleNamespace

    notebook = loader.PROJECT / "projection/databricks-package-notebook.py"
    code = compile(notebook.read_text(encoding="utf-8"), str(notebook), "exec")

    class Widgets:
        def __init__(self, settings):
            self.settings = {name: str(value) for name, value in settings.items()}

        def text(self, name, default):
            self.settings.setdefault(name, default)

        def dropdown(self, name, default, choices):
            assert default == "check" and default in choices
            self.settings.setdefault(name, default)

        def get(self, name):
            return self.settings[name]

    previous, _ = previous_package
    bundle, index = reviewed_package
    table = "example_catalog.reference_store.rdf_quads"
    settings = {"source_checkout": loader.PROJECT.parent, "target_table": table,
                "bundle": previous["previous_bundle"], "index": previous["previous_index"], **previous}

    def run(**overrides):
        widgets = Widgets(settings | overrides)
        before = list(sys.path)
        try:
            exec(code, {"spark": spark, "dbutils": SimpleNamespace(widgets=widgets)})
        finally:
            assert sys.path == before
        return json.loads(capsys.readouterr().out)

    with pytest.raises(RuntimeError, match="did not verify"):
        run()
    assert spark.tables == {}
    capsys.readouterr()

    first = run(action="first-load")
    assert first["published"]
    before = list(spark.statements)
    assert run()["action"] == "check"
    queries = spark.statements[len(before):]
    assert queries and all(sql.startswith(("DESCRIBE DETAIL ", "SELECT ")) for sql in queries)

    before = list(spark.statements)
    with pytest.raises(ValueError, match="supported action"):
        run(action="everything")
    with pytest.raises(ValueError, match="previous_index"):
        run(action="replace", previous_index="")
    assert spark.statements == before

    new = {"bundle": bundle, "index": index}
    assert run(action="replace", **new)["published"]
    assert run(action="reset", **new)["published"]
    assert spark.tables == {table: []}

    spark.tables.clear()
    initial = write_model_selection(tmp_path / "notebook-initial.nq", "initial", rdfstore)
    changed = write_model_selection(tmp_path / "notebook-changed.nq", "changed", rdfstore)
    with pytest.raises(ValueError, match="Set both model_dataset and model_sha256"):
        run(action="first-load", **new, model_dataset=initial["model_dataset"])
    assert set(spark.tables) == set()
    assert run(action="first-load", **new, **initial)["published"]
    assert run(**new, **initial)["model_dataset_sha256"] == initial["model_sha256"]
    previous_models = {"previous_" + key: value for key, value in initial.items()}
    updated = run(action="replace", **new, **changed, **previous_models,
                  previous_bundle=bundle, previous_index=index)
    assert updated["published"] and updated["model_dataset_sha256"] == changed["model_sha256"]
    reset = run(action="reset", **new, **changed)
    assert reset["action"] == "reset-models" and reset["published"]
    assert run(**new)["hashes_equal"]


def model_dataset(value):
    return ox.Dataset(ox.parse(
        f'<urn:s> <urn:p> "source" <https://example.org/model/export> .\n'
        f'<urn:s> <urn:p> "{value}" <https://example.org/model/annotations> .',
        format=ox.RdfFormat.N_QUADS,
    ))


def test_model_graphs_load_replace_and_reset_without_rewriting_reference(rdfstore):
    reference = ox.Dataset(ox.parse('<urn:s> <urn:p> <urn:o> <urn:reference> .',
                                    format=ox.RdfFormat.N_QUADS))
    original, replacement = model_dataset("old"), model_dataset("new")

    class Store:
        update_url = "http://127.0.0.1:1234/test/update"

        def __init__(self):
            self.engine = ox.Store()
            self.engine.extend(reference)
            self.updates = []

        def export(self):
            return ox.Dataset(self.engine)

        def _request(self, url, method, content, headers):
            update = content.decode()
            assert "<urn:reference>" not in update
            self.updates.append(update)
            self.engine.update(update)

    store = Store()
    for action, model, previous, published in (
        ("load", original, None, True), ("load", original, None, False),
        ("check", original, None, False), ("replace", replacement, original, True),
        ("check", replacement, None, False), ("reset", replacement, None, True),
        ("reset", replacement, None, False),
    ):
        passed, report = loader.operate_model_graphs(store, reference, model, action, rdfstore, previous=previous)
        assert passed and report["published"] is published, (action, report["diff"] if not passed else report["published"])
    assert len(store.updates) == 3
    assert rdfstore.compare(reference, store.export())[0]


@pytest.mark.parametrize("action", ["load", "replace", "reset"])
@pytest.mark.parametrize("graph", [ox.DefaultGraph(), ox.NamedNode("urn:unrelated")])
def test_model_graph_mutation_refuses_an_unrelated_graph(action, graph, rdfstore):
    reference = ox.Dataset(ox.parse('<urn:s> <urn:p> <urn:o> <urn:reference> .',
                                    format=ox.RdfFormat.N_QUADS))
    original, replacement = model_dataset("old"), model_dataset("new")
    held = original if action == "replace" else replacement
    actual = ox.Dataset(reference) if action == "load" else loader.with_model_graphs(reference, held, rdfstore)
    actual.add(ox.Quad(ox.NamedNode("urn:s"), ox.NamedNode("urn:p"), ox.NamedNode("urn:o"), graph))

    class Store:
        def export(self):
            return actual

        def _request(self, *args):
            pytest.fail("An unrelated graph prevents a model update.")

    previous = original if action == "replace" else None
    with pytest.raises(ValueError, match="verified starting selection"):
        loader.operate_model_graphs(Store(), reference, replacement, action, rdfstore, previous=previous)


def test_reads_only_reviewed_canonical_model_graph_pairs(tmp_path, rdfstore):
    path = tmp_path / "models.nq"
    raw = "".join(rdfstore.canonical_lines(model_dataset("checked"))).encode()
    path.write_bytes(raw)
    digest = sha256(raw).hexdigest()
    assert len(loader.read_model_dataset(path, digest, rdfstore)) == 2
    with pytest.raises(ValueError, match="reviewed SHA-256"):
        loader.read_model_dataset(path, "0" * 64, rdfstore)

    for changed, reason in (
        (raw.splitlines(keepends=True)[0], "both named graphs"),
        (raw.replace(b"https://example.org/model/", b"https://w3id.org/ds-bp/ontology/model/"),
         "deployment model IRIs"),
        (raw.replace(b"https://example.org/model/", b"https:///"), "deployment model IRIs"),
        (bytes([10]) + raw, "canonical named-graph dataset"),
    ):
        path.write_bytes(changed)
        with pytest.raises(ValueError, match=reason):
            loader.read_model_dataset(path, sha256(changed).hexdigest(), rdfstore)


def write_model_selection(path, value, rdfstore):
    raw = "".join(rdfstore.canonical_lines(model_dataset(value))).encode()
    path.write_bytes(raw)
    return {"model_dataset": path, "model_sha256": sha256(raw).hexdigest()}


def test_rehearse_databricks_round_trips_deployment_models(package, rdfstore, tmp_path):
    models = write_model_selection(tmp_path / "models.nq", "example", rdfstore)
    passed, report = rehearse_databricks.rehearse(*package, preview=True, **models)
    assert passed and report["row_count"] == 11
    assert report["model_dataset_sha256"] == models["model_sha256"]
    counts = report["comparison"]["graph_counts"]
    assert counts["https://example.org/model/export"] == [1, 1]
    assert counts["https://example.org/model/annotations"] == [1, 1]


def test_databricks_model_replacement_and_model_reset_preserve_reference(
        reviewed_package, spark, rdfstore, tmp_path):
    table = "example_catalog.reference_store.rdf_quads"
    bundle, index = reviewed_package
    initial = write_model_selection(tmp_path / "initial.nq", "initial", rdfstore)
    changed = write_model_selection(tmp_path / "changed.nq", "changed", rdfstore)
    base, _, _ = loader.release_dataset(bundle, index)
    passed, report = load_databricks_first.load_first(spark, bundle, index, table, **initial)
    assert passed and report["published"] and report["actual_quads"] == len(base) + 2
    assert report["model_dataset_sha256"] == initial["model_sha256"]

    previous = {"previous_bundle": bundle, "previous_index": index,
                **{"previous_" + key: value for key, value in initial.items()}}
    passed, report = load_databricks_first.replace_verified(spark, bundle, index, table, **previous, **changed)
    assert passed and report["published"] and report["model_dataset_sha256"] == changed["model_sha256"]
    assert report["previous_model_dataset_sha256"] == initial["model_sha256"]
    assert load_databricks_first.check_table(spark, bundle, index, table, **changed)[0]
    assert not load_databricks_first.check_table(spark, bundle, index, table, **initial)[0]

    spark.statements.clear()
    with pytest.raises(ValueError, match="verified previous package"):
        load_databricks_first.reset_verified(spark, bundle, index, table, **initial)
    assert not any(statement.startswith(("INSERT ", "DELETE ", "CREATE ", "DROP ")) for statement in spark.statements)
    passed, report = load_databricks_first.reset_verified(spark, bundle, index, table, **changed)
    assert passed and report["published"] and report["action"] == "reset-models"
    assert report["actual_hash"] == rdfstore.dataset_hash(base)
    assert not any(statement.startswith("DELETE ") for statement in spark.statements)
    passed, report = load_databricks_first.reset_verified(spark, bundle, index, table, **changed)
    assert passed and not report["published"]
