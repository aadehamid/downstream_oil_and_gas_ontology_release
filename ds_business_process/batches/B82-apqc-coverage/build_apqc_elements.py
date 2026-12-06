"""Build the neutral replay input from the pinned APQC Downstream Petroleum workbook."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re

from openpyxl import load_workbook
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
WORKBOOK = HERE.parents[1] / "reference/APQC-PCF-Downstream-Petroleum-v7.2.2.xlsx"
WORKBOOK_SHA256 = "3fc37ca4de218a1915f0cf6b5e7763db9610bd374f35ade42e057ad7179a40b0"
NOTICE = HERE.parent / "B75-release-rights/APQC-NOTICE.txt"
OUTPUT = HERE / "apqc-elements.ttl"
SOURCE = Namespace("https://w3id.org/ds-bp/ontology/source/")
EDITION = SOURCE["apqc-pcf-7.2.2"]
ELEMENT_PREFIX = f"{EDITION}/element/"
MAPPINGS = (DCTERMS.references, SKOS.exactMatch, SKOS.closeMatch, SKOS.broadMatch,
            SKOS.narrowMatch, SKOS.relatedMatch)
RECORD_FIELDS = (RDF.type, DCTERMS.isPartOf, DCTERMS.identifier, DCTERMS.title)


def checked_rows(workbook_rows):
    header = next(workbook_rows, ())
    if header[:3] != ("PCF ID", "Hierarchy ID", "Name"):
        raise ValueError("Unexpected APQC workbook columns.")
    rows = []
    ids = set()
    for number, row in enumerate(workbook_rows, 2):
        identifier, hierarchy, name = row[:3]
        if all(value is None for value in row):
            continue
        if type(identifier) is not int or identifier <= 0 or identifier in ids:
            raise ValueError(f"APQC workbook row {number} needs a unique positive integer identifier.")
        if not isinstance(hierarchy, str) or not re.fullmatch(r"[0-9]+(?:[.][0-9]+)*", hierarchy):
            raise ValueError(f"APQC workbook row {number} needs a dotted numeric hierarchy identifier.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"APQC workbook row {number} needs a name.")
        ids.add(identifier)
        rows.append((identifier, hierarchy, name.strip()))
    return rows


def elements(workbook):
    if sha256(workbook.read_bytes()).hexdigest() != WORKBOOK_SHA256:
        raise ValueError("Use the pinned APQC Downstream Petroleum PCF 7.2.2 workbook.")
    book = load_workbook(workbook, read_only=True)
    try:
        rows = checked_rows(book["Combined"].values)
    finally:
        book.close()
    if len(rows) != 2012:
        raise ValueError("The pinned edition needs 2,012 elements.")
    return rows


def check_crosswalk(core, edition):
    """Check declared and linked Core records against the complete edition."""
    declared = set(core.subjects(DCTERMS.isPartOf, EDITION))
    linked = {term for predicate in MAPPINGS for term in core.objects(None, predicate)
              if term in declared or str(term).startswith(ELEMENT_PREFIX)}
    records = declared | linked | {term for term in core.subjects() if str(term).startswith(ELEMENT_PREFIX)}
    if not linked:
        raise ValueError("Core has no links to the pinned APQC edition.")
    for record in sorted(records, key=str):
        for field in RECORD_FIELDS:
            expected = set(edition.objects(record, field))
            if not expected or set(core.objects(record, field)) != expected:
                raise ValueError(f"Core APQC record {record} differs from the edition at {field}.")
    return len(records)


def edition_graph(rows):
    graph = Graph()
    graph.bind("src", SOURCE)
    for identifier, hierarchy, name in rows:
        element = SOURCE[f"apqc-pcf-7.2.2/element/{identifier}"]
        graph.add((element, RDF.type, DCTERMS.BibliographicResource))
        graph.add((element, DCTERMS.identifier, Literal(str(identifier))))
        graph.add((element, DCTERMS.isPartOf, EDITION))
        graph.add((element, DCTERMS.title, Literal(f"APQC Downstream Petroleum PCF v7.2.2, element {identifier}",
                                                 lang="en")))
        graph.add((element, RDFS.label, Literal(name, lang="en")))
        graph.add((element, SKOS.notation, Literal(hierarchy, datatype=XSD.string)))
    return graph


def render(rows):
    attribution = "\n".join(f"# {line}" if line else "#" for line in NOTICE.read_text(encoding="utf-8").splitlines())
    body = edition_graph(rows).serialize(format="turtle").rstrip("\n")
    return f"{attribution}\n\n{body}\n".encode("utf-8")


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("--core", type=Path, help="Also check the APQC records in a Core Turtle graph.")
    args = parser.parse_args()
    try:
        rows = elements(WORKBOOK)
        expected = render(rows)
        if args.verify and OUTPUT.read_bytes() != expected:
            raise ValueError("The APQC replay graph differs from the pinned workbook.")
        if args.core:
            count = check_crosswalk(Graph().parse(args.core, format="turtle"), edition_graph(rows))
            print(f"{count} Core APQC records match the pinned edition.")
        if args.write:
            OUTPUT.write_bytes(expected)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{len(rows)} elements in the pinned APQC edition.")


if __name__ == "__main__":
    main()
