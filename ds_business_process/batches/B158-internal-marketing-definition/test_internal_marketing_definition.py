"""Verify the definition and public citations without moving the process or rewriting its scope."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import evidence

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT.parent
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"
PREVIOUS = "e4a25f5290cc9940b33858d05a9c3124ff3e4caf"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


def test_a_sourced_definition_preserves_the_process_boundary():
    path = CORE.relative_to(ROOT).as_posix()
    before_bytes = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{PREVIOUS}:{path}"])
    before = Graph().parse(data=before_bytes, format="turtle")
    after = Graph().parse(CORE)
    process = BUILDER["PROCESS"]
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        sources = {URIRef(row["url"]) for row in csv.DictReader(stream, strict=True)}
    assert set(after.objects(process, DCTERMS.source)) == sources
    assert set(after.objects(process, SKOS.definition)) == {BUILDER["DEFINITION"]}
    assert set(before.objects(process, BUILDER["APQC_DECISION"])) == {BUILDER["ADOPTED"]}
    assert set(after.objects(process, BUILDER["APQC_DECISION"])) == {BUILDER["REVIEW_LINK"]}
    for predicate in (SKOS.scopeNote, SKOS.broader, SKOS.inScheme, SKOS.notation, SKOS.prefLabel, DCTERMS.references):
        old = set(before.objects(process, predicate))
        assert old and set(after.objects(process, predicate)) == old
    assert {str(t) for t in sources}.isdisjoint(set(map(str, after.objects(process, DCTERMS.references))))
    assert not evidence(before, after, [])


def test_latest_core_and_map_replay(tmp_path):
    files = {
        "out": CORE,
        "map-out": MIGRATION / "core-process-map.csv",
        "approved-out": MIGRATION / "core-approved.txt",
        "term-map-out": MIGRATION / "core-term-map.csv",
        "source-map-out": MIGRATION / "core-source-map.csv",
        "fact-map-out": MIGRATION / "core-fact-map.csv",
        "removals-out": MIGRATION / "core-removals.txt",
    }
    arguments = [arg for name, source in files.items() for arg in (f"--{name}", str(tmp_path / source.name))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for path in files.values():
        assert (tmp_path / path.name).read_bytes() == path.read_bytes()
