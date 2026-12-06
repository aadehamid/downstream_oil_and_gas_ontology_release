"""Replay published recipe identity and concept retrieval against the current graph."""

from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import XSD

from ds_business_process.validation.dsbp_checks import competency_questions

PROJECT = Path(__file__).resolve().parents[2]
REGRESSION = PROJECT / "regression"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
POSITIONS = "q31b-same-ratio-different-series"
QUERIES = ["q31a-series-of-one-measure", POSITIONS, "q34a-quantified-market-concepts"]
NYMEX = DS["series/crack-nymex-3-2-1"]
GULF = DS["series/crack-usgc-lls-3-2-1"]


def market_graph():
    return Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")


def changed_positions(graph):
    question = (REGRESSION / "queries" / f"{POSITIONS}.rq").read_text()
    rows = list(graph.query(question))
    assert all((row.seriesA, row.seriesB) == (NYMEX, GULF) for row in rows)
    return [int(row.position) for row in rows]


def test_saved_recipe_competency_answers():
    assert competency_questions(
        market_graph(), REGRESSION / "queries", REGRESSION / "answers", QUERIES
    ) == []


def test_pair_comparison_uses_common_measure_and_exact_ratio():
    graph = market_graph()
    assert changed_positions(graph) == [1, 2, 3]
    measure = graph.value(GULF, DS.seriesOf)
    graph.set((GULF, DS.seriesOf, URIRef("urn:example:different-measure")))
    assert changed_positions(graph) == []
    graph.set((GULF, DS.seriesOf, measure))
    graph.set((GULF, DS.recipeRatio, Literal("6:4:2", datatype=XSD.string)))
    assert changed_positions(graph) == []


def test_pair_comparison_identifies_reordered_benchmarks_at_their_positions():
    graph = market_graph()
    left = {int(graph.value(leg, DS.recipeLegPosition)): leg for leg in graph.objects(NYMEX, DS.leg)}
    right = {int(graph.value(leg, DS.recipeLegPosition)): leg for leg in graph.objects(GULF, DS.leg)}
    for position in (1, 2, 3):
        graph.set((right[position], DS.benchmark, graph.value(left[position], DS.benchmark)))
    assert changed_positions(graph) == []

    gasoline = graph.value(right[2], DS.benchmark)
    distillate = graph.value(right[3], DS.benchmark)
    graph.set((right[2], DS.benchmark, distillate))
    graph.set((right[3], DS.benchmark, gasoline))
    assert changed_positions(graph) == [2, 3]

    graph.remove((right[2], DS.benchmark, None))
    assert changed_positions(graph) == [3]
