"""Cover deployment role creation, assignment evidence and recovery."""

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, ORG, RDF, SKOS

from ds_business_process.intake import compare_process_responsibility, process_responsibility
from ds_business_process.intake.build_picklists import ANCHOR, DS

LOCAL = Namespace("https://deployment.example/")
PROCESS = DS["process/DSBP-P-000217"]
CONSULTED = DS["raci-level/consulted"]


@pytest.fixture
def deployment_inputs():
    reference = Graph()
    reference.add((PROCESS, RDF.type, SKOS.Concept))
    reference.add((PROCESS, DS.taxonomyLevel, Literal(4)))
    reference.add((PROCESS, SKOS.notation, Literal("DSBP-P-000217")))
    reference.add((PROCESS, SKOS.prefLabel, Literal("Sample work", lang="en")))
    reference.add((CONSULTED, SKOS.inScheme, DS.RaciLevel))
    graph = Graph()
    graph.add((LOCAL.policy, RDF.type, DCTERMS.BibliographicResource))
    return reference, graph


def request():
    return {"form": "process-map-request", "answers": {
        "P1": ["Sample coordinator", "Sample work"], "P2": ["@role"], "P5": ["@new-roles"],
        "P5.detail": "Sample coordinator: Coordinates the example work.",
        "P6": ["DSBP-P-000217, Sample coordinator, consulted"], "P7": [str(LOCAL.policy)],
    }}


def test_stages_and_recovers_role_and_assignment(deployment_inputs):
    reference, before = deployment_inputs
    graph = process_responsibility.proposal(reference, before, str(LOCAL), request())
    role = LOCAL["role/sample-coordinator"]
    assignment, = list(graph.subjects(RDF.type, DS.ResponsibilityAssignment))
    assert set(graph.predicate_objects(assignment)) == {
        (RDF.type, DS.ResponsibilityAssignment), (DS.forProcess, PROCESS), (DS.assignedRole, role),
        (DS.raciLevel, CONSULTED), (DCTERMS.source, LOCAL.policy),
    }
    assert (role, RDF.type, ORG.Role) in graph
    assert (role, DCTERMS.source, LOCAL.policy) in graph
    after = Graph().parse(data=(before + graph).serialize(format="turtle"), format="turtle")
    result = compare_process_responsibility.recover(reference, before, after, str(LOCAL))
    assert result["roles"] == [str(role)]
    assert result["assignments"] == [str(assignment)]
    assert isomorphic(graph, process_responsibility.proposal(reference, before, str(LOCAL), result))
    after.add((LOCAL.policy, DCTERMS.title, Literal("Unreviewed note")))
    with pytest.raises(ValueError, match="differ outside"):
        compare_process_responsibility.recover(reference, before, after, str(LOCAL))


def test_rejects_duplicate_assignment_and_new_core_request(deployment_inputs):
    reference, before = deployment_inputs
    intake = request()
    rows = intake["answers"]["P6"]
    rows.extend(rows[:])
    with pytest.raises(ValueError, match="assignment already exists"):
        process_responsibility.proposal(reference, before, str(LOCAL), intake)
    intake["answers"]["P2"] = ["@role", str(PROCESS)]
    with pytest.raises(ValueError, match="Approve the Core"):
        process_responsibility.proposal(reference, before, str(LOCAL), intake)


def test_assignment_needs_live_core_target_and_registered_evidence(deployment_inputs):
    reference, before = deployment_inputs
    intake = request()
    reference.add((PROCESS, DS.conceptKind, ANCHOR))
    with pytest.raises(ValueError, match="live operational process"):
        process_responsibility.proposal(reference, before, str(LOCAL), intake)
    reference.remove((PROCESS, DS.conceptKind, ANCHOR))
    intake["answers"]["P7"] = [str(LOCAL.unknown)]
    with pytest.raises(ValueError, match="BibliographicResource"):
        process_responsibility.proposal(reference, before, str(LOCAL), intake)
