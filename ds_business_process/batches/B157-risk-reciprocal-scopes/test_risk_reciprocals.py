"""Verify the linked responsibilities and preserved site history."""

from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESSES = Namespace("https://w3id.org/ds-bp/ontology/process/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PARENT = PROCESSES["DSBP-P-000711"]
SITE = PROCESSES["DSBP-P-000146"]
GOVERNANCE = PROCESSES["DSBP-P-000897"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))

LIVE_OUTPUT_PATHS = {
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
    return Graph().parse(LIVE_OUTPUT_PATHS["--out"])


def replay(graph):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(graph), regression / "queries", regression / "answers",
                                ["q89-enterprise-risk-governance", "q89b-risk-specialist-boundaries"])


def test_reciprocal_scopes_replay_and_history_is_preserved(core):
    assert replay(core) == []
    source = runpy.run_path(str(HERE.parent / "B151-enterprise-risk/build_candidate.py"))["build"]()[0]
    original, = source.objects(SITE, DCTERMS.provenance)
    assert set(core.objects(SITE, DCTERMS.provenance)) == {
        Literal(f"{original} {BUILDER['SUPERSESSION']}", lang="en"),
    }


def test_parent_cites_the_verified_risk_evidence(core):
    assert set(core.objects(PARENT, DCTERMS.source)) == BUILDER["reviewed_sources"](core)
    assert (BUILDER["STANDARD"], DCTERMS.description, Literal(BUILDER["STANDARD_ACCESS"], lang="en")) in core


@pytest.mark.parametrize(("notation", "phrase"), [
    ("DSBP-P-000711", "Environment, Health & Safety retains"),
    ("DSBP-P-000897", "uses the framework to coordinate local"),
    ("DSBP-P-000146", "Identify, assess, document and prioritize site-specific business risks"),
    ("DSBP-P-000146", "Enterprise Risk Management supplies the enterprise context"),
    ("DSBP-P-000678", "establishes the enterprise framework"),
    ("DSBP-P-000708", "retains responsibility"),
    ("DSBP-P-000785", "within the assigned authorities"),
])
def test_replay_rejects_a_broken_risk_boundary(core, notation, phrase):
    term = PROCESSES[notation]
    note, = (literal for literal in core.objects(term, SKOS.scopeNote) if phrase in str(literal))
    core.remove((term, SKOS.scopeNote, note))
    core.add((term, SKOS.scopeNote, Literal("Changed responsibility.", lang="en")))
    assert any("missing" in result for result in replay(core))


@pytest.mark.parametrize("failure", ["reparented", "wrong level", "additional parent", "deprecated parent"])
def test_specialist_replay_rejects_hierarchy_drift(core, failure):
    cyber = PROCESSES["DSBP-P-000785"]
    if failure == "reparented":
        core.set((cyber, SKOS.broader, PARENT))
    elif failure == "wrong level":
        core.set((cyber, DS.taxonomyLevel, Literal(1)))
    elif failure == "additional parent":
        core.add((cyber, SKOS.broader, PARENT))
    else:
        core.add((PROCESSES["DSBP-P-000708"], OWL.deprecated, Literal(True)))
    assert any("q89b" in finding for finding in replay(core))


@pytest.mark.parametrize("failure", ["wrong prior scope", "extra prior scope", "missing citation",
                                    "substituted citation", "wrong metadata"])
def test_patch_checks_preconditions_before_writing(failure):
    graph, _, approved, *_ = BUILDER["PRECEDING"]["build"]()
    if failure == "wrong prior scope":
        graph.set((PROCESSES["DSBP-P-000785"], SKOS.scopeNote, Literal("Unexpected scope.", lang="en")))
        reason = "previous risk text differs"
    elif failure == "extra prior scope":
        graph.add((PROCESSES["DSBP-P-000785"], SKOS.scopeNote, Literal("Unexpected scope.", lang="en")))
        reason = "previous risk text differs"
    elif failure in {"missing citation", "substituted citation"}:
        graph.remove((GOVERNANCE, DCTERMS.source, BUILDER["STANDARD"]))
        if failure == "substituted citation":
            graph.add((GOVERNANCE, DCTERMS.source, URIRef("https://example.org/substitute")))
        reason = "reviewed risk sources differ"
    else:
        graph.set((BUILDER["STANDARD"], DCTERMS.title, Literal("Different title", lang="en")))
        reason = "lacks its registered metadata"
    original = set(graph)
    with pytest.raises(ValueError, match=reason):
        BUILDER["apply"](graph, approved)
    assert set(graph) == original


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in LIVE_OUTPUT_PATHS.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    # The B157 Core and approvals are predecessor snapshots for B160.
    b157 = {
        "--out": "2ccd0a05960fc8e025dda44f2db3e1d79b56015157157fe00e312d2bb9fc1c84",
        "--approved-out": "92590b44f660f2561ada5ab295e8cb6f4f1a55218811c9e36e4576cd4f425ad7",
    }
    for flag, path in outputs.items():
        if flag in b157:
            assert sha256(path.read_bytes()).hexdigest() == b157[flag], path.name
        else:
            assert path.read_bytes() == LIVE_OUTPUT_PATHS[flag].read_bytes(), path.name
