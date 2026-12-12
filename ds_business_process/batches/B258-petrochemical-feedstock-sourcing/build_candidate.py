"""Add the reviewed petrochemical supply process and the parent handoff note."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B257-petroleum-specialty-manufacturing/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
ADD_PROCESS = PREVIOUS["ADD_PROCESS"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = PROCESS["DSBP-P-000713"]
SOURCING = "DSBP-P-000917"
LYONDELLBASELL = URIRef("https://www.sec.gov/Archives/edgar/data/1489393/000148939326000012/lyb-20251231.htm")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if (LYONDELLBASELL, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("The existing LyondellBasell bibliography record is missing.")
    approved = ADD_PROCESS(graph, approved, HERE, (SOURCING,), PARENT)
    parent_scope = (HERE / "parent-scope.txt").read_text(encoding="utf-8").strip()
    graph.add((PROCESS[SOURCING], DCTERMS.source, LYONDELLBASELL))
    graph.add((PARENT, DCTERMS.source, LYONDELLBASELL))
    graph.add((PARENT, SKOS.scopeNote, Literal(parent_scope, lang="en")))
    graph.add((PARENT, SKOS.changeNote, Literal("B258 records commercial handoffs under DSBP-DEC-0397.", lang="en")))
    approved.add("DSBP-P-000713")
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
