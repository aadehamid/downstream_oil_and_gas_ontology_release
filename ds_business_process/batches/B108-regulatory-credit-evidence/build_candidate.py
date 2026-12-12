"""Clarify the program and tax-credit boundaries with regulator evidence."""

import argparse
from pathlib import Path
import runpy

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, RDF

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "B107-contractor-safety-boundaries/build_candidate.py"
MARKET_SENSING = HERE.parent / "B103-market-sensing-evidence/build_candidate.py"
DECISION = "DSBP-DEC-0232"
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
PROCESS_IDS = {"DSBP-P-000348", "DSBP-P-000349"}
PROCESSES = {str(P[process_id]) for process_id in PROCESS_IDS}


def apply(graph):
    removed = Graph().parse(HERE / "remove.ttl")
    added = Graph().parse(HERE / "add.ttl")
    sources = set(added.subjects(RDF.type, DCTERMS.BibliographicResource))
    for subject, predicate in removed.subject_predicates():
        if set(graph.objects(subject, predicate)) != set(removed.objects(subject, predicate)):
            raise ValueError(f"Unexpected regulatory credit statement on {subject}.")
    if added & graph or any(next(graph.triples((source, None, None)), None) for source in sources):
        raise ValueError("The new regulatory credit evidence already exists.")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)
    return {str(source) for source in sources}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = runpy.run_path(str(PREVIOUS))["build"]()
    matches = [row for row in rows if row["new_iri"] in PROCESSES]
    if (len(matches) != len(PROCESSES) or {row["new_iri"] for row in matches} != PROCESSES
            or not PROCESS_IDS <= approved or any(DECISION in row["note"] for row in matches)):
        raise ValueError("Expected exactly two approved regulatory credit traces.")
    public_records = apply(graph)
    for row in matches:
        row["note"] += f"; clarified the credit program lifecycle and evidence ({DECISION})"
    return graph, rows, approved | public_records, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(MARKET_SENSING))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
