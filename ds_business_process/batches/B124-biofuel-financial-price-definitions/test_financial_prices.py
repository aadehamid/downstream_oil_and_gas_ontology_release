"""Check the exchange spread and its migration boundary."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SH, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions, module_moved, read_map

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MARKET = PROJECT / "ontology/market-data"
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SHP = Namespace("https://w3id.org/ds-bp/ontology/modules/market-data/shapes/")
SPREAD = DS["price/nymex-soybean-oil-ulsd-spread-settlement"]
SOY = DS["price/cbot-sbo"]
ULSD = DS["benchmark/nymex-ny-harbor-ulsd"]
QUESTION = "q84-soybean-oil-ulsd-futures"


@pytest.fixture()
def market():
    return Graph().parse(MARKET / "market-data.ttl")


def replay(graph):
    return competency_questions(
        graph, PROJECT / "regression/queries", PROJECT / "regression/answers", [QUESTION],
    )


def test_the_financial_spread_has_the_two_exchange_inputs(market):
    assert set(market.objects(SPREAD, DS.spreadInputPrice)) == {SOY, ULSD}
    assert set(market.objects(SPREAD, RDF.type)) == {SKOS.Concept, DS.PriceSpread}
    assert not list(market.objects(SPREAD, DS.priceBasis))
    assert (DS["price/nymex-ny-harbor-ulsd-futures-settlement"], None, None) not in market
    assert "U.S. cents per pound" in str(market.value(SOY, SKOS.definition, any=False))
    assert "U.S. dollars and cents per gallon" in str(market.value(ULSD, SKOS.definition, any=False))
    assert (SPREAD, OWL.sameAs, None) not in market
    assert (None, OWL.sameAs, SPREAD) not in market
    assert replay(market) == []
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, _, report = validate(market, shacl_graph=shapes)
    assert conforms, report


@pytest.mark.parametrize("defect", ("wrong reference", "wrong direction", "lost multiplier", "wrong rule"))
def test_replay_rejects_drift_in_the_floating_price(market, defect):
    if defect == "wrong reference":
        market.remove((SPREAD, DS.spreadInputPrice, ULSD))
        market.add((SPREAD, DS.spreadInputPrice, DS["price/nyh-ulsd"]))
    elif defect == "wrong rule":
        rule = URIRef("https://www.cmegroup.com/rulebook/NYMEX/1a/150.pdf")
        market.remove((ULSD, DCTERMS.source, rule))
    else:
        original = str(market.value(SPREAD, SKOS.definition, any=False))
        wrong = original.replace("subtract", "add") if defect == "wrong direction" else original.replace("0.075", "0.75")
        market.set((SPREAD, SKOS.definition, Literal(wrong, lang="en")))
    assert any("q84-soybean-oil-ulsd-futures.rq" in problem for problem in replay(market))


def validation_report(graph):
    shapes = Graph().parse(MARKET / "market-data-shapes.ttl")
    conforms, report, _ = validate(graph, shacl_graph=shapes)
    assert not conforms
    return report


def has_violation(report, focus, constraint, *, shape=None, path=None, message=None):
    return any(
        (result, SH.sourceConstraintComponent, constraint) in report
        and (result, SH.resultSeverity, SH.Violation) in report
        and (shape is None or (result, SH.sourceShape, shape) in report)
        and (path is None or (result, SH.resultPath, path) in report)
        and (message is None or (result, SH.resultMessage, Literal(message)) in report)
        for result in report.subjects(SH.focusNode, focus)
    )


@pytest.mark.parametrize(("wrong_input", "constraint"), [
    (Literal("NY Harbor ULSD"), SH.NodeKindConstraintComponent),
    (DS.Series, SH.ClassConstraintComponent),
])
def test_input_requires_a_named_market_price_definition(market, wrong_input, constraint):
    market.add((SPREAD, DS.spreadInputPrice, wrong_input))
    assert has_violation(validation_report(market), SPREAD, constraint,
                         shape=SHP.SpreadInputPrice, path=DS.spreadInputPrice)


@pytest.mark.parametrize("indirect", (False, True))
def test_spread_input_prices_reject_cycles(market, indirect):
    if indirect:
        nested = URIRef("https://example.org/nested-spread")
        for predicate, value in list(market.predicate_objects(SPREAD)):
            market.add((nested, predicate, value))
        market.set((nested, SKOS.notation, Literal("nested-spread")))
        market.add((nested, DS.spreadInputPrice, SPREAD))
        market.add((SPREAD, DS.spreadInputPrice, nested))
    else:
        market.add((SPREAD, DS.spreadInputPrice, SPREAD))
    assert has_violation(validation_report(market), SPREAD, SH.SPARQLConstraintComponent,
                         shape=SHP.PublishedSpreadInputs, message="Spread input prices must not form a cycle.")


def test_a_published_spread_needs_multiple_price_definitions(market):
    market.remove((SPREAD, DS.spreadInputPrice, ULSD))
    assert has_violation(validation_report(market), SPREAD, SH.MinCountConstraintComponent,
                         shape=SHP.SpreadInputCount, path=DS.spreadInputPrice)


def test_a_market_price_cannot_use_the_spread_input_links(market):
    market.add((SOY, DS.spreadInputPrice, SPREAD))
    market.add((SOY, DS.spreadInputPrice, ULSD))
    assert has_violation(validation_report(market), SOY, SH.ClassConstraintComponent,
                         shape=SHP.PublishedSpreadInputs)


def test_a_spread_cannot_carry_an_input_quote_basis(market):
    market.add((SPREAD, DS.priceBasis, DS["price-basis/futures-settlement"]))
    assert has_violation(validation_report(market), SPREAD, SH.MaxCountConstraintComponent,
                         shape=SHP.NoSpreadPriceBasis, path=DS.priceBasis)


def test_a_spread_definition_is_required(market):
    market.remove((SPREAD, SKOS.definition, None))
    assert has_violation(validation_report(market), SPREAD, SH.MinCountConstraintComponent,
                         path=SKOS.definition)


def test_named_spread_cannot_lose_all_links_in_the_competency_replay(market):
    market.remove((SPREAD, DS.spreadInputPrice, None))
    assert any("2 missing, 0 not expected" in problem for problem in replay(market))


@pytest.fixture(scope="module")
def predecessor():
    helper = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = helper["REPO"], helper["BASELINE"]
    table = helper["committed_blob"](
        repo, commit, "business_architecture/ontology/market-data/market-prices.csv",
    ).decode()
    ttl = helper["committed_blob"](
        repo, commit, "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl",
    )
    return list(csv.DictReader(table.splitlines(keepends=True))), Graph().parse(data=ttl, format="turtle")


@pytest.fixture()
def trace():
    with (HERE / "financial-price-trace.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == [
            "source_row", "row_sha256", "disposition", "target", "public_source", "binding_scope",
        ]
        rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


def assert_price_trace(predecessor, trace, ledger, market):
    table, original = predecessor
    source = Graph()
    selected = []
    seen = {row["baseline_iri"]: row for row in ledger}
    assert len(seen) == len(ledger)
    assert [int(row["source_row"]) for row in trace] == [34, 38, 41, 42]
    with (PROJECT / "registers/sources.csv").open(encoding="utf-8", newline="") as handle:
        registered = {row["address"] for row in csv.DictReader(handle)}
    for record in trace:
        ordinal = int(record["source_row"])
        row = table[ordinal - 1]
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        assert record["row_sha256"] == sha256(payload).hexdigest()
        old = OLD[f"price/{row['slug'].removeprefix('price-')}"]
        ruling = seen[str(old)]
        assert ruling["status"] == record["disposition"] == ("modified" if ordinal == 41 else "excluded")
        assert ruling["new_iri"] == record["target"] == (str(SOY) if ordinal == 41 else "")
        assert ruling["note"] == record["binding_scope"] + " DSBP-DEC-0250."
        if record["public_source"]:
            assert record["public_source"] in registered
        if ordinal == 41:
            assert (SOY, DCTERMS.source, URIRef(record["public_source"])) in market
        for triple in original.triples((old, None, None)):
            source.add(triple)
        selected.append(ruling)
    assert module_moved(source, selected, market, [], OLD) == []


@pytest.mark.parametrize("defect", (None, "misclassified HOBO", "wrong digest"))
def test_four_predecessor_financial_terms_have_scoped_dispositions(predecessor, trace, market, defect):
    ledger = read_map(PROJECT / "migration/market-data-term-map.csv")
    if defect is None:
        assert_price_trace(predecessor, trace, ledger, market)
        return
    if defect == "misclassified HOBO":
        row = next(row for row in ledger if row["baseline_iri"] == str(OLD["price/hobo"]))
        row["new_iri"] = str(SPREAD)
    else:
        trace[0]["row_sha256"] = "0" * 64
    with pytest.raises(AssertionError):
        assert_price_trace(predecessor, trace, ledger, market)
