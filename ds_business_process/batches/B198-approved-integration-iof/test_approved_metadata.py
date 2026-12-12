"""Exercise the approved ledgers against the source graphs and mutation controls."""

from collections import Counter
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF

PROJECT = Path(__file__).resolve().parents[2]


@pytest.fixture
def validation(monkeypatch):
    monkeypatch.syspath_prepend(str(PROJECT / "validation"))
    import core_iof
    import dsbp_checks
    return core_iof, dsbp_checks


def test_integration_ledger_checks_every_typed_predecessor_term(validation):
    _, checks = validation
    baseline = checks.load(checks.RELEASES / "integration/2.5.0/integration.ttl")
    integration = checks.load(PROJECT / "ontology/integration/integration.ttl")
    rows = checks.read_map(PROJECT / "migration/integration-term-dispositions.csv")
    assert Counter(row["status"] for row in rows) == {"modified": 9, "excluded": 24}
    assert not checks.integration_terms_moved(baseline, rows, integration)
    finding, = checks.integration_terms_moved(baseline, rows[1:], integration)
    assert "has 0 rows" in finding
    assert any("has 2 rows" in text for text in checks.integration_terms_moved(
        baseline, rows + rows[:1], integration))
    changed = next(row for row in rows if row["status"] == "modified")
    integration.remove((URIRef(changed["new_iri"]), RDF.type, None))
    integration.add((URIRef(changed["baseline_iri"]), RDF.type, OWL.Class))
    findings = checks.integration_terms_moved(baseline, rows, integration)
    assert any("does not preserve the types" in text for text in findings)
    assert any("remains in the candidate" in text for text in findings)


def test_core_iof_checks_approved_rows_and_typed_endpoints(validation, monkeypatch):
    iof, _ = validation
    core_dir = PROJECT / "ontology/core"
    core = Graph().parse(core_dir / "core.ttl")
    table = (core_dir / "mappings.sssom.tsv").read_bytes()
    assert not iof.verify(table, core)

    missing_row = b"".join(table.splitlines(keepends=True)[:-1])
    finding, = iof.verify(missing_row, core)
    assert "four approved pairs" in finding

    assert any("four approved pairs" in text for text in iof.verify(
        table.replace(b"iof:ReceivingProcess", b"iof:UnknownProcess"), core))
    assert any("four approved pairs" in text for text in iof.verify(
        table + table.splitlines(keepends=True)[-1], core))
    assert any("approved namespaces" in text for text in iof.verify(
        table.replace(b"/ontology/construct/", b"/ontology/unknown/"), core))
    assert any("must use skos:relatedMatch" in text for text in iof.verify(
        table.replace(b"skos:relatedMatch", b"skos:exactMatch", 1), core))

    core.add((URIRef(iof.CORE + "process/DSBP-P-000739"), OWL.deprecated, Literal(True)))
    assert any("current Core concept" in text for text in iof.verify(table, core))
    monkeypatch.setattr(iof, "publisher_graph", lambda module: Graph())
    assert sum("must resolve to a class" in text for text in iof.verify(table, core)) == 4
