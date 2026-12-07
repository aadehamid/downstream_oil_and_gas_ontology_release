"""Verify Core placement and evidence boundaries in a process proposal."""

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, SKOS

from ds_business_process.intake import core_process_plan
from ds_business_process.intake.build_picklists import DS


@pytest.fixture
def graph():
    result = Graph()
    result.add((DS["process/DSBP-P-000217"], RDF.type, SKOS.Concept))
    result.add((DS["process/DSBP-P-000217"], DS.taxonomyLevel, Literal(4)))
    result.add((DS["process/DSBP-P-000217"], DS.businessDomain, DS["business-domain/refining"]))
    result.add((DS["business-domain/refining"], SKOS.inScheme, DS.BusinessDomain))
    return result


def test_core_proposal_inherits_area_and_keeps_scope_separate(graph):
    answers = {
        "P1": ["Reconcile station flow", "Operating coordinator"],
        "P2": [str(DS["process/DSBP-P-000217"]), "@role"],
        "P3": ["Reconcile the station's measured flows.\nApply the defined metering boundary."],
    }
    area, processes, roles = core_process_plan.proposed_entries(graph, answers)
    assert area is None
    assert roles == ["Operating coordinator"]
    assert processes == [{
        "name": "Reconcile station flow", "parent": str(DS["process/DSBP-P-000217"]),
        "level": 5, "businessArea": str(DS["business-domain/refining"]),
        "areaBasis": "inherited", "parentAreaConflict": False,
        "definition": "Reconcile the station's measured flows.", "scopeNote": "Apply the defined metering boundary.",
    }]


def test_new_area_can_be_selected_by_its_sibling_request(graph):
    answers = {
        "P1": ["Sample business area", "Review controls"],
        "P2": ["@business-area", str(DS["process/DSBP-P-000217"])],
        "P3": ["A category for planning the documented work.", "Review the documented controls."],
        "P8": "@new-area",
    }
    area, processes, _ = core_process_plan.proposed_entries(graph, answers)
    assert area["subject"] == str(DS["business-domain/sample-business-area"])
    assert processes[0]["businessArea"] == area["subject"]
    assert processes[0]["areaBasis"] == "selected" and processes[0]["parentAreaConflict"]


def test_refuses_duplicate_siblings_or_inactive_parent(graph):
    parent = DS["process/DSBP-P-000217"]
    answers = {
        "P1": ["Review records", "review records"], "P2": [str(parent)] * 2,
        "P3": ["Review the documented controls."] * 2,
    }
    with pytest.raises(ValueError, match="requested or existing child"):
        core_process_plan.proposed_entries(graph, answers)
    graph.add((parent, OWL.deprecated, Literal(True)))
    with pytest.raises(ValueError, match="current Core parent"):
        core_process_plan.proposed_entries(graph, answers)



def test_ambiguous_and_retired_inherited_area_need_a_selection(graph):
    parent = DS["process/DSBP-P-000217"]
    existing = DS["business-domain/refining"]
    other = DS["business-domain/pipeline"]
    graph.add((parent, DS.businessDomain, other))
    with pytest.raises(ValueError, match="Choose a business area in P8"):
        core_process_plan.inherited_area(graph, parent)
    graph.remove((parent, DS.businessDomain, other))
    graph.add((existing, OWL.deprecated, Literal(True)))
    with pytest.raises(ValueError, match="Choose a business area in P8"):
        core_process_plan.inherited_area(graph, parent)
