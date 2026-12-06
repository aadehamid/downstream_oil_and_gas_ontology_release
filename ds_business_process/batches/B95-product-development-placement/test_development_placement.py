"""Check the exact Core movement, recorded provenance and refusal cases."""

from collections import Counter
import csv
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


def test_working_core_and_migration_reproduce(tmp_path):
    files = {
        "--out": CORE, "--map-out": MIGRATION / "core-process-map.csv",
        "--approved-out": MIGRATION / "core-approved.txt", "--term-map-out": MIGRATION / "core-term-map.csv",
        "--source-map-out": MIGRATION / "core-source-map.csv", "--fact-map-out": MIGRATION / "core-fact-map.csv",
        "--removals-out": MIGRATION / "core-removals.txt",
    }
    paths = {flag: tmp_path / file.name for flag, file in files.items()}
    args = [arg for flag, file in paths.items() for arg in (flag, str(file))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == files[flag].read_bytes(), path.name


def test_move_and_scope_are_the_only_graph_changes(predecessor):
    before = predecessor[0]
    after = Graph().parse(CORE)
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
