"""Add supplier performance monitoring to the approved procurement process."""

import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREVIOUS = "B93-feedstock-evidence-scope"


def previous_batch():
    path = HERE.parent / PREVIOUS / "build_candidate.py"
    spec = importlib.util.spec_from_file_location("b94_previous_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def build():
    prior = previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = prior.build()
    changes = prior.load_batch(prior.NOMINATION_BATCH)
    subjects = changes.apply_changes(graph, HERE, "supplier performance")
    return graph, rows, approved | {subject.removeprefix(prior.PREFIX) for subject in subjects}, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    prior = previous_batch()
    writer = prior.load_batch(prior.NOMINATION_BATCH)._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
