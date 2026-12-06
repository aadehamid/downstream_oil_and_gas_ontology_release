"""Verify the synthetic evidence case and the boundaries of the Party profile."""

from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import XSD

PROJECT = Path(__file__).resolve().parents[2]
EX = Namespace("https://example.org/dsbp/nomination-receipt/")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
FIXTURE = Path(__file__).with_name("fixtures") / "nomination-and-receipt.ttl"
AUTHORITY = "q75a-nomination-authority"
RECEIPT = "q75b-nomination-receipt-evidence"


def answers(graph, name):
    return list(graph.query((PROJECT / "regression" / "queries" / f"{name}.rq").read_text()))


def test_existing_party_shapes_accept_governed_participation():
    party = PROJECT / "ontology" / "party"
    fixture = Graph().parse(FIXTURE)
    vocabulary = Graph().parse(party / "party.ttl")
    published_terms = set(vocabulary.subjects())
    used_terms = {term for triple in fixture for term in triple if str(term).startswith(str(DSBP))}
    assert used_terms <= published_terms
    graph = fixture + vocabulary
    shapes = Graph().parse(party / "party-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    graph.set((EX.shipperRole, DSBP.roleType, EX.agentRole))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "agentRole" in report
    assert "roleType" in report


def test_saved_answers_cover_the_observed_evidence():
    from ds_business_process.validation.dsbp_checks import competency_questions

    regression = PROJECT / "regression"
    assert competency_questions(
        Graph().parse(FIXTURE), regression / "queries", regression / "answers", [AUTHORITY, RECEIPT]
    ) == []


def instant(text):
    return Literal(text, datatype=XSD.dateTime)


@pytest.mark.parametrize(("subject", "predicate", "replacement"), [
    (EX.delegatedNomination, EX.submittedBy, EX.differentAgent),
    (EX.delegatedNomination, EX.principal, EX.differentShipper),
    (EX.delegatedNomination, EX.principal, None),
    (EX.delegatedNomination, EX.forContract, EX.ownContract),
    (EX.delegatedNomination, EX.action, EX.amend),
    (EX.delegatedNomination, EX.submittedAt, instant("2026-05-31T23:59:59Z")),
    (EX.delegatedNomination, EX.submittedAt, instant("2026-07-01T00:00:00Z")),
    (EX.delegatedNomination, EX.declaredCapacity, EX.ownAccount),
    (EX.appointment, EX.recordedApproval, None),
    (EX.carrierApproval, EX.approvedBy, EX.operator),
    (EX.carrierApproval, EX.approvesAppointment, EX.otherAppointment),
    (EX.carrierApproval, EX.approvedAt, instant("2026-06-10T10:00:01Z")),
])
def test_authority_requires_each_element_of_the_record(subject, predicate, replacement):
    graph = Graph().parse(FIXTURE)
    graph.remove((subject, predicate, None))
    if replacement is not None:
        graph.add((subject, predicate, replacement))
    rows = {row.nomination: row for row in answers(graph, AUTHORITY)}
    assert set(rows) == {EX.delegatedNomination, EX.ownAccountNomination}
    submitter = replacement if predicate == EX.submittedBy else EX.agent
    assert rows[EX.delegatedNomination].submitter == submitter
    if predicate == EX.declaredCapacity:
        assert rows[EX.delegatedNomination].principal is None
    assert all(row.appointment is None and row.approval is None and row.approver is None
               for row in rows.values())


def test_acceptance_is_distinct_from_receipt_and_signatures():
    graph = Graph().parse(FIXTURE)
    graph.remove((EX.delegatedNomination, EX.acceptance, None))
    for row in answers(graph, RECEIPT):
        assert row.acceptedBy is None
        if row.nomination == EX.delegatedNomination:
            assert row.custodian == EX.operator
            assert row.quantity.toPython() == 1238

    graph.set((EX.adjustment, EX.forMovement, EX.otherMovement))
    rows = [row for row in answers(graph, RECEIPT) if row.nomination == EX.delegatedNomination]
    assert {row.document for row in rows} == {EX.deliveryTicket, EX.qualityCertificate}
    assert all(row.quantity is None for row in rows)
    assert {(row.document, row.issuer, row.signer) for row in rows} == {
        (EX.qualityCertificate, EX.operator, EX.inspector),
        (EX.deliveryTicket, None, EX.operator),
        (EX.deliveryTicket, None, EX.master),
    }
