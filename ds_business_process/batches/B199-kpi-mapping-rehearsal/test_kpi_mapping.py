"""Verify the package-side KPIOnto guard with local graphs and mutation controls."""

from hashlib import sha256
from pathlib import Path

from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, SKOS

from ds_business_process.validation import kpi_kpionto as check

PROJECT = Path(__file__).resolve().parents[2]


def source_bytes(monkeypatch, turtle):
    payload = turtle.encode()
    monkeypatch.setattr(check, "SOURCE_SHA256", sha256(payload).hexdigest())
    return payload


def test_kpionto_table_requires_exact_pairs_and_current_publisher_types(monkeypatch):
    kpi_dir = PROJECT / "ontology/kpi"
    graph = Graph().parse(kpi_dir / "kpi.ttl")
    table = (kpi_dir / "mappings.sssom.tsv").read_bytes()
    source = """@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ref: <http://w3id.org/kpionto/> .
ref: owl:versionInfo "Revision: 2.0.0" .
ref:Indicator a owl:Class .
ref:FormulaArgument a owl:Class .
"""
    publisher = source_bytes(monkeypatch, source)
    assert check.verify(table, graph, publisher) == []

    assert "SHA-256" in check.verify(table, graph, publisher + b"# changed publisher")[0]
    assert "once" in check.verify(b"".join(table.splitlines(keepends=True)[:-1]), graph, publisher)[0]
    assert "once" in check.verify(table.replace(b"skos:relatedMatch", b"skos:exactMatch", 1), graph, publisher)[0]
    assert "pinned KPIOnto commit" in check.verify(
        table.replace(check.COMMIT.encode(), b"other"), graph, publisher)[0]
    assert "approved namespaces" in check.verify(
        table.replace(b"http://w3id.org/kpionto/", b"http://example.org/"), graph, publisher)[0]
    graph.remove((check.KPI.MeasureComponent, RDF.type, OWL.Class))
    assert "MeasureComponent" in check.verify(table, graph, publisher)[0]
    graph.add((check.KPI.MeasureComponent, RDF.type, OWL.Class))
    inactive = (check.KPI.MeasureComponent, OWL.deprecated, Literal(True))
    graph.add(inactive)
    assert "must be active" in check.verify(table, graph, publisher)[0]
    graph.remove(inactive)
    graph.add((check.KPIONTO.Indicator, SKOS.relatedMatch, check.KPI.MeasureDefinition))
    assert "metadata" in check.verify(table, graph, publisher)[0]
    graph.remove((check.KPIONTO.Indicator, None, None))

    wrong_type = source_bytes(monkeypatch, source.replace("ref:FormulaArgument a owl:Class .", ""))
    assert "FormulaArgument" in check.verify(table, graph, wrong_type)[0]
