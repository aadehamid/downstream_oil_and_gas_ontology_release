"""Check that every query and expected answer are represented in the release replay."""

from collections import Counter
import json

import pytest
from rdflib import BNode, Dataset, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, SKOS, SH, XSD

import replay_questions as replay


def test_registry_covers_every_current_query_exactly_once():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    replay.validate_query_coverage(cases, replay.REGRESSION)


def test_measure_grain_reports_missing_grain_and_preserves_published_text():
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    local = Namespace("https://example.org/dsbp/grain-control/")
    graph = Graph()
    for subject in (local.defined, local.missing, local.whitespace, local.retired,
                    local.translated, local.numeric):
        graph.add((subject, RDF.type, dsbp.MeasureDefinition))
    graph.add((local.defined, dsbp.grain, Literal("Monthly by refinery")))
    graph.add((local.whitespace, dsbp.grain, Literal(" \t\n")))
    graph.add((local.retired, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)))
    graph.add((local.translated, dsbp.grain, Literal("Daily", lang="en")))
    graph.add((local.numeric, dsbp.grain, Literal(7)))
    graph.add((local.retired, dsbp.grain, Literal("Daily")))
    graph.add((local.report, dsbp.grain, Literal("Weekly")))

    query = (replay.REGRESSION / "queries/q29-grain.rq").read_text()
    assert set(graph.query(query)) == {
        (local.defined, Literal("Monthly by refinery")),
        (local.missing, None),
        (local.whitespace, None),
        (local.translated, None),
        (local.numeric, None),
    }


def test_downstream_dependencies_exercise_every_canonical_core_predicate():
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    process = Namespace("https://w3id.org/ds-bp/ontology/process/")
    core = replay.PROJECT / "ontology/core"
    shapes = Graph().parse(core / "core-shapes.ttl")
    canonical_shape = URIRef("https://w3id.org/ds-bp/ontology/modules/core/shapes/CanonicalTriple")
    canonical = set(shapes.objects(canonical_shape, SH.targetSubjectsOf))
    graph = Graph().parse(replay.REGRESSION / "fixtures/core-process-dependencies.ttl")
    dependent = process["DSBP-P-000217"]
    changed = process["DSBP-P-000404"]
    assert canonical and canonical <= set(graph.predicates(dependent, changed))
    scheme = URIRef(replay.build_index.MODULE_NAMESPACE + "core")
    for endpoint in (dependent, changed):
        graph.add((endpoint, RDF.type, SKOS.Concept))
        graph.add((endpoint, SKOS.inScheme, scheme))

    query = (replay.REGRESSION / "queries/q39-downstream.rq").read_text()
    matching = {(parent, relation, child) for parent, relation, child in graph.query(query)
                if (parent, child) == (changed, dependent)}
    assert matching == {(changed, relation, dependent)
                        for relation in (dsbp.dependsOnOutputOf, dsbp.triggeredBy, dsbp.informedBy)}

    retired = Literal("1", datatype=XSD.boolean, normalize=False)
    for endpoint in (dependent, changed):
        graph.add((endpoint, OWL.deprecated, retired))
        assert not any(endpoint in (parent, child) for parent, _, child in graph.query(query))
        graph.remove((endpoint, OWL.deprecated, retired))


def test_process_flow_questions_distinguish_named_products_and_flow_text():
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    process = Namespace("https://w3id.org/ds-bp/ontology/process/")
    active, capability, spoof, retired = (process[f"DSBP-P-{n:06d}"] for n in range(1, 5))
    core_iri = dsbp["modules/core"]
    data = Dataset()
    core = data.graph(core_iri)
    core.parse(data="""
        @prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
        @prefix kind: <https://w3id.org/ds-bp/ontology/concept-kind/> .
        @prefix p: <https://w3id.org/ds-bp/ontology/process/> .
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix ex: <https://example.org/flow/> .
        p:DSBP-P-000001 a skos:Concept ; dsbp:conceptKind kind:process ; dsbp:taxonomyLevel 2 ;
            skos:inScheme <https://w3id.org/ds-bp/ontology/modules/core> ;
            dsbp:keyInputFlow "Approved plan"@en ; dsbp:primaryOutputFlow "Schedule"@en ;
            dsbp:plannedInput "Planned input"@en ; dsbp:plannedOutput 2 .
        p:DSBP-P-000002 a skos:Concept ; dsbp:conceptKind kind:capability ; dsbp:taxonomyLevel 2 ;
            skos:inScheme <https://w3id.org/ds-bp/ontology/modules/core> ;
            dsbp:keyInputFlow "Input"@en ; dsbp:primaryOutputFlow "Output"@en .
        p:DSBP-P-000004 a skos:Concept ; dsbp:taxonomyLevel 2 ;
            skos:inScheme <https://w3id.org/ds-bp/ontology/modules/core> .
        ex:external a skos:Concept ; dsbp:taxonomyLevel 2 ;
            skos:inScheme <https://w3id.org/ds-bp/ontology/modules/core> .
        """, format="turtle")
    core.add((retired, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)))
    default = data.default_graph
    default += core
    default.add((spoof, RDF.type, SKOS.Concept))
    default.add((spoof, SKOS.inScheme, core_iri))
    default.add((spoof, dsbp.taxonomyLevel, Literal(2)))
    default.parse(data="""
        @prefix dprod: <https://www.omg.org/spec/DPROD/> .
        @prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
        @prefix p: <https://w3id.org/ds-bp/ontology/process/> .
        @prefix ex: <https://example.org/flow/> .
        p:DSBP-P-000001 dsbp:produces [ a dprod:DataProduct ] ; dsbp:consumes ex:other .
        p:DSBP-P-000002 dsbp:produces ex:plan .
        p:DSBP-P-000003 a dsbp:ValueStreamProcess ;
            dsbp:produces ex:plan ; dsbp:realizes p:DSBP-P-000001 .
        ex:other a dsbp:Benchmark .
        ex:plan a dprod:DataProduct .
        ex:stream a dsbp:ValueStream ; dsbp:hasStage ex:stage .
        ex:stage a dsbp:Stage ; dsbp:hasProcess ex:step, p:DSBP-P-000003 .
        ex:step a dsbp:ValueStreamProcess ; dsbp:realizes p:DSBP-P-000001 ; dsbp:consumes ex:plan .
        ex:unplaced a dsbp:ValueStreamProcess ; dsbp:realizes p:DSBP-P-000002 ; dsbp:consumes ex:plan .
        """, format="turtle")
    queries = replay.REGRESSION / "queries"
    planned_gaps = (queries / "q08a-no-planned-flows.rq").read_text()
    complete = (queries / "q08b-planned-flows.rq").read_text()
    product_gaps = (queries / "q08c-no-data-product.rq").read_text()

    assert set(core.query(planned_gaps)) == {(active, dsbp.plannedOutput)}
    assert set(core.query(complete)) == {
        (active, Literal("governed flow")), (capability, Literal("governed flow"))
    }
    assert set(data.query(product_gaps)) == {(active, dsbp.produces), (capability, dsbp.consumes)}
    default.add((URIRef("https://example.org/flow/plan"), OWL.deprecated,
                 Literal("1", datatype=XSD.boolean, normalize=False)))
    assert set(data.query(product_gaps)) == {
        (active, dsbp.produces), (active, dsbp.consumes),
        (capability, dsbp.produces), (capability, dsbp.consumes),
    }


