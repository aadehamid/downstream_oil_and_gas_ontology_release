"""Tests for batch B33, the market-data module brought across through new-module.md, written before the module was
built (validation first, DSBP-DEC-0011).

The tests M-1 to M-8 come from the module research (`research/modules/market-data.md`, section 6), M-9 and M-10 from
the wave-1 hand-back (`wave1/market-vs/HANDBACK.md`); each is shown failing on a broken copy.

* M-1 the map is complete: one row, one status, for each of the baseline's terms and source records.
* M-2 no company term (V5's screen), no old namespace, and no internal price ID or column property in the module.
* M-3 no literal matches a licensed price-reporter assessment code (seven capital letters and digits).
* M-4 the NoPrices shape keeps its message word for word and rejects a price value on a benchmark or a spread.
* M-5 a crack spread has legs or blends, exactly one; the legs-unstated flag is gone.
* M-6 every concept and term the module defines cites a complete public source with a recorded quotation.
* M-7 the leg structure that `integration` reads stays (`leg`, `barrels`, `region` and the NYMEX 3:2:1); the links to
  the kpi module's measures are owed, not invented.
* M-8 definitions only, never prices: the example observation carries the fields of question 67 and no price.
* M-9 no two spreads share the same legs and ratios.
* M-10 every benchmark and every commodity price has exactly one price basis; every spot price one pricing location.
* Held prices are excluded with a "held" note, a reason and the way back; the module passes checks V1 to V9; no
  term is declared both here and in the core or the lane module; the records state the figures computed from the
  data; the written files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050), and scripts/check.sh
  runs this test.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import BNode, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b33_build_candidate", HERE / "build_candidate.py")
b33 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b33)

SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
N = rdflib.Namespace(d.DSBP)
OLD_NS = d.module_namespace("market-data")
MODULE_DIR = DSBP_ROOT / "ontology" / "market-data"
MIGRATION = DSBP_ROOT / "migration"
NO_PRICES_MESSAGE = "A series or benchmark carries its definition, never a price."
LICENSED_CODE = re.compile(r"\b(?=[A-Z0-9]{7}\b)(?=[A-Z0-9]*\d)[A-Z]{4,6}\d{1,3}\b")
CREDITS = {"price/biodiesel-d4-rin", "price/ethanol-d6-rin", "price/california-lcfs-credit",
           "price/oregon-cfp-credit"}
# Every held term, listed here apart from the script (review round 1, smaller finding 10).
HELD = {"benchmark/ans", "benchmark/chicago-cbob", "benchmark/chicago-ulsd", "benchmark/meh",
        "benchmark/la-carbob", "benchmark/la-carb-diesel", "benchmark-kind/compliance-cost", "blendOf",
        "price/butane-mt-belvieu-non-tet", "price/cbot-sbo", "price/chi-biodiesel", "price/chi-cbob-wolvy",
        "price/chi-ethanol", "price/chi-ulsd-wolvy", "price/group-cbob", "price/group-ulsd", "price/hobo",
        "price/nyh-cbob", "price/pnw-suboctane", "price/pnw-ulsd", "price/rvo", "price/sf-carb-no-2",
        "price/sf-carbob", "price/slc-cbob", "price/slc-ulsd", "region/chicago", "region/group-3", "region/pnw",
        "region/slc"}
NYMEX_321 = N["series/crack-nymex-3-2-1"]


def T(path: str) -> URIRef:
    return N[path]


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["market-data"])


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def outputs():
    return b33.build()


def parse(text: str) -> rdflib.Graph:
    g = rdflib.Graph()
    g.parse(data=text, format="turtle")
    return g


@pytest.fixture(scope="module")
def module(outputs):
    return parse(outputs["module"])


@pytest.fixture(scope="module")
def shapes(outputs):
    return parse(outputs["shapes"])


@pytest.fixture(scope="module")
def example(outputs):
    return parse(outputs["example"])


@pytest.fixture(scope="module")
def map_rows(outputs):
    return list(csv.DictReader(outputs["map"].splitlines()))


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def shacl(data: rdflib.Graph, shapes: rdflib.Graph) -> tuple[bool, list[str]]:
    import pyshacl
    ok, report, _ = pyshacl.validate(data, shacl_graph=shapes, inference="none")
    return ok, sorted(str(report.value(r, SH.resultMessage)) for r in report.subjects(RDF.type, SH.ValidationResult))


# M-1: the map is complete -------------------------------------------------------------------------------------------

def m1(rows: list[dict], baseline: rdflib.Graph) -> list[str]:
    want = {str(t) for t in d.module_terms(baseline, OLD_NS)} | {str(s) for s in d.source_records(baseline)}
    got = [r["baseline_iri"] for r in rows]
    fails = [f"no row for {x}" for x in sorted(want - set(got))]
    fails += [f"two rows for {x}" for x in sorted({x for x in got if got.count(x) > 1})]
    fails += [f"bad status {r['status']}" for r in rows if r["status"] not in {"retained", "modified", "excluded"}]
    return fails


def test_m1_one_row_and_status_for_each_term_and_source(map_rows, baseline):
    assert m1(map_rows, baseline) == []
    assert len(d.module_terms(baseline, OLD_NS)) == 152 and len(d.source_records(baseline)) == 5


def test_m1_fails_on_a_copy_with_a_row_dropped(map_rows, baseline):
    assert m1(map_rows[1:], baseline) == [f"no row for {map_rows[0]['baseline_iri']}"]


# M-2: no company term, old namespace or internal ID -----------------------------------------------------------------

def m2(module: rdflib.Graph) -> list[str]:
    fails = [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    fails += [f"internal property {p}" for p in set(module.predicates())
              if d.local_id(str(p)) in b33.PLATFORM_PROPERTIES]
    fails += [str(s) for s in set(module.subjects()) if isinstance(s, URIRef) and re.search(r"/mpr-\d", str(s))]
    return fails + d.company_neutral(module)


def test_m2_no_company_term_old_namespace_or_internal_id(module, outputs):
    assert m2(module) == []
    for key in ("shapes", "manifest", "changelog", "example"):
        assert "w3id.org/mpc" not in outputs[key]


def test_m2_fails_on_a_copy_with_an_internal_price_id(module):
    bad = copy(module)
    bad.add((T("benchmark/wti"), N.priceMasterId, Literal("747")))
    bad.add((T("price/mpr-747"), RDF.type, N.MarketPrice))
    assert len(m2(bad)) >= 2


# M-3: no licensed assessment code -----------------------------------------------------------------------------------

def m3(texts: list[str]) -> list[str]:
    return [m for t in texts for m in LICENSED_CODE.findall(t)]


def test_m3_no_licensed_assessment_code(module, outputs):
    texts = [str(o) for o in module.objects() if isinstance(o, Literal)] + [outputs["example"]]
    assert m3(texts) == []


def test_m3_fails_on_a_copy_with_a_code():
    assert m3(["Platts code PCAAS00 for Dated Brent"]) == ["PCAAS00"]


# M-4: the NoPrices shape ---------------------------------------------------------------------------------------------

def test_m4_the_no_prices_message_is_word_for_word(shapes):
    assert [str(m) for m in shapes.objects(b33.SHP.NoPrices, SH.message)] == [NO_PRICES_MESSAGE]


def test_m4_the_shapes_conform_and_reject_a_price_value(module, core, shapes):
    assert shacl(module + core, shapes) == (True, [])
    bad = copy(module)
    bad.add((T("benchmark/wti"), RDF.value, Literal("75.2", datatype=XSD.decimal)))
    bad.add((NYMEX_321, RDF.value, Literal("21.4", datatype=XSD.decimal)))
    ok, messages = shacl(bad + core, shapes)
    assert not ok and messages.count(NO_PRICES_MESSAGE) >= 2


def test_m4_the_no_prices_shape_covers_the_new_spread_classes(module, core, shapes):
    """Review round 1, B5: a priced crude differential or price spread fails."""
    bad = copy(module)
    for i, cls in enumerate((N.CrudeDifferential, N.PriceSpread)):
        x = T(f"series/priced-{i}")
        bad.add((x, RDF.type, cls))
        bad.add((x, RDF.value, Literal("3.2", datatype=XSD.decimal)))
    ok, messages = shacl(bad + core, shapes)
    assert not ok and messages.count(NO_PRICES_MESSAGE) == 2


# M-5: spread structure ----------------------------------------------------------------------------------------------

def test_m5_a_spread_states_its_legs_and_no_flag_or_blend_is_left(module, core, shapes):
    for p in (N.legsUnstated, N.blendOf):
        assert (None, p, None) not in module and (p, None, None) not in module
    bad = copy(module)
    bad.remove((NYMEX_321, N.leg, None))
    ok, messages = shacl(bad + core, shapes)
    assert not ok and "A crack spread states its legs." in messages


# M-6: public sources and quotations --------------------------------------------------------------------------------

def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def register_urls() -> dict[str, str]:
    urls = {r["key"]: r["url"] for r in read_csv(HERE / "sources.csv")}
    for r in read_csv(DSBP_ROOT / "registers" / "sources.csv"):
        urls.setdefault(r["key"], r["address"])
    return urls


# The fields of question 67 rest on DSBP-DEC-0057's decided record of the IOSCO principles and three agencies'
# methodologies (read 2026-11-29); its row states what each source asks, not a quotation, and the PDFs did not open
# on 2026-12-02, so these terms are checked against that record instead of quotes.csv.
CARRIED_FROM_0057 = {"MarketObservation", "observationOf", "assessedFor", "deliveryPeriod", "priceUnit",
                     "methodologyVersion"}
IOSCO = "https://www.iosco.org/library/pubdocs/pdf/IOSCOPD391.pdf"


def test_the_fields_of_question_67_rest_on_a_decided_record():
    text = row("DSBP-DEC-0057")
    assert IOSCO in text and "Decided" in text
    for field in ("delivery period", "unit and currency", "methodology version"):
        assert field in text


def defined(module: rdflib.Graph) -> list[URIRef]:
    return sorted(s for s in set(module.subjects(SKOS.definition, None)) if isinstance(s, URIRef)
                  and str(s).startswith(d.DSBP))


def keyed_quotes() -> dict[str, set[str]]:
    """The source addresses whose recorded passage supports each term, by the term's local path (`terms` column)."""
    urls, out = register_urls(), {}
    for r in read_csv(HERE / "quotes.csv"):
        for path in filter(None, r["terms"].split(";")):
            out.setdefault(path, set()).add(urls[r["source"]])
    return out


