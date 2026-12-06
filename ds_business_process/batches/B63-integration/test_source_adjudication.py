"""Check source authority and placement against the selected working modules."""

import csv
import json
import re
from pathlib import Path

import pytest

from pyoxigraph import RdfFormat, Store
from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
EX = Namespace("https://example.org/integration-fixture/")


def test_source_decision_has_a_single_concrete_range():
    graph = Graph().parse(PROJECT / "ontology/integration/integration.ttl")
    assert set(graph.objects(DS.sourceDecision, RDFS.range)) == {DS.DefinitionSourceDecision}
    assert (DS.DefinitionSourceDecision, RDF.type, OWL.Class) in graph


def test_explicit_source_decision_class_is_evidenced_and_validated(monkeypatch):
    ontology = PROJECT / "ontology"
    monkeypatch.syspath_prepend(str(PROJECT / "validation"))
    from dsbp_checks import evidence

    integration = Graph().parse(ontology / "integration/integration.ttl")
    manifest = json.loads((ontology / "integration/manifest.json").read_text(encoding="utf-8"))
    records = integration + Graph()
    for dependency in manifest["requires"].values():
        records.parse(PROJECT.parent / dependency["path"])
    assert not evidence(Graph(), integration, [], records=records)

    shape = Graph().parse(ontology / "integration/integration-shapes.ttl")
    data = records + Graph().parse(HERE / "fixtures/source-adjudication.ttl")
    data.remove((EX.specifiedTerm, DS.sourceDecision, EX.choice))
    data.add((EX.choice, RDF.type, DS.DefinitionSourceDecision))
    conforms, _, diagnosis = validate(data, shacl_graph=shape, inference="none")
    assert conforms, diagnosis

    for required in (DS.adoptedSource, DCTERMS.description):
        incomplete = data + Graph()
        incomplete.remove((EX.choice, required, None))
        conforms, report, _ = validate(incomplete, shacl_graph=shape, inference="none")
        assert not conforms
        assert any((result, SH.resultPath, required) in report
                   for result in report.subjects(SH.focusNode, EX.choice))


def test_authority_comes_from_a_valid_recorded_decision():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/source-adjudication.ttl")
    for module in ("core", "kpi", "lane", "market-data", "value-stream", "integration"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "integration/integration-shapes.ttl")
    query = PROJECT / "regression/queries/q44a-adopted-definition-source.rq"
    with (PROJECT / "regression/answers/q44a-adopted-definition-source.csv").open(newline="", encoding="utf-8") as stream:
        expected = set(tuple(row.values()) for row in csv.DictReader(stream))

    def answers(data):
        return {tuple("" if value is None else str(value) for value in row)
                for row in data.query(query.read_text(encoding="utf-8"))}

    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    assert answers(graph) == expected
    anonymous = Graph()
    decision = BNode()
    for triple in graph:
        anonymous.add(tuple(decision if term == EX.choice else term for term in triple))
    assert validate(anonymous, shacl_graph=shapes, inference="none")[0]
    assert answers(anonymous) == {(term, "", source, reason) for term, _, source, reason in expected}
    for added, removed in (
        ((EX.choice, DS.adoptedSource, EX.standard), None),
        (None, (EX.specifiedTerm, DCTERMS.source, EX.sectorSource)),
        ((EX.choice, DCTERMS.description, Literal("Wrong language", lang="fr")),
         (EX.choice, DCTERMS.description, None)),
    ):
        altered = graph + Graph()
        if removed:
            altered.remove(removed)
        if added:
            altered.add(added)
        assert not validate(altered, shacl_graph=shapes, inference="none")[0]
        assert answers(altered) == set()


