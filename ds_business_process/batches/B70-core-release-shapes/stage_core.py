"""Prepare the working Core graph for release packaging."""

from argparse import ArgumentParser
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

PREDECESSOR_HEADER = URIRef("https://w3id.org/mpc/ontology/modules/core")
RELEASE_HEADER = URIRef("https://w3id.org/ds-bp/ontology/modules/core")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
DECISION_OWNER = DSBP["agents/core-ontology-decision-owner"]
HISTORICAL_ANNOTATIONS = (DSBP.plannedChildNote, DSBP.priorPreferredLabel)
PACKAGE_METADATA = {OWL.priorVersion, OWL.versionIRI, OWL.versionInfo, DCTERMS.rights,
                    DCTERMS.issued, DCTERMS.modified}


def prepare_core(working: Graph, *, rehearsal=False) -> Graph:
    if not rehearsal and any(str(note).startswith("Core intake decision TRAINING-")
                             for note in working.objects(None, SKOS.changeNote)):
        raise ValueError("An approved training addition belongs only in a disposable Core rehearsal.")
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
    for annotation in HISTORICAL_ANNOTATIONS:
        if (annotation, RDF.type, OWL.AnnotationProperty) in result:
            result.remove((annotation, RDFS.range, RDF.langString))

    owner_label = Literal("The decision owner")
    inherited = {owner_label, Literal(str(owner_label), lang="en")} & set(
        result.objects(RELEASE_HEADER, DCTERMS.creator)
    )
    if inherited:
        for value in inherited:
            result.remove((RELEASE_HEADER, DCTERMS.creator, value))
        result.add((RELEASE_HEADER, DCTERMS.creator, DECISION_OWNER))
        result.add((DECISION_OWNER, RDF.type, DCTERMS.Agent))
        result.add((DECISION_OWNER, RDFS.label, Literal("Core ontology decision owner", lang="en")))

    apqc_edition = DSBP["source/apqc-pcf-7.2.2"]
    issue_date = (apqc_edition, DCTERMS.issued, Literal("2025-05-30"))
    if issue_date in result:
        result.remove(issue_date)
        result.add((apqc_edition, DCTERMS.issued, Literal("2025-05-30", datatype=XSD.date)))
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("Provide a new path for the staged Core.")
    prepare_core(Graph().parse(args.input, format="turtle")).serialize(args.out, format="turtle")
