"""Exercise the recovered observation shape against the working market graph."""

import json
from pathlib import Path

import pytest
from pyoxigraph import RdfFormat, Store
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SH, SKOS, XSD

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
               URIRef("https://www.argusmedia.com/-/media/project/argusmedia/mainsite/english/documents-and-files/methodology/argus-us-products.ashx")))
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
        (ISSUANCE, Literal("2026-09-15T16:00:00")),
        (ISSUANCE, Literal("2026-09-15T14:00:00Z")),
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
    graph.set((EX.correction, ISSUANCE, Literal("2026-09-14")))
    graph.set((EX.original, ISSUANCE, Literal("2026-09-15T14:00:00Z")))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "earlier version of the same publisher" in report

    # Missing precision on the middle link cannot hide an impossible order across the chain.
    graph.remove((EX.original, ISSUANCE, None))
    graph.set((EX.correction, ISSUANCE, Literal("2026-09-15T14:00:00Z")))
    ancestor = EX.older
    for predicate in (RDF.type, DS.versionOfAssessment, DCTERMS.publisher, DS.issuedPriceKind, DCTERMS.source):
        graph.add((ancestor, predicate, graph.value(EX.original, predicate)))
    graph.add((EX.original, DS.correctsIssuedVersion, ancestor))
    graph.add((ancestor, ISSUANCE, Literal("2026-09-17")))
    conforms, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert not conforms
    assert "earlier version of the same publisher" in report

    graph.set((ancestor, ISSUANCE, Literal("2026-09-16")))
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


def cutoff_answers(graph, query, turtle=None):
    # Compare the actual query in both engines, including the stored lexical form.
    rdf_rows = {
        (str(row.cutoff)[:19], str(row.result), row.version, row.priceRecord)
        for row in graph.query(query)
    }
    store = Store()
    store.load(turtle if turtle is not None else graph.serialize(format="turtle"), RdfFormat.TURTLE)
    ox_rows = {
        (row["cutoff"].value[:19], row["result"].value,
         URIRef(row["version"].value) if row["version"] else None,
         URIRef(row["priceRecord"].value) if row["priceRecord"] else None)
        for row in store.query(query)
    }
    assert rdf_rows == ox_rows
    rows = [(cutoff, result, version, record) for cutoff, result, version, record in rdf_rows
            if cutoff[:10] == "2026-09-15" and cutoff[11:13] < "17"]
    keyed = {cutoff[11:16]: (result, version, record) for cutoff, result, version, record in rows}
    assert len(keyed) == len(rows) == 4
    return keyed


def test_at_cutoff_orders_issued_versions_and_retains_uncertainty():
    from ds_business_process.validation.dsbp_checks import competency_questions

    regression = PROJECT / "regression"
    data = Graph().parse(FIXTURE)
    assert competency_questions(data, regression / "queries", regression / "answers", [QUESTION]) == []
    query = (regression / "queries" / f"{QUESTION}.rq").read_text()

    def answers(graph):
        return cutoff_answers(graph, query)

    original = ("issued", EX.original, EX.originalPriceRecord)
    uncertain = ("indeterminate", None, None)
    missing = ("no-known-issue", None, None)
    date_only = data + Graph()
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-15")))
    assert set(answers(date_only).values()) == {uncertain}
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-17")))
    assert answers(date_only)["16:30"] == original
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-16")))
    # September 16 in UTC+14 can already have started by the UTC afternoon of September 15.
    assert answers(date_only)["14:00"] == uncertain
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-14")))
    assert answers(date_only)["15:00"] == original
    assert answers(date_only)["14:00"] == ("issued", EX.correction, EX.correctedPriceRecord)

    date_only.set((EX.original, ISSUANCE, Literal("2026-09-11")))
    date_only.set((EX.correction, ISSUANCE, Literal("2026-09-13")))
    assert set(answers(date_only).values()) == {uncertain}
    date_only.set((EX.original, ISSUANCE, Literal("2026-09-10")))
    assert set(answers(date_only).values()) == {("issued", EX.correction, EX.correctedPriceRecord)}

    for invalid in (
        Literal("2026-09-15T16:00:00"),
        Literal("2026-09-15Z"),
        Literal("2026-09-15T16:00:00+15:00"),
        Literal("2026-09-31"),
    ):
        malformed = data + Graph()
        malformed.set((EX.correction, ISSUANCE, invalid))
        assert set(answers(malformed).values()) == {uncertain}, invalid

    duplicate = data + Graph()
    duplicate.add((EX.correction, ISSUANCE, Literal("2026-09-17T16:00:00Z")))
    assert set(answers(duplicate).values()) == {uncertain}

    unknown = data + Graph()
    unknown.remove((EX.correction, ISSUANCE, None))
    assert set(answers(unknown).values()) == {uncertain}
    tied = data + Graph()
    tied.set((EX.correction, ISSUANCE, Literal("2026-09-15T14:10:00Z")))
    assert answers(tied) == {"14:00": missing, "15:00": uncertain, "16:00": uncertain, "16:30": uncertain}

    only_identity = data + Graph()
    only_identity.remove((EX.correction, DS.externalPriceRecord, None))
    assert answers(only_identity)["16:30"] == ("issued", EX.correction, None)


