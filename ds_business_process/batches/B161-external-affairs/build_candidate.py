"""Apply the two approved external affairs processes to the Core build chain."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B160-nomination-timing/build_candidate.py"))
TERMS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = TERMS["DSBP-P-000681"]
ADDITIONS = ("DSBP-P-000901", "DSBP-P-000902")
BOUNDARIES = {
    "DSBP-P-000738": "Manage Government and Industry Relations handles policy consultation and ongoing relationships with government and industry representatives.",
    "DSBP-P-000531": "Manage Public Communications handles enterprise statements and media inquiries about the organization.",
    "DSBP-P-000479": "Manage Public Communications prepares approved enterprise statements and responds to media inquiries.",
    "DSBP-P-000539": "Manage Public Communications handles external enterprise statements and media inquiries.",
}


def apply(graph, approved):
    reuse = HERE.parent / "B129-petrochemical-production" / "build_candidate.py"
    apply_additions = runpy.run_path(str(reuse))["apply_process_additions"]
    approved = apply_additions(graph, approved, HERE, ADDITIONS, PARENT)
    for identifier, text in BOUNDARIES.items():
        if not any(graph.objects(TERMS[identifier], SKOS.prefLabel)):
            raise ValueError(f"Expected the reviewed boundary process {identifier}.")
        graph.add((TERMS[identifier], SKOS.scopeNote, Literal(text, lang="en")))
    return approved


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved = apply(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(PREVIOUS["SHARED"]["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
