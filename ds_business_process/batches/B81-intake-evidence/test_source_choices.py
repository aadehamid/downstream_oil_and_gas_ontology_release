"""Check that an integration assignment reuses the selected source owner."""

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.intake.build_picklists import DS, source_lists


SOURCE = URIRef("https://www.w3.org/TR/prov-o/")
TIER = DS["evidence-tier/standards"]


@pytest.fixture
def graphs():
    graphs = {name: Graph() for name in ("core", "integration", "system")}
    graphs["core"].add((SOURCE, RDF.type, DCTERMS.BibliographicResource))
    graphs["core"].add((SOURCE, DCTERMS.title, Literal("PROV-O")))
    graphs["integration"].add((SOURCE, DS.evidenceTier, TIER))
    graphs["integration"].add((TIER, SKOS.inScheme, DS.EvidencePriorityTiers))
    graphs["system"].add((DS.System, DCTERMS.source, SOURCE))
    return graphs


def test_integration_tier_and_reference_choices_keep_the_source_owner(graphs):
    listed = source_lists(graphs)
    expected = {"id": str(SOURCE), "label": "PROV-O", "owner": "core", "tier": "standards"}
    assert listed == {"sources": [expected], "system-sources": [expected]}
    assert listed["sources"][0] is not listed["system-sources"][0]


def test_assignment_cannot_supply_a_missing_record(graphs):
    graphs["core"].remove((SOURCE, None, None))
    graphs["integration"].add((SOURCE, DCTERMS.title, Literal("A label without a record")))
    with pytest.raises(ValueError, match="no selected bibliographic record"):
        source_lists(graphs)


def test_refuses_duplicate_ownership_even_if_separate_modules_have_identical_titles(graphs):
    graphs["system"] += graphs["core"]
    with pytest.raises(ValueError, match="bibliographic owners in core and system"):
        source_lists(graphs)


def test_refuses_tier_outside_the_authorized_scheme(graphs):
    graphs["integration"].remove((TIER, SKOS.inScheme, DS.EvidencePriorityTiers))
    with pytest.raises(ValueError, match="invalid evidence assignment"):
        source_lists(graphs)



def test_same_long_source_titles_stay_resolvable_and_within_workbook_limit(graphs):
    for index in range(3):
        term = URIRef(f"https://example.org/publication/{index}")
        graphs["core"].add((term, RDF.type, DCTERMS.BibliographicResource))
        graphs["core"].add((term, DCTERMS.title, Literal("A" * 230)))
        graphs["core"].add((term, OWL.deprecated, Literal(True)))
        graphs["integration"].add((term, DS.evidenceTier, TIER))
    rows = [row for row in source_lists(graphs)["sources"] if row["id"].startswith("https://example.org/")]
    assert len(rows) == len({row["label"] for row in rows}) == 3
    assert all(len(row["label"]) <= 200 and row["label"].endswith(" (deprecated)") for row in rows)