@pytest.mark.parametrize(("text", "expected"), [
    ('"2026-09-17Z"', "indeterminate"),
    (r'"2026-09-15T16:00:00Z\n"', "indeterminate"),
    (r'"2026-09-15\n"', "indeterminate"),
    ('"0001-01-01"', "indeterminate"),
    ('"0001-01-01T00:00:00+14:00"', "indeterminate"),
    ('"9999-12-31T23:59:59-14:00"', "indeterminate"),
    ('"2026-09-17Z"^^xsd:date', "indeterminate"),
    ('"2026-09-15T16:00:00.0000001Z"', "indeterminate"),
    ('"2026-09-15T24:00:00Z"', "indeterminate"),
    ('"2026-09-15T16:00:00-15:00"', "indeterminate"),
    ('"2026-09-15T16:00:00+14:01"', "indeterminate"),
    ('"2026-09-15 16:00:00Z"', "indeterminate"),
    ('"2026-09-15T16:00Z"', "indeterminate"),
    ('"2026-09-31"', "indeterminate"),
    ('"2026-09-31T16:00:00Z"', "indeterminate"),
    ('"0000-09-15"', "indeterminate"),
    ('"2026-09-15T16:00:00Z"^^xsd:dateTime', "indeterminate"),
    ('"2026-09-15"@en', "indeterminate"),
    ("ex:correctedPublication", "indeterminate"),
    ('"2026-09-15T16:00:00.000001Z"', "issued"),
])
def test_cutoff_checks_source_text_before_a_date_cast(text, expected):
    query = (PROJECT / "regression/queries" / f"{QUESTION}.rq").read_text()
    original = 'dcterms:issued "2026-09-15T16:00:00Z"'
    fixture = FIXTURE.read_text()
    assert fixture.count(original) == 1
    turtle = fixture.replace(original, f"dcterms:issued {text}")
    data = Graph().parse(data=turtle, format="turtle")
    answers = cutoff_answers(data, query, turtle)
    market = PROJECT / "ontology/market-data"
    data.parse(market / "market-data.ttl")
    shapes = Graph().parse(market / "market-data-shapes.ttl")
    conforms, report, report_text = validate(data, shacl_graph=shapes, inference="none")
    if expected == "issued":
        assert answers["16:00"] == ("issued", EX.original, EX.originalPriceRecord)
        assert answers["16:30"] == ("issued", EX.correction, EX.correctedPriceRecord)
        assert conforms, report_text
    else:
        assert set(answers.values()) == {("indeterminate", None, None)}
        assert not conforms
        value = data.value(EX.correction, ISSUANCE)
        expected_component = (SH.SPARQLConstraintComponent if isinstance(value, Literal)
                              and value.datatype in (None, XSD.string) and not value.language else
                              SH.DatatypeConstraintComponent)
        results = set(report.subjects(RDF.type, SH.ValidationResult))
        assert len(results) == 1, report_text
        result = results.pop()
        assert report.value(result, SH.focusNode) == EX.correction
        assert report.value(result, SH.resultPath) == ISSUANCE
        assert report.value(result, SH.value) == value
        assert report.value(result, SH.sourceConstraintComponent) == expected_component


