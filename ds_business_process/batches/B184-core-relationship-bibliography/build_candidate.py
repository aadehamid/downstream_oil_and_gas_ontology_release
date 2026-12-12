"""Apply the approved bibliography and scope notes to four Core relationships."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B183-finance-energy-statistics/build_candidate.py"))
PUBLISHER_CORRECTION = "osha-1904-31-2025-publisher-corrected"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    patch = Graph().parse(HERE / "relationship-evidence.ttl")
    if patch & graph:
        raise ValueError("The relationship bibliography patch overlaps the preceding Core graph.")

    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        correction, = (record for record in csv.DictReader(stream) if record["key"] == PUBLISHER_CORRECTION)
    corrected_source = URIRef(correction["url"])
    former_publisher = Literal("U.S. Government Publishing Office", lang="en")
    if graph.value(corrected_source, DCTERMS.publisher, any=False) != former_publisher:
        raise ValueError("Expected the historical CFR publisher before applying the correction.")

    graph += patch
    graph.set((corrected_source, DCTERMS.publisher, Literal(correction["publisher"], lang="en")))
    approved |= {str(subject) for subject in patch.subjects()} | {str(corrected_source)}
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
