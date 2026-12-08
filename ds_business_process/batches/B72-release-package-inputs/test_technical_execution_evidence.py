"""Replay Technical Graph layers and run-based questions from reviewed evidence."""

from dataclasses import replace
import json
from pathlib import Path

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, SKOS

from export_technical_discovery import DS, export
from test_export_technical_discovery import DEPLOY, SOURCE, TARGET, observation_graph
from test_technical_deployment_mapping import (
    DESIGN, KPI_GRAPH, MEASURE, OTHER_GRAPH, PRODUCT, SOURCE_NAME, TARGET_NAME, approved,
)

from ds_business_process.validation.dsbp_checks import question_graph


COMPLETED = DS["run-status/completed"]
PASS = DS["check-result/pass"]
QUERIES = Path(__file__).resolve().parents[2] / "regression/queries"
ONTOLOGY = Path(__file__).resolve().parents[2] / "ontology/technical-graph"


@pytest.fixture
def recorded(approved):
    raw, reviewed, reference = approved
    reference.graph.parse(ONTOLOGY / "technical-graph.ttl")
    reviewed["layers"] = {
        "concepts": [{"id": "published", "label": "Published"}, {"id": "curated", "label": "Curated"}],
        "actual": [{"asset": TARGET_NAME, "layer": "published"}],
        "declared": [{"design": str(DESIGN), "layer": "curated"}],
    }
    reviewed["runtime"] = {
        "versions": [{"id": "input-1", "asset": SOURCE_NAME},
                     {"id": "output-1", "asset": TARGET_NAME}],
        "runs": [{"id": "run-1", "builder": {"workspace": "fixture", "kind": "JOB", "id": "observed-id"},
                  "status": str(COMPLETED), "ended_at": "2026-01-02T02:30:00+02:00", "outputs": ["output-1"]}],
        "derivations": [{"id": "derivation-1", "input": "input-1", "output": "output-1", "run": "run-1"}],
        "checks": [{"id": "check-1", "asset": TARGET_NAME}],
        "observations": [{"id": "observation-1", "check": "check-1", "run": "run-1",
                          "version": "output-1", "result": str(PASS)}],
        "reports": [{"id": "report-1", "version": "output-1", "measure": str(MEASURE)}],
    }
    return raw, reviewed, reference


SOURCE_SYSTEM = DEPLOY["systems/metering"]
DATABASE = DEPLOY["runtime/source_databases/source"]
SOURCE_SNAPSHOT = DEPLOY["runtime/versions/source-snapshot"]


@pytest.fixture
def anchored(recorded):
    raw, reviewed, reference = recorded
    design = Graph()
    design.add((SOURCE_SYSTEM, RDF.type, DS.System))
    design.add((SOURCE_SYSTEM, SKOS.prefLabel, Literal("Metering system", lang="en")))
    design.add((SOURCE_SYSTEM, DS.systemKind, DS["system-kind/application"]))
    reference = replace(reference, design_graph=design)
    reviewed["product_memberships"] = [{"asset": TARGET_NAME, "product": str(PRODUCT)}]
    runtime = reviewed["runtime"]
    runtime["source_databases"] = [{"id": "source", "system": str(SOURCE_SYSTEM), "assets": [SOURCE_NAME]}]
    runtime["versions"].append({"id": "source-snapshot", "database": "source"})
    runtime["derivations"].append({"id": "source-derivation", "input": "source-snapshot",
                                  "output": "output-1", "run": "run-1"})
    runtime["checks"].append({"id": "source-check", "database": "source"})
    runtime["observations"].append({"id": "source-observation", "check": "source-check",
                                   "run": "run-1", "version": "source-snapshot", "result": str(PASS)})
    return raw, reviewed, reference


def query(graph, name):
    source = (QUERIES / name).read_text().replace("https://example.org/deployment-profile/", f"{DEPLOY}profile/")
    return list(graph.query(source))


