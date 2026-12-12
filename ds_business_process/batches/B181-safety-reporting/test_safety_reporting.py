"""Test the approved API work-hours distinction before changing the KPI graph."""

import hashlib
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

PROJECT = Path(__file__).resolve().parents[2]
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
MEASURE = Namespace("https://w3id.org/ds-bp/ontology/measure/")
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
API = URIRef(
    "https://www.api.org/-/media/files/oil-and-natural-gas/refining/"
    "process%20safety/api-guide-to-report-pses-2022.pdf"
)
GENERIC_HOURS = MEASURE["DSBP-M-000022"]
API_HOURS = MEASURE["DSBP-M-000176"]
DENOMINATOR = DSBP["component-role/denominator"]


def denominators(graph, rate):
    return {
        graph.value(component, DSBP.componentMeasure, any=False)
        for component in graph.objects(rate, DSBP.hasComponent)
        if (component, DSBP.componentRole, DENOMINATOR) in graph
    }


def test_api_process_safety_work_hours_have_a_cited_population():
    graph = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")

    assert (API_HOURS, RDF.type, DSBP.MeasureDefinition) in graph
    assert (API_HOURS, DSBP.isMeasureOf, PROCESS["DSBP-P-000716"]) in graph
    assert (API_HOURS, DCTERMS.source, API) in graph
    assert str(graph.value(API_HOURS, SKOS.definition, any=False)) == (
        "Hours worked by employees, contractors and subcontractors at the facility during the reporting period, "
        "excluding hours associated with major construction at that facility."
    )
    population = graph.value(API_HOURS, DSBP.measurePopulation, any=False)
    assert (population, DCTERMS.source, API) in graph
    assert "subcontractors" in str(graph.value(population, DSBP.includes, any=False))
    assert "major construction" in str(graph.value(population, DSBP.excludes, any=False))


def test_the_two_api_rates_use_the_api_denominator_and_generic_users_retain_their_links():
    graph = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")

    for rate_id in ("000019", "000021"):
        rate = MEASURE[f"DSBP-M-{rate_id}"]
        assert denominators(graph, rate) == {API_HOURS}
        assert set(graph.objects(rate, DSBP.hasComponentMeasure)) >= {API_HOURS}
        assert (rate, DSBP.hasComponentMeasure, GENERIC_HOURS) not in graph
    for rate_id in ("000024", "000025", "000081", "000088", "000089", "000090"):
        rate = MEASURE[f"DSBP-M-{rate_id}"]
        assert denominators(graph, rate) == {GENERIC_HOURS}
        assert (rate, DSBP.hasComponentMeasure, GENERIC_HOURS) in graph
        assert (rate, DSBP.hasComponentMeasure, API_HOURS) not in graph


def test_working_kpi_package_replays_both_reviewed_batches():
    import sys

    sys.path.insert(0, str(PROJECT / "validation"))
    from replay_structural_annotations import predecessor_outputs, replay

    files = replay("kpi", *predecessor_outputs("kpi"), through=Path(__file__).parent.name)
    hashes = {
        "kpi-approved.txt": "b35604a7a224bbf1acee3b8d3165fb869eded206233f64cbf6af36d207e05475",
        "kpi-term-map.csv": "79de922a581d0c0a2c03872ccab478a7d81642314a6d0048d1e2ae3da5a0eb13",
        "kpi.ttl": "a2531187d5f0ff65b93947d050b130a28913949174521b87eee677ff058a7147",
        "manifest.json": "5a0d645c2a33d5baf909786551876e0fd1839d4288107cc6290408b279626525",
    }
    for path, content in files.items():
        assert hashlib.sha256(content).hexdigest() == hashes[path.name], path
