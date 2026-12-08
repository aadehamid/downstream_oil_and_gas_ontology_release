"""Check the approved measure unit overlay against publisher-style fixtures."""

from hashlib import sha256
from pathlib import Path

from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, RDFS

from ds_business_process.validation import kpi_qudt as check

PROJECT = Path(__file__).resolve().parents[2]


def test_approved_unit_overlay_preserves_reporting_units_and_fails_on_wrong_mappings(monkeypatch):
    graph = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    units = Graph()
    schema = Graph()
    for measure, (unit, _) in check.APPROVED.items():
        graph.add((measure, check.QUDT.hasUnit, unit))
        units.add((unit, RDF.type, check.QUDT.Unit))
    schema.add((check.QUDT.hasUnit, RDF.type, OWL.ObjectProperty))
    schema.add((check.QUDT.hasUnit, RDFS.range, check.QUDT.Unit))
    units_bytes = units.serialize(format="turtle").encode()
    schema_bytes = schema.serialize(format="turtle").encode()
    monkeypatch.setattr(check, "UNITS_SHA256", sha256(units_bytes).hexdigest())
    monkeypatch.setattr(check, "SCHEMA_SHA256", sha256(schema_bytes).hexdigest())
    assert check.verify(graph, units_bytes, schema_bytes) == []
    assert "SHA-256" in check.verify(graph, units_bytes + b" ", schema_bytes)[0]

    measure = check.MEASURE["DSBP-M-000002"]
    approved = check.APPROVED[measure][0]
    graph.remove((measure, check.QUDT.hasUnit, approved))
    assert "must carry exactly" in check.verify(graph, units_bytes, schema_bytes)[0]
    graph.add((measure, check.QUDT.hasUnit, check.UNIT.PERCENT))
    assert "must carry exactly" in check.verify(graph, units_bytes, schema_bytes)[0]
    graph.set((measure, check.QUDT.hasUnit, approved))
    graph.set((measure, check.DSBP.unitOfMeasure, Literal("barrels per stream day")))
    assert "must retain" in check.verify(graph, units_bytes, schema_bytes)[0]
