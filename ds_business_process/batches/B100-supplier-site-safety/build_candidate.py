"""Separate supplier monitoring, site safety and covered-process contractor safety."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph

HERE = Path(__file__).resolve().parent
BATCHES = HERE.parent
PREVIOUS = BATCHES / "B99-service-trial-boundaries" / "build_candidate.py"
B97 = BATCHES / "B97-service-development-pilots" / "build_candidate.py"


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    if removed - graph or added & graph:
        raise ValueError("Unexpected preceding supplier or contractor safety scope.")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)
    return {str(subject) for subject in removed.subjects()}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    affected = apply(graph)
    for row in rows:
        if row["new_iri"] in affected:
            if row["status"] == "retained":
                row["status"] = "modified"
            row["note"] += "; clarified supplier monitoring and contractor safety boundaries (DSBP-DEC-0224)"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(B97))["load_batch"]("B87-nomination-information-flow")._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
