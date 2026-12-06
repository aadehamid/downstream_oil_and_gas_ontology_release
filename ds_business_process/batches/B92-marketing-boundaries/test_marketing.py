"""Check that Marketing evidence changes the definition and preserves the tree."""

import csv
from pathlib import Path
import subprocess
import sys

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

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


def test_marketing_build_reproduces_its_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for flag, path in paths.items():
        relative = SNAPSHOT_FILES[flag].relative_to(PROJECT.parent).as_posix()
        expected = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"321342414ff98f335a6d509e1149a5919446dae8:{relative}"],
            cwd=PROJECT.parent,
        )
        assert path.read_bytes() == expected, path.name


def test_marketing_keeps_its_children_and_cites_independent_channel_evidence():
    graph = Graph().parse(SNAPSHOT_FILES["--out"])
    process = DS["process/DSBP-P-000399"]
    assert graph.value(process, SKOS.broader, any=False) == DS["process/DSBP-P-000001"]
    assert int(graph.value(process, DS.taxonomyLevel, any=False)) == 2
    assert set(graph.subjects(SKOS.broader, process)) == {
        DS[f"process/DSBP-P-{number:06}"]
        for number in (400, 432, 455, 492, 522, 549, 595, 659, 714)
    }
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        new = {URIRef(row["url"]) for row in csv.DictReader(stream)}
    sources = set(graph.objects(process, DCTERMS.source))
    assert sources == new | {URIRef("https://www.sec.gov/Archives/edgar/data/1552275/000155227526000021/sun-20251231.htm")}
    assert len({graph.value(source, DCTERMS.publisher, any=False) for source in sources}) == 3
    assert all((source, RDF.type, DCTERMS.BibliographicResource) in graph for source in sources)
    with SNAPSHOT_FILES["--map-out"].open(newline="", encoding="utf-8") as stream:
        traced = [row for row in csv.DictReader(stream) if row["new_iri"] == str(process)]
    assert len(traced) == 1
    assert traced[0]["status"] == "modified" and "DSBP-DEC-0219" in traced[0]["note"]
