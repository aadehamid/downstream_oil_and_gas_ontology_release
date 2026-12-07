"""Apply the reciprocal enterprise, site and specialist risk boundaries."""

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B155-lubricants-distribution-boundaries/build_candidate.py"))
SHARED = PRECEDING["SHARED"]
PROCESS = SHARED["PROCESS"]
PARENT = PROCESS["DSBP-P-000711"]
SITE = PROCESS["DSBP-P-000146"]
GOVERNANCE = PROCESS["DSBP-P-000897"]
STANDARD = URIRef("https://www.iso.org/standard/65694.html")
STANDARD_ACCESS = (
    "The publisher's catalogue identifies ISO 31000:2018, edition 2, and how to obtain it. "
    "The catalogue page gives bibliographic details. The separately reviewed edition supplies the clause text."
)
FIELDS = {"scopeNote": SKOS.scopeNote, "provenance": DCTERMS.provenance}
SUPERSESSION = (
    "2026-12-07: The Refining placement and absence of an enterprise risk capability describe 1.2. "
    "In the current Core, this process sits directly under Enterprise Risk Management, per DSBP-DEC-0027 "
    "and DSBP-DEC-0053. DSBP-DEC-0267 added enterprise governance and assessment. "
    "DSBP-DEC-0270 and DSBP-DEC-0273 distinguish those responsibilities from site coordination."
)
EXPECTED_FIELDS = {
    ("DSBP-P-000146", "provenance"): 1,
    ("DSBP-P-000146", "scopeNote"): 2,
    **{(notation, "scopeNote"): 1 for notation in (
        "DSBP-P-000678", "DSBP-P-000708", "DSBP-P-000711", "DSBP-P-000785", "DSBP-P-000897",
    )},
}


def reviewed_sources(graph):
    with (HERE.parent / "B151-enterprise-risk/sources.csv").open(newline="", encoding="utf-8") as stream:
        records = {URIRef(row["url"]): row for row in csv.DictReader(stream, strict=True)}
    with (HERE.parent / "B5-definitions/sources.csv").open(newline="", encoding="utf-8") as stream:
        catalogue, = [row for row in csv.DictReader(stream, strict=True) if row["url"] == str(STANDARD)]
    records[STANDARD] = catalogue
    citations = set(graph.objects(GOVERNANCE, DCTERMS.source))
    if len(records) != 5 or citations != records.keys():
        raise ValueError("The reviewed risk sources differ.")
    for source, row in records.items():
        expected = {
            DCTERMS.title: Literal(row["title"], lang="en"),
            DCTERMS.publisher: Literal(row["publisher"], lang="en"),
            DCTERMS.hasVersion: Literal(row["version"], lang="en"),
            SHARED["DS"].accessDate: Literal(row["access_date"], datatype=XSD.date),
        }
        if row["issued"]:
            datatype = XSD.gYearMonth if source == STANDARD else XSD.date
            expected[DCTERMS.issued] = Literal(row["issued"], datatype=datatype)
        if ((source, RDF.type, DCTERMS.BibliographicResource) not in graph
                or any(set(graph.objects(source, field)) != {value} for field, value in expected.items())):
            raise ValueError(f"A reviewed risk source lacks its registered metadata: {source}")
    return citations


def apply(graph, approved):
    with (HERE / "scope-transitions.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["notation", "field", "before", "after"]:
            raise ValueError("Unexpected risk scope transition columns.")
        rows = list(reader)

    scheme = SHARED["AUTHORITY"]["core_scheme"](graph)
    changes = []
    previous = defaultdict(set)
    replacement = defaultdict(set)
    for row in rows:
        if (None in row or None in row.values() or (row["notation"], row["field"]) not in EXPECTED_FIELDS
                or not row["before"].strip() or not row["after"].strip()):
            raise ValueError("Invalid risk scope transition.")
        notation = row["notation"]
        term = PROCESS[notation]
        SHARED["AUTHORITY"]["process_identity"](graph, term, scheme)
        if notation not in approved or SHARED["AUTHORITY"]["deprecated"](graph, term):
            raise ValueError(f"Expected an active risk process for {notation}.")
        predicate = FIELDS[row["field"]]
        prior = Literal(row["before"], lang="en")
        updated = row["after"]
        if predicate == DCTERMS.provenance:
            updated += f" {SUPERSESSION}"
        revised = Literal(updated, lang="en")
        key = (notation, row["field"])
        if prior in previous[key] or revised in replacement[key] or revised == prior:
            raise ValueError(f"Duplicate or unchanged risk transition for {notation}.")
        previous[key].add(prior)
        replacement[key].add(revised)
        changes.append((term, predicate, prior, revised))
    if {key: len(values) for key, values in previous.items()} != EXPECTED_FIELDS:
        raise ValueError("The reviewed risk transition roster differs.")
    for (notation, field), expected in previous.items():
        if set(graph.objects(PROCESS[notation], FIELDS[field])) != expected:
            raise ValueError(f"The previous risk text differs for {notation}.")

    citations = reviewed_sources(graph)
    for term, predicate, prior, revised in changes:
        graph.remove((term, predicate, prior))
        graph.add((term, predicate, revised))
        graph.add((term, SKOS.changeNote, Literal("DSBP-DEC-0273 clarifies the reciprocal risk boundaries.", lang="en")))
    for source in citations:
        graph.add((PARENT, DCTERMS.source, source))
    graph.add((STANDARD, DCTERMS.description, Literal(STANDARD_ACCESS, lang="en")))
    return approved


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
