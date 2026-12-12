"""Attach verified forecourt customer-signal evidence to Market Sensing."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B259-it-data-governance/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = PREVIOUS["PREVIOUS"]["PROCESS"]
TERM = PROCESS["DSBP-P-000495"]
PARENT = PROCESS["DSBP-P-000493"]


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if (TERM, SKOS.broader, PARENT) not in graph or not any(graph.objects(TERM, SKOS.scopeNote)):
        raise ValueError("Expected the approved Market Sensing placement and scope.")
    record, = PREVIOUS["READ_SOURCES"](HERE / "sources.csv").values()
    source = URIRef(record["url"])
    if str(source) in approved or source in graph.all_nodes():
        raise ValueError("Expected a new forecourt evidence record.")

    graph.add((TERM, DCTERMS.source, PREVIOUS["ADD_SOURCE"](graph, record)))
    graph.add((source, DCTERMS.description, Literal(
        "Operator example of researching forecourt customer needs and applying the findings to service offers. "
        "The article describes subsequent offer trials separately.",
        lang="en",
    )))
    graph.add((TERM, SKOS.changeNote, Literal(
        "B260 adds forecourt customer-signal evidence under DSBP-DEC-0399.", lang="en",
    )))
    return graph, rows, approved | {str(source)}, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