def m6(module: rdflib.Graph) -> list[str]:
    """Each defined term cites a complete public source; each source it cites has a passage keyed to that term, and
    it has at least one (review round 1, B3); the fields of question 67 cite the IOSCO principles instead."""
    fails, keyed = [], keyed_quotes()
    for s in defined(module):
        path = str(s)[len(d.DSBP):]
        cited = {str(c) for c in module.objects(s, DCTERMS.source)}
        if not [c for c in cited if not d._public(module, URIRef(c))]:
            fails.append(f"{path} cites no complete public source")
        if path in CARRIED_FROM_0057:
            if IOSCO not in cited:
                fails.append(f"{path} does not cite the IOSCO principles DSBP-DEC-0057 rests on")
            continue
        if not keyed.get(path):
            fails.append(f"{path} has no passage keyed to it")
        fails += [f"{path} cites {c} with no passage keyed to it" for c in sorted(cited - keyed.get(path, set()))]
        fails += [f"{path} cites the internal source {c}" for c in sorted(cited)
                  if c.startswith(d.OLD_SOURCE) or d.INTERNAL_IRI.search(c)]
    return fails


def test_m6_each_defined_term_cites_a_public_source_with_a_quotation(module):
    assert m6(module) == []


def test_m6_fails_on_a_copy_without_sources(module):
    bad = copy(module)
    bad.remove((T("benchmark/wti"), DCTERMS.source, None))
    assert m6(bad) == ["benchmark/wti cites no complete public source"]


