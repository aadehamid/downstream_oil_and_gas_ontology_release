"""Add the approved IT solution delivery and live service support processes."""

import argparse
from pathlib import Path
import runpy

from rdflib import Namespace

HERE = Path(__file__).resolve().parent
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = PROCESS["DSBP-P-000708"]
ADDITIONS = ("DSBP-P-000907", "DSBP-P-000908")
PREVIOUS = runpy.run_path(str(HERE.parent / "B165-supplier-payables/build_candidate.py"))
HELPER = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved = HELPER["apply_process_additions"](graph, approved, HERE, ADDITIONS, PARENT)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
