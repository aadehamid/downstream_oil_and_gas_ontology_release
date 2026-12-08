"""Add the approved renewable fuel transfer evidence process to Core."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PREVIOUS = runpy.run_path(str(HERE.parent / "B191-core-party-reference-evidence/build_candidate.py"))
HELPER = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
IDENTIFIER = "DSBP-P-000912"
PARENT = PROCESS["DSBP-P-000229"]
LCFS = URIRef("https://ww2.arb.ca.gov/sites/default/files/2025-08/2025_lcfs_fro_oal-approved_unofficial_08112025.pdf")
OLD_ENUMERATION = "trading compliance, and the commercial management of product distribution"
NEW_ENUMERATION = (
    "trading compliance, the exchange and recording of covered renewable fuel transfer evidence, "
    "and the commercial management of product distribution"
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    parent_scope = str(graph.value(PARENT, SKOS.scopeNote, any=False))
    if parent_scope.count(OLD_ENUMERATION) != 1:
        raise ValueError("The approved parent enumeration has changed.")
    approved = HELPER["apply_process_additions"](graph, approved, HERE, (IDENTIFIER,), PARENT, expected_level=3)
    HELPER["SOURCE_CHECKS"]["require_public_bibliography"](graph, LCFS)
    graph.add((PROCESS[IDENTIFIER], DCTERMS.source, LCFS))
    graph.set((PARENT, SKOS.scopeNote, Literal(parent_scope.replace(OLD_ENUMERATION, NEW_ENUMERATION), lang="en")))
    graph.add((PARENT, SKOS.changeNote, Literal("B196 updates the child enumeration under DSBP-DEC-0328.", lang="en")))
    approved.add("DSBP-P-000229")
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
