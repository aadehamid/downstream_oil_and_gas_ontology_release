"""Apply the approved regional allocation and pipeline nomination scopes."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B157-risk-reciprocal-scopes/build_candidate.py"))
SHARED = PREVIOUS["SHARED"]
PROCESS = SHARED["PROCESS"]
DS = SHARED["DS"]
PLANNING = PROCESS["DSBP-P-000010"]
SHIPPER = PROCESS["DSBP-P-000105"]
CARRIER = PROCESS["DSBP-P-000692"]
MONTHLY = DS["cadence/monthly"]
PERIODIC = DS["operating-mode/periodic"]
NOTE = Literal("DSBP-DEC-0284 distinguishes planned allocation and carrier capacity, and clarifies timing.", lang="en")
SCOPE_PREFIX = {
    PLANNING: "Regional Optimization determines the commercially preferred regional supply-and-disposition plan",
    SHIPPER: "Covers the shipper-side nomination process",
    CARRIER: "Covers carrier-side scheduling.",
}


def apply(graph, approved):
    scopes = {}
    for term, prefix in SCOPE_PREFIX.items():
        notes = set(graph.objects(term, SKOS.scopeNote))
        if len(notes) != 1:
            raise ValueError(f"Expected one previously reviewed scope for {term}.")
        old, = notes
        if old.language != "en" or not str(old).startswith(prefix) or (term, SKOS.changeNote, NOTE) in graph:
            raise ValueError(f"The prior nomination scope has changed: {term}.")
        scopes[term] = old
    if (set(graph.objects(SHIPPER, DS.cadence)) != {MONTHLY}
            or set(graph.objects(SHIPPER, DS.operatingMode)) != {PERIODIC}):
        raise ValueError("Expected the documented periodic monthly predecessor setting.")

    planning = str(scopes[PLANNING]).replace("demand allocation", "allocation of products to meet demand in the plan", 1)
    pivot = " It does not directly operate"
    before, marker, operations = planning.partition(pivot)
    _, separator, feedback = operations.partition("; those functions provide ")
    if not marker or not separator or planning == str(scopes[PLANNING]):
        raise ValueError("The prior allocation boundary has changed.")
    planning = (
        before + " Pipeline capacity is a constraint on the plan. The carrier allocates or apportions that capacity "
        "under its governing rules when nominations exceed available capacity (DSBP-P-000692). The operating "
        "functions run refinery units, terminals, pipelines, vessels, trucks, and retail or wholesale delivery "
        "operations. They provide " + feedback
    )
    shipper, marker, limits = str(scopes[SHIPPER]).partition("\nIn scope:")
    if not marker:
        raise ValueError("The prior shipper boundary has changed.")
    shipper += (
        " Cadence follows the applicable carrier and service. One refined-products pipeline tariff requires nominations "
        "by the first Tuesday of the month before shipment. It also requires batches of fungible gasoline and distillate "
        "to be nominated and confirmed by closing dates published by the carrier. One petroleum pipeline's service "
        "standards refer to published nomination dates and provide for revisions during the month."
    ) + marker + limits
    carrier = str(scopes[CARRIER]) + (
        " The carrier may revise the schedule during the period. A changed nomination affects the movement schedule when "
        "the carrier reflects it in an update. The carrier may move a batch in a different cycle from the one nominated. "
        "The applicable tariff, service standards and published dates govern nominations, confirmations and changes."
    )
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        records = {URIRef(row["url"]): row for row in csv.DictReader(stream, strict=True)}
    if len(records) != 2 or any(term in graph.all_nodes() for term in records):
        raise ValueError("Expected two new public bibliography records.")
    for term, row in records.items():
        graph.add((term, RDF.type, DCTERMS.BibliographicResource))
        for predicate, field in ((DCTERMS.title, "title"), (DCTERMS.publisher, "publisher"),
                                 (DCTERMS.hasVersion, "version")):
            graph.add((term, predicate, Literal(row[field], lang="en")))
        graph.add((term, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
        graph.add((term, DS.accessDate, Literal(row["access_date"], datatype=XSD.date)))
        for process in (SHIPPER, CARRIER):
            graph.add((process, DCTERMS.source, term))
    for term, text in ((PLANNING, planning), (SHIPPER, shipper), (CARRIER, carrier)):
        graph.set((term, SKOS.scopeNote, Literal(text, lang="en")))
        graph.add((term, SKOS.changeNote, NOTE))
    graph.remove((SHIPPER, DS.cadence, MONTHLY))
    return approved | set(map(str, records)) | {str(term).rsplit("/", 1)[-1] for term in scopes}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved = apply(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
