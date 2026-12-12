"""Verify the recorded B93 snapshot and the feedstock survey boundary in working Core."""

import csv
import hashlib
from pathlib import Path
import subprocess
import sys

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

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
    # Snapshot recorded at 45a2a8d, before later Core changes.
    expected = {
        "core.ttl": "fe2caf45339d00946c92fd7b4c1f73f9f1434c2daa1e8c29c5db48a78ea70e10",
        "core-process-map.csv": "30c0fc005eeddd5afe71437761d0db4618ade4533cccdf9de106342e59503aa6",
        "core-approved.txt": "c752db3f94b5310b1c49784c7044a70ee0ff834914cebe38e819701067707abd",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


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


def test_current_core_uses_the_verified_feedstock_source_sets_and_metadata():
    graph = Graph().parse(CORE)
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        rows = {row["key"]: row for row in csv.DictReader(stream)}
    purchasing = DS["process/DSBP-P-000374"]
    arrival = DS["process/DSBP-P-000373"]
    inventory = DS["process/DSBP-P-000376"]
    dated_filings = {
        "valero-2022-feedstock-supply": "2023-02-23",
        "par-pacific-2021-refining": "2022-02-25",
        "vertex-shell-2022-crude-feedstock-supply": "2022-04-26",
    }
    assert rows.keys() == dated_filings.keys() | {"src-berth-regulations-2023"}
    purchasing_sources = {URIRef("https://www.sciencedirect.com/science/article/pii/S2214716021000129")}
    for key, filed in dated_filings.items():
        row = rows[key]
        source = URIRef(row["url"])
        purchasing_sources.add(source)
        assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
        assert row["issued"] == filed
        assert graph.value(source, DCTERMS.issued, any=False) == Literal(filed, datatype=XSD.date)
        for field, predicate in (
            ("title", DCTERMS.title), ("publisher", DCTERMS.publisher), ("version", DCTERMS.hasVersion),
        ):
            assert graph.value(source, predicate, any=False) == Literal(row[field], lang="en")
        assert graph.value(source, DS.accessDate, any=False) == Literal(row["access_date"], datatype=XSD.date)
    assert set(graph.objects(purchasing, DCTERMS.source)) == purchasing_sources
    assert set(graph.objects(inventory, DCTERMS.source)) == {
        URIRef("https://www.eia.gov/survey/form/eia_810/instructions.pdf"),
        URIRef("https://www.api.org/-/media/files/publications/2025-catalog/03_measurement_2025.pdf"),
    }
    assert set(graph.objects(arrival, DCTERMS.source)) == {
        URIRef("https://greenvoyage2050.imo.org/wp-content/uploads/2023/04/Business-process-appendix-220718.pdf"),
        URIRef("https://src.com.sg/wp-content/uploads/2021/08/SRCBerthRegulations.pdf"),
    }
