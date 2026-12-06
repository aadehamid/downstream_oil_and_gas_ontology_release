"""Verify the full edition used to answer Q11."""

from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS, XSD

from build_apqc_elements import EDITION, OUTPUT, REPO, SOURCE, WORKBOOK, elements, render


def test_generated_edition_is_complete():
    rows = elements(WORKBOOK)
    assert len(rows) == 2012
    assert OUTPUT.read_bytes() == render(rows)
    graph = Graph().parse(OUTPUT)
    edition_ids = {str(identifier) for identifier in graph.objects(None, DCTERMS.identifier)}
    assert edition_ids == {str(identifier) for identifier, _, _ in rows}
    for identifier, hierarchy, name in rows:
        element = SOURCE[f"apqc-pcf-7.2.2/element/{identifier}"]
        assert (element, RDF.type, DCTERMS.BibliographicResource) in graph
        assert (element, DCTERMS.isPartOf, EDITION) in graph
        assert set(graph.objects(element, DCTERMS.identifier)) == {Literal(str(identifier))}
        assert set(graph.objects(element, RDFS.label)) == {Literal(name, lang="en")}
        assert set(graph.objects(element, SKOS.notation)) == {Literal(hierarchy, datatype=XSD.string)}


def test_core_apqc_element_records_agree_with_the_pinned_edition():
    core = Graph().parse(REPO / "ds_business_process/ontology/core/core.ttl")
    edition = Graph().parse(OUTPUT)
    prefix = SOURCE["apqc-pcf-7.2.2/element/"]
    core_records = {term for term in core.subjects(None, None) if str(term).startswith(prefix)}
    referenced = {term for term in core.objects(None, DCTERMS.references) if str(term).startswith(prefix)}
    assert referenced and referenced <= core_records
    assert core_records
    for record in core_records:
        assert (record, RDF.type, DCTERMS.BibliographicResource) in core
        assert set(core.objects(record, DCTERMS.isPartOf)) == {EDITION}
        assert set(core.objects(record, DCTERMS.identifier)) == set(edition.objects(record, DCTERMS.identifier))
        assert set(edition.objects(record, DCTERMS.identifier))
