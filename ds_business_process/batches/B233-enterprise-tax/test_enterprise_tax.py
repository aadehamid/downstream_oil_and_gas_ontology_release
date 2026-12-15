"""Check the tax scope, source reuse and packaged process boundaries."""

from collections import Counter
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography


HERE = Path(__file__).resolve().parent
BEFORE_B269 = "46e2996a228209f15a03e84a342641252ce7399d"
HISTORY = runpy.run_path(str(HERE.parent / "B230-enterprise-trading-risk/test_trading_risk_handoff.py"))
B233_OUTPUTS = HISTORY["B230_OUTPUTS"]
B233_COMMIT = "9bc4d83b366a205d8091eb385dfc3fd47c85bcf7"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
PREPARE_CORE = HISTORY["PREPARE_CORE"]


def b233_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B233_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_tax_updates_scope_without_moving_or_removing_processes():
    prior = Graph().parse(data=HISTORY["b230_output"](B233_OUTPUTS["--out"]), format="turtle")
    current = Graph().parse(data=b233_output(B233_OUTPUTS["--out"]), format="turtle")
    enterprise, payroll, excise = (BUILDER[key] for key in ("ENTERPRISE", "PAY", "EXCISE"))
    changed = {enterprise, payroll} | set(BUILDER["SUPPORT_SCOPES"])
    rebuilt = Graph() + prior
    approved = BUILDER["apply_tax_scope"](rebuilt)
    assert isomorphic(current, rebuilt)
    assert set(prior - current) == {
        (enterprise, SKOS.definition, prior.value(enterprise, SKOS.definition, any=False)),
        (enterprise, SKOS.scopeNote, prior.value(enterprise, SKOS.scopeNote, any=False)),
        (payroll, SKOS.scopeNote, prior.value(payroll, SKOS.scopeNote, any=False)),
    }
    assert current.value(enterprise, SKOS.broader, any=False) == BUILDER["PROCESS"]["DSBP-P-000679"]
    assert current.value(excise, SKOS.broader, any=False) == enterprise
    assert current.value(excise, SKOS.definition, any=False) == prior.value(excise, SKOS.definition, any=False)
    assert set(current.objects(enterprise, SKOS.scopeNote)) == {
        BUILDER["ENTERPRISE_SCOPE"],
        Literal(f"United States application. {prior.value(enterprise, SKOS.definition, any=False)}", lang="en"),
    }
    assert current.value(payroll, SKOS.scopeNote, any=False) == BUILDER["PAY_SCOPE"]
    defined_processes = set(prior.subjects(SKOS.definition))
    assert {term for term, _, _ in current - prior if term in defined_processes} == changed | {excise}

    records = BUILDER["SOURCE_TOOLS"]["READ_SOURCES"](HERE / "sources.csv")
    expected = {(term, DCTERMS.source, URIRef(records[key]["url"]))
                for term, keys in BUILDER["SOURCE_KEYS"].items() for key in keys}
    assert len(expected) == 9
    assert set((current - prior).triples((None, DCTERMS.source, None))) == expected
    for _, _, source in expected:
        require_public_bibliography(current, source)
        assert current.value(source, DCTERMS.title, any=False)
    prior_approvals = set(HISTORY["b230_output"](B233_OUTPUTS["--approved-out"]).decode().splitlines())
    assert set(b233_output(B233_OUTPUTS["--approved-out"]).decode().splitlines()) == prior_approvals | approved


def test_question_detects_misassigned_payroll_and_duplicate_payment_authority(tmp_path):
    regression = HERE.parents[1] / "regression"
    question = "q110-enterprise-tax-handoffs"
    query = (regression / "queries" / f"{question}.rq").read_text()
    # B269 rewrote a scope note this answer quotes (DSBP-DEC-0427), so the B233 build is checked against the answer
    # recorded before it.
    answer = tmp_path / f"{question}.csv"
    answer.write_bytes(subprocess.check_output(
        ["git", "show", f"{BEFORE_B269}:ds_business_process/regression/answers/{question}.csv"], cwd=HERE.parents[2]))
    columns, expected = read_answer(answer)
    graph = PREPARE_CORE(Graph().parse(data=b233_output(B233_OUTPUTS["--out"]), format="turtle"))
    actual_columns, actual = answer_rows(graph, query)
    assert columns == actual_columns and Counter(expected) == Counter(actual)
    assert len(expected) == 8

    for process_key, scope_key, bad_scope in (
        ("PAY", "PAY_SCOPE", "Enterprise Tax calculates wages and deducts payroll taxes."),
        ("ENTERPRISE", "ENTERPRISE_SCOPE", "Enterprise Tax and the payment channel each execute remittance."),
    ):
        wrong = Graph() + graph
        process = BUILDER[process_key]
        wrong.remove((process, SKOS.scopeNote, BUILDER[scope_key]))
        wrong.add((process, SKOS.scopeNote, Literal(bad_scope, lang="en")))
        _, bad_answer = answer_rows(wrong, query)
        assert len(bad_answer) == len(expected) and Counter(bad_answer) != Counter(expected)


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B233_OUTPUTS.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b233_output(B233_OUTPUTS[option]), output.name