def test_correction_comparison_in_both_sparql_engines():
    market = PROJECT / "ontology/market-data"
    shapes = Graph().parse(market / "market-data-shapes.ttl")
    shape = URIRef(f"{DS}modules/market-data/shapes/IssuedAssessmentVersion")
    constraint, = shapes.objects(shape, SH.sparql)
    # Supply the focus node that SHACL prebinds when invoking its SPARQL constraint.
    sparql = str(shapes.value(constraint, SH.select)).replace(
        "WHERE {", f"WHERE {{ VALUES $this {{ <{EX.correction}> }}", 1
    )
    fixture = FIXTURE.read_text()
    original_text = '"2026-09-15T10:10:00-04:00"'
    correction_text = '"2026-09-15T16:00:00Z"'
    assert fixture.count(original_text) == fixture.count(correction_text) == 1
    for original, correction, is_reversed in (
        ('"2026-09-16T00:00:00Z"', '"2026-09-15T16:00:00Z"', True),
        (r'"2026-09-16T00:00:00Z\n"', '"2026-09-15T16:00:00Z"', False),
        ('"2026-09-16T00:00:00.0000001Z"', '"2026-09-15T16:00:00Z"', False),
        ('"2026-09-16T00:00:00Z"^^xsd:dateTime', '"2026-09-15T16:00:00Z"', False),
        ('"2026-09-16T00:00:00Z"', r'"2026-09-15T16:00:00Z\n"', False),
        ('"0001-01-01T00:00:00+14:00"', '"0001-01-01"', False),
        ('"0002-01-01T00:00:00+14:00"', '"0002-01-01"', False),
        ('"0002-01-04T00:00:00+14:00"', '"0002-01-01"', True),
        ('"9998-12-31T23:59:59-14:00"', '"9998-12-29"', True),
    ):
        turtle = fixture.replace(original_text, original).replace(correction_text, correction)
        data = Graph().parse(data=turtle, format="turtle")
        store = Store()
        store.load(turtle, RdfFormat.TURTLE)
        expected = {str(EX.correction)} if is_reversed else set()
        assert {str(row.this) for row in data.query(sparql)} == expected, (original, correction)
        assert {row["this"].value for row in store.query(sparql)} == expected, (original, correction)


@pytest.mark.parametrize("predicate", [DS.priceOf, DS.seriesOf])
def test_market_measure_ranges_match_the_declared_targets(predicate):
    modules = PROJECT / "ontology"
    market = Graph().parse(modules / "market-data/market-data.ttl")
    kpi = Graph().parse(modules / "kpi/kpi.ttl")
    assert set(market.objects(predicate, RDFS.range)) == {DS.MeasureDefinition}
    targets = set(market.objects(None, predicate))
    assert targets
    assert all((target, RDF.type, DS.MeasureDefinition) in kpi for target in targets)


def test_pricing_regions_use_the_existing_scheme():
    market = Graph().parse(PROJECT / "ontology/market-data/market-data.ttl")
    assert set(market.objects(DS.region, RDFS.range)) == {SKOS.Concept}
    values = set(market.objects(None, DS.region))
    assert values
    assert all((value, RDF.type, SKOS.Concept) in market
               and (value, SKOS.inScheme, DS.MarketRegions) in market for value in values)


