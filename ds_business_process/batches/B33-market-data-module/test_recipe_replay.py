"""Replay published recipe identity and concept retrieval against the current graph."""

from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import pytest
from pyshacl import validate

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SH, SKOS, XSD

from ds_business_process.validation.dsbp_checks import (
    competency_questions,
    module_questions,
    read_manifest_list,
    read_map,
    sources_moved,
    module_moved,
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


def test_market_schemes_state_the_same_top_concepts_in_both_directions():
    graph = market_graph()
    schemes = set(graph.subjects(RDF.type, SKOS.ConceptScheme))
    assert {DS[name] for name in ("Series", "MarketRegions", "BenchmarkKind", "PriceBasis")} <= schemes
    for scheme in schemes:
        top = set(graph.objects(scheme, SKOS.hasTopConcept))
        assert top
        assert top == set(graph.subjects(SKOS.topConceptOf, scheme))
        assert top <= set(graph.subjects(SKOS.inScheme, scheme))


def test_market_price_definition_refuses_an_observed_value():
    graph = market_graph()
    price = DS["price/propane-mt-belvieu-eia-fob"]
    graph.add((price, RDF.value, Literal("1.23", datatype=XSD.decimal)))
    conforms, results, _ = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert not conforms
    shape = URIRef("https://w3id.org/ds-bp/ontology/modules/market-data/shapes/NoPrices")
    assert any(
        (result, SH.focusNode, price) in results
        and (result, SH.resultPath, RDF.value) in results
        and (result, SH.sourceConstraintComponent, SH.ClosedConstraintComponent) in results
        for result in results.subjects(SH.sourceShape, shape)
    )


def test_saved_recipe_competency_answers():
    cases = json.loads((REGRESSION / "cases.json").read_bytes())
    registered = module_questions(MODULE)
    assert set(QUERIES) <= set(registered)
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


@pytest.fixture(scope="module")
def frozen_market():
    predecessor = PROJECT.parent / "business_architecture/ontology"
    graph = predecessor / "releases/market-data/1.1.0/market-data.ttl"
    manifest = graph.with_name("manifest.json")
    pins = read_manifest_list(PROJECT / "registers/baseline-manifests.csv")
    assert sha256(manifest.read_bytes()).hexdigest() == pins["market-data/1.1.0/manifest.json"]
    assert sha256(graph.read_bytes()).hexdigest() == json.loads(manifest.read_bytes())["files"][graph.name]
    roster = (predecessor / "market-data/sources.csv").read_bytes()
    assert sha256(roster).hexdigest() == "610178986f7e925e3089e2a89073c886ec11b875912c71efab712d2959ef0b41"
    return Graph().parse(graph), list(csv.DictReader(roster.decode().splitlines()))


def assert_source_identity(rows, roster):
    expected = {}
    for source in roster:
        public = re.search(r"https://www\.cmegroup\.com/[^,\s]+", source["title"])
        expected["https://w3id.org/mpc/ontology/source/" + source["slug"]] = (
            (public.group(), "retained") if public else ("", "excluded")
        )
    assert len(rows) == len(expected)
    assert {row["baseline_iri"]: (row["new_iri"], row["status"]) for row in rows} == expected


def test_market_source_map_covers_the_frozen_source_roster(frozen_market):
    old_graph, roster = frozen_market
    rows = read_map(PROJECT / "migration/market-data-source-map.csv")
    assert_source_identity(rows, roster)
    graph = market_graph()
    assert sources_moved(old_graph, rows, graph) == []
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as source_file:
        registered_urls = {row["address"] for row in csv.DictReader(source_file)}
    assert {row["new_iri"] for row in rows if row["new_iri"]} <= registered_urls


@pytest.mark.parametrize("corruption", ("swap", "unrelated", "exclude public", "retain private"))
def test_market_source_crosswalk_rejects_an_incorrect_replacement(frozen_market, corruption):
    _, roster = frozen_market
    rows = read_map(PROJECT / "migration/market-data-source-map.csv")
    public = [row for row in rows if row["status"] == "retained"]
    if corruption == "swap":
        public[0]["new_iri"], public[1]["new_iri"] = public[1]["new_iri"], public[0]["new_iri"]
    elif corruption == "unrelated":
        public[0]["new_iri"] = "https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp"
    elif corruption == "exclude public":
        public[0].update(status="excluded", new_iri="")
    else:
        private = next(row for row in rows if row["status"] == "excluded")
        private.update(status="retained", new_iri="https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp")
    with pytest.raises(AssertionError):
        assert_source_identity(rows, roster)


def test_owned_market_bibliography_matches_the_source_register():
    graph = market_graph()
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as source_file:
        register = {row["address"]: row for row in csv.DictReader(source_file)}
    used = set(graph.objects(None, DCTERMS.source))
    assert used
    dependencies = json.loads(MODULE.with_name("manifest.json").read_bytes())["requires"]
    dependency_sources = set()
    for dependency in dependencies.values():
        dependencies_graph = Graph().parse(PROJECT.parent / dependency["path"])
        dependency_sources.update(dependencies_graph.subjects(RDF.type, DCTERMS.BibliographicResource))
    owned = set(graph.subjects(RDF.type, DCTERMS.BibliographicResource))
    assert not owned & dependency_sources
    assert used <= owned | dependency_sources
    fields = {"title": DCTERMS.title, "publisher": DCTERMS.publisher, "version": DCTERMS.hasVersion,
              "issued": DCTERMS.issued, "access_date": DS.accessDate}
    for subject in owned:
        assert subject in used
        row = register[str(subject)]
        listed_in = (PROJECT / row["listed_in"]).resolve()
        assert listed_in.is_relative_to(PROJECT / "batches")
        with listed_in.open(encoding="utf-8", newline="") as declarations:
            assert str(subject) in {entry["url"] for entry in csv.DictReader(declarations)}
        for field, predicate in fields.items():
            value = row[field]
            expected = set()
            if value:
                if field in ("issued", "access_date"):
                    expected.add(Literal(value, datatype=XSD.gYear if len(value) == 4 else XSD.date))
                else:
                    expected.add(Literal(value, lang="en"))
            assert set(graph.objects(subject, predicate)) == expected, (subject, field)


def test_market_term_dispositions_match_the_candidate_for_reviewed_rows(frozen_market):
    baseline, _ = frozen_market
    namespace = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
    rows = read_map(PROJECT / "migration/market-data-term-map.csv")
    reviewed = Graph()
    for row in rows:
        for triple in baseline.triples((URIRef(row["baseline_iri"]), None, None)):
            reviewed.add(triple)
    assert module_moved(reviewed, rows, market_graph(), [], namespace) == []


@pytest.fixture(scope="module")
def protected_regions():
    predecessor = subprocess.check_output(
        ["git", "--no-replace-objects", "show",
         "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0:business_architecture/ontology/market-data/regions.csv"],
        cwd=PROJECT.parent, text=True,
    )
    return list(csv.DictReader(predecessor.splitlines()))


def validate_no_company_portfolios(graph, company):
    nodes = set(graph.all_nodes())
    assert DS.RefiningRegions not in nodes, "Company portfolio scheme in the reference graph"
    for item in company:
        assert DS[f"region/{item['slug']}"] not in nodes, item["slug"]
        assert not any(item["definition"].casefold() in str(node).casefold()
                       for node in nodes if isinstance(node, Literal)), "Company portfolio definition in the reference graph"


def test_region_migration_accounts_for_every_predecessor_row(protected_regions):
    company = {row["slug"] for row in protected_regions if row["scheme"] == "refining"}
    public = {row["slug"] for row in protected_regions if row["scheme"] == "market"}
    assert company == {"gulf-coast", "mid-continent", "west-coast"}
    assert public == {"usgc", "chicago", "group-3", "la", "pnw", "slc"}
    namespace = "https://w3id.org/mpc/ontology/modules/market-data/region/"
    mapped = [
        row for row in read_map(PROJECT / "migration/market-data-term-map.csv")
        if row["baseline_iri"].startswith(namespace)
    ]
    assert len(mapped) == len(company | public)
    rows = {row["baseline_iri"].removeprefix(namespace): row for row in mapped}
    assert rows.keys() == (company | public)
    graph = market_graph()
    for slug in company:
        assert rows[slug]["status"] == "excluded"
        assert not rows[slug]["new_iri"]
    for slug in public:
        iri = DS[f"region/{slug}"]
        assert rows[slug]["status"] == "modified"
        assert rows[slug]["new_iri"] == str(iri)
        assert (iri, SKOS.inScheme, DS.MarketRegions) in graph
        assert list(graph.objects(iri, DCTERMS.source))

    validate_no_company_portfolios(graph, [row for row in protected_regions if row["slug"] in company])


def test_region_migration_rejects_a_copied_company_portfolio_under_a_new_id(protected_regions):
    portfolios = [row for row in protected_regions if row["scheme"] == "refining"]
    graph = market_graph()
    graph.add((DS["region/copied"], SKOS.definition, Literal(portfolios[0]["definition"], lang="en")))
    with pytest.raises(AssertionError, match="Company portfolio definition"):
        validate_no_company_portfolios(graph, portfolios)


def test_new_market_locations_keep_delivery_basis_and_market_type():
    graph = market_graph()
    pnw, slc = (DS[f"region/{slug}"] for slug in ("pnw", "slc"))
    portland, seattle = (DS[f"region/{slug}"] for slug in ("opis-portland", "opis-seattle"))
    assert set(graph.subjects(SKOS.broader, pnw)) == {portland, seattle}
    assert "FOB Portland" in str(graph.value(portland, SKOS.definition))
    assert "gasoline and diesel" in str(graph.value(portland, SKOS.definition))
    assert "FOB Seattle" in str(graph.value(seattle, SKOS.definition))
    assert "diesel" not in str(graph.value(seattle, SKOS.definition))
    assert "rack" in str(graph.value(slc, SKOS.definition))
    for location in (pnw, portland, seattle, slc):
        assert (location, RDF.type, SKOS.Concept) in graph
        assert (location, SKOS.inScheme, DS.MarketRegions) in graph
        assert not list(graph.subjects(DS.region, location))
        assert (location, RDF.type, DS.MarketPrice) not in graph
        assert not list(graph.objects(location, OWL.sameAs))
        assert not list(graph.objects(location, SKOS.exactMatch))


def test_market_manifest_and_rack_source_describe_the_working_graph():
    graph = market_graph()
    assert json.loads(MODULE.with_name("manifest.json").read_text())["triples"] == len(graph)
    rack = URIRef("https://le.utah.gov/xcode/Title59/Chapter13/C59-13-S102_2026050620260506.pdf")
    assert (DS.MarketRegions, DCTERMS.source, rack) in graph
    assert (DS["region/slc"], DCTERMS.source, rack) in graph
    with (Path(__file__).with_name("sources.csv")).open(newline="") as stream:
        [row] = [item for item in csv.DictReader(stream) if item["url"] == str(rack)]
    assert row["tier"] == "1"


def test_mont_belvieu_propane_definitions_keep_the_published_locations_distinct():
    graph = market_graph()
    eia = DS["price/propane-mt-belvieu-eia-fob"]
    locations = {
        "non-tet": "enterprise-non-tet",
        "tet": "energy-transfer-tet",
        "other-non-tet": "targa-other-non-tet",
    }
    source = URIRef("https://www.opis.com/wp-content/uploads/2026/08/OPIS-North-America-NGL-Market-Methodology.pdf")
    for price, site in locations.items():
        definition = DS[f"price/propane-mt-belvieu-{price}"]
        location = DS[f"region/mont-belvieu-{site}"]
        assert (definition, RDF.type, DS.MarketPrice) in graph
        assert set(graph.objects(definition, DS.region)) == {location}
        assert (definition, DCTERMS.source, source) in graph
        assert set(graph.objects(definition, DS.priceBasis)) == {DS["price-basis/physical-cash-assessment"]}
        assert (location, SKOS.broader, DS["region/mont-belvieu"]) in graph
    assert set(graph.objects(eia, DS.region)) == {DS["region/mont-belvieu"]}
    assert (eia, RDF.type, DS.MarketPrice) in graph
    assert set(graph.objects(eia, DCTERMS.source)) == {
        URIRef("https://www.eia.gov/dnav/pet/hist/EER_EPLLPA_PF4_Y44MB_DPGD.htm")
    }
    assert set(graph.objects(eia, DS.priceBasis)) == {DS["price-basis/spot"]}


@pytest.mark.parametrize(("change", "member", "scheme"), [
    ("add", "price-basis/spot", "PriceBasis"),
    ("non-location", "region/mont-belvieu-enterprise-non-tet", "MarketRegions"),
    ("self-loop", "region/mont-belvieu-enterprise-non-tet", "MarketRegions"),
    ("cycle", "region/mont-belvieu", "MarketRegions"),
    ("both", "region/mont-belvieu-enterprise-non-tet", "MarketRegions"),
    ("neither", "region/mont-belvieu-enterprise-non-tet", "MarketRegions"),
    ("two schemes", "region/mont-belvieu-enterprise-non-tet", "MarketRegions"),
    ("missing inverse", "region/mont-belvieu", "MarketRegions"),
    ("two parents", "region/mont-belvieu-enterprise-non-tet", "MarketRegions"),
])
def test_pricing_location_hierarchy_rejects_bad_links(change, member, scheme):
    graph = market_graph()
    node, focus = DS[member], DS[scheme]
    mont_belvieu = DS["region/mont-belvieu"]
    enterprise = DS["region/mont-belvieu-enterprise-non-tet"]
    if change == "add":
        graph.add((node, SKOS.broader, mont_belvieu))
    elif change == "non-location":
        graph.set((node, SKOS.broader, DS["price-basis/spot"]))
    elif change == "self-loop":
        graph.set((node, SKOS.broader, node))
    elif change == "cycle":
        graph.remove((node, SKOS.topConceptOf, focus))
        graph.remove((focus, SKOS.hasTopConcept, node))
        graph.add((node, SKOS.broader, enterprise))
    elif change == "both":
        graph.add((node, SKOS.topConceptOf, focus))
        graph.add((focus, SKOS.hasTopConcept, node))
    elif change == "neither":
        graph.remove((node, SKOS.broader, None))
    elif change == "two schemes":
        graph.add((node, SKOS.inScheme, DS.PriceBasis))
    elif change == "missing inverse":
        graph.remove((focus, SKOS.hasTopConcept, node))
    else:
        graph.add((node, SKOS.broader, DS["region/chicago"]))
    conforms, results, _ = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert not conforms
    shape = URIRef("https://w3id.org/ds-bp/ontology/modules/market-data/shapes/PricingLocationHierarchy")
    assert any(
        (result, SH.focusNode, focus) in results
        and (result, SH.value, node) in results
        and (result, SH.sourceConstraintComponent, SH.SPARQLConstraintComponent) in results
        for result in results.subjects(SH.sourceShape, shape)
    )


@pytest.mark.parametrize(("price", "region"), [
    ("price/opis-chicago-comprehensive-cbob-cash", "opis-chicago-comprehensive"),
    ("price/opis-chicago-comprehensive-ulsd-cash", "opis-chicago-comprehensive"),
    ("price/opis-chicago-wolverine-cbob-cash", "opis-chicago-wolverine"),
    ("price/opis-chicago-wolverine-ulsd-cash", "opis-chicago-wolverine"),
    ("price/opis-group-3-ulsd-cash", "opis-group-3-central-oklahoma"),
    ("price/opis-group-3-suboctane-cash", "opis-group-3-central-oklahoma"),
    ("price/argus-usgc-waterborne-cbob-a-cash", "argus-usgc-waterborne"),
    ("price/argus-colonial-pasadena-cbob-a-cash", "argus-colonial-pasadena"),
])
def test_cash_assessments_keep_their_published_location(price, region):
    graph = market_graph()
    definition = DS[price]
    assert set(graph.objects(definition, DS.priceBasis)) == {DS["price-basis/physical-cash-assessment"]}
    assert set(graph.objects(definition, DS.region)) == {DS[f"region/{region}"]}
    assert (definition, RDF.type, DS.MarketPrice) in graph
    assert (definition, RDF.type, DS.SimplePriceDifferential) not in graph
    assert (definition, RDF.type, DS.Benchmark) not in graph
    assert not set(graph.objects(definition, DS.benchmarkKind))
    expected_measure = {DS["measure/DSBP-M-000030"]} if region == "opis-chicago-wolverine" else set()
    assert set(graph.objects(definition, DS.priceOf)) == expected_measure


def test_a_physical_cash_assessment_requires_a_location():
    graph = market_graph()
    definition = DS["price/opis-chicago-wolverine-cbob-cash"]
    graph.remove((definition, DS.region, None))
    conforms, results, _ = validate(graph, shacl_graph=Graph().parse(SHAPES), inference="none")
    assert not conforms
    shape = URIRef("https://w3id.org/ds-bp/ontology/modules/market-data/shapes/PhysicalPriceLocation")
    assert any((result, SH.focusNode, definition) in results
               and (result, SH.sourceConstraintComponent, SH.OrConstraintComponent) in results
               for result in results.subjects(SH.sourceShape, shape))


@pytest.mark.parametrize("product", ["normal-butane", "isobutane"])
def test_opis_enterprise_butane_assessments_are_separate_prices(product):
    graph = Graph().parse(MODULE)
    price = DS[f"price/opis-mont-belvieu-enterprise-{product}"]
    location = DS["region/mont-belvieu-enterprise-non-tet"]
    basis = DS["price-basis/physical-cash-assessment"]
    source = URIRef("https://www.opis.com/wp-content/uploads/2026/08/OPIS-North-America-NGL-Market-Methodology.pdf")
    assert set(graph.objects(price, RDF.type)) == {SKOS.Concept, DS.MarketPrice}
    assert set(graph.objects(price, DS.region)) == {location}
    assert set(graph.objects(price, DS.priceBasis)) == {basis}
    assert set(graph.objects(price, DCTERMS.source)) == {source}
    assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
    assert product.replace("-", " ") in str(graph.value(price, SKOS.definition, any=False))
    scope = str(graph.value(price, SKOS.scopeNote, any=False))
    assert "distinct from an aggregate assessment" in scope
    assert "delivery timing published for each observation" in scope
    for predicate in (DS.priceOf, DS.seriesOf, DS.benchmarkKind, SKOS.exactMatch):
        assert not list(graph.objects(price, predicate))
    migrations = read_map(PROJECT / "migration/market-data-term-map.csv")
    assert not any(row["new_iri"] == str(price) for row in migrations)


def predecessor_market_identity(table, row):
    old = "https://w3id.org/mpc/ontology/modules/market-data/"
    if table == "market-prices" and row["reuses"]:
        return old + "benchmark/" + row["reuses"], DS.Benchmark
    categories = {
        "benchmarks": ("benchmark", DS.Benchmark),
        "series": ("series", DS.BenchmarkSeries),
        "market-prices": ("price", DS.MarketPrice),
    }
    category, expected_type = categories[table]
    slug = row["slug"].removeprefix("price-") if category == "price" else row["slug"]
    return f"{old}{category}/{slug}", expected_type


def assert_reviewed_market_row(row, original_iri, expected_type, registered_urls, graph, migrated):
    assert row["scope"].strip()
    assert row["evidence_url"] in registered_urls
    links = tuple(map(URIRef, filter(None, row["reference_iris"].split(";"))))
    disposition = migrated.get(original_iri)
    if row["coverage"] == "unresolved":
        assert not links
        if disposition is not None:
            assert disposition["status"] == "excluded" and not disposition["new_iri"]
        return
    assert links and len(set(links)) == len(links)
    for link in links:
        assert (link, RDF.type, expected_type) in graph
        assert (link, RDF.type, SKOS.Concept) in graph
        assert (link, SKOS.inScheme, DS.Series) in graph
        assert any(str(source).startswith("https://") for source in graph.objects(link, DCTERMS.source))
    if disposition is not None:
        if disposition["status"] == "excluded":
            assert row["coverage"] == "public-analogue" and not disposition["new_iri"]
        else:
            assert disposition["status"] in {"retained", "relabeled", "modified"}
            assert disposition["new_iri"] in set(map(str, links))
    if row["coverage"] == "public-identity":
        assert disposition is not None and len(links) == 1
        assert (links[0], DCTERMS.source, URIRef(row["evidence_url"])) in graph


def test_a_predecessor_price_reusing_a_benchmark_keeps_that_identity():
    row = {"slug": "la-carbob", "reuses": "la-carbob"}
    uri, kind = predecessor_market_identity("market-prices", row)
    assert uri == "https://w3id.org/mpc/ontology/modules/market-data/benchmark/la-carbob"
    assert kind == DS.Benchmark


def test_reviewed_market_row_rejects_unlogged_evidence_and_conflicting_map():
    graph = Graph().parse(MODULE)
    source = "https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp"
    target = DS["price/california-lcfs-credit"]
    old = "https://example.org/baseline-price"
    row = {"scope": "Compare the published market price.", "evidence_url": source,
           "reference_iris": str(target), "coverage": "public-analogue"}
    assert_reviewed_market_row(row, old, DS.MarketPrice, {source}, graph, {})
    excluded = {old: {"status": "excluded", "new_iri": ""}}
    unresolved = dict(row, reference_iris="", coverage="unresolved")
    assert_reviewed_market_row(row, old, DS.MarketPrice, {source}, graph, excluded)
    assert_reviewed_market_row(unresolved, old, DS.MarketPrice, {source}, graph, excluded)
    with pytest.raises(AssertionError):
        assert_reviewed_market_row(dict(row, coverage="public-identity"), old, DS.MarketPrice,
                                   {source}, graph, excluded)
    with pytest.raises(AssertionError):
        assert_reviewed_market_row(unresolved, old, DS.MarketPrice, {source}, graph,
                                   {old: {"status": "modified", "new_iri": str(target)}})
    with pytest.raises(AssertionError):
        assert_reviewed_market_row(dict(row, evidence_url=""), old, DS.MarketPrice, {source}, graph, {})
    with pytest.raises(AssertionError):
        assert_reviewed_market_row(
            row, old, DS.MarketPrice, {source}, graph, {old: {"status": "excluded", "new_iri": str(target)}},
        )
    graph.remove((target, RDF.type, SKOS.Concept))
    with pytest.raises(AssertionError):
        assert_reviewed_market_row(row, old, DS.MarketPrice, {source}, graph, {})


def test_predecessor_table_review_names_frozen_rows_and_current_public_targets():
    prefix = "business_architecture/ontology/market-data/"
    baseline = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
    sizes = {"benchmarks": 24, "series": 15, "market-prices": 44}
    original = {}
    for table, expected in sizes.items():
        content = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"{baseline}:{prefix}{table}.csv"],
            cwd=PROJECT.parent, text=True, encoding="utf-8",
        )
        frozen = list(csv.DictReader(content.splitlines()))
        keys = {(table, row["slug"]): row for row in frozen}
        assert len(keys) == len(frozen) == expected
        original.update(keys)
    with Path(__file__).with_name("predecessor-table-review.csv").open(newline="", encoding="utf-8") as stream:
        reviewed = list(csv.DictReader(stream))
    keys = {(row["table"], row["slug"]) for row in reviewed}
    assert len(keys) == len(reviewed) == 13
    assert keys <= original.keys()
    assert len(original.keys() - keys) == 70
    assert Counter(row["coverage"] for row in reviewed) == {
        "public-identity": 4, "public-analogue": 8, "unresolved": 1,
    }

    graph = Graph().parse(MODULE)
    migrated = {row["baseline_iri"]: row for row in read_map(PROJECT / "migration/market-data-term-map.csv")}
    with (PROJECT / "registers/sources.csv").open(newline="", encoding="utf-8") as stream:
        registered_urls = {row["address"] for row in csv.DictReader(stream)
                           if row["address"].startswith("https://") and not row["flag"]}
    for row in reviewed:
        table = row["table"]
        uri, kind = predecessor_market_identity(table, original[(table, row["slug"])])
        assert_reviewed_market_row(row, uri, kind, registered_urls, graph, migrated)