def test_m6_fails_on_a_copy_citing_a_source_with_no_passage_for_the_term(module):
    bad = copy(module)
    cme = URIRef(register_urls()["cme-trading-crack-spreads-2024"])
    bad.add((T("price/usgc-jet"), DCTERMS.source, cme))
    assert m6(bad) == [f"price/usgc-jet cites {cme} with no passage keyed to it"]


def test_m6_each_keyed_term_exists_and_each_keyed_passage_is_on_its_term(module):
    terms = {str(s)[len(d.DSBP):] for s in defined(module)}
    for path, urls in keyed_quotes().items():
        assert path in terms, path
        assert urls <= {str(c) for c in module.objects(T(path), DCTERMS.source)}, path


def test_each_quotation_is_read_on_a_date_and_names_a_listed_source():
    urls = register_urls()
    for r in read_csv(HERE / "quotes.csv"):
        assert r["quote"].strip() and r["source"] in urls, r
        assert re.search(r"Read on 2026-1[12]-\d\d", r["how_read"]), r
        assert not r["quote"].startswith(("Rack sales:", "Price Quotation", "Currency:")), r


# M-7: what dependents read ------------------------------------------------------------------------------------------

def m7(module: rdflib.Graph) -> list[str]:
    fails = [f"{p} missing" for p in ("leg", "barrels", "region", "benchmark", "priceOf", "seriesOf")
             if (N[p], RDF.type, None) not in module]
    legs = list(module.objects(NYMEX_321, N.leg))
    if len(legs) != 3:
        fails.append(f"the NYMEX 3:2:1 has {len(legs)} legs")
    return fails


