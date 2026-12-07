"""Apply the reciprocal enterprise, site and specialist risk boundaries."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B155-lubricants-distribution-boundaries/build_candidate.py"))
SHARED = PRECEDING["SHARED"]
PROCESS = SHARED["PROCESS"]
PARENT = PROCESS["DSBP-P-000711"]
SITE = PROCESS["DSBP-P-000146"]
GOVERNANCE = PROCESS["DSBP-P-000897"]
STANDARD = URIRef("https://www.iso.org/standard/65694.html")
FIELDS = {"scopeNote": SKOS.scopeNote, "provenance": DCTERMS.provenance}
SUPERSESSION = (
    "2026-12-07: The older provenance describes the 1.2 process tree. "
    "DSBP-DEC-0267 added enterprise risk governance and assessment. DSBP-DEC-0270 clarified their responsibilities."
)


def apply(graph, approved):
    with (HERE / "scope-transitions.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["notation", "field", "before", "after"]:
            raise ValueError("Unexpected risk scope transition columns.")
        rows = list(reader)

    scheme = SHARED["AUTHORITY"]["core_scheme"](graph)
    changes = []
    changed = set()
    for row in rows:
        if None in row or None in row.values() or row["field"] not in FIELDS or not row["after"].strip():
            raise ValueError("Invalid risk scope transition.")
        notation = row["notation"]
        term = PROCESS[notation]
        SHARED["AUTHORITY"]["process_identity"](graph, term, scheme)
        if SHARED["AUTHORITY"]["deprecated"](graph, term):
            raise ValueError(f"Expected an active risk process for {notation}.")
        predicate = FIELDS[row["field"]]
        prior = Literal(row["before"], lang="en")
        revised = Literal(row["after"], lang="en")
        if (term, predicate, prior) not in graph or revised == prior:
            raise ValueError(f"The previous risk text differs for {notation}.")
        changes.append((term, predicate, prior, revised))
        changed.add(notation)

    citations = set(graph.objects(GOVERNANCE, DCTERMS.source))
    if STANDARD not in citations or len(citations) != 5:
        raise ValueError("The reviewed risk sources differ.")
    if any((source, RDF.type, DCTERMS.BibliographicResource) not in graph for source in citations):
        raise ValueError("A risk source lacks its bibliographic record.")

    for term, predicate, prior, revised in changes:
        graph.remove((term, predicate, prior))
        graph.add((term, predicate, revised))
        graph.add((term, SKOS.changeNote, Literal("DSBP-DEC-0273 clarifies the reciprocal risk boundaries.", lang="en")))
    graph.add((SITE, SKOS.changeNote, Literal(SUPERSESSION, lang="en")))
    for source in citations:
        graph.add((PARENT, DCTERMS.source, source))
    return approved | changed


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    approved = apply(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
