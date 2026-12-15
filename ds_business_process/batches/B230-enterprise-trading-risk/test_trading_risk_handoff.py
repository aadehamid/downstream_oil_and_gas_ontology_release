"""Check that the package preserves the enterprise risk, trading and assurance handoff."""

from collections import Counter
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B229-financial-reporting-scope/test_financial_reporting_scope.py"))
B230_OUTPUTS = HISTORY["B229_OUTPUTS"]
B230_COMMIT = "c7ab3deac7506e2f11d1b9eba41a01287f782d15"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
PREPARE_CORE = runpy.run_path(str(HERE.parent / "B268-core-source-identity/release_identity.py"))["stage_history"]


def b230_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B230_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_scopes_preserve_hierarchy_and_existing_market_controls():
    prior = Graph().parse(data=HISTORY["b229_output"](B230_OUTPUTS["--out"]), format="turtle")
    current = Graph().parse(data=b230_output(B230_OUTPUTS["--out"]), format="turtle")
    rebuilt = Graph() + prior
    BUILDER["apply_scopes"](rebuilt)
    assert isomorphic(rebuilt, current)
    assert set(prior) <= set(current)
    assert len(current) == len(prior) + 12
    for term, scope in BUILDER["SCOPES"].items():
        assert set(current.objects(term, SKOS.scopeNote)) - set(prior.objects(term, SKOS.scopeNote)) == {scope}
    iia = BUILDER["AUDIT_SOURCE"]
    assert set(current.subjects(DCTERMS.source, iia)) - set(prior.subjects(DCTERMS.source, iia)) == {BUILDER["ENTERPRISE"]}


def test_competency_query_catches_collapsed_responsibilities():
    regression = HERE.parents[1] / "regression"
    name = "q89c-trading-risk-assurance"
    query = (regression / "queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(regression / "answers" / f"{name}.csv")
    graph = PREPARE_CORE(Graph().parse(data=b230_output(B230_OUTPUTS["--out"]), format="turtle"))
    observed_columns, observed = answer_rows(graph, query)
    assert columns == observed_columns and Counter(expected) == Counter(observed)
    assert len(expected) == 5

    for term, changed_text in (
        (BUILDER["ENTERPRISE"], "Enterprise assessment owns trading limits and independently audits its own controls."),
        (BUILDER["MARKET"], "Market Risk Management reports all positions directly to the Board."),
    ):
        changed = Graph() + graph
        changed.remove((term, SKOS.scopeNote, BUILDER["SCOPES"][term]))
        changed.add((term, SKOS.scopeNote, Literal(changed_text, lang="en")))
        _, changed_rows = answer_rows(changed, query)
        assert len(changed_rows) == len(expected)
        assert Counter(changed_rows) != Counter(expected)


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B230_OUTPUTS.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b230_output(B230_OUTPUTS[option]), output.name
