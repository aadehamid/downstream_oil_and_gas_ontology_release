"""Apply the sourced finished-product scope and the approved handoffs."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B153-enterprise-risk-boundaries/build_candidate.py"))
SHARED = PRECEDING["SHARED"]
PROCESS = SHARED["PROCESS"]
SOURCE_KEYS = {
    "reladyne-chevron-distribution", "reladyne-chevron-finished-products", "parman-2024-lubricant-sale",
    "brenntag-finished-lubricants", "brenntag-exxonmobil-white-oils",
}
SOURCES = HERE.parent / "B154-lubricants-sourcing-evidence/sources.csv"


def apply(graph, approved):
    with (HERE / "scope-transitions.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["notation", "field", "before", "after"]:
            raise ValueError("Unexpected scope transition columns.")
        transitions = list(reader)
    replacements = {}
    changed = set()
    scheme = SHARED["AUTHORITY"]["core_scheme"](graph)
    for row in transitions:
        notation, name = row["notation"], row["field"]
        if None in row or None in row.values() or name not in {"definition", "scopeNote"}:
            raise ValueError("Expected a change to an approved definition or scope.")
        term = PROCESS[notation]
        SHARED["AUTHORITY"]["process_identity"](graph, term, scheme)
        if SHARED["AUTHORITY"]["deprecated"](graph, term):
            raise ValueError(f"Expected an active process for {notation}.")
        changed.add(notation)
        key = (term, SKOS[name])
        prior = Literal(row["before"], lang="en")
        revised = Literal(row["after"], lang="en")
        if key in replacements or prior not in graph.objects(*key) or not str(revised).strip() or prior == revised:
            raise ValueError(f"Expected one changed scope statement for {notation} and {name}.")
        replacements[key] = prior, revised

    with SOURCES.open(newline="", encoding="utf-8") as stream:
        sources = [row for row in csv.DictReader(stream, strict=True) if row["key"] in SOURCE_KEYS]
    if len(sources) != len(SOURCE_KEYS) or {row["key"] for row in sources} != SOURCE_KEYS:
        raise ValueError("The reviewed finished-lubricant source records differ.")
    urls = {row["url"] for row in sources}
    if len(urls) != len(sources) or urls & approved or {URIRef(url) for url in urls} & graph.all_nodes():
        raise ValueError("Expected distinct source records that the working Core does not already own.")

    for (term, predicate), (prior, revised) in replacements.items():
        graph.remove((term, predicate, prior))
        graph.add((term, predicate, revised))
        graph.add((term, SKOS.changeNote, Literal("DSBP-DEC-0271 clarifies lubricants responsibilities.", lang="en")))
    for row in sources:
        source = URIRef(row["url"])
        graph.add((source, RDF.type, DCTERMS.BibliographicResource))
        for field, predicate in (
            ("title", DCTERMS.title), ("publisher", DCTERMS.publisher), ("version", DCTERMS.hasVersion),
        ):
            graph.add((source, predicate, Literal(row[field], lang="en")))
        if row["issued"]:
            graph.add((source, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
        graph.add((source, SHARED["DS"].accessDate, Literal(row["access_date"], datatype=XSD.date)))
        for notation in ("DSBP-P-000712", "DSBP-P-000820"):
            graph.add((PROCESS[notation], DCTERMS.source, source))
    return approved | urls | changed


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    approved = apply(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
