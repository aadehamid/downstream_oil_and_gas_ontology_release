"""Verify Core placement and evidence boundaries in a process proposal."""

from hashlib import sha256
import json

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.intake import answers, catalogue, check_answers, checker, core_process_plan, linked_core, render_pack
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


@pytest.mark.parametrize(("selected", "conflict"), [("refining", False), ("trading", True)])
def test_compare_selected_area_with_ancestor_area(graph, selected, conflict):
    parent = DS["process/DSBP-P-000217"]
    ancestor = DS["process/DSBP-P-000216"]
    refining = DS["business-domain/refining"]
    graph.remove((parent, DS.businessDomain, refining))
    graph.add((parent, SKOS.broader, ancestor))
    graph.add((ancestor, DS.businessDomain, refining))
    graph.add((DS["business-domain/trading"], SKOS.inScheme, DS.BusinessDomain))
    _, processes, _ = core_process_plan.proposed_entries(graph, {
        "P1": ["Review controls"], "P2": [str(parent)], "P3": ["Review the documented controls."],
        "P8": str(DS[f"business-domain/{selected}"]),
    })
    assert processes[0]["parentAreaConflict"] is conflict


def test_explicit_area_can_resolve_ambiguous_parent(graph):
    parent = DS["process/DSBP-P-000217"]
    graph.add((parent, DS.businessDomain, DS["business-domain/other"]))
    _, processes, _ = core_process_plan.proposed_entries(graph, {
        "P1": ["Review controls"], "P2": [str(parent)], "P3": ["Review the documented controls."],
        "P8": str(DS["business-domain/refining"]),
    })
    assert processes[0]["parentAreaConflict"] is None


@pytest.mark.parametrize("field", ["P2", "P3"])
def test_reject_answer_without_corresponding_entry(graph, field):
    with pytest.raises(ValueError, match="corresponding entry in P1"):
        core_process_plan.proposed_entries(graph, {"P1": [""], field: ["Orphaned answer"]})


def test_reject_missing_parent(graph):
    with pytest.raises(ValueError, match="Choose a current Core parent"):
        core_process_plan.proposed_entries(graph, {
            "P1": ["Review controls"], "P2": [str(DS["process/DSBP-P-999999"])],
            "P3": ["Review the documented controls."],
        })



def test_core_proposal_accepts_level_six_and_refuses_level_seven(graph):
    parent = DS["process/DSBP-P-000217"]
    request = {
        "P1": ["Review controls"], "P2": [str(parent)],
        "P3": ["Review the documented controls."],
    }
    graph.set((parent, DS.taxonomyLevel, Literal(5)))
    _, processes, _ = core_process_plan.proposed_entries(graph, request)
    assert processes[0]["level"] == 6

    graph.set((parent, DS.taxonomyLevel, Literal(6)))
    with pytest.raises(ValueError, match="current Core parent with room for one more level"):
        core_process_plan.proposed_entries(graph, request)


def test_a_child_of_a_new_process_needs_a_separate_core_plan(graph):
    with pytest.raises(ValueError, match="Choose a current Core parent"):
        core_process_plan.proposed_entries(graph, {
            "P1": ["Approve volume records", "Check an approved record"],
            "P2": [str(DS["process/DSBP-P-000217"]), str(DS["process/DSBP-P-000218"])],
            "P3": ["Approve the volume records.", "Check one record after approval."],
        })


def test_keep_roles_without_optional_purposes():
    assert core_process_plan.role_entries({
        "P1": ["Process", "First role", "Second role"], "P2": ["parent", "@role", "@role"],
        "P3": ["Process definition", "First purpose"],
    }) == [
        {"name": "First role", "purpose": "First purpose"},
        {"name": "Second role", "purpose": ""},
    ]


