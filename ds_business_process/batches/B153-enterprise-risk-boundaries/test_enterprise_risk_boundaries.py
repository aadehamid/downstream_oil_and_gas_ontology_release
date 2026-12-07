"""Replay the approved risk scopes and verify their evidence and Core build."""

from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESSES = Namespace(DS + "process/")
PARENT = PROCESSES["DSBP-P-000711"]
SITE = PROCESSES["DSBP-P-000146"]
GOVERNANCE = PROCESSES["DSBP-P-000897"]
ASSESSMENT = PROCESSES["DSBP-P-000898"]
STANDARD = URIRef("https://www.iso.org/standard/65694.html")
PREVIEW = URIRef("https://preview.sist.si/sist-preview/65694/60673072317a4b96bd36efb910b68926/ISO-31000-2018.pdf")

RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}

@pytest.fixture
def core():
    return Graph().parse(RELEASE_FILES["--out"])


def replay(core):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(core), regression / "queries", regression / "answers",
                                ["q89-enterprise-risk-governance"])


def check_sources(core):
    governance = set(core.objects(GOVERNANCE, DCTERMS.source))
    assessment = set(core.objects(ASSESSMENT, DCTERMS.source))
    assert {STANDARD, PREVIEW} <= governance
    assert STANDARD in assessment
    assert len(governance - {STANDARD, PREVIEW}) == len(assessment - {STANDARD}) == 3
    assert governance - {STANDARD, PREVIEW} == assessment - {STANDARD}
    for source in governance | assessment:
        assert (source, RDF.type, DCTERMS.BibliographicResource) in core
        for field in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DS.accessDate):
            assert core.value(source, field, any=False), (source, field)


def test_reviewed_risk_boundaries_and_evidence(core):
    assert replay(core) == []
    check_sources(core)
    assert "had no separate enterprise risk capability" in str(core.value(SITE, DCTERMS.provenance, any=False))


@pytest.mark.parametrize(("process", "field"), [
    (PARENT, SKOS.definition), (PARENT, SKOS.scopeNote), (SITE, SKOS.scopeNote),
    (GOVERNANCE, SKOS.scopeNote), (ASSESSMENT, SKOS.scopeNote), (ASSESSMENT, SKOS.inScheme),
])
def test_replay_rejects_invalid_responsibilities_or_identity(core, process, field):
    core.set((process, field, Literal("Reviewable counterexample", lang="en")))
    assert replay(core)


def test_replay_rejects_an_unreviewed_child_without_metadata(core):
    core.add((PROCESSES["DSBP-P-999999"], SKOS.broader, PARENT))
    assert any("1 not expected" in result for result in replay(core))


@pytest.mark.parametrize(("process", "field", "value"), [
    (GOVERNANCE, DCTERMS.source, PREVIEW),
    (ASSESSMENT, DCTERMS.source, STANDARD),
    (STANDARD, DS.accessDate, None),
])
def test_evidence_check_rejects_a_missing_criteria_source_or_metadata(core, process, field, value):
    core.remove((process, field, value))
    with pytest.raises(AssertionError):
        check_sources(core)


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
