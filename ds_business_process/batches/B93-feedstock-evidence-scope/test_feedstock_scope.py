"""Verify the current Core snapshot and the feedstock survey boundary."""

from pathlib import Path
import subprocess
import sys

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"

SNAPSHOT_FILES = {
    "--out": CORE,
    "--map-out": MIGRATION / "core-process-map.csv",
    "--approved-out": MIGRATION / "core-approved.txt",
    "--term-map-out": MIGRATION / "core-term-map.csv",
    "--source-map-out": MIGRATION / "core-source-map.csv",
    "--fact-map-out": MIGRATION / "core-fact-map.csv",
    "--removals-out": MIGRATION / "core-removals.txt",
}


def test_feedstock_scope_reproduces_its_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [value for flag, path in paths.items() for value in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for flag, path in paths.items():
        relative = SNAPSHOT_FILES[flag].relative_to(PROJECT.parent).as_posix()
        expected = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"45a2a8d41f2174089df6cb53af5dcca16e18092d:{relative}"],
            cwd=PROJECT.parent,
        )
        assert path.read_bytes() == expected, path.name


def test_feedstock_scope_carries_the_survey_boundary_and_seller_identity():
    graph = Graph().parse(CORE)
    purchasing = DS["process/DSBP-P-000374"]
    inventory = DS["process/DSBP-P-000376"]
    scope = str(graph.value(inventory, SKOS.scopeNote, any=False))
    for phrase in (
        "monthly U.S. refinery survey",
        "custody regardless of ownership",
        "crude oil in transit by water from Alaska",
        "crude oil or product in transit by pipeline",
        "Apply these transit rules to the survey population",
    ):
        assert phrase in scope
    contract = URIRef("https://www.sec.gov/Archives/edgar/data/890447/000158069522000039/ex10-12.htm")
    assert (purchasing, DCTERMS.source, contract) in graph
    assert (inventory, DCTERMS.source, contract) not in graph
    assert graph.value(contract, DCTERMS.publisher, any=False) == Literal(
        "Shell Trading (US) Company and Vertex Refining Alabama LLC", lang="en",
    )
    assert graph.value(contract, DCTERMS.issued, any=False) == Literal("2022-04-26", datatype=XSD.date)
    obsolete_note = Literal(
        "B91 narrows public evidence to physical purchasing and stock reporting under DSBP-DEC-0218.", lang="en",
    )
    assert (None, SKOS.changeNote, obsolete_note) not in graph
