"""Exercise the owner notebook against an isolated Spark fixture."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pyoxigraph as ox
import pytest

import load_databricks_first as delta
from export_technical_discovery import DS, export
from load_fuseki import append_model_dataset
from technical_deployment_mapping import Reference
from test_export_technical_discovery import DEPLOY
from test_load_fuseki import rdfstore, spark, write_model_selection
from test_technical_execution_evidence import recorded
from test_technical_deployment_mapping import approved
from test_technical_rdf_stores import selection


def test_notebook_replaces_and_resets_technical_overlay_without_altering_base(
    selection, recorded, spark, monkeypatch, capsys, tmp_path,
):
    first, digest, reference, commit, library = selection
    raw, reviewed, _ = recorded
    reviewed["reference_sha256"] = digest
    reviewed["runtime"]["observations"][0]["result"] = str(DS["check-result/fail"])
    changed = tmp_path / "revised-technical.nq"
    chosen_reference = Reference(commit, digest, recorded[2].graph, recorded[2].design_digest)
    changed.write_bytes(export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(),
                               reference=chosen_reference))
    monkeypatch.setattr(delta, "release_dataset", lambda *args: (reference, commit, library))

    worktree = Path(__file__).resolve().parents[3]
    notebook = worktree / "ds_business_process/projection/databricks-package-notebook.py"
    code = compile(notebook.read_text(), str(notebook), "exec")
    table = "example_catalog.reference_store.rdf_quads"
    bundle, index = tmp_path / "bundle", tmp_path / "index.json"
    logical = write_model_selection(tmp_path / "logical.nq", "fixed-model", library)
    expected_base = append_model_dataset(reference, library, **logical)
    settings = dict(source_checkout=worktree, bundle=bundle, index=index, target_table=table, **logical)

    def run(**overrides):
        values = {key: str(value) for key, value in (settings | overrides).items()}
        widgets = SimpleNamespace(text=values.setdefault, dropdown=lambda key, default, choices: values.setdefault(
            key, default,
        ), get=values.__getitem__)
        exec(code, {"spark": spark, "dbutils": SimpleNamespace(widgets=widgets)})
        return json.loads(capsys.readouterr().out)

    initial = {"technical_dataset": first, "technical_sha256": sha256(first.read_bytes()).hexdigest()}
    replacement = {"technical_dataset": changed, "technical_sha256": sha256(changed.read_bytes()).hexdigest()}
    with pytest.raises(ValueError, match="Set both technical_dataset and technical_sha256"):
        run(action="first-load", technical_dataset=first)
    assert not spark.statements
    first_load = run(action="first-load", **initial)
    technical_count = len(ox.Dataset(ox.parse(first.read_bytes(), format=ox.RdfFormat.N_QUADS)))
    assert first_load["published"] and first_load["actual_quads"] == len(expected_base) + technical_count
    assert run(**initial)["technical_dataset_sha256"] == initial["technical_sha256"]

    previous = {f"previous_{key}": value for key, value in (initial | logical).items()}
    updated = run(action="replace", previous_bundle=bundle, previous_index=index, **previous, **replacement)
    assert updated["published"] and updated["actual_hash"] != first_load["actual_hash"]
    assert updated["previous_technical_dataset_sha256"] == initial["technical_sha256"]

    spark.statements.clear()
    with pytest.raises(ValueError, match="verified previous package"):
        run(action="reset", **initial)
    assert spark.statements
    assert all(sql.startswith(("DESCRIBE DETAIL ", "SELECT ")) for sql in spark.statements)

    reset = run(action="reset", **replacement)
    assert reset["action"] == "reset-technical" and reset["published"]
    assert reset["previous_technical_dataset_sha256"] == replacement["technical_sha256"]
    assert reset["actual_hash"] == library.dataset_hash(expected_base)
    assert set(spark.tables) == {table}
    assert run()["actual_hash"] == reset["actual_hash"]
    assert run(action="reset", **replacement)["published"] is False


def test_notebook_binds_the_technical_verifier_in_a_fresh_interpreter(selection, tmp_path):
    dataset, _, reference, commit, library = selection
    reference_path = tmp_path / "reference.nq"
    reference_path.write_bytes(ox.serialize(reference, format=ox.RdfFormat.N_QUADS))
    worktree = Path(__file__).resolve().parents[3]
    code = """
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import pyoxigraph as ox

repo, reference_file, dataset, library_file = map(Path, sys.argv[1:5])
commit, digest, mode = sys.argv[5:]
batch = repo / "ds_business_process/batches/B72-release-package-inputs"
initial_path = list(sys.path)
sys.path.insert(0, str(batch))
import load_databricks_first
sys.path[:] = initial_path
assert "technical_rdf_stores" not in sys.modules

spec = importlib.util.spec_from_file_location("fixture_store", library_file)
library = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library)
reference = ox.Dataset(ox.parse(path=reference_file, format=ox.RdfFormat.N_QUADS))
load_databricks_first.release_dataset = lambda *args: (reference, commit, library)

settings = dict(source_checkout=str(repo), bundle="fixture-bundle", index="fixture-index",
                target_table="example_catalog.reference_store.rdf_quads",
                technical_dataset=str(dataset), technical_sha256=digest)
widgets = SimpleNamespace(text=settings.setdefault, dropdown=lambda key, default, choices:
                          settings.setdefault(key, default), get=settings.__getitem__)
calls = []
spark = SimpleNamespace(catalog=SimpleNamespace(tableExists=lambda table: calls.append(table) or False))
notebook = repo / "ds_business_process/projection/databricks-package-notebook.py"
if mode == "foreign":
    substitute = ModuleType("technical_rdf_stores")
    substitute.__file__ = "/foreign/technical_rdf_stores.py"
    sys.modules["technical_rdf_stores"] = substitute
try:
    exec(compile(notebook.read_bytes(), str(notebook), "exec"),
         {"spark": spark, "dbutils": SimpleNamespace(widgets=widgets)})
except RuntimeError as error:
    if mode == "foreign":
        assert "Technical Graph verifier from this source checkout" in str(error)
        assert not calls
    else:
        assert str(error) == "The Databricks operation did not verify."
        assert calls == [settings["target_table"]]
        verifier = sys.modules["technical_rdf_stores"]
        assert Path(verifier.__file__).resolve() == batch / "technical_rdf_stores.py"
else:
    raise AssertionError("Expected the missing-table or wrong-checkout result.")
assert sys.path == initial_path
"""
    for mode in ("clean", "foreign"):
        report = subprocess.run(
            [sys.executable, "-I", "-B", "-c", code, str(worktree), str(reference_path), str(dataset),
             library.__file__, commit, sha256(dataset.read_bytes()).hexdigest(), mode],
            capture_output=True, text=True, check=True,
        )
        if mode == "clean":
            assert json.loads(report.stdout)["technical_dataset_sha256"] == sha256(dataset.read_bytes()).hexdigest()
