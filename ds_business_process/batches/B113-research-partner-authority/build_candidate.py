"""Apply the exact delegated collaboration note without changing classification."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B109-research-partner-boundary/build_candidate.py"
MARKET = HERE.parent / "B103-market-sensing-evidence/build_candidate.py"
PROCESS_ID = "DSBP-P-000520"
DECISION = "DSBP-DEC-0237"


def apply(graph, rows, approved):
    old, = Graph().parse(HERE / "remove.ttl")
    new = Graph().parse(HERE / "add.ttl")
    subject, predicate, value = old
    traces = [row for row in rows if row["new_iri"] == str(subject)]
    if PROCESS_ID not in approved or len(traces) != 1 or DECISION in traces[0]["note"]:
        raise ValueError("Expected one approved research partner trace.")
    if set(graph.objects(subject, predicate)) != {value} or new & graph:
        raise ValueError("Expected the preceding research partner note.")
    graph.remove(old)
    for statement in new:
        graph.add(statement)
    traces[0]["note"] += f"; applied the delegated wording ({DECISION})"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    apply(graph, rows, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(MARKET))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
