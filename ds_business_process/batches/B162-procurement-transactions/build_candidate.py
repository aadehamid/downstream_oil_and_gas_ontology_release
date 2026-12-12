"""Apply the two approved procurement processes to the Core build chain."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B161-external-affairs/build_candidate.py"))
TERMS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = TERMS["DSBP-P-000686"]
ADDITIONS = ("DSBP-P-000903", "DSBP-P-000904")
BOUNDARIES = {
    "DSBP-P-000686": "Issue and Maintain Purchase Orders covers order execution. Receive Goods and Confirm Services covers receipt and service confirmation under the applicable terms.",
    "DSBP-P-000822": "Issue and Maintain Purchase Orders uses the approved requirement and applicable contract. Contract amendments follow the assigned authority.",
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
    previous = runpy.run_path(str(PREVIOUS["PREVIOUS"]["SHARED"]["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
