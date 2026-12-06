"""Verify the approved production scope and its working Core artifacts."""

import csv
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(str(DS) + "process/")
ETHANOL = PROCESS["DSBP-P-000865"]
PARENT = PROCESS["DSBP-P-000863"]
AREA = PROCESS["DSBP-P-000860"]
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


@pytest.fixture(scope="module")
def core():
    return Graph().parse(RELEASE_FILES["--out"])


def test_cli_reproduces_the_working_core_and_migration_files(tmp_path):
    paths = {flag: tmp_path / path.name for flag, path in RELEASE_FILES.items()}
    arguments = [part for flag, path in paths.items() for part in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for flag, path in paths.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name


def test_the_new_process_and_parents_follow_the_decision(core):
    assert (ETHANOL, RDF.type, SKOS.Concept) in core
    assert (ETHANOL, SKOS.prefLabel, Literal("Produce Fuel Ethanol", lang="en")) in core
    assert set(core.objects(ETHANOL, SKOS.broader)) == {PARENT}
    assert set(core.objects(PARENT, SKOS.broader)) == {AREA}
    assert (ETHANOL, DS.taxonomyLevel, Literal(3)) in core
    for term in (AREA, PARENT):
        definition = str(core.value(term, SKOS.definition, any=False))
        assert "fuel ethanol" in definition and "renewable diesel" in definition
    assert "Terminal blending" in str(core.value(ETHANOL, SKOS.scopeNote, any=False))


def test_primary_sources_have_one_core_record_and_reach_the_process(core):
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {URIRef(row["url"]): row for row in csv.DictReader(stream)}
    assert len(sources) == 3
    assert sources.keys() <= set(core.objects(ETHANOL, DCTERMS.source))
    for uri, evidence in sources.items():
        assert (uri, RDF.type, DCTERMS.BibliographicResource) in core
        assert str(core.value(uri, DCTERMS.title, any=False)) == evidence["title"]
        assert str(core.value(uri, DCTERMS.hasVersion, any=False)) == evidence["version"]
        assert str(core.value(uri, DS.accessDate, any=False)) == "2026-12-06"


def test_the_question_detects_a_blending_measure_attached_to_production(core):
    query = (PROJECT/"regression/queries/q76-fuel-ethanol-production.rq").read_text(encoding="utf-8")
    data = core + Graph().parse(PROJECT/"ontology/kpi/kpi.ttl")
    blending = DS["measure/DSBP-M-000143"]
    expected = (ETHANOL, PARENT, AREA, blending, PROCESS["DSBP-P-000734"])
    assert list(data.query(query)) == [expected]
    data.set((blending, DS.isMeasureOf, ETHANOL))
    assert list(data.query(query)) != [expected]


def test_reusing_the_ethanol_id_is_refused(core):
    spec = importlib.util.spec_from_file_location("ethanol_builder", HERE / "build_candidate.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    previous = builder.previous_batch()
    graph = previous.build()[0]
    graph.add((ETHANOL, RDF.type, SKOS.Concept))
    with pytest.raises(ValueError, match="expected fuel ethanol change"):
        previous.apply_changes(graph, HERE, "fuel ethanol")
    assert (ETHANOL, RDF.type, SKOS.Concept) in graph
