"""Exercise the recovered observation shape against the working market graph."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, XSD

PROJECT = Path(__file__).resolve().parents[2]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
OBSERVATION = URIRef("https://example.org/market-data-fixture/observation")


def test_market_observation_requires_assessment_time_and_methodology_version():
    ontology = PROJECT / "ontology"
    graph = Graph()
    for module in ("core", "kpi", "market-data"):
        graph.parse(ontology / module / f"{module}.ttl")
    shapes = Graph().parse(ontology / "market-data/market-data-shapes.ttl")
    graph.add((OBSERVATION, RDF.type, DS.MarketObservation))
    graph.add((OBSERVATION, DS.observationOf, DS["price/nyh-ulsd"]))
    graph.add((OBSERVATION, DS.assessedFor, Literal("2026-09-15T15:00:00-04:00", datatype=XSD.dateTime)))
    graph.add((OBSERVATION, DS.priceUnit, Literal("US dollars per gallon")))
    graph.add((OBSERVATION, DCTERMS.source,
               URIRef("https://www.argusmedia.com/-/media/Files/methodology/argus-us-products.ashx")))
    graph.add((OBSERVATION, DS.methodologyVersion, Literal("October 2025")))
    assert validate(graph, shacl_graph=shapes, inference="none")[0]

    for field in (DS.assessedFor, DS.methodologyVersion):
        missing = graph + Graph()
        missing.remove((OBSERVATION, field, None))
        assert not validate(missing, shacl_graph=shapes, inference="none")[0]
    graph.add((OBSERVATION, DS.priceValue, Literal("1.23", datatype=XSD.decimal)))
    assert not validate(graph, shacl_graph=shapes, inference="none")[0]


FIXTURE = Path(__file__).with_name("fixtures") / "issued-assessment-versions.ttl"
EX = Namespace("https://example.org/market-version-fixture/")
ISSUANCE = DCTERMS.issued
QUESTION = "q74-issued-assessment-at-cutoff"


def test_issued_versions_use_their_own_shape_and_evidence():
    ontology = PROJECT / "ontology/market-data"
    shapes = Graph().parse(ontology / "market-data-shapes.ttl")
    data = Graph().parse(ontology / "market-data.ttl").parse(FIXTURE)
    conforms, _, report = validate(data, shacl_graph=shapes, inference="none")
    assert conforms, report

    for predicate, value in (
        (ISSUANCE, Literal("2026-09-15T16:00:00", datatype=XSD.dateTime)),
        (ISSUANCE, Literal("2026-09-15T14:00:00Z", datatype=XSD.dateTime)),
        (DS.versionOfAssessment, EX.anotherAssessment),
        (DS.issuedPriceKind, EX.highKind),
        (DCTERMS.publisher, EX.anotherPublisher),
        (DS.correctsIssuedVersion, EX.correction),
        (DS.priceValue, Literal("1.23", datatype=XSD.decimal)),
    ):
        altered = data + Graph()
        altered.set((EX.correction, predicate, value))
        assert not validate(altered, shacl_graph=shapes, inference="none")[0], predicate

    untyped = data + Graph()
    untyped.remove((EX.correction, RDF.type, DS.IssuedAssessmentVersion))
    assert not validate(untyped, shacl_graph=shapes, inference="none")[0]

    data.remove((EX.correction, DCTERMS.source, None))
    assert not validate(data, shacl_graph=shapes, inference="none")[0]
    data.add((EX.correction, DCTERMS.source, EX.correctedPublication))
    data.remove((EX.correction, ISSUANCE, None))
    data.remove((EX.correction, DS.externalPriceRecord, None))
    assert validate(data, shacl_graph=shapes, inference="none")[0]



def test_correction_chain_rejects_provably_backwards_issuance():
    ontology = PROJECT / "ontology/market-data"
    shapes = Graph().parse(ontology / "market-data-shapes.ttl")
    graph = Graph().parse(ontology / "market-data.ttl").parse(FIXTURE)
    graph.set((EX.correction, ISSUANCE, Literal("2026-09-14", datatype=XSD.date)))
    graph.set((EX.original, ISSUANCE, Literal("2026-09-15T14:00:00Z", datatype=XSD.dateTime)))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "earlier version of the same publisher" in report

    # Missing precision on the middle link cannot hide an impossible order across the chain.
    graph.remove((EX.original, ISSUANCE, None))
    graph.set((EX.correction, ISSUANCE, Literal("2026-09-15T14:00:00Z", datatype=XSD.dateTime)))
    ancestor = EX.older
    for predicate in (RDF.type, DS.versionOfAssessment, DCTERMS.publisher, DS.issuedPriceKind, DCTERMS.source):
        graph.add((ancestor, predicate, graph.value(EX.original, predicate)))
    graph.add((EX.original, DS.correctsIssuedVersion, ancestor))
    graph.add((ancestor, ISSUANCE, Literal("2026-09-17", datatype=XSD.date)))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "earlier version of the same publisher" in report

    graph.set((ancestor, ISSUANCE, Literal("2026-09-16", datatype=XSD.date)))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert conforms, report


def test_issued_version_fixtures_supply_core_citation_metadata():
    data = Graph().parse(FIXTURE)
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    cited_source = f"{DS}modules/core/shapes/CitedSource"
    options = dict(shacl_graph=shapes, use_shapes=[cited_source], inference="none")
    conforms, _, report = validate(data, **options)
    assert conforms, report

    data.remove((EX.correctedPublication, DCTERMS.title, None))
    conforms, _, report = validate(data, **options)
    assert not conforms
    assert str(EX.correctedPublication) in report or "correctedPublication" in report


def test_at_cutoff_orders_issued_versions_and_retains_uncertainty():
    from ds_business_process.validation.dsbp_checks import competency_questions

    regression = PROJECT / "regression"
    data = Graph().parse(FIXTURE)
    assert competency_questions(data, regression / "queries", regression / "answers", [QUESTION]) == []
    query = (regression / "queries" / f"{QUESTION}.rq").read_text()

    def answers(graph):
        # Mutate only the timed series. The saved answers also cover the separate date-only series.
        rows = [row for row in graph.query(query)
                if row.cutoff.toPython().day == 15 and row.cutoff.toPython().hour < 17]
        keyed = {row.cutoff.toPython().strftime("%H:%M"): (str(row.result), row.version, row.priceRecord)
                 for row in rows}
        assert len(keyed) == len(rows) == 4
        return keyed

    original = ("issued", EX.original, EX.originalPriceRecord)
    uncertain = ("indeterminate", None, None)
    missing = ("no-known-issue", None, None)
    date_only = data + Graph()
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-15", datatype=XSD.date)))
    assert set(answers(date_only).values()) == {uncertain}
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-17", datatype=XSD.date)))
    assert answers(date_only)["16:30"] == original
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-16", datatype=XSD.date)))
    # September 16 in UTC+14 can already have started by the UTC afternoon of September 15.
    assert answers(date_only)["14:00"] == uncertain
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-14", datatype=XSD.date)))
    assert answers(date_only)["15:00"] == original
    assert answers(date_only)["14:00"] == ("issued", EX.correction, EX.correctedPriceRecord)

    date_only.set((EX.original, ISSUANCE, Literal("2026-09-11", datatype=XSD.date)))
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-13", datatype=XSD.date)))
    assert set(answers(date_only).values()) == {uncertain}
    date_only.set((EX.original, ISSUANCE, Literal("2026-09-10", datatype=XSD.date)))
    assert set(answers(date_only).values()) == {("issued", EX.correction, EX.correctedPriceRecord)}

    for invalid in (
        Literal("2026-09-15T16:00:00", datatype=XSD.dateTime, normalize=False),
        Literal("2026-09-15Z", datatype=XSD.date, normalize=False),
        Literal("2026-09-15T16:00:00+15:00", datatype=XSD.dateTime, normalize=False),
        Literal("2026-09-31", datatype=XSD.date, normalize=False),
    ):
        malformed = data + Graph()
        malformed.set((EX.correction, ISSUANCE, invalid))
        assert set(answers(malformed).values()) == {uncertain}, invalid

    duplicate = data + Graph()
    duplicate.add((EX.correction, ISSUANCE, Literal("2026-09-17T16:00:00Z", datatype=XSD.dateTime)))
    assert set(answers(duplicate).values()) == {uncertain}

    unknown = data + Graph()
    unknown.remove((EX.correction, ISSUANCE, None))
    assert set(answers(unknown).values()) == {uncertain}
    tied = data + Graph()
    tied.set((EX.correction, ISSUANCE, Literal("2026-09-15T14:10:00Z", datatype=XSD.dateTime)))
    assert answers(tied) == {"14:00": missing, "15:00": uncertain, "16:00": uncertain, "16:30": uncertain}

    only_identity = data + Graph()
    only_identity.remove((EX.correction, DS.externalPriceRecord, None))
    assert answers(only_identity)["16:30"] == ("issued", EX.correction, None)
