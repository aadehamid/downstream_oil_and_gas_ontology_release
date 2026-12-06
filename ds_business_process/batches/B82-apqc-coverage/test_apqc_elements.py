"""Verify the full edition used to answer Q11."""

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS, XSD

from build_apqc_elements import (
    EDITION, OUTPUT, REPO, SOURCE, WORKBOOK, check_crosswalk, checked_rows, elements, render,
)


def test_generated_edition_is_complete():
    rows = elements(WORKBOOK)
    assert len(rows) == 2012
    assert OUTPUT.read_bytes() == render(rows)
    graph = Graph().parse(OUTPUT)
    assert set(graph.subjects()) == {SOURCE[f"apqc-pcf-7.2.2/element/{identifier}"] for identifier, _, _ in rows}
    assert len(graph) == 6 * len(rows)
    for identifier, hierarchy, name in rows:
        element = SOURCE[f"apqc-pcf-7.2.2/element/{identifier}"]
        assert (element, RDF.type, DCTERMS.BibliographicResource) in graph
        assert (element, DCTERMS.isPartOf, EDITION) in graph
        assert set(graph.objects(element, DCTERMS.identifier)) == {Literal(str(identifier))}
        title = Literal(f"APQC Downstream Petroleum PCF v7.2.2, element {identifier}", lang="en")
        assert set(graph.objects(element, DCTERMS.title)) == {title}
        assert set(graph.objects(element, RDFS.label)) == {Literal(name, lang="en")}
        assert set(graph.objects(element, SKOS.notation)) == {Literal(hierarchy, datatype=XSD.string)}


def test_core_apqc_element_records_agree_with_the_pinned_edition():
    core = Graph().parse(REPO / "ds_business_process/ontology/core/core.ttl")
    edition = Graph().parse(OUTPUT)
    assert check_crosswalk(core, edition) == 251

    process, record = next((subject, obj) for subject, obj in core.subject_objects(DCTERMS.references)
                           if (obj, DCTERMS.isPartOf, EDITION) in core)
    core.set((record, DCTERMS.title, Literal("Wrong title")))
    with pytest.raises(ValueError, match=str(DCTERMS.title)):
        check_crosswalk(core, edition)
    core.set((record, DCTERMS.title, edition.value(record, DCTERMS.title)))

    missing = SOURCE["apqc-pcf-7.2.2/element/9999999"]
    core.add((process, SKOS.exactMatch, missing))
    with pytest.raises(ValueError, match="9999999"):
        check_crosswalk(core, edition)
    core.remove((process, SKOS.exactMatch, missing))

    wrong_iri = URIRef("https://example.org/wrong-edition-element")
    core.add((wrong_iri, DCTERMS.isPartOf, EDITION))
    with pytest.raises(ValueError, match="wrong-edition-element"):
        check_crosswalk(core, edition)


@pytest.mark.parametrize(("row", "message"), [
    ((None, "1.1", "Unidentified"), "unique positive integer"),
    ((2, None, "Missing hierarchy"), "hierarchy identifier"),
    ((2, "1..2", "Broken hierarchy"), "hierarchy identifier"),
    ((2, "1.2", "   "), "needs a name"),
    ((1, "1.2", "Duplicate"), "unique positive integer"),
])
def test_workbook_rejects_incomplete_and_duplicate_rows(row, message):
    header = ("PCF ID", "Hierarchy ID", "Name")
    first = (1, "1.1", "First element")
    assert checked_rows(iter([header, (None, None, None), first])) == [first]
    with pytest.raises(ValueError, match=message):
        checked_rows(iter([header, first, row]))
