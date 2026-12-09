"""Verify the approved scope, source trace and packaged regression."""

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
ROOT = HERE.parents[2]
BASE = "7708bc66908764ad1e5eafbc90b487e499d72767"
HISTORY = runpy.run_path(str(HERE.parent / "B233-enterprise-tax/test_enterprise_tax.py"))
RELEASE_FILES = HISTORY["B233_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
WORKFORCE = BUILDER["WORKFORCE"]


def prior(path):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{BASE}:{path.relative_to(ROOT)}"],
        cwd=ROOT,
    )


def test_scope_and_citations_are_the_only_graph_change():
    before = Graph().parse(data=prior(RELEASE_FILES["--out"]), format="turtle")
    current = Graph().parse(RELEASE_FILES["--out"])
    rebuilt = Graph() + before
    approvals = BUILDER["apply_workforce_scope"](rebuilt)
    assert isomorphic(current, rebuilt)
    assert set(before - current) == {(WORKFORCE, SKOS.scopeNote, BUILDER["OLD_SCOPE"])}
    assert set(before.objects(WORKFORCE, DCTERMS.source)) < set(current.objects(WORKFORCE, DCTERMS.source))
    for citation in current.objects(WORKFORCE, DCTERMS.source):
        require_public_bibliography(current, citation)
    previous = set(prior(RELEASE_FILES["--approved-out"]).decode().splitlines())
    assert set(RELEASE_FILES["--approved-out"].read_text().splitlines()) == previous | approvals


def test_packaged_query_keeps_the_reporting_boundary():
    graph = HISTORY["PREPARE_CORE"](Graph().parse(RELEASE_FILES["--out"]))
    regression = HERE.parents[1] / "regression"
    name = "q96b-workforce-reporting-scope"
    query = (regression / "queries" / f"{name}.rq").read_text()
    fields, expected = read_answer(regression / "answers" / f"{name}.csv")
    actual_fields, actual = answer_rows(graph, query)
    assert fields == actual_fields and len(expected) == 1 and Counter(expected) == Counter(actual)

    graph.set((WORKFORCE, SKOS.scopeNote, Literal("Count every contractor as an employee.", lang="en")))
    _, wrong = answer_rows(graph, query)
    assert len(wrong) == 1 and Counter(wrong) != Counter(expected)


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in RELEASE_FILES.items()}
    args = [item for flag, path in outputs.items() for item in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[flag].read_bytes(), output.name
