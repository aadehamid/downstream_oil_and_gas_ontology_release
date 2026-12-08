"""Add the approved fractionation process under Midstream & Logistics."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PREVIOUS = runpy.run_path(str(HERE.parent / "B170-power-trading/build_candidate.py"))
HELPER = PREVIOUS["HELPER"]
FRACTIONATION = "DSBP-P-000910"
PARENT = PROCESS["DSBP-P-000682"]
OLD_NOTE = Literal(
    "DSBP-DEC-0046 places crude gathering and NGL fractionation here; a later batch adds them once their evidence "
    "row is cited.",
    lang="en",
)
NEW_NOTE = Literal(
    "Crude gathering follows the scope boundary in DSBP-DEC-0130. B171 adds Fractionate Natural Gas Liquids under "
    "DSBP-DEC-0301.",
    lang="en",
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if (PARENT, SKOS.editorialNote, OLD_NOTE) not in graph:
        raise ValueError("The prior Midstream & Logistics scope record has changed.")
    approved = HELPER["apply_process_additions"](graph, approved, HERE, (FRACTIONATION,), PARENT)
    graph.remove((PARENT, SKOS.editorialNote, OLD_NOTE))
    graph.add((PARENT, SKOS.editorialNote, NEW_NOTE))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
