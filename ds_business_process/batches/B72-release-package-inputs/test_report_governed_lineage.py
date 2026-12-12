"""Prove that the scoped report keeps recorded lineage and governance evidence separate."""

from pathlib import Path

import pytest
from rdflib import Graph, Namespace

import report_governed_lineage as report

ROOT = Path(__file__).resolve().parents[3]
PROJECT = ROOT / "ds_business_process"
EX = Namespace("https://example.org/source-system-impact/")
GOV = Namespace("https://example.org/governance/")


@pytest.fixture(scope="module")
def impact():
    graph = Graph()
    for module in ("core", "system", "technical-graph", "data-product", "kpi"):
        graph.parse(PROJECT / f"ontology/{module}/{module}.ttl")
    for fixture in ("source-system-impact", "source-system-deployment-impact"):
        graph.parse(PROJECT / f"batches/B62-technical-graph/fixtures/{fixture}.ttl")
    prepared = graph.query((ROOT / report.PREPARATION).read_text()).graph
    return prepared


def mapping(source, target, **dates):
    return {"source": str(source), "target": str(target), "valid_from": "2026-08-01", **dates}


def statement(target, value, **dates):
    return {"target": str(target), "predicate": report.GOVERNANCE_PREDICATES[0], "value": str(value),
            "evidence": str(GOV.catalog), "valid_from": "2026-08-01", **dates}


def document(mappings, statements):
    return {"as_of": "2026-11-30", "mappings": mappings, "statements": statements}


def test_report_uses_recorded_versions_and_exact_reviewed_ids(impact):
    evidence = statement(GOV.meteringSystem, GOV.restricted)
    ignored = statement(GOV.unrelated, GOV.confidential)
    expired = statement(GOV.meteringSystem, GOV.public, valid_until="2026-11-30")
    governance = document([mapping(EX.meteringSystem, GOV.meteringSystem)], [evidence, ignored, expired])

    by_subject = {row["subject"]: row for row in report.report_rows(impact, *report.governance_records(governance))}

    assert set(by_subject) == {str(EX.meteringDatabase), str(EX.meteringSystem), str(EX.balanceTable)}
    system = by_subject[str(EX.meteringSystem)]
    assert system["status"] == "source_evidence"
    assert system["report"] == str(EX.reportedVariance)
    assert system["version_path"] == list(map(str, (EX.varianceVersion, EX.balanceVersion, EX.meteringSnapshot)))
    assert system["governance_statements"] == [evidence]
    assert by_subject[str(EX.meteringDatabase)]["status"] == "unmapped"
    assert by_subject[str(EX.balanceTable)]["version_path"] == [str(EX.varianceVersion), str(EX.balanceVersion)]


@pytest.mark.parametrize(("mappings", "status"), [
    ([mapping(EX.meteringSystem, GOV.first)], "source_evidence"),
    ([mapping(EX.meteringSystem, GOV.first), mapping(EX.meteringSystem, GOV.second)], "ambiguous_mapping"),
    ([mapping(EX.meteringSystem, GOV.first, valid_until="2026-11-30")], "unmapped"),
    ([mapping(EX.meteringSystem, GOV.second)], "no_active_statement"),
])
def test_mapping_needs_one_active_target(impact, mappings, status):
    governance = document(mappings, [statement(GOV.first, GOV.restricted)])
    system, = (row for row in report.report_rows(impact, *report.governance_records(governance)) if row["subject"] == str(EX.meteringSystem))
    assert system["status"] == status
    assert bool(system["governance_statements"]) == (status == "source_evidence")


def test_wrong_file_digest_stops_before_loading_reference(tmp_path, monkeypatch):
    governance = tmp_path / "profile.json"
    governance.write_text("{}")
    monkeypatch.setattr(report, "release_dataset", lambda *args, **kwargs: pytest.fail("Release read before digest check"))
    with pytest.raises(ValueError, match="reviewed SHA-256"):
        report.run(None, None, None, "", governance, "wrong")


def test_governance_file_requires_absolute_identifiers():
    bad_mapping = {**mapping(EX.meteringSystem, GOV.first), "target": "metering-system"}
    with pytest.raises(ValueError):
        report.governance_records(document([bad_mapping], []))
