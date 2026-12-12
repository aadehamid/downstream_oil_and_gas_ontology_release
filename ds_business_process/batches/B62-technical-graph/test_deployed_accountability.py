"""Check the links required to trace a deployed object to process accountability."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, OWL, RDF

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DCAT = Namespace("http://www.w3.org/ns/dcat#")
DPROD = Namespace("https://www.omg.org/spec/DPROD/")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(f"{DSBP}process/")
RACI = Namespace(f"{DSBP}raci-level/")
PROFILE = Namespace("https://example.org/deployment-profile/")
EX = Namespace("https://example.org/deployment-accountability/")


def test_who_answers_for_a_deployed_object():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/deployed-accountability.ttl")
    shapes = Graph()
    modules = ("core", "organization", "value-stream", "data-product", "technical-graph", "integration")
    for module in modules:
        graph.parse(ontology / module / f"{module}.ttl")
        if module != "core":
            shapes.parse(ontology / module / f"{module}-shapes.ttl")
    # Integration assigns review priority to the bibliography records supplied by Market Data.
    graph.parse(ontology / "market-data/market-data.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report

    core_consumes = (PROCESS["DSBP-P-000217"], DSBP.consumes, EX.adjustmentProduct)
    graph.add(core_consumes)
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    graph.remove(core_consumes)

    # A step must satisfy Integration's stage placement rule even when its
    # Data Product link and realization are valid.
    stage_sequence = (EX.adjustmentStage, DSBP.sequence, Literal(1))
    assert stage_sequence in graph
    graph.remove(stage_sequence)
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "ProductPlacementStage" in report
    graph.add(stage_sequence)

    queries = PROJECT / "regression/queries"
    name = "q49-who-answers"
    assert competency_questions(graph, queries, PROJECT / "regression/answers", [name]) == []
    query = (queries / f"{name}.rq").read_text(encoding="utf-8")

    def answers():
        return {tuple(map(str, row)) for row in graph.query(query)}

    expected = answers()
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

    graph.set((EX.balanceAccountability, DSBP.raciLevel, RACI.responsible))
    assert answers() == only_adjustment
    graph.set((EX.balanceAccountability, DSBP.raciLevel, RACI.accountable))

    for retired in (EX.balanceTable, EX.balanceDesign, EX.balanceProduct, EX.balanceAccountability):
        fact = (retired, OWL.deprecated, Literal(True))
        graph.add(fact)
        assert answers() == only_adjustment, retired
        graph.remove(fact)

    # The exact design product takes precedence over a containing product.
    containing = (EX.adjustmentProduct, DCTERMS.isPartOf, EX.balanceProduct)
    graph.add(containing)
    assert answers() == expected
    graph.remove(containing)

    # A non-product design can use either of the two typed declared outputs.
    membership = (EX.balanceDesign, DCTERMS.isPartOf, EX.balanceProduct)
    graph.remove(membership)
    for attachment, kind in ((DPROD.outputDataset, DCAT.Dataset), (DPROD.outputPort, DCAT.DataService)):
        link = (EX.balanceProduct, attachment, EX.balanceDesign)
        type_fact = (EX.balanceDesign, RDF.type, kind)
        graph.add(link)
        assert answers() == only_adjustment
        graph.add(type_fact)
        assert answers() == expected
        graph.remove(link)
        graph.remove(type_fact)
    graph.add((EX.balanceProduct, DPROD.inputDataset, EX.balanceDesign))
    graph.add((EX.balanceDesign, RDF.type, DCAT.Dataset))
    assert answers() == only_adjustment
    graph.add(membership)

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