def test_shared_names_keep_lexical_matches_separate_from_asserted_links():
    graph = Graph().parse(data="""
        @prefix dcterms: <http://purl.org/dc/terms/> .
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
        @prefix ex: <https://example.org/shared-name/> .
        ex:one skos:prefLabel "DEPOT"@en, "Depot"@en-US ;
            skos:relatedMatch ex:two ; skos:related ex:unlinked ; skos:exactMatch ex:translation .
        ex:two skos:altLabel "depot"@en-GB .
        ex:unlinked skos:prefLabel "Depot"@en .
        ex:translation skos:prefLabel "depot"@fr .
        ex:historical dsbp:priorPreferredLabel "Depot"@en .
        ex:blank skos:prefLabel ""@en ; skos:exactMatch ex:blankOther .
        ex:blankOther skos:prefLabel ""@en .
        ex:spaces skos:prefLabel "  "@en ; skos:closeMatch ex:spacesOther .
        ex:spacesOther skos:prefLabel "  "@en .
        ex:new skos:prefLabel "Flow"@en ; dcterms:replaces ex:old .
        ex:old skos:prefLabel "Flow"@en .
        ex:archived skos:prefLabel "Flow map"@en ; dcterms:isReplacedBy ex:current .
        ex:current skos:prefLabel "Flow map"@en .
        """, format="turtle")
    ex = Namespace("https://example.org/shared-name/")
    queries = replay.REGRESSION / "queries"
    word = Literal("depot")

    lexical = graph.query((queries / "q15a-same-word.rq").read_text())
    assert list(map(str, lexical.vars)) == ["word", "thing"]
    assert Counter(map(tuple, lexical)) == Counter((
        (word, ex.one), (word, ex.two), (word, ex.unlinked),
        (Literal("flow"), ex.new), (Literal("flow"), ex.old),
        (Literal("flow map"), ex.archived), (Literal("flow map"), ex.current),
    ))
    links = graph.query((queries / "q15b-same-word-linked.rq").read_text())
    assert list(map(str, links.vars)) == ["word", "source", "relation", "target"]
    assert Counter(map(tuple, links)) == Counter((
        (word, ex.one, SKOS.relatedMatch, ex.two),
        (Literal("flow"), ex.new, DCTERMS.replaces, ex.old),
        (Literal("flow map"), ex.archived, DCTERMS.isReplacedBy, ex.current),
    ))


def test_shared_process_names_count_only_active_core_parents():
    core = URIRef(replay.build_index.MODULE_NAMESPACE + "core")
    ex = Namespace("https://example.org/names/")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    graph = Graph()
    anonymous = BNode()
    for concept in (ex.a, ex.b, ex.valid, ex.retired, ex.anchor, ex.blank, ex.blankOther, anonymous):
        graph.add((concept, RDF.type, SKOS.Concept))
        graph.add((concept, SKOS.inScheme, core))
    graph.add((ex.outsideCore, RDF.type, SKOS.Concept))
    graph.add((ex.untyped, SKOS.inScheme, core))
    graph.add((ex.a, SKOS.prefLabel, Literal("Loading", lang="en")))
    graph.add((ex.b, dsbp.priorPreferredLabel, Literal("Loading", lang="en")))
    for concept in (ex.retired, ex.anchor):
        graph.add((concept, SKOS.prefLabel, Literal("Loading", lang="en")))
    graph.add((ex.anchor, dsbp.conceptKind, dsbp["concept-kind/structural-anchor"]))
    for concept in (ex.blank, ex.blankOther):
        graph.add((concept, SKOS.prefLabel, Literal("  ", lang="en")))
    for parent in (ex.a, ex.outsideCore, ex.untyped, ex.retired, ex.valid, anonymous):
        graph.add((ex.a, SKOS.broader, parent))
    graph.add((ex.b, SKOS.broader, ex.retired))
    graph.add((ex.retired, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)))
    graph.add((ex.valid, OWL.deprecated, Literal(False)))
    graph.add((ex.a, OWL.deprecated, Literal(False)))
    graph.add((ex.a, SKOS.prefLabel, Literal("LOADING", lang="en-US")))
    graph.add((ex.b, SKOS.broader, ex.valid))
    for ineligible in (ex.outsideCore, ex.untyped, anonymous):
        graph.add((ineligible, SKOS.prefLabel, Literal("Loading", lang="en")))
    query = (replay.REGRESSION / "queries/q38c-same-name-processes.rq").read_text()
    result = graph.query(query)
    assert list(map(str, result.vars)) == ["name", "processes", "parents"]
    assert list(map(tuple, result)) == [(Literal("loading"), Literal(2), Literal(1))]


def test_registered_measure_catalogue_replay_keeps_the_kpi_package_named():
    case = json.loads((replay.REGRESSION / "cases.json").read_bytes())["measure-catalogue"]
    kpi = Graph().parse(replay.PROJECT / "ontology/kpi/kpi.ttl")
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    graph = replay.scoped_graph(case, {"kpi": kpi})
    assert not list(graph.default_graph.subjects(RDF.type, dsbp.MeasureDefinition))
    assert replay.case_findings(case, {"kpi": kpi}, replay.REGRESSION) == []