def test_market_projection_ranges_preserve_the_existing_observation_and_issued_records(monkeypatch):
    from owlrl import DeductiveClosure, RDFS_Semantics
    from rdflib.namespace import OWL

    repository = PROJECT.parent
    monkeypatch.syspath_prepend(str(repository / "skills/ontology-to-lpg/scripts"))
    monkeypatch.syspath_prepend(str(PROJECT / "validation"))
    import check_projection_rules as rules
    import dsbp_checks as checks

    ontology = PROJECT / "ontology"
    market = Graph().parse(ontology / "market-data/market-data.ttl")
    legacy = Graph().parse(FIXTURE)
    shapes = Graph().parse(ontology / "market-data/market-data-shapes.ttl")
    expected = {
        DS.observationOf: DS.MarketPriceDefinition,
        DS.issuedPriceKind: DS.IssuedPriceKind,
        DS.externalPriceRecord: DS.ExternalPriceRecord,
    }
    config = rules.Config(json.loads((PROJECT / "projection/reference-profile.json").read_bytes()))
    schema = Graph()
    definitions = Graph()
    for predicate, target in expected.items():
        assert set(market.objects(predicate, RDFS.range)) == {target}
        assert (target, RDF.type, OWL.Class) in market
        schema.add((predicate, RDFS.range, target))
        for triple in market.triples((target, None, None)):
            definitions.add(triple)
    assert not rules.check_rule_1(market, config, sorted(expected))
    records = market + Graph().parse(ontology / "core/core.ttl").parse(ontology / "party/party.ttl")
    assert not checks.evidence(Graph(), definitions, [], records=records)

    modeled = market + legacy
    conforms, _, report = validate(modeled, shacl_graph=shapes, inference="none")
    assert conforms, report
    for predicate, instance, old_class in (
        (DS.observationOf, EX.spread, DS.PriceSpread),
        (DS.issuedPriceKind, EX.close, None),
        (DS.externalPriceRecord, EX.originalPriceRecord, None),
    ):
        if old_class:
            assert (old_class, RDFS.subClassOf, DS.MarketPriceDefinition) in market
            schema.add((old_class, RDFS.subClassOf, DS.MarketPriceDefinition))
            schema.add((instance, RDF.type, old_class))
        else:
            assert not set(legacy.objects(instance, RDF.type))
            issue = EX.original
            assert (issue, predicate, instance) in legacy
            schema.add((issue, predicate, instance))
    assert (DS.MarketPrice, RDFS.subClassOf, DS.MarketPriceDefinition) in market
    DeductiveClosure(RDFS_Semantics).expand(schema)
    assert (EX.spread, RDF.type, DS.MarketPriceDefinition) in schema
    assert (EX.close, RDF.type, DS.IssuedPriceKind) in schema
    assert (EX.originalPriceRecord, RDF.type, DS.ExternalPriceRecord) in schema

    modeled.add((EX.spread, RDF.type, DS.PriceSpread))
    modeled.add((EX.spread, SKOS.prefLabel, Literal("Synthetic price spread", lang="en")))
    modeled.add((EX.spread, SKOS.definition, Literal("A spread used to check observation references.", lang="en")))
    modeled.add((EX.spread, SKOS.notation, Literal("synthetic-observation-spread")))
    modeled.add((EX.spread, DCTERMS.source, legacy.value(EX.assessment, DCTERMS.source, any=False)))
    modeled.set((EX.assessment, DS.observationOf, EX.spread))
    assert validate(modeled, shacl_graph=shapes, inference="none")[0]
    modeled.set((EX.spread, RDF.type, DS.MarketPriceDefinition))
    assert not validate(modeled, shacl_graph=shapes, inference="none")[0]

TERMS_FIXTURE = Path(__file__).with_name("fixtures") / "market-observation-terms.ttl"
TERMS = Namespace("https://example.org/dsbp/market-observation/")
MARKET = PROJECT / "ontology/market-data"


@pytest.fixture(scope="module")
def quotation_graphs():
    data = Graph().parse(MARKET / "market-data.ttl").parse(TERMS_FIXTURE)
    return data, Graph().parse(MARKET / "market-data-shapes.ttl")


