"""Build an offline Neo4j row plan from the reviewed Logical Model graph pair."""

import argparse
import json
from pathlib import Path

import pyoxigraph as ox
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.exceptions import UniquenessError
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

from load_fuseki import read_model_dataset, release_dataset

DS = Namespace("https://w3id.org/ds-bp/ontology/")
ER = Namespace("https://www.erstudio.com/semanticmodel/")


def metadata(graph, subject, *sources):
    terms = {(predicate, value) for resource in (subject, *sources)
             for predicate, value in graph.predicate_objects(resource)
             if isinstance(value, Literal)}
    result = {"literals": sorted(f"{predicate.n3()} {value.n3()}" for predicate, value in terms)}
    for field, predicate in (("name", RDFS.label), ("description", DCTERMS.description),
                             ("erstudio_id", DCTERMS.identifier)):
        values = sorted({str(value) for prop, value in terms if prop == predicate})
        if values:
            result[field] = values[0] if len(values) == 1 else values
    return result


def add_node(nodes, uri, kind, properties, model):
    if not isinstance(uri, URIRef):
        raise ValueError(f"Expected an IRI for the {kind.lower()} node.")
    labels = ["LogicalModel", kind]
    props = {"uri": str(uri), **properties}
    previous = nodes.get(uri)
    models = {model} if model else set()
    if previous is not None:
        old = previous["props"]
        if previous["labels"] != labels or {k: v for k, v in old.items() if k != "models"} != props:
            raise ValueError(f"Conflicting projection for shared node {uri}.")
        models.update(old.get("models", []))
    if models:
        props["models"] = sorted(models)
    nodes[uri] = {"labels": labels, "props": props}


def ordered_key(layer, key):
    cell = layer.value(key, DS.keyAttributes, any=False)
    seen = set()
    while cell != RDF.nil:
        if cell is None or cell in seen:
            raise ValueError(f"{key}: missing or cyclic key list.")
        seen.add(cell)
        yield layer.value(cell, RDF.first, any=False)
        cell = layer.value(cell, RDF.rest, any=False)