def test_named_measure_fixture_refuses_an_unpublished_reference(monkeypatch):
    case = json.loads((replay.REGRESSION / "cases.json").read_bytes())["measure-catalogue"]
    kpi = Graph().parse(replay.PROJECT / "ontology/kpi/kpi.ttl")
    read_turtle = replay.read_turtle

    def altered_fixture(path):
        fixture = read_turtle(path)
        entry = URIRef(case["local_fixture_namespace"] + "benzene-record")
        fixture.set((entry, DCTERMS.references, URIRef("https://w3id.org/ds-bp/ontology/measure/DSBP-M-999999")))
        return fixture

    monkeypatch.setattr(replay, "read_turtle", altered_fixture)
    with pytest.raises(ValueError, match="Unpublished reference term"):
        replay.scoped_graph(case, {"kpi": kpi})


def test_measure_catalogue_uses_the_named_package_for_eligible_definitions():
    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    measures = Namespace(str(dsbp) + "measure/")
    local = Namespace("https://example.org/dsbp/catalogue-control/")
    dcat = Namespace("http://www.w3.org/ns/dcat#")
    foaf = Namespace("http://xmlns.com/foaf/0.1/")
    data = Dataset()
    package_name = dsbp["modules/kpi"]
    package = data.graph(package_name)
    default = data.default_graph
    package.add((package_name, RDF.type, OWL.Ontology))
    package.add((dsbp.Measures, RDF.type, SKOS.ConceptScheme))
    active, retired, spoofed, wrong_type, wrong_scheme, other = (
        measures[f"DSBP-M-{number:06}"] for number in range(1, 7)
    )
    for owner, targets in ((package, (active, retired, wrong_type, wrong_scheme, local.badId, BNode())),
                           (default, (spoofed,)), (data.graph(local.other), (other,))):
        for target in targets:
            owner.add((target, RDF.type, SKOS.Concept))
            if target != wrong_type:
                owner.add((target, RDF.type, dsbp.MeasureDefinition))
            if target != wrong_scheme:
                owner.add((target, SKOS.inScheme, dsbp.Measures))
            default.add((local.entry, DCTERMS.references, target))
    lexical_true = Literal("1", datatype=XSD.boolean, normalize=False)
    package.add((retired, OWL.deprecated, lexical_true))
    package.add((active, OWL.deprecated, Literal(False)))
    default.add((local.entry, RDF.type, dcat.CatalogRecord))
    default.add((local.entry, OWL.deprecated, Literal(False)))
    default.add((local.entry, foaf.primaryTopic, local.topic))
    default.add((local.entry, DCTERMS.references, measures["DSBP-M-999999"]))
    for graph, entry, topic in ((default, local.deprecated, local.topic), (default, local.noTopic, None),
                                (default, local.topicIsMeasure, active), (default, local.selfTopic, local.selfTopic),
                                (default, local.literalTopic, Literal("dataset")), (default, local.blankTopic, BNode()),
                                (default, local.manyTopics, local.topic), (default, BNode(), local.topic),
                                (package, local.wrongGraph, local.topic)):
        graph.add((entry, RDF.type, dcat.CatalogRecord))
        graph.add((entry, DCTERMS.references, active))
        if topic is not None:
            graph.add((entry, foaf.primaryTopic, topic))
    default.add((local.manyTopics, foaf.primaryTopic, local.secondTopic))
    default.add((local.deprecated, OWL.deprecated, lexical_true))
    default.add((local.dataset, RDF.type, dcat.Dataset))
    default.add((local.dataset, foaf.primaryTopic, local.topic))
    default.add((local.dataset, DCTERMS.references, active))
    query = (replay.REGRESSION / "queries/q35-catalog-binding.rq").read_text()
    assert set(data.query(query)) == {(local.entry, DCTERMS.references, active)}
    for required in ((package_name, RDF.type, OWL.Ontology),
                     (dsbp.Measures, RDF.type, SKOS.ConceptScheme), (active, RDF.type, SKOS.Concept)):
        package.remove(required)
        assert not list(data.query(query))
        package.add(required)


def test_core_identity_question_requires_one_coherent_module_version():
    module = URIRef(replay.build_index.MODULE_NAMESPACE + "core")
    identity = URIRef("https://example.org/process/one")
    notation = Literal("DSBP-P-000001")
    released = URIRef(f"{module}/1.0.0")
    candidate = URIRef(f"{module}/1.0.0-rc.2")
    graph = Graph()
    graph.add((module, RDF.type, OWL.Ontology))
    graph.add((module, OWL.versionIRI, released))
    graph.add((module, OWL.versionInfo, Literal("1.0.0")))
    graph.add((identity, SKOS.inScheme, module))
    graph.add((identity, SKOS.notation, notation))
    query = (replay.REGRESSION / "queries/q18-identity-version.rq").read_text()

    assert list(graph.query(query)) == [(identity, notation, module)]
    graph.set((module, OWL.versionIRI, candidate))
    assert not list(graph.query(query))
    graph.set((module, OWL.versionInfo, Literal("1.0.0-rc.2")))
    assert list(graph.query(query)) == [(identity, notation, module)]
    graph.add((module, OWL.versionIRI, released))
    assert not list(graph.query(query))
    graph.set((module, OWL.versionIRI, candidate))
    graph.add((module, OWL.versionInfo, Literal("1.0.0")))
    assert not list(graph.query(query))
    graph.set((module, OWL.versionInfo, Literal("1.0.0-rc.2")))
    graph.set((module, OWL.versionIRI, Literal(str(candidate))))
    assert not list(graph.query(query))
    graph.set((module, OWL.versionIRI, candidate))
    graph.remove((module, RDF.type, OWL.Ontology))
    assert not list(graph.query(query))

    graph.add((module, RDF.type, OWL.Ontology))
    for value in (URIRef("urn:version"), Literal(1), Literal("1.0.0", lang="en"),
                  Literal("draft"), Literal("01.0.0"), Literal("1.0.0/extra"), Literal("1.0.0\n"),
                  Literal("1.0.0-rc.02"), Literal("1.0.0-correction"),
                  Literal("1.0.0-correction.0")):
        graph.set((module, OWL.versionInfo, value))
        graph.set((module, OWL.versionIRI, URIRef(f"{module}/{value}")))
        assert not list(graph.query(query)), value

    for version in ("1.0.0-correction.1", "1.0.0-alpha.0.beta", "1.0.0-rc.2"):
        graph.set((module, OWL.versionInfo, Literal(version)))
        graph.set((module, OWL.versionIRI, URIRef(f"{module}/{version}")))
        assert list(graph.query(query)) == [(identity, notation, module)]