def test_complete_observation_terms_replay(quotation_graphs):
    from ds_business_process.validation.dsbp_checks import competency_questions

    data, shapes = quotation_graphs
    conforms, _, report = validate(data, shacl_graph=shapes, inference="none")
    assert conforms, report
    regression = PROJECT / "regression"
    question = "q67-market-observation-terms"
    assert competency_questions(data, regression / "queries", regression / "answers", [question]) == []
    query = (regression / "queries" / (question + ".rq")).read_text(encoding="utf-8")
    rows = {row.observation: row for row in data.query(query)}
    assert rows[TERMS.midlandDifferential].marker == TERMS.argusWtiFormulaBasis
    assert rows[TERMS.iceFuture].marketLocation is None
    assert "option to cash settle" in str(rows[TERMS.iceFuture].deliveryTerms)
    assert rows[TERMS.iceFuture].unit == Literal("US Dollars and cents per barrel")
    assert rows[TERMS.eiaSpot].unit == Literal("Dollars per Barrel")
    assert rows[TERMS.eiaSpot].marketLocation == DS["region/cushing"]
    assert rows[TERMS.eiaSpot].deliveryPeriod is None
    assert rows[TERMS.sparse].profile is None and rows[TERMS.sparse].currency is None

    altered = data + Graph()
    altered.set((TERMS.eiaSpot, DS.methodologyVersion, Literal("Unrelated edition")))
    result = {row.observation: row for row in altered.query(query)}
    assert result[TERMS.eiaSpot].profile is None
    assert result[TERMS.eiaSpot].commodity is None
    assert result[TERMS.eiaSpot].currency is None


def test_quotation_profile_subclass_and_named_differential_evidence(quotation_graphs):
    graph, shapes = quotation_graphs
    data = graph + Graph()
    data.add((TERMS.PublishedProfile, RDFS.subClassOf, DS.MarketQuotationProfile))
    data.set((TERMS.argusTerms, RDF.type, TERMS.PublishedProfile))
    query = (PROJECT / "regression/queries/q67-market-observation-terms.rq").read_text()
    assert validate(data, shacl_graph=shapes, inference="none")[0]
    result = {row.observation: row for row in data.query(query)}
    assert result[TERMS.midlandDifferential].marker == TERMS.argusWtiFormulaBasis
    data.add((TERMS.cmeFuture, RDF.type, DS.MarketObservation))
    data.add((TERMS.argusTerms, RDF.type, DS.MarketQuotationProfile))
    data.add((TERMS.argusMidland, RDF.type, DS.SimplePriceDifferential))
    assert validate(data, shacl_graph=shapes, inference="none")[0]
    assert len(list(data.query(query))) == 5

    data.set((TERMS.argusTerms, DS.differentialMarker, DS["benchmark/wti"]))
    result = {row.observation: row for row in data.query(query)}
    assert result[TERMS.midlandDifferential].profile == TERMS.argusTerms
    assert result[TERMS.midlandDifferential].marker is None
    assert not validate(data, shacl_graph=shapes, inference="none")[0]


@pytest.mark.parametrize(("price", "profile", "observation"), [
    (TERMS.argusMidland, TERMS.argusTerms, TERMS.midlandDifferential),
    (DS["benchmark/wti"], TERMS.eiaTerms, TERMS.eiaSpot),
])
def test_quotation_evidence_requires_matching_price_source(quotation_graphs, price, profile, observation):
    graph, shapes = quotation_graphs
    data = graph + Graph()
    query = (PROJECT / "regression/queries/q67-market-observation-terms.rq").read_text()
    assert any(row.observation == observation and row.profile == profile for row in data.query(query))
    data.set((price, DCTERMS.source, URIRef("https://example.org/another-methodology")))
    row = next(row for row in data.query(query) if row.observation == observation)
    assert row.profile is None and row.marker is None
    conforms, report, _ = validate(data, shacl_graph=shapes)
    assert not conforms
    assert any(
        (result, SH.resultSeverity, SH.Violation) in report
        and (result, SH.resultMessage,
             Literal("A quotation profile and its price definition must cite the same methodology source.")) in report
        for result in report.subjects(SH.focusNode, profile)
    )


