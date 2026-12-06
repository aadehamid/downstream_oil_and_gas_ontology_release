"""Reference table classes and properties supported by the selected packages."""

import re
from collections import defaultdict

from rdflib import Graph, Literal, URIRef

SKOS = "http://www.w3.org/2004/02/skos/core#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
XSD = "http://www.w3.org/2001/XMLSchema#"
DCTERMS = "http://purl.org/dc/terms/"
STANDARD_PREFIXES = {"rdf": RDF, "rdfs": RDFS, "owl": OWL, "xsd": XSD, "skos": SKOS, "dcterms": DCTERMS}
# The properties any reference table may pick, beside those the ontology defines: (label, kind, datatype, range).
STANDARD = {SKOS + "definition": ("definition", "text", "", ""),
            SKOS + "altLabel": ("other name", "text", "", ""),
            SKOS + "notation": ("code", "typed", XSD + "string", ""),
            DCTERMS + "source": ("source document", "item", "", DCTERMS + "BibliographicResource"),
            DCTERMS + "date": ("date", "typed", XSD + "date", ""),
            SKOS + "inScheme": ("list it is in", "item", "", SKOS + "ConceptScheme")}
GENERAL = {SKOS + "Concept", OWL + "Thing", RDFS + "Resource"}   # a property of these is no property of a class's own
# The modules whose classes a reference table does not offer, and why. Their items come through a form of their own,
# from the process authority, or are records kept outside the ontology.
NOT_OFFERED = {
    "core", "kpi", "system", "organization", "data-product", "value-stream",
    "integration", "technical-graph", "logical-model",
}


class ReferenceSchema:
    def __init__(self, graphs, namespace):
        self.graphs = graphs
        self.union = Graph()
        bound = defaultdict(set)
        for graph in graphs.values():
            self.union += graph
            for prefix, uri in graph.namespaces():
                bound[prefix].add(str(uri))
        self.prefixes = dict(STANDARD_PREFIXES)
        for prefix, candidates in bound.items():
            if len(candidates) != 1 or prefix in self.prefixes or prefix in {"term", "item"}:
                continue
            uri = next(iter(candidates))
            if uri.startswith(namespace):
                self.prefixes[prefix] = uri

    def curie(self, iri):
        """An IRI as prefix:name, or None when no prefix of the release writes it."""
        fits = [(len(ns), p) for p, ns in self.prefixes.items()
                if str(iri).startswith(ns) and re.fullmatch(r"[A-Za-z0-9_.-]+", str(iri)[len(ns):])]
        if not fits:
            return None
        n, prefix = max(fits)
        return f"{prefix}:{str(iri)[n:]}"

    def label(self, iri):
        for p in (SKOS + "prefLabel", RDFS + "label", DCTERMS + "title"):
            values = sorted(str(o) for o in self.union.objects(URIRef(iri), URIRef(p)))
            if values:
                return values[0]
        return str(iri).rstrip("/").rsplit("/", 1)[-1]

    def deprecated(self, iri):
        return (URIRef(iri), URIRef(OWL + "deprecated"), Literal(True)) in self.union

    def supers(self, cls):
        """The class and every class above it."""
        out, todo = set(), [URIRef(cls)]
        while todo:
            c = todo.pop()
            if str(c) not in out:
                out.add(str(c))
                todo += list(self.union.objects(c, URIRef(RDFS + "subClassOf")))
        return out


def offered_classes(release):
    """Offer defined classes with examples in the selected packages."""
    out = []
    for module, g in sorted(release.graphs.items()):
        if module in NOT_OFFERED:
            continue
        for c in sorted(set(g.subjects(URIRef(RDF + "type"), URIRef(OWL + "Class")))):
            if not isinstance(c, URIRef) or release.deprecated(c) or (c, URIRef(SKOS + "definition"), None) not in g:
                continue
            if (None, URIRef(RDF + "type"), c) not in release.union:
                continue
            curie = release.curie(c)
            if curie:
                out.append({"id": str(c), "label": f"{release.label(c)} ({curie})", "module": module})
    return out


def offered_properties(release, classes=None):
    """The properties a reference table may pick: the standard few, and each property of the release with a name,
    one domain that is an offered class or a class above one, and a range a value can be written for."""
    classes = offered_classes(release) if classes is None else classes
    above = set()
    for c in classes:
        above |= release.supers(c["id"]) - GENERAL
    out = [{"id": iri, "label": f"{label} ({release.curie(iri)})", "kind": kind, "datatype": datatype, "range": rng,
            "domain": ""} for iri, (label, kind, datatype, rng) in STANDARD.items()]
    for kind_class, kind in ((OWL + "ObjectProperty", "item"), (OWL + "DatatypeProperty", "typed")):
        for p in sorted(set(release.union.subjects(URIRef(RDF + "type"), URIRef(kind_class)))):
            domains = sorted(str(d) for d in release.union.objects(p, URIRef(RDFS + "domain")))
            ranges = sorted(str(r) for r in release.union.objects(p, URIRef(RDFS + "range")))
            curie = release.curie(p)
            if not curie or release.deprecated(p) or len(domains) != 1 or domains[0] not in above or len(ranges) > 1 \
                    or not (p, URIRef(RDFS + "label"), None) in release.union:
                continue
            rng = ranges[0] if ranges else ""
            if kind == "typed":
                k, datatype = ("text", "") if rng in ("", RDF + "langString") else ("typed", rng)
                if k == "typed" and not rng.startswith(XSD):
                    continue
                out.append({"id": str(p), "label": f"{release.label(p)} ({curie})", "kind": k, "datatype": datatype,
                            "range": "", "domain": domains[0]})
            else:
                out.append({"id": str(p), "label": f"{release.label(p)} ({curie})", "kind": "item", "datatype": "",
                            "range": rng, "domain": domains[0]})
    return out