def test_apqc_queries_distinguish_coverage_from_audit_references():
    graph = Graph().parse(data="""
        @prefix ex: <https://example.org/apqc-control/> .
        @prefix dsbp: <https://w3id.org/ds-bp/ontology/> .
        @prefix mod: <https://w3id.org/ds-bp/ontology/modules/> .
        @prefix src: <https://w3id.org/ds-bp/ontology/source/> .
        @prefix decision: <https://w3id.org/ds-bp/ontology/apqc-mapping-decision/> .
        @prefix review: <https://example.org/dsbp/apqc-review/> .
        @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
        @prefix kind: <https://w3id.org/ds-bp/ontology/concept-kind/> .
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix dcterms: <http://purl.org/dc/terms/> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        mod:core a owl:Ontology .
        ex:comparison a skos:Concept ; skos:inScheme mod:core ; dsbp:taxonomyLevel 2 ;
            dcterms:references ex:matched, ex:gap, ex:otherEdition ;
            dsbp:apqcMappingDecision decision:review-link .
        ex:rejected a skos:Concept ; skos:inScheme mod:core ; dsbp:taxonomyLevel 2 ;
            dcterms:references ex:gap ; dsbp:apqcMappingDecision decision:rejected ;
            skos:changeNote "Batch change history"@en ; skos:editorialNote "Unrelated note"@en .
        ex:withoutNote a skos:Concept ; skos:inScheme mod:core ; dsbp:taxonomyLevel 3 ;
            dsbp:apqcMappingDecision decision:no-candidate .
        ex:asserted a skos:Concept ; skos:inScheme mod:core ; dsbp:taxonomyLevel 2 ;
            skos:closeMatch ex:close, ex:otherEdition .
        ex:retired a skos:Concept ; skos:inScheme mod:core ; dsbp:taxonomyLevel 2 ;
            owl:deprecated true ; dsbp:apqcMappingDecision decision:adopted ; dcterms:references ex:gap .
        ex:anchor a skos:Concept ; skos:inScheme mod:core ; dsbp:taxonomyLevel 0 ;
            dsbp:conceptKind kind:structural-anchor ; skos:closeMatch ex:gap .
        ex:foreign a skos:Concept ; skos:inScheme ex:otherScheme ;
            dsbp:taxonomyLevel 2 ; skos:closeMatch ex:gap .
        ex:untyped skos:inScheme mod:core ; dsbp:taxonomyLevel 2 ; skos:closeMatch ex:gap .
        ex:matched a dcterms:BibliographicResource ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            dcterms:identifier "1" ; rdfs:label "Comparison"@en .
        ex:gap a dcterms:BibliographicResource ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            dcterms:identifier "2" ; rdfs:label "Audit history"@en .
        ex:close a dcterms:BibliographicResource ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            dcterms:identifier "3" ; rdfs:label "Close match"@en .
        ex:otherEdition a dcterms:BibliographicResource ; dcterms:isPartOf ex:anotherEdition ;
            dcterms:identifier "4" ; rdfs:label "Other edition"@en .
        ex:pair a rdf:Statement ; rdf:subject ex:comparison ; rdf:predicate dcterms:references ;
            rdf:object ex:matched ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            review:outcome review:comparison-only ; dcterms:description "Same scope"@en .
        ex:wrongEditionPair a rdf:Statement ; rdf:subject ex:comparison ; rdf:predicate dcterms:references ;
            rdf:object ex:gap ; dcterms:isPartOf ex:anotherEdition ;
            review:outcome review:comparison-only ; dcterms:description "Elsewhere"@en .
        ex:rejectedDecision a review:Boundary ; dcterms:subject ex:rejected ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            dcterms:references ex:gap ; review:outcome decision:rejected ;
            dcterms:bibliographicCitation "Decision record"@en ; dcterms:description "Different scope"@en .
        ex:recordWithoutNote a review:Boundary ; dcterms:subject ex:withoutNote ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            review:outcome decision:no-candidate ; dcterms:bibliographicCitation "Edition review"@en .
        ex:wrongEditionBoundary a review:Boundary ; dcterms:subject ex:comparison ; dcterms:isPartOf ex:anotherEdition ;
            review:outcome decision:rejected ; dcterms:bibliographicCitation "Other edition review"@en .
        ex:missingEditionElement a review:Boundary ; dcterms:subject ex:comparison ; dcterms:isPartOf src:apqc-pcf-7.2.2 ;
            review:outcome decision:rejected ; dcterms:bibliographicCitation "Wrong candidate"@en ;
            dcterms:references ex:otherEdition .
    """, format="turtle")
    fixture = Namespace("https://example.org/apqc-control/")
    decision = Namespace("https://w3id.org/ds-bp/ontology/apqc-mapping-decision/")
    review = Namespace("https://example.org/dsbp/apqc-review/")
    expected = {
        "q11-apqc-references": {
            (fixture.comparison, fixture.matched, Literal("1"), DCTERMS.references, decision["review-link"],
             review["comparison-only"]),
            (fixture.comparison, fixture.gap, Literal("2"), DCTERMS.references, decision["review-link"], None),
            (fixture.rejected, fixture.gap, Literal("2"), DCTERMS.references, decision.rejected, None),
            (fixture.asserted, fixture.close, Literal("3"), SKOS.closeMatch, None, None),
        },
        "q11b-apqc-no-counterpart": {(fixture.gap, Literal("2"), Literal("Audit history", lang="en"))},
        "q12-apqc-divergence": {
            (fixture.rejected, decision.rejected, fixture.gap, Literal("Decision record", lang="en"),
             Literal("Different scope", lang="en")),
            (fixture.withoutNote, decision["no-candidate"], None, Literal("Edition review", lang="en"),
             Literal("No edition-specific reason recorded.", lang="en")),
        },
    }
    for question, rows in expected.items():
        query = (replay.REGRESSION / f"queries/{question}.rq").read_text()
        actual = list(graph.query(query))
        assert len(actual) == len(rows)
        assert set(actual) == rows
        graph.remove((URIRef(replay.build_index.MODULE_NAMESPACE + "core"), RDF.type, OWL.Ontology))
        assert not list(graph.query(query))
        graph.add((URIRef(replay.build_index.MODULE_NAMESPACE + "core"), RDF.type, OWL.Ontology))


