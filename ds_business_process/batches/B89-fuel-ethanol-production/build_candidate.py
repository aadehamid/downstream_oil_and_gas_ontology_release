"""Apply the fuel ethanol scope decision after the nomination batch."""

import argparse
from functools import cache
import importlib.util
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
PREVIOUS = "B87-nomination-information-flow"


@cache
def previous_batch():
    spec = importlib.util.spec_from_file_location("b89_previous_core", HERE.parent / PREVIOUS / "build_candidate.py")
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def build():
    previous = previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = previous.build()
    changed = previous.apply_changes(graph, HERE, "fuel ethanol")
    prefix = previous._previous_batch().d.NEW_PROC
    approvals = approved | {subject.removeprefix(prefix) for subject in changed}
    return graph, rows, approvals, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    writer = previous_batch()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
