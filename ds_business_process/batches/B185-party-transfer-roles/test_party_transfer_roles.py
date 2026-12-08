"""Verify the transfer role replay and its contrasting transaction scenarios."""

import json
from pathlib import Path
import runpy

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = PROJECT / "ontology/party"
LOGICAL = PROJECT / "ontology/logical-model"
REGRESSION = PROJECT / "regression"
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
ROLE = Namespace(f"{DSBP}party-role/")
PARTY_EXAMPLE = Namespace("https://example.org/dsbp/party/")
MODEL_EXAMPLE = Namespace("https://example.org/rfs-transfer-fixture/")
CFR = URIRef("https://www.govinfo.gov/content/pkg/CFR-2025-title40-vol19/pdf/CFR-2025-title40-vol19-sec80-1453.pdf")


def test_party_replay_and_source_scope():
    outputs, paths = predecessor_outputs("party")
    rebuilt = replay("party", outputs, paths)
    assert all((PROJECT / path).read_bytes() == data for path, data in rebuilt.items())
    earlier = replay("party", outputs, paths, through="B180-party-identity-details")
    module = paths["module"].relative_to(PROJECT)
    original = Graph().parse(data=earlier[module], format="turtle")
    current = Graph().parse(data=rebuilt[module], format="turtle")

    transfer = DSBP["transaction-kind/transfer"]
    redefined = {transfer, DSBP.PartyTransactionAssociation}
    assert set(original - current) == {(term, SKOS.definition, original.value(term, SKOS.definition, any=False))
                                       for term in redefined}
    changed = set(redefined) | {ROLE.transferor, ROLE.transferee, DSBP["party-role"], CFR}
    assert {term for term, _, _ in current - original} == changed
    for term in redefined | {ROLE.transferor, ROLE.transferee}:
        assert CFR in current.objects(term, DCTERMS.source)
        require_public_bibliography(current, CFR)


def test_transfer_roles_distinguish_the_consignment(monkeypatch):
    replay_file = PROJECT / "batches/B72-release-package-inputs/replay_questions.py"
    monkeypatch.syspath_prepend(str(replay_file.parent))
    questions = runpy.run_path(str(replay_file))
    case = json.loads((REGRESSION / "cases.json").read_text())["transfer-party-roles"]
    modules = {"core": Graph().parse(PROJECT / "ontology/core/core.ttl"),
               "party": Graph().parse(PARTY / "party.ttl")}
    shapes = {"party": Graph().parse(PARTY / "party-shapes.ttl")}
    name, = case["queries"]

    assert questions["case_findings"](case, modules, REGRESSION, shapes=shapes) == []
    graph = questions["checked_graph"](case, modules, shapes)
    assert set(graph.objects(PARTY_EXAMPLE.otherConsignment, DSBP.transactionKind)) == {
        DSBP["transaction-kind/ticket-bol"],
    }
    assert set(graph.subjects(DSBP.participatesIn, PARTY_EXAMPLE.otherConsignment)) == {
        PARTY_EXAMPLE.terminalCarrierContractRole, PARTY_EXAMPLE.plantDeliveryRole,
    }
    assert not set(graph.objects(PARTY_EXAMPLE.plantDelivery, DSBP.forAccount))
    graph.set((PARTY_EXAMPLE.terminalTransferRole, DSBP.roleType, ROLE.consignor))
    assert validate(graph, shacl_graph=shapes["party"], inference="none")[0]
    query = (REGRESSION / "queries" / f"{name}.rq").read_text()
    assert answer_rows(graph, query)[1] == [
        ("EX-TRANSFER-PLANT", str(ROLE.transferee),
         str(PARTY_EXAMPLE.renewableProducer), str(PARTY_EXAMPLE.plantTransferRole)),
    ]


def test_transfer_title_and_facility_triggers_are_separate(monkeypatch):
    replay_file = PROJECT / "batches/B72-release-package-inputs/replay_questions.py"
    monkeypatch.syspath_prepend(str(replay_file.parent))
    questions = runpy.run_path(str(replay_file))
    case = json.loads((REGRESSION / "cases.json").read_text())["transfer-evidence"]
    modules = {"logical-model": Graph().parse(LOGICAL / "logical-model.ttl")}
    shapes = {"logical-model": Graph().parse(LOGICAL / "logical-model-shapes.ttl")}
    name, = case["queries"]
    query = (REGRESSION / "queries" / f"{name}.rq").read_text()

    assert questions["case_findings"](case, modules, REGRESSION, shapes=shapes) == []
    graph = questions["checked_graph"](case, modules, shapes)
    plant = str(MODEL_EXAMPLE.plantDelivery)

    def plant_facts():
        return {(title, custody, trigger) for transfer, *_, title, custody, trigger in answer_rows(graph, query)[1]
                if transfer == plant}

    assert plant_facts() == {("false", "true", "f1-transfer"), ("false", "true", "f2-facility")}
    graph.remove((MODEL_EXAMPLE.plantDelivery, MODEL_EXAMPLE.titlePassed, Literal(False)))
    assert plant_facts() == {("", "true", "f1-transfer"), ("", "true", "f2-facility")}
    graph.set((MODEL_EXAMPLE.plantDelivery, MODEL_EXAMPLE.titlePassed, Literal(True)))
    assert plant_facts() == {("true", "true", trigger) for trigger in ("f1-transfer", "f2-facility", "f2-title")}