def test_wording_publication_does_not_share_its_landing_page_with_a_copy():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    case = cases["wording-publication"]
    ontology = replay.PROJECT / "ontology"
    modules = {module: Graph().parse(ontology / module / f"{module}.ttl") for module in case["modules"]}
    shapes = {"integration": Graph().parse(ontology / "integration/integration-shapes.ttl")}
    assert not replay.case_findings(case, modules, replay.REGRESSION, shapes=shapes)
    graph = replay.checked_graph(case, modules, shapes)
    example = Namespace("https://example.org/wording-fixture/")
    landing_page = URIRef("http://www.w3.org/ns/dcat#landingPage")
    wording = URIRef("https://w3id.org/ds-bp/ontology/officialWordingPublication")
    blank = BNode()
    for removed, added, focus in (
        ((example.htmlCopy, landing_page, example["html-copy-page"]),
         (example.htmlCopy, landing_page, example["official-page"]), example["term"]),
        (None, (example.htmlCopy, PROV.wasDerivedFrom, example.offlineCopy), example["term"]),
        ((example["term"], wording, example.publication),
         (blank, wording, example.publication), blank),
    ):
        changed = graph + Graph()
        if removed:
            changed.remove(removed)
        changed.add(added)
        conforms, report, _ = replay.validate(changed, shacl_graph=shapes["integration"], inference="none")
        assert not conforms
        assert focus in report.objects(None, SH.focusNode)


def test_core_definition_gap_replay_needs_the_packaged_scheme():
    from assemble_preview import core_stage, MODULE_DIR

    working = Graph().parse(MODULE_DIR / "core/core.ttl")
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    question = "q40b-core-definition-gaps"
    case = {"modules": ["core"], "queries": [question],
            "empty_result_controls": {question: cases["core"]["empty_result_controls"][question]}}
    staged = core_stage.prepare_core(working)
    assert not replay.case_findings(case, {"core": staged}, replay.REGRESSION)
    legacy = Graph()
    for triple in staged:
        legacy.add(tuple(URIRef("https://w3id.org/mpc/ontology/modules/core") if term == core_stage.RELEASE_HEADER
                         else term for term in triple))
    assert replay.case_findings(case, {"core": legacy}, replay.REGRESSION)


def test_registry_refuses_duplicate_queries_and_missing_answers(tmp_path):
    for name in ("queries", "answers"):
        (tmp_path / name).mkdir()
    for name in ("one", "two"):
        (tmp_path / "queries" / f"{name}.rq").touch()
    (tmp_path / "answers/one.csv").touch()
    cases = {"first": {"queries": ["one"]}, "second": {"queries": ["one"]}}
    with pytest.raises(ValueError) as failure:
        replay.validate_query_coverage(cases, tmp_path)
    assert str(failure.value).splitlines() == [
        "unassigned queries: two", "duplicate assignments: one", "missing answers: two",
    ]


def test_named_module_is_visible_only_in_its_named_graph():
    role = URIRef("https://example.org/example-party")
    facts = (role, RDF.type, URIRef("https://example.org/ExampleParty"))
    case = {"modules": [], "named_modules": ["party"]}
    graph = replay.scoped_graph(case, {"party": Graph().add(facts)})
    assert facts not in graph.default_graph
    assert facts in graph.graph(URIRef(replay.build_index.MODULE_NAMESPACE + "party"))


def test_question_displays_named_graph_labels_unbound_values_and_full_count(tmp_path, capsys):
    first = URIRef("https://example.org/a")
    second = URIRef("https://example.org/b")
    party = Graph().add((first, SKOS.prefLabel, Literal("First party")))
    party.add((second, SKOS.prefLabel, Literal("Second party")))
    graph = replay.scoped_graph({"modules": [], "named_modules": ["party"]}, {"party": party})
    query = tmp_path / "inspect.rq"
    query.write_text(
        "# Which parties have labels?\n"
        f"SELECT ?party ?missing WHERE {{ GRAPH <{replay.build_index.MODULE_NAMESPACE}party> "
        "{ ?party <http://www.w3.org/2004/02/skos/core#prefLabel> ?label } } ORDER BY ?party\n"
    )
    replay.show_question(graph, query, limit=1)
    assert capsys.readouterr().out.splitlines() == [
        "Which parties have labels?", "2 row(s)", "  party | missing", "  First party | -",
    ]


