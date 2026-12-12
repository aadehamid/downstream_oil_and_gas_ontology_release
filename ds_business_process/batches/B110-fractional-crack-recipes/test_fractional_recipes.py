"""Validate fractional recipes independently of conventional integer recipes."""

from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions, fixture_defects

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MARKET = PROJECT / "ontology/market-data"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/fractional-recipe/")
QUESTION = "q80-fractional-crack-recipe"
DECIMAL = URIRef("http://www.w3.org/2001/XMLSchema#decimal")
DOUBLE = URIRef("http://www.w3.org/2001/XMLSchema#double")


@pytest.fixture()
def graph():
    return Graph().parse(MARKET / "market-data.ttl").parse(HERE / "fixtures/martinez-recipe.ttl")


def conforms(graph):
    return validate(graph, shacl_graph=Graph().parse(MARKET / "market-data-shapes.ttl"))


def test_optional_fractional_profile_passes_and_returns_exact_answer(graph):
    fixture = Graph().parse(HERE / "fixtures/martinez-recipe.ttl")
    assert fixture_defects(fixture, graph - fixture, str(EX)) == []
    assert (DS.FractionalCrackSpreadSeries, RDF.type, None) in graph
    okay, _, report = conforms(graph)
    assert okay, report
    assert competency_questions(graph, PROJECT / "regression/queries", PROJECT / "regression/answers",
                                [QUESTION]) == []


@pytest.mark.parametrize("value", [
    Literal("0", datatype=DECIMAL),
    Literal("-0.25", datatype=DECIMAL),
    Literal("0.25", datatype=DOUBLE),
    Literal("0.25"),
    Literal(1),
])
def test_rejects_invalid_fractional_quantity(graph, value):
    graph.set((EX.diesel, DS.legBarrels, value))
    assert not conforms(graph)[0]


@pytest.mark.parametrize(("subject", "predicate", "value"), [
    (EX.martinez, DS.recipeRatio, Literal("3:2:1")),
    (EX.martinez, DS.leg, DS["leg/crack-nymex-3-2-1--nymex-wti"]),
    (EX.martinez, DS.productLeg, EX.crude),
    (EX.diesel, DS.legPriceDefinition, EX.unknown),
    (EX.martinez, RDF.value, Literal("11.90", datatype=DECIMAL)),
])
def test_rejects_mixed_profiles_or_price_values(graph, subject, predicate, value):
    graph.add((subject, predicate, value))
    assert not conforms(graph)[0]


@pytest.mark.parametrize("predicate", [DS.crudeLeg, DS.productLeg, DS.publishedRecipeName])
def test_rejects_missing_recipe_field(graph, predicate):
    graph.remove((EX.martinez, predicate, None))
    assert not conforms(graph)[0]


def test_preserves_existing_integer_recipe_shape(graph):
    graph.set((DS["leg/crack-nymex-3-2-1--nymex-wti"], DS.barrels, Literal("3.0", datatype=DECIMAL)))
    assert not conforms(graph)[0]


def test_a_leg_cannot_have_two_recipe_owners(graph):
    other = EX.second_recipe
    for predicate, value in list(graph.predicate_objects(EX.martinez)):
        graph.add((other, predicate, value))
    assert not conforms(graph)[0]


def test_existing_recipe_still_requires_scheme_membership(graph):
    graph.remove((DS["series/crack-nymex-3-2-1"], SKOS.topConceptOf, None))
    assert not conforms(graph)[0]