def add_model(export, layer, model, nodes, edges):
    if set(layer.subjects(RDF.type, DS.LogicalModel)) != {model}:
        raise ValueError(f"{model}: annotation graph has a different model identity.")
    slug = layer.value(model, DCTERMS.identifier, any=False)
    if not isinstance(slug, Literal) or str(slug) != str(model).rsplit("/", 1)[-1]:
        raise ValueError(f"{model}: annotation graph has a different model slug.")
    add_node(nodes, model, "Model", {**metadata(layer, model), "slug": str(slug)}, None)

    def edge(source, kind, target, *, ontology=False, **properties):
        if not isinstance(target, URIRef):
            raise ValueError(f"{source}: {kind} requires an IRI target.")
        edges.add((str(source), kind, str(target), ontology, tuple(sorted(properties.items()))))

    members = set(layer.subject_objects(DS.inModel))
    entities = {entity for entity, _ in members}
    expected = {entity for entity in export.subjects(RDF.type, OWL.Class)
                if (entity, DCTERMS.identifier, None) in export}
    if not entities or members != {(entity, model) for entity in expected}:
        raise ValueError(f"{model}: model membership differs from the export.")
    for entity in entities:
        add_node(nodes, entity, "Entity", metadata(export, entity), str(slug))
        edge(entity, "IN_MODEL", model)

    attribute_owners = {}
    for attribute in export.subjects(RDF.type, OWL.DatatypeProperty):
        owners = set(export.objects(attribute, RDFS.domain)) & entities
        if not owners:
            continue
        attribute_owners[attribute] = owners
        sources = set(export.objects(attribute, ER.sourceAttribute))
        props = metadata(export, attribute, *sources)
        props["datatypes"] = sorted(map(str, export.objects(attribute, RDFS.range)))
        props["business_terms"] = sorted({str(term) for source in sources
                                          for term in export.objects(source, ER.businessTerm)})
        add_node(nodes, attribute, "Attribute", props, str(slug))
        for entity in owners:
            edge(entity, "HAS_ATTRIBUTE", attribute)

    for key in set(layer.objects(None, DS.logicalKey)):
        entity = layer.value(None, DS.logicalKey, key, any=False)
        kind = layer.value(key, DS.logicalKeyKind, any=False)
        attributes = list(ordered_key(layer, key))
        if (entity not in entities or not isinstance(kind, URIRef) or not attributes
                or len(set(attributes)) != len(attributes)
                or any(entity not in attribute_owners.get(attribute, ()) for attribute in attributes)):
            raise ValueError(f"{key}: key must name distinct attributes of its entity.")
        add_node(nodes, key, "Key", {"key_kind": str(kind)}, str(slug))
        edge(entity, "HAS_KEY", key)
        for position, attribute in enumerate(attributes, 1):
            edge(key, "ON_ATTRIBUTE", attribute, position=position)

    relationships = {}
    for prop in export.subjects(RDF.type, OWL.ObjectProperty):
        domains = set(export.objects(prop, RDFS.domain)) & entities
        ranges = set(export.objects(prop, RDFS.range)) & entities
        if domains and ranges:
            relationships[prop] = domains, ranges
    for prop, (domains, ranges) in relationships.items():
        inverse_twins = {inverse for inverse in export.objects(prop, OWL.inverseOf)
                         if inverse != prop and relationships.get(inverse) == (ranges, domains)}
        if any((inverse, OWL.inverseOf, prop) not in export or inverse < prop for inverse in inverse_twins):
            continue
        labels = sorted(map(str, export.objects(prop, RDFS.label)))
        props = {"uri": str(prop)}
        if labels:
            props["name"] = labels[0]
        for source in domains:
            for target in ranges:
                edge(source, "RELATES_TO", target, **props)

    for predicate, kind in ((DS.sourceSystem, "SOURCE_SYSTEM"), (DS.describes, "DESCRIBES"),
                            (DS.implementedBy, "IMPLEMENTED_BY")):
        for entity, target in layer.subject_objects(predicate):
            if entity not in entities:
                raise ValueError(f"{model}: {kind} source is outside the model.")
            edge(entity, kind, target, ontology=True)


def project(dataset, rdfstore):
    nodes, edges = {}, set()
    names = rdfstore.named_graphs(dataset)
    for name in names:
        if not name.endswith("/annotations"):
            continue
        model = URIRef(name.removesuffix("/annotations"))
        export = Graph().parse(data=rdfstore.nt_bytes(dataset, ox.NamedNode(f"{model}/export")), format="nt")
        layer = Graph().parse(data=rdfstore.nt_bytes(dataset, ox.NamedNode(name)), format="nt")
        add_model(export, layer, model, nodes, edges)
    return {
        "nodes": [nodes[uri] for uri in sorted(nodes)],
        "edges": [{"s": source, "t": kind, "o": target, "ontology": ontology, "p": dict(props)}
                  for source, kind, target, ontology, props in sorted(edges)],
    }


def plan(bundle, index, model_dataset, model_sha256, *, preview=False):
    reference, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    dataset = read_model_dataset(model_dataset, model_sha256, rdfstore)
    if set(rdfstore.named_graphs(reference)) & set(rdfstore.named_graphs(dataset)):
        raise ValueError("Model graph names must be separate from the reference package.")
    return {"source_commit": commit, "preview": preview, "model_dataset_sha256": model_sha256,
            **project(dataset, rdfstore)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--model-dataset", type=Path, required=True)
    parser.add_argument("--model-sha256", required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        result = plan(args.release_tree, args.index, args.model_dataset, args.model_sha256,
                      preview=args.preview)
    except (OSError, KeyError, ValueError, SyntaxError, UniquenessError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
