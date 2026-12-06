"""Build the neutral replay input from the pinned APQC Downstream Petroleum workbook."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from openpyxl import load_workbook
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
WORKBOOK = REPO / "business_architecture/reference/APQC-PCF-Downstream-Petroleum-v7.2.2.xlsx"
WORKBOOK_SHA256 = "4d00b39f8008017a2686fef0c46c5d45e36a7d7030c6e8b4cf19333ccc13dc53"
NOTICE = HERE.parent / "B75-release-rights/APQC-NOTICE.txt"
OUTPUT = HERE / "apqc-elements.ttl"
SOURCE = Namespace("https://w3id.org/ds-bp/ontology/source/")
EDITION = SOURCE["apqc-pcf-7.2.2"]


def elements(workbook):
    if sha256(workbook.read_bytes()).hexdigest() != WORKBOOK_SHA256:
        raise ValueError("Use the pinned APQC Downstream Petroleum PCF 7.2.2 workbook.")
    book = load_workbook(workbook, read_only=True)
    try:
        source = book["Combined"].values
        if next(source)[:3] != ("PCF ID", "Hierarchy ID", "Name"):
            raise ValueError("Unexpected APQC workbook columns.")
        rows = [(identifier, str(hierarchy), name.strip()) for identifier, hierarchy, name, *_ in source
                if identifier is not None]
    finally:
        book.close()
    ids = {identifier for identifier, _, _ in rows}
    if len(ids) != len(rows) or any(type(identifier) is not int or identifier <= 0 for identifier in ids):
        raise ValueError("Each APQC element needs one unique positive integer identifier.")
    return rows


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
    args = parser.parse_args()
    try:
        rows = elements(WORKBOOK)
        expected = render(rows)
        if args.verify and OUTPUT.read_bytes() != expected:
            raise ValueError("The APQC replay graph differs from the pinned workbook.")
        if args.write:
            OUTPUT.write_bytes(expected)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{len(rows)} elements in the pinned APQC edition.")


if __name__ == "__main__":
    main()
