"""Verify the delegated label, boundaries, evidence and snapshot replay."""

import csv
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(DS["process/"])
DEVELOPMENT = PROCESS["DSBP-P-000503"]
OLD_LABEL = Literal("Conduct Product Development", lang="en")
NEW_LABEL = Literal("Conduct Product and Service Development", lang="en")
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
def current():
    return runpy.run_path(str(HERE / "build_candidate.py"))["build"]()[0]


def test_b97_core_and_migration_reproduce_the_recorded_snapshot(tmp_path):
    paths = {flag: tmp_path / file.name for flag, file in SNAPSHOT_FILES.items()}
    arguments = [arg for flag, path in paths.items() for arg in (flag, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    # B97 outputs recorded at 754564e.
    expected = {
        "core.ttl": "e7d28e35e335c295df1920e0b702feb5910acc59a0e530fd8f8c0bc04becdb26",
        "core-process-map.csv": "3da3996ce7847cc70c037ed9671d07cb18c197ce4910aa2653e8ebec1c0608c0",
        "core-approved.txt": "a33b313ad852c8c6131350c3a32b4877b2dd5f6a691d1187bf43c168637e3c25",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()} == expected


def test_service_development_retains_its_identity_and_has_optional_pilots(current):
    assert current.value(DEVELOPMENT, SKOS.prefLabel, any=False) == NEW_LABEL
    assert (DEVELOPMENT, DS.priorPreferredLabel, OLD_LABEL) in current
    assert current.value(DEVELOPMENT, SKOS.notation, any=False) == Literal("DSBP-P-000503")
    assert current.value(DEVELOPMENT, SKOS.broader, any=False) == PROCESS["DSBP-P-000501"]
    assert current.value(DEVELOPMENT, DS.taxonomyLevel, any=False) == Literal(3)
    assert current.value(DEVELOPMENT, DS.businessDomain, any=False) == DS["business-domain/cross-functional"]
    assert "where a service design changes functionality or delivery" in str(current.value(DEVELOPMENT, SKOS.definition))
    scope = str(current.value(DEVELOPMENT, SKOS.scopeNote, any=False))
    for excerpt in ("Use a prototype or pilot where appropriate", "registration", "routine service operations", "offer assembly"):
        assert excerpt in scope
    for number in (504, 518, 519):
        text = [str(value) for value in current.objects(PROCESS[f"DSBP-P-{number:06}"], None) if isinstance(value, Literal)]
        assert any(str(NEW_LABEL) in value for value in text)
        assert all(str(OLD_LABEL) not in value for value in text)


def test_three_public_records_support_only_the_development_process(current):
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 3 and len({row["publisher"] for row in rows}) == 3
    expected = {
        DS["source/src-apqc-pcf-001"],
        URIRef("https://www.ecfr.gov/current/title-40/chapter-I/subchapter-C/part-79"),
    }
    for row in rows:
        source = URIRef(row["url"])
        expected.add(source)
        contacts = set(current.subjects(DCTERMS.source, source))
        assert contacts == {DEVELOPMENT}
        assert (source, RDF.type, DCTERMS.BibliographicResource) in current
        assert current.value(source, DCTERMS.title, any=False) == Literal(row["title"], lang="en")
        assert current.value(source, DCTERMS.publisher, any=False) == Literal(row["publisher"], lang="en")
        assert current.value(source, DCTERMS.hasVersion, any=False) == Literal(row["version"], lang="en")
        assert current.value(source, DCTERMS.issued, any=False) == Literal(row["issued"], datatype=XSD.date)
        assert current.value(source, DS.accessDate, any=False) == Literal(row["access_date"], datatype=XSD.date)
    assert set(current.objects(DEVELOPMENT, DCTERMS.source)) == expected
    assert set(current.objects(DEVELOPMENT, DCTERMS.references)) == {
        DS["source/apqc-pcf-7.2.2/element/11428"],
    }


def test_builder_refuses_a_conflicting_predecessor():
    remove = Graph().parse(HERE / "remove.ttl")
    remove.add((DEVELOPMENT, SKOS.prefLabel, Literal("Another label", lang="en")))
    with pytest.raises(ValueError, match="Unexpected preceding development statement"):
        runpy.run_path(str(HERE / "build_candidate.py"))["apply"](remove)
