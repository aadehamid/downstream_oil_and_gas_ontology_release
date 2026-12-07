"""Build an offline Neo4j row plan from the reviewed Logical Model graph pair."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import pyoxigraph as ox
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.exceptions import UniquenessError
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH
from rdflib.plugins.parsers.ntriples import ParseError

from load_fuseki import read_model_dataset, release_dataset

DS = Namespace("https://w3id.org/ds-bp/ontology/")
ER = Namespace("https://www.erstudio.com/semanticmodel/")


def local_name(iri):
    return re.split(r"[#/:]", str(iri))[-1]


def named_values(values, subject, predicate):
    values = set(values)
    if not all(isinstance(value, URIRef) for value in values):
        raise ValueError(f"{subject}: {predicate} requires named IRIs.")
    return sorted(map(str, values))


def metadata(graph, subject, *sources):
    terms = {(predicate, value) for resource in (subject, *sources)
             for predicate, value in graph.predicate_objects(resource)
             if isinstance(value, Literal)}
    result = {"literals": sorted(f"{predicate.n3()} {value.n3()}" for predicate, value in terms)}
    for field, predicate in (("name", RDFS.label), ("description", DCTERMS.description),
                             ("erstudio_id", DCTERMS.identifier), ("created", DCTERMS.created), ("message", SH.message)):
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
    model_props = metadata(layer, model)
    model_props.pop("erstudio_id")
    add_node(nodes, model, "Model", {**model_props, "slug": str(slug)}, None)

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
        datatypes = named_values(export.objects(attribute, RDFS.range), attribute, RDFS.range)
        terms = named_values((term for source in sources for term in export.objects(source, ER.businessTerm)),
                             attribute, ER.businessTerm)
        if datatypes:
            names = sorted({local_name(iri) for iri in datatypes})
            props["datatype"] = names[0] if len(names) == 1 else names
            props["datatypes"] = datatypes
        if terms:
            props["business_term"] = terms[0] if len(terms) == 1 else terms
        add_node(nodes, attribute, "Attribute", props, str(slug))
        for entity in owners:
            edge(entity, "HAS_ATTRIBUTE", attribute)

    add_keys(export, layer, model, entities, attribute_owners, nodes, edge)
    add_relationships(export, entities, edge)

    for predicate, kind in ((DS.sourceSystem, "SOURCE_SYSTEM"), (DS.describes, "DESCRIBES"),
                            (DS.implementedBy, "IMPLEMENTED_BY")):
        for entity, target in layer.subject_objects(predicate):
            if entity not in entities:
                raise ValueError(f"{model}: {kind} source is outside the model.")
            edge(entity, kind, target, ontology=True)


def add_keys(export, layer, model, entities, attribute_owners, nodes, edge):
    source_keys = {}
    for shape in set(export.subjects(ER.keyType, None)):
        if not isinstance(shape, URIRef):
            raise ValueError(f"{model}: export key shape must have an IRI.")
        source_keys[URIRef(f"{model}/key/{sha256(str(shape).encode()).hexdigest()}")] = shape
    keys = set(layer.objects(None, DS.logicalKey))
    if keys != set(source_keys) or keys != set(layer.subjects(DS.keyAttributes, None)):
        raise ValueError(f"{model}: the annotation keys differ from the export.")
    for key, shape in source_keys.items():
        entity = layer.value(None, DS.logicalKey, key, any=False)
        kind = layer.value(key, DS.logicalKeyKind, any=False)
        attributes = list(ordered_key(layer, key))
        if (entity not in entities or not isinstance(kind, URIRef) or not attributes
                or len(set(attributes)) != len(attributes)
                or any(entity not in attribute_owners.get(attribute, ()) for attribute in attributes)):
            raise ValueError(f"{key}: key must name distinct attributes of its entity.")
        key_type = export.value(shape, ER.keyType, any=False)
        kinds = {ER.PrimaryKey: DS["logical-key/primary"], ER.AlternateKey: DS["logical-key/alternate"]}
        paths = {export.value(field, SH.path, any=False) for field in export.objects(shape, SH.property)}
        if (entity != export.value(shape, SH.targetClass, any=False)
                or kinds.get(key_type) != kind or paths != set(attributes)):
            raise ValueError(f"{key}: key definition differs from the export.")
        add_node(nodes, key, "Key", {**metadata(export, shape), "name": local_name(shape),
                                     "source_key": str(shape), "key_type": local_name(key_type),
                                     "key_kind": str(kind)}, str(model).rsplit("/", 1)[-1])
        edge(entity, "HAS_KEY", key)
        for position, attribute in enumerate(attributes, 1):
            edge(key, "ON_ATTRIBUTE", attribute, position=position)


def add_relationships(export, entities, edge):
    relationships = {}
    for prop in export.subjects(RDF.type, OWL.ObjectProperty):
        domains = set(export.objects(prop, RDFS.domain)) & entities
        ranges = set(export.objects(prop, RDFS.range)) & entities
        if domains and ranges:
            if not isinstance(prop, URIRef):
                raise ValueError("A projected object property must have an IRI.")
            relationships[prop] = domains, ranges
    for prop, (domains, ranges) in relationships.items():
        outgoing = set(export.objects(prop, OWL.inverseOf))
        incoming = set(export.subjects(OWL.inverseOf, prop))
        twins = {inverse for inverse in outgoing | incoming
                 if inverse != prop and relationships.get(inverse) == (ranges, domains)}
        if len(twins) > 1:
            raise ValueError(f"{prop}: ambiguous inverse relationships.")
        if twins:
            twin, = twins
            if twin in outgoing and (twin not in incoming or twin < prop):
                continue
        labels = sorted(map(str, export.objects(prop, RDFS.label)))
        props = {"uri": str(prop)}
        if labels:
            props["name"] = labels[0]
        for source in domains:
            for target in ranges:
                edge(source, "RELATES_TO", target, **props)


def project(dataset, rdfstore):
    nodes, edges = {}, set()
    names = rdfstore.named_graphs(dataset)
    for name in names:
        if not name.endswith("/annotations"):
            continue
        model = URIRef(name.removesuffix("/annotations"))
        try:
            export = Graph().parse(data=rdfstore.nt_bytes(dataset, ox.NamedNode(f"{model}/export")), format="nt")
            layer = Graph().parse(data=rdfstore.nt_bytes(dataset, ox.NamedNode(name)), format="nt")
            add_model(export, layer, model, nodes, edges)
        except (UniquenessError, ParseError) as error:
            raise ValueError(f"{model}: ambiguous property or unreadable RDF in the selected model.") from error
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
    except (OSError, KeyError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