def test_m7_the_leg_structure_stays(module):
    assert m7(module) == []
    ratio = sorted((d.local_id(str(module.value(leg, N.benchmark))), int(module.value(leg, N.barrels)))
                   for leg in module.objects(NYMEX_321, N.leg))
    assert ratio == [("nymex-ny-harbor-ulsd", 1), ("nymex-rbob", 2), ("nymex-wti", 3)]


def test_m7_fails_on_a_copy_without_the_nymex_spread(module):
    bad = copy(module)
    bad.remove((NYMEX_321, None, None))
    assert m7(bad) == ["the NYMEX 3:2:1 has 0 legs"]


def test_m7_the_measure_links_are_owed_not_invented(module):
    assert not list(module.subject_objects(N.priceOf)) and not list(module.subject_objects(N.seriesOf))
    for p in (N.priceOf, N.seriesOf):
        assert module.value(p, RDFS.range) is None and "owed" in str(module.value(p, SKOS.scopeNote))


# M-8: definitions only, never prices ----------------------------------------------------------------------------------

def test_m8_the_example_observation_conforms_and_holds_no_price(module, core, shapes, example):
    assert shacl(module + core + example, shapes) == (True, [])
    obs = list(example.subjects(RDF.type, N.MarketObservation))
    assert len(obs) == 1 and (None, RDF.value, None) not in example
    bad = copy(example)
    bad.add((obs[0], RDF.value, Literal("63.1", datatype=XSD.decimal)))
    ok, _ = shacl(module + core + bad, shapes)
    assert not ok


