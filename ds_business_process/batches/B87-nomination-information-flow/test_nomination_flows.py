"""Check that the reference distinguishes requests, schedules and conditional capacity decisions."""

import csv
import hashlib
import importlib.util
import re
import shutil
from collections import Counter
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import core_history
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, archived_stubs

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("b87_build_candidate", HERE / "build_candidate.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SHIPPER = DS["process/DSBP-P-000105"]
CARRIER = DS["process/DSBP-P-000692"]
CARRIER_GROUP = DS["process/DSBP-P-000690"]
XSD_DATE = URIRef("http://www.w3.org/2001/XMLSchema#date")
DOE = URIRef("https://www.energy.gov/sites/default/files/2023-08/Pipeline%20Backgrounder_FINAL_508.pdf")


@pytest.fixture(scope="module")
def core():
    return Graph().parse(PROJECT / "ontology/core/core.ttl")


def test_nomination_record_passes_from_shipper_to_carrier(core):
    shipper_output = str(core.value(SHIPPER, DS.primaryOutputFlow, any=False))
    carrier_output = str(core.value(CARRIER, DS.primaryOutputFlow, any=False))
    assert shipper_output.startswith("Submitted shipment nominations")
    assert (CARRIER, DS.keyInputFlow, Literal("shipper shipment nominations", lang="en")) in core
    assert carrier_output.startswith("Carrier-issued movement schedule")
    assert "where applicable, a separate capacity" in carrier_output
    assert (SHIPPER, DS.keyInputFlow, Literal("carrier-issued movement schedule", lang="en")) in core
    assert (SHIPPER, DS.keyInputFlow,
            Literal("carrier confirmation of allocated capacity, where applicable", lang="en")) in core
    assert (CARRIER, SKOS.broader, CARRIER_GROUP) in core
    assert core.value(CARRIER_GROUP, DS.primaryOutputFlow) is None
    assert "Schedule Pipeline Shipments (DSBP-P-000692)" in str(core.value(CARRIER_GROUP, SKOS.scopeNote, any=False))
    # The change notes left the graph under DSBP-DEC-0427; the migration record keeps them.
    history = core_history()
    for process in (SHIPPER, CARRIER, CARRIER_GROUP):
        assert (process, SKOS.changeNote,
                Literal("Nomination information flows clarified under DSBP-DEC-0209.", lang="en")) in history
    assert "applicable nomination and scheduling period" in str(core.value(CARRIER, SKOS.definition, any=False))
    assert "separately from the movement schedule" in str(core.value(CARRIER, SKOS.scopeNote, any=False))


def test_source_records_match_the_cited_primary_documents(core):
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    urls = {URIRef(row["url"]) for row in rows}
    assert len(urls) == len(rows) == 3
    for process in (SHIPPER, CARRIER):
        assert urls | {DOE} <= set(core.objects(process, DCTERMS.source))
    for row in rows:
        source = URIRef(row["url"])
        assert (source, RDF.type, DCTERMS.BibliographicResource) in core
        for column, predicate in (("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
                                  ("version", DCTERMS.hasVersion)):
            assert str(core.value(source, predicate, any=False)) == row[column]
        date = Literal(row["access_date"], datatype=XSD_DATE)
        assert (source, DS.accessDate, date) in core
        expected_issue = {Literal(row["issued"], datatype=XSD_DATE)} if row["issued"] else set()
        assert set(core.objects(source, DCTERMS.issued)) == expected_issue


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
def preceding():
    return BUILDER._previous_batch()


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    directory = tmp_path_factory.mktemp("nomination-core")
    paths = {flag: directory / path.name for flag, path in CORE_FILES.items()}
    subprocess.run(
        [sys.executable, str(HERE / "build_candidate.py"),
         *[argument for flag, path in paths.items() for argument in (flag, str(path))]],
        check=True,
    )
    return paths


def test_cli_reproduces_the_nomination_snapshot(fresh_build):
    # All seven files from the Core at c7d8290 before the fuel ethanol batch.
    expected = {
        "core.ttl": "0f13b4ae59d8e8e65d46777e71fa03da30d1cd60898b877a12d2636253cd5623",
        "core-process-map.csv": "799a5aa2c0fb7109fe67925064c42637247e9dd0a886b58128b2f41db8259287",
        "core-approved.txt": "675a94eb526d577e0a19318d2bf68045035ad0df1f0951123f6de23b6c2e9b3a",
        "core-term-map.csv": "2348870649aea4c4208097ba757bc750d3729e5b7007d3daee6592a4a9aa2a91",
        "core-source-map.csv": "9419f2b14258f38b1115eba52676b2c675487e73b4137f62b848d1506a598fe1",
        "core-fact-map.csv": "525a413be1ee59c1e69c0c6bf5c23ae66ea9eaa6afed090686764ba4d781dbc3",
        "core-removals.txt": "05f7df059e6bee94fd0c9e381dfb60f4ea917d075a216b60bb770c8aa70311f4",
    }
    assert {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in fresh_build.values()} == expected


def test_reapplying_changes_to_the_working_core_fails(core):
    with pytest.raises(ValueError, match="does not match the expected nomination change"):
        BUILDER.apply(core)


def test_nomination_edits_preserve_the_unrelated_fuel_program_source(core, preceding):
    graph = preceding.build()[0]
    source = URIRef("https://ww2.arb.ca.gov/sites/default/files/2026-07/2026.7.14%20LCFS%20FAQ.pdf")
    assert (source, DCTERMS.hasVersion, Literal("July 2026", lang="en")) in graph
    assert set(core.predicate_objects(source)) == set(graph.predicate_objects(source))


def test_current_core_preserves_migration_and_evidence_invariants(core, preceding):
    checks = preceding.d
    baseline = checks.load(checks.BASELINE_CORE)
    rows = checks.read_map(CORE_FILES["--map-out"])
    approvals = checks.read_approved(CORE_FILES["--approved-out"])
    term_map = checks.read_map(CORE_FILES["--term-map-out"])
    source_map = checks.read_map(CORE_FILES["--source-map-out"])
    fact_map = checks.read_map(CORE_FILES["--fact-map-out"])
    approvals |= archived_stubs(checks.read_map(ARCHIVE_MAP), fact_map, baseline, core)
    removals = checks.read_removals(CORE_FILES["--removals-out"])
    ignore = frozenset({SKOS.notation})

    assert checks.nothing_lost(baseline, rows, core) == []
    assert checks.terms_moved(baseline, term_map, core) == []
    assert checks.sources_moved(baseline, source_map, core) == []
    assert checks.facts_dispositioned(baseline, fact_map, core, rows) == []
    assert checks.only_approved_changed(baseline, core, rows, approvals, ignore) == []
    assert checks.structure(core) == []
    # The working graph once kept the predecessor's header and version IRIs; B268 removed them (DSBP-DEC-0428), so the
    # working Core passes V5 with no exceptions.
    assert checks.company_neutral(core) == []
    assert checks.evidence(baseline, core, rows) == []
    assert checks.relationships_kept(baseline, core, rows, set(removals)) == []

    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        added_sources = {row["url"] for row in csv.DictReader(stream)}
    assert added_sources <= approvals
    failures = checks.only_approved_changed(baseline, core, rows, approvals - added_sources, ignore)
    assert {item.split(" ", 2)[1] for item in failures} == added_sources


def test_working_core_has_no_new_taxonomy_failures():
    checker = PROJECT.parent / "skills/ontology/scripts/check_taxonomy.py"
    allowlist = HERE.parent / "B28-code-list-notations/taxonomy-known.csv"
    result = subprocess.run(
        [sys.executable, str(checker), f"--code-property={DCTERMS.identifier}", str(CORE_FILES["--out"])],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    with allowlist.open(encoding="utf-8", newline="") as stream:
        known = {row["pattern"]: int(row["count"]) for row in csv.DictReader(stream)}
    findings = Counter()
    for line in result.stdout.splitlines():
        if line.startswith("FAIL "):
            failure = line.removeprefix("FAIL ")
            matches = [pattern for pattern in known if re.fullmatch(pattern, failure)]
            assert len(matches) == 1, failure
            findings[matches[0]] += 1
    # The untagged creator literal on the predecessor header left the working Core in B268 (DSBP-DEC-0428), so one of
    # the two untagged findings B28 records is gone.
    untagged, = (pattern for pattern in known if "dcterms:creator" in pattern)
    assert findings == Counter(known) - Counter({untagged: 1})


def test_working_core_is_logically_consistent(core, preceding):
    pytest.importorskip("owlready2")
    java = shutil.which("java")
    if java is None:
        pytest.skip("HermiT needs a working Java runtime")
    try:
        java_version = subprocess.run([java, "-version"], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("HermiT needs a working Java runtime")
    if java_version.returncode != 0:
        pytest.skip("HermiT needs a working Java runtime")
    assert preceding.d.logic(core) == []
