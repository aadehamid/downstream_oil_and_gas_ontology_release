"""Add the approved petrochemical production processes to the reproducible Core."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B113-research-partner-authority/build_candidate.py"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(DS + "process/")
ADDITIONS = ("DSBP-P-000891", "DSBP-P-000892")


def apply(graph, approved):
    patch = Graph().parse(HERE / "add.ttl")
    processes = {PROCESS[identifier] for identifier in ADDITIONS}
    if set(patch.subjects(RDF.type, SKOS.Concept)) != processes:
        raise ValueError("Expected the two approved petrochemical processes.")
    if set(ADDITIONS) & approved or graph.all_nodes() & processes:
        raise ValueError("The petrochemical process identifiers are already in use.")
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    source_urls = {row["url"] for row in records}
    if {URIRef(url) for url in source_urls} != set(patch.objects(None, DCTERMS.source)):
        raise ValueError("The production evidence and source records differ.")
    for row in records:
        source = URIRef(row["url"])
        if (source, None, None) in graph:
            raise ValueError(f"A source record already exists: {source}")
        patch.add((source, RDF.type, DCTERMS.BibliographicResource))
        patch.add((source, DS.accessDate, Literal(row["access_date"], datatype=XSD.date)))
        for field, predicate in (("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
                                 ("version", DCTERMS.hasVersion)):
            patch.add((source, predicate, Literal(row[field], lang="en")))
        if row["issued"]:
            patch.add((source, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
    for triple in patch:
        graph.add(triple)
    approved.update(ADDITIONS, source_urls)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    apply(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    market = runpy.run_path(str(PREVIOUS))["MARKET"]
    writer = runpy.run_path(str(market))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
