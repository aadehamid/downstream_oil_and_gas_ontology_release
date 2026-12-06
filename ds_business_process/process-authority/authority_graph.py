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
    if not isinstance(value, Literal) or not str(value).strip():
        raise ValueError(f"{node} needs non-empty text for {predicate}")
    return str(value)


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