def test_question_inspection_uses_the_prepared_graph(tmp_path, capsys, monkeypatch):
    for name in ("queries", "preparations", "answers"):
        (tmp_path / name).mkdir()
    query = tmp_path / "queries/inspect.rq"
    query.write_text("SELECT ?asset WHERE { ?asset <urn:verified-link> <urn:input> }", encoding="utf-8")
    answer = tmp_path / "answers/inspect.csv"
    answer.write_text("asset\nurn:reported\n", encoding="utf-8")
    preparation = tmp_path / "preparations/inspect.rq"
    preparation.write_text(
        "CONSTRUCT { ?asset <urn:verified-link> <urn:input> } WHERE { ?asset <urn:recorded-link> <urn:input> }",
        encoding="utf-8",
    )
    graph = Graph()
    graph.add((URIRef("urn:reported"), URIRef("urn:recorded-link"), URIRef("urn:input")))
    graph.add((URIRef("urn:raw"), URIRef("urn:verified-link"), URIRef("urn:input")))
    replay.show_question(graph, query, limit=10)
    assert capsys.readouterr().out.splitlines()[-3:] == ["1 row(s)", "  asset", "  urn:reported"]
    case = {"modules": ["sample"], "queries": ["inspect"]}
    assert replay.case_findings(case, {"sample": graph}, tmp_path) == []
    monkeypatch.chdir(query.parent)
    replay.show_question(graph, query.relative_to(query.parent), limit=10)
    assert capsys.readouterr().out.splitlines()[-3:] == ["1 row(s)", "  asset", "  urn:reported"]

    preparation.write_text("SELECT * WHERE { ?s ?p ?o }", encoding="utf-8")
    with pytest.raises(ValueError, match="question preparation must return a CONSTRUCT graph"):
        replay.show_question(graph, query, limit=10)
    assert "question preparation must return a CONSTRUCT graph" in replay.case_findings(
        case, {"sample": graph}, tmp_path,
    )[0]


    query.write_text("# Prepare: not-present.rq\nSELECT * WHERE { ?s ?p ?o }", encoding="utf-8")
    with pytest.raises(ValueError, match="missing preparation not-present.rq"):
        replay.show_question(graph, query, limit=10)
    query.write_text("# Prepare: ../inspect.rq\nSELECT * WHERE { ?s ?p ?o }", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid preparation filename"):
        replay.show_question(graph, query, limit=10)


def test_zero_result_query_checks_the_exact_control_and_the_clean_case(tmp_path):
    question = "q14b-processes-are-not-measures"
    actual_case = json.loads((replay.REGRESSION / "cases.json").read_bytes())["kpi"]
    case = {"modules": ["core", "kpi"], "queries": [question],
            "empty_result_controls": {question: actual_case["empty_result_controls"][question]}}
    modules = {"core": Graph(), "kpi": Graph()}

    for folder, suffix in (("queries", ".rq"), ("answers", ".csv"), ("control-answers", ".csv")):
        (tmp_path / folder).mkdir()
        relative = f"{folder}/{question}{suffix}"
        (tmp_path / relative).write_bytes((replay.REGRESSION / relative).read_bytes())
    assert replay.case_findings(case, modules, tmp_path) == []

    focus = URIRef("https://example.org/dsbp/regression/unexpected-published-overlap")
    modules["core"].add((focus, SKOS.inScheme, URIRef(replay.build_index.MODULE_NAMESPACE + "core")))
    modules["kpi"].add((focus, RDF.type, URIRef("https://w3id.org/ds-bp/ontology/MeasureDefinition")))
    assert any("not expected" in problem for problem in replay.case_findings(case, modules, tmp_path))
    modules["core"].remove((focus, None, None))
    modules["kpi"].remove((focus, None, None))

    # An overlap with the control's own IRI gives the control its exact expected
    # answer. The clean run must still fail.
    fixture = replay.PROJECT / case["empty_result_controls"][question]
    modules["core"].parse(fixture)
    findings = replay.case_findings(case, modules, tmp_path)
    assert len(findings) == 1 and findings[0].startswith("V9:")
    assert "returns 1 rows, not the 0" in findings[0]
    modules["core"] = Graph()

    release_answer = tmp_path / "answers" / f"{question}.csv"
    release_answer.write_text("process\nhttps://example.org/overlap\n")
    assert any("header-only release answer" in problem for problem in replay.case_findings(case, modules, tmp_path))
    release_answer.write_text("process\n")

    path = tmp_path / "queries" / f"{question}.rq"
    path.write_text("SELECT ?process WHERE { VALUES ?process {} }")
    assert any(problem.startswith(f"Control for {question}:")
               for problem in replay.case_findings(case, modules, tmp_path))

    path = tmp_path / "control-answers" / f"{question}.csv"
    path.write_text("process\n")
    assert any("nonempty control answer" in problem for problem in replay.case_findings(case, modules, tmp_path))
    path.unlink()
    with pytest.raises(ValueError, match=f"missing control answers: {question}"):
        replay.validate_query_coverage({"kpi": case}, tmp_path)


def test_market_recipe_replay_refuses_a_graph_with_a_missing_benchmark():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    recipe = cases["market-recipes"]
    module = replay.PROJECT / "ontology/market-data"
    data = Graph().parse(module / "market-data.ttl")
    shapes = Graph().parse(module / "market-data-shapes.ttl")
    assert replay.case_findings(recipe, {"market-data": data}, replay.REGRESSION,
                                shapes={"market-data": shapes}) == []

    benchmark = URIRef("https://w3id.org/ds-bp/ontology/benchmark")
    leg = next(data.subjects(benchmark, None))
    data.remove((leg, benchmark, None))
    with pytest.raises(ValueError, match="market-data: competency graph violates the packaged shapes"):
        replay.case_findings(recipe, {"market-data": data}, replay.REGRESSION,
                             shapes={"market-data": shapes})


@pytest.mark.parametrize("case_name", ["party", "nomination-receipt"])
def test_party_replay_rejects_a_fixture_that_adds_to_a_governed_hierarchy(case_name, tmp_path, monkeypatch):
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    case = cases[case_name]
    ontology = replay.PROJECT / "ontology"
    modules = {name: Graph().parse(ontology / name / f"{name}.ttl") for name in case["modules"]}
    shapes = {"party": Graph().parse(ontology / "party/party-shapes.ttl")}
    assert replay.case_findings(case, modules, replay.REGRESSION, shapes=shapes) == []

    fixture = Graph().parse(replay.PROJECT / case["fixtures"][0])
    local_kind = URIRef(case["local_fixture_namespace"] + "unapproved-role")
    governed = URIRef("https://w3id.org/ds-bp/ontology/party-role/carrier")
    fixture.add((local_kind, SKOS.broadMatch, governed))
    fixture.serialize(tmp_path / "fixture.ttl", format="turtle")
    monkeypatch.setattr(replay, "PROJECT", tmp_path)
    altered = {**case, "fixtures": ["fixture.ttl"]}
    with pytest.raises(ValueError, match="fixture.ttl: Fixture changes a governed concept scheme"):
        replay.case_findings(altered, modules, replay.REGRESSION, shapes=shapes)


def test_every_registered_query_has_an_accurate_display_heading():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    headings = {
        name: replay.query_description((replay.REGRESSION / "queries" / f"{name}.rq").read_text())
        for case in cases.values() for name in case["queries"]
    }
    assert all(headings.values()), [name for name, heading in headings.items() if not heading]
    assert "does each match?" in headings["q60a-role-types"]
    assert "explicit topConceptOf" in headings["q02a-no-parent"]
    assert all("must be none" not in headings[name]
               for name in ("q03b-assignments-resolve", "q04b-raci-has-accountable"))


@pytest.mark.parametrize("arguments, diagnostic", [
    (["--question", "", "--limit", "5"], "--question needs a nonempty query name"),
    (["--question", "q01a-children", "--limit", "-1"], "--limit needs --question and a non-negative integer"),
])
def test_inspection_argument_errors_precede_package_access(arguments, diagnostic, monkeypatch, capsys):
    monkeypatch.setattr(replay.sys, "argv", ["replay_questions.py", *arguments])
    with pytest.raises(SystemExit) as failure:
        replay.main()
    assert failure.value.code == 2
    assert diagnostic in capsys.readouterr().err


def test_operator_errors_name_invalid_input(tmp_path):
    query = tmp_path / "invalid.rq"
    query.write_text("SELECT ?s WHERE {")
    with pytest.raises(ValueError, match=r"invalid\.rq: ParseException"):
        replay.show_question(Graph(), query, 1)
    with pytest.raises(ValueError, match="row limit must be non-negative"):
        replay.show_question(Graph(), query, -1)
    with pytest.raises(ValueError, match="row limit must be non-negative"):
        replay.run(None, None, question="q01a-children", limit=-1)
    graph = tmp_path / "invalid.ttl"
    graph.write_text("@prefix broken .")
    with pytest.raises(ValueError, match=r"invalid\.ttl: invalid Turtle"):
        replay.read_turtle(graph)


@pytest.mark.parametrize(("entry", "message"), [
    ({"fixtures": "fixture.ttl"}, "fixtures must be a list"),
    ({"fixtures": ["missing.ttl"]}, "Expected a project fixture file"),
    ({"fixtures": ["../outside.ttl"]}, "Expected a project fixture file"),
    ({"empty_result_controls": ["one"]}, "must map queries to fixture paths"),
    ({"empty_result_controls": {"another": "fixture.ttl"}}, "invalid empty-result control for another"),
    ({"empty_result_controls": {"one": 42}}, "Expected a project-relative fixture file"),
    ({"empty_result_controls": {"one": " "}}, "Expected a project-relative fixture file"),
    ({"empty_result_controls": {"one": "../outside.ttl"}}, "Expected a project fixture file"),
])
def test_registry_rejects_invalid_fixture_declarations(entry, message, tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / "outside.ttl").touch()
    monkeypatch.setattr(replay, "PROJECT", project)
    case = {"queries": ["one"], **entry}
    with pytest.raises(ValueError, match=message):
        replay.validate_query_coverage({"case": case}, project)


def test_a_control_can_violate_a_shape_that_the_release_case_passes():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    question = "q38a-measure-placement-is-contextual"
    case = {"modules": ["core", "integration", "market-data"], "default_graph_shapes": ["integration"],
            "queries": [question], "empty_result_controls": cases["reference-placement"]["empty_result_controls"]}
    ontology = replay.PROJECT / "ontology"
    data = {module: Graph().parse(ontology / module / f"{module}.ttl") for module in case["modules"]}
    shapes = {"integration": Graph().parse(ontology / "integration/integration-shapes.ttl")}
    assert replay.case_findings(case, data, replay.REGRESSION, shapes=shapes) == []

    data["integration"].parse(replay.PROJECT / case["empty_result_controls"][question])
    with pytest.raises(ValueError, match="integration: competency graph violates the packaged shapes"):
        replay.case_findings(case, data, replay.REGRESSION, shapes=shapes)


def test_shape_supplier_must_be_in_the_default_graph():
    case = {"queries": ["one"], "modules": [], "named_modules": ["market-data"],
            "default_graph_shapes": ["market-data"]}
    with pytest.raises(ValueError, match="shapes need their module in the default graph"):
        replay.validate_query_coverage({"case": case}, replay.REGRESSION)


def test_market_recipe_inspection_uses_the_selected_package_shape(tmp_path, monkeypatch, capsys):
    module = replay.PROJECT / "ontology/market-data"
    graph = tmp_path / "selected.ttl"
    graph.write_bytes((module / "market-data.ttl").read_bytes())
    shape = tmp_path / "selected-shape.ttl"
    shape.write_bytes((module / "market-data-shapes.ttl").read_bytes())
    index = {
        "modules": sorted(replay.build_index.MODULES), "commit": "abc",
        "inputs": [{"module": "market-data", "path": graph.name}],
        "packageRecords": {"market-data": {"shapes": {"path": shape.name}}},
    }
    monkeypatch.setattr(replay.build_index, "verify_reviewed_index", lambda *_args, **_options: index)
    monkeypatch.setattr(replay.subprocess, "check_output", lambda args, **_options: "abc\n" if args[1] == "rev-parse" else "")
    question = "q31b-same-ratio-different-series"
    replay.run(tmp_path, tmp_path / "index.json", question=question, limit=0)
    assert "3 row(s)" in capsys.readouterr().out
    shape.write_text(
        "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
        "<urn:test:gate> a sh:NodeShape ; sh:targetNode <urn:test:focus> ;\n"
        "  sh:property [ sh:path <urn:test:missing> ; sh:minCount 1 ] .\n"
    )
    with pytest.raises(ValueError, match="market-data: competency graph violates the packaged shapes"):
        replay.run(tmp_path, tmp_path / "index.json", question=question)


def test_issuance_replay_uses_the_registered_deployment_fixture():
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    case = cases["market-issuance"]
    module = replay.PROJECT / "ontology/market-data/market-data.ttl"
    modules = {"market-data": Graph().parse(module)}
    shapes = {"market-data": Graph().parse(module.with_name("market-data-shapes.ttl"))}
    assert replay.case_findings(case, modules, replay.REGRESSION, shapes=shapes) == []
    without_fixture = {**case, "fixtures": []}
    assert replay.case_findings(without_fixture, modules, replay.REGRESSION, shapes=shapes)


@pytest.mark.parametrize("namespace", ["", None, 1, "https://example.org/", "https://example.org/a",
                                      "https://w3id.org/ds-bp/ontology/"])
def test_party_fixture_namespace_is_validated_at_registration_and_load(namespace):
    case = {"modules": [], "queries": ["one"], "fixtures": ["a.ttl"], "local_fixture_namespace": namespace}
    with pytest.raises(ValueError, match="dedicated example namespace"):
        replay.validate_query_coverage({"party": case}, replay.REGRESSION)
    with pytest.raises(ValueError, match="dedicated example namespace"):
        replay.scoped_graph(case, {})


@pytest.mark.parametrize("case_name", ["party", "nomination-receipt"])
def test_party_replay_runs_shacl_after_the_fixture_boundary_check(case_name, tmp_path, monkeypatch):
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    case = cases[case_name]
    ontology = replay.PROJECT / "ontology"
    modules = {name: Graph().parse(ontology / name / f"{name}.ttl") for name in case["modules"]}
    shapes = {"party": Graph().parse(ontology / "party/party-shapes.ttl")}

    fixture = Graph().parse(replay.PROJECT / case["fixtures"][0])
    namespace = case["local_fixture_namespace"]
    predicate = URIRef("https://w3id.org/ds-bp/ontology/roleType")
    fixture.add((URIRef(namespace + "untypedRecord"), predicate, URIRef(namespace + "invalidRole")))
    reference = Graph()
    for module in modules.values():
        reference += module
    assert replay.fixture_defects(fixture, reference, namespace) == []
    fixture.serialize(tmp_path / "fixture.ttl", format="turtle")
    monkeypatch.setattr(replay, "PROJECT", tmp_path)
    altered = {**case, "fixtures": ["fixture.ttl"]}
    with pytest.raises(ValueError, match="party: competency graph violates the packaged shapes"):
        replay.case_findings(altered, modules, replay.REGRESSION, shapes=shapes)


def test_process_names_check_the_selected_staged_core_records():
    from assemble_preview import core_stage

    project = replay.PROJECT
    working = Graph().parse(project / "ontology/core/core.ttl")
    core = core_stage.prepare_core(working)
    cases = json.loads((replay.REGRESSION / "cases.json").read_bytes())
    assert not replay.case_findings(cases["process-names"], {"core": core}, replay.REGRESSION)


def test_process_names_preserve_language_and_ignore_bad_labels_or_retired_concepts():
    root = replay.REGRESSION
    graph = Graph().parse(root / "fixtures/process-names.ttl")
    query = (root / "queries/q16-process-names.rq").read_text(encoding="utf-8")
    process = Namespace("https://w3id.org/ds-bp/ontology/process/")
    review, correct = process["DSBP-P-000294"], process["DSBP-P-000010"]

    def answers():
        return Counter(tuple(map(str, row)) for row in graph.query(query))

    active = Counter([
        (str(review), "preferred", "Review Inventory", "en"),
        (str(review), "alias", "Inventory Review", "en"),
        (str(review), "alias", "Revue des stocks", "fr"),
        (str(review), "former", "Check Inventory", "en"),
        (str(review), "former", "Review Stock", "en"),
        (str(review), "scopeNote", "Excludes posting inventory adjustments.", "en"),
    ])
    assert answers() == active + Counter([(str(correct), "preferred", "Post Inventory Adjustments", "en")])
    graph.add((correct, OWL.deprecated, Literal("1", datatype=XSD.boolean, normalize=False)))
    assert answers() == active


def test_reference_replay_refuses_a_company_system_in_a_local_fixture(tmp_path, monkeypatch):
    namespace = "https://example.org/neutral-reference-test/"
    fixture = Graph()
    fixture.add((URIRef(namespace + "example"), SKOS.note, Literal("Uses XPIMS.", lang="en")))
    fixture.serialize(tmp_path / "fixture.ttl", format="turtle")
    monkeypatch.setattr(replay, "PROJECT", tmp_path)
    case = {"modules": [], "queries": ["example"], "fixtures": ["fixture.ttl"], "local_fixture_namespace": namespace}
    with pytest.raises(ValueError, match=r"fixture\.ttl: V5: .*XPIMS"):
        replay.scoped_graph(case, {})


def test_vocabulary_sparql_target_runs_in_source_and_competency_validation(tmp_path):
    from dsbp_checks import structure

    module = "example-vocabulary"
    iri = replay.build_index.MODULE_NAMESPACE + module
    scheme = URIRef(f"{iri}/scheme")
    term = URIRef(f"{iri}/term/overview")
    legacy = URIRef("https://example.org/other-scheme/term")
    graph = Graph()
    graph.add((scheme, RDF.type, SKOS.ConceptScheme))
    graph.add((scheme, SKOS.prefLabel, Literal("Example vocabulary", lang="en")))
    graph.add((scheme, SKOS.definition, Literal("An example vocabulary for testing.", lang="en")))
    graph.add((scheme, DCTERMS.source, URIRef("https://example.org/example-source")))
    graph.add((term, RDF.type, SKOS.Concept))
    graph.add((term, SKOS.inScheme, scheme))
    graph.add((term, SKOS.prefLabel, Literal("Overview", lang="en")))
    graph.add((term, SKOS.definition, Literal("The summary of the example.", lang="en")))
    graph.add((term, SKOS.topConceptOf, scheme))
    graph.add((term, DCTERMS.source, URIRef("https://example.org/example-source")))
    graph.add((legacy, SKOS.inScheme, URIRef("https://example.org/other-scheme")))
    notation = (term, SKOS.notation, Literal("overview", datatype=XSD.string))
    graph.add(notation)
    template = replay.PROJECT / "intake/vocabulary_source-shapes.ttl.in"
    shape_file = tmp_path / "vocabulary-shapes.ttl"
    shape_file.write_text(template.read_text(encoding="utf-8").replace("{module}", iri)
                          .replace("{scheme}", str(scheme)), encoding="utf-8")
    shapes = {module: Graph().parse(shape_file)}
    case = {"modules": [module], "default_graph_shapes": [module]}
    assert replay.checked_graph(case, {module: graph}, shapes)
    assert not structure(graph, shapes=shape_file)

    graph.remove(notation)
    with pytest.raises(ValueError, match="notation"):
        replay.checked_graph(case, {module: graph}, shapes)
    findings = structure(graph, shapes=shape_file)
    assert any("SHACL shapes do not conform" in finding and "notation" in finding for finding in findings)


def test_ask_competency_replay_and_inspection_use_one_boolean_answer(tmp_path, capsys):
    query = tmp_path / "queries" / "example-ask.rq"
    answers = tmp_path / "answers" / "example-ask.csv"
    query.parent.mkdir()
    answers.parent.mkdir()
    query.write_text("ASK { <https://example.org/item> a <https://example.org/Class> }\n", encoding="utf-8")
    data = Graph()
    case = {"modules": ["example"], "queries": ["example-ask"]}
    answers.write_text("answer\nfalse\n", encoding="utf-8")
    assert not replay.case_findings(case, {"example": data}, tmp_path)
    replay.show_question(data, query, 10)
    assert capsys.readouterr().out.splitlines()[-2:] == ["  answer", "  false"]

    data.add((URIRef("https://example.org/item"), RDF.type, URIRef("https://example.org/Class")))
    assert replay.case_findings(case, {"example": data}, tmp_path)
    answers.write_text("answer\ntrue\n", encoding="utf-8")
    assert not replay.case_findings(case, {"example": data}, tmp_path)
