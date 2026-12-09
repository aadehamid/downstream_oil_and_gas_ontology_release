"""Cite scheduled and event-triggered authorization examples on operating modes."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Namespace
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B226-planning-level-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
MODES = {DS[f"operating-mode/{code}"] for code in ("periodic", "event-driven")}


def apply_citations(graph):
    if set(graph.subjects(SKOS.inScheme, DS.OperatingMode)) != MODES | {DS["operating-mode/continuous"]}:
        raise ValueError("The operating-mode scheme differs from the reviewed scheme.")
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    source = SOURCE_TOOLS["ADD_SOURCE"](graph, records["nist-rmf-authorization-triggers-2018"])
    for term in MODES:
        graph.add((term, DCTERMS.source, source))
    return {str(resource) for resource in MODES | {source}}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_citations(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
