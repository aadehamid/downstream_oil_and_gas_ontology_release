"""Exercise the reversible boundary of an approved Core process change."""

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.intake import compare_core_process_map, core_process_source
from ds_business_process.intake.build_picklists import DS

PARENT = DS["process/DSBP-P-000217"]
AREA = DS["business-domain/refining"]
SOURCE = URIRef("https://example.org/standard")
SCHEME = DS["modules/core"]
CHILD = DS["process/DSBP-P-000301"]


@pytest.fixture
def graph_pair():
    before = Graph()
    for fact in (
        (SCHEME, RDF.type, OWL.Ontology), (SCHEME, RDF.type, SKOS.ConceptScheme),
        (PARENT, RDF.type, SKOS.Concept), (PARENT, SKOS.inScheme, SCHEME),
        (PARENT, DS.taxonomyLevel, Literal(4)), (PARENT, DS.businessDomain, AREA),
        (AREA, SKOS.inScheme, DS.BusinessDomain),
        (SOURCE, RDF.type, DCTERMS.BibliographicResource),
        (SOURCE, DCTERMS.title, Literal("Example Standard")),
        (SOURCE, DCTERMS.publisher, Literal("Example Standards Organization")),
        (SOURCE, DCTERMS.issued, Literal("2026-01-01")),
        (SOURCE, DS.accessDate, Literal("2026-12-07")),
    ):
        before.add(fact)
    addition = {
        "name": "Check controls", "definition": "Review the documented controls.", "scopeNote": "",
        "parent": str(PARENT), "businessArea": str(AREA), "areaBasis": "inherited", "level": 5,
    }
    proposal = {"businessArea": None, "processes": [addition], "sources": [str(SOURCE)]}
    delta = core_process_source.addition(before, proposal, ["DSBP-P-000301"], "TRAINING-7")
    return before, before + delta


def test_recovers_core_addition_with_exact_replay(graph_pair):
    before, after = graph_pair
    recovered = compare_core_process_map.recover(before, after)
    assert recovered["decision"] == "TRAINING-7"
    replay = Graph().parse(data="\n".join(recovered["statements"]), format="nt")
    assert (CHILD, SKOS.broader, PARENT) in replay
    assert (CHILD, DCTERMS.source, SOURCE) in replay
    assert isomorphic(before + replay, after)


def test_refuses_changes_to_existing_terms(graph_pair):
    before, after = graph_pair
    after.remove((PARENT, DS.businessDomain, AREA))
    with pytest.raises(ValueError, match="outside the recovered additions"):
        compare_core_process_map.recover(before, after)


def test_allocation_respects_ledger_and_historical_identifiers(graph_pair):
    before, _ = graph_pair
    assert core_process_source.reserve_ids(before, ["DSBP-P-000240"], [str(CHILD)], 2) == [
        "DSBP-P-000302", "DSBP-P-000303",
    ]


def test_reservation_refuses_exhausted_identity_range(graph_pair):
    before, _ = graph_pair
    with pytest.raises(ValueError, match="identifier range is full"):
        core_process_source.reserve_ids(before, ["DSBP-P-999999"], [], 1)


@pytest.mark.parametrize(("rehearsal", "decision"), [(True, "DSBP-DEC-0420"), (False, "TRAINING-7")])
def test_reject_decision_from_the_other_scope(rehearsal, decision):
    with pytest.raises(ValueError, match="must match the source patch scope"):
        core_process_source.verify_reference_decision(
            "", rehearsal=rehearsal, decision=decision, proposal_digest="abc", approval_digest="def",
        )


def test_reference_register_binds_the_exact_plan_and_approval():
    row = "| DSBP-DEC-0420 | Add check controls | Proposal SHA-256 `abc`. Approval SHA-256 `def`. |"
    values = {"rehearsal": False, "decision": "DSBP-DEC-0420", "proposal_digest": "abc", "approval_digest": "def"}
    core_process_source.verify_reference_decision(row, **values)
    for wrong_row in (row.replace("`abc`", "`other`"), row.replace("`def`", "`other`"), f"{row}\n{row}"):
        with pytest.raises(ValueError, match="Record both digests"):
            core_process_source.verify_reference_decision(wrong_row, **values)
