"""Check that Marketing evidence changes the definition and preserves the tree."""

import csv
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")

SNAPSHOT_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


@pytest.fixture(scope="module")
def snapshot_paths(tmp_path_factory):
    directory = tmp_path_factory.mktemp("b92")
    paths = {flag: directory / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    return paths


def test_marketing_build_reproduces_its_recorded_snapshot(snapshot_paths):
    # Snapshot recorded at 3213424, before later Core changes.
    expected = {
        "core.ttl": "51f43d8458a276915af3b11adcbfd34fd82ccc4fbbe0c5cd70f40ba31cf95fc2",
        "core-process-map.csv": "3f3d8528582d1efd2485c477a105f773e6f7597da412debe5ee8eaa9f3770ac0",
        "core-approved.txt": "c752db3f94b5310b1c49784c7044a70ee0ff834914cebe38e819701067707abd",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in snapshot_paths.values()} == expected


def test_marketing_keeps_its_children_and_cites_independent_channel_evidence(snapshot_paths):
    graph = Graph().parse(snapshot_paths["--out"])
    process = DS["process/DSBP-P-000399"]
    assert graph.value(process, SKOS.broader, any=False) == DS["process/DSBP-P-000001"]
    assert int(graph.value(process, DS.taxonomyLevel, any=False)) == 2
    assert set(graph.subjects(SKOS.broader, process)) == {
        DS[f"process/DSBP-P-{number:06}"]
        for number in (400, 432, 455, 492, 522, 549, 595, 659, 714)
    }
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        records = {URIRef(row["url"]): row for row in csv.DictReader(stream)}
    for source, record in records.items():
        for field, predicate in (
            ("title", DCTERMS.title), ("publisher", DCTERMS.publisher), ("version", DCTERMS.hasVersion),
        ):
            assert graph.value(source, predicate, any=False) == Literal(record[field], lang="en")
        assert graph.value(source, DS.accessDate, any=False) == Literal(record["access_date"], datatype=XSD.date)
        issued = Literal(record["issued"], datatype=XSD.date) if record["issued"] else None
        assert graph.value(source, DCTERMS.issued, any=False) == issued
    sources = set(graph.objects(process, DCTERMS.source))
    assert sources == set(records) | {URIRef("https://www.sec.gov/Archives/edgar/data/1552275/000155227526000021/sun-20251231.htm")}
    assert len({graph.value(source, DCTERMS.publisher, any=False) for source in sources}) == 3
    assert all((source, RDF.type, DCTERMS.BibliographicResource) in graph for source in sources)
    with snapshot_paths["--map-out"].open(newline="", encoding="utf-8") as stream:
        traced = [row for row in csv.DictReader(stream) if row["new_iri"] == str(process)]
    assert len(traced) == 1
    assert traced[0]["status"] == "modified" and "DSBP-DEC-0219" in traced[0]["note"]


def test_b92_changes_only_the_recorded_core_statements(tmp_path, snapshot_paths):
    prior = HERE.parent / "B91-feedstock-arrival-sources" / "build_candidate.py"
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(prior), *arguments], check=True)
    before = Graph().parse(paths["--out"])
    after = Graph().parse(snapshot_paths["--out"])
    added = Graph().parse(HERE / "add.ttl")
    removed = Graph().parse(HERE / "remove.ttl")
    assert not (removed - before)
    assert not (added - after)
    assert isomorphic(before - removed, after - added)


def test_b92_refuses_a_predecessor_with_a_missing_marketing_statement():
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    prior = builder["previous_batch"]()
    nomination = prior.previous_batch().previous_batch().previous_batch()
    graph = Graph().parse(HERE / "remove.ttl")
    marketing = DS["process/DSBP-P-000399"]
    assert graph.value(marketing, SKOS.definition, any=False) is not None
    graph.remove((marketing, SKOS.definition, None))
    with pytest.raises(ValueError, match="preceding Core does not match the expected marketing scope change"):
        nomination.apply_changes(graph, HERE, "marketing scope")
