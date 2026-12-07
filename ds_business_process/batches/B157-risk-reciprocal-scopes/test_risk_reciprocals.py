"""Verify the linked responsibilities and preserved site history."""

from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESSES = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = PROCESSES["DSBP-P-000711"]
SITE = PROCESSES["DSBP-P-000146"]
GOVERNANCE = PROCESSES["DSBP-P-000897"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))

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


def replay(graph):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(graph), regression / "queries", regression / "answers",
                                ["q89-enterprise-risk-governance", "q89b-risk-specialist-boundaries"])


def test_reciprocal_scopes_replay_and_history_is_preserved(core):
    assert replay(core) == []
    source = runpy.run_path(str(HERE.parent / "B151-enterprise-risk/build_candidate.py"))["build"]()[0]
    assert set(core.objects(SITE, DCTERMS.provenance)) == set(source.objects(SITE, DCTERMS.provenance))
    assert (SITE, SKOS.changeNote, Literal(BUILDER["SUPERSESSION"], lang="en")) in core


def test_parent_cites_the_verified_risk_evidence(core):
    sources = set(core.objects(PARENT, DCTERMS.source))
    assert sources == set(core.objects(GOVERNANCE, DCTERMS.source))
    assert len(sources) == 5
    assert BUILDER["STANDARD"] in sources
    for source in sources - {BUILDER["STANDARD"]}:
        if str(source).startswith("https://www.sec.gov/"):
            assert core.value(source, DCTERMS.issued, any=False)
        else:
            assert "hosted by the Slovenian Institute for Standardization" in str(
                core.value(source, DCTERMS.hasVersion, any=False)
            )


@pytest.mark.parametrize(("notation", "phrase"), [
    ("DSBP-P-000711", "Environment, Health & Safety retains"),
    ("DSBP-P-000897", "uses the framework to coordinate local"),
    ("DSBP-P-000146", "Enterprise Risk Management supplies the enterprise context"),
    ("DSBP-P-000678", "establishes the enterprise framework"),
    ("DSBP-P-000708", "retains responsibility"),
    ("DSBP-P-000785", "within the assigned authorities"),
])
def test_replay_rejects_a_broken_risk_boundary(core, notation, phrase):
    term = PROCESSES[notation]
    note, = (literal for literal in core.objects(term, SKOS.scopeNote) if phrase in str(literal))
    core.remove((term, SKOS.scopeNote, note))
    assert any("missing" in result for result in replay(core))


@pytest.mark.parametrize("failure", ["wrong prior scope", "missing citation"])
def test_patch_checks_preconditions_before_writing(failure):
    graph, _, approved, *_ = BUILDER["PRECEDING"]["build"]()
    if failure == "wrong prior scope":
        graph.set((PROCESSES["DSBP-P-000785"], SKOS.scopeNote, Literal("Unexpected scope.", lang="en")))
        reason = "previous risk text differs"
    else:
        graph.remove((GOVERNANCE, DCTERMS.source, BUILDER["STANDARD"]))
        reason = "reviewed risk sources differ"
    original = set(graph)
    with pytest.raises(ValueError, match=reason):
        BUILDER["apply"](graph, approved)
    assert set(graph) == original


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
