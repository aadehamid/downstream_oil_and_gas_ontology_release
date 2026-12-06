"""Check that measure lineage follows evidence specific to each output."""

import csv
from pathlib import Path

from pyshacl import validate
import pytest
from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, RDFS, SH

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
EX = Namespace("https://example.org/technical-graph-fixture/")
PROV = Namespace("http://www.w3.org/ns/prov#")


def test_reported_measure_lineage_requires_a_derivation_for_each_input():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/measure-lineage.ttl")
    for module in ("core", "kpi", "party", "system", "technical-graph"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "technical-graph/technical-graph-shapes.ttl")
    shapes.parse(ontology / "system/system-shapes.ttl")
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    query = (PROJECT / "regression/queries/q45a-reported-measure-lineage.rq").read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q45a-reported-measure-lineage.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}

    def answers():
        return {tuple(str(value) if value is not None else "" for value in row) for row in graph.query(query)}

    assert answers() == expected
    association = graph.value(EX.publishedOutput, PROV.qualifiedDerivation)
    graph.set((association, PROV.hadActivity, EX.differentRun))
    assert EX.qualifiedInput not in {row.input for row in graph.query(query)}
    graph.add((EX.publishedOutput, PROV.wasDerivedFrom, EX.qualifiedInput))
    assert EX.qualifiedInput not in {row.input for row in graph.query(query)}
    graph.remove((EX.publishedOutput, PROV.wasDerivedFrom, EX.qualifiedInput))
    graph.remove((association, PROV.hadActivity, None))
    graph.set((association, RDF.type, EX.RecordedRevision))
    graph.add((EX.RecordedRevision, RDFS.subClassOf, PROV.Revision))
    assert answers() == expected
    graph.remove((EX.publishedOutput, PROV.qualifiedDerivation, association))
    graph.add((EX.publishedOutput, PROV.qualifiedRevision, association))
    graph.set((association, RDF.type, PROV.Quotation))
    assert EX.qualifiedInput not in {row.input for row in graph.query(query)}
    graph.set((association, RDF.type, EX.RecordedRevision))
    assert answers() == expected

    unnamed = BNode()
    graph.add((unnamed, RDF.type, PROV.Entity))
    graph.add((unnamed, Namespace("https://w3id.org/ds-bp/ontology/").versionOf, EX.sourceAsset))
    graph.add((EX.publishedOutput, PROV.wasDerivedFrom, unnamed))
    graph.add((EX.publishedOutput, PROV.wasDerivedFrom, EX.publishedOutput))
    assert answers() == expected
    graph.add((EX.otherOutput, PROV.wasDerivedFrom, EX.otherInput))
    assert any(row.report == EX.untracedReport and row.input == EX.otherInput for row in graph.query(query))


def test_reported_measure_checks_use_each_contributing_version():
    from ds_business_process.validation.dsbp_checks import answer_rows, question_graph, read_answer

    root = PROJECT / "regression"
    query = root / "queries/q46b-checks-on-reported-versions.rq"
    graph = Graph().parse(HERE / "fixtures/measure-lineage.ttl")
    for module in ("technical-graph", "kpi"):
        graph.parse(PROJECT / f"ontology/{module}/{module}.ttl")
    columns, expected = read_answer(root / "answers/q46b-checks-on-reported-versions.csv")

    def answers():
        projected, rows = answer_rows(question_graph(graph, query), query.read_text(encoding="utf-8"))
        assert projected == columns
        return set(rows)

    assert answers() == set(expected)
    current_query = root / "queries/q46a-latest-recorded-refresh.rq"
    current = list(graph.query(current_query.read_text(encoding="utf-8")))
    assert {(row.asset, row.version, row.observation) for row in current} == {
        (EX.sourceAsset, EX.newerInput, EX.checkOnNewerInput),
    }

    derivation = graph.value(EX.publishedOutput, PROV.qualifiedDerivation, any=False)
    graph.set((derivation, PROV.hadActivity, EX.differentRun))
    assert answers() == {row for row in expected if row[4] != str(EX.qualifiedInput)}
    graph.add((EX.publishedOutput, PROV.wasDerivedFrom, EX.qualifiedInput))
    assert answers() == {row for row in expected if row[4] != str(EX.qualifiedInput)}
    graph.remove((EX.publishedOutput, PROV.wasDerivedFrom, EX.qualifiedInput))
    graph.add((EX.directInput, PROV.wasDerivedFrom, EX.newerInput))
    assert {row[4] for row in answers()} == {str(node) for node in (
        EX.directInput, EX.newerInput, EX.publishedOutput, EX.otherOutput,
    )}