def test_m8_an_observation_may_be_of_a_spread_and_needs_no_delivery_period(module, core, shapes, example):
    """Review round 1, B6 and smaller finding 6: a spread can be observed, and a credit price has no delivery period."""
    obs = next(example.subjects(RDF.type, N.MarketObservation))
    of_spread = copy(example)
    of_spread.set((obs, N.observationOf, NYMEX_321))
    of_spread.remove((obs, N.deliveryPeriod, None))
    assert shacl(module + core + of_spread, shapes) == (True, [])
    of_leg = copy(example)
    of_leg.set((obs, N.observationOf, next(module.objects(NYMEX_321, N.leg))))
    assert not shacl(module + core + of_leg, shapes)[0]


# M-9: no duplicate spreads -------------------------------------------------------------------------------------------

def m9(module: rdflib.Graph) -> list[str]:
    seen, fails = {}, []
    for s in sorted(set(module.subjects(RDF.type, N.BenchmarkSeries))):
        key = frozenset((module.value(leg, N.benchmark), str(module.value(leg, N.barrels)))
                        for leg in module.objects(s, N.leg))
        if key and key in seen:
            fails.append(f"{d.local_id(str(s))} has the legs of {d.local_id(str(seen[key]))}")
        seen.setdefault(key, s)
    return fails


def test_m9_no_two_spreads_share_legs_and_ratios(module):
    assert m9(module) == []


def test_m9_fails_on_a_copy_with_a_cloned_spread(module):
    bad = copy(module)
    clone = T("series/clone")
    bad.add((clone, RDF.type, N.BenchmarkSeries))
    for leg in module.objects(NYMEX_321, N.leg):
        bad.add((clone, N.leg, leg))
    assert m9(bad) == ["crack-nymex-3-2-1 has the legs of clone"]


# M-10: price basis and location --------------------------------------------------------------------------------------

def m10(module: rdflib.Graph) -> list[str]:
    fails = []
    prices = set(module.subjects(RDF.type, N.Benchmark)) | set(module.subjects(RDF.type, N.MarketPrice))
    for s in sorted(prices):
        path = str(s)[len(d.DSBP):]
        bases = list(module.objects(s, N.priceBasis))
        if path in CREDITS:
            continue
        if len(bases) != 1:
            fails.append(f"{path} has {len(bases)} price bases")
        if bases == [T("price-basis/spot")] and len(list(module.objects(s, N.region))) != 1:
            fails.append(f"{path} is a spot price without one pricing location")
    return fails


def test_m10_one_basis_and_one_spot_location(module, core, shapes):
    assert m10(module) == []
    # Review round 1, B8: a futures price names its contract, not a location.
    futures = set(module.subjects(N.priceBasis, T("price-basis/futures-settlement")))
    assert len(futures) == 4 and not [f for f in futures if (f, N.region, None) in module]


def test_m10_the_shapes_reject_a_location_on_a_futures_price(module, core, shapes):
    """Review round 2, smaller finding 4: the rule is held by a shape, not only by this test."""
    bad = copy(module)
    bad.add((T("benchmark/nymex-wti"), N.region, T("region/cushing")))
    ok, messages = shacl(bad + core, shapes)
    assert not ok and "A futures price names its contract, not a pricing location." in messages
    for path in CREDITS:
        assert (T(path), RDF.type, N.MarketPrice) in module


def test_m10_fails_on_a_copy_with_a_basis_and_a_location_dropped(module, core, shapes):
    bad = copy(module)
    bad.remove((T("benchmark/usgc-cbob"), N.priceBasis, None))
    bad.remove((T("price/nyh-ulsd"), N.region, None))
    assert m10(bad) == ["benchmark/usgc-cbob has 0 price bases", "price/nyh-ulsd is a spot price without one pricing "
                                                                   "location"]
    ok, messages = shacl(bad + core, shapes)
    assert not ok and "A spot price names exactly one pricing location." in messages


# Held prices ----------------------------------------------------------------------------------------------------------

