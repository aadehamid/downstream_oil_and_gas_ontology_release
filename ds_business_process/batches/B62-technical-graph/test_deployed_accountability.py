"""Check the links required to trace a deployed object to process accountability."""

import csv
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, OWL

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DCAT = Namespace("http://www.w3.org/ns/dcat#")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(f"{DSBP}process/")
RACI = Namespace(f"{DSBP}raci-level/")
PROFILE = Namespace("https://example.org/deployment-profile/")
EX = Namespace("https://example.org/deployment-accountability/")


def test_who_answers_for_a_deployed_object():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/deployed-accountability.ttl")
    for module in ("core", "organization", "value-stream", "data-product", "technical-graph"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "organization/organization-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    query = (PROJECT / "regression/queries/q49-who-answers.rq").read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q49-who-answers.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}

    def answers():
        return {tuple(map(str, row)) for row in graph.query(query)}

    assert answers() == expected
    balance_process = PROCESS["DSBP-P-000217"]
    step_process = PROCESS["DSBP-P-000840"]
    implementation = graph.value(EX.balanceTable, DCAT.qualifiedRelation)
    missing = (
        (implementation, DCAT.hadRole, PROFILE["implements-design"]),
        (EX.balanceDesign, DCTERMS.isPartOf, EX.balanceProduct),
        (balance_process, DSBP.produces, EX.balanceProduct),
        (EX.balanceAccountability, DSBP.raciLevel, RACI.accountable),
    )
    only_adjustment = {row for row in expected if row[0] == str(EX.adjustmentTable)}
    for fact in missing:
        assert fact in graph
        graph.remove(fact)
        assert answers() == only_adjustment, fact
        graph.add(fact)

    realization = (EX.adjustmentStep, DSBP.realizes, step_process)
    graph.remove(realization)
    assert answers() == expected - only_adjustment
    graph.add(realization)

    for retired in (EX.adjustmentStep, step_process, EX.adjustmentLead):
        fact = (retired, OWL.deprecated, Literal(True))
        graph.add(fact)
        assert answers() == expected - only_adjustment
        graph.remove(fact)

    # A second producing process contributes a separate answer for the same object.
    graph.add((step_process, DSBP.produces, EX.balanceProduct))
    assert answers() == expected | {
        tuple(map(str, (EX.balanceTable, EX.balanceDesign, EX.balanceProduct, step_process, EX.adjustmentLead)))
    }