def test_latest_refresh_distinguishes_failed_unknown_and_absent_check_outcomes():
    ontology = PROJECT / "ontology"
    graph = Graph().parse(HERE / "fixtures/refresh-outcomes.ttl")
    graph.parse(ontology / "technical-graph/technical-graph.ttl")
    shapes = Graph().parse(ontology / "technical-graph/technical-graph-shapes.ttl")
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    query = (PROJECT / "regression/queries/q46a-latest-recorded-refresh.rq").read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q46a-latest-recorded-refresh.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream) if row["asset"] != str(EX.sourceAsset)}
    assert {tuple(str(value) if value is not None else "" for value in row) for row in graph.query(query)} == expected


def test_latest_refresh_compares_writes_across_all_designated_builders():
    from rdflib.namespace import XSD

    graph = Graph().parse(HERE / "fixtures/refresh-outcomes.ttl")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    graph.add((EX.asset, dsbp.builtBy, EX.unrelatedBuilder))
    query = (PROJECT / "regression/queries/q46a-latest-recorded-refresh.rq").read_text(encoding="utf-8")

    def asset_versions():
        return {row.version for row in graph.query(query) if row.asset == EX.asset}

    assert asset_versions() == {EX.unrelatedVersion}
    graph.set((EX.unrelatedRun, PROV.endedAtTime, Literal("2026-09-17T14:00:00+02:00", datatype=XSD.dateTime)))
    assert asset_versions() == {EX.recordedVersion, EX.unrelatedVersion}


@pytest.mark.parametrize("case", ["missing", "plain text", "no offset", "ill-typed", "two recorded times"])
def test_latest_refresh_stays_unknown_when_a_designated_completion_cannot_be_ordered(case):
    from rdflib.namespace import XSD

    graph = Graph().parse(HERE / "fixtures/refresh-outcomes.ttl")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    graph.add((EX.asset, dsbp.builtBy, EX.unrelatedBuilder))
    field = (EX.unrelatedRun, PROV.endedAtTime)
    if case == "missing":
        graph.remove((*field, None))
    elif case == "plain text":
        graph.set((*field, Literal("2026-09-19T12:00:00Z")))
    elif case == "no offset":
        graph.set((*field, Literal("2026-09-19T12:00:00", datatype=XSD.dateTime)))
    elif case == "ill-typed":
        graph.set((*field, Literal("yesterday", datatype=XSD.dateTime)))
    else:
        graph.add((*field, Literal("2026-09-20T12:00:00Z", datatype=XSD.dateTime)))
    query = (PROJECT / "regression/queries/q46a-latest-recorded-refresh.rq").read_text(encoding="utf-8")
    assert {row.asset for row in graph.query(query)} == {EX.uncheckedAsset, EX.tiedAsset}


@pytest.mark.parametrize("record", ["completion", "observation"])
@pytest.mark.parametrize(("case", "constraint"), [
    ("plain", SH.DatatypeConstraintComponent),
    ("without offset", SH.PatternConstraintComponent),
    ("different second value", SH.MaxCountConstraintComponent),
])
def test_recorded_refresh_timestamps_require_one_zoned_date_time_when_present(record, case, constraint):
    from rdflib.namespace import XSD

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    shape_ns = Namespace("https://w3id.org/ds-bp/ontology/modules/technical-graph/shapes/")
    fields = {
        "completion": (EX.completedRun, PROV.endedAtTime, shape_ns["BuilderRun-endedAtTime"]),
        "observation": (EX.warningObservation, dsbp.observedAt, shape_ns["CheckObservation-observedAt"]),
    }
    subject, predicate, source_shape = fields[record]
    graph = Graph().parse(HERE / "fixtures/refresh-outcomes.ttl")
    module = PROJECT / "ontology/technical-graph"
    graph.parse(module / "technical-graph.ttl")
    if case == "plain":
        graph.set((subject, predicate, Literal("yesterday")))
    elif case == "without offset":
        graph.set((subject, predicate, Literal("2026-09-17T12:01:00", datatype=XSD.dateTime)))
    else:
        graph.add((subject, predicate, Literal("2026-09-17T12:01:00Z", datatype=XSD.dateTime)))
    shapes = Graph().parse(module / "technical-graph-shapes.ttl")
    conforms, results, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms, report
    assert any(
        (result, SH.focusNode, subject) in results
        and (result, SH.sourceShape, source_shape) in results
        and (result, SH.resultPath, predicate) in results
        and (result, SH.resultSeverity, SH.Violation) in results
        and (result, SH.sourceConstraintComponent, constraint) in results
        for result in results.subjects(RDF.type, SH.ValidationResult)
    ), report


