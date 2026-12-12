"""Clarify qualified innovation evidence and hold one classification open."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph

HERE = Path(__file__).resolve().parent
BATCHES = HERE.parent
PREVIOUS = BATCHES / "B104-supplier-safety-scope-consolidation" / "build_candidate.py"
MARKET_SENSING = BATCHES / "B103-market-sensing-evidence" / "build_candidate.py"
DECISION = "DSBP-DEC-0229"


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    for subject, predicate in set(removed.subject_predicates()):
        if set(graph.objects(subject, predicate)) != set(removed.objects(subject, predicate)):
            raise ValueError(f"Unexpected preceding innovation evidence or classification on {subject}.")
    if added & graph:
        raise ValueError("Unexpected preceding innovation evidence or change note.")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)
    return {str(subject) for subject in removed.subjects()}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    affected = {str(subject) for subject in Graph().parse(HERE / "remove.ttl").subjects()}
    traces = [row for row in rows if row["new_iri"] in affected]
    if (len(traces) != len(affected) or {row["new_iri"] for row in traces} != affected
            or any(DECISION in row["note"] for row in traces)):
        raise ValueError("Unexpected preceding innovation evidence trace.")
    apply(graph)
    for row in traces:
        row["note"] += f"; clarified innovation evidence and the limits of domain classification ({DECISION})"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(MARKET_SENSING))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