def test_reviewed_runtime_replays_layers_refresh_and_reported_lineage(recorded):
    raw, reviewed, reference = recorded
    graph = observation_graph(export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference))
    combined = graph + Graph().parse(ONTOLOGY / "technical-graph.ttl")
    row, = query(combined, "q48-built-as-designed.rq")
    assert row.object == TARGET
    assert (TARGET, DCTERMS.isPartOf, PRODUCT) not in graph
    assert row.designedLayer == DEPLOY["profile/layer/curated"]
    assert row.builtLayer == DEPLOY["profile/layer/published"]
    assert len(query(combined, "q48b-layer-differs.rq")) == 2
    row, = query(combined, "q46a-latest-recorded-refresh.rq")
    assert row.asset == TARGET and row.result == PASS
    lineage, = query(combined, "q45a-reported-measure-lineage.rq")
    assert DEPLOY["runtime/versions/input-1"] in lineage
    assert len(query(combined, "q46b-checks-on-reported-versions.rq")) == 2
    observation_only = observation_graph(export(raw, str(DEPLOY)))
    assert not list(observation_only.subjects(RDF.type, PROV.Activity))
    assert not list(observation_only.triples((None, PROV.wasDerivedFrom, None)))


def test_reviewed_source_anchor_reaches_the_exact_report_and_snapshot(anchored):
    raw, reviewed, reference = anchored
    graph = observation_graph(export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference))
    assert (SOURCE, DCTERMS.isPartOf, DATABASE) in graph
    assert (DATABASE, DS.standsFor, SOURCE_SYSTEM) in graph
    assert (SOURCE_SYSTEM, RDF.type, DS.System) in graph
    assert (SOURCE_SYSTEM, RDF.type, DS.System) not in reference.graph
    assert (SOURCE_SNAPSHOT, DS.versionOf, DATABASE) in graph
    combined = Graph() + graph
    combined += reference.graph.triples((None, None, None))
    impact_query = QUERIES / "q47c-source-system-deployment-impact.rq"
    impact, = question_graph(combined, impact_query).query(impact_query.read_text())
    assert (impact.system, impact.sourceVersion, impact.affectedAsset, impact.product, impact.measure) == (
        SOURCE_SYSTEM, SOURCE_SNAPSHOT, TARGET, PRODUCT, MEASURE,
    )
    quality_query = QUERIES / "q46c-reported-source-chain-quality.rq"
    answers = list(question_graph(combined, quality_query).query(quality_query.read_text()))
    assert {row.version for row in answers} == {SOURCE_SNAPSHOT, DEPLOY["runtime/versions/output-1"]}
    assert {row.sourceVersion for row in answers} == {SOURCE_SNAPSHOT}
    snapshot, = (row for row in answers if row.version == SOURCE_SNAPSHOT)
    assert snapshot.result == PASS and snapshot.check == DEPLOY["runtime/checks/source-check"]

    discovered = observation_graph(export(raw, str(DEPLOY)))
    assert not list(discovered.triples((None, DS.standsFor, None)))
    assert not list(discovered.subjects(RDF.type, DS.SourceDatabase))


