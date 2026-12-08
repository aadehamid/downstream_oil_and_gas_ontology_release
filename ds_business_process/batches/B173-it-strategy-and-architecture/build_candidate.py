"""Add the optional IT strategy and enterprise architecture process."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B172-public-incident-updates/build_candidate.py"))
HELPER = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
PROCESS = HELPER["PROCESS"]
IDENTIFIER = "DSBP-P-000911"
TERM = PROCESS[IDENTIFIER]
PARENT = PROCESS["DSBP-P-000708"]


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved = HELPER["apply_process_additions"](graph, approved, HERE, (IDENTIFIER,), PARENT)
    notes = Graph().parse(HERE / "source-scope.ttl")
    cited = set(graph.objects(TERM, DCTERMS.source))
    if set(notes.subjects()) != cited or set(notes.predicates()) != {DCTERMS.description} or len(notes) != len(cited):
        raise ValueError("Expected one description of applicability per IT architecture citation.")
    graph += notes
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
