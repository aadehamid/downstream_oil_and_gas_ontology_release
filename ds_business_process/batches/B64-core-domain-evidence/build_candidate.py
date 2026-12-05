"""Add verified evidence links for three business-domain concepts."""

import argparse
from collections import defaultdict
import csv
from datetime import date
from pathlib import Path
import re
import sys

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
WORKING_CORE = HERE.parents[1] / "ontology/core/core.ttl"
DOMAIN_PREFIX = "https://w3id.org/ds-bp/ontology/business-domain/"
DOMAIN_SCHEME = URIRef("https://w3id.org/ds-bp/ontology/BusinessDomain")
DOMAINS = {"commercial", "marketing", "it-services"}
EDGAR_FILING = re.compile(r"https://www\.sec\.gov/Archives/edgar/data/(\d+)/\d{18}/[^/]+\.htm")
ISSUERS = {
    "1035002": "Valero Energy Corporation",
    "1510295": "Marathon Petroleum Corporation",
    "1534504": "PBF Energy Inc.",
    "1534701": "Phillips 66",
}

sys.path.insert(0, str(HERE.parents[1] / "validation"))
from dsbp_checks import _public  # noqa: E402


def enrich(graph: Graph, rows: list[dict] | None = None) -> None:
    if rows is None:
        with (HERE / "source-evidence.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
    issuers = defaultdict(set)
    additions = set()
    for row in rows:
        domain = row["domain"]
        term = URIRef(DOMAIN_PREFIX + domain)
        source = URIRef(row["source"])
        if (domain not in DOMAINS or (term, RDF.type, SKOS.Concept) not in graph
                or (term, SKOS.inScheme, DOMAIN_SCHEME) not in graph):
            raise ValueError(f"Unknown business-domain concept: {term}")
        if (source, RDF.type, DCTERMS.BibliographicResource) not in graph:
            raise ValueError(f"Source must already be registered in the core: {source}")
        match = EDGAR_FILING.fullmatch(str(source))
        if not match or match[1] not in ISSUERS:
            raise ValueError(f"Expected a filing from a verified independent issuer: {source}")
        if {str(value) for value in graph.objects(source, DCTERMS.publisher)} != {ISSUERS[match[1]]}:
            raise ValueError(f"Filing publisher does not match its issuer: {source}")
        if _public(graph, source):
            raise ValueError(f"The filing needs complete public source metadata: {source}")
        if match[1] in issuers[domain]:
            raise ValueError(f"Duplicate issuer assigned to {term}: {source}")
        if not all(row[field].strip() for field in ("section", "passage", "claim")):
            raise ValueError(f"Incomplete reviewed evidence for {term}")
        try:
            checked = date.fromisoformat(row["checked"])
        except ValueError as error:
            raise ValueError(f"Invalid evidence access date for {term}") from error
        if row["checked"] != checked.isoformat():
            raise ValueError(f"Invalid evidence access date for {term}")
        issuers[domain].add(match[1])
        additions.add((term, DCTERMS.source, source))
    if issuers.keys() != DOMAINS or any(len(ciks) != 3 for ciks in issuers.values()):
        raise ValueError("Each affected domain needs three independent filing issuers.")
    for triple in additions:
        graph.add(triple)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, default=WORKING_CORE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    graph = Graph().parse(args.core)
    enrich(graph)
    graph.serialize(args.out, format="turtle")
