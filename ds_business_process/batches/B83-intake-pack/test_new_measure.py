"""Check the evidence and approval boundaries of a new-measure plan."""

from copy import deepcopy
from hashlib import sha256
import json

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.intake import approval, new_measure
from ds_business_process.intake.build_picklists import DS

SOURCE = "https://example.org/measure-guide"


@pytest.fixture
def kpi():
    graph = Graph()
    for path, scheme in (
        ("construction-kind/ratio", DS.ConstructionKind),
        ("construction-kind/base", DS.ConstructionKind),
        ("additivity/non-additive", DS.Additivity),
        ("additivity/additive", DS.Additivity),
        ("component-role/numerator", DS.ComponentRole),
        ("component-role/denominator", DS.ComponentRole),
    ):
        graph.add((DS[path], SKOS.inScheme, scheme))
    return graph


def author():
    return {
        "format": 1, "construction": "ratio", "additivity": "non-additive",
        "additivityReason": "Recompute the ratio from matched numerator and denominator totals.",
        "components": [{"role": "numerator", "label": "Served volume"},
                       {"role": "denominator", "label": "Requested volume"}],
        "populationSource": SOURCE,
        "sources": [{"source": SOURCE, "locator": "Section 4", "passage": "Divide served volume by requested volume.",
                     "accessDate": "2026-12-07"}],
    }


def test_ratio_requires_nonadditivity_and_both_components(kpi):
    record = author()
    verified = new_measure.read_authoring(json.dumps(record), kpi)
    assert verified["definitionEvidence"] == record["sources"]
    assert verified["populationSource"] == SOURCE
    wrong = {**record, "populationSource": "https://example.org/another-measure"}
    with pytest.raises(ValueError, match="population source must name a recorded source"):
        new_measure.read_authoring(json.dumps(wrong), kpi)
    wrong = {**record, "additivity": "additive"}
    with pytest.raises(ValueError, match="ratio must be non-additive"):
        new_measure.read_authoring(json.dumps(wrong), kpi)
    wrong = {**record, "components": record["components"][:1]}
    with pytest.raises(ValueError, match="component roles"):
        new_measure.read_authoring(json.dumps(wrong), kpi)


def test_out_of_list_evidence_must_match_the_signed_url_and_public_bibliography(kpi):
    sources = author()["sources"]
    answers = {"3.5": "@new-document", "3.5.detail": f"Section 4. {SOURCE}."}
    unrelated = {**answers, "3.5.detail": "Section 4. https://example.org/unrelated."}
    with pytest.raises(ValueError, match="signed 3.5 detail"):
        new_measure.validate_sources(None, {}, kpi, sources, unrelated)
    omitted = {**answers, "3.5.detail": f"Section 4. {SOURCE}. Read https://example.org/second-guide too."}
    with pytest.raises(ValueError, match="every source URL"):
        new_measure.validate_sources(None, {}, kpi, sources, omitted)
    with pytest.raises(ValueError, match="public bibliography owner"):
        new_measure.validate_sources(None, {}, kpi, sources, answers)
    subject = URIRef(SOURCE)
    kpi.add((subject, RDF.type, DCTERMS.BibliographicResource))
    for key, value in [(DCTERMS.title, "Measure guide"), (DCTERMS.publisher, "Example publisher"),
                       (DCTERMS.hasVersion, "Version 1"), (DS.accessDate, "2026-12-07")]:
        kpi.add((subject, key, Literal(value)))
    new_measure.validate_sources(None, {}, kpi, sources, answers)
    assert sources[0]["sourceOwner"] == "kpi"


def test_new_measure_approval_binds_the_plan_and_domain_confirmation():
    plan = b'{"proposal":{"kind":"new-measure"}}'
    roles = {"data-owner", "architect", "domain-confirmation"}
    signature = {"name": "Example reviewer", "date": "2026-12-07", "words": "Approve the rehearsal."}
    record = {"format": 2, "outcome": "approved", "scope": "rehearsal", "decision": "TRAINING-1",
              "proposalSha256": sha256(plan).hexdigest(), "signatures": {role: signature for role in roles}}
    def verify(actual, content=plan):
        return approval.verify(json.dumps(actual).encode(), content, preview=True, route="minor",
                               signoff_roles=roles, kind="new-measure")

    assert verify(record) == "TRAINING-1"
    with pytest.raises(ValueError, match="different new measure plan"):
        verify(record, plan + b" ")
    changed = deepcopy(record)
    del changed["signatures"]["domain-confirmation"]
    with pytest.raises(ValueError, match="must match the plan's sign-off roles"):
        verify(changed)


