"""The working Core's release identity, as the issued 1.0.0 package carries it, and staging for a Core built before it."""

from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

PREDECESSOR_HEADER = URIRef("https://w3id.org/mpc/ontology/modules/core")
RELEASE_HEADER = URIRef("https://w3id.org/ds-bp/ontology/modules/core")
DECISION_OWNER = URIRef("https://w3id.org/ds-bp/ontology/agents/core-ontology-decision-owner")
WORKING_RIGHTS = Literal("Pre-release working copy. On release this module is licensed under CC BY 4.0.", lang="en")
# Version, issue and rights values belong to a package; the assembler writes them (B72).
PACKAGE_METADATA = (OWL.priorVersion, OWL.versionIRI, OWL.versionInfo, DCTERMS.issued, DCTERMS.modified,
                    DCTERMS.rights)
STAGE = Path(__file__).resolve().parent.parent / "B70-core-release-shapes/stage_core.py"


def give_release_identity(graph):
    """Move the header to the release IRI, drop the predecessor's version and rights, and name the creator office."""
    if set(graph.subjects(RDF.type, OWL.Ontology)) != {PREDECESSOR_HEADER}:
        raise ValueError("Expected the working Core to declare the predecessor's header.")
    for triple in list(graph):
        if PREDECESSOR_HEADER in triple:
            graph.remove(triple)
            subject, predicate, value = (RELEASE_HEADER if term == PREDECESSOR_HEADER else term for term in triple)
            if subject == RELEASE_HEADER and predicate in PACKAGE_METADATA:
                continue
            graph.add((subject, predicate, value))
    if set(graph.objects(RELEASE_HEADER, DCTERMS.creator)) != {Literal("The decision owner")}:
        raise ValueError("Expected the inherited creator label.")
    graph.set((RELEASE_HEADER, DCTERMS.creator, DECISION_OWNER))
    graph.add((DECISION_OWNER, RDF.type, DCTERMS.Agent))
    graph.add((DECISION_OWNER, RDFS.label, Literal("Core ontology decision owner", lang="en")))
    graph.add((RELEASE_HEADER, DCTERMS.rights, WORKING_RIGHTS))
    if any("w3id.org/mpc/" in str(term) for triple in graph for term in triple):
        raise ValueError("A predecessor IRI is left in the working Core.")


def stage_history(graph):
    """Stage a Core that an earlier batch built, before the working Core carried the release header."""
    if (PREDECESSOR_HEADER, RDF.type, OWL.Ontology) in graph:
        graph = Graph() + graph
        give_release_identity(graph)
    return runpy.run_path(str(STAGE))["prepare_core"](graph)
