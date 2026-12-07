"""Recover the request facts from one staged deployment addition."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph
from rdflib.compare import isomorphic
from rdflib.namespace import DCAT, DCTERMS, RDF, SKOS

from ds_business_process.intake import build_picklists, reference_item
from ds_business_process.intake.build_picklists import DS


def term(graph, subject, predicate):
    values = list(graph.objects(subject, predicate))
    if len(values) != 1:
        raise ValueError(f"Expected one {predicate} for {subject}.")
    return values[0]


def target(graph, subject, namespace, role):
    matches = [relation for relation in graph.objects(subject, DCAT.qualifiedRelation)
               if str(graph.value(relation, DCAT.hadRole)) == namespace + "roles/" + role]
    if len(matches) != 1:
        raise ValueError(f"Expected one {role} relationship for {subject}.")
    return term(graph, matches[0], DCTERMS.relation)


def recover(reference, before, after, namespace):
    namespace = reference_item.deployment_namespace(namespace)
    added = [(kind, subject) for kind in (DS.System, DS.Table) for subject in after.subjects(RDF.type, kind)
             if (subject, RDF.type, kind) not in before]
    if len(added) != 1:
        raise ValueError("The deployment comparison needs exactly one added system or replica.")
    kind, subject = added[0]
    if kind == DS.System:
        named_by = target(after, subject, namespace, "system-name-evidence")
        answers = {
            "R1": str(term(after, subject, SKOS.prefLabel)),
            "R2": "system",
            "R3": str(term(after, subject, SKOS.definition)),
            "R4": sorted(map(str, after.objects(subject, SKOS.altLabel))),
            "R5": str(term(after, subject, DS.systemKind)),
            "R6": str(named_by),
            "R7": sorted(map(str, set(after.objects(subject, DCTERMS.source)) - {named_by})),
        }
    else:
        answers = {
            "R1": str(term(after, subject, DCTERMS.title)),
            "R2": "table",
            "R8": str(target(after, subject, namespace, "declared-replica-source-system")),
            "R9": str(term(after, subject, DCTERMS.source)),
            "R10": str(target(after, subject, namespace, "declared-replica-source-table")),
        }
    facts = {"form": "reference-item", "answers": answers}
    reconstructed = before + reference_item.proposal(reference, before, namespace, facts)
    if not isomorphic(reconstructed, after):
        raise ValueError("The graphs differ outside the recovered deployment addition.")
    return {"id": str(subject), **facts}


def main(argv=None, *, prog=None, recover_addition=recover, description=__doc__):
    parser = ArgumentParser(prog=prog, description=description)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--item-namespace", required=True)
    parser.add_argument("--preview", action="store_true", help="Use a marked preview index.")
    args = parser.parse_args(argv)
    try:
        verifier = build_picklists.package_index()
        for path in (args.before, args.after):
            if any(verifier.selector.path_uses_root(path, root)
                   for root in (args.source, build_picklists.HERE.parents[1])):
                raise ValueError("Keep deployment records outside the reference bundle and source checkout.")
        index_bytes = verifier.read_operator_file(args.index)
        selection = verifier.verify_index_bytes(args.source, index_bytes, allow_preview=args.preview)
        if args.preview and not selection.get("preview"):
            raise ValueError("--preview needs a marked preview index")
        reference = Graph()
        for row in selection["inputs"]:
            reference += build_picklists.read_graph(args.source, row)
        before, after = (verifier.read_operator_file(path) for path in (args.before, args.after))
        record = recover_addition(reference,
                         build_picklists.parse_graph(before, args.before.resolve(), args.before.name),
                         build_picklists.parse_graph(after, args.after.resolve(), args.after.name),
                         args.item_namespace)
        output = {"format": 1, "beforeSha256": sha256(before).hexdigest(),
                  "afterSha256": sha256(after).hexdigest(), "packageIndexSha256": sha256(index_bytes).hexdigest(),
                  "preview": bool(selection.get("preview")), "addition": record}
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))
    return 0
