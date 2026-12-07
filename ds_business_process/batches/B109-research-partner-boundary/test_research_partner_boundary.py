"""Check the exact external collaboration boundary and separate trace reasons."""

from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
P = Namespace(DS["process/"])
PARTNERS = P["DSBP-P-000520"]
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


def test_partner_note_distinguishes_counterparties_and_interfaces(snapshot):
    graph = snapshot[0]
    note = str(graph.value(PARTNERS, SKOS.note, any=False))
    assert "external counterparties" in note
    assert "Partnership facilitation" in note
    assert "legal, contractual and intellectual-asset management" in note
    for phrase in ("Research and Development coordinates", "procurement"):
        assert phrase not in note
    for property in (DS.businessDomain, DS.responsibleDomain):
        assert not list(graph.objects(PARTNERS, property))


def test_innovation_and_partner_traces_describe_their_own_edits(snapshot):
    rows = {row["new_iri"]: row["note"] for row in snapshot[1] if row["new_iri"]}
    for process in P["DSBP-P-000494"], P["DSBP-P-000496"]:
        assert "qualified innovation evidence (DSBP-DEC-0229)" in rows[str(process)]
    assert "left the internal domain open (DSBP-DEC-0229)" in rows[str(PARTNERS)]
    assert "clarified the external counterparty and steward boundary (DSBP-DEC-0233)" in rows[str(PARTNERS)]


def test_only_partner_note_and_three_trace_reasons_change(snapshot):
    prior = HERE.parent / "B108-regulatory-credit-evidence/build_candidate.py"
    before, before_rows, *_ = runpy.run_path(str(prior))["build"]()
    current = snapshot[0]
    for delta in (before - current, current - before):
        assert len(delta) == 1
        assert set(delta.subject_predicates()) == {(PARTNERS, SKOS.note)}
    rows = snapshot[1]
    assert len(rows) == len(before_rows)
    before_by_id = {row["baseline_iri"]: row for row in before_rows}
    changes = [row for row in rows if row != before_by_id[row["baseline_iri"]]]
    assert {row["new_iri"] for row in changes} == {str(P["DSBP-P-000494"]), str(P["DSBP-P-000496"]), str(PARTNERS)}
    for row in changes:
        assert {key for key, value in row.items() if value != before_by_id[row["baseline_iri"]][key]} == {"note"}


def test_core_and_migration_outputs_reproduce(tmp_path):
    paths = {flag: tmp_path / original.name for flag, original in SNAPSHOT_FILES.items()}
    args = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    # B109 outputs recorded at 0ee533d.
    expected = {
        "core.ttl": "39317da73edcaf71180343deccca12be48332bd3b49c6851076aaf5deafba4a5",
        "core-process-map.csv": "03d64741906fb4ff366a51af411748aadf41e03deda03131e12f771f05e24c5c",
        "core-approved.txt": "e044cdd1b1dd827e02d57d35897b92563856ea5e56c006578c2d6f7b94925939",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected
