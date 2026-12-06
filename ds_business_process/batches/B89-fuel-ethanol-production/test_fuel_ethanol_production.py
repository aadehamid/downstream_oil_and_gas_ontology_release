"""Verify the approved production scope and its Core snapshot."""

import csv
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(str(DS) + "process/")
ETHANOL = PROCESS["DSBP-P-000865"]
PARENT = PROCESS["DSBP-P-000863"]
AREA = PROCESS["DSBP-P-000860"]
CORE_FILES = {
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
    return Graph().parse(CORE_FILES["--out"])


def test_cli_reproduces_the_fuel_ethanol_snapshot(tmp_path):
    paths = {flag: tmp_path / path.name for flag, path in CORE_FILES.items()}
    arguments = [part for flag, path in paths.items() for part in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    expected = {
        "core.ttl": "f7f514b1c87fb549d5677895f112eab34ec406fbe38f31025b941611ee24b38b",
        "core-process-map.csv": "799a5aa2c0fb7109fe67925064c42637247e9dd0a886b58128b2f41db8259287",
        "core-approved.txt": "273780d7cf6ae04b4b7dabeaa88c9aaad520d4b8d6f2f23478a8d78b9729fe36",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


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
        assert core.value(uri, DS.accessDate, any=False) == Literal(evidence["access_date"], datatype=XSD.date)
        issued = Literal(evidence["issued"], datatype=XSD.date) if evidence["issued"] else None
        assert core.value(uri, DCTERMS.issued, any=False) == issued


def test_the_question_detects_a_blending_measure_attached_to_production(core):
    query = (PROJECT/"regression/queries/q76-fuel-ethanol-production.rq").read_text(encoding="utf-8")
    data = core + Graph().parse(PROJECT/"ontology/kpi/kpi.ttl")
    blending = DS["measure/DSBP-M-000143"]
    expected = (ETHANOL, PARENT, AREA, blending, PROCESS["DSBP-P-000734"])
    assert list(data.query(query)) == [expected]
    data.set((blending, DS.isMeasureOf, ETHANOL))
    assert list(data.query(query)) != [expected]
    data.set((blending, DS.isMeasureOf, expected[-1]))
    for resource in (ETHANOL, PARENT, AREA, blending, expected[-1]):
        retired = (resource, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False))
        data.add(retired)
        assert not list(data.query(query)), resource
        data.remove(retired)
    for term in (PARENT, AREA, expected[-1]):
        kind = (term, RDF.type, SKOS.Concept)
        data.remove(kind)
        assert not list(data.query(query)), term
        data.add(kind)


def test_reusing_the_ethanol_id_is_refused(core):
    spec = importlib.util.spec_from_file_location("ethanol_builder", HERE / "build_candidate.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    previous = builder.previous_batch()
    graph = previous.build()[0]
    existing = (ETHANOL, SKOS.editorialNote, Literal("Identifier already used."))
    graph.add(existing)
    additions = Graph().parse(HERE / "add.ttl", format="turtle")
    assert not (additions & graph)
    with pytest.raises(ValueError, match="expected fuel ethanol change"):
        previous.apply_changes(graph, HERE, "fuel ethanol")
    assert existing in graph
