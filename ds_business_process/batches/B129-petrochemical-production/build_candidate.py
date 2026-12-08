"""Add the approved petrochemical production processes to the reproducible Core."""

import argparse
import csv
from datetime import date
from pathlib import Path
import runpy
from urllib.parse import urlsplit

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B113-research-partner-authority/build_candidate.py"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(DS + "process/")
ADDITIONS = ("DSBP-P-000891", "DSBP-P-000892")
PARENT = PROCESS["DSBP-P-000713"]
CORE_SCHEME = URIRef("https://w3id.org/mpc/ontology/modules/core")
AUTHORITY = runpy.run_path(str(HERE.parents[1] / "process-authority/authority_graph.py"))
SOURCE_CHECKS = runpy.run_path(str(HERE.parents[1] / "validation/dsbp_checks.py"))
SOURCE_FIELDS = ["key", "url", "title", "publisher", "version", "issued", "access_date", "tier", "kind"]


def apply_process_additions(graph, approved, folder, identifiers, parent, *, expected_level=2):
    patch = Graph().parse(folder / "add.ttl")
    processes = {PROCESS[identifier] for identifier in identifiers}
    if set(patch.subjects()) != processes or set(patch.subjects(RDF.type, SKOS.Concept)) != processes:
        raise ValueError("Expected only the approved process additions.")
    if set(identifiers) & approved or graph.all_nodes() & processes:
        raise ValueError("The process identifiers are already in use.")
    if (parent, SKOS.inScheme, CORE_SCHEME) not in graph:
        raise ValueError("The approved parent is absent from the working Core.")
    _, level = AUTHORITY["process_identity"](graph, parent, CORE_SCHEME)
    if level != expected_level - 1 or AUTHORITY["deprecated"](graph, parent):
        raise ValueError(f"Expected an active Level {expected_level - 1} parent in Core.")
    for process in processes:
        _, level = AUTHORITY["process_identity"](patch, process, CORE_SCHEME)
        if level != expected_level or (process, OWL.deprecated, None) in patch:
            raise ValueError(f"Expected an active Level {expected_level} process in the patch.")
        if set(patch.objects(process, SKOS.broader)) != {parent}:
            raise ValueError("Expected only the approved direct parent.")
        for predicate in (SKOS.prefLabel, SKOS.definition, SKOS.scopeNote):
            AUTHORITY["literal"](patch, process, predicate)
            if patch.value(process, predicate).language != "en":
                raise ValueError(f"{process} needs English text for {predicate}.")
        if not any(patch.objects(process, DCTERMS.source)):
            raise ValueError("A process lacks a public source.")
    with (folder / "sources.csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != SOURCE_FIELDS:
            raise ValueError("Unexpected process source columns.")
        records = list(reader)
    if any(None in row or None in row.values() for row in records):
        raise ValueError("Malformed process source record.")
    source_urls = {row["url"] for row in records}
    if len(source_urls) != len(records):
        raise ValueError("The source records repeat a URL.")
    if len({row["key"] for row in records}) != len(records):
        raise ValueError("The source records repeat a key.")
    if {URIRef(url) for url in source_urls} != set(patch.objects(None, DCTERMS.source)):
        raise ValueError("The cited evidence and source records differ.")
    graph_nodes = graph.all_nodes()
    for row in records:
        if any(not row[field].strip() for field in SOURCE_FIELDS if field != "issued"):
            raise ValueError("A process source lacks citation metadata.")
        if any(value != value.strip() for value in row.values()) or row["tier"] not in {"1", "2", "3", "4", "5"}:
            raise ValueError("Expected trimmed citation metadata and a recognized evidence tier.")
        address = row["url"]
        uri = urlsplit(address)
        if (any(char.isspace() for char in address) or uri.scheme not in {"https", "http"} or not uri.hostname
                or SOURCE_CHECKS["MINTED"].match(address) or SOURCE_CHECKS["INTERNAL_SOURCE"].search(address)):
            raise ValueError("Expected a public process source URL.")
        dates = {field: date.fromisoformat(row[field]).isoformat() for field in ("access_date", "issued") if row[field]}
        if any(row[field] != normalized for field, normalized in dates.items()):
            raise ValueError("Source dates must use YYYY-MM-DD.")
        source = URIRef(address)
        if source in graph_nodes or address in approved:
            raise ValueError(f"A source record already exists: {source}")
        patch.add((source, RDF.type, DCTERMS.BibliographicResource))
        patch.add((source, DS.accessDate, Literal(dates["access_date"], datatype=XSD.date)))
        for field, predicate in (("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
                                 ("version", DCTERMS.hasVersion)):
            patch.add((source, predicate, Literal(row[field], lang="en")))
        if "issued" in dates:
            patch.add((source, DCTERMS.issued, Literal(dates["issued"], datatype=XSD.date)))
    for triple in patch:
        graph.add(triple)
    return approved.union(identifiers, source_urls)


def apply(graph, approved):
    return apply_process_additions(graph, approved, HERE, ADDITIONS, PARENT)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    approved = apply(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    market = runpy.run_path(str(PREVIOUS))["MARKET"]
    writer = runpy.run_path(str(market))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