@pytest.mark.parametrize(("family", "index", "fields", "message"), [
    ("source_databases", 0, {"system": str(MEASURE)}, "active System"),
    ("source_databases", 0, {"assets": [TARGET_NAME, "outside.inventory.table"]}, "outside the inventory"),
    ("source_databases", 0, {"assets": SOURCE_NAME}, "list of inventory names"),
    ("versions", 2, {"database": "missing"}, "unrecorded source database"),
    ("versions", 2, {"asset": SOURCE_NAME}, "exactly one"),
    ("checks", 1, {"asset": TARGET_NAME}, "exactly one"),
])
def test_source_database_scope_comes_from_the_verified_binding(anchored, family, index, fields, message):
    raw, reviewed, reference = anchored
    reviewed["runtime"][family][index].update(fields)
    with pytest.raises(ValueError, match=message):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_source_database_refuses_deprecated_system(anchored):
    raw, reviewed, reference = anchored
    reference.design_graph.add((SOURCE_SYSTEM, OWL.deprecated, Literal(True)))
    with pytest.raises(ValueError, match="deprecated"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


@pytest.mark.parametrize(("change", "message"), [
    ("foreign", "requires an active System"),
    ("label", "one English name"),
    ("kind", "reference system kind"),
])
def test_source_database_checks_the_deployment_system_profile(anchored, change, message):
    raw, reviewed, reference = anchored
    if change == "foreign":
        other = DS["system/unverified"]
        reference.design_graph.add((other, RDF.type, DS.System))
        reviewed["runtime"]["source_databases"][0]["system"] = str(other)
    elif change == "label":
        reference.design_graph.remove((SOURCE_SYSTEM, SKOS.prefLabel, None))
    else:
        reference.design_graph.remove((SOURCE_SYSTEM, DS.systemKind, None))
    with pytest.raises(ValueError, match=message):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


@pytest.mark.parametrize(("family", "field", "value", "message"), [
    ("runs", "outputs", ["missing"], "unrecorded output version"),
    ("runs", "ended_at", "2026-01-02T02:30:00", "explicit UTC offset"),
    ("runs", "ended_at", None, "nonempty string"),
    ("runs", "status", str(PASS), "must belong to"),
    ("derivations", "output", "input-1", "generating run"),
    ("derivations", "input", "output-1", "contain a cycle"),
    ("observations", "version", "input-1", "checked asset"),
])
def test_runtime_reports_fail_closed_on_unproven_links(recorded, family, field, value, message):
    raw, reviewed, reference = recorded
    reviewed["runtime"][family][0][field] = value
    with pytest.raises(ValueError, match=message):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


@pytest.mark.parametrize(("family", "field", "value"), [
    ("concepts", "id", ["not a layer"]),
    ("actual", "layer", {"unsupported": "scheme"}),
    ("declared", "unexpected", "unknown field"),
])
def test_malformed_layer_rows_are_refused(recorded, family, field, value):
    raw, reviewed, reference = recorded
    reviewed["layers"][family][0][field] = value
    with pytest.raises(ValueError, match="records require only these string fields"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


@pytest.mark.parametrize(("family", "field", "value"), [
    ("runs", "outputs", [["missing"]]),
    ("runs", "builder", {"workspace": "name"}),
    ("runs", "ended_at", 5),
    ("derivations", "run", ["malformed"]),
    ("observations", "observed_at", 5),
    ("reports", "measure", ["malformed"]),
])
def test_malformed_runtime_values_are_refused(recorded, family, field, value):
    raw, reviewed, reference = recorded
    reviewed["runtime"][family][0][field] = value
    with pytest.raises(ValueError, match="runtime builder|list of version IDs|nonempty string"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_reported_measure_requires_its_type_in_the_selected_kpi_graph(recorded):
    raw, reviewed, reference = recorded
    reviewed.pop("measures")
    assertion = (MEASURE, RDF.type, DS.MeasureDefinition)
    reference.graph.graph(KPI_GRAPH).remove(assertion)
    reference.graph.graph(OTHER_GRAPH).add(assertion)
    assert assertion in reference.graph

    with pytest.raises(ValueError, match="selected KPI package has no measure definition"):
        export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference)


def test_runtime_without_measure_records_does_not_require_a_kpi_graph(recorded):
    raw, reviewed, reference = recorded
    reviewed.pop("measures")
    reviewed["runtime"].pop("reports")
    reference.graph.remove_graph(KPI_GRAPH)
    graph = observation_graph(export(raw, str(DEPLOY), mapping_raw=json.dumps(reviewed).encode(), reference=reference))
    assert (DEPLOY["runtime/versions/output-1"], RDF.type, PROV.Entity) in graph
