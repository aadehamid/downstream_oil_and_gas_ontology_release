"""Apply the two approved Core definitions for air emissions, water and waste."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B200-refinery-plan-approval-boundary/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
SOURCE_TOOLS = runpy.run_path(str(HERE.parent / "B172-public-incident-updates/build_candidate.py"))
DEFINITIONS = {
    "DSBP-P-000730": (
        "Monitor, calculate and control air emissions and greenhouse gases from facilities in scope. "
        "Apply the facility's requirements for emission sources, measurement methods and operating controls.",
        "DSBP-DEC-0340",
        ("eu-refinery-bat-2014-annex", "uk-ets-installation-compliance"),
    ),
    "DSBP-P-000732": (
        "Manage facility water withdrawal, use and discharge, including monitoring and treating effluent "
        "under applicable requirements. Reduce waste generation, classify waste and manage its reuse, "
        "recycling, recovery or disposal under applicable controls.",
        "DSBP-DEC-0341",
        ("eu-refinery-bat-2014-annex", "england-hazardous-waste-producers"),
    ),
}


def apply_definitions(graph):
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    cited_keys = {key for _, _, keys in DEFINITIONS.values() for key in keys}
    if records.keys() != cited_keys:
        raise ValueError("The bibliography must match the three approved sources.")
    sources = {key: SOURCE_TOOLS["ADD_SOURCE"](graph, record) for key, record in records.items()}

    for identifier, (definition, decision, source_keys) in DEFINITIONS.items():
        term = PROCESS[identifier]
        former_definition = graph.value(term, SKOS.definition, any=False)
        if not isinstance(former_definition, Literal) or former_definition.language != "en":
            raise ValueError(f"Expected one existing English definition for {identifier}.")
        graph.set((term, SKOS.definition, Literal(definition, lang="en")))
        graph.add((term, SKOS.scopeNote, Literal(f"United States application. {former_definition}", lang="en")))
        graph.add((term, SKOS.changeNote, Literal(f"Definition generalized by B206 under {decision}.", lang="en")))
        for key in source_keys:
            graph.add((term, DCTERMS.source, sources[key]))
    return set(map(str, sources.values()))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_definitions(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
