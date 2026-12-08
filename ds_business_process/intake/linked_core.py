"""Verify that the selected Core package contains an approved prerequisite."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from rdflib import Graph
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, OWL, RDF

from ds_business_process.intake import (
    answers, approval, build_picklists, check_answers, checker, core_process_plan, core_process_source,
    source_patch, suggestion_evidence,
)

RELEASE_FIELDS = {OWL.priorVersion, OWL.versionIRI, OWL.versionInfo, DCTERMS.issued, DCTERMS.modified}


def core_entry(data):
    entry = next((row for row in data["inputs"] if row["module"] == "core"), None)
    if entry is None:
        raise ValueError("Core prerequisite verification needs the selected Core package.")
    return entry


def release_independent(graph):
    """Keep the complete Core graph apart from generated edition metadata."""
    ontology = graph.value(predicate=RDF.type, object=OWL.Ontology, any=False)
    result = Graph()
    for subject, predicate, value in graph:
        if subject != ontology or predicate not in RELEASE_FIELDS:
            result.add((subject, predicate, value))
    return result


def prove(prior_source, prior_cat, prior_data, prior_digests, source, data, plan_raw, approval_raw, links, *, subset=False):
    selection = check_answers.selected_inputs(prior_data, prior_digests)
    plan = json.loads(plan_raw, object_pairs_hook=approval.unique_fields)
    fields = {"format", "selection", "request", "proposal"}
    if (not isinstance(plan, dict) or set(plan) - {"suggestionEvidence"} != fields
            or type(plan["format"]) is not int or plan["format"] != 1 or plan["selection"] != selection):
        raise ValueError("The Core plan must identify the verified prior selection.")
    request = answers.from_dict(plan["request"])
    if request.form != "process-map-request":
        raise ValueError("The Core evidence needs a process-map request.")
    if "suggestionEvidence" in plan:
        suggestion_evidence.require_summary(plan["suggestionEvidence"], request, prior_cat)
    report = checker.check(prior_cat, prior_data, request)
    if not report.complete:
        raise ValueError("The Core request is incomplete. " + " ".join(report.blocking))
    proposal = core_process_plan.build(prior_source, prior_cat, prior_data, request)
    if request.as_dict() != plan["request"] or proposal != plan["proposal"]:
        raise ValueError("The saved Core plan does not match its checked request.")

    rehearsal = selection["preview"]
    if rehearsal and not data.get("preview"):
        raise ValueError("A training Core approval requires a preview of the changed package.")
    decision = approval.verify(approval_raw, plan_raw, preview=rehearsal, route=proposal["route"],
                               signoff_roles=proposal["signOffStatements"], kind=proposal["kind"])
    plan_digest, approval_digest = sha256(plan_raw).hexdigest(), sha256(approval_raw).hexdigest()
    register = "" if rehearsal else (source_patch.ROOT / core_process_source.DECISIONS).read_text(encoding="utf-8")
    core_process_source.verify_reference_decision(
        register, rehearsal=rehearsal, decision=decision, proposal_digest=plan_digest, approval_digest=approval_digest,
    )
    prior_entry, applied_entry = core_entry(prior_data), core_entry(data)
    before = build_picklists.read_graph(prior_source, prior_entry)
    after = build_picklists.read_graph(source, applied_entry)
    with TemporaryDirectory(prefix="linked-core-source-") as directory:
        checkout = source_patch.restore_commit(selection["commit"], Path(directory))
        working = Graph().parse(checkout / core_process_source.CORE, format="turtle")
        _, _, _, identifiers = core_process_source.source_additions(checkout, proposal, working, decision=decision)
    addition = core_process_source.addition(before, proposal, identifiers, decision)
    if not isomorphic(release_independent(before + addition), release_independent(after)):
        raise ValueError("The selected Core graph differs from the approved addition.")

    processes = {str(build_picklists.DS[f"process/{identifier}"]) for identifier in identifiers}
    area = proposal["businessArea"]
    approved_choices = {"1.1": {area["subject"]} if area else set(), "1.2": processes, "1.3": processes}
    linked = [(link["question"], link["selected"]) for link in links if link["question"] in approved_choices]
    if len(dict(linked)) != len(linked) or any(not isinstance(selected, str) for _, selected in linked):
        raise ValueError("The approved Core addition must introduce each linked business area and process used by the KPI.")
    choices = {question: selected for question, selected in linked if selected in approved_choices[question]}
    if not subset and (not linked or len(choices) != len(linked)):
        raise ValueError("The approved Core addition must introduce each linked business area and process used by the KPI.")
    proof = {
        "decision": decision, "proposalSha256": plan_digest, "approvalSha256": approval_digest,
        "priorGraphSha256": prior_entry["sha256"], "appliedGraphSha256": applied_entry["sha256"],
        "choices": choices,
    }
    if subset:
        # A later request may need a parent or an area that the KPI does not select directly.
        introduced = processes | ({area["subject"]} if area else set())
        dependencies = {
            str(build_picklists.DS[f"process/{identifier}"]): {process["parent"], process["businessArea"]}
            for identifier, process in zip(identifiers, proposal["processes"], strict=True)
        }
        return proof, introduced, dependencies
    return proof