def test_held_prices_are_excluded_with_a_reason_and_a_way_back(map_rows, module):
    rows = {r["baseline_iri"][len(str(OLD_NS)):]: r for r in map_rows}
    held = {p for p, r in rows.items() if r["note"].startswith("held:")}
    assert held == HELD
    for p in held:
        assert rows[p]["status"] == "excluded" and not rows[p]["new_iri"]
        assert "tier-1 source or a third company" in rows[p]["note"] and (T(p), None, None) not in module


def test_successors_carry_public_names(map_rows, module):
    rows = {r["baseline_iri"][len(str(OLD_NS)):]: r for r in map_rows}
    for old, new in b33.SUCCESSORS.items():
        assert rows[old]["status"] == "excluded" and f"dsbp:{new}" in rows[old]["note"]
        assert (T(new), SKOS.definition, None) in module


# Naming: one name, one meaning -------------------------------------------------------------------------------------

DECLARING = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, SKOS.ConceptScheme, SKOS.Concept)


def declared(g: rdflib.Graph) -> set[URIRef]:
    return {s for t in DECLARING for s in g.subjects(RDF.type, t) if isinstance(s, URIRef)}


def duplicates(*graphs: rdflib.Graph) -> set[URIRef]:
    seen, dup = set(), set()
    for g in graphs:
        names = declared(g)
        dup |= seen & names
        seen |= names
    return dup


def test_no_term_is_declared_here_and_in_the_core_or_the_lane_module(module, core):
    lane = d.load(DSBP_ROOT / "ontology" / "lane" / "lane.ttl")
    assert duplicates(core, lane, module) == set()
    labels = {}
    for s in declared(module):
        for lab in module.objects(s, SKOS.prefLabel):
            labels.setdefault(str(lab).lower(), []).append(s)
    assert {k: v for k, v in labels.items() if len(v) > 1} == {}


def test_the_naming_test_fails_on_a_copy_declaring_a_core_term(module, core):
    term = next(iter(declared(core)))
    bad = copy(module)
    bad.add((term, RDF.type, SKOS.Concept))
    assert duplicates(core, bad) == {term}


# Checks V1 to V9 ----------------------------------------------------------------------------------------------------

def java_works() -> bool:
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def module_args() -> list[str]:
    return ["--module", "market-data", "--candidate", str(MODULE_DIR / "market-data.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"), "--term-map", str(MIGRATION / "market-data-term-map.csv"),
            "--approved", str(MIGRATION / "market-data-approved.txt"),
            "--shapes", str(MODULE_DIR / "market-data-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers")]


def test_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


@pytest.mark.parametrize("name", [q for qs in b33.QUERIES.values() for q in qs])
def test_each_query_returns_its_pinned_answer(module, core, example, name):
    query = (DSBP_ROOT / "regression" / "queries" / f"{name}.rq").read_text(encoding="utf-8")
    want = read_csv(DSBP_ROOT / "regression" / "answers" / f"{name}.csv")
    got = (module + core + example).query(query)
    cols = list(want[0])
    rows = sorted(tuple("" if r[c] is None else str(r[c]) for c in cols) for r in got)
    assert rows == sorted(tuple(w[c] for c in cols) for w in want) and rows


def test_the_manifest_names_its_questions_and_owed_links(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b33.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["ontology_iri_status"].startswith("provisional")
    assert set(m["files"]) == {"market-data.ttl", "market-data-shapes.ttl"}
    assert m["decisions"] == [b33.DECISION]
    assert m["questions"] == b33.QUERIES
    assert "priceOf" in m["owed"]["kpi"] and "seriesOf" in m["owed"]["kpi"]


def test_the_change_log_names_its_predecessor_and_the_map(outputs):
    first = outputs["changelog"].split("\n# ", 1)[-1].splitlines()
    text = outputs["changelog"]
    assert "release 1.1.0" in text and "`ds_business_process/migration/market-data-term-map.csv`" in text
    assert first


# The files map -------------------------------------------------------------------------------------------------------

DRAFT_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis", "company_terms", "env_names",
                 "old_ns_iris", "credential_like"]


