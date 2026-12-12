"""Apply the reviewed limits on the operator evidence for Market Sensing."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B105-innovation-evidence-boundaries/build_candidate.py"
DECISION = "DSBP-DEC-0230"
PROCESS_ID = "DSBP-P-000495"


def apply(graph):
    old, = Graph().parse(HERE / "remove.ttl")
    new, = Graph().parse(HERE / "add.ttl")
    subject, predicate, value = old
    if set(graph.objects(subject, predicate)) != {value}:
        raise ValueError("Expected one preceding Market Sensing editorial note.")
    if new[:2] != old[:2] or new == old:
        raise ValueError("Expected a revised Market Sensing editorial note.")
    graph.remove(old)
    graph.add(new)


def build():
    prior = runpy.run_path(str(PREVIOUS))
    graph, rows, approved, terms, sources, facts, removals, table = prior["build"]()
    subject, = Graph().parse(HERE / "remove.ttl").subjects()
    matches = [row for row in rows if row["new_iri"] == str(subject)]
    if len(matches) != 1 or PROCESS_ID not in approved or DECISION in matches[0]["note"]:
        raise ValueError("Expected one approved preceding Market Sensing trace.")
    apply(graph)
    matches[0]["note"] += f"; clarified Market Sensing evidence limits ({DECISION})"
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    prior = runpy.run_path(str(PREVIOUS))
    writer = runpy.run_path(str(prior["MARKET_SENSING"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
