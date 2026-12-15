"""Verify the synthetic evidence case and the boundaries of the Party profile."""

import json
import subprocess
from pathlib import Path

import pytest
from pyoxigraph import RdfFormat, Store
from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH, SKOS, XSD

from ds_business_process.validation.dsbp_checks import answer_rows, company_neutral, competency_questions, fixture_defects

PROJECT = Path(__file__).resolve().parents[2]
EX = Namespace("https://example.org/dsbp/nomination-receipt/")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
FIXTURE = Path(__file__).with_name("fixtures") / "nomination-and-receipt.ttl"
AUTHORITY = "q75a-nomination-authority"
RECEIPT = "q75b-nomination-receipt-evidence"


def answers(graph, name):
    return list(graph.query((PROJECT / "regression" / "queries" / f"{name}.rq").read_text()))


def delegated_rows_in_both_engines(graph, question):
    query = (PROJECT / "regression" / "queries" / f"{question}.rq").read_text()
    names, expected = answer_rows(graph, query)
    store = Store()
    store.load(graph.serialize(format="nt"), format=RdfFormat.N_TRIPLES)
    actual = [tuple(row[name].value if row[name] is not None else "" for name in names)
              for row in store.query(query)]
    assert sorted(actual) == sorted(expected)
    return [dict(zip(names, row, strict=True)) for row in actual if row[0] == str(EX.delegatedNomination)]


def party_vocabulary():
    return Graph().parse(PROJECT / "ontology" / "party" / "party.ttl")


