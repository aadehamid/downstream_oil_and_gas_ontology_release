"""Check that the deployment can distinguish missing and different layer records."""

from pathlib import Path

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import RDF, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/deployment-accountability/")
PROFILE = Namespace("https://example.org/deployment-profile/")


def test_deployed_layers_preserve_gaps_and_report_every_different_pair():
    graph = Graph().parse(PROJECT / "ontology/technical-graph/technical-graph.ttl")
    graph.parse(HERE / "fixtures/deployed-accountability.ttl")
    graph.parse(HERE / "fixtures/deployed-layers.ttl")
    all_pairs = "q48-built-as-designed"
    mismatches = "q48b-layer-differs"

    def answers(name):
        query = (PROJECT / "regression/queries" / f"{name}.rq").read_text(encoding="utf-8")
        return {tuple(str(value) if value is not None else "" for value in row) for row in graph.query(query)}

    assert competency_questions(
        graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [all_pairs, mismatches],
    ) == []

    display = (EX.balanceTable, EX.balanceDesign, PROFILE.curated, PROFILE.curated)
    design_only = (EX.balanceTable, EX.balanceDesign, "design", PROFILE.reported)
    graph.add((EX.balanceDesign, PROFILE.declaredLayer, PROFILE.reported))
    assert answers(mismatches) == set()

    graph.remove((EX.balanceTable, PROFILE.actualLayer, PROFILE.reported))
    assert answers(mismatches) == {tuple(map(str, design_only))}

    graph.remove((EX.balanceDesign, PROFILE.declaredLayer, PROFILE.reported))
    graph.add((EX.balanceTable, PROFILE.actualLayer, Literal("")))
    graph.add((EX.balanceTable, PROFILE.actualLayer, PROFILE.foreign))
    graph.add((PROFILE.foreign, RDF.type, SKOS.Concept))
    graph.add((PROFILE.foreign, SKOS.inScheme, PROFILE.otherScheme))
    assert {row for row in answers(all_pairs) if row[0] == str(EX.balanceTable)} == {tuple(map(str, display))}
    assert answers(mismatches) == set()

    graph.remove((EX.balanceDesign, PROFILE.declaredLayer, PROFILE.curated))
    assert tuple(map(str, (EX.balanceTable, EX.balanceDesign, PROFILE.curated, ""))) in answers(all_pairs)
    assert answers(mismatches) == set()
