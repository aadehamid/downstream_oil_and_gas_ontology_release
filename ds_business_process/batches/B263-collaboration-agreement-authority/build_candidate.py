"""Apply the reviewed collaboration agreement authority scopes."""

import argparse
import json
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B262-research-partner-scope/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
TERMS = PREVIOUS["TERMS"]
PARENT = TERMS["process/DSBP-P-000517"]
CUSTOMER = TERMS["process/DSBP-P-000519"]
CHILDREN = {TERMS[f"process/DSBP-P-{number:06d}"] for number in range(518, 522)}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if set(graph.subjects(SKOS.broader, PARENT)) != CHILDREN:
        raise ValueError("The reviewed collaboration channel set changed.")
    scope_notes = json.loads((HERE / "scope-notes.json").read_text(encoding="utf-8"))
    if [URIRef(row["process"]) for row in scope_notes] != [PARENT, CUSTOMER]:
        raise ValueError("Expected the two reviewed scope notes.")
    for row in scope_notes:
        term = URIRef(row["process"])
        before = Literal(row["current_scope_note"], lang="en")
        if set(graph.objects(term, SKOS.scopeNote)) != {before}:
            raise ValueError(f"The prior collaboration scope changed for {term}.")
        graph.set((term, SKOS.scopeNote, Literal(row["proposed_scope_note"], lang="en")))
        graph.add((term, SKOS.changeNote, Literal("B263 clarifies agreement authority under DSBP-DEC-0403.", lang="en")))

    source_records = PREVIOUS["READ_SOURCES"](HERE / "sources.csv")
    urls = {row["url"] for row in source_records.values()}
    if len(urls) != 3 or urls & approved or graph.all_nodes() & {URIRef(url) for url in urls}:
        raise ValueError("Expected three new sources for customer field trials.")
    for row in source_records.values():
        graph.add((CUSTOMER, DCTERMS.source, PREVIOUS["ADD_SOURCE"](graph, row)))
    approved_terms = {str(term).rsplit("/", 1)[-1] for term in (PARENT, CUSTOMER)}
    return graph, rows, approved | urls | approved_terms, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
