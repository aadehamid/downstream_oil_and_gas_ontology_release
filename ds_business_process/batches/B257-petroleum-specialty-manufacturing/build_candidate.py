"""Add the approved finished petroleum specialties process."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Namespace

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B256-engine-oil-qualification/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
ADD_PROCESS = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))["apply_process_additions"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved = ADD_PROCESS(graph, approved, HERE, ("DSBP-P-000916",), PROCESS["DSBP-P-000712"])
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