def test_the_files_map_holds_the_module_files_of_the_baseline(outputs):
    assert outputs["files"].splitlines()[0].split(",") == DRAFT_COLUMNS
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    for r in rows:
        assert (REPO / r["path"]).is_file(), r["path"]
        assert r["disposition"] in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}, r
        assert "pending" not in r["basis"]
        if r["basis"].endswith("(built by batch B33)"):
            assert (REPO / r["target_path"]).is_file(), r["target_path"]
    history = [r for r in rows if "/previous/" in r["path"] or r["path"].endswith("releases/market-data/CHANGELOG.md")]
    assert history and all(r["basis"].startswith("HC-3 (owner") for r in history)


# The record: every figure computed from the data ------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (DSBP_ROOT / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


@pytest.fixture(scope="module")
def counts(map_rows, baseline, outputs, module):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    status = [r["status"] for r in map_rows]
    term_iris = {str(t) for t in d.module_terms(baseline, OLD_NS)}
    split = {f"{st}_terms": sum(r["status"] == st and r["baseline_iri"] in term_iris for r in map_rows)
             for st in ("retained", "modified", "excluded")}
    return {**split, "terms": len(d.module_terms(baseline, OLD_NS)), "rows": len(map_rows),
            "retained": status.count("retained"), "modified": status.count("modified"),
            "excluded": status.count("excluded"),
            "held": sum(r["note"].startswith("held:") for r in map_rows),
            "new": len([s for s in declared(module) if not any(r["new_iri"] == str(s) for r in map_rows)]),
            "files": len(files), "triples": len(module)}


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"The baseline's N terms and N source records", text) == [c["terms"], c["rows"] - c["terms"]]
    assert figures(r"N retained, N modified and N excluded", text) == [c["retained"], c["modified"], c["excluded"]]
    assert figures(r"N of the excluded terms are held", text) == [c["held"]]
    assert figures(r"Of the N terms, N are retained, N modified and N excluded", text) == [
        c["terms"], c["retained_terms"], c["modified_terms"], c["excluded_terms"]]
    assert figures(r"Kept, unchanged in meaning \(N\)", text) == [c["retained_terms"]]
    assert figures(r"Kept, rewritten \(N\)", text) == [c["modified_terms"]]
    assert figures(r"Excluded \(N\)", text) == [c["excluded_terms"]]
    assert figures(r"The module file holds N statements", text) == [c["triples"]]
    assert figures(r"The module adds N new terms", text) == [c["new"]]
    assert figures(r"`migration/market-data-files.csv` holds the module's N rows", text) == [c["files"]]
    for key in ("kpi", "priceOf", "seriesOf", "IOSCO", "MV-S-2"):
        assert key in text


def test_the_decision_row_holds_the_status_and_figures(counts):
    text, c = row(b33.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    owner = cells[3]
    assert owner.startswith("Delegated under DSBP-DEC-0040") or owner.startswith("Stand-in")
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Independent reviewer (Claude Fable 5.2):" in owner
         and (owner.endswith("only the status of this decision changed, here, in B33's README and in BUILD-STATUS.")
              or "in BUILD-STATUS. Note of 2026-12-02: the fix for decision pack 8 (MD-1 and MD-2)" in owner))
    # Decision pack 8: the two calls on exchanges are the stand-in's, recorded in its words.
    for code in ("MD-1", "MD-2"):
        assert f"{code}, decided by stand-in under DSBP-DEC-0104 (decision pack 8)" in text
    assert "Two judgement calls" not in text
    assert figures(r"[Oo]f the module's N terms, N retained and N modified move to", cells[2]) == [
        c["terms"], c["retained_terms"], c["modified_terms"]]
    assert figures(r"the other N are excluded", cells[2]) == [c["excluded_terms"]]
    assert figures(r"`migration/market-data-term-map.csv` has N rows", cells[2]) == [c["rows"]]
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "market-data started: B33 applied as a candidate (DSBP-DEC-0108, " in status
    assert figures(r"market-data started: B33 applied as a candidate \(DSBP-DEC-0108, \w+\): the module's N terms",
                   status) == [counts["terms"]]


