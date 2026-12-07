"""Check the exact external collaboration boundary and separate trace reasons."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
P = Namespace(DS["process/"])
PARTNERS = P["DSBP-P-000520"]
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_partner_note_distinguishes_counterparties_and_interfaces():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    note = str(graph.value(PARTNERS, SKOS.note, any=False))
    assert "external counterparties" in note
    assert "Partnership facilitation" in note
    assert "legal, contractual and intellectual-asset management" in note
    for phrase in ("Research and Development coordinates", "procurement"):
        assert phrase not in note
    for property in (DS.businessDomain, DS.responsibleDomain):
        assert not list(graph.objects(PARTNERS, property))


def test_innovation_and_partner_traces_describe_their_own_edits():
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = {row["new_iri"]: row["note"] for row in csv.DictReader(stream) if row["new_iri"]}
    for process in P["DSBP-P-000494"], P["DSBP-P-000496"]:
        assert "qualified innovation evidence (DSBP-DEC-0229)" in rows[str(process)]
    assert "left the internal domain open (DSBP-DEC-0229)" in rows[str(PARTNERS)]
    assert "clarified the external counterparty and steward boundary (DSBP-DEC-0233)" in rows[str(PARTNERS)]


def test_only_partner_note_and_three_trace_reasons_change():
    prior = HERE.parent / "B108-regulatory-credit-evidence/build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(prior))["build"]()
    current = Graph().parse(RELEASE_FILES["--out"])
    for delta in (before - current, current - before):
        assert len(delta) == 1
        assert set(delta.subject_predicates()) == {(PARTNERS, SKOS.note)}
    with RELEASE_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(before_rows)
    before_by_id = {row["baseline_iri"]: row for row in before_rows}
    changes = [row for row in rows if row != before_by_id[row["baseline_iri"]]]
    assert {row["new_iri"] for row in changes} == {str(P["DSBP-P-000494"]), str(P["DSBP-P-000496"]), str(PARTNERS)}
    for row in changes:
        assert {key for key, value in row.items() if value != before_by_id[row["baseline_iri"]][key]} == {"note"}


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in RELEASE_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
