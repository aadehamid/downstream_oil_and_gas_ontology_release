"""Check the enterprise-to-site risk boundary and exact Core reproduction."""

from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESSES = Namespace("https://w3id.org/ds-bp/ontology/process/")
RISK = PROCESSES["DSBP-P-000711"]
SITE = PROCESSES["DSBP-P-000146"]
GOVERNANCE = PROCESSES["DSBP-P-000897"]
ASSESSMENT = PROCESSES["DSBP-P-000898"]
AVAILABLE_SOURCES = {
    "Marathon Petroleum Corporation",
    "Valero Energy Corporation",
    "Phillips 66",
}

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
def working_core():
    return Graph().parse(RELEASE_FILES["--out"])


def replay(graph):
    stage = HERE.parent / "B70-core-release-shapes/stage_core.py"
    prepare_core = runpy.run_path(str(stage))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare_core(graph), regression / "queries", regression / "answers",
                                ["q89-enterprise-risk-governance"])


def test_risk_governance_assessment_and_site_coordination(working_core):
    assert set(working_core.subjects(SKOS.broader, RISK)) == {SITE, GOVERNANCE, ASSESSMENT}
    for process in (GOVERNANCE, ASSESSMENT):
        sources = set(working_core.objects(process, DCTERMS.source))
        assert AVAILABLE_SOURCES <= {str(working_core.value(source, DCTERMS.publisher, any=False)) for source in sources}
        for source in sources:
            assert (source, RDF.type, DCTERMS.BibliographicResource) in working_core
            for prop in (DCTERMS.title, DCTERMS.hasVersion):
                assert working_core.value(source, prop, any=False)
    assert replay(working_core) == []


def test_replay_refuses_removing_site_coordination(working_core):
    working_core.set((SITE, SKOS.broader, GOVERNANCE))
    assert any("1 missing" in result for result in replay(working_core))


def test_replay_refuses_transfer_of_domain_controls_to_enterprise(working_core):
    scope = str(working_core.value(ASSESSMENT, SKOS.scopeNote, any=False))
    owned = "Site and specialist risk owners retain treatment and controls."
    assert owned in scope
    changed = scope.replace(owned, "Enterprise Risk Management takes over treatment and specialist controls.")
    working_core.set((ASSESSMENT, SKOS.scopeNote, Literal(changed, lang="en")))
    assert any("1 missing" in result for result in replay(working_core))


@pytest.mark.parametrize("process", [RISK, SITE, GOVERNANCE, ASSESSMENT])
def test_replay_checks_retired_nodes(working_core, process):
    working_core.set((process, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)))
    assert replay(working_core)


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
