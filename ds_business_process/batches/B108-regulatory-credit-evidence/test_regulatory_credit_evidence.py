"""Check the distinction between compliance instruments and production tax credits."""

from hashlib import sha256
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
SNAPSHOT_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


@pytest.fixture(scope="module")
def snapshot():
    return runpy.run_path(str(HERE / "build_candidate.py"))["build"]()


def test_credit_programs_keep_their_distinct_lifecycles_and_process_placement(snapshot):
    graph = snapshot[0]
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


def test_only_approved_program_and_evidence_statements_change(snapshot):
    prior = HERE.parent / "B107-contractor-safety-boundaries/build_candidate.py"
    before, before_rows, approved, *_ = runpy.run_path(str(prior))["build"]()
    current = snapshot[0]
    added, removed = current - before, before - current
    assert set(added) == set(Graph().parse(HERE / "add.ttl"))
    assert set(removed) == set(Graph().parse(HERE / "remove.ttl"))
    assert set(removed.subjects()) == {COMPLIANCE}
    for subject in COMPLIANCE, TAX:
        assert set(current.objects(subject, SKOS.broader)) == {PARENT}
    source_iris = {str(source) for source in added.objects(TAX, DCTERMS.source)}
    assert len(source_iris) == 2
    assert snapshot[2] == approved | source_iris
    current_rows = snapshot[1]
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
    paths = {flag: tmp_path / original.name for flag, original in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B108 outputs recorded at 332b83a.
    expected = {
        "core.ttl": "22aaada0a62d961fb1a7b315d121f36480118cc2462254d7dd0f96bee61c1bb9",
        "core-process-map.csv": "3cd5eca53be54d2436868d04368c06b25cce748be57e13832b2f6e87f57bd758",
        "core-approved.txt": "e044cdd1b1dd827e02d57d35897b92563856ea5e56c006578c2d6f7b94925939",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
