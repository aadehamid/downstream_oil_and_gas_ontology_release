"""Add onsite refinery material movements and clarify the unit operations boundary."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B248-crude-gathering/build_candidate.py"))
HELPER = PREVIOUS["HELPER"]
WRITER = PREVIOUS["WRITER"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = PROCESS["DSBP-P-000684"]
UNIT_OPERATIONS = PROCESS["DSBP-P-000733"]
MOVEMENTS = "DSBP-P-000914"
OLD_SENTENCE = (
    "Covers running the units shift by shift: unit feed rates and operating modes, tank and "
    "transfer line-ups, and the response to abnormal conditions."
)
NEW_SENTENCES = (
    "Covers running the units shift by shift: unit feed rates and operating modes, the unit conditions for "
    "receiving feeds and sending rundowns, and the response to abnormal unit conditions. Use Manage Onsite "
    "Refinery Material Movements to verify and execute tank and transfer line-ups."
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    notes = [note for note in graph.objects(UNIT_OPERATIONS, SKOS.scopeNote) if str(note).startswith(OLD_SENTENCE)]
    if len(notes) != 1 or notes[0].language != "en":
        raise ValueError("Expected the earlier Refinery Process Units scope.")
    old_note = notes[0]
    approved = HELPER["apply_process_additions"](graph, approved, HERE, (MOVEMENTS,), PARENT)
    graph.remove((UNIT_OPERATIONS, SKOS.scopeNote, old_note))
    graph.add((UNIT_OPERATIONS, SKOS.scopeNote, Literal(str(old_note).replace(OLD_SENTENCE, NEW_SENTENCES, 1), lang="en")))
    graph.add((UNIT_OPERATIONS, SKOS.changeNote, Literal("B251 clarifies the onsite movement boundary under DSBP-DEC-0390.", lang="en")))
    approved.add("DSBP-P-000733")
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
