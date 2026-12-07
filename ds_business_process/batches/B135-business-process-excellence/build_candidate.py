"""Add the approved Business Process Excellence children."""

import argparse
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
ADDITIONS = ("DSBP-P-000893", "DSBP-P-000894")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    parent = PRECEDING["PROCESS"]["DSBP-P-000709"]
    approved = PRECEDING["apply_process_additions"](graph, approved, HERE, ADDITIONS, parent)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(PRECEDING["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
