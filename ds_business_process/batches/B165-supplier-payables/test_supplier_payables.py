"""Check supplier payables placement, source evidence and release reproduction."""

from pathlib import Path
import runpy

from rdflib import Graph
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
PAYABLES_OUTPUTS = HISTORY["CORE_OUTPUTS"]


def test_supplier_payables_preserves_procurement_and_trading_boundaries():
    previous, _, approved, *_ = BUILDER["PREVIOUS"]["build"]()
    graph = Graph() + previous
    BUILDER["apply"](graph, approved)
    finance = BUILDER["FINANCE"]
    payables = BUILDER["PAYABLES"]
    assert set(graph.subjects(SKOS.broader, finance)) == set(previous.subjects(SKOS.broader, finance)) | {payables}
    scope = str(graph.value(payables, SKOS.scopeNote, any=False))
    assert "where the applicable procedure calls for those records" in scope
    assert "Employee expense reimbursements remain outside this process." in scope
    assert "Trading payables remain within Manage AR/AP & Actuals" in scope
    assert "Bank execution and payment approval follow assigned authorities." in scope
    for notation, boundary in BUILDER["BOUNDARIES"].items():
        term = BUILDER["TERMS"][notation]
        assert set(map(str, graph.objects(term, SKOS.scopeNote))) - set(map(str, previous.objects(term, SKOS.scopeNote))) == {boundary}
    sources = set(graph.objects(payables, DCTERMS.source))
    assert len(sources) == 4
    for source in sources:
        require_public_bibliography(graph, source)


def test_chain_reproduces_the_payables_core_and_migration_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        PAYABLES_OUTPUTS,
        tmp_path,
        expected_commit="dc00573c06b5fcef8aab40bd4bd7dac04d986bdb",
    )
