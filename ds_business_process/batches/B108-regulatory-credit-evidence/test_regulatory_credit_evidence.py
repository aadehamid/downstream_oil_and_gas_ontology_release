"""Check the distinction between compliance instruments and production tax credits."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = P["DSBP-P-000347"]
COMPLIANCE = P["DSBP-P-000348"]
TAX = P["DSBP-P-000349"]
FUEL_PATHWAYS = P["DSBP-P-000864"]
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_credit_programs_keep_their_distinct_lifecycles_and_process_placement():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert set(graph.subjects(SKOS.broader, PARENT)) == {COMPLIANCE, TAX}
    definition = str(graph.value(COMPLIANCE, SKOS.definition, any=False))
    assert "apply them according to the program" in definition
    compliance_scope = " ".join(map(str, graph.objects(COMPLIANCE, SKOS.scopeNote)))
    assert "retire RINs" in compliance_scope
    assert "LCFS credits against deficits" in compliance_scope
    tax_scope = " ".join(map(str, graph.objects(TAX, SKOS.scopeNote)))
    assert "Section 6418" in tax_scope
    assert "unrelated taxpayer" in tax_scope
    assert "pre-filing registration" in tax_scope
    assert "Certify Renewable Fuel Pathways and Carbon Intensity" in tax_scope
    assert "Certify Renewable Fuel Pathways and Carbon Intensity" in set(
        map(str, graph.objects(FUEL_PATHWAYS, SKOS.prefLabel))
    )
    assert any("i7218" in str(source) for source in graph.objects(TAX, DCTERMS.source))


def test_only_approved_program_and_evidence_statements_change():
    prior = HERE.parent / "B107-contractor-safety-boundaries/build_candidate.py"
    before, before_rows, approved, *_ = runpy.run_path(str(prior))["build"]()
    current = Graph().parse(RELEASE_FILES["--out"])
    added, removed = current - before, before - current
    assert set(added) == set(Graph().parse(HERE / "add.ttl"))
    assert set(removed) == set(Graph().parse(HERE / "remove.ttl"))
    assert set(removed.subjects()) == {COMPLIANCE}
    for subject in COMPLIANCE, TAX:
        assert set(current.objects(subject, SKOS.broader)) == {PARENT}
    source_iris = {str(source) for source in added.objects(TAX, DCTERMS.source)}
    assert len(source_iris) == 2
    assert set(RELEASE_FILES["--approved-out"].read_text().splitlines()) == approved | source_iris
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        current_rows = list(csv.DictReader(stream))
    expected = [row.copy() for row in before_rows]
    for row in expected:
        if row["new_iri"] in {str(COMPLIANCE), str(TAX)}:
            row["note"] += "; clarified the credit program lifecycle and evidence (DSBP-DEC-0232)"
    assert current_rows == expected


def test_conflicting_predecessor_statement_refuses_mutation():
    apply = runpy.run_path(str(HERE / "build_candidate.py"))["apply"]
    graph = Graph().parse(HERE / "remove.ttl")
    graph.add((COMPLIANCE, SKOS.scopeNote, Literal("Conflicting scope", lang="en")))
    before = set(graph)
    with pytest.raises(ValueError, match="Unexpected regulatory credit statement"):
        apply(graph)
    assert set(graph) == before


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
