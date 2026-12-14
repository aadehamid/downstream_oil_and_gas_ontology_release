"""Verify the full edition used to answer Q11."""

import runpy

from pyshacl import validate
import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS, XSD

from ds_business_process.validation.dsbp_checks import competency_questions, core_history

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


def test_review_records_identify_real_pairs_and_edition_scoped_departures():
    from rdflib import Namespace

    project = REPO / "ds_business_process"
    core = Graph().parse(project / "ontology/core/core.ttl")
    # The editorial notes left the graph under DSBP-DEC-0427; the migration record keeps them.
    history = core_history()
    edition = Graph().parse(OUTPUT)
    reviewed = Graph().parse(project / "regression/fixtures/apqc-review.ttl")
    review = Namespace("https://example.org/dsbp/apqc-review/")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    decision = Namespace(str(dsbp) + "apqc-mapping-decision/")
    register = (project / "registers/decision-register.md").read_text(encoding="utf-8")
    seen = set()
    for record in reviewed.subjects(RDF.type, RDF.Statement):
        process = reviewed.value(record, RDF.subject, any=False)
        element = reviewed.value(record, RDF.object, any=False)
        outcome = reviewed.value(record, review.outcome, any=False)
        assert (process, element) not in seen
        seen.add((process, element))
        assert reviewed.value(record, RDF.predicate, any=False) == DCTERMS.references
        assert (process, DCTERMS.references, element) in core
        assert (element, DCTERMS.isPartOf, EDITION) in edition
        assert reviewed.value(record, DCTERMS.isPartOf, any=False) == EDITION
        assert str(reviewed.value(record, DCTERMS.description, any=False) or "").strip()
        citation = str(reviewed.value(record, DCTERMS.bibliographicCitation, any=False) or "").strip()
        assert citation
        notes = " ".join(str(note) for note in history.objects(process, SKOS.editorialNote))
        if outcome == decision.adopted:
            assert set(core.objects(process, DCTERMS.references)) == {element}
            assert (process, dsbp.apqcMappingDecision, decision.adopted) in core
        elif outcome == review["comparison-only"]:
            assert "genuine comparative anchor" in notes
        else:
            assert outcome == review.disqualified
            assert "false-direction match" in notes or "unrelated IT candidate" in notes
    assert seen

    for record in reviewed.subjects(RDF.type, review.Boundary):
        process = reviewed.value(record, DCTERMS.subject, any=False)
        outcome = reviewed.value(record, review.outcome, any=False)
        assert (process, RDF.type, SKOS.Concept) in core
        assert reviewed.value(record, DCTERMS.isPartOf, any=False) == EDITION
        basis = reviewed.value(record, DCTERMS.bibliographicCitation, any=False)
        assert basis
        if outcome == review["hierarchy-departure"]:
            for number in str(basis).split(" and "):
                assert f"| {number} |" in register
        else:
            assert outcome in {decision.rejected, decision["no-candidate"]}
            element = reviewed.value(record, DCTERMS.references, any=False)
            assert (process, DCTERMS.references, element) in core
            assert (element, DCTERMS.isPartOf, EDITION) in edition
            assert (process, dsbp.apqcMappingDecision, outcome) in core


def test_apqc_questions_replay_on_staged_core_and_reject_a_broken_pair():
    project = REPO / "ds_business_process"
    prepare_core = runpy.run_path(str(project / "batches/B70-core-release-shapes/stage_core.py"))["prepare_core"]
    graph = prepare_core(Graph().parse(project / "ontology/core/core.ttl"))
    graph += Graph().parse(OUTPUT)
    regression = project / "regression"
    graph += Graph().parse(regression / "fixtures/apqc-review.ttl")
    shapes = Graph().parse(project / "ontology/core/core-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    questions = ["q11-apqc-references", "q11b-apqc-no-counterpart", "q12-apqc-divergence"]
    findings = competency_questions(graph, regression / "queries", regression / "answers", questions)
    assert not findings, "\n".join(findings)
    pair = URIRef("https://example.org/dsbp/apqc-review/pair-000484-16852")
    outcome = URIRef("https://example.org/dsbp/apqc-review/outcome")
    assert (pair, outcome, None) in graph
    graph.remove((pair, outcome, None))
    broken = competency_questions(graph, regression / "queries", regression / "answers", questions)
    assert any("q11-apqc-references.rq" in finding for finding in broken)
