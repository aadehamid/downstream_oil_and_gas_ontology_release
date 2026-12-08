"""Verify the two KPI metadata associations against the pinned KPIOnto source."""

import csv
from hashlib import sha256

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF
import yaml

KPI = Namespace("https://w3id.org/ds-bp/ontology/")
KPIONTO = Namespace("http://w3id.org/kpionto/")
COMMIT = "1c36644a40123447fb6469b9832865b4b4c2f7ba"
SOURCE_SHA256 = "1cb6a3a81ecaeb76d2ef592181d80339ce98c09bac60f8558e8f37a0b7cebef2"
APPROVED = {
    ("dsbp:MeasureDefinition", "skos:relatedMatch", "kpionto:Indicator"),
    ("dsbp:MeasureComponent", "skos:relatedMatch", "kpionto:FormulaArgument"),
}


def verify(content: bytes, kpi: Graph, publisher_bytes: bytes) -> list[str]:
    """Check the metadata and both graphs without importing publisher triples."""
    if sha256(publisher_bytes).hexdigest() != SOURCE_SHA256:
        return ["V2: KPIOnto publisher graph does not match the pinned SHA-256."]
    publisher = Graph().parse(data=publisher_bytes, format="turtle")
    if (URIRef(KPIONTO), OWL.versionInfo, Literal("Revision: 2.0.0")) not in publisher:
        return ["V2: KPIOnto source must declare revision 2.0.0."]
    lines = content.decode("utf-8").splitlines()
    try:
        meta = yaml.safe_load("\n".join(line[1:] for line in lines if line.startswith("#")))
    except yaml.YAMLError:
        return ["V2: KPI mapping metadata must be valid YAML."]
    expected_namespaces = {"dsbp": str(KPI), "kpionto": str(KPIONTO)}
    if not isinstance(meta, dict) or meta.get("curie_map") != expected_namespaces:
        return ["V2: KPI mapping CURIEs must use the approved namespaces."]
    if meta.get("object_source_version") != f"KPIOnto 2.0.0 at {COMMIT}":
        return ["V2: KPI mapping metadata must identify the pinned KPIOnto commit."]
    rows = list(csv.DictReader((line for line in lines if line and not line.startswith("#")), delimiter="\t"))
    triples = [(row.get("subject_id"), row.get("predicate_id"), row.get("object_id")) for row in rows]
    if len(triples) != len(APPROVED) or set(triples) != APPROVED:
        return ["V2: KPI mapping table must contain each approved KPIOnto association once."]
    findings = []
    for subject, _, target in sorted(APPROVED):
        local = KPI[subject.removeprefix("dsbp:")]
        external = KPIONTO[target.removeprefix("kpionto:")]
        if (local, OWL.deprecated, Literal(True)) in kpi:
            findings.append(f"V2: KPIOnto mapping subject {local} must be active.")
        for term, graph in ((local, kpi), (external, publisher)):
            if (term, RDF.type, OWL.Class) not in graph:
                findings.append(f"V2: KPIOnto mapping endpoint {term} must resolve to an OWL class.")
    if any(isinstance(term, URIRef) and str(term).startswith(str(KPIONTO)) for triple in kpi for term in triple):
        findings.append("V2: KPIOnto terms must stay in KPI mapping metadata outside the RDF graph.")
    return findings