def test_named_and_anonymous_qualified_citations_have_the_same_measure_attribution():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(ontology / "core/core.ttl").parse(ontology / "kpi/kpi.ttl")
    shapes = Graph().parse(ontology / "kpi/kpi-shapes.ttl")
    query = (PROJECT / "regression/queries/q44-sources.rq").read_text(encoding="utf-8")
    records = {}
    expected = set()
    for relation, identifier in ((DS.publicFormula, EX.formulaRecord), (DS.measurePopulation, EX.populationRecord)):
        measure, record = next(graph.subject_objects(relation))
        assert isinstance(record, BNode)
        source = graph.value(record, DCTERMS.source, any=False)
        title = graph.value(source, DCTERMS.title, any=False)
        expected.add((measure, relation, source, title))
        records[record] = identifier
    named = Graph()
    for triple in graph:
        named.add(tuple(records.get(term, term) for term in triple))
    assert validate(named, shacl_graph=shapes, inference="none")[0]
    answers = set(named.query(query))
    assert expected <= answers
    assert not {row[0] for row in answers} & set(records.values())
    assert answers == set(graph.query(query))


@pytest.mark.parametrize("produce_kind_declared", [True, False])
def test_measure_placement_counterexamples_match_shape_focus_nodes(produce_kind_declared):
    ontology = PROJECT / "ontology/integration"
    data = Graph().parse(ontology / "integration.ttl")
    regression = PROJECT / "regression"
    question = "q38a-measure-placement-is-contextual"
    query = (regression / "queries" / f"{question}.rq").read_text(encoding="utf-8")
    data.parse(regression / "fixtures/measure-placement-conflicts.ttl")
    if not produce_kind_declared:
        data.remove((DS.produces, DS.placementKind, None))
    with (regression / "control-answers" / f"{question}.csv").open(newline="", encoding="utf-8") as stream:
        expected = [tuple(row) for row in list(csv.reader(stream))[1:]]
    assert sorted(tuple(map(str, row)) for row in data.query(query)) == sorted(expected)
    store = Store()
    store.load(data.serialize(format="nt"), format=RdfFormat.N_TRIPLES)
    assert sorted(tuple(term.value for term in row) for row in store.query(query)) == sorted(expected)

    shapes = Graph().parse(ontology / "integration-shapes.ttl")
    conforms, report, _ = validate(data, shacl_graph=shapes, inference="none")
    assert not conforms
    shape = DS["modules/integration/shapes/MeasurePlacement"]
    found = {str(report.value(result, SH.focusNode)) for result in report.subjects(SH.sourceShape, shape)}
    assert found == {row[0] for row in expected}


def test_authority_guide_ranks_match_the_integration_scheme():
    folder = PROJECT / "ontology/integration"
    graph = Graph().parse(folder / "integration.ttl")
    guide = (folder / "authority.md").read_text(encoding="utf-8")
    ranks = [(int(rank), label) for rank, label in re.findall(r"^\| (\d+) \| ([^|]+) \|$", guide, re.M)]
    expected = sorted((int(graph.value(tier, DS.rank, any=False)),
                       str(graph.value(tier, SKOS.prefLabel, any=False)))
                      for tier in graph.subjects(SKOS.inScheme, DS.EvidencePriorityTiers))
    assert len(expected) == 4
    assert ranks == expected


def test_placement_kinds_apply_to_declared_provider_properties():
    ontology = PROJECT / "ontology"
    data = Graph().parse(ontology / "integration/integration.ttl")
    shapes = Graph().parse(ontology / "integration/integration-shapes.ttl")
    providers = {
        "kpi": {"informsProcess", "isMeasureOf"},
        "market-data": {"priceOf", "region", "seriesOf"},
        "lane": {"officeLane"},
        "value-stream": {"consumes", "measureLink", "produces", "realizes", "usesCapability"},
    }
    expected = {DS[name]: DS["placement-kind/owning-process" if name == "produces" else "placement-kind/context"]
                for names in providers.values() for name in names}
    assert set(data.subject_objects(DS.placementKind)) == set(expected.items())
    assert set(data.subjects(SKOS.inScheme, DS.ProcessPlacementKinds)) == set(expected.values())
    placement_shape = DS["modules/integration/shapes/PlacementClaims"]
    assert set(shapes.objects(placement_shape, SH.targetNode)) == expected.keys()
    for module, names in providers.items():
        graph = Graph().parse(ontology / module / f"{module}.ttl")
        for name in names:
            assert (DS[name], RDF.type, OWL.ObjectProperty) in graph


