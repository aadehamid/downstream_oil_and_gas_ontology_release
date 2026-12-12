"""Verify Core placement, historical replay and the reviewed boundaries."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import evidence, require_public_bibliography

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
CORE_OUTPUTS = HISTORY["CORE_OUTPUTS"]
PROC = BUILDER["PROCESS"]
PARENT = BUILDER["PARENT"]
PROCESS = PROC[BUILDER["IDENTIFIER"]]
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
QUERY = PROJECT / "regression/queries/q108-renewable-fuel-transfer-process.rq"
ANSWER = PROJECT / "regression/answers/q108-renewable-fuel-transfer-process.csv"


def test_build_adds_one_child_with_public_authority():
    before, *_ = BUILDER["PREVIOUS"]["build"]()
    after, _, approved, *_ = BUILDER["build"]()
    assert str(PROCESS).rsplit("/", 1)[-1] in approved
    assert set(before - after) == {(PARENT, SKOS.scopeNote, before.value(PARENT, SKOS.scopeNote, any=False))}
    assert set(after.subjects(SKOS.broader, PARENT)) == set(before.subjects(SKOS.broader, PARENT)) | {PROCESS}
    assert set(after.objects(PROCESS, SKOS.broader)) == {PARENT}
    assert after.value(PROCESS, DSBP.taxonomyLevel, any=False) == Literal(3)
    assert after.value(PROCESS, SKOS.prefLabel, any=False) == Literal(
        "Record and Exchange Renewable Fuel Transfer Evidence", lang="en",
    )
    assert after.value(PROCESS, SKOS.definition, any=False) == Literal(
        "Prepare, exchange and record the evidence that the applicable program requires for a covered "
        "transfer of renewable fuel or renewable fuel intermediates.", lang="en",
    )
    parent_scope = str(before.value(PARENT, SKOS.scopeNote, any=False))
    assert after.value(PARENT, SKOS.scopeNote, any=False) == Literal(
        parent_scope.replace(BUILDER["OLD_ENUMERATION"], BUILDER["NEW_ENUMERATION"]), lang="en",
    )
    scope = str(after.value(PROCESS, SKOS.scopeNote, any=False))
    for boundary in (
        "covered transfers of ownership or custody",
        "The transfer of a separated credit on its own belongs to environmental credit management.",
        "The production branch supplies pathway and feedstock records.",
        "registry transaction recording in Perform RINs/REC Actualization (DSBP-P-000303)",
        "reporting coordination in Manage RINs Reporting (DSBP-P-000345)",
        "Periodic filings and attestations stay with Regulatory Reporting.",
        "Movement processes handle physical delivery of documents during loading.",
    ):
        assert boundary in scope
    sources = set(after.objects(PROCESS, DCTERMS.source))
    assert len(sources) == 3
    for source in sources:
        require_public_bibliography(after, source)
    assert not evidence(before, after, [])


def test_q108_detects_conflated_work_and_wrong_parent():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = QUERY.read_text(encoding="utf-8")
    with ANSWER.open(newline="", encoding="utf-8") as stream:
        expected = list(csv.DictReader(stream))
    assert {row["id"] for row in expected} == {
        "DSBP-P-000303", "DSBP-P-000345", "DSBP-P-000348", "DSBP-P-000365", "DSBP-P-000912",
    }

    def results(candidate):
        bindings = candidate.query(query)
        return [{str(name): str(value) for name, value in row.asdict().items()} for row in bindings]

    assert results(graph) == expected
    wrong_parent = Graph() + graph
    wrong_parent.set((PROCESS, SKOS.broader, PROC["DSBP-P-000860"]))
    assert results(wrong_parent) != expected
    missing_exchange = Graph() + graph
    missing_exchange.remove((PROCESS, None, None))
    assert results(missing_exchange) == [row for row in expected if row["id"] != "DSBP-P-000912"]


def test_core_outputs_reproduce_b196_history(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in CORE_OUTPUTS.items()}
    args = [part for option, path in outputs.items() for part in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, built in outputs.items():
        expected_path = CORE_OUTPUTS[option].relative_to(PROJECT.parent)
        expected = subprocess.check_output(["git", "--no-replace-objects", "show", f"4707cec42ebbd30ee46e585ed54b2eb6818a492a:{expected_path.as_posix()}"],
                                           cwd=PROJECT.parent)
        assert built.read_bytes() == expected, built.name
