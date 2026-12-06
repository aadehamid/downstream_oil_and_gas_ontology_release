"""Apply the nomination changes after the logistics batch and write the current Core files."""

import argparse
import importlib.util
from functools import cache
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
PREVIOUS = "B42-logistics-operations"


@cache
def _previous_batch():
    spec = importlib.util.spec_from_file_location("b87_previous_core", HERE.parent / PREVIOUS / "build_candidate.py")
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl", format="turtle")
    added = Graph().parse(HERE / "add.ttl", format="turtle")
    if removed - graph or added & graph:
        raise ValueError("The preceding Core does not match the expected nomination change")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)
    return {str(subject) for subject in set(removed.subjects()) | set(added.subjects())}


def build():
    previous = _previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = previous.build()
    subjects = {subject.removeprefix(previous.d.NEW_PROC) for subject in apply(graph)}
    return graph, rows, approved | subjects, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    previous = _previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    previous.output_arguments(parser)
    previous.write_outputs(build(), parser.parse_args(), canonical_end=True)
