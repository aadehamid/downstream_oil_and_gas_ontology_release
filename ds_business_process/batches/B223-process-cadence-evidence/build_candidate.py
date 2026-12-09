"""Cite statistical period terminology on the five existing process cadence terms."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B221-aviation-fuel-production-examples/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SOURCE = URIRef("https://sdmx.org/wp-content/uploads/CL_FREQ-2.1_February_2021.docx")
CADENCES = ("annual", "quarterly", "monthly", "weekly", "daily")


def apply_citations(graph):
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    source = SOURCE_TOOLS["ADD_SOURCE"](graph, records["sdmx-frequency-code-list"])
    if source != SOURCE:
        raise ValueError("The cadence citation must use the reviewed SDMX publication.")
    terms = {DS[f"cadence/{code}"] for code in CADENCES}
    if set(graph.subjects(SKOS.inScheme, DS.Cadence)) != terms:
        raise ValueError("The reviewed cadence terms differ from the current scheme.")
    for term in terms:
        graph.add((term, DCTERMS.source, source))
    return {str(term) for term in terms | {source}}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_citations(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
