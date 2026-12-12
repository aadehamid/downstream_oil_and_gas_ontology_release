"""Apply the approved strategic opportunity process and its plan boundaries."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B163-root-definitions/build_candidate.py"))
TERMS = PREVIOUS["TERMS"]
PARENT = TERMS["DSBP-P-000710"]
PLAN = TERMS["DSBP-P-000144"]
OPPORTUNITY = TERMS["DSBP-P-000905"]
REUSED_SOURCES = (
    URIRef("https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm"),
    URIRef("https://www.valero.com/sites/default/files/valero-documents/2026-08/2026%20GPR%20FINAL%20Digital.pdf"),
)
NOTE = Literal("B164 separates opportunity evaluation from the strategic plan under DSBP-DEC-0294.", lang="en")


def apply(graph, approved):
    with (HERE / "scope-transitions.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    if len(rows) != 3 or {(r["notation"], r["field"]) for r in rows} != {
        ("DSBP-P-000710", "definition"), ("DSBP-P-000710", "scopeNote"), ("DSBP-P-000144", "scopeNote"),
    }:
        raise ValueError("Expected the three reviewed strategy and strategic plan statements.")
    transitions = []
    for row in rows:
        term = TERMS[row["notation"]]
        predicate = SKOS[row["field"]]
        before = Literal(row["before"], lang="en")
        after = Literal(row["after"], lang="en")
        if ((term, OWL.deprecated, Literal(True)) in graph or not any(graph.objects(term, SKOS.prefLabel))
                or set(graph.objects(term, predicate)) != {before} or before == after):
            raise ValueError(f"The reviewed prior strategy text has changed: {term}, {predicate}.")
        transitions.append((term, predicate, after))
    if any((source, RDF.type, DCTERMS.BibliographicResource) not in graph for source in REUSED_SOURCES):
        raise ValueError("Expected both previously registered issuer sources.")
    helper = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
    approved = helper["apply_process_additions"](graph, approved, HERE, ("DSBP-P-000905",), PARENT)
    for source in REUSED_SOURCES:
        graph.add((OPPORTUNITY, DCTERMS.source, source))
    for term, predicate, after in transitions:
        graph.set((term, predicate, after))
        graph.add((term, SKOS.changeNote, NOTE))
    return approved | {row["notation"] for row in rows}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    return graph, rows, apply(graph, approved), terms, sources, facts, removals, table


if __name__ == "__main__":
    prior = PREVIOUS["PREVIOUS"]["PREVIOUS"]["PREVIOUS"]
    writer = runpy.run_path(str(prior["SHARED"]["PREVIOUS"]))
    output = runpy.run_path(str(writer["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    output.output_arguments(parser)
    output.write_outputs(build(), parser.parse_args(), canonical_end=True)
