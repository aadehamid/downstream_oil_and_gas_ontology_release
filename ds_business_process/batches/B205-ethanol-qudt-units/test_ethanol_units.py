"""Check the approved unit overlay and source-context controls for prepared files."""

from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import Graph
from rdflib.compare import graph_diff, to_isomorphic

from ds_business_process.validation import kpi_qudt
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

PROJECT = Path(__file__).resolve().parents[2]
UNIT = str(kpi_qudt.UNIT)
KPI = Path("ontology/kpi/kpi.ttl")
MANIFEST = KPI.with_name("manifest.json")
RULES = runpy.run_path(str(PROJECT / "batches/B203-refinery-qudt-units/check_observations.py"))
EIA_819 = RULES["EIA_819"]
VERIFY = RULES["verify"]


def test_only_three_units_are_added_and_the_manifest_matches():
    generated = predecessor_outputs("kpi")
    previous = replay("kpi", *generated, through="B204-refinery-throughput-rollup")
    current = replay("kpi", *generated)
    assert all((PROJECT / name).read_bytes() == data for name, data in current.items())
    before = Graph().parse(data=previous[KPI], format="turtle")
    after = Graph().parse(data=current[KPI], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))
    qudt = kpi_qudt.QUDT
    measure = kpi_qudt.MEASURE
    unit = kpi_qudt.UNIT
    assert not removed
    assert set(added) == {
        (measure["DSBP-M-000001"], qudt.hasUnit, unit["BBL_US-PER-DAY"]),
        (measure["DSBP-M-000173"], qudt.hasUnit, unit.GAL_US),
        (measure["DSBP-M-000175"], qudt.hasUnit, unit.GAL_US),
    }
    manifest = json.loads(current[MANIFEST])
    assert manifest["triples"] == len(after)
    assert manifest["files"]["kpi.ttl"] == sha256(current[KPI]).hexdigest()


def test_gross_input_normalizes_scale_without_changing_the_rate_basis():
    gross_input = {
        "measure": "DSBP-M-000001",
        "source": RULES["GROSS_INPUT"],
        "basis": "monthly average daily rate",
        "period": "2026-06",
        "reported_unit": "thousand barrels per day",
        "reported_value": "16797",
        "multiplier": 1000,
        "value": "16797000",
        "unit": UNIT + "BBL_US-PER-DAY",
    }
    assert VERIFY([gross_input]) == []
    assert VERIFY([{**gross_input, "value": "16797"}])
    assert VERIFY([{**gross_input, "basis": "monthly total"}])
    assert VERIFY([{**gross_input, "basis": "barrels per stream day"}])
    assert VERIFY([{**gross_input, "source": RULES["NET_PRODUCTION"]}])


@pytest.fixture
def production():
    return {
        "measure": "DSBP-M-000173",
        "source": EIA_819,
        "basis": "cumulative report month",
        "column": "production from renewable feedstocks",
        "reporting_plant": "fixture-plant",
        "period": "2008-06",
        "product_code": "195",
        "reported_unit": "gallons",
        "reported_value": "10000",
        "value": "10000",
        "unit": UNIT + "GAL_US",
    }


def test_ethanol_product_plant_and_column_boundaries(production):
    shipment = {**production, "measure": "DSBP-M-000175", "column": "shipments"}
    assert VERIFY([{**production, "product_code": code} for code in ("195", "197", "221")]) == []
    assert VERIFY([{**shipment, "product_code": code} for code in ("190", "195", "197", "221")]) == []
    for replacement in (
        {"product_code": "190"},
        {"column": "shipments"},
        {"source": "https://www.eia.gov/totalenergy/data/annual/txt/ptb1003.html"},
        {"basis": "monthly average daily rate"},
        {"unit": UNIT + "GAL_UK"},
        {"period": "2008-00"},
        {"reporting_plant": " "},
        {"multiplier": True},
        {"value": "10000000"},
    ):
        assert VERIFY([{**production, **replacement}])
    assert VERIFY([{**shipment, "product_code": "149", "reported_unit": "barrels"}])


def test_historical_conversion_requires_same_grain_source_and_exact_factor(production):
    original = {
        **production, "reported_unit": "thousand barrels", "reported_value": "1.25",
        "value": "52500", "multiplier": 42000, "original_record": "fixture form row 195",
    }
    assert VERIFY([original]) == []
    assert VERIFY([{**original, "original_record": ""}])
    assert VERIFY([{**original, "multiplier": 42, "value": "52.5"}])
    assert VERIFY([{**original, "value": "52500.1"}])
    assert VERIFY([{**original, "measure": "DSBP-M-000175", "column": "shipments"}])
