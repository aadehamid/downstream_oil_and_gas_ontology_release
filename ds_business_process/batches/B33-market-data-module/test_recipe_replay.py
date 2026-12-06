"""Replay published recipe identity and concept retrieval against the current graph."""

import csv
import json
from pathlib import Path
import subprocess

import pytest
from pyshacl import validate

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import SH, XSD

from ds_business_process.validation.dsbp_checks import (
    competency_questions,
    module_questions,
    read_map,
    sources_moved,
)

PROJECT = Path(__file__).resolve().parents[2]
REGRESSION = PROJECT / "regression"
MODULE = PROJECT / "ontology/market-data/market-data.ttl"
SHAPES = MODULE.with_name("market-data-shapes.ttl")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
POSITIONS = "q31b-same-ratio-different-series"
QUERIES = ["q31a-series-of-one-measure", POSITIONS, "q34a-quantified-market-concepts"]
NYMEX = DS["series/crack-nymex-3-2-1"]
GULF = DS["series/crack-usgc-lls-3-2-1"]


def market_graph():
    return Graph().parse(MODULE)


def assert_conforms(graph):
    conforms, _, report = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert conforms, report


def changed_positions(graph):
    assert_conforms(graph)
    question = (REGRESSION / "queries" / f"{POSITIONS}.rq").read_text()
    rows = list(graph.query(question))
    assert all((row.seriesA, row.seriesB) == (NYMEX, GULF) for row in rows)
    return [int(row.position) for row in rows]


def test_saved_recipe_competency_answers():
    cases = json.loads((REGRESSION / "cases.json").read_bytes())
    registered = module_questions(MODULE)
    assert registered == sorted(QUERIES)
    assert cases["market-recipes"]["queries"] == QUERIES
    assert cases["market-issuance"]["queries"] == ["q74-issued-assessment-at-cutoff"]
    assert cases["market-issuance"]["fixtures"]
    graph = market_graph()
    assert_conforms(graph)
    assert competency_questions(graph, REGRESSION / "queries", REGRESSION / "answers", registered) == []


def test_pair_comparison_uses_common_measure_and_exact_ratio():
    graph = market_graph()
    assert changed_positions(graph) == [1, 2, 3]
    measure = graph.value(GULF, DS.seriesOf)
    graph.set((GULF, DS.seriesOf, URIRef("urn:example:different-measure")))
    assert changed_positions(graph) == []
    graph.set((GULF, DS.seriesOf, measure))
    graph.set((GULF, DS.recipeRatio, Literal("6:4:2", datatype=XSD.string)))
    for leg in graph.objects(GULF, DS.leg):
        barrels = int(graph.value(leg, DS.barrels))
        graph.set((leg, DS.barrels, Literal(barrels * 2)))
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



@pytest.mark.parametrize("property_iri", [DS.benchmark, DS.barrels, DS.recipeLegPosition])
def test_incomplete_recipe_reports_the_missing_position_or_leg_value(property_iri):
    graph = market_graph()
    leg = next(leg for leg in graph.objects(GULF, DS.leg)
               if int(graph.value(leg, DS.recipeLegPosition)) == 2)
    graph.remove((leg, property_iri, None))
    conforms, report, _ = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert not conforms
    if property_iri == DS.recipeLegPosition:
        focus, component = GULF, SH.SPARQLConstraintComponent
    else:
        focus, component = leg, SH.MinCountConstraintComponent
    assert any((result, SH.sourceConstraintComponent, component) in report
               for result in report.subjects(SH.focusNode, focus))


def test_market_source_map_covers_the_frozen_source_roster():
    baseline = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
    git = ["git", "--no-replace-objects"]
    result = subprocess.run(
        [*git, "cat-file", "-e", f"{baseline}^{{tree}}"],
        cwd=PROJECT.parent,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        pytest.skip("The frozen predecessor tree is unavailable in this checkout.")

    source_dir = "business_architecture/ontology/market-data"
    release = "business_architecture/ontology/releases/market-data/1.1.0"
    roster = subprocess.check_output(
        [*git, "show", f"{baseline}:{source_dir}/sources.csv"], cwd=PROJECT.parent,
    ).decode()
    old_graph = Graph().parse(data=subprocess.check_output(
        [*git, "show", f"{baseline}:{release}/market-data.ttl"], cwd=PROJECT.parent,
    ), format="turtle")
    rows = read_map(PROJECT / "migration/market-data-source-map.csv")
    assert {row["baseline_iri"].rsplit("/", 1)[1] for row in rows} == {
        row["slug"] for row in csv.DictReader(roster.splitlines())
    }
    assert sources_moved(old_graph, rows, market_graph()) == []

    with Path(__file__).with_name("sources.csv").open(encoding="utf-8", newline="") as source_file:
        registered_urls = {row["url"] for row in csv.DictReader(source_file)}
    assert {row["new_iri"] for row in rows if row["new_iri"]} <= registered_urls
