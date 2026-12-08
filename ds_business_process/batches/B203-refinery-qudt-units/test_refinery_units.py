"""Check the approved measure unit overlay against publisher-style fixtures."""

from hashlib import sha256
from pathlib import Path
import json
import runpy

from rdflib import Graph, Literal
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import OWL, RDF, RDFS

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

from ds_business_process.validation import kpi_qudt as check

PROJECT = Path(__file__).resolve().parents[2]


def test_approved_unit_overlay_preserves_reporting_units_and_fails_on_wrong_mappings(monkeypatch):
    graph = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    units = Graph()
    schema = Graph()
    for unit, _ in check.APPROVED.values():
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


def test_kpi_replay_preserves_the_existing_kpi_graph_except_for_approved_units():
    generated = predecessor_outputs("kpi")
    previous = replay("kpi", *generated, through="B193-lane-kpi-evidence")
    current = replay("kpi", *generated, through=Path(__file__).parent.name)
    path = Path("ontology/kpi/kpi.ttl")
    before = Graph().parse(data=previous[path], format="turtle")
    after = Graph().parse(data=current[path], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))
    assert len(removed) == 0
    expected = {
        check.MEASURE["DSBP-M-000002"]: check.UNIT["BBL_US-PER-DAY"],
        check.MEASURE["DSBP-M-000003"]: check.UNIT.PERCENT,
        check.MEASURE["DSBP-M-000005"]: check.UNIT["BBL_US-PER-DAY"],
        check.MEASURE["DSBP-M-000006"]: check.UNIT.PERCENT,
    }
    assert set(added) == {(measure, check.QUDT.hasUnit, unit) for measure, unit in expected.items()}
    manifest = json.loads(current[Path("ontology/kpi/manifest.json")])
    assert manifest["triples"] == len(after)
    assert manifest["files"]["kpi.ttl"] == sha256(current[path]).hexdigest()


def test_eia_observation_import_preserves_scale_and_product_adjustments():
    rules = runpy.run_path(str(Path(__file__).with_name("check_observations.py")))
    verify = rules["verify"]
    production = {
        "measure": "DSBP-M-000005",
        "source": rules["NET_PRODUCTION"],
        "period": "2026-06",
        "reported_unit": "thousand barrels per day",
        "reported_value": "11451",
        "multiplier": 1000,
        "value": "11451000",
        "unit": str(check.UNIT["BBL_US-PER-DAY"]),
    }
    refinery_yield = {
        "measure": "DSBP-M-000006",
        "method_source": rules["YIELD_METHOD"],
        "period": "2026-06",
        "product": "Finished Motor Gasoline",
        "reported_unit": "percent",
        "reported_value": "46.1",
        "value": "46.1",
        "numerator_adjustments": [
            "natural gas liquids", "fuel ethanol", "oxygenates", "motor gasoline blending components"
        ],
        "unit": str(check.UNIT.PERCENT),
    }
    assert verify([production, refinery_yield]) == []
    assert "times 1,000" in verify([{**production, "value": "11451"}])[0]
    assert "reported unit" in verify([{**production, "reported_unit": "barrels per day"}])[0]
    assert "numerator adjustments" in verify([{**refinery_yield, "numerator_adjustments": []}])[0]
    assert "method" in verify([{**refinery_yield, "period": "2008-12"}])[0]
    assert verify([{**refinery_yield, "period": "2009-01"}]) == []
    assert "without rescaling" in verify([{**refinery_yield, "value": "0.461"}])[0]
