"""Validate deployment runs against the same neutral Core used for package assembly."""

import importlib.util
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, SH, SKOS, XSD


PROJECT = Path(__file__).resolve().parents[2]
PROFILE = PROJECT / "profiles/process-run"
CORE_STAGE = PROJECT / "batches/B70-core-release-shapes/stage_core.py"
STAGE_SPEC = importlib.util.spec_from_file_location("process_run_core_stage", CORE_STAGE)
core_stage = importlib.util.module_from_spec(STAGE_SPEC)
STAGE_SPEC.loader.exec_module(core_stage)
EX = Namespace("https://example.org/process-run/")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
SHAPES = Namespace("https://w3id.org/ds-bp/profiles/process-run/shapes/")
RUN = EX["authorization-run"]
ASSOCIATION = EX["authorization-association"]
PLAN = EX["authorization-plan"]
PROCESS = DSBP["process/DSBP-P-000428"]


@pytest.fixture(scope="module")
def core():
    return core_stage.prepare_core(Graph().parse(PROJECT / "ontology/core/core.ttl"))


@pytest.fixture
def profile(monkeypatch):
    monkeypatch.syspath_prepend(str(PROJECT / "batches/B72-release-package-inputs"))
    import check_process_runs
    return check_process_runs, Graph().parse(PROFILE / "run-shapes.ttl"), Graph().parse(PROFILE / "example-run.ttl")


def test_selected_run_conforms_and_core_has_no_runs(core, profile):
    checker, shapes, deployment = profile
    assert not list(core.subjects(RDF.type, PROV.Activity))
    for evidence in (None, PROV.agent, PROV.endedAtTime):
        if evidence:
            deployment.remove((None, evidence, None))
        ok, _, report = validate(checker.validation_graph(core, deployment), shacl_graph=shapes, inference="none")
        assert ok, report


@pytest.mark.parametrize(("target", "predicate", "replacement"), [
    (RUN, PROV.startedAtTime, None),
    (RUN, PROV.startedAtTime, Literal("2026-12-03", datatype=XSD.date)),
    (RUN, PROV.endedAtTime, Literal("2026-12-03", datatype=XSD.date)),
    (RUN, PROV.qualifiedAssociation, None),
    (RUN, PROV.qualifiedAssociation, EX["extra-association"]),
    (ASSOCIATION, RDF.type, None),
    (ASSOCIATION, PROV.hadPlan, PROCESS),
    (ASSOCIATION, PROV.hadPlan, EX["extra-plan"]),
    (ASSOCIATION, PROV.agent, Literal("operator")),
    (PLAN, DCTERMS.subject, None),
    (PLAN, DCTERMS.subject, EX["unregistered-process"]),
    (PLAN, DCTERMS.subject, DSBP["process/DSBP-P-000106"]),
])
def test_invalid_run_does_not_conform(core, profile, target, predicate, replacement):
    checker, shapes, deployment = profile
    if replacement is None or predicate in (PROV.startedAtTime, PROV.endedAtTime, PROV.agent) or replacement == PROCESS:
        deployment.remove((target, predicate, None))
    if replacement is not None:
        deployment.add((target, predicate, replacement))
    ok, report, _ = validate(checker.validation_graph(core, deployment), shacl_graph=shapes, inference="none")
    assert not ok
    assert (None, SH.focusNode, RUN) in report


@pytest.mark.parametrize("kind", ["capability", "structural-anchor", "deprecated"])
def test_core_subject_has_to_be_an_active_process(core, profile, kind):
    checker, shapes, deployment = profile
    reference = core + Graph()
    if kind == "deprecated":
        reference.add((PROCESS, OWL.deprecated, Literal(True)))
    else:
        reference.set((PROCESS, DSBP.conceptKind, DSBP[f"concept-kind/{kind}"]))
    ok, report, _ = validate(checker.validation_graph(reference, deployment), shacl_graph=shapes, inference="none")
    assert not ok
    assert (None, SH.focusNode, RUN) in report


@pytest.mark.parametrize("statement", [
    (PROCESS, RDF.type, PROV.Activity),
    (DSBP["process/invented"], RDF.type, SKOS.Concept),
    (EX["invented-process"], SKOS.inScheme, URIRef(f"{DSBP}modules/core")),
])
def test_deployment_cannot_change_or_supply_its_own_core_processes(core, profile, statement):
    checker, _, deployment = profile
    deployment.add(statement)
    with pytest.raises(ValueError, match="deployment graph asserts facts about Core"):
        checker.validation_graph(core, deployment)


def test_core_process_cannot_be_typed_as_a_run(core, profile):
    _, shapes, _ = profile
    reference = core + Graph()
    reference.add((PROCESS, RDF.type, PROV.Activity))
    ok, report, _ = validate(reference, shacl_graph=shapes, inference="none")
    assert not ok
    assert (None, SH.focusNode, PROCESS) in report
    assert (None, SH.sourceShape, SHAPES.ProcessRun) in report


def test_empty_deployment_does_not_pass_vacuously(core, profile):
    checker, _, _ = profile
    with pytest.raises(ValueError, match="no explicitly typed process-run activity"):
        checker.validation_graph(core, Graph())
