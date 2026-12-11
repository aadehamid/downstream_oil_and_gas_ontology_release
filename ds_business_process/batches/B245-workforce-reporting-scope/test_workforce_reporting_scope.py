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
B245 = "362cfd6667abd06c7f172871a665ba4e020cb96f"
HISTORY = runpy.run_path(str(HERE.parent / "B233-enterprise-tax/test_enterprise_tax.py"))
B245_FILES = HISTORY["B233_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
WORKFORCE = BUILDER["WORKFORCE"]


def at_revision(revision, path):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{revision}:{path.relative_to(ROOT).as_posix()}"],
        cwd=ROOT,
    )


def test_scope_and_citations_are_the_only_graph_change():
    before = Graph().parse(data=at_revision(BASE, B245_FILES["--out"]), format="turtle")
    current = Graph().parse(data=at_revision(B245, B245_FILES["--out"]), format="turtle")
    rebuilt = Graph() + before
    approvals = BUILDER["apply_workforce_scope"](rebuilt)
    assert isomorphic(current, rebuilt)
    assert set(before - current) == {(WORKFORCE, SKOS.scopeNote, BUILDER["OLD_SCOPE"])}
    assert set(before.objects(WORKFORCE, DCTERMS.source)) < set(current.objects(WORKFORCE, DCTERMS.source))
    for citation in current.objects(WORKFORCE, DCTERMS.source):
        require_public_bibliography(current, citation)
    previous = set(at_revision(BASE, B245_FILES["--approved-out"]).decode().splitlines())
    assert set(at_revision(B245, B245_FILES["--approved-out"]).decode().splitlines()) == previous | approvals


def test_packaged_query_keeps_the_reporting_boundary():
    graph = HISTORY["PREPARE_CORE"](Graph().parse(data=at_revision(B245, B245_FILES["--out"]), format="turtle"))
    regression = HERE.parents[1] / "regression"
    name = "q96b-workforce-reporting-scope"
    query = (regression / "queries" / f"{name}.rq").read_text()
    fields, expected = read_answer(regression / "answers" / f"{name}.csv")
    actual_fields, actual = answer_rows(graph, query)
    assert fields == actual_fields and len(expected) == 1 and Counter(expected) == Counter(actual)

    graph.set((WORKFORCE, SKOS.scopeNote, Literal("Count every contractor as an employee.", lang="en")))
    _, wrong = answer_rows(graph, query)
    assert len(wrong) == 1 and Counter(wrong) != Counter(expected)


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B245_FILES.items()}
    args = [item for flag, path in outputs.items() for item in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for flag, output in outputs.items():
        assert output.read_bytes() == at_revision(B245, B245_FILES[flag]), output.name
