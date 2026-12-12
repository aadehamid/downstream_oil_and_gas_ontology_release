"""Check the two distinct procurement activities and the working Core outputs."""

from pathlib import Path
import runpy

from rdflib import Graph
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import evidence, require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
PREVIOUS_TEST = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))


def test_procurement_additions_keep_order_maintenance_and_receipt_distinct():
    predecessor, _, approved, *_ = BUILDER["PREVIOUS"]["build"]()
    graph = Graph() + predecessor
    result = BUILDER["apply"](graph, approved)
    terms = BUILDER["TERMS"]
    purchase_orders = terms["DSBP-P-000903"]
    receipts = terms["DSBP-P-000904"]
    parent = BUILDER["PARENT"]
    assert not set(predecessor - graph)
    assert set(graph.subjects(SKOS.broader, parent)) == {
        terms["DSBP-P-000822"], terms["DSBP-P-000823"], purchase_orders, receipts,
    }
    assert str(graph.value(purchase_orders, SKOS.prefLabel)) == "Issue and Maintain Purchase Orders"
    assert str(graph.value(receipts, SKOS.prefLabel)) == "Receive Goods and Confirm Services"
    assert "Invoice matching and payment are outside" in str(graph.value(purchase_orders, SKOS.scopeNote))
    assert "acceptance rules of the relevant order or contract" in str(graph.value(receipts, SKOS.scopeNote))
    for term, count in ((purchase_orders, 3), (receipts, 4)):
        sources = set(graph.objects(term, DCTERMS.source))
        assert len(sources) == count
        assert set(map(str, sources)) <= result
        for source in sources:
            require_public_bibliography(graph, source)
    assert not evidence(predecessor, graph, [])


def test_chain_reproduces_reviewed_procurement_outputs(tmp_path):
    PREVIOUS_TEST["check_core_outputs"](
        HERE / "build_candidate.py", PREVIOUS_TEST["CORE_OUTPUTS"], tmp_path,
        expected_commit="bd382ebabb232a32cc0e153978c5d61c2b543dd6",
    )
