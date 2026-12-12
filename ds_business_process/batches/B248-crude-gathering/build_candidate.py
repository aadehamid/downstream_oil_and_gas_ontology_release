"""Add the reviewed crude gathering process and its two modal boundaries."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B246-process-kind-cadence/build_candidate.py"))
HELPER = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
IDENTIFIER = "DSBP-P-000913"
PARENT = PROCESS["DSBP-P-000682"]
MODE_PEERS = (PROCESS["DSBP-P-000690"], PROCESS["DSBP-P-000798"])
MODE_SCOPE = (
    "Use Gather Crude Oil for initial collection movements and record the actual transport mode separately. "
    "Use this process for onward carriage and for separately modeled operations or qualification of "
    "mode-specific equipment or services."
)
PARENT_SCOPE = "Crude gathering covers initial collection by pipeline or truck under DSBP-DEC-0387."
PARENT_OLD_EDITORIAL = Literal(
    "Crude gathering follows the scope boundary in DSBP-DEC-0130. B171 adds Fractionate Natural Gas Liquids under "
    "DSBP-DEC-0301.", lang="en",
)
PARENT_NEW_EDITORIAL = Literal(
    "B248 adds Gather Crude Oil under DSBP-DEC-0387 and applies the custody boundary in DSBP-DEC-0130. "
    "B171 adds Fractionate Natural Gas Liquids under DSBP-DEC-0301.", lang="en",
)
EXISTING_SOURCES = (
    URIRef("https://www.sec.gov/Archives/edgar/data/1070423/000107042326000014/paa-20251231.htm"),
    URIRef("https://www.sec.gov/Archives/edgar/data/1552797/000162828026012666/dkl-20251231.htm"),
)
BOUNDARY_SOURCE_KEYS = ("ecfr-43-3174-1", "ecfr-43-3174-2", "ecfr-43-3170-3")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved = HELPER["apply_process_additions"](graph, approved, HERE, (IDENTIFIER,), PARENT)
    for source in EXISTING_SOURCES:
        HELPER["SOURCE_CHECKS"]["require_public_bibliography"](graph, source)
        graph.add((PROCESS[IDENTIFIER], DCTERMS.source, source))

    boundary = SOURCE_TOOLS["READ_SOURCES"](HERE.parent / "B50-lact-boundary/sources.csv")
    for key in BOUNDARY_SOURCE_KEYS:
        source = SOURCE_TOOLS["ADD_SOURCE"](graph, boundary[key])
        graph.add((PROCESS[IDENTIFIER], DCTERMS.source, source))
        approved.add(str(source))

    if graph.value(PARENT, SKOS.editorialNote, any=False) != PARENT_OLD_EDITORIAL:
        raise ValueError("Expected the earlier Midstream & Logistics scope record.")
    graph.set((PARENT, SKOS.editorialNote, PARENT_NEW_EDITORIAL))
    for subject, sentence in ((PARENT, PARENT_SCOPE), *((peer, MODE_SCOPE) for peer in MODE_PEERS)):
        scope = graph.value(subject, SKOS.scopeNote, any=False)
        if scope is None or scope.language != "en" or sentence in scope:
            raise ValueError(f"Expected the earlier English scope of {subject}.")
        graph.set((subject, SKOS.scopeNote, Literal(f"{scope} {sentence}", lang="en")))
        graph.add((subject, SKOS.changeNote, Literal("B248 clarifies initial collection under DSBP-DEC-0387.", lang="en")))
        approved.add(str(subject).rsplit("/", 1)[-1])
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
