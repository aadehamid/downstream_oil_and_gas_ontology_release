"""Cite the published terminology for the three existing planning levels."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B223-process-cadence-evidence/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SOURCE = URIRef("https://www.london.gov.uk/sites/default/files/gla_infra_resilience.pdf")
LEVELS = ("strategic", "tactical", "operational")


def apply_citations(graph):
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    source = SOURCE_TOOLS["ADD_SOURCE"](graph, records["gla-infrastructure-resilience-planning-levels"])
    if source != SOURCE:
        raise ValueError("The planning-level citation must use the reviewed GLA publication.")
    terms = {DS[f"planning-level/{code}"] for code in LEVELS}
    if set(graph.subjects(SKOS.inScheme, DS.PlanningLevel)) != terms:
        raise ValueError("The reviewed planning levels differ from the current scheme.")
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
