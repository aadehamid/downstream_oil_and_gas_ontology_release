"""Plan the separate Neo4j Technical Graph from a reviewed N-Quads selection."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

import pyoxigraph as ox
from rdflib.namespace import CSVW, DCAT, PROV, RDF, RDFS, SKOS

import build_index
from load_fuseki import release_dataset
from rehearse_neo4j import checked_file, verified_inputs
from technical_deployment_mapping import DS
from technical_rdf_stores import read_technical_dataset


LOADABLE = "projection/loadable.nt"
TYPE = ox.NamedNode(RDF.type)
LABEL = ox.NamedNode(RDFS.label)
LABELS = {
    str(DS.DataObject): ("DataObject",),
    str(DS.Table): ("Table", "DataObject"),
    str(DS.View): ("View", "DataObject"),
    str(DS.MetricView): ("MetricView", "View", "DataObject"),
    str(DS.Job): ("Job", "Builder"),
    str(DS.Pipeline): ("Pipeline", "Builder"),
    str(DS.QualityCheck): ("QualityCheck",),
    str(DS.CheckObservation): ("CheckObservation",),
    str(DS.ReportedMeasure): ("ReportedMeasure",),
    str(CSVW.Column): ("Column",),
    str(DCAT.Relationship): ("RelationshipEvidence",),
    str(DCAT.Role): ("RelationshipRole",),
    str(PROV.Activity): ("Activity",),
    str(PROV.Entity): ("Entity",),
    str(SKOS.Concept): ("Concept",),
    str(SKOS.ConceptScheme): ("ConceptScheme",),
}


def projected_iris(content):
    subjects, objects = set(), set()
    for triple in ox.parse(content, format=ox.RdfFormat.N_TRIPLES):
        if isinstance(triple.subject, ox.NamedNode):
            subjects.add(triple.subject.value)
        if isinstance(triple.object, ox.NamedNode):
            objects.add(triple.object.value)
    return subjects, subjects | objects


def edge_type(predicate):
    name = re.split(r"[#/:]", predicate)[-1]
    return re.sub(r"[^A-Z0-9]+", "_", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()).strip("_") or "RELATED"


def project(dataset, loadable):
    graph, = {quad.graph_name.value for quad in dataset}
    namespace = graph.rpartition("/observations/")[0] + "/"
    projection_namespace = namespace + "_neo4j/"
    anchors, reference_iris = projected_iris(loadable)
    nodes, edges = {}, {}

    def add_node(uri, labels=(), **properties):
        if uri in reference_iris:
            raise ValueError("Technical and projected reference node identities must be distinct.")
        nodes[uri] = {"labels": ["Tech", *labels], "props": {"uri": uri, **properties}}

    def endpoint(iri):
        if iri in nodes:
            return iri, False
        if iri in anchors:
            return iri, True
        proxy = projection_namespace + "reference/" + sha256(iri.encode()).hexdigest()
        if proxy not in nodes:
            add_node(proxy, ("TechReference",), reference_iri=iri)
        return proxy, False

    def relate(source, kind, endpoint_spec, **properties):
        target, reference = endpoint_spec
        identity = source, kind, target, reference, tuple(sorted(properties.items()))
        edges[identity] = {"s": source, "t": kind, "o": target, "ontology": reference, "p": properties}

    subject_rows = {}
    for quad in dataset:
        if not isinstance(quad.subject, ox.NamedNode) or not isinstance(quad.object, (ox.NamedNode, ox.Literal)):
            raise ValueError("Neo4j requires named subjects and IRI or literal objects in the Technical Graph.")
        iri = quad.subject.value
        if iri.startswith(projection_namespace) or (
            isinstance(quad.object, ox.NamedNode) and quad.object.value.startswith(projection_namespace)
        ):
            raise ValueError("The Technical Graph uses a reserved projection identity.")
        if iri.startswith(namespace):
            subject_rows.setdefault(iri, []).append(quad)
    for uri, rows in subject_rows.items():
        types = sorted({row.object.value for row in rows if row.predicate == TYPE and isinstance(row.object, ox.NamedNode)})
        labels = sorted({f"Tech{label}" for iri in types for label in LABELS.get(iri, ())})
        literals = sorted(f"{row.predicate} {row.object}" for row in rows if isinstance(row.object, ox.Literal))
        names = sorted({row.object.value for row in rows
                        if row.predicate == LABEL and isinstance(row.object, ox.Literal)})
        properties = {}
        if types:
            properties["rdf_types"] = types
        if literals:
            properties["rdf_literals"] = literals
        if names:
            properties["names"] = names
        add_node(uri, labels, **properties)

    for row in dataset:
        source, predicate, target = row.subject.value, row.predicate.value, row.object
        if source in subject_rows:
            if isinstance(target, ox.NamedNode) and row.predicate != TYPE:
                relate(source, edge_type(predicate), endpoint(target.value), predicate=predicate)
        else:
            # An external subject has a reviewed layer statement in this RDF
            # overlay. Keep both endpoints without writing a Resource property.
            if predicate != namespace + "profile/declaredLayer" or not isinstance(target, ox.NamedNode):
                raise ValueError("An external Technical Graph subject requires a reviewed layer link.")
            key = sha256(json.dumps([source, predicate, target.value]).encode()).hexdigest()
            assertion = projection_namespace + "statement/" + key
            add_node(assertion, ("TechStatement",), predicate=predicate)
            relate(assertion, "STATEMENT_SUBJECT", endpoint(source))
            relate(assertion, "STATEMENT_OBJECT", endpoint(target.value))
    return {"graph": graph, "nodes": [nodes[uri] for uri in sorted(nodes)],
            "edges": [edges[key] for key in sorted(edges)]}


def plan(bundle, index, projection, technical_dataset, technical_sha256, *, preview=False):
    bundle, projection = map(build_index.operator_directory, (bundle, projection))
    commit, _, outputs, _, _ = verified_inputs(bundle, index, projection, preview=preview)
    selected, = verified_plans(bundle, index, projection, commit, outputs,
                               [(technical_dataset, technical_sha256)], preview=preview)
    return selected


def verified_plans(bundle, index, projection, commit, outputs, selections, *, preview):
    """Verify overlays against the same checked reference and offline projection."""
    reference, reference_commit, rdfstore = release_dataset(bundle, index, preview=preview)
    if commit != reference_commit:
        raise ValueError("The Technical Graph and Neo4j projection use different source commits.")
    loadable_sha256 = outputs.get(LOADABLE)
    if not loadable_sha256:
        raise ValueError(f"The offline projection receipt must include {LOADABLE}.")
    loadable = checked_file(projection, LOADABLE, loadable_sha256)
    bindings = {"source_commit": commit, "reference_sha256": rdfstore.dataset_hash(reference),
                "loadable_sha256": loadable_sha256, "preview": preview}
    plans = []
    for path, digest in selections:
        technical = read_technical_dataset(path, digest, reference, commit, rdfstore)
        plans.append({**bindings, "technical_dataset_sha256": digest, **project(technical, loadable)})
    return plans


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--technical-dataset", type=Path, required=True)
    parser.add_argument("--technical-sha256", required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        result = plan(args.release_tree, args.index, args.projection, args.technical_dataset,
                      args.technical_sha256, preview=args.preview)
    except (OSError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
