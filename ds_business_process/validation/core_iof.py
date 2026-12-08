"""Verify the Core metadata comparisons against the pinned publisher graphs."""

import csv
import gzip
import hashlib
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, SKOS

EVIDENCE = Path(__file__).resolve().parents[1] / "batches/B198-approved-integration-iof"
CORE = "https://w3id.org/ds-bp/ontology/"
IOF = "https://spec.industrialontologies.org/ontology/"
SOURCES = {
    "supply-chain": ("supplychain/SupplyChain/", "adb4d7c36662d444d8d0b0727417919d823e0fd18f413d9c65bc69a4cbd4183f"),
    "maintenance": ("maintenance/Maintenance/", "c15fc17110c311e0d985bf4860fa298b464bebee0d1aee698cb17550248802ef"),
}
APPROVED = {
    ("dsbp:process/DSBP-P-000122", "iof:InventoryManagementProcess"): "supply-chain",
    ("dsbp:process/DSBP-P-000682", "iof:LogisticsProcess"): "supply-chain",
    ("dsbp:process/DSBP-P-000739", "iof:MaintenanceProcess"): "maintenance",
    ("dsbp:process/DSBP-P-000904", "iof:ReceivingProcess"): "supply-chain",
}


def publisher_graph(module):
    path, digest = SOURCES[module]
    data = gzip.decompress((EVIDENCE / f"iof-{module}.rdf.gz").read_bytes())
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"IOF {module} source does not match its pinned SHA-256.")
    graph = Graph().parse(data=data, format="xml")
    if (URIRef(IOF + path), OWL.versionIRI, URIRef(IOF + "202603/" + path)) not in graph:
        raise ValueError(f"IOF {module} version does not match release 202603.")
    return graph


def verify(content, core):
    """Check the approved pairs, metadata namespaces and endpoint types."""
    lines = content.decode("utf-8").splitlines()
    findings = []
    namespaces = [line for line in lines if line.startswith("#")
                  and line.lstrip("# ").startswith(("dsbp:", "iof:"))]
    if sorted(namespaces) != sorted([f"#  dsbp: {CORE}", f"#  iof: {IOF}construct/"]):
        findings.append("Core IOF mapping CURIEs do not use the approved namespaces.")
    rows = list(csv.DictReader((line for line in lines if line and not line.startswith("#")), delimiter="\t"))
    pairs = [(row.get("subject_id"), row.get("object_id")) for row in rows]
    if len(pairs) != len(APPROVED) or set(pairs) != set(APPROVED):
        findings.append("Core IOF mappings must contain each of the four approved pairs once.")
    graphs = {module: publisher_graph(module) for module in SOURCES}
    for row, (subject, target) in zip(rows, pairs):
        if (subject, target) not in APPROVED:
            continue
        module = APPROVED[subject, target]
        if row["predicate_id"] != "skos:relatedMatch":
            findings.append(f"Core IOF mapping for {subject} must use skos:relatedMatch.")
        local = URIRef(CORE + subject.removeprefix("dsbp:"))
        remote = URIRef(IOF + "construct/" + target.removeprefix("iof:"))
        if (local, RDF.type, SKOS.Concept) not in core or (local, OWL.deprecated, Literal(True)) in core:
            findings.append(f"Core IOF mapping subject {subject} must resolve to a current Core concept.")
        if (remote, RDF.type, OWL.Class) not in graphs[module]:
            findings.append(f"Core IOF mapping target {target} must resolve to a class in IOF {module}.")
    return findings
