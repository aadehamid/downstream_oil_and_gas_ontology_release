"""Check the exact Core movement, recorded provenance and refusal cases."""

from collections import Counter
import csv
import hashlib
import importlib.util
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(DS["process/"])
MARKETING = PROCESS["DSBP-P-000399"]
DEVELOPMENT = PROCESS["DSBP-P-000492"]
OPERATIONS = PROCESS["DSBP-P-000676"]
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"


@pytest.fixture(scope="module")
def builder():
    spec = importlib.util.spec_from_file_location("product_development_builder", HERE / "build_candidate.py")
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


@pytest.fixture(scope="module")
def predecessor(builder):
    return builder.previous_batch().build()


@pytest.fixture(scope="module")
def b95_snapshot(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("b95")
    files = {
        "--out": CORE, "--map-out": MIGRATION / "core-process-map.csv",
        "--approved-out": MIGRATION / "core-approved.txt", "--term-map-out": MIGRATION / "core-term-map.csv",
        "--source-map-out": MIGRATION / "core-source-map.csv", "--fact-map-out": MIGRATION / "core-fact-map.csv",
        "--removals-out": MIGRATION / "core-removals.txt",
    }
    paths = {flag: tmp_path / file.name for flag, file in files.items()}
    args = [arg for flag, file in paths.items() for arg in (flag, str(file))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    return paths


def test_b95_core_and_migration_reproduce_the_recorded_snapshot(b95_snapshot):
    # B95 outputs recorded at 8851314, before the supplier scope correction.
    expected = {
        "core.ttl": "96f176dfbc5113aef9c313da508d18a0163b6ab9990e7e6f171b422f7811166d",
        "core-process-map.csv": "da025cbc6b749e90234fc5cb6a6336e21b85810eaa264feb8058244bcb4f9e07",
        "core-approved.txt": "ceb0c5606fb1041849c9fc3945e67bb9d7a7ea1fc4ab6e896e928fc3ca8522b2",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in b95_snapshot.values()} == expected


def test_move_and_scope_are_the_only_graph_changes(predecessor, b95_snapshot):
    before = predecessor[0]
    after = Graph().parse(b95_snapshot["--out"])
    assert set(after - before) == set(Graph().parse(HERE / "add.ttl"))
    assert set(before - after) == set(Graph().parse(HERE / "remove.ttl"))
    moved = {PROCESS[f"DSBP-P-{number:06}"] for number in range(492, 522)}
    assert set(after.transitive_subjects(SKOS.broader, DEVELOPMENT)) == moved
    assert set(after.objects(DEVELOPMENT, SKOS.broader)) == {OPERATIONS}
    assert set(after.subjects(SKOS.broader, MARKETING)) == set(before.subjects(SKOS.broader, MARKETING)) - {DEVELOPMENT}
    assert list(after.objects(PROCESS["DSBP-P-000455"], SKOS.broader)) == [MARKETING]
    assert Counter(int(after.value(process, DS.taxonomyLevel, any=False)) for process in moved) == {1: 1, 2: 6, 3: 23}
    assert len(set(after.subjects(DS.taxonomyLevel, Literal(1)))) == 16
    for process in moved - {DEVELOPMENT}:
        assert set(after.objects(process, SKOS.broader)) == set(before.objects(process, SKOS.broader))
        assert set(after.objects(process, DS.businessDomain)) == {DS["business-domain/cross-functional"]}
        assert set(after.objects(process, DS.responsibleDomain)) == {Literal("Cross-functional", lang="en")}
    for predicate in (SKOS.prefLabel, SKOS.definition, SKOS.notation):
        assert all(set(before.objects(process, predicate)) == set(after.objects(process, predicate)) for process in moved)


def test_competency_answer_includes_the_new_parent():
    regression = PROJECT / "regression"
    query = (regression / "queries/q01a-children.rq").read_text(encoding="utf-8")
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    release = prepare(Graph().parse(CORE))
    rows = sorted(tuple(map(str, row)) for row in release.query(query))
    with (regression / "answers/q01a-children.csv").open(newline="", encoding="utf-8") as stream:
        _, *expected = csv.reader(stream)
    assert rows == list(map(tuple, expected))
    assert ("DSBP-P-000676", "DSBP-P-000492") in rows
    assert ("DSBP-P-000399", "DSBP-P-000492") not in rows


@pytest.mark.parametrize("predicate, corrupt", [
    (SKOS.broader, OPERATIONS), (DS.taxonomyLevel, Literal(4)),
])
def test_builder_refuses_an_unexpected_predecessor_statement(builder, predecessor, predicate, corrupt):
    graph = predecessor[0] + Graph()
    graph.add((DEVELOPMENT, predicate, corrupt))
    with pytest.raises(ValueError, match="Unexpected preceding Core statement"):
        builder.verify_predecessor(graph, predecessor[1])


def test_builder_refuses_missing_predecessor_trace(builder, predecessor):
    rows = [row for row in predecessor[1] if row["new_iri"] != str(DEVELOPMENT)]
    with pytest.raises(ValueError, match="Expected one preceding migration trace for DSBP-P-000492"):
        builder.verify_predecessor(predecessor[0], rows)
