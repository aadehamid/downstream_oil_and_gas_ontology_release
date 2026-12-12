"""Attach scoped operator evidence to Market Sensing."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph
from rdflib.namespace import DCTERMS, RDF

HERE = Path(__file__).resolve().parent
BATCHES = HERE.parent
PREVIOUS = BATCHES / "B102-development-contributor-notes" / "build_candidate.py"
PLANNING = BATCHES / "B101-innovation-planning-evidence"
PROCESS = "https://w3id.org/ds-bp/ontology/process/DSBP-P-000495"
DECISION = "DSBP-DEC-0227"


def tools():
    planning = PLANNING / "build_candidate.py"
    return runpy.run_path(str(planning))["tools"]()


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    traces = [row for row in rows if row["new_iri"] == PROCESS]
    if len(traces) != 1 or DECISION in traces[0]["note"]:
        raise ValueError("Expected one preceding Market Sensing migration trace.")
    tools().apply_changes(graph, HERE, "market sensing evidence")
    traces[0]["note"] += f"; cited digital trend and lubricant scanning evidence ({DECISION})"
    public_records = {
        str(source)
        for path in (PLANNING / "add.ttl", HERE / "add.ttl")
        for source in Graph().parse(path).subjects(RDF.type, DCTERMS.BibliographicResource)
    }
    return graph, rows, approved | public_records, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = tools()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
