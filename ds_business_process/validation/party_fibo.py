"""Verify the approved Party customer-account mapping against its FIBO source."""

import csv
from hashlib import sha256

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF
import yaml

DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
FIBO = Namespace("https://spec.edmcouncil.org/fibo/ontology/FBC/ProductsAndServices/ClientsAndAccounts/")
VERSION = URIRef("https://spec.edmcouncil.org/fibo/ontology/FBC/20261001/ProductsAndServices/ClientsAndAccounts/")
COMMIT = "33a92cd34285d532c158da97bb42add089f135d3"
SHA256 = "6e97f64ff985a92d43af0babd325c3a01969b91362d2d09324f030bd06e331ae"
CITATION = URIRef(
    "https://raw.githubusercontent.com/edmcouncil/fibo/master/FBC/ProductsAndServices/ClientsAndAccounts.rdf"
)
APPROVED = ("dsbp:CustomerAccount", "skos:relatedMatch", "fibo-caa:CustomerAccount", "", f"FIBO FBC/20261001 at {COMMIT}")


def verify(content, party, publisher_bytes):
    """Check the exact positive mapping, active endpoints and pinned bibliography."""
    if sha256(publisher_bytes).hexdigest() != SHA256:
        return ["V2: FIBO publisher graph does not match the pinned SHA-256."]
    publisher = Graph().parse(data=publisher_bytes, format="xml")
    if (URIRef(FIBO), OWL.versionIRI, VERSION) not in publisher:
        return ["V2: FIBO publisher graph must declare the pinned ClientsAndAccounts version."]
    lines = content.decode("utf-8").splitlines()
    try:
        metadata = yaml.safe_load("\n".join(line[1:] for line in lines if line.startswith("#")))
    except yaml.YAMLError:
        return ["V2: Party mapping metadata must be valid YAML."]
    namespaces = metadata.get("curie_map") if isinstance(metadata, dict) else None
    if not isinstance(namespaces, dict) or namespaces.get("fibo-caa") != str(FIBO) or namespaces.get("dsbp") != str(DSBP):
        return ["V2: Party mapping CURIEs must use the approved local and FIBO namespaces."]
    rows = csv.DictReader((line for line in lines if line and not line.startswith("#")), delimiter="\t")
    keys = ("subject_id", "predicate_id", "object_id", "predicate_modifier", "object_source_version")
    mappings = []
    for row in rows:
        target = row.get("object_id") or ""
        prefix, _, suffix = target.partition(":")
        namespace = namespaces.get(prefix)
        expanded = namespace + suffix if isinstance(namespace, str) else target
        if row.get("subject_id") == APPROVED[0] or expanded.startswith((str(FIBO), str(VERSION))):
            mappings.append(tuple(row.get(key) for key in keys))
    if mappings != [APPROVED]:
        return ["V2: Party must contain the sole approved FIBO customer-account association once."]
    findings = []
    local = DSBP.CustomerAccount
    if (local, RDF.type, OWL.Class) not in party or (local, OWL.deprecated, Literal(True)) in party:
        findings.append("V2: the Party CustomerAccount mapping endpoint must be an active OWL class.")
    if (FIBO.CustomerAccount, RDF.type, OWL.Class) not in publisher:
        findings.append("V2: the FIBO CustomerAccount mapping endpoint must resolve to an OWL class.")
    if ((local, DCTERMS.source, CITATION) not in party
            or set(party.objects(CITATION, DCTERMS.hasVersion)) != {Literal(f"version IRI {VERSION}", lang="en")}):
        findings.append("V2: the Party CustomerAccount citation must record the pinned FIBO version.")
    return findings


def contains_fibo_terms(graph):
    return any(isinstance(term, URIRef) and str(term).startswith((str(FIBO), str(VERSION)))
               for triple in graph for term in triple)
