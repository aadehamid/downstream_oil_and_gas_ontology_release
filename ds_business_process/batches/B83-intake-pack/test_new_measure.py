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