@pytest.mark.parametrize("problem", [
    "none", "subset", "selection", "scope", "graph", "choice", "duplicate", "duplicate-approved", "audit", "invalid-audit",
])
def test_linked_core_replays_only_the_selected_approved_change(graph, tmp_path, monkeypatch, problem):
    from ds_business_process.intake import core_process_source as core

    scheme = DS["modules/core"]
    parent = DS["process/DSBP-P-000217"]
    process = DS["process/DSBP-P-000231"]
    source = URIRef("https://example.org/reference")
    for fact in [
        (scheme, RDF.type, OWL.Ontology), (scheme, RDF.type, SKOS.ConceptScheme),
        (parent, SKOS.inScheme, scheme), (source, RDF.type, DCTERMS.BibliographicResource),
        (source, DCTERMS.title, Literal("Synthetic manual")), (source, DCTERMS.publisher, Literal("Example")),
        (source, DCTERMS.hasVersion, Literal("1")), (source, DS.accessDate, Literal("2026-12-01")),
    ]:
        graph.add(fact)
    # The roster reserves a deleted identifier above the current graph's highest process.
    for path, content in [(core.APPROVED, "DSBP-P-000230\n"), (core.IDENTITY_MAP, "new_iri\n")]:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    (tmp_path / core.CORE).parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=tmp_path / core.CORE, format="turtle")
    before = {"commit": "a" * 40, "preview": True, "packageIndexSha256": "a" * 64,
              "inputs": [{"module": "core", "sha256": "b" * 64}]}
    after = {**before, "inputs": [{"module": "core", "sha256": "c" * 64}]}
    cat = catalogue.load(render_pack.HERE)
    signatures = {role: {"name": role, "date": "2026-12-01"} for role in ("global-process-owner", "architect")}
    request = answers.Intake(form="process-map-request", sign_offs=signatures, answers={
        "P1": ["Check sample volumes"], "P2": [str(parent)], "P3": ["Check measured sample volumes."],
        "P7": [str(source)],
    })
    monkeypatch.setattr(linked_core.checker, "check", lambda *args: checker.Report())
    monkeypatch.setattr(linked_core.source_patch, "restore_commit", lambda *args: tmp_path)
    graphs = {"before": graph}
    monkeypatch.setattr(linked_core.build_picklists, "read_graph", lambda root, entry: graphs[root])
    proposal = core_process_plan.build("before", cat, before, request)
    graphs["after"] = graph + core.addition(graph, proposal, ["DSBP-P-000231"], "TRAINING-7")
    if problem == "graph":
        graphs["after"].add((parent, SKOS.scopeNote, Literal("Unapproved edit.")))
    selection = check_answers.selected_inputs(before, {})
    if problem == "selection":
        selection["commit"] = "d" * 40
    record = {"format": 1, "selection": selection, "request": request.as_dict(), "proposal": proposal}
    if problem in {"audit", "invalid-audit"}:
        record["suggestionEvidence"] = {
            "format": 1, "form": request.form, "formSha256": "d" * 64, "evidenceSha256": "e" * 64,
            "suggestions": [{"question": "P3", "accepted": True, "kept": True if problem == "audit" else "invalid"}],
        }
    plan = json.dumps(record).encode()
    approval = json.dumps({
        "format": 2, "outcome": "approved", "scope": "reference" if problem == "scope" else "rehearsal",
        "proposalSha256": sha256(plan).hexdigest(), "decision": "TRAINING-7",
        "signatures": {role: {**signature, "words": "Approved for rehearsal."} for role, signature in signatures.items()},
    }).encode()
    links = [{"question": "1.3", "selected": str(parent if problem == "choice" else process)}]
    if problem in {"duplicate", "duplicate-approved"}:
        links.insert(0, {"question": "1.3", "selected": str(parent if problem == "duplicate" else process)})
    arguments = ("before", cat, before, {}, "after", after, plan, approval, links)
    if problem in {"none", "audit"}:
        proof = linked_core.prove(*arguments)
        assert proof["choices"] == {"1.3": str(process)}
        assert proof["proposalSha256"] == sha256(plan).hexdigest()
        assert proof["approvalSha256"] == sha256(approval).hexdigest()
    elif problem == "subset":
        proof, introduced, dependencies = linked_core.prove(*arguments, subset=True)
        assert proof["choices"] == {"1.3": str(process)}
        assert introduced == {str(process)}
        assert dependencies == {str(process): {str(parent), str(DS["business-domain/refining"])}}
    else:
        error = {"selection": "verified prior selection", "scope": "rehearsal scope",
                 "graph": "differs from the approved addition", "choice": "must introduce each linked",
                 "duplicate": "must introduce each linked", "duplicate-approved": "must introduce each linked",
                 "invalid-audit": "invalid suggestion evidence summary"}[problem]
        with pytest.raises(ValueError, match=error):
            linked_core.prove(*arguments)
