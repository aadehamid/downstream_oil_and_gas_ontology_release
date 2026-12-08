"""Apply the approved supplier invoice and payment process and its boundaries."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B164-strategic-opportunities/build_candidate.py"))
TERMS = PREVIOUS["TERMS"]
FINANCE = TERMS["DSBP-P-000679"]
PAYABLES = TERMS["DSBP-P-000906"]
REUSED_KEYS = {"shell-us-po-2026", "chevron-dsc100-au", "exxonmobil-payables"}
BOUNDARIES = {
    "DSBP-P-000679": "Process Supplier Invoices and Payments validates and processes supplier payables. Order changes, receipt and service confirmation stay with Procurement & Supply Chain (Goods and Services). Trading payables stay with Manage AR/AP & Actuals and the assigned trade settlement processes. Treasury and the assigned authorities retain bank execution.",
    "DSBP-P-000903": "Order records can supply evidence to Process Supplier Invoices and Payments where the applicable procedure uses them.",
    "DSBP-P-000904": "Receipt and service confirmation records can supply evidence to Process Supplier Invoices and Payments where the applicable procedure uses them.",
}
NOTE = Literal("B165 records the supplier payables scope under DSBP-DEC-0295.", lang="en")


def apply(graph, approved):
    with (HERE / "finance-definition.csv").open(newline="", encoding="utf-8") as stream:
        transition, = csv.DictReader(stream, strict=True)
    if set(graph.objects(FINANCE, SKOS.definition)) != {Literal(transition["before"], lang="en")}:
        raise ValueError("The reviewed Finance definition has changed.")
    with (HERE.parent / "B162-procurement-transactions/sources.csv").open(newline="", encoding="utf-8") as stream:
        reused = {row["key"]: URIRef(row["url"]) for row in csv.DictReader(stream, strict=True)
                  if row["key"] in REUSED_KEYS}
    if set(reused) != REUSED_KEYS or any(
        (uri, RDF.type, DCTERMS.BibliographicResource) not in graph for uri in reused.values()
    ):
        raise ValueError("Expected the three previously registered purchasing sources.")
    if any(not any(graph.objects(TERMS[identifier], SKOS.prefLabel)) for identifier in BOUNDARIES):
        raise ValueError("Expected the previously reviewed reciprocal processes.")
    helper = runpy.run_path(str(HERE.parent / "B129-petrochemical-production/build_candidate.py"))
    approved = helper["apply_process_additions"](graph, approved, HERE, ("DSBP-P-000906",), FINANCE)
    for source in reused.values():
        graph.add((PAYABLES, DCTERMS.source, source))
    graph.set((FINANCE, SKOS.definition, Literal(transition["after"], lang="en")))
    for identifier, text in BOUNDARIES.items():
        graph.add((TERMS[identifier], SKOS.scopeNote, Literal(text, lang="en")))
        graph.add((TERMS[identifier], SKOS.changeNote, NOTE))
    return approved


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    return graph, rows, apply(graph, approved), terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
