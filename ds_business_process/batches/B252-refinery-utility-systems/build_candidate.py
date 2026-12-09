"""Add refinery utility operation below the approved process-unit parent."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B251-refinery-material-movements/build_candidate.py"))
HELPER = PREVIOUS["HELPER"]
WRITER = PREVIOUS["WRITER"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
UNIT_OPERATIONS = PROCESS["DSBP-P-000733"]
UTILITY_SYSTEMS = "DSBP-P-000915"
OLD_SENTENCE = (
    "The utility systems Refining operates and controls (boilers, cogeneration, steam, fuel gas) are "
    "run here too, as Energy & Utility Management's scope note says."
)
NEW_SENTENCES = (
    "Use Operate Refinery Utility Systems for refinery-controlled utility supply. Refinery-controlled "
    "hydrogen production and the restart of individual processing units remain process-unit operations."
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    notes = [note for note in graph.objects(UNIT_OPERATIONS, SKOS.scopeNote) if OLD_SENTENCE in str(note)]
    if len(notes) != 1 or notes[0].language != "en" or str(notes[0]).count(OLD_SENTENCE) != 1:
        raise ValueError("Expected the previous utility sentence in the Unit Operations scope.")
    approved = HELPER["apply_process_additions"](
        graph, approved, HERE, (UTILITY_SYSTEMS,), UNIT_OPERATIONS, expected_level=3,
    )
    graph.remove((UNIT_OPERATIONS, SKOS.scopeNote, notes[0]))
    graph.add((UNIT_OPERATIONS, SKOS.scopeNote, Literal(str(notes[0]).replace(OLD_SENTENCE, NEW_SENTENCES), lang="en")))
    graph.add((UNIT_OPERATIONS, SKOS.changeNote, Literal("B252 identifies the utility operation child under DSBP-DEC-0391.", lang="en")))
    approved.add("DSBP-P-000733")
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