def test_source_graph_preserves_the_approved_population_and_distinct_processes(kpi):
    from rdflib.compare import isomorphic
    from ds_business_process.intake import compare_new_measures, measure_additions

    subject = URIRef(SOURCE)
    kpi.add((subject, RDF.type, DCTERMS.BibliographicResource))
    for key, value in [(DCTERMS.title, "Measure guide"), (DCTERMS.publisher, "Example publisher"),
                       (DCTERMS.hasVersion, "Version 1"), (DS.accessDate, "2026-12-07")]:
        kpi.add((subject, key, Literal(value)))
    core = Graph()
    measured, informed = DS["process/DSBP-P-000001"], DS["process/DSBP-P-000002"]
    for process in (measured, informed):
        core.add((process, RDF.type, SKOS.Concept))
        core.add((process, DS.taxonomyLevel, Literal(4)))
    notes = new_measure.read_authoring(json.dumps(author()), kpi)
    notes["definitionEvidence"][0]["sourceOwner"] = "kpi"
    facts = {
        **notes, "name": "Example service ratio", "aliases": ["Example fill rate"],
        "definition": "The share of requested volume that the provider serves.", "unit": "Percent",
        "grain": "One value per service and month.", "calculation": "Divide served volume by requested volume.",
        "includes": "Documented requests", "excludes": "Withdrawn requests", "direction": "",
        "nature": str(DS["measure-nature/operational"]), "natureReason": "It compares two physical quantities.",
        "roles": [{"role": str(DS["measure-role/analysis"]), "reason": "It explains service results."}],
        "measuredProcess": str(measured), "informedProcesses": [str(informed)],
    }
    neighbor = DS["measure/DSBP-M-000005"]
    kpi.add((neighbor, RDF.type, DS.MeasureDefinition))
    facts["distinctions"] = [{
        "measure": str(neighbor),
        "newNote": "This ratio divides volume by requested volume.",
        "existingNote": "This measure gives the numerator in volume units.",
    }]
    notation = measure_additions.next_notation(["DSBP-M-000002", "DSBP-M-000005"])
    assert notation == "DSBP-M-000006"
    proposed = measure_additions.addition(facts, notation, DS, {"kpi": kpi, "core": core})
    measure = DS[f"measure/{notation}"]
    population = proposed.value(measure, DS.measurePopulation, any=False)
    assert (population, DCTERMS.source, subject) in proposed
    assert (population, DS.excludes, Literal(facts["excludes"], lang="en")) in proposed
    assert (measure, DS.isMeasureOf, measured) in proposed
    assert (measure, DS.informsProcess, informed) in proposed
    assert len(list(proposed.objects(measure, DS.hasComponent))) == 2
    assert (measure, DS.notToBeConfusedWith, neighbor) in proposed
    assert (neighbor, SKOS.scopeNote, Literal(facts["distinctions"][0]["existingNote"], lang="en")) in proposed
    assert not list(kpi.objects(measure, SKOS.prefLabel))
    after = Graph().parse(data=(kpi + proposed).serialize(format="turtle"), format="turtle")
    recovered, = compare_new_measures.recover(kpi, after)
    assert recovered["subject"] == str(measure)
    recovered_graph = Graph().parse(data="\n".join(recovered["statements"]), format="turtle")
    assert isomorphic(recovered_graph, proposed)
    other_note = (neighbor, SKOS.scopeNote, Literal("Unrelated scope note", lang="en"))
    after.add(other_note)
    with pytest.raises(ValueError, match="does not identify one scope note"):
        compare_new_measures.recover(kpi, after)
    after.remove(other_note)
    unrelated_alias = (neighbor, SKOS.altLabel, Literal("Unrelated name", lang="en"))
    after.add(unrelated_alias)
    with pytest.raises(ValueError, match="outside the recovered measure additions"):
        compare_new_measures.recover(kpi, after)
    after.remove(unrelated_alias)

    part = next(after.objects(measure, DS.hasComponent))
    label = after.value(part, DS.componentLabel, any=False)
    repeated = (part, DS.componentLabel, Literal("Unexpected second label"))
    after.add(repeated)
    with pytest.raises(ValueError, match="Unsupported .* statement"):
        compare_new_measures.recover(kpi, after)
    after.remove(repeated)
    after.remove((part, DS.componentLabel, label))
    with pytest.raises(ValueError, match="incomplete .* record"):
        compare_new_measures.recover(kpi, after)


def test_measure_link_requests_keep_positions_and_deployment_questions_separate():
    document = {
        "selection": {"commit": "verified-commit", "preview": True},
        "proposal": {"sourceKey": "example"},
        "request": {"answers": {
            "6.3": ["", "https://example.org/step", "@not-in-list"],
            "6.3.detail": "The missing step needs a process request.",
            "6.4": ["", "https://example.org/informs"],
            "6.5": ["", "Example report, page 1."],
            "7.1": "example.schema.view",
            "7.1.detail": "Check the requesting deployment.",
            "7.8": "Example report",
            "7.9": "Example catalog record",
            "2.2": "Unrelated definition",
        }},
    }
    record = new_measure.link_requests(document, decision="TRAINING-1", proposal_digest="a" * 64,
                                       approval_digest="b" * 64)
    assert record["preview"]
    assert record["valueStreamRequests"] == [
        {"position": 2, "step": "https://example.org/step", "relationship": "https://example.org/informs",
         "evidence": "Example report, page 1."},
        {"position": 3, "step": "@not-in-list", "detail": "The missing step needs a process request."},
    ]
    assert record["deploymentAnswers"] == {
        "7.1": "example.schema.view", "7.1.detail": "Check the requesting deployment.",
        "7.8": "Example report", "7.9": "Example catalog record",
    }
