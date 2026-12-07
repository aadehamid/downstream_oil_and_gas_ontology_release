"""Regress the consolidated supplier and contractor safety scopes."""

from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
SITE, CONTRACTOR, SUPPLIER = (P[f"DSBP-P-{number:06}"] for number in (396, 721, 823))
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_site_scope_keeps_the_two_existing_boundaries():
    graph = Graph().parse(RELEASE_FILES["--out"])
    site = str(graph.value(SITE, SKOS.scopeNote, any=False))
    for phrase in ("material handling", "staff safety training", "induction", "incident response",
                   "DSBP-P-000678", "DSBP-P-000721", "occupational health and safety"):
        assert phrase in site
    supplier = str(graph.value(SUPPLIER, SKOS.scopeNote, any=False))
    for number in (396, 397, 678, 721):
        assert f"DSBP-P-{number:06}" in supplier
    assert "Use findings" not in supplier


def test_us_scope_names_the_precise_hazards_evaluation_and_log():
    graph = Graph().parse(RELEASE_FILES["--out"])
    note = str(graph.value(CONTRACTOR, SKOS.scopeNote, any=False))
    assert "known potential fire, explosion, or toxic release hazards" in note
    assert "related to the contractor's work and the process" in note
    assert "periodically evaluate how contract employers fulfill their obligations under (h)(3)" in note
    assert "contract employee injury and illness log" in note
    assert "work in process areas" in note
    for process in SITE, CONTRACTOR, SUPPLIER:
        assert any("DSBP-DEC-0228" in value for value in graph.objects(process, SKOS.changeNote))


@pytest.mark.parametrize("extra", [False, True])
def test_wrong_predecessor_scope_fails_before_mutation(extra):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    graph = Graph().parse(HERE / "remove.ttl")
    if extra:
        graph.add((SITE, SKOS.scopeNote, Literal("Conflicting site scope", lang="en")))
    else:
        graph.remove(next(graph.triples((SITE, SKOS.scopeNote, None))))
    original = set(graph)
    with pytest.raises(ValueError, match="Unexpected preceding safety scopes"):
        builder["apply"](graph)
    assert set(graph) == original


def test_revision_preserves_other_graph_statements_and_sources():
    prior = HERE.parent / "B103-market-sensing-evidence/build_candidate.py"
    before = runpy.run_path(str(prior))["build"]()[0]
    current = Graph().parse(RELEASE_FILES["--out"])
    removed, added = before - current, current - before
    assert len(removed) == 4 and len(added) == 6
    assert set(removed.subjects()) == set(added.subjects()) == {SITE, CONTRACTOR, SUPPLIER}
    assert set(removed.predicates()) == {SKOS.scopeNote}
    assert set(added.predicates()) == {SKOS.scopeNote, SKOS.changeNote}


def test_current_core_and_migration_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
