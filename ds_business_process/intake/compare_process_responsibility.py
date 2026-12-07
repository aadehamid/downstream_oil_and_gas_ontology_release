"""Recover the roles and responsibility facts from two operator deployment graphs."""

from io import StringIO
import csv

from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, ORG, RDF, SKOS

from ds_business_process.intake import compare_reference_items, process_responsibility, reference_item
from ds_business_process.intake.build_picklists import DS
from ds_business_process.intake.compare_reference_items import term


def recover(reference, before, after, namespace):
    namespace = reference_item.deployment_namespace(namespace)
    roles = sorted(set(after.subjects(RDF.type, ORG.Role)) - set(before.subjects(RDF.type, ORG.Role)))
    assignments = sorted(set(after.subjects(RDF.type, DS.ResponsibilityAssignment))
                         - set(before.subjects(RDF.type, DS.ResponsibilityAssignment)))
    if not (roles or assignments):
        raise ValueError("The deployment graph pair has no new roles or responsibility assignments.")
    citations = {frozenset(after.objects(record, DCTERMS.source)) for record in [*roles, *assignments]}
    if len(citations) != 1 or not next(iter(citations)):
        raise ValueError("The added roles and assignments need the same documented sources.")
    sources, = citations
    labels = [str(term(after, role, SKOS.prefLabel)) for role in roles]
    arguments = StringIO()
    writer = csv.writer(arguments, lineterminator="\n")
    processes = set()
    for assignment in assignments:
        process = str(term(after, assignment, DS.forProcess)).rsplit("/", 1)[-1]
        level = str(term(after, assignment, DS.raciLevel)).rsplit("/", 1)[-1]
        writer.writerow((process, str(term(after, assignment, DS.assignedRole)), level))
        processes.add(process)
    answers = {
        "P1": labels + sorted(processes), "P2": ["@role"] * len(roles),
        "P6": arguments.getvalue().splitlines(), "P7": sorted(map(str, sources)),
    }
    if roles:
        answers["P5"] = ["@new-roles"]
        answers["P5.detail"] = "\n".join(
            f"{label}: {term(after, role, SKOS.definition)}" for role, label in zip(roles, labels, strict=True)
        )
    facts = {"form": "process-map-request", "answers": answers}
    rebuilt = before + process_responsibility.proposal(reference, before, namespace, facts)
    if not isomorphic(rebuilt, after):
        raise ValueError("The deployment graphs differ outside the recovered roles and responsibilities.")
    return {"roles": list(map(str, roles)), "assignments": list(map(str, assignments)), **facts}


def main(argv=None, *, prog=None):
    return compare_reference_items.main(argv, prog=prog, recover_addition=recover, description=__doc__)