def test_the_source_register_lists_the_batch_sources(module):
    rows = {r["key"]: r for r in read_csv(DSBP_ROOT / "registers" / "sources.csv")}
    for r in read_csv(HERE / "sources.csv"):
        assert r["key"] in rows, r["key"]


# The applied batch: the files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) ------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


@pytest.mark.parametrize("key", sorted(b33.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b33.OUT[key]
    assert path.read_bytes() == (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    m = json.loads((MODULE_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((MODULE_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/B33-market-data-module/test_b33_market_data_module.py" in text


# Decision pack 8 (MD-1 and MD-2) --------------------------------------------------------------------------------------

FUTURES_CONTRACTS = {"benchmark/nymex-wti": "cme-cl-contract-specs", "benchmark/nymex-rbob": "cme-rb-contract-specs",
                     "benchmark/nymex-ny-harbor-ulsd": "cme-ho-contract-specs",
                     "benchmark/ice-brent-futures": "ice-brent-futures"}
TIER_1_FOR_FUTURES = {"benchmark/nymex-wti": "eia-tie-2016-01-26", "benchmark/ice-brent-futures": "eia-tie-2016-01-26",
                      "benchmark/nymex-rbob": "eia-financial-markets",
                      "benchmark/nymex-ny-harbor-ulsd": "eia-financial-markets"}


def test_md1_each_future_has_its_exchange_page_and_a_tier_1_source(module):
    """MD-1: the contract's own page for its terms, and a tier-1 source (or 3 companies) that it belongs."""
    keys = b33.quote_keys()
    tiers = {r["key"]: r["tier"] for r in read_csv(HERE / "sources.csv")}
    for path, spec in FUTURES_CONTRACTS.items():
        tier_1 = TIER_1_FOR_FUTURES[path]
        for k in (spec, tier_1):
            assert (T(path), DCTERMS.source, b33.src(k)) in module, (path, k)
            assert k in keys.get(path, set()), (path, k)
        assert tiers[tier_1] == "1"
    for r in read_csv(HERE / "sources.csv"):
        if r["kind"].startswith("exchange contract specification"):
            assert r["kind"].endswith("defining source for this contract's terms only (decision pack 8, MD-1)")


def test_md1_no_future_is_held_so_the_3_2_1_keeps_its_legs(module):
    assert not set(FUTURES_CONTRACTS) & HELD
    legs = {module.value(leg, N.benchmark) for leg in module.objects(NYMEX_321, N.leg)}
    assert legs == {T("benchmark/nymex-wti"), T("benchmark/nymex-rbob"), T("benchmark/nymex-ny-harbor-ulsd")}


def test_md2_futures_settlement_is_narrowed_with_ice_as_an_example(module):
    basis = T("price-basis/futures-settlement")
    assert str(module.value(basis, SKOS.definition)) == ("The price at which a futures contract settles at the end of a "
                                                          "trading day, as the exchange that lists it determines it.")
    assert [str(x) for x in module.objects(basis, SKOS.example)] == [
        "ICE Brent Crude futures: 'The weighted average price of trades during a two minute settlement period from "
        "19:28:00, London time.'"]
    assert (basis, DCTERMS.source, b33.src("ice-brent-futures")) in module


def test_md1_md2_the_manifest_lists_what_is_owed(outputs):
    owed = json.loads(outputs["manifest"])["owed"]
    assert "NYMEX WTI (CL) and RBOB (RB) contract specifications" in owed["futures contract terms"]
    assert "NYMEX settlement rules" in owed["futures contract terms"]
    assert "CFTC glossary" in owed["futures settlement definition"]