def test_cutoff_uses_valid_issued_version_subclasses():
    from ds_business_process.validation.dsbp_checks import competency_questions

    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    data = Graph().parse(MARKET / "market-data.ttl").parse(FIXTURE)
    data.add((EX.PublisherVersion, RDFS.subClassOf, DS.IssuedAssessmentVersion))
    data.set((EX.correction, RDF.type, EX.PublisherVersion))
    assert validate(data, shacl_graph=shapes, inference="none")[0]
    regression = PROJECT / "regression"
    assert competency_questions(data, regression / "queries", regression / "answers", [QUESTION]) == []


@pytest.mark.parametrize(("subject", "path", "replacement", "constraint"), [
    (TERMS.cmeFuture, DS.quotationProfile, None, SH.MinCountConstraintComponent),
    (TERMS.cmeFuture, DS.deliveryPeriod, None, SH.MinCountConstraintComponent),
    (TERMS.eiaSpot, DS.methodologyVersion, Literal("Another edition"), SH.SPARQLConstraintComponent),
    (TERMS.argusTerms, DCTERMS.source, URIRef("https://example.org/different-source"), SH.SPARQLConstraintComponent),
    (TERMS.iceTerms, DS.profilePriceDefinition, DS["benchmark/nymex-wti"], SH.SPARQLConstraintComponent),
    (TERMS.eiaTerms, DS.quotedCommodity, None, SH.MinCountConstraintComponent),
    (TERMS.eiaTerms, DS.quotedSpecification, Literal("  "), SH.PatternConstraintComponent),
    (TERMS.iceTerms, DS.quotationDeliveryTerms, None, SH.OrConstraintComponent),
    (TERMS.cmeTerms, DS.quotationCurrency, None, SH.XoneConstraintComponent),
    (TERMS.cmeTerms, DS.quotationCurrency, Literal("usd"), SH.PatternConstraintComponent),
    (TERMS.cmeTerms, DS.currencyNotApplicable, Literal(True), SH.XoneConstraintComponent),
    (TERMS.argusTerms, DS.differentialMarker, None, SH.SPARQLConstraintComponent),
    (TERMS.argusTerms, DS.differentialMarker, TERMS.argusMidland, SH.SPARQLConstraintComponent),
    (TERMS.eiaTerms, DS.differentialMarker, TERMS.argusWtiFormulaBasis, SH.SPARQLConstraintComponent),
    (TERMS.eiaSpot, DS.priceUnit, Literal(" "), SH.PatternConstraintComponent),
    (TERMS.eiaSpot, DS.deliveryPeriod, Literal("\t"), SH.PatternConstraintComponent),
    (TERMS.sparse, DS.methodologyVersion, Literal(" "), SH.PatternConstraintComponent),
    (TERMS.argusWtiFormulaBasis, DS.priceValue, Literal("1.23", datatype=XSD.decimal), SH.ClosedConstraintComponent),
    (TERMS.eiaSpot, DS.priceValue, Literal("1.23", datatype=XSD.decimal), SH.ClosedConstraintComponent),
])
def test_complete_market_observation_rejects_unsupported_terms(quotation_graphs, subject, path, replacement, constraint):
    graph, shapes = quotation_graphs
    data = graph + Graph()
    data.remove((subject, path, None))
    if replacement is not None:
        data.add((subject, path, replacement))
    conforms, result, _ = validate(data, shacl_graph=shapes, inference="none")
    assert not conforms
    assert list(result.subjects(SH.sourceConstraintComponent, constraint))


def test_nonmonetary_quotation_records_that_currency_does_not_apply(quotation_graphs):
    graph, shapes = quotation_graphs
    data = graph + Graph()
    data.remove((TERMS.argusTerms, DS.quotationCurrency, None))
    data.set((TERMS.midlandDifferential, DS.priceUnit, Literal("Synthetic percentage differential")))
    data.add((TERMS.argusTerms, DS.currencyNotApplicable, Literal(True)))
    conforms, _, report = validate(data, shacl_graph=shapes, inference="none")
    assert conforms, report
