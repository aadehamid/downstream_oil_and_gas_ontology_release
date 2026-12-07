"""Regress the consolidated supplier and contractor safety scopes."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
SITE, CONTRACTOR, SUPPLIER = (P[f"DSBP-P-{number:06}"] for number in (396, 721, 823))


def test_site_scope_keeps_the_two_existing_boundaries():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    site = str(graph.value(SITE, SKOS.scopeNote, any=False))
    for phrase in ("material handling", "staff safety training", "induction", "incident response",
                   "DSBP-P-000678", "DSBP-P-000721", "occupational health and safety"):
        assert phrase in site
    supplier = str(graph.value(SUPPLIER, SKOS.scopeNote, any=False))
    for number in (396, 397, 678, 721):
        assert f"DSBP-P-{number:06}" in supplier
    assert "Use findings" not in supplier


def test_us_scope_names_the_precise_hazards_evaluation_and_log():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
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