def test_declared_placement_counts_distinguish_zero_use_from_production():
    query = (PROJECT / "regression/queries/q38b-placement-kinds.rq").read_text(encoding="utf-8")
    data = Graph().parse(PROJECT / "ontology/integration/integration.ttl")
    counts = {row.relation: (row.kind, int(row.links)) for row in data.query(query)}
    assert counts[DS.produces] == (DS["placement-kind/owning-process"], 0)
    assert counts[DS.consumes] == (DS["placement-kind/context"], 0)
    data.add((EX.producer, DS.produces, EX.dataProduct))
    data.add((EX.producer, DS.produces, EX.otherDataProduct))
    data.add((EX.consumer, DS.consumes, EX.dataProduct))
    counts = {row.relation: (row.kind, int(row.links)) for row in data.query(query)}
    assert counts[DS.produces] == (DS["placement-kind/owning-process"], 2)
    assert counts[DS.consumes] == (DS["placement-kind/context"], 1)
    store = Store()
    store.load(data.serialize(format="nt"), format=RdfFormat.N_TRIPLES)
    assert {row["relation"].value: (row["kind"].value, int(row["links"].value)) for row in store.query(query)} == {
        str(relation): (str(kind), count) for relation, (kind, count) in counts.items()
    }


def test_typical_kpi_placements_preserve_relation_and_role():
    question = "q37a-typical-kpi-placement"
    regression = PROJECT / "regression"
    query = (regression / "queries" / f"{question}.rq").read_text(encoding="utf-8")
    graph = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    with (regression / "answers" / f"{question}.csv").open(newline="", encoding="utf-8") as stream:
        expected = [tuple(row.values()) for row in csv.DictReader(stream)]
    assert sorted(tuple(map(str, row)) for row in graph.query(query)) == sorted(expected)

    measure = DS["measure/DSBP-M-000008"]
    assert {row.relation for row in graph.query(query) if row.measure == measure} == {
        DS.isMeasureOf, DS.informsProcess,
    }
    graph.remove((measure, DS.measureRole, DS["measure-role/typical-kpi"]))
    assert all(row.measure != measure for row in graph.query(query))


def test_concept_placement_keeps_data_products_and_benchmark_paths_distinct():
    regression = PROJECT / "regression"
    case = json.loads((regression / "cases.json").read_text(encoding="utf-8"))["concept-placement"]
    data = Graph()
    for name in case["modules"]:
        data.parse(PROJECT / "ontology" / name / f"{name}.ttl")
    for fixture in case["fixtures"]:
        data.parse(PROJECT / fixture)
    for name in case["default_graph_shapes"]:
        shapes = Graph().parse(PROJECT / "ontology" / name / f"{name}-shapes.ttl")
        conforms, _, report = validate(data, shacl_graph=shapes, inference="none")
        assert conforms, report

    query = (regression / "queries/q37b-concept-placement.rq").read_text(encoding="utf-8")
    with (regression / "answers/q37b-concept-placement.csv").open(newline="", encoding="utf-8") as stream:
        expected = [tuple(row.values()) for row in csv.DictReader(stream)]
    actual = [tuple(str(term) if term is not None else "" for term in row) for row in data.query(query)]
    assert sorted(actual) == sorted(expected)
    store = Store()
    store.load(data.serialize(format="nt"), format=RdfFormat.N_TRIPLES)
    assert sorted(tuple(term.value if term is not None else "" for term in row) for row in store.query(query)) == sorted(expected)

    measure = DS["measure/DSBP-M-000032"]
    data.remove((measure, RDF.type, DS.MeasureDefinition))
    assert {row.relation for row in data.query(query)} == {DS.consumes, DS.produces}
