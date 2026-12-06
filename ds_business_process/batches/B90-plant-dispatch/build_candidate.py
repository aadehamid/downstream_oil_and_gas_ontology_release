"""Apply the site dispatch decision after the fuel ethanol production batch."""

import argparse
from functools import cache
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent


@cache
def previous_batch():
    path = HERE.parent / "B89-fuel-ethanol-production" / "build_candidate.py"
    spec = importlib.util.spec_from_file_location("b90_previous_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch


def build():
    previous = previous_batch()
    graph, rows, approved, term_rows, source_rows, fact_rows, removals, table = previous.build()
    nomination = previous.previous_batch()
    changed = nomination.apply_changes(graph, HERE, "plant dispatch")
    prefix = nomination._previous_batch().d.NEW_PROC
    approvals = approved | {subject.removeprefix(prefix) for subject in changed}
    return graph, rows, approvals, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    writer = previous_batch().previous_batch()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