def test_completed_builder_run_requires_end_time():
    graph = Graph().parse(HERE / "fixtures/refresh-outcomes.ttl")
    module = PROJECT / "ontology/technical-graph"
    graph.parse(module / "technical-graph.ttl")
    shapes = Graph().parse(module / "technical-graph-shapes.ttl")
    graph.remove((EX.failedRun, PROV.endedAtTime, None))
    assert validate(graph, shacl_graph=shapes, inference="none")[0]
    graph.remove((EX.completedRun, PROV.endedAtTime, None))
    conforms, results, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms, report
    assert any(
        (result, SH.focusNode, EX.completedRun) in results
        and (result, SH.sourceShape, Namespace("https://w3id.org/ds-bp/ontology/modules/technical-graph/shapes/").BuilderRun) in results
        and (result, SH.resultSeverity, SH.Violation) in results
        and (result, SH.sourceConstraintComponent, SH.NodeConstraintComponent) in results
        for result in results.subjects(RDF.type, SH.ValidationResult)
    ), report


def test_observed_impact_distinguishes_direct_derivation_from_reachability():
    from ds_business_process.validation.dsbp_checks import question_graph

    graph = Graph().parse(HERE / "fixtures/measure-lineage.ttl")
    graph.parse(PROJECT / "ontology/technical-graph/technical-graph.ttl")
    query_path = PROJECT / "regression/queries/q47a-observed-technical-impact.rq"
    query = query_path.read_text(encoding="utf-8")
    with (PROJECT / "regression/answers/q47a-observed-technical-impact.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row.values()) for row in csv.DictReader(stream)}

    def answers():
        return {tuple(map(str, row)) for row in question_graph(graph, query_path).query(query)}

    assert answers() == expected
    graph.add((EX.downstreamAsset, DCTERMS.replaces, EX.otherAsset))
    assert answers() == expected

    derivation = graph.value(EX.publishedOutput, PROV.qualifiedDerivation, any=False)
    graph.set((derivation, PROV.hadActivity, EX.differentRun))
    without_qualified = {row for row in expected if row[1] != str(EX.qualifiedInput)}
    assert answers() == without_qualified
    graph.remove((derivation, PROV.hadActivity, None))
    graph.remove((EX.publishedOutput, PROV.qualifiedDerivation, derivation))
    graph.add((EX.publishedOutput, PROV.qualifiedRevision, derivation))
    graph.set((derivation, RDF.type, PROV.Quotation))
    assert answers() == without_qualified
    graph.set((derivation, RDF.type, PROV.Revision))
    assert answers() == expected
    graph.set((derivation, PROV.hadActivity, EX.differentRun))
    graph.add((EX.publishedOutput, PROV.wasRevisionOf, EX.qualifiedInput))
    assert answers() == without_qualified

    corroborated = BNode()
    graph.add((EX.publishedOutput, PROV.qualifiedRevision, corroborated))
    graph.add((corroborated, PROV.entity, EX.qualifiedInput))
    graph.add((corroborated, RDF.type, PROV.Revision))
    assert answers() == expected
    graph.remove((EX.publishedOutput, PROV.qualifiedRevision, corroborated))
    graph.remove((EX.publishedOutput, PROV.wasRevisionOf, EX.qualifiedInput))

    # A separate valid path still connects the qualified input to the downstream version.
    graph.add((EX.otherOutput, PROV.wasDerivedFrom, EX.qualifiedInput))
    graph.add((EX.downstreamOutput, PROV.wasDerivedFrom, EX.otherOutput))
    assert answers() == without_qualified | {
        (str(EX.sourceAsset), str(EX.qualifiedInput), str(EX.otherAsset), str(EX.otherOutput), "true"),
        (str(EX.sourceAsset), str(EX.qualifiedInput), str(EX.downstreamAsset), str(EX.downstreamOutput), "false"),
        (str(EX.otherAsset), str(EX.otherOutput), str(EX.downstreamAsset), str(EX.downstreamOutput), "true"),
    }



def test_direct_source_system_impact_requires_recorded_version_derivation():
    root = PROJECT / "regression"
    name = "q47b-direct-source-system-impact"
    ex = Namespace("https://example.org/source-system-impact/")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    from ds_business_process.validation.dsbp_checks import answer_rows, read_answer

    graph = Graph().parse(HERE / "fixtures/source-system-impact.ttl")
    for module in ("core", "system", "technical-graph"):
        graph.parse(PROJECT / f"ontology/{module}/{module}.ttl")
    shapes = Graph().parse(PROJECT / "ontology/technical-graph/technical-graph-shapes.ttl")
    shapes.parse(PROJECT / "ontology/system/system-shapes.ttl")
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report
    query = (root / "queries" / f"{name}.rq").read_text(encoding="utf-8")
    columns, expected = read_answer(root / "answers" / f"{name}.csv")

    def answers(sparql=query):
        header, rows = answer_rows(graph, sparql)
        assert header == columns
        return sorted(rows)

    assert len(expected) == 2 and answers() == sorted(expected)
    derivation = graph.value(ex.quantityVersion, PROV.qualifiedDerivation, any=False)
    graph.add((derivation, PROV.hadActivity, ex.unrelatedRun))
    assert len(answers()) == 1
    graph.add((ex.quantityVersion, PROV.wasDerivedFrom, ex.meteringSnapshot))
    assert len(answers()) == 1
    graph.remove((ex.quantityVersion, PROV.wasDerivedFrom, ex.meteringSnapshot))
    graph.set((derivation, PROV.hadActivity, ex.refresh))
    assert answers() == sorted(expected)
    graph.remove((derivation, RDF.type, PROV.Derivation))
    assert len(answers()) == 1
    graph.add((derivation, RDF.type, ex.RecordedRevision))
    graph.add((ex.RecordedRevision, RDFS.subClassOf, PROV.Revision))
    assert answers() == sorted(expected)
    graph.remove((ex.quantityVersion, PROV.qualifiedDerivation, derivation))
    graph.add((ex.quantityVersion, PROV.qualifiedRevision, derivation))
    graph.set((derivation, RDF.type, PROV.Quotation))
    assert len(answers()) == 1
    graph.set((derivation, RDF.type, ex.RecordedRevision))
    assert answers() == sorted(expected)
    graph.add((ex.quantityVersion, PROV.wasDerivedFrom, ex.meteringSnapshot))
    assert answers() == sorted(expected)
    assert len(answers(query.replace("SELECT DISTINCT", "SELECT"))) == 3
    unnamed = BNode()
    graph.add((unnamed, RDF.type, PROV.Entity))
    graph.add((unnamed, dsbp.versionOf, ex.calendarTable))
    graph.add((unnamed, PROV.wasDerivedFrom, ex.meteringSnapshot))
    assert answers() == sorted(expected)
    graph.set((ex.balanceVersion, PROV.wasDerivedFrom, ex.otherSnapshot))
    assert {row.databaseVersion for row in graph.query(query)} == {ex.meteringSnapshot, ex.otherSnapshot}
    graph.remove((ex.meteringDatabase, dsbp.standsFor, ex.meteringSystem))
    assert not answers()
    unnamed_system = BNode()
    graph.add((unnamed_system, RDF.type, dsbp.System))
    graph.add((ex.meteringDatabase, dsbp.standsFor, unnamed_system))
    assert not answers()
