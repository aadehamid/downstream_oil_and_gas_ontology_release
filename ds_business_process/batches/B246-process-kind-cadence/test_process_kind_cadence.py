"""Verify the approved classification and the three cadence cases."""

from collections import Counter
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B245-workforce-reporting-scope/test_workforce_reporting_scope.py"))
B246 = "5bebb797c839a234a9168d8095afabf685b236ee"
B246_FILES = HISTORY["B245_FILES"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
PROCESS = BUILDER["PROCESS"]


def test_only_the_approved_classification_and_evidence_change():
    prior_bytes = HISTORY["at_revision"](HISTORY["B245"], B246_FILES["--out"])
    before = Graph().parse(data=prior_bytes, format="turtle")
    current = Graph().parse(data=HISTORY["at_revision"](B246, B246_FILES["--out"]), format="turtle")
    rebuilt = Graph() + before
    approved = BUILDER["apply_concept_kind"](rebuilt)
    assert isomorphic(rebuilt, current)
    assert set(before - current) == {(PROCESS, SKOS.definition, BUILDER["OLD_DEFINITION"])}
    kind = BUILDER["KIND"]
    for code, predicate in ((PROCESS, DCTERMS.source), (PROCESS, DCTERMS.references),
                            (kind.capability, DCTERMS.references), (kind["structural-anchor"], DCTERMS.references)):
        citation = current.value(code, predicate, any=False)
        require_public_bibliography(current, citation)
    prior_approvals = HISTORY["at_revision"](HISTORY["B245"], B246_FILES["--approved-out"])
    assert set(HISTORY["at_revision"](B246, B246_FILES["--approved-out"]).decode().splitlines()) == set(
        prior_approvals.decode().splitlines()
    ) | approved


def test_cadence_query_rejects_the_two_wrong_interpretations():
    prepare_core = HISTORY["HISTORY"]["PREPARE_CORE"]
    data = HISTORY["at_revision"](B246, B246_FILES["--out"])
    graph = prepare_core(Graph().parse(data=data, format="turtle"))
    regression = HERE.parents[1] / "regression"
    name = "q115b-process-kind-cadence"
    query = (regression / "queries" / f"{name}.rq").read_text()
    fields, expected = read_answer(regression / "answers" / f"{name}.csv")
    actual_fields, actual = answer_rows(graph, query)
    assert fields == actual_fields and len(expected) == 3 and Counter(actual) == Counter(expected)

    graph.set((PROCESS, SKOS.definition, Literal(
        "Classification for a set of related activities that transform inputs into outputs.", lang="en",
    )))
    _, broad = answer_rows(graph, query)
    assert len(broad) == 3 and Counter(broad) != Counter(expected)

    graph.set((PROCESS, SKOS.definition, BUILDER["DEFINITION"]))
    graph.set((PROCESS, SKOS.scopeNote, Literal("Every process must have a cadence.", lang="en")))
    _, mandatory = answer_rows(graph, query)
    assert len(mandatory) == 3 and Counter(mandatory) != Counter(expected)


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B246_FILES.items()}
    args = [item for flag, path in outputs.items() for item in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, output in outputs.items():
        assert output.read_bytes() == HISTORY["at_revision"](B246, B246_FILES[flag]), output.name
