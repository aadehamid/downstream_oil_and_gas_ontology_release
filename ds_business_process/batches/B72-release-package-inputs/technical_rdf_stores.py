"""Verify a reviewed Technical Graph and rehearse its lifecycle in local RDF stores."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

import pyoxigraph as ox
from pyshacl import validate
from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS

from build_index import MODULE_NAMESPACE, read_operator_file
from export_technical_discovery import DS, deployment_base
from load_fuseki import (
    ACTIONS, STORE_ERRORS, append_model_dataset, local_store,
    operate_overlay_graphs, release_dataset, with_named_overlay,
)

from technical_deployment_mapping import reviewed_measure, selected_kpi_graph

DIGEST = re.compile(r"[a-f0-9]{64}")
CAPTURE_KINDS = ("databricks", "genie", "mapping")


def technical_shapes(reference, rdfstore):
    names = [name for name in rdfstore.named_graphs(reference)
             if name.startswith(f"{MODULE_NAMESPACE}technical-graph/") and name.endswith("/shapes")]
    if len(names) != 1:
        raise ValueError("The selected package must contain one Technical Graph shape graph.")
    return Graph().parse(data=rdfstore.nt_bytes(reference, ox.NamedNode(names[0])), format="nt")


def verify_capture(graph, graph_iri, namespace, identity, *, commit, reference_hash):
    captures = {}
    prefix = f"{namespace}discovery/"
    for resource in graph.objects(graph_iri, DCTERMS.source):
        if not isinstance(resource, URIRef) or not resource.startswith(prefix):
            raise ValueError("A Technical Graph capture must use the deployment namespace.")
        kind, _, digest = str(resource).removeprefix(prefix).partition("/")
        if (kind not in CAPTURE_KINDS or not DIGEST.fullmatch(digest) or kind in captures
                or set(graph.objects(resource, DCTERMS.identifier)) != {Literal(digest)}):
            raise ValueError("The Technical Graph has a missing, repeated or malformed capture.")
        captures[kind] = resource
    if not {"databricks", "mapping"} <= captures.keys():
        raise ValueError("Store operations require both discovery and a reviewed mapping capture.")
    ordered = [captures[kind] for kind in CAPTURE_KINDS if kind in captures]
    if sha256(json.dumps(ordered).encode()).hexdigest() != identity:
        raise ValueError("The Technical Graph name differs from its captured inputs.")
    mapping = captures["mapping"]
    expected = (("referenceCommit", commit), ("referenceSha256", reference_hash))
    if any(set(graph.objects(mapping, namespace[f"profile/{key}"])) != {Literal(value)}
           for key, value in expected):
        raise ValueError("The Technical Graph was bound to a different reference selection.")


def read_technical_dataset(path, digest, reference, commit, rdfstore):
    raw = read_operator_file(path)
    if sha256(raw).hexdigest() != digest:
        raise ValueError("The Technical Graph differs from its reviewed SHA-256.")
    dataset = ox.Dataset(ox.parse(raw, format=ox.RdfFormat.N_QUADS))
    if len(dataset) == 0 or any(not isinstance(quad.graph_name, ox.NamedNode)
                          or not isinstance(quad.subject, ox.NamedNode)
                          or isinstance(quad.object, ox.BlankNode)
                          for quad in dataset):
        raise ValueError("Use a Technical Graph with named subjects and one named graph.")
    for quad in dataset:
        try:
            rdfstore.check_term(quad)
        except rdfstore.BadInput as error:
            raise ValueError(str(error)) from error
    names = rdfstore.named_graphs(dataset)
    if len(names) != 1:
        raise ValueError("Supply exactly one named Technical Graph.")
    name = names[0]
    base, _, identity = name.rpartition("/observations/")
    if not base or not DIGEST.fullmatch(identity):
        raise ValueError("Use the capture-scoped Technical Graph name from the exporter.")
    namespace = deployment_base(base + "/")
    if name in rdfstore.named_graphs(reference):
        raise ValueError("A Technical Graph must use a separate named graph.")
    canonical = b"".join(sorted(ox.serialize(dataset, format=ox.RdfFormat.N_QUADS).splitlines(keepends=True)))
    if raw != canonical:
        raise ValueError("Use the deterministic N-Quads from the Technical Graph exporter.")

    graph = Graph().parse(data=rdfstore.nt_bytes(dataset, ox.NamedNode(name)), format="nt")
    verify_capture(graph, URIRef(name), namespace, identity, commit=commit,
                   reference_hash=rdfstore.dataset_hash(reference))
    for subject, predicate, value in graph:
        if not str(subject).startswith(str(namespace)) and predicate != namespace["profile/declaredLayer"]:
            raise ValueError("Technical assertions outside the deployment namespace must be declared layer links.")
    selected = Dataset(default_union=True).parse(
        data=ox.serialize(reference, format=ox.RdfFormat.N_QUADS), format="nquads",
    )
    measures = set(graph.objects(None, DS.implements)) | set(graph.objects(None, DS.reportsMeasure))
    if measures:
        kpi = selected_kpi_graph(selected)
        for measure in sorted(measures):
            reviewed_measure(str(measure) if isinstance(measure, URIRef) else None, selected, kpi)

    # SHACL spans the reference graphs. Measure eligibility uses their original scopes above.
    combined = Graph()
    combined.addN((*triple, combined) for triple in selected.triples((None, None, None)))
    combined += graph
    conforms, _, _ = validate(combined, shacl_graph=technical_shapes(reference, rdfstore), inference="rdfs")
    if not conforms:
        raise ValueError("The Technical Graph does not conform to the selected package shapes.")
    return dataset


def rehearse_rows(dataset, rdfstore):
    rows = rdfstore.to_rows(dataset)
    recovered = rdfstore.from_rows(rows)
    matches, summary = rdfstore.compare(dataset, recovered)
    return dict(summary, row_count=len(rows), passed=matches and len(rows) == len(dataset))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--technical-dataset", type=Path, required=True)
    parser.add_argument("--technical-sha256", required=True)
    parser.add_argument("--previous-technical-dataset", type=Path)
    parser.add_argument("--previous-technical-sha256")
    parser.add_argument("--model-dataset", type=Path)
    parser.add_argument("--model-sha256")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--dataset", help="dedicated local Fuseki dataset URL")
    args = parser.parse_args()
    replacing = args.action == "replace"
    if replacing != bool(args.previous_technical_dataset) or replacing != bool(args.previous_technical_sha256):
        parser.error("Supply both reviewed previous Technical Graph inputs only for replacement.")
    try:
        reference, commit, rdfstore = release_dataset(args.release_tree, args.index, preview=args.preview)
        technical = read_technical_dataset(args.technical_dataset, args.technical_sha256, reference, commit, rdfstore)
        previous = None
        if replacing:
            previous = read_technical_dataset(args.previous_technical_dataset, args.previous_technical_sha256,
                                              reference, commit, rdfstore)
        base = append_model_dataset(reference, rdfstore, args.model_dataset, args.model_sha256)
        selected = with_named_overlay(base, technical, rdfstore, label="technical")
        if previous is not None:
            with_named_overlay(base, previous, rdfstore, label="technical")
            old, = rdfstore.named_graphs(previous)
            new, = rdfstore.named_graphs(technical)
            if old.rpartition("/observations/")[0] != new.rpartition("/observations/")[0]:
                raise ValueError("Replacement must keep the same Technical Graph deployment namespace.")
        expected = base if args.action == "reset" else selected
        if args.plan:
            report = rehearse_rows(expected, rdfstore)
            passed = report["passed"]
            report["published"] = False
        else:
            store = local_store(args.dataset, rdfstore)
            passed, report = operate_overlay_graphs(store, base, technical, args.action, rdfstore,
                                                    label="technical", previous=previous)
    except STORE_ERRORS as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(dict(report, commit=commit, action=args.action, preview=args.preview, planned=args.plan,
                          technical_dataset_sha256=args.technical_sha256,
                          previous_technical_dataset_sha256=args.previous_technical_sha256,
                          model_dataset_sha256=args.model_sha256), sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
