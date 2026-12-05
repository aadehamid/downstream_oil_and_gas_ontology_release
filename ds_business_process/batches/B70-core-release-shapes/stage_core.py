"""Prepare the working Core graph for release packaging."""

from argparse import ArgumentParser
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

PREDECESSOR_HEADER = URIRef("https://w3id.org/mpc/ontology/modules/core")
RELEASE_HEADER = URIRef("https://w3id.org/ds-bp/ontology/modules/core")
PACKAGE_METADATA = {OWL.priorVersion, OWL.versionIRI, OWL.versionInfo, DCTERMS.rights,
                    DCTERMS.issued, DCTERMS.modified}


def prepare_core(working: Graph) -> Graph:
    headers = set(working.subjects(RDF.type, OWL.Ontology))
    if headers not in ({PREDECESSOR_HEADER}, {RELEASE_HEADER}):
        raise ValueError("The selected Core source must declare one recognized ontology header.")
    header = next(iter(headers))
    result = Graph()
    for prefix, namespace in working.namespaces():
        result.bind(prefix, namespace)
    for triple in working:
        subject, predicate, _ = triple
        if subject == header and predicate in PACKAGE_METADATA:
            continue
        result.add(tuple(RELEASE_HEADER if term == header else term for term in triple))
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("Provide a new path for the staged Core.")
    prepare_core(Graph().parse(args.input, format="turtle")).serialize(args.out, format="turtle")
