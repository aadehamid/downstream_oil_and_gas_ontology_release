"""Verify the new process boundaries and the full Core build."""

from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
AREA = P["DSBP-P-000713"]
BASE = P["DSBP-P-000891"]
DERIVATIVES = P["DSBP-P-000892"]
QUESTION = "q86-petrochemical-production"
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def replay(graph):
    return competency_questions(graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [QUESTION])


def test_petrochemical_production_has_two_scoped_processes():
    graph = Graph().parse(RELEASE_FILES["--out"])
    assert set(graph.subjects(SKOS.broader, AREA)) == {BASE, DERIVATIVES}
    for process in (BASE, DERIVATIVES):
        assert set(graph.objects(process, SKOS.broader)) == {AREA}
        assert len(set(graph.objects(process, DCTERMS.source))) == 3
    note = graph.value(DERIVATIVES, SKOS.scopeNote, any=False)
    assert "purchased or internally supplied intermediates" in str(note)
    assert replay(graph) == []


def test_competency_query_rejects_putting_derivative_production_under_base_production():
    graph = Graph().parse(RELEASE_FILES["--out"])
    graph.set((DERIVATIVES, SKOS.broader, BASE))
    assert any("1 missing, 0 not expected" in problem for problem in replay(graph))


def test_used_process_identifier_is_refused_before_the_patch_changes_core():
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    graph = Graph()
    graph.add((AREA, SKOS.broader, BASE))
    prior = set(graph)
    with pytest.raises(ValueError, match="already in use"):
        builder["apply"](graph, set())
    assert set(graph) == prior


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
