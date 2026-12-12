"""Prove the process-structure queries against positive and broken graphs."""

from pathlib import Path

from rdflib import Graph

REGRESSION = Path(__file__).resolve().parents[2] / "regression"
ROOT = "https://w3id.org/ds-bp/ontology/"
FIXTURE = """
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix mod: <https://w3id.org/ds-bp/ontology/modules/> .
@prefix proc: <https://w3id.org/ds-bp/ontology/process/> .
@prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
proc:DSBP-P-000676 skos:inScheme mod:core ;
    skos:notation "DSBP-P-000676" ; skos:topConceptOf mod:core .
proc:DSBP-P-000005 skos:inScheme mod:core ;
    skos:notation "DSBP-P-000005" ; skos:broader proc:plan ;
    dsbp:plannedChildNote "Record an input" .
proc:plan skos:inScheme mod:core ; skos:notation "PLAN" ;
    skos:broader proc:DSBP-P-000676 ; dsbp:plannedChildNote "Already detailed" .
proc:retired skos:inScheme mod:core ; skos:notation "RETIRED" ;
    skos:broader proc:DSBP-P-000005 ; owl:deprecated true .
"""


def query(name, more=""):
    graph = Graph().parse(data=FIXTURE + more, format="turtle")
    sparql = (REGRESSION / "queries" / f"{name}.rq").read_text(encoding="utf-8")
    return {tuple(str(term) if term is not None else "" for term in row) for row in graph.query(sparql)}


def test_children_and_complete_path_include_the_explicit_root():
    assert query("q01a-children") == {
        ("DSBP-P-000676", "PLAN"),
        ("PLAN", "DSBP-P-000005"),
    }
    assert query("q01b-path-to-root") == {
        ("DSBP-P-000005", "DSBP-P-000005", "PLAN"),
        ("DSBP-P-000005", "PLAN", "DSBP-P-000676"),
        ("DSBP-P-000005", "DSBP-P-000676", ""),
        ("DSBP-P-000676", "DSBP-P-000676", ""),
    }


def test_orphans_include_missing_parents_disconnected_cycles_and_foreign_edges():
    assert query("q02a-no-parent") == {("none",)}
    actual = query("q02a-no-parent", """
proc:orphan skos:inScheme mod:core .
proc:cycle-a skos:inScheme mod:core ; skos:broader proc:cycle-b .
proc:cycle-b skos:inScheme mod:core ; skos:broader proc:cycle-a .
proc:external skos:inScheme mod:other ; skos:broader proc:DSBP-P-000676 .
proc:DSBP-P-000005 skos:broader proc:external .
proc:depends-on-retired skos:inScheme mod:core ; skos:broader proc:retired .
""")
    assert actual == {
        (ROOT + "process/" + name,)
        for name in ("orphan", "cycle-a", "cycle-b", "DSBP-P-000005", "depends-on-retired")
    }


def test_only_an_active_child_within_core_satisfies_a_planned_child_note():
    assert query("q02b-children-expected") == {("DSBP-P-000005", "Record an input")}
    assert query("q02b-children-expected", """
proc:different-scheme skos:inScheme mod:other ; skos:broader proc:DSBP-P-000005 .
""") == {("DSBP-P-000005", "Record an input")}
    assert not query("q02b-children-expected", """
proc:new-child skos:inScheme mod:core ; skos:broader proc:DSBP-P-000005 .
""")
