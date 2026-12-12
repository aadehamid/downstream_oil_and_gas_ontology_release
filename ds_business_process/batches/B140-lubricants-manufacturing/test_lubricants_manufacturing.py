"""Check the lubricants process boundary and reproducible Core artifacts."""

from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
AREA = DS["process/DSBP-P-000712"]
BASE_OILS = DS["process/DSBP-P-000895"]
FINISHED = DS["process/DSBP-P-000896"]
MARKETING = DS["process/DSBP-P-000820"]

@pytest.fixture
def working_core():
    return Graph().parse(PROJECT / "ontology/core/core.ttl")


def replay(graph):
    stage = HERE.parent / "B70-core-release-shapes/stage_core.py"
    prepare = runpy.run_path(str(stage))["prepare_core"]
    regression = PROJECT / "regression"
    return competency_questions(prepare(graph), regression / "queries", regression / "answers",
                                ["q88-lubricants-manufacturing"])


def test_lubricant_manufacturing_and_commercial_processes(working_core):
    for process in (BASE_OILS, FINISHED, MARKETING):
        assert set(working_core.objects(process, SKOS.broader)) == {AREA}
    for process in (BASE_OILS, FINISHED):
        sources = set(working_core.objects(process, DCTERMS.source))
        publishers = {working_core.value(source, DCTERMS.publisher, any=False) for source in sources}
        assert None not in publishers and len(publishers) >= 3
        for source in sources:
            assert (source, RDF.type, DCTERMS.BibliographicResource) in working_core
            assert working_core.value(source, DS.accessDate, any=False)
    assert replay(working_core) == []


def test_replay_refuses_to_put_finished_production_under_base_oils(working_core):
    working_core.set((FINISHED, SKOS.broader, BASE_OILS))
    assert any("1 missing" in problem for problem in replay(working_core))


def test_replay_rejects_mandatory_internal_supply_and_packaging(working_core):
    working_core.set((FINISHED, SKOS.scopeNote, Literal(
        "Use internally produced base oils and package all products in containers.", lang="en")))
    assert any("1 missing" in problem for problem in replay(working_core))


def test_replay_rejects_counting_product_release_as_bulk_dispatch(working_core):
    scope = working_core.value(FINISHED, SKOS.scopeNote, any=False)
    dispatch = "Dispatch Products from Production Sites records physical departure or crossing the outbound shipping interface."
    assert dispatch in str(scope)
    replacement = "Finished lubricant manufacturing records dispatch as soon as the product is released."
    working_core.set((FINISHED, SKOS.scopeNote, Literal(str(scope).replace(dispatch, replacement), lang="en")))
    assert any("1 missing" in problem for problem in replay(working_core))


def test_replay_excludes_a_retired_manufacturing_process(working_core):
    deprecated = Literal("1", datatype=XSD.boolean, normalize=False)
    working_core.add((FINISHED, OWL.deprecated, deprecated))
    assert any("1 missing" in problem for problem in replay(working_core))
