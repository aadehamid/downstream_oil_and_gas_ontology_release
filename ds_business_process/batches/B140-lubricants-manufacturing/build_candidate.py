"""Add the approved lubricants manufacturing processes to Core."""

import argparse
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B135-business-process-excellence/build_candidate.py"))
SHARED = PRECEDING["PRECEDING"]
ADDITIONS = ("DSBP-P-000895", "DSBP-P-000896")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    parent = SHARED["PROCESS"]["DSBP-P-000712"]
    approved = SHARED["apply_process_additions"](graph, approved, HERE, ADDITIONS, parent)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
