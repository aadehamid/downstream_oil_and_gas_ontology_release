"""Shared identity and reference checks for the process authority exports."""

from pathlib import Path
import re

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
DS = Namespace("https://w3id.org/ds-bp/ontology/")
CORE_SCHEMES = {DS["modules/core"], URIRef("https://w3id.org/mpc/ontology/modules/core")}


def deprecated(graph, node):
    flag = graph.value(node, OWL.deprecated, any=False)
    if flag is None:
        return False
    if (not isinstance(flag, Literal) or flag.datatype != XSD.boolean or flag.ill_typed
            or type(flag.toPython()) is not bool):
        raise ValueError(f"Invalid deprecation flag: {node}")
    return flag.toPython()


def core_scheme(core):
    headers = set(core.subjects(RDF.type, OWL.Ontology))
    if len(headers) == 1:
        scheme, = headers
        if scheme in CORE_SCHEMES and (scheme, RDF.type, SKOS.ConceptScheme) in core:
            return scheme
    raise ValueError("Expected one recognized Core ontology and concept scheme.")


def literal(graph, node, predicate, *, required=True):
    value = graph.value(node, predicate, any=False)
    if value is None and not required:
        return None
    if not is_text(value):
        raise ValueError(f"{node} needs non-empty text for {predicate}")
    return str(value)


def is_text(value):
    return (isinstance(value, Literal) and value.datatype in {None, XSD.string, RDF.langString}
            and bool(str(value).strip()))


def refs(graph, node, predicate):
    targets = set(graph.objects(node, predicate))
    if any(not isinstance(target, URIRef) for target in targets):
        raise ValueError(f"{node} has a non-IRI target for {predicate}")
    return sorted(targets)


def process_identity(core, node, scheme):
    ident = literal(core, node, SKOS.notation)
    value = core.value(node, DS.taxonomyLevel, any=False)
    level = value.toPython() if isinstance(value, Literal) else None
    if (not re.fullmatch(r"DSBP-P-[0-9]{6}", ident) or node != DS[f"process/{ident}"]
            or (node, RDF.type, SKOS.Concept) not in core or refs(core, node, SKOS.inScheme) != [scheme]
            or type(level) is not int or level < 0):
        raise ValueError(f"Invalid Core concept identity or level: {node}")
    return ident, level


def core_processes(core, scheme):
    processes = set(core.subjects(SKOS.inScheme, scheme)) | set(core.subjects(DS.taxonomyLevel, None))
    processes.update(node for node in core.subjects(unique=True)
                     if isinstance(node, URIRef) and node.startswith(DS["process/"]))
    return processes


def core_parents(core, scheme, levels):
    """Map active Core concepts to their asserted parent, with None for a root."""
    declared_roots = set(refs(core, scheme, SKOS.hasTopConcept))
    inverse_roots = set(core.subjects(SKOS.topConceptOf, scheme))
    if (declared_roots | inverse_roots) - levels.keys():
        raise ValueError("The Core scheme names a root outside the active hierarchy.")
    parents_by_node = {}
    for node, level in levels.items():
        parents = refs(core, node, SKOS.broader)
        top = refs(core, node, SKOS.topConceptOf)
        if level == 0:
            if parents or top != [scheme] or node not in declared_roots:
                raise ValueError(f"Invalid Core root: {node}")
            parents_by_node[node] = None
        elif top or node in declared_roots:
            raise ValueError(f"A non-root Core concept is declared a top concept: {node}")
        elif len(parents) != 1 or levels.get(parents[0]) != level - 1:
            raise ValueError(f"Core concept requires one direct parent at the preceding level: {node}")
        else:
            parents_by_node[node] = parents[0]
    if declared_roots != inverse_roots:
        raise ValueError("The Core scheme names a root outside the active hierarchy.")
    return parents_by_node
