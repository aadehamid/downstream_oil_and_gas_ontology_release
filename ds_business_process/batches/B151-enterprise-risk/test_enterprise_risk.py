"""Check the enterprise-to-site risk boundary."""

from pathlib import Path
import runpy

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

@pytest.fixture
def working_core():
    return Graph().parse(PROJECT / "ontology/core/core.ttl")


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
    assert any("2 missing" in result for result in replay(working_core))


def test_replay_refuses_transfer_of_domain_controls_to_enterprise(working_core):
    owned = "Site and specialist risk owners retain treatment and controls."
    scope, = [note for note in working_core.objects(ASSESSMENT, SKOS.scopeNote) if owned in str(note)]
    changed = str(scope).replace(owned, "Enterprise Risk Management takes over treatment and specialist controls.")
    working_core.remove((ASSESSMENT, SKOS.scopeNote, scope))
    working_core.add((ASSESSMENT, SKOS.scopeNote, Literal(changed, lang=scope.language)))
    assert any("1 missing" in result for result in replay(working_core))


@pytest.mark.parametrize("process", [RISK, SITE, GOVERNANCE, ASSESSMENT])
def test_replay_checks_retired_nodes(working_core, process):
    working_core.set((process, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)))
    assert replay(working_core)
