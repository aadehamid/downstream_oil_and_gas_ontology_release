"""Apply the approved Market Sensing definition and attach the Shell account."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B173-it-strategy-and-architecture/build_candidate.py"))
SOURCE_TOOLS = PREVIOUS["PREVIOUS"]
IDENTIFIER = "DSBP-P-000495"
TERM = PREVIOUS["PROCESS"][IDENTIFIER]
DECISION = "DSBP-DEC-0304"
PRIOR_DEFINITION = Literal(
    "Continuously sense the market, technology, regulatory, and competitive signals relevant to downstream "
    "product and service innovation — a standing scan that feeds needs identification and planning with early, "
    "sourced, reliability-rated signals.",
    lang="en",
)
DEFINITION = Literal(
    "Maintain an ongoing scan of market, technology, regulatory and competitive signals relevant to downstream "
    "product and service innovation. Capture relevant signals with their sources and reliability assessments "
    "to inform innovation needs identification and planning.",
    lang="en",
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    traces = [row for row in rows if row["new_iri"] == str(TERM)]
    if (
        IDENTIFIER not in approved or len(traces) != 1 or DECISION in traces[0]["note"]
        or set(graph.objects(TERM, SKOS.definition)) != {PRIOR_DEFINITION}
    ):
        raise ValueError("Expected the approved preceding Market Sensing definition and trace.")

    record, = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv").values()
    source = URIRef(record["url"])
    if str(source) in approved or source in graph.all_nodes():
        raise ValueError("Expected a new Market Sensing citation.")

    graph.set((TERM, SKOS.definition, DEFINITION))
    graph.add((TERM, SKOS.changeNote, Literal(
        f"B174 revises the definition and adds a citation under {DECISION}.", lang="en",
    )))
    graph.add((TERM, DCTERMS.source, SOURCE_TOOLS["ADD_SOURCE"](graph, record)))
    graph.add((source, DCTERMS.description, Literal(
        "Group-level evidence of market and regulatory scanning, external technology scouting and an innovation "
        "handoff. This account does not establish a downstream-specific practice, cadence, validation rule or "
        "organizational responsibility.",
        lang="en",
    )))
    traces[0]["note"] += f"; clarified the Market Sensing definition and added group-level evidence ({DECISION})"
    return graph, rows, approved | {str(source)}, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