def test_existing_party_shapes_accept_governed_participation():
    fixture = Graph().parse(FIXTURE)
    vocabulary = party_vocabulary()
    assert fixture_defects(fixture, vocabulary, str(EX)) == []
    assert company_neutral(fixture) == []
    graph = fixture + vocabulary
    shapes = Graph().parse(PROJECT / "ontology" / "party" / "party-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    graph.set((EX.shipperRole, DSBP.roleType, EX.agentRole))
    graph.add((EX.agentRole, RDF.type, SKOS.Concept))
    graph.add((EX.agentRole, SKOS.inScheme, DSBP["party-role"]))
    conforms, report, report_text = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert any(report.value(result, SH.focusNode) == EX.shipperRole and
               report.value(result, SH.resultPath) == DSBP.roleType and
               report.value(result, SH.value) == EX.agentRole
               for result in report.subjects(RDF.type, SH.ValidationResult)), report_text
    assert any((result, SH.sourceConstraintComponent, SH.InConstraintComponent) in report
               for result in report.subjects(SH.value, EX.agentRole)), report_text


@pytest.mark.parametrize(("statement", "message"), [
    ((EX.agentRole, SKOS.inScheme, DSBP["party-role"]), "governed concept scheme"),
    ((EX.agentRole, SKOS.topConceptOf, DSBP["party-role"]), "governed concept scheme"),
    ((EX.localScheme, SKOS.hasTopConcept, DSBP["party-role/carrier"]), "governed concept scheme"),
    ((BNode(), SKOS.broader, DSBP["party-role/carrier"]), "outside its local namespace"),
    ((BNode(), RDFS.subClassOf, DSBP.PartyRole), "declares schema"),
    ((EX.agentRole, OWL.equivalentClass, DSBP.PartyRole), "declares schema"),
    ((EX.agentRole, RDF.type, OWL.Class), "declares schema"),
    ((EX.agentRole, RDF.type, RDF.Property), "declares schema"),
    ((EX.agentRole, EX.policy, URIRef("http://w3id.org/ds-bp/ontology/PartyRole")), "Unpublished reference term"),
    ((EX.agentRole, EX.policy, Literal("1", datatype=DSBP.unknownType)), "Unpublished reference term"),
    ((EX.agentRole, URIRef("https://W3ID.ORG/ds-bp/ontology/roleType"), DSBP["party-role/carrier"]),
     "Unpublished reference term"),
    *[((EX.agentRole, predicate, DSBP["party-role/carrier"]), "governed concept scheme")
      for predicate in (SKOS.broader, SKOS.narrower, SKOS.broaderTransitive, SKOS.narrowerTransitive,
                        SKOS.broadMatch, SKOS.narrowMatch)],
    ((DSBP.PartyRole, SKOS.prefLabel, Literal("Company label")), "outside its local namespace"),
    ((EX.agentRole, EX.policy, URIRef("https://w3id.org/ds-bp/private/unknown")), "Unpublished reference term"),
])
def test_the_fixture_can_neither_extend_the_reference_nor_append_to_its_schemes(statement, message):
    graph = Graph().parse(FIXTURE)
    graph.add(statement)
    assert any(message in defect for defect in fixture_defects(graph, party_vocabulary(), str(EX)))


def test_fixture_checks_reference_subjects_even_in_its_own_namespace():
    statement = (EX.publishedRole, RDF.type, DSBP.PartyRole)
    assert any("outside its local namespace" in defect
               for defect in fixture_defects(Graph().add(statement), Graph().add(statement), str(EX)))


def test_fixture_cannot_use_a_predecessor_term_declared_in_working_core():
    old_header = URIRef("https://w3id.org/mpc/ontology/modules/core")
    # The working Core dropped the predecessor header in B268 (DSBP-DEC-0428), so read the last Core that declared it.
    core = Graph().parse(data=subprocess.check_output(
        ["git", "show", "29cc98174c48d9b41e47961b6c08174f2fc92129:ds_business_process/ontology/core/core.ttl"],
        cwd=PROJECT.parent), format="turtle")
    assert (old_header, None, None) in core
    for value in (old_header, Literal("1", datatype=old_header)):
        fixture = Graph().add((EX.agentRole, EX.policy, value))
        assert any("Unpublished reference term" in defect
                   for defect in fixture_defects(fixture, core, str(EX)))


def test_saved_answers_cover_the_observed_evidence():
    regression = PROJECT / "regression"
    cases = json.loads((regression / "cases.json").read_text())
    case = cases["nomination-receipt"]
    assert case["modules"] == ["party"] and case["queries"] == [AUTHORITY, RECEIPT]
    assert case["fixtures"] == [FIXTURE.relative_to(PROJECT).as_posix()]
    graph = Graph().parse(FIXTURE) + party_vocabulary()
    assert competency_questions(graph, regression / "queries", regression / "answers", case["queries"]) == []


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
    observed = answers(graph, AUTHORITY)
    assert len(observed) == 2
    rows = {row.nomination: row for row in observed}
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
    observed = answers(graph, RECEIPT)
    assert {row.nomination for row in observed} == {EX.delegatedNomination, EX.ownAccountNomination}
    assert all(row.acceptedBy is None for row in observed)
    delegated = [row for row in observed if row.nomination == EX.delegatedNomination]
    assert len(delegated) == 3
    assert {(row.custodian, int(row.quantity)) for row in delegated} == {(EX.operator, 1238)}

    graph.set((EX.adjustment, EX.forMovement, EX.otherMovement))
    rows = [row for row in answers(graph, RECEIPT) if row.nomination == EX.delegatedNomination]
    assert {row.document for row in rows} == {EX.deliveryTicket, EX.qualityCertificate}
    assert all(row.quantity is None for row in rows)
    assert {(row.document, row.issuer, row.signer) for row in rows} == {
        (EX.qualityCertificate, EX.operator, EX.inspector),
        (EX.deliveryTicket, None, EX.operator),
        (EX.deliveryTicket, None, EX.master),
    }


def test_all_required_parties_have_to_approve_before_submission():
    graph = Graph().parse(FIXTURE)
    graph.add((EX.appointment, EX.approvalRequiredFrom, EX.operator))
    assert all(row.appointment is None for row in answers(graph, AUTHORITY))

    evidence = EX.operatorApproval
    for statement in (
        (EX.appointment, EX.recordedApproval, evidence),
        (evidence, RDF.type, EX.AppointmentApproval),
        (evidence, EX.approvesAppointment, EX.appointment),
        (evidence, EX.approvedBy, EX.operator),
        (evidence, EX.approvedAt, instant("2026-06-10T10:00:01Z")),
    ):
        graph.add(statement)
    assert all(row.appointment is None for row in answers(graph, AUTHORITY))
    submission = instant("2026-06-10T10:00:00Z")
    graph.set((EX.appointment, EX.validFrom, submission))
    graph.set((evidence, EX.approvedAt, submission))
    rows = [row for row in answers(graph, AUTHORITY) if row.nomination == EX.delegatedNomination]
    assert len(rows) == 2
    assert {(row.appointment, row.approver, row.approval) for row in rows} == {
        (EX.appointment, EX.carrier, EX.carrierApproval),
        (EX.appointment, EX.operator, evidence),
    }


@pytest.mark.parametrize(("statement", "replace"), [
    ((EX.delegatedNomination, EX.declaredCapacity, EX.ownAccount), False),
    ((EX.delegatedNomination, EX.principal, EX.differentShipper), False),
    ((EX.delegatedNomination, EX.submittedAt, instant("2026-07-15T10:00:00Z")), False),
    ((EX.appointment, EX.validUntil, instant("2026-01-01T10:00:00Z")), False),
    ((EX.carrierApproval, EX.approvedAt, instant("2026-07-10T10:00:00Z")), False),
    ((EX.carrierApproval, EX.approvedAt, Literal("2026-06-10T10:00:00-05:00")), True),
    ((EX.carrierApproval, EX.approvedAt, instant("2026-06-03T10:00:00")), True),
    ((EX.delegatedNomination, EX.submittedAt, instant("2026-06-10T10:00:00")), True),
    ((EX.appointment, EX.validFrom, instant("2026-06-01T00:00:00")), True),
    ((EX.appointment, EX.validUntil, instant("2026-07-01T00:00:00")), True),
])
def test_conflicting_fields_and_unzoned_times_leave_authority_unresolved(statement, replace):
    graph = Graph().parse(FIXTURE)
    if replace:
        graph.set(statement)
    else:
        graph.add(statement)
    rows = answers(graph, AUTHORITY)
    assert {row.nomination for row in rows} == {EX.delegatedNomination, EX.ownAccountNomination}
    assert all(row.appointment is None and row.approval is None for row in rows)
    assert all(row.principal is None for row in rows if row.capacity == EX.ownAccount)


def test_role_and_agreement_do_not_supply_authority():
    graph = Graph().parse(FIXTURE)
    graph.remove((EX.appointment, RDF.type, EX.Appointment))
    for statement in (
        (EX.agent, DSBP.plays, EX.agentShipperRole),
        (EX.agentShipperRole, RDF.type, DSBP.PartyRole),
        (EX.agentShipperRole, DSBP.roleType, DSBP["party-role/throughput-holder"]),
        (EX.agentShipperRole, DSBP.worksUnderAgreement, EX.contract),
    ):
        graph.add(statement)
    rows = answers(graph, AUTHORITY)
    assert len(rows) == 2
    assert all(row.appointment is None for row in rows)


def test_acceptance_without_receipt_leaves_quantity_unresolved():
    graph = Graph().parse(FIXTURE)
    graph.remove((EX.receipt, EX.fulfillsNomination, EX.delegatedNomination))
    rows = [row for row in answers(graph, RECEIPT) if row.nomination == EX.delegatedNomination]
    row, = rows
    assert row.acceptedBy == EX.carrier
    assert row.receipt is None and row.custodian is None and row.quantity is None


def test_nomination_acceptance_and_ticket_signing_require_separate_explicit_records():
    graph = Graph().parse(FIXTURE)
    graph.set((EX.carrierAcceptance, EX.acceptsNomination, EX.ownAccountNomination))
    graph.remove((EX.deliveryTicket, EX.signedBy, EX.operator))
    rows = [row for row in answers(graph, RECEIPT) if row.nomination == EX.delegatedNomination]
    assert len(rows) == 2 and all(row.acceptedBy is None for row in rows)
    assert {(row.document, row.signer) for row in rows} == {
        (EX.deliveryTicket, EX.master), (EX.qualityCertificate, EX.inspector),
    }


@pytest.mark.parametrize("statement", [
    (EX.adjustment, EX.revisesMeasurement, EX.adjustment),
    (EX.receipt, EX.currentMeasurement, EX.meterReading),
    (EX.meterReading, EX.revisesMeasurement, EX.adjustment),
])
def test_invalid_current_measurement_hides_quantity_only(statement):
    graph = Graph().parse(FIXTURE)
    graph.set(statement)
    rows = [row for row in answers(graph, RECEIPT) if row.nomination == EX.delegatedNomination]
    assert len(rows) == 3
    assert all(row.acceptedBy == EX.carrier and row.custodian == EX.operator for row in rows)
    assert all(row.measurement is None and row.quantity is None and row.priorMeasurement is None for row in rows)
    assert {row.signer for row in rows} == {EX.operator, EX.master, EX.inspector}


@pytest.mark.parametrize("changes", [
    [(EX.meterReading, EX.revisesMeasurement, EX.meterReading)],
    [(EX.meterReading, EX.forMovement, EX.otherMovement)],
    [(EX.adjustment, EX.forMovement, EX.otherMovement)],
    [(EX.adjustment, EX.quantity, Literal(1239))],
    [(EX.adjustment, EX.unit, EX.gallon)],
    [(EX.meterReading, EX.revisesMeasurement, EX.untypedPredecessor)],
    [(EX.receipt, EX.receivedMovement, EX.otherMovement)],
    [(EX.receipt, EX.currentMeasurement, EX.meterReading)],
])
def test_receipt_with_invalid_measurement_keeps_supported_roles_in_both_engines(changes):
    graph = Graph().parse(FIXTURE)
    for triple in changes:
        graph.add(triple)
    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert len(rows) == 3
    assert all(row["acceptedBy"] == str(EX.carrier) and row["custodian"] == str(EX.operator) for row in rows)
    assert {row["signer"] for row in rows} == {str(EX.operator), str(EX.master), str(EX.inspector)}
    assert all(row["measurement"] == row["quantity"] == row["priorMeasurement"] == "" for row in rows)


def test_only_evidenced_supersession_for_the_same_movement_suppresses_quantity():
    graph = Graph().parse(FIXTURE)
    for triple in (
        (EX.intermediate, RDF.type, EX.Measurement),
        (EX.intermediate, EX.forMovement, EX.movement),
        (EX.intermediate, EX.revisesMeasurement, EX.adjustment),
        (EX.later, RDF.type, EX.Measurement),
        (EX.later, EX.forMovement, EX.movement),
        (EX.later, EX.revisesMeasurement, EX.intermediate),
    ):
        graph.add(triple)

    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert {row["quantity"] for row in rows} == {"1238"}
    graph.add((EX.later, EX.evidence, EX.laterDocument))
    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert {row["quantity"] for row in rows} == {""}
    assert {row["custodian"] for row in rows} == {str(EX.operator)}

    graph.set((EX.later, EX.forMovement, EX.otherMovement))
    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert {row["quantity"] for row in rows} == {"1238"}


@pytest.mark.parametrize(("subject", "predicate", "value", "column"), [
    (EX.carrierAcceptance, EX.acceptedBy, EX.operator, "acceptedBy"),
    (EX.carrierAcceptance, EX.acceptsNomination, EX.ownAccountNomination, "acceptedBy"),
    (EX.receipt, EX.atPoint, EX.otherPoint, "point"),
    (EX.receipt, EX.receivingCustodian, EX.otherCustodian, "custodian"),
])
@pytest.mark.parametrize("conflict", [False, True])
def test_other_receipt_evidence_survives_a_missing_or_conflicting_field(subject, predicate, value, column, conflict):
    graph = Graph().parse(FIXTURE)
    if conflict:
        graph.add((subject, predicate, value))
    else:
        graph.remove((subject, predicate, None))
    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert len(rows) == 3
    assert all(row[column] == "" and row["quantity"] == "1238" for row in rows)
    assert {row["signer"] for row in rows} == {str(EX.operator), str(EX.master), str(EX.inspector)}


def test_ambiguous_nomination_link_never_assigns_the_receipt():
    graph = Graph().parse(FIXTURE)
    graph.add((EX.receipt, EX.fulfillsNomination, EX.ownAccountNomination))
    row, = delegated_rows_in_both_engines(graph, RECEIPT)
    assert row["acceptedBy"] == str(EX.carrier)
    assert row["receipt"] == row["custodian"] == row["quantity"] == row["signer"] == ""
    assert all(record.receipt is None for record in answers(graph, RECEIPT))


def test_multiple_acceptance_records_leave_acceptance_unresolved():
    graph = Graph().parse(FIXTURE)
    other = EX.otherAcceptance
    graph.add((EX.delegatedNomination, EX.acceptance, other))
    graph.add((other, RDF.type, EX.NominationAcceptance))
    graph.add((other, EX.acceptsNomination, EX.delegatedNomination))
    graph.add((other, EX.acceptedBy, EX.operator))
    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert len(rows) == 3
    assert {row["acceptedBy"] for row in rows} == {""}
    assert {row["quantity"] for row in rows} == {"1238"}


@pytest.mark.parametrize("field", [EX.receivedMovement, EX.currentMeasurement])
def test_quantity_requires_explicit_movement_and_current_pointer(field):
    graph = Graph().parse(FIXTURE)
    graph.remove((EX.receipt, field, None))
    rows = delegated_rows_in_both_engines(graph, RECEIPT)
    assert len(rows) == 3
    assert {row["custodian"] for row in rows} == {str(EX.operator)}
    assert {row["quantity"] for row in rows} == {""}
    assert {row["signer"] for row in rows} == {str(EX.operator), str(EX.master), str(EX.inspector)}


@pytest.mark.parametrize(("field", "value"), [
    (EX.declaredCapacity, EX.ownAccount),
    (EX.principal, EX.otherShipper),
])
def test_principal_is_unresolved_when_capacity_or_principal_conflicts(field, value):
    graph = Graph().parse(FIXTURE)
    graph.add((EX.delegatedNomination, field, value))
    rows = delegated_rows_in_both_engines(graph, AUTHORITY)
    assert rows
    assert all(row["principal"] == row["appointment"] == row["approver"] == row["approval"] == "" for row in rows)


@pytest.mark.parametrize(("field", "conflict", "replace"), [
    (EX.approvedAt, instant("2026-06-10T09:00:00Z"), False),
    (EX.approvedAt, instant("2026-06-10T05:00:00"), True),
    (EX.approvedBy, EX.otherApprover, False),
    (EX.approvesAppointment, EX.otherAppointment, False),
])
def test_first_approval_cannot_cover_a_defect_in_a_second_required_approval(field, conflict, replace):
    graph = Graph().parse(FIXTURE)
    for triple in (
        (EX.appointment, EX.approvalRequiredFrom, EX.operator),
        (EX.appointment, EX.recordedApproval, EX.operatorApproval),
        (EX.operatorApproval, RDF.type, EX.AppointmentApproval),
        (EX.operatorApproval, EX.approvesAppointment, EX.appointment),
        (EX.operatorApproval, EX.approvedBy, EX.operator),
        (EX.operatorApproval, EX.approvedAt, instant("2026-06-10T05:00:00-05:00")),
    ):
        graph.add(triple)
    rows = delegated_rows_in_both_engines(graph, AUTHORITY)
    assert {row["approval"] for row in rows} == {str(EX.carrierApproval), str(EX.operatorApproval)}
    if replace:
        graph.set((EX.operatorApproval, field, conflict))
    else:
        graph.add((EX.operatorApproval, field, conflict))
    row, = delegated_rows_in_both_engines(graph, AUTHORITY)
    assert row["approval"] == row["approver"] == row["appointment"] == ""


def test_only_explicitly_permitted_actions_authorize():
    graph = Graph().parse(FIXTURE)
    graph.add((EX.appointment, EX.permittedAction, EX.amend))
    for action in (EX.submit, EX.amend, EX.cancel):
        graph.set((EX.delegatedNomination, EX.action, action))
        row, = delegated_rows_in_both_engines(graph, AUTHORITY)
        assert row["action"] == str(action)
        expected = "" if action == EX.cancel else str(EX.appointment)
        assert row["appointment"] == expected


@pytest.mark.parametrize(("timestamp", "allowed"), [
    ("2026-06-10T05:00:00-05:00", True),
    ("2026-06-10T05:00:01-05:00", False),
])
def test_approval_deadline_compares_zoned_instants(timestamp, allowed):
    graph = Graph().parse(FIXTURE)
    graph.set((EX.carrierApproval, EX.approvedAt, instant(timestamp)))
    row, = delegated_rows_in_both_engines(graph, AUTHORITY)
    assert row["approval"] == (str(EX.carrierApproval) if allowed else "")
