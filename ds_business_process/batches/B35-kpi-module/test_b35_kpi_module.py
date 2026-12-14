"""Tests for batch B35, the kpi module built from downstream industry evidence (DSBP-DEC-0110), written before the
module was built (validation first, DSBP-DEC-0011). Each rule has a test on the module and a test that a broken copy
fails it.

* K-1 no IRI under https://w3id.org/mpc/ and no company term in the module, its shapes or its manifest, and the
  module's own text (outside its source records) names no company, evidence ID, decision label or working note.
* K-2 every ready measure of the research table is in the module, at a neutral ID, and nothing else is: the measure
  the current SASB text does not support, the accounting measures decision pack 4 keeps out (W7-F) and the five
  maintenance measures whose only evidence was ISO text (SRC-1, decision pack 5) are absent.
* K-3 each measure has exactly one nature and one or more roles, the research's, each with its reason; a typical KPI
  states its direction, and a market measure is never a typical KPI (DSBP-DEC-0038, 0039).
* K-4 each code-list value has a label, a definition, the question that assigns it, and a public source.
* K-5 each measure is a measure of exactly one process of the working core (the owner's ruling of 2026-12-02); K-2's
  re-homed links are applied; each link that waits for a missing process has a waiting note and one row in
  `pending-repoint.csv`, and the release gate fails while a row remains (decision pack 4, K-1).
* K-6 the shapes conform on the module and the working core, and reject a base measure with parts, a ratio with two
  numerators, a measure in two processes, a component shortcut that disagrees with its records, a market KPI, a KPI
  with no direction, a classification with no reason, a derived measure that is one ratio, an aggregate of two parts
  and a member of the measure list that is not typed as a measure.
* K-7 one name has one meaning (TECH-Q5): no term is declared twice across the core, the lane module and this one,
  and no label is shared with them.
* K-8 every source a measure cites is a complete record here or in a declared source dependency, and rests on an evidence row
  checked word for word, or on search snippets only where no row was checked; the cited rows meet the evidence rule
  (a tier 1 row or three companies; a typical KPI on a standard or three companies' headline reports); each public
  formula cites the row that states it.
* The module passes checks V1 to V9 in module mode; the term map moves the 1.2 measures that keep their meaning to
  their neutral IDs and excludes the rest with a reason.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data; the change log opens
  by naming its predecessor and the map (HC-3).
* The written files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050), and scripts/check.sh runs
  this test.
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
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b35_build_candidate", HERE / "build_candidate.py")
b35 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b35)

DS = d.DSBP
OLD_NS = d.module_namespace("kpi")
KPI_DIR = DSBP_ROOT / "ontology" / "kpi"
NATURE = rdflib.Namespace(f"{DS}measure-nature/")
ROLE = rdflib.Namespace(f"{DS}measure-role/")
SASB = {"https://d3flraxduht3gu.cloudfront.net/latest_standards/oil-and-gas-refining-and-marketing-standard_en-gb.pdf",
        "https://d3flraxduht3gu.cloudfront.net/latest_standards/oil-and-gas-midstream-standard_en-gb.pdf"}
KEPT_OUT = {"spill-volume-sensitive-locations", "commodity-derivative-gain-loss", "commodity-derivative-fair-value",
            "lifo-reserve", "inventory-lcm-adjustment", "time-between-failures", "time-to-repair", "failure-event-count",
            "corrective-maintenance-time", "preventive-maintenance-time", "minimum-volume-commitment", "third-party-purchase-volume"}
ISO_HOSTS = ("iso.org", "standards.iteh.ai", "webstore.ansi.org")
CHECKED = {"verified", "corrected"}


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def outputs():
    return b35.build()


@pytest.fixture(scope="module")
def module(outputs):
    return rdflib.Graph().parse(data=outputs["module"], format="turtle")


@pytest.fixture(scope="module")
def shapes(outputs):
    return rdflib.Graph().parse(data=outputs["shapes"], format="turtle")


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def lane():
    return d.load(DSBP_ROOT / "ontology" / "lane" / "lane.ttl")


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["kpi"])


@pytest.fixture(scope="module")
def research():
    """The research table's ready measures, as the batch copied it, with nothing the batch changed."""
    return [r for r in [*read_csv(HERE / "inputs" / "measures.csv"),
                        *read_csv(HERE / "adopted-measures.csv")] if r["status"] == "ready"]


@pytest.fixture(scope="module")
def ids():
    return {r["key"]: r["notation"] for r in read_csv(HERE / "inputs" / "measure-ids.csv")}


@pytest.fixture(scope="module")
def pending(outputs):
    return list(csv.DictReader(outputs["pending"].splitlines()))


@pytest.fixture(scope="module")
def map_rows(outputs):
    return list(csv.DictReader(outputs["map"].splitlines()))


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def measures(g: rdflib.Graph) -> dict[str, URIRef]:
    return {str(g.value(m, SKOS.notation)): m for m in g.subjects(RDF.type, DS.MeasureDefinition)}


def by_key(g: rdflib.Graph, ids: dict[str, str]) -> dict[str, URIRef]:
    ms = measures(g)
    return {k: ms[n] for k, n in ids.items() if n in ms}


def slug(iri) -> str:
    return str(iri).rsplit("/", 1)[-1]


# K-1: no old namespace or company name ----------------------------------------------------------------------------

def k1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    return fails + d.company_neutral(module, register=V5_REGISTER) + b35.module_text_problems(module)


def test_k1_no_old_namespace_or_company_name(module, outputs):
    assert k1(module, [outputs["module"], outputs["shapes"], outputs["manifest"]]) == []


def test_k1_fails_on_a_copy_with_a_company_name(module, outputs):
    broken = copy(module)
    m = next(iter(measures(broken).values()))
    broken.add((m, SKOS.scopeNote, Literal("As Marathon Petroleum reports it.", lang="en")))
    assert k1(broken, [outputs["module"]])
    for note in ("As Valero reports it.", "Valero reports it (A38).", "Needs one quote before the build.",
                 "Held under decision pack 3, W1.", "The metric code is in the current SASB standard.",
                 "The typical-KPI role was dropped: only 2 companies verified.", "Deprecated after 1.0.",
                 "As 1.2's distribution planners used it."):
        broken = copy(module)
        broken.add((m, SKOS.scopeNote, Literal(note, lang="en")))
        assert k1(broken, [outputs["module"]]), note
    assert k1(module, [outputs["module"].replace(str(DS), "https://w3id.org/mpc/ontology/", 1)])


def test_k1_the_name_check_catches_every_company_the_evidence_quotes():
    """Review round 2: the module's name check rests on a list; every company whose words a row quotes is on it."""
    for q in read_csv(HERE / "quotes.csv"):
        if q["tier"] == "company" and b35.company_of(q["publisher"]):
            name = re.sub(r"\s*\(.*?\)", "", q["publisher"]).strip()
            assert b35.text_problems(f"As {name} reports it."), name


def test_k1_company_of_counts_independent_companies_once():
    assert b35.company_of("A/S Dansk Shell") == b35.company_of("Shell plc") == "Shell"
    assert b35.company_of("CVR Refining, LP (SEC EDGAR)") == b35.company_of("CVR Energy, Inc.")
    assert b35.company_of("Sunoco LP (via SEC EDGAR)") == "Energy Transfer"
    assert b35.company_of("MPLX LP (via SEC EDGAR)") == b35.company_of("Marathon Petroleum Corporation")
    assert b35.company_of("Yahoo Finance (reporting CrossAmerica call)") is None
    assert b35.company_of("The Motley Fool (transcript)") is None
    rows = [{"tier": "industry body", "publisher": "APQC"}, {"tier": "company", "publisher": "Valero Energy"},
            {"tier": "company", "publisher": "Valero Energy Corporation (via SEC EDGAR)"}]
    assert b35.companies(rows) == {"Valero"}


# K-2: the measures are the research's ready ones, at neutral IDs ---------------------------------------------------

def k2(module: rdflib.Graph, research: list[dict], ids: dict[str, str]) -> list[str]:
    want = {r["key"] for r in research} - KEPT_OUT
    fails = [f"{k} has no neutral ID" for k in sorted(want - set(ids))]
    got = by_key(module, ids)
    # An ID once given stays in measure-ids.csv when its measure leaves the ready list, so it is never given again.
    fails += [f"{k} is in the module but is not a ready measure the module keeps" for k in sorted(set(got) - want)]
    fails += [f"{k} is not in the module" for k in sorted(want - set(got))]
    names = {r["key"]: r["name"] for r in research}
    for k, m in got.items():
        if str(m) != f"{DS}measure/{ids[k]}":
            fails.append(f"{k}: IRI {m} is not its neutral ID")
        if str(module.value(m, SKOS.prefLabel)) != names.get(k):
            fails.append(f"{k}: label {module.value(m, SKOS.prefLabel)!r} is not the research's")
    measure_subjects = set(module.subjects(RDF.type, DS.MeasureDefinition))
    if len(measure_subjects) != len(want):
        fails.append(f"the module has {len(measure_subjects)} measure subjects, not {len(want)}")
    policy = Literal(
        "Each measure has a stable SKOS notation in the form DSBP-M- followed by six digits. The notation stays "
        "the same when the measure's role changes.", lang="en"
    )
    if set(module.objects(DS.Measures, SKOS.scopeNote)) != {policy}:
        fails.append("the measure scheme must document the current identifier policy in English")
    for measure in measure_subjects:
        notation = str(measure).rsplit("/", 1)[-1]
        if set(module.objects(measure, SKOS.notation)) != {Literal(notation)}:
            fails.append(f"{measure}: notation does not match its identifier")
        if (measure, DCTERMS.identifier, None) in module:
            fails.append(f"{measure}: legacy identifier is present")
    labels = {str(module.value(m, SKOS.prefLabel)).lower() for m in measures(module).values()}
    fails += [f"{x!r} is in the module" for x in sorted(labels) if re.search(
        r"derivatives?\b.*(gain|loss|fair value)|fair value|lifo|lower-of-cost|sensitive locations", x)]
    return fails


def test_k2_every_ready_measure_is_in_the_module_at_a_neutral_id(module, research, ids):
    assert k2(module, research, ids) == []
    notations = sorted(ids.values())
    assert notations == [f"DSBP-M-{i:06d}" for i in range(1, len(notations) + 1)]
    assert len(measures(module)) == 168


def test_k2_fails_on_a_copy_with_the_old_identifier_policy(module, research, ids):
    broken = copy(module)
    broken.set((DS.Measures, SKOS.scopeNote, Literal("Each measure has a KPI- or OPM- identifier.", lang="en")))
    assert any("identifier policy" in failure for failure in k2(broken, research, ids))
    measure = by_key(module, ids)["crude-unit-utilization"]
    broken = copy(module)
    broken.add((measure, DCTERMS.identifier, Literal("KPI-0001")))
    assert any("legacy identifier" in failure for failure in k2(broken, research, ids))
    duplicate = URIRef("https://example.org/duplicate-measure")
    broken.add((duplicate, RDF.type, DS.MeasureDefinition))
    broken.add((duplicate, SKOS.notation, module.value(measure, SKOS.notation)))
    assert any("measure subjects" in failure for failure in k2(broken, research, ids))


def test_k2_fails_on_a_copy_missing_a_measure_or_with_a_kept_out_one(module, research, ids):
    broken = copy(module)
    m = by_key(broken, ids)["crude-unit-utilization"]
    for t in list(broken.triples((m, None, None))):
        broken.remove(t)
    assert k2(broken, research, ids)
    broken = copy(module)
    extra = URIRef(f"{DS}measure/DSBP-M-999999")
    broken.add((extra, RDF.type, DS.MeasureDefinition))
    broken.add((extra, SKOS.notation, Literal("DSBP-M-999999")))
    broken.add((extra, SKOS.prefLabel, Literal("Commodity derivative fair value by hierarchy level", lang="en")))
    assert k2(broken, research, ids)


def test_k2_sasb_measures_rest_on_the_current_text(module, ids):
    """Decision pack 3, W1: each measure whose only tier 1 evidence was an ISSB proposal cites the current SASB
    standard (version 2023-12), whose passages this batch opened; the fatality count, which the current text asks for as
    a rate, rests on BLS's census instead; the measure whose definition the text does not support is held."""
    got = by_key(module, ids)
    quotes = {r["id"]: r for r in read_csv(HERE / "quotes.csv")}
    for key, rows in b35.ADDED_EVIDENCE.items():
        for ev in rows:
            assert quotes[ev]["verdict"] == "verified"
            assert quotes[ev]["url"] in {str(s) for s in module.objects(got[key], DCTERMS.source)}, (key, ev)
        if any(ev.startswith("B35-S") for ev in rows):
            assert SASB & {str(s) for s in module.objects(got[key], DCTERMS.source)}, key
    assert "spill-volume-sensitive-locations" not in by_key(module, ids)
    assert not SASB & {str(s) for s in module.objects(got["work-related-fatalities"], DCTERMS.source)}
    assert "federal" not in str(module.value(got["pipeline-regulatory-legal-losses"], SKOS.definition))
    assert "gouging" in str(module.value(got["price-manipulation-legal-losses"], SKOS.definition))


def test_k2_no_iso_text_backs_a_measure(module, outputs):
    """Decision pack 5, SRC-1: no ISO text a distributor hosts is kept or cited; HC-6 (owner, "Link only, no
    quotes"): an iso.org row keeps its link and title only and backs no measure."""
    quotes = read_csv(HERE / "quotes.csv")
    assert not b35.SRC1_EXCLUDED & {q["id"] for q in quotes}
    for q in quotes:
        if any(h in q["url"] for h in ISO_HOSTS):
            assert q["id"] in b35.HC6_LINK_ONLY and not q["passage"] and q["verdict"] == "link only (HC-6)", q["id"]
    cited = {str(o) for o in module.objects(None, DCTERMS.source)}
    assert not [u for u in cited if any(h in u for h in ISO_HOSTS)]
    assert not any(h in outputs["module"] for h in ISO_HOSTS)
    literals = [str(o) for _, _, o in module if isinstance(o, Literal)]
    assert not [x for x in literals if re.search(r"\bISO \d", x)]
    assert not [x for x in literals for i in b35.SRC1_EXCLUDED | b35.HC6_LINK_ONLY if re.search(rf"\b{i}\b", x)]


def test_k2_c2s7_links_are_applied(module, ids, pending):
    """Decision pack 5, C2-S-7: the SCADA measure loses its Regulatory Reporting link and waits for the control-room
    process; the maintenance loss waits for the maintenance process and, as a secondary link, for the units process."""
    got = by_key(module, ids)
    scada, loss = got["scada-safety-point-exceptions"], got["maintenance-production-loss"]
    assert URIRef(d.NEW_PROC + "DSBP-P-000715") not in set(module.objects(scada, DS.informsProcess))
    waits = {(p["measure_key"], p["link"], p["gap_process"]) for p in pending}
    assert ("scada-safety-point-exceptions", "isMeasureOf", "Manage Pipeline Control Room") in waits
    assert ("maintenance-production-loss", "isMeasureOf", "Manage Equipment Reliability and Maintenance") in waits
    assert ("maintenance-production-loss", "informsProcess", "Operate Refinery Process Units") in waits
    assert URIRef(d.NEW_PROC + "DSBP-P-000706") in set(module.objects(loss, DS.informsProcess))


# K-3: one nature, roles, a reason for each ------------------------------------------------------------------------

ROLE_OF = {"input": "input", "analysis": "analysis", "decision support": "decision-support", "benchmark": "benchmark",
           "typical KPI": "typical-kpi"}
ROLE_LABEL = {v: k for k, v in ROLE_OF.items()}
DIRECTION_OF = {"higher": "higher-is-better", "lower": "lower-is-better", "within range": "within-range"}


def k3(module: rdflib.Graph, research: list[dict], ids: dict[str, str]) -> list[str]:
    fails = []
    got = by_key(module, ids)
    for r in research:
        m = got.get(r["key"])
        if m is None:
            continue
        natures = set(module.objects(m, DS.measureNature))
        roles = set(module.objects(m, DS.measureRole))
        if natures != {NATURE[r["nature"]]}:
            fails.append(f"{r['key']}: nature {sorted(map(slug, natures))} is not the research's {r['nature']}")
        want = {ROLE[ROLE_OF[x.strip()]] for x in r["roles"].split(";")
                if x.strip() and x.strip() not in b35.ROLE_DROPS.get(r["key"], set())}
        if roles != want or not roles:
            fails.append(f"{r['key']}: roles {sorted(map(slug, roles))} are not the research's")
        records = {}
        for a in module.objects(m, DS.hasClassification):
            records.setdefault(module.value(a, DS.classificationValue), []).append(
                str(module.value(a, DS.classificationReason) or ""))
        for v in natures | roles:
            if len(records.get(v, [])) != 1 or len(records[v][0]) < 10:
                fails.append(f"{r['key']}: {slug(v)} has no single reason")
        fails += [f"{r['key']}: a reason for {slug(v)}, which it does not have" for v in set(records) - natures - roles]
        direction = module.value(m, DS.directionOfBetter)
        if ROLE["typical-kpi"] in roles:
            if direction is None or slug(direction) != DIRECTION_OF[r["direction"]]:
                fails.append(f"{r['key']}: a typical KPI without the research's direction")
            if NATURE.market in natures:
                fails.append(f"{r['key']}: a market measure with the typical-KPI role")
    return fails


def test_k3_each_measure_has_one_nature_its_roles_and_a_reason_for_each(module, research, ids):
    assert k3(module, research, ids) == []
    kpis = {m for m in module.subjects(DS.measureRole, ROLE["typical-kpi"])}
    assert len(kpis) == 14
    natures = {slug(n): sum(1 for _ in module.subjects(DS.measureNature, n)) for n in set(module.objects(None, DS.measureNature))}
    assert natures == {"operational": 117, "financial": 19, "observation": 13, "market": 12, "risk": 6, "forecast": 1}


def test_k3_fails_on_a_copy_with_a_wrong_nature_a_lost_reason_or_a_market_kpi(module, research, ids):
    got = by_key(module, ids)
    broken = copy(module)
    m = got["total-recordable-incident-rate"]
    broken.remove((m, DS.measureNature, NATURE.operational))
    broken.add((m, DS.measureNature, NATURE.financial))
    assert k3(broken, research, ids)
    broken = copy(module)
    a = next(a for a in broken.objects(m, DS.hasClassification)
             if broken.value(a, DS.classificationValue) == ROLE["typical-kpi"])
    broken.remove((a, DS.classificationReason, None))
    assert k3(broken, research, ids)
    broken = copy(module)
    crack = got["crack-spread"]
    broken.add((crack, DS.measureRole, ROLE["typical-kpi"]))
    assert any("market measure" in f or "roles" in f for f in k3(broken, research, ids))


def test_k3_the_reasons_name_no_working_notes(module):
    reasons = [str(o) for o in module.objects(None, DS.classificationReason)]
    assert not [x for x in reasons if b35.text_problems(x)]
    assert not [x for x in reasons if x[:1].islower()]
    for bad in ("Needs one quote from the current SASB text before the build.", "the build quotes the opened filing "
                "before release", "Seven refiners report it (A38).", "stand-in KPI-S decision", "(snippets, WI13)"):
        assert b35.text_problems(bad), bad
    assert not b35.text_problems("Shell storage capacity")


def test_k3_a_role_below_the_evidence_rule_is_dropped(module, ids):
    """Crude unit utilization's typical-KPI role rests on two companies' headline reports, so it leaves the measure."""
    got = by_key(module, ids)
    assert ROLE["typical-kpi"] not in set(module.objects(got["crude-unit-utilization"], DS.measureRole))


# K-4: the code lists -----------------------------------------------------------------------------------------------

SCHEMES = {"MeasureNature": 7, "MeasureRole": 5, "Direction": 3, "ConstructionKind": 4, "Additivity": 3,
           "ComponentRole": 7}


def k4(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    records = module + core
    fails = []
    for scheme, n in SCHEMES.items():
        values = set(module.subjects(SKOS.inScheme, DS[scheme]))
        if len(values) != n:
            fails.append(f"{scheme} has {len(values)} values, not {n}")
        for v in values:
            for p in (SKOS.prefLabel, SKOS.definition, SKOS.notation):
                if len(set(module.objects(v, p))) != 1:
                    fails.append(f"{slug(v)} lacks one {slug(p)}")
            if scheme in ("MeasureNature", "MeasureRole"):
                if not module.value(v, DS.classificationTest):
                    fails.append(f"{slug(v)} has no assignment test")
                srcs = set(module.objects(v, DCTERMS.source))
                if not srcs or any(d._public(records, s) for s in srcs):
                    fails.append(f"{slug(v)} has no complete public source")
    return fails


def test_k4_each_code_list_value_is_defined_with_its_test_and_source(module, core):
    assert k4(module, core) == []
    labels = {slug(v): str(module.value(v, SKOS.prefLabel)) for v in module.subjects(SKOS.inScheme, DS.MeasureNature)}
    assert labels["operational"] == "Operational metric"  # the core's "Operational" is a planning level (K-7)


def test_k4_fails_on_a_copy_without_a_test_or_a_value(module, core):
    broken = copy(module)
    broken.remove((NATURE.risk, DS.classificationTest, None))
    assert k4(broken, core)
    broken = copy(module)
    broken.remove((NATURE["data-quality"], SKOS.inScheme, None))
    assert k4(broken, core)


# K-5: each measure in its process; waiting links ------------------------------------------------------------------

def k5(module: rdflib.Graph, core: rdflib.Graph, pending: list[dict]) -> list[str]:
    fails = []
    procs = {p for p in core.subjects(DS.taxonomyLevel, None)}
    notes: dict[str, list[str]] = {}
    for n, m in measures(module).items():
        links = list(module.objects(m, DS.isMeasureOf))
        if len(links) != 1 or links[0] not in procs:
            fails.append(f"{n}: {len(links)} is-measure-of links, or one to no process of the core")
        fails += [f"{n}: informs {slug(p)}, which is no process" for p in module.objects(m, DS.informsProcess)
                  if p not in procs]
        notes[n] = [str(x) for x in module.objects(m, SKOS.editorialNote) if str(x).startswith("Waiting link")]
    rows: dict[str, list[dict]] = {}
    for p in pending:
        rows.setdefault(p["measure"], []).append(p)
        m = measures(module).get(p["measure"])
        if m is None:
            fails.append(f"pending row for {p['measure']}, which is no measure")
            continue
        if p["current_process"]:
            prop = DS.isMeasureOf if p["link"] == "isMeasureOf" else DS.informsProcess
            if (m, prop, URIRef(d.NEW_PROC + p["current_process"])) not in module:
                fails.append(f"{p['measure']}: its pending row's link to {p['current_process']} is not in the module")
        if not any(f'"{p["gap_process"]}"' in x for x in notes[p["measure"]]):
            fails.append(f"{p['measure']}: no waiting note names {p['gap_process']}")
    for n, xs in notes.items():
        if len(xs) != len(rows.get(n, [])):
            fails.append(f"{n}: {len(xs)} waiting notes but {len(rows.get(n, []))} pending rows")
    return fails


def release_blocked(pending: list[dict], declined: set[str] = frozenset()) -> list[str]:
    """Decision pack 4, K-1: the release fails while a waiting link remains, unless the owner declined its process."""
    return [f"{p['measure']} waits for {p['gap_process']}" for p in pending if p["gap_process"] not in declined]


def test_k5_each_measure_is_a_measure_of_one_core_process(module, core, pending, ids):
    assert k5(module, core, pending) == []
    measure = by_key(module, ids)["crude-oil-acquired-volume"]
    assert set(module.objects(measure, DS.isMeasureOf)) == {URIRef(d.NEW_PROC + "DSBP-P-000760")}
    assert not any(row["measure_key"] == "crude-oil-acquired-volume" for row in pending)
    assert len(pending) == 89 and len({p["measure"] for p in pending}) == 81
    assert {(p["proposed_level"], p["proposed_parent"]) for p in pending} >= {("L2", "Refining")}
    assert len({p["gap_process"] for p in pending}) == 25
    names = {p["gap_process"].casefold(): p["gap_process"] for p in pending}
    assert len(names) == len({p["gap_process"] for p in pending}), "one missing process under two names"
    # A missing process sits one level below its parent, in the core or among the missing processes; a process the
    # research proposes no home for (decision pack 4, K-2) has no level and says so.
    levels = {p["gap_process"].casefold(): int(p["proposed_level"][1:]) for p in pending if p["proposed_level"]}
    levels.update({str(lab).casefold(): int(str(lv)) for s, lv in core.subject_objects(DS.taxonomyLevel)
                   for lab in core.objects(s, SKOS.prefLabel)})
    for p in pending:
        if p["gap_process"] in b35.NO_PROPOSAL:
            assert not p["proposed_level"] and p["proposal"].startswith("none: decision pack 4, K-2"), p
            continue
        assert p["proposed_level"] in {"L2", "L3", "L4", "L5"} and not p["proposal"], p
        parent = p["proposed_parent"].casefold()
        if parent in levels:
            assert int(p["proposed_level"][1:]) == levels[parent] + 1, p
    assert len({p["gap_process"] for p in pending if p["gap_process"] not in b35.NO_PROPOSAL}) == 24
    # Each parent says where it is; the re-pointing script needs it.
    core_labels = {str(lab) for s, _ in core.subject_objects(DS.taxonomyLevel) for lab in core.objects(s, SKOS.prefLabel)}
    gaps = {p["gap_process"] for p in pending}
    for p in pending:
        if p["gap_process"] in b35.NO_PROPOSAL:
            assert not p["parent_status"], p
        elif p["proposed_parent"] in core_labels:
            assert p["parent_status"] == "core", p
        elif p["proposed_parent"] in gaps:
            assert p["parent_status"] == "target in this file", p
        else:
            assert p["parent_status"].startswith("proposed elsewhere") and "(" not in p["proposed_parent"], p


def test_k5_fails_on_a_copy_with_two_processes_or_a_lost_waiting_note(module, core, pending, ids):
    broken = copy(module)
    m = by_key(broken, ids)["crude-unit-utilization"]
    broken.add((m, DS.isMeasureOf, URIRef(d.NEW_PROC + "DSBP-P-000688")))
    assert k5(broken, core, pending)
    broken = copy(module)
    n = pending[0]["measure"]
    m = measures(broken)[n]
    for x in list(broken.objects(m, SKOS.editorialNote)):
        broken.remove((m, SKOS.editorialNote, x))
    assert k5(broken, core, pending)


def test_k5_the_release_gate_fails_while_a_link_waits(pending, outputs):
    assert release_blocked(pending)
    assert release_blocked(pending, {p["gap_process"] for p in pending}) == []
    m = json.loads(outputs["manifest"])
    assert "pending-repoint.csv" in m["release_gate"] and "declined" in m["release_gate"]


def test_k5_k2_links_are_applied(module, ids):
    """Decision pack 4, K-2: the re-homed links, the toxic releases measure on Regulatory Reporting only, and every
    retail measure on Retail with no waiting note."""
    got = by_key(module, ids)
    p = lambda n: URIRef(d.NEW_PROC + n)  # noqa: E731
    assert set(module.objects(got["severe-vehicle-crash-rate"], DS.isMeasureOf)) == {p("DSBP-P-000397")}
    assert set(module.objects(got["equipment-availability"], DS.isMeasureOf)) == {p("DSBP-P-000688")}
    assert set(module.objects(got["refinery-downtime"], DS.isMeasureOf)) == {p("DSBP-P-000688")}
    assert set(module.objects(got["tri-releases"], DS.isMeasureOf)) == {p("DSBP-P-000715")}
    assert p("DSBP-P-000678") not in set(module.objects(got["tri-releases"], DS.informsProcess))
    for key in ("same-store-fuel-volume", "merchandise-margin-percent", "underground-storage-tanks",
                "fuel-gallons-per-store", "gdf-monthly-throughput"):
        assert set(module.objects(got[key], DS.isMeasureOf)) == {p("DSBP-P-000714")}, key
        assert not [x for x in module.objects(got[key], SKOS.editorialNote) if "Operate retail sites" in str(x)]
    # Gasoline dispensing facility throughput is a measure of the site fuel process the research proposes under
    # Retail, and waits for it; the rail safety link has no proposed process.
    assert [x for x in module.objects(got["gdf-monthly-throughput"], SKOS.editorialNote)
            if "Manage Site Fuel Inventory and Tank Compliance" in str(x)]
    assert set(module.objects(got["rail-hazmat-releases"], DS.isMeasureOf)) == {p("DSBP-P-000678")}


# K-6: the shapes --------------------------------------------------------------------------------------------------

def conforms(module: rdflib.Graph, core: rdflib.Graph, shapes: rdflib.Graph) -> bool:
    import pyshacl
    ok, _, _ = pyshacl.validate(module + core, shacl_graph=shapes, inference="none")
    return ok


def test_k6_the_shapes_conform_on_the_module_and_the_core(module, core, shapes):
    assert conforms(module, core, shapes)


def _break(module: rdflib.Graph, ids: dict[str, str], how: str) -> rdflib.Graph:
    g = copy(module)
    got = by_key(g, ids)
    util, gross = got["crude-unit-utilization"], got["crude-unit-gross-input"]
    if how == "base-with-part":
        n = BNode()
        g.add((gross, DS.hasComponent, n))
        g.add((n, DS.componentRole, URIRef(f"{DS}component-role/addend")))
        g.add((n, DS.componentLabel, Literal("x")))
    elif how == "two-numerators":
        n = BNode()
        g.add((util, DS.hasComponent, n))
        g.add((n, DS.componentRole, URIRef(f"{DS}component-role/numerator")))
        g.add((n, DS.componentLabel, Literal("x")))
    elif how == "two-processes":
        g.add((util, DS.isMeasureOf, URIRef(d.NEW_PROC + "DSBP-P-000688")))
    elif how == "shortcut":
        g.add((util, DS.hasComponentMeasure, got["refinery-yield"]))
    elif how == "market-kpi":
        g.add((got["crack-spread"], DS.measureRole, ROLE["typical-kpi"]))
    elif how == "no-direction":
        g.remove((got["total-recordable-incident-rate"], DS.directionOfBetter, None))
    elif how == "derived-one-ratio":
        m = got["refining-margin"]
        for n in list(g.objects(m, DS.hasComponent)):
            g.remove((m, DS.hasComponent, n))
        for role in ("numerator", "denominator"):
            n = BNode()
            g.add((m, DS.hasComponent, n))
            g.add((n, DS.componentRole, URIRef(f"{DS}component-role/{role}")))
            g.add((n, DS.componentLabel, Literal(role)))
    elif how == "aggregate-two-parts":
        m = next(iter(g.subjects(DS.constructionKind, URIRef(f"{DS}construction-kind/aggregate"))))
        for label in ("x", "y"):
            n = BNode()
            g.add((m, DS.hasComponent, n))
            g.add((n, DS.componentRole, URIRef(f"{DS}component-role/aggregated-input")))
            g.add((n, DS.componentLabel, Literal(label)))
    elif how == "untyped-member":
        g.add((URIRef(f"{DS}measure/not-a-measure"), SKOS.inScheme, DS.Measures))
    elif how == "no-reason":
        a = next(iter(g.objects(util, DS.hasClassification)))
        g.remove((a, DS.classificationReason, None))
    return g


@pytest.mark.parametrize("how", ["base-with-part", "two-numerators", "two-processes", "shortcut", "market-kpi",
                                 "no-direction", "no-reason", "derived-one-ratio", "aggregate-two-parts",
                                 "untyped-member"])
def test_k6_the_shapes_reject_a_broken_copy(module, core, shapes, ids, how):
    assert not conforms(_break(module, ids, how), core, shapes)


# K-7: one name, one meaning ---------------------------------------------------------------------------------------

DECLARED = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty, SKOS.ConceptScheme,
            SKOS.Concept)


def k7(module: rdflib.Graph, others: list[rdflib.Graph]) -> list[str]:
    def declared(g):
        return {s for t in DECLARED for s in g.subjects(RDF.type, t) if isinstance(s, URIRef)}

    def labels(g):
        return {(str(o).lower(), o.language) for p in (SKOS.prefLabel, RDFS.label) for o in g.objects(None, p)}

    fails = []
    mine = declared(module)
    for g in others:
        fails += [f"{slug(s)} is declared again" for s in sorted(mine & declared(g))]
        fails += [f"label {x!r} is used by another module" for x, _ in sorted(labels(module) & labels(g))]
    seen: dict[str, URIRef] = {}
    for p in (SKOS.prefLabel, RDFS.label):
        for s, o in module.subject_objects(p):
            if seen.setdefault(str(o).lower(), s) != s:
                fails.append(f"label {str(o)!r} names two things")
    return fails


def test_k7_no_term_is_declared_twice_and_no_label_names_two_things(module, core, lane):
    assert k7(module, [core, lane]) == []


def test_k7_fails_on_a_copy_that_declares_a_core_term_or_reuses_a_label(module, core, lane, ids):
    broken = copy(module)
    broken.add((DS.taxonomyLevel, RDF.type, OWL.DatatypeProperty))
    assert k7(broken, [core, lane])
    broken = copy(module)
    broken.add((NATURE.operational, SKOS.prefLabel, Literal("Operational", lang="en")))
    assert k7(broken, [core, lane])
    broken = copy(module)
    broken.add((DS.MeasureNature, RDFS.label, Literal("measure nature", lang="en")))
    assert k7(broken, [core, lane])


# K-8: sources and evidence ----------------------------------------------------------------------------------------

def k8(module: rdflib.Graph, source_records: rdflib.Graph, research: list[dict], ids: dict[str, str]) -> list[str]:
    quotes = {r["id"]: r for r in read_csv(HERE / "quotes.csv")}
    records = module + source_records
    fails = []
    got = by_key(module, ids)
    for record in set(module.subjects(DS.includes)) | set(module.subjects(DS.excludes)):
        owners = set(module.subjects(DS.measurePopulation, record))
        if len(owners) != 1 or any((owner, RDF.type, DS.MeasureDefinition) not in module for owner in owners):
            fails.append("The population record needs one measure owner")
    for r in research:
        m = got.get(r["key"])
        if m is None:
            continue
        cited = {str(s) for s in module.objects(m, DCTERMS.source)}
        evid = b35.evidence_ids(r["evidence"]) + b35.ADDED_EVIDENCE.get(r["key"], [])
        rows = [quotes[i] for i in evid if i in quotes]
        checked = [q for q in rows if q["verdict"] in CHECKED]
        earlier = [q for q in rows if b35.opened_earlier(q)]
        usable = checked or earlier or [q for q in rows if q["verdict"] == "snippet"]
        allowed = {q["url"] for q in usable}
        if not cited:
            fails.append(f"{r['key']} cites no source")
        fails += [f"{r['key']} cites {u}, which none of its usable evidence rows is from" for u in cited - allowed]
        # The evidence rule, on the rows the measure cites and the roles it has in the module.
        roles = "; ".join(ROLE_LABEL[slug(v)] for v in module.objects(m, DS.measureRole))
        fails += b35.evidence_rule({"key": r["key"], "roles": roles}, [q for q in usable if q["url"] in cited])
        # Each public formula names a row the measure cites, one that states it.
        for f in module.objects(m, DS.publicFormula):
            src = module.value(f, DCTERMS.source)
            if src is None or str(src) not in cited:
                fails.append(f"{r['key']}: its formula names no source the measure cites")
        for record in module.objects(m, DS.measurePopulation):
            sources = set(module.objects(record, DCTERMS.source))
            if len(sources) != 1 or any(str(source) not in cited or d._public(records, source) for source in sources):
                fails.append(f"{r['key']}: its population needs one complete public record cited by the measure")
            elif next(iter(map(str, sources))) not in {quote["url"] for quote in checked}:
                fails.append(f"{r['key']}: its population source needs a verified passage")
        fails += [f"{r['key']}: {u} is not a complete public record" for u in cited
                  if d._public(records, URIRef(u))]
    return fails


@pytest.fixture(scope="module")
def source_records(core):
    return core + d.load(DSBP_ROOT / "ontology" / "party" / "party.ttl")


def test_k8_fails_without_the_declared_party_source_records(module, core, research, ids):
    failures = k8(module, core, research, ids)
    assert failures
    assert all("is not a complete public record" in failure for failure in failures)


def test_k8_every_cited_source_is_complete_and_rests_on_checked_evidence(module, source_records, research, ids):
    assert k8(module, source_records, research, ids) == []


def test_purchase_volume_retains_evidence_and_reserves_its_id(module, ids, outputs):
    source = "https://www.eia.gov/finance/form/eia28_instructions_2010.pdf"
    evidence = read_csv(HERE / "volume-evidence.csv")
    quotes = b35.read_quotes()
    context = read_csv(HERE / "volume-context.csv")
    assert not {r["id"] for r in context} & quotes.keys()
    assert all(quotes[row["id"]] == row and b35.checked_passage(row) for row in evidence)
    eia = [row["passage"] for row in evidence if row["url"] == source and row["tier"] == "tier1"]
    for phrase in ("columns A and E", "columns C and G", "thousands of barrels", "not settled in physical quantities",
                   "for use in the refining operations", "There should be no NGL sold by Refining/Marketing."):
        assert any(phrase in passage for passage in eia), phrase
    assert ids["third-party-purchase-volume"] == "DSBP-M-000158"
    assert b35.m_iri("DSBP-M-000158") not in set(module.all_nodes())
    for key in ("ids", "links", "answer:q33b-measure-of-process"):
        assert "DSBP-M-000158" not in outputs[key]


def test_eia_856_volume_has_a_distinct_reported_population(module, ids, outputs):
    key = "eia-856-direct-nonaffiliated-crude-acquisition-volume"
    assert ids[key] == "DSBP-M-000172"
    measure = by_key(module, ids)[key]
    source = URIRef("https://www.eia.gov/survey/form/eia_856/instructions.pdf")
    form = URIRef("https://www.eia.gov/survey/form/eia_856/form.pdf")
    assert set(module.objects(measure, DCTERMS.source)) == {source, form}
    assert set(module.objects(measure, DS.isMeasureOf)) == {b35.p_iri("DSBP-P-000229")}
    assert not list(module.objects(measure, DS.informsProcess))
    assert set(module.objects(measure, DS.measureNature)) == {NATURE["operational"]}
    assert set(module.objects(measure, DS.measureRole)) == {ROLE["analysis"]}
    assert set(module.objects(measure, DS.constructionKind)) == {DS["construction-kind/aggregate"]}
    assert set(module.objects(measure, DS.additivity)) == {DS["additivity/semi-additive"]}
    assert set(module.objects(measure, DS.unitOfMeasure)) == {Literal("barrels")}
    note = " ".join(map(str, module.objects(measure, SKOS.scopeNote)))
    for term in ("column (l)", "column (b)", "500,000", "same-month give-ups", "prior-month resubmissions"):
        assert term in note
    evidence = {row["id"]: row["passage"] for row in read_csv(HERE / "eia-856-evidence.csv")}
    assert "T Cargo acquired directly from a nonaffiliated third party." in evidence["B35-EIA856b"]
    assert "producing country-to-company transactions are not considered" in evidence["B35-EIA856h"]
    assert "producing country-to-company" in note and "coded H" in note
    form_row = b35.read_quotes()["B35-EIA856i"]
    assert form_row["url"] == str(form) and form_row["passage"] == "Volume Acquired (BBLs)"
    assert "column (l)" in form_row["read_method"]
    records = list(module.objects(measure, DS.measurePopulation))
    assert len(records) == 1
    assert "original report-month" in str(module.value(records[0], DS.includes)).lower()
    assert "coded H" in str(module.value(records[0], DS.excludes))
    assert "parent-rollup" in next(row for row in outputs["links"].splitlines() if row.startswith(ids[key]))


def test_adopted_measure_links_reject_an_unmodeled_secondary_process(core, monkeypatch):
    row = next(r for r in b35.adopted_measures()
               if r["key"] == "eia-856-direct-nonaffiliated-crude-acquisition-volume")
    monkeypatch.setattr(b35, "adopted_measures", lambda: [dict(row, status="held")])
    assert all(item["measure_key"] != row["key"] for item in b35.links(core))
    monkeypatch.setattr(b35, "adopted_measures", lambda: [dict(row, other_processes="DSBP-P-000255")])
    with pytest.raises(ValueError, match="adopted measure requires one resolved primary process"):
        b35.links(core)


def test_contract_commitment_id_is_reserved_outside_the_measure_catalogue(module, ids, outputs):
    notation = ids["minimum-volume-commitment"]
    assert notation == "DSBP-M-000157"
    assert b35.m_iri(notation) not in set(module.all_nodes())
    assert notation not in outputs["ids"]
    assert notation not in outputs["links"]
    assert notation not in outputs["answer:q33b-measure-of-process"]


@pytest.mark.parametrize(("key", "evidence"), (
    ("employee-count", ("B35-H1",)),
    ("employees-covered-by-collective-bargaining", ("B35-H2", "B35-H3", "B35-H4")),
    ("rack-vapor-emission-rate", ("B35-H5", "B35-H6", "B35-H7", "B35-H8", "B35-H9")),
))
def test_workforce_and_loading_results_cite_only_the_opened_passages(module, ids, key, evidence):
    measure = by_key(module, ids)[key]
    rows = {row["id"]: row for row in read_csv(HERE / "workforce-and-loading-evidence.csv")}
    quotes = b35.read_quotes()
    assert all(quotes[i] == rows[i] and b35.checked_passage(rows[i]) for i in evidence)
    assert set(module.objects(measure, DCTERMS.source)) == {URIRef(rows[i]["url"]) for i in evidence}
    assert not any("not checked it again" in str(value) for value in module.objects(measure, SKOS.editorialNote))


def test_loading_formula_cites_the_method_and_keeps_test_profiles_distinct(module, ids):
    measure = by_key(module, ids)["rack-vapor-emission-rate"]
    [formula] = module.objects(measure, DS.publicFormula)
    assert module.value(formula, DS.expression) == Literal("E = K * sum(V_esi * C_ei) / (L * 1000000)")
    assert module.value(formula, DCTERMS.source) == URIRef(b35.read_quotes()["B35-H5"]["url"])
    [scope] = [str(value) for value in module.objects(measure, SKOS.scopeNote) if "60.503(c)" in str(value)]
    assert "allows propane or butane" in scope and "60.503a(c) uses propane" in scope
    assert "concentration option" in scope
    assert "affected loading-rack facility" in str(module.value(measure, SKOS.definition))


def test_k8_fails_on_a_copy_citing_a_failed_row_or_an_incomplete_record(module, source_records, research, ids):
    quotes = read_csv(HERE / "quotes.csv")
    failed = next(q for q in quotes if q["verdict"] == "failed")
    broken = copy(module)
    m = by_key(broken, ids)["crude-unit-utilization"]
    broken.add((m, DCTERMS.source, URIRef(failed["url"] + "#not-cited")))
    assert k8(broken, source_records, research, ids)
    broken = copy(module)
    src = next(s for s in broken.objects(m, DCTERMS.source) if (s, DCTERMS.title, None) in broken)
    broken.remove((src, d.DSBP.accessDate, None))
    assert k8(broken, source_records, research, ids)
    # Refining margin without the three refiners' releases rests on two companies, below the evidence rule.
    broken = copy(module)
    m = by_key(broken, ids)["refining-margin"]
    for s in list(broken.objects(m, DCTERMS.source)):
        if any(q["url"] == str(s) and q["id"].startswith("B35-R") for q in quotes):
            broken.remove((m, DCTERMS.source, s))
    assert any("rests on" in f for f in k8(broken, source_records, research, ids))
    # A formula whose source the measure does not cite.
    broken = copy(module)
    m = by_key(broken, ids)["crack-spread"]
    f = broken.value(m, DS.publicFormula)
    broken.set((f, DCTERMS.source, URIRef("https://example.org/not-cited")))
    assert any("formula" in x for x in k8(broken, source_records, research, ids))


def reason_counts(module: rdflib.Graph) -> list[str]:
    """A count in a measure's classification reason may not exceed the independent companies it cites."""
    by_url: dict[str, list[dict]] = {}
    for q in read_csv(HERE / "quotes.csv"):
        by_url.setdefault(q["url"], []).append(q)
    fails = []
    for n, m in measures(module).items():
        rows = [q for s in module.objects(m, DCTERMS.source) for q in by_url.get(str(s), [])]
        k = len(b35.companies(rows))
        texts = [str(module.value(a, DS.classificationReason)) for a in module.objects(m, DS.hasClassification)]
        fails += [x for t in texts for x in b35.count_problems(n, t, k)]
    return fails


def test_k8_no_reason_claims_more_companies_than_it_cites(module):
    assert reason_counts(module) == []


def test_k8_fails_on_a_copy_whose_reason_claims_more_companies(module, ids):
    broken = copy(module)
    m = by_key(broken, ids)["demurrage"]
    a = next(iter(broken.objects(m, DS.hasClassification)))
    broken.set((a, DS.classificationReason, Literal("Four companies report it.", lang="en")))
    assert reason_counts(broken)
    assert not b35.count_problems("x", "Not one company's result.", 0)


def w1(module: rdflib.Graph) -> list[str]:
    by_url: dict[str, list[dict]] = {}
    for q in read_csv(HERE / "quotes.csv"):
        by_url.setdefault(q["url"], []).append(q)
    fails = []
    for n, m in measures(module).items():
        rows = [q for s in module.objects(m, DCTERMS.source) for q in by_url.get(str(s), [])]
        fails += b35.w1_problems({"key": n}, rows)
    return fails


def test_k8_no_measure_rests_on_the_issb_proposal_alone(module):
    """Decision pack 3, W1, computed rather than listed (review round 2)."""
    assert w1(module) == []


def test_k8_fails_on_a_copy_resting_on_the_proposal_alone(module, ids):
    broken = copy(module)
    m = by_key(broken, ids)["underground-storage-tanks"]
    broken.remove((m, DCTERMS.source, URIRef("https://www.idemitsu.com/en/sustainability/comparative_table/sasb/"
                                            "index.html")))
    assert w1(broken)


def test_the_build_fails_on_a_fix_that_matches_nothing(monkeypatch):
    monkeypatch.setattr(b35, "TEXT_FIXES", [*b35.TEXT_FIXES, ("words the research never wrote", "x")])
    with pytest.raises(ValueError, match="match nothing"):
        b35.check_text_fixes()


def test_k8_one_source_has_one_record(module, source_records):
    described = set(source_records.subjects(RDF.type, DCTERMS.BibliographicResource))
    assert not {s for s in module.subjects(DCTERMS.title, None)} & described
    listed = {r["url"] for r in read_csv(HERE / "sources.csv")}
    here = {str(s) for s in module.subjects(RDF.type, DCTERMS.BibliographicResource)}
    cited = {str(value) for value in module.objects(None, DCTERMS.source)}
    assert here == listed & cited
    held = {record["url"] for record in read_csv(HERE / "volume-evidence.csv")}
    assert listed - cited == held - cited


def test_the_source_register_lists_the_batch_sources():
    from ds_business_process.registers.build_source_register import SOURCE_CORRECTIONS

    original = "batches/B35-kpi-module/sources.csv"
    corrections = {
        key: (location, successor)
        for previous, location, keys in SOURCE_CORRECTIONS if previous == original
        for key, successor in keys.items()
    }
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        rows = {r["address"]: r for r in csv.DictReader(fh)}
    for source in read_csv(HERE / "sources.csv"):
        key = source["key"]
        location, successor = corrections.get(key, (original, key))
        row = rows[source["url"]]
        assert (row["listed_in"], row["key"]) == (location, successor), source["url"]
        if key in corrections:
            assert row["note"] == f"Corrects {key} in {original}."



# The checks and the map -------------------------------------------------------------------------------------------

def java_works() -> bool:
    import shutil
    if not shutil.which("java"):
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def module_args() -> list[str]:
    mig = DSBP_ROOT / "migration"
    return ["--module", "kpi", "--candidate", str(KPI_DIR / "kpi.ttl"), "--map", str(mig / "core-process-map.csv"),
            "--term-map", str(mig / "kpi-term-map.csv"), "--approved", str(mig / "kpi-approved.txt"),
            "--source-records", str(DSBP_ROOT / "ontology" / "party" / "party.ttl"),
            "--shapes", str(KPI_DIR / "kpi-shapes.ttl"), "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers")]



@pytest.mark.parametrize("change", [
    {"process": " "},
    {"process_reason": " "},
    {"process_reason": "(DSBP-DEC-0208)"},
])
def test_adopted_measure_links_reject_blank_values(core, monkeypatch, change):
    row = next(r for r in b35.adopted_measures()
               if r["key"] == "eia-856-direct-nonaffiliated-crude-acquisition-volume")
    monkeypatch.setattr(b35, "adopted_measures", lambda: [dict(row, **change)])
    with pytest.raises(ValueError, match="adopted measure requires one resolved primary process"):
        b35.links(core)


@pytest.mark.parametrize("mutate", [
    lambda text: text.strip() + ",unexpected\n",
    lambda text: text.replace("eia-856-direct-nonaffiliated-crude-acquisition-volume,", " ,", 1),
])
def test_adopted_measure_import_rejects_malformed_rows(tmp_path, mutate):
    path = tmp_path / "adopted-measures.csv"
    path.write_text(mutate((HERE / path.name).read_text(encoding="utf-8")), encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed adopted-measures.csv row"):
        b35.adopted_measures(path)


def test_measure_id_ledger_rejects_duplicate_keys(tmp_path):
    path = tmp_path / "measure-ids.csv"
    path.write_text("key,notation\nmeasure,DSBP-M-000001\nmeasure,DSBP-M-000002\n", encoding="utf-8")
    with pytest.raises(ValueError, match="more than one row"):
        b35.measure_ids(path)


def test_ready_measure_import_rejects_a_reused_research_key(monkeypatch):
    row = next(row for row in b35.read("measures.csv") if row["status"] == "ready")
    monkeypatch.setattr(b35, "adopted_measures", lambda: [row])
    with pytest.raises(ValueError, match="duplicate ready measure key"):
        b35.ready_measures()


def test_adopted_measure_build_requires_every_evidence_id(core):
    quotes = b35.read_quotes()
    del quotes["B35-EIA856h"]
    with pytest.raises(ValueError, match="missing adopted measure evidence .*B35-EIA856h"):
        b35.build_module(quotes, core)


def test_q28_keeps_the_boundaries_of_different_sources_separate(outputs):
    measure = b35.m_iri("DSBP-M-999999")
    first, second = BNode(), BNode()
    source_a = URIRef("https://example.org/source-a")
    source_b = URIRef("https://example.org/source-b")
    graph = rdflib.Graph()
    graph.add((measure, RDF.type, DS.MeasureDefinition))
    graph.add((measure, SKOS.notation, Literal("DSBP-M-999999")))
    for record, source in ((first, source_a), (second, source_b)):
        graph.add((measure, DS.measurePopulation, record))
        graph.add((record, DCTERMS.source, source))
    graph.add((first, DS.includes, Literal("The first source states an inclusion.", lang="en")))
    graph.add((second, DS.excludes, Literal("The second source states an exclusion.", lang="en")))
    assert set(d.answer_rows(graph, outputs["query:q28-measure-population"])[1]) == {
        ("DSBP-M-999999", str(source_a), "The first source states an inclusion.", ""),
        ("DSBP-M-999999", str(source_b), "", "The second source states an exclusion."),
    }


def test_refresh_keeps_the_rechecked_phmsa_passage_and_source_date(tmp_path, monkeypatch):
    from shutil import copytree, copyfile

    monkeypatch.syspath_prepend(str(HERE))
    import refresh_inputs

    scratch_batch = tmp_path / "batch"
    copytree(HERE / "inputs", scratch_batch / "inputs")
    for name in ("opened-rows.csv", "population-method.csv", "volume-evidence.csv",
                 "eia-856-evidence.csv", "eia-819-evidence.csv", "adopted-measures.csv", "workforce-and-loading-evidence.csv", "publication-versions.csv"):
        copyfile(HERE / name, scratch_batch / name)
    monkeypatch.setattr(refresh_inputs, "HERE", scratch_batch)
    ids_path = scratch_batch / "inputs" / "measure-ids.csv"
    rows = ids_path.read_text().splitlines(keepends=True)
    ids_path.write_text("".join(row for row in rows if not any(f"DSBP-M-{n:06d}" in row for n in (172, 173, 174, 175))))

    rechecked = next(row for row in read_csv(HERE / "rechecked-rows.csv") if row["id"] == "WC3")
    refresh_inputs.write(scratch_batch / "rechecked-rows.csv", refresh_inputs.QUOTE_COLUMNS, [rechecked])
    research = tmp_path / "research"
    research.mkdir()
    for name in refresh_inputs.COPIED:
        copyfile(HERE / "inputs" / name, research / name)
    fields = ("id", "final_url", "source_url", "title", "publisher", "date_or_version", "access_date",
              "verify_verdict", "tier", "verified_passage", "passage", "read_method", "read_mode")
    old = {"id": "WC3", "title": "An earlier, much longer publisher heading for the trend and incident resources",
           "publisher": "An earlier attribution", "tier": "company", "read_method": "chrome-fetch",
           "final_url": rechecked["url"], "date_or_version": "An earlier and obsolete publication version description",
           "access_date": "2026-12-02", "verify_verdict": "verified", "verified_passage": "The earlier partial excerpt."}
    with (research / "evidence.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(old)
        writer.writerow({**old, "id": "WA92", "verify_verdict": "snippet", "read_method": "search-snippet",
                         "passage": "An unopened result.", "access_date": "2026-12-05"})

    adopted_path = scratch_batch / "adopted-measures.csv"
    adopted = next(r for r in read_csv(adopted_path)
                   if r["key"] == "eia-856-direct-nonaffiliated-crude-acquisition-volume")
    adopted["evidence"] += "; W-ADOPTED"
    refresh_inputs.write(adopted_path, list(adopted), [adopted])
    with (research / "evidence.csv").open("a", encoding="utf-8", newline="") as stream:
        csv.DictWriter(stream, fieldnames=fields).writerow({
            **old, "id": "W-ADOPTED", "final_url": "https://example.org/adopted-evidence",
        })
    refresh_inputs.main(research)
    assert read_csv(ids_path)[-1]["notation"] == "DSBP-M-000172"
    assert any(row["id"] == "W-ADOPTED" for row in read_csv(scratch_batch / "quotes.csv"))

    ids_bytes = ids_path.read_bytes()
    refresh_inputs.write(adopted_path, list(adopted), [adopted, adopted])
    with pytest.raises(ValueError, match="duplicate ready measure key"):
        refresh_inputs.main(research)
    assert ids_path.read_bytes() == ids_bytes

    quote, = [row for row in read_csv(scratch_batch / "quotes.csv") if row["id"] == "WC3"]
    assert quote == rechecked
    source, = [row for row in read_csv(scratch_batch / "sources.csv") if row["url"] == rechecked["url"]]
    assert source["key"] == "kpi-wa92"
    for field in ("title", "publisher", "version", "access_date"):
        assert source[field] == rechecked[field]
    assert source["access_date"] == "2026-12-04"
    assert quote["read_method"] == "tinyfish-markdown"
    assert quote == b35.read_quotes()["WC3"]


@pytest.mark.parametrize("changes", (
    {"id": "unknown"},
    {"url": "https://example.org/different-page"},
    {"access_date": "2026-12-99"},
    {"access_date": "2026-12-01"},
    {"verdict": "snippet"},
    {"read_method": "search-snippet"},
    {"passage": ""},
))
def test_refresh_rejects_invalid_rechecks(monkeypatch, changes):
    monkeypatch.syspath_prepend(str(HERE))
    import refresh_inputs

    row = next(row for row in read_csv(HERE / "rechecked-rows.csv") if row["id"] == "WC3")
    old = dict(row, access_date="2026-12-02")
    with pytest.raises(ValueError, match="recheck needs"):
        refresh_inputs.apply_rechecks([old], [{**row, **changes}])
    with pytest.raises(ValueError, match="recheck needs"):
        refresh_inputs.apply_rechecks([old], [row, row])
    link_only = dict(row, id="WE29")
    with pytest.raises(ValueError, match="recheck needs"):
        refresh_inputs.apply_rechecks([link_only], [link_only])


def test_owned_source_dates_match_the_latest_opened_passage():
    opened_by_url = {}
    snippets_by_url = {}
    for row in b35.read_quotes().values():
        if row["verdict"] in {"verified", "corrected"} or b35.opened_earlier(row):
            opened_by_url.setdefault(row["url"], []).append(row["access_date"])
        elif row["verdict"] == "snippet":
            snippets_by_url.setdefault(row["url"], []).append(row["access_date"])
    for row in read_csv(HERE / "sources.csv"):
        url = row["url"]
        assert row["access_date"] == max(opened_by_url.get(url) or snippets_by_url[url]), url


def test_keep_inputs_rebuilds_sources_from_the_frozen_quotes(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import refresh_inputs

    quotes = tmp_path / "quotes.csv"
    frozen = (HERE / "quotes.csv").read_bytes()
    quotes.write_bytes(frozen)
    editions = HERE / "publication-versions.csv"
    (tmp_path / editions.name).write_bytes(editions.read_bytes())
    monkeypatch.setattr(refresh_inputs, "HERE", tmp_path)
    refresh_inputs.main(tmp_path / "missing-research", copy=False)
    assert quotes.read_bytes() == frozen
    catalogue = {row["url"]: row for row in read_csv(tmp_path / "sources.csv")}
    for owned in read_csv(HERE / "sources.csv"):
        assert catalogue[owned["url"]] == owned


def test_gap_level_follows_a_chain_of_parents_independent_of_labels(monkeypatch):
    monkeypatch.setattr(b35, "core_levels", lambda: {"known root (business)": 0})
    gaps = b35.gap_table([
        "A child (under B parent)", "B parent (L1 under ID-C C parent)", "C parent (L3 under Known Root (Business))",
    ])
    assert {name: gap["level"] for name, gap in gaps.items()} == {
        "a child": "L3", "b parent": "L2", "c parent": "L1",
    }
    assert gaps["a child"]["parent"] == "B Parent"
    assert gaps["b parent"]["parent"] == "C Parent (proposed ID-C)"


@pytest.mark.parametrize("target", ("A step (under B step)", "A step (L2 under B step)", "A step (L2 under A step)"))
@pytest.mark.parametrize("core_levels", ({}, {"a step": 2}, {"a step": 2, "b step": 3}))
def test_gap_level_rejects_a_cycle_even_when_a_level_is_given(target, core_levels, monkeypatch):
    monkeypatch.setattr(b35, "core_levels", lambda: core_levels)
    with pytest.raises(ValueError, match="proposed process hierarchy has a cycle"):
        b35.gap_table([target, "B step (under A step)"])



def test_reviewed_core_parent_takes_precedence_over_a_proposal(monkeypatch):
    core = rdflib.Graph()
    parent = URIRef("https://example.org/core/refining")
    core.add((parent, DS.taxonomyLevel, Literal(1)))
    core.add((parent, SKOS.prefLabel, Literal("Refining", lang="en")))
    monkeypatch.setattr(b35, "core_levels", lambda: {"refining": 1})
    gaps = b35.gap_table(["Example child (L4 under REFINING)", "refining (L3)"])
    assert gaps["example child"]["level"] == "L2"
    rows = [
        {"gap_process": "Example Child", "proposed_parent": "REFINING (proposed NEW-REFINING)"},
        {"gap_process": "refining", "proposed_parent": ""},
        {"gap_process": "Another Child", "proposed_parent": "example child"},
    ]
    resolved = b35.with_parent_status(rows, core)
    assert (resolved[0]["proposed_parent"], resolved[0]["parent_status"]) == ("Refining", "core")
    assert (resolved[2]["proposed_parent"], resolved[2]["parent_status"]) == ("Example Child", "target in this file")

def test_refresh_separates_the_publisher_version_from_the_latest_read_date(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import refresh_inputs

    earlier = next(row for row in read_csv(HERE / "rechecked-rows.csv") if row["id"] == "WC3")
    earlier = dict(earlier, access_date="2026-12-02", version="Revision 2")
    latest = dict(earlier, id="WE44", access_date="2026-12-04", version="accessed 2026-12-04")
    snippet = dict(latest, id="WE45", access_date="2026-12-05", version="Revision 3", verdict="snippet")
    source, = refresh_inputs.source_records([earlier, latest, snippet], set())
    assert (source["version"], source["access_date"]) == ("Revision 2", "2026-12-04")
    unknown, = refresh_inputs.source_records([latest, snippet], set())
    assert (unknown["version"], unknown["access_date"]) == ("Version not recorded", "2026-12-04")



@pytest.mark.parametrize(("version", "published"), [
    ("Revision 2, as read 2026-12-05", "Revision 2"),
    ("Revision 2 (retrieved 2026-12-05)", "Revision 2"),
    ("Read on 2026-12-05", ""),
    ("press release (undated in snippet)", ""),
    ("edition to confirm at build", ""),
    ("accessed live page, undated", "live page, undated"),
])
def test_publication_version_excludes_access_and_working_notes(version, published, monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import refresh_inputs

    assert refresh_inputs.publication_version(version) == published


def test_builder_detects_working_notes_in_a_bibliographic_version(module):
    note = "Section edition to confirm at build"
    source = next(module.subjects(RDF.type, DCTERMS.BibliographicResource))
    altered = module + rdflib.Graph()
    altered.set((source, DCTERMS.hasVersion, Literal(note)))
    assert b35.module_text_problems(altered) == [
        f"{source} {DCTERMS.hasVersion}: access or working note in the publication version"
    ]

def test_eia_table_definition_records_keep_their_publisher_notes(module):
    sources = {row["key"]: row for row in read_csv(HERE / "sources.csv")}
    for key, version, access_date in (
        ("kpi-a1", "no date shown", "2026-12-07"),
        ("kpi-c7", "undated on page", "2026-12-02"),
    ):
        source = sources[key]
        assert source["access_date"] == access_date
        assert source["version"] == version
        assert set(module.objects(URIRef(source["url"]), DCTERMS.hasVersion)) == {Literal(version, lang="en")}


def test_committed_source_versions_match_the_rdf_without_read_dates(module):
    versions = read_csv(HERE / "publication-versions.csv")
    assert len({row["url"] for row in versions}) == len(versions)
    metadata = {row["url"]: row for row in versions}
    for row in read_csv(HERE / "sources.csv"):
        version = row["version"]
        assert not b35.VERSION_WORKING_NOTE.search(version), row["key"]
        source = URIRef(row["url"])
        if (source, RDF.type, DCTERMS.BibliographicResource) in module:
            assert set(module.objects(source, DCTERMS.hasVersion)) == {Literal(version, lang="en")}
        if row["url"] in metadata:
            assert version == metadata[row["url"]]["version"]


def test_futures_open_interest_cites_the_opened_cftc_pages(module, ids):
    measure = by_key(module, ids)["futures-open-interest"]
    quotes = b35.read_quotes()
    sources = {URIRef(quotes[key]["url"]) for key in ("WH1", "WH3")}
    assert all(str(source).startswith("https://www.cftc.gov/") for source in sources)
    assert all(str(source).endswith("/index.htm") for source in sources)
    assert set(module.objects(measure, DCTERMS.source)) == sources
    assert all(b35.checked_passage(quotes[key]) for key in ("WH1", "WH3"))
    nature = DS["measure-nature/market"]
    assert (nature, DCTERMS.source, URIRef(quotes["WH1"]["url"])) in module
    assert all("search-result" not in str(note) for note in module.objects(nature, SKOS.editorialNote))


def test_owned_source_records_reproduce_from_the_committed_quotes(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import refresh_inputs

    stored = read_csv(HERE / "sources.csv")
    owned = {row["key"] for row in stored}
    produced = refresh_inputs.source_records(list(b35.read_quotes().values()), set())
    assert [row for row in produced if row["key"] in owned] == stored


def test_q28_preserves_the_phmsa_significant_incident_trend_exclusions(module, outputs):
    rows = d.answer_rows(module, outputs["query:q28-measure-population"])[1]
    phmsa = [row for row in rows if row[0] == "DSBP-M-000094"]
    assert phmsa == [(
        "DSBP-M-000094",
        "https://www.phmsa.dot.gov/data-and-statistics/pipeline/pipeline-incident-20-year-trends",
        "PHMSA's Significant Incident 20-year trend includes incidents with any of these conditions: "
        "a fatality or injury requiring inpatient hospitalization, at least $50,000 in total costs in 1984 dollars, "
        "at least 5 barrels of highly volatile liquid or 50 barrels of other liquid released, or a liquid release "
        "that results in an unintentional fire or explosion.",
        "The trend excludes gas distribution incidents caused by a nearby fire or explosion that affected "
        "the pipeline system, accidents on hazardous liquid gravity lines (49 CFR 195.13) or "
        "reporting-regulated-only hazardous liquid gathering lines (49 CFR 195.15), and incidents "
        "on Type R gas gathering lines (49 CFR 192.8(c)(3)).",
    )]


@pytest.mark.parametrize("defect", (
    "two sources", "no sources", "no boundary", "two owners", "direct note", "uncited source",
    "repeated source", "no language", "blank boundary", "non-measure owner",
    "foreign exclusion", "two exclusions", "literal source",
))
def test_population_shape_rejects_bad_records(defect, module, core, shapes, ids):
    broken = copy(module)
    measure = by_key(broken, ids)["refiner-acquisition-cost"]
    other = by_key(broken, ids)["crude-unit-utilization"]
    record = broken.value(measure, DS.measurePopulation, any=False)
    source = broken.value(record, DCTERMS.source, any=False)
    unrelated = URIRef("https://example.org/unrelated")
    if defect == "two sources":
        extra = next(x for x in broken.objects(measure, DCTERMS.source) if x != source)
        broken.add((record, DCTERMS.source, extra))
    elif defect == "no sources":
        broken.remove((record, DCTERMS.source, None))
    elif defect == "no boundary":
        broken.remove((record, DS.includes, None))
        broken.remove((record, DS.excludes, None))
    elif defect == "two owners":
        broken.add((other, DS.measurePopulation, record))
        broken.add((other, DCTERMS.source, source))
    elif defect == "direct note":
        broken.add((measure, DS.includes, Literal("A misplaced note.", lang="en")))
        broken.set((measure, DCTERMS.source, source))
    elif defect == "uncited source":
        broken.set((record, DCTERMS.source, unrelated))
    elif defect == "repeated source":
        duplicate = BNode()
        broken.add((measure, DS.measurePopulation, duplicate))
        broken.add((duplicate, DCTERMS.source, source))
        broken.add((duplicate, DS.includes, Literal("A repeated statement.", lang="en")))
    elif defect == "no language":
        broken.set((record, DS.includes, Literal("A note without a language.")))
    elif defect == "blank boundary":
        broken.set((record, DS.includes, Literal("   ", lang="en")))
    elif defect == "foreign exclusion":
        broken.set((record, DS.excludes, Literal("Hors du champ.", lang="fr")))
    elif defect == "two exclusions":
        broken.add((record, DS.excludes, Literal("An extra boundary.", lang="en")))
    elif defect == "literal source":
        wrong = Literal("A source must have an identifier.")
        broken.set((record, DCTERMS.source, wrong))
        broken.add((measure, DCTERMS.source, wrong))
    elif defect == "non-measure owner":
        broken.remove((measure, DS.measurePopulation, record))
        broken.add((unrelated, DS.measurePopulation, record))
        broken.add((unrelated, DCTERMS.source, source))

    import pyshacl
    ok, report, _ = pyshacl.validate(broken + core, shacl_graph=shapes, inference="none")
    assert not ok
    focus = measure if defect == "direct note" else record
    components = set()
    for result in report.subjects(b35.SH.focusNode, focus):
        components.update(report.objects(result, b35.SH.sourceConstraintComponent))
    expected = {
        "two sources": b35.SH.MaxCountConstraintComponent,
        "no sources": b35.SH.MinCountConstraintComponent,
        "no boundary": b35.SH.OrConstraintComponent,
        "two owners": b35.SH.MaxCountConstraintComponent,
        "direct note": b35.SH.MinCountConstraintComponent,
        "uncited source": b35.SH.SPARQLConstraintComponent,
        "repeated source": b35.SH.SPARQLConstraintComponent,
        "no language": b35.SH.DatatypeConstraintComponent,
        "blank boundary": b35.SH.PatternConstraintComponent,
        "non-measure owner": b35.SH.ClassConstraintComponent,
        "foreign exclusion": b35.SH.LanguageInConstraintComponent,
        "two exclusions": b35.SH.MaxCountConstraintComponent,
        "literal source": b35.SH.NodeKindConstraintComponent,
    }
    want = {expected[defect]}
    if defect == "no language":
        want.add(b35.SH.LanguageInConstraintComponent)
    assert components == want


def test_k8_rejects_a_population_source_the_measure_does_not_cite(module, source_records, research, ids):
    broken = copy(module)
    measure = by_key(broken, ids)["refiner-acquisition-cost"]
    record = broken.value(measure, DS.measurePopulation, any=False)
    all_records = broken + source_records
    uncited = next(src for src in all_records.subjects(RDF.type, DCTERMS.BibliographicResource)
                   if src not in set(broken.objects(measure, DCTERMS.source)) and not d._public(all_records, src))
    broken.set((record, DCTERMS.source, uncited))
    assert k8(broken, source_records, research, ids) == [
        "refiner-acquisition-cost: its population needs one complete public record cited by the measure"
    ]



def test_k8_rejects_an_unowned_boundary(module, source_records, research, ids):
    broken = copy(module)
    broken.add((BNode(), DS.excludes, Literal("An unowned exclusion.", lang="en")))
    assert k8(broken, source_records, research, ids) == ["The population record needs one measure owner"]


def test_files_map_covers_the_predecessor_population_folder():
    predecessor = b35.REPO / "business_architecture/ontology/population"
    names = {
        path.relative_to(predecessor).as_posix()
        for path in predecessor.rglob("*")
        if path.is_file()
        and not any(part.startswith(".") or part == "__pycache__" for part in path.relative_to(predecessor).parts)
    }
    assert names == {
        "README.md", "README.html", "population.csv", "population.ttl", "build_population.py",
        "test_population.py", "vocabulary.ttl",
    }
    base = "business_architecture/ontology"
    paths = {f"{base}/population/{name}" for name in names}
    predecessor_q28 = f"{base}/regression/queries/q28-population.rq"
    paths.add(predecessor_q28)
    rows = [
        row for row in b35.file_rows()
        if row["path"].startswith(f"{base}/population/")
        or row["path"] == predecessor_q28
        or b35.POPULATION_DECISION in row["basis"]
    ]
    assert len(rows) == len(paths)
    assert {row["path"] for row in rows} == paths
    built = {
        "build_population.py": "ds_business_process/batches/B35-kpi-module/build_candidate.py",
        "test_population.py": "ds_business_process/batches/B35-kpi-module/test_b35_kpi_module.py",
        "vocabulary.ttl": "ds_business_process/ontology/kpi/kpi.ttl",
        "q28-population.rq": "ds_business_process/regression/queries/q28-measure-population.rq",
    }
    guide_kinds = {"README.md": "generalized", "README.html": "rebuilt"}
    for row in rows:
        name = Path(row["path"]).name
        if name in guide_kinds:
            assert row["disposition"] == "migrate-generalized"
            assert row["target_path"] == f"ds_business_process/ontology/kpi/{name}"
            assert row["kind"] == guide_kinds[name]
            assert row["basis"] == (
                "DSBP-DEC-0151; implementation of the approved scope; "
                "module guide rendered by scripts/build_docs_html.py"
            )
        elif name in built:
            assert row["disposition"] == "superseded" and row["kind"] == "excluded"
            assert row["target_path"] == built[name]
            assert row["basis"] == "DSBP-DEC-0151; implementation of the approved scope (built by batch B35)"
            assert (b35.REPO / row["target_path"]).is_file()
        else:
            assert row["disposition"] == "exclude" and row["kind"] == "excluded"
            assert not row["target_path"]
            assert row["basis"] == "DSBP-DEC-0151, owner approved"


def test_builder_rejects_a_verified_passage_the_measure_did_not_cite(monkeypatch):
    original = b35.read

    def read(name):
        if name == "populations.csv":
            return [{"measure": "pipeline-serious-incidents", "quote": "WC4",
                     "includes": "An out-of-scope definition", "excludes": ""}]
        return original(name)

    monkeypatch.setattr(b35, "read", read)
    with pytest.raises(ValueError, match="needs a candidate measure and verified passages"):
        b35.build()


def test_population_passages_belong_to_the_same_publication(monkeypatch):
    original = b35.read

    def read(name):
        rows = original(name)
        if name == "populations.csv":
            for row in rows:
                if row["measure"] == "eia-819-fuel-ethanol-plant-shipments":
                    row["quote"] += "; B35-EIA819o"
        return rows

    monkeypatch.setattr(b35, "read", read)
    with pytest.raises(ValueError, match="passages must come from the same source"):
        b35.build()


def test_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


def test_the_map_moves_the_measures_that_keep_their_meaning(map_rows, baseline, ids):
    terms = {str(t) for t in d.module_terms(baseline, OLD_NS)}
    assert sorted(r["baseline_iri"] for r in map_rows if r["baseline_iri"] in terms) == sorted(terms)
    legacy = {r["old_measure"]: r["new_measure"] for r in read_csv(HERE / "inputs" / "legacy-map.csv")}
    moved = {slug(r["baseline_iri"]): r for r in map_rows if "/measure/" in r["baseline_iri"] and r["new_iri"]}
    assert set(moved) == b35.KEEPS_MEANING
    for old, r in moved.items():
        assert r["new_iri"] == f"{DS}measure/{ids[legacy[old]]}"
    for r in map_rows:
        if r["status"] == "excluded":
            assert r["note"].strip() and not r["new_iri"]


def test_check_v2_accepts_only_a_neutral_id_for_a_moved_measure():
    old = str(OLD_NS) + "measure/crack-spreads"
    assert d.new_iri_allowed(old, f"{DS}measure/DSBP-M-000032")
    assert d.new_iri_allowed(old, d.moved_iri(old))
    assert not d.new_iri_allowed(old, f"{DS}measure/crack-spread")
    assert not d.new_iri_allowed(str(OLD_NS) + "grain", f"{DS}measure/DSBP-M-000032")


def test_v2_rejects_two_legacy_measures_mapped_to_one_neutral_id(baseline, module, map_rows):
    rows = [dict(row) for row in map_rows]
    moved = [row for row in rows if row["new_iri"].startswith(f"{DS}measure/DSBP-M-")]
    assert len(moved) == 6
    moved[1]["new_iri"] = moved[0]["new_iri"]
    failures = d.terms_moved(baseline, rows, module, OLD_NS)
    assert any("destination of 2 module terms" in failure for failure in failures)


@pytest.mark.parametrize("legacy", (
    "https://w3id.org/mpc/ontology/modules/kpi/measure/crack-spreads",
    "https://w3id.org/mpc/ontology/modules/population/populationEvidence",
))
def test_v2_and_v3_reject_reintroduced_legacy_comparison_keys(legacy, module, baseline, map_rows, core):
    moved = URIRef(d.moved_iri(legacy))
    approved = d.read_approved(b35.OUT["approved"])
    assert str(moved) not in approved
    broken = copy(module)
    broken.add((moved, RDF.type, SKOS.Concept))
    assert any(str(moved) in f for f in d.module_moved(baseline, map_rows, broken, [], OLD_NS))
    excluded = d.map_approved_removals(map_rows, OLD_NS)
    assert any(str(moved) in f for f in d.only_approved_changed(
        baseline, broken, [], approved, module=True, excluded=excluded,
    ))


def test_v2_rejects_a_verbatim_copy_of_the_normalized_legacy_measure(module, baseline, map_rows):
    legacy = OLD_NS["measure/crack-spreads"]
    normalized = URIRef(d.moved_iri(str(legacy)))
    broken = copy(module)
    for predicate, obj in baseline.predicate_objects(legacy):
        obj = d._same_predicate(obj) if isinstance(obj, URIRef) else obj
        broken.add((normalized, d._same_predicate(predicate), obj))
    assert len(list(broken.predicate_objects(normalized))) > 1
    assert any(str(normalized) in failure for failure in d.module_moved(baseline, map_rows, broken, [], OLD_NS))


@pytest.mark.parametrize("claim", (
    "99 companies report the rate.",
    "Four U.S. refiners report the rate.",
    "Five independent refining companies report the rate.",
    "Eleven mid-sized operators report the rate.",
))
def test_the_builder_rejects_an_inflated_company_count(monkeypatch, claim):
    key = ("crude-unit-utilization", "operational")
    monkeypatch.setitem(b35.REASON_FIXES, key, claim)
    with pytest.raises(ValueError, match=r"crude-unit-utilization: .*more than"):
        b35.build()


def test_the_change_log_names_its_predecessor_and_the_map(outputs):
    lines = outputs["changelog"].splitlines()
    first = next(x for x in lines[1:] if x.strip())
    assert first.startswith("Predecessor: the kpi module of KPI Store 1.2, release 1.3.0")
    assert "migration/kpi-term-map.csv" in first


def test_the_manifest_names_the_core_and_hashes_its_files(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b35.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["ontology_iri_status"].startswith("provisional")
    assert m["files"] == {
        "kpi.ttl": hashlib.sha256(outputs["module"].encode()).hexdigest(),
        "kpi-shapes.ttl": hashlib.sha256(outputs["shapes"].encode()).hexdigest(),
    }
    assert "Publisher terms govern the quoted passages." in m["quotations"]
    assert "stay outside the package" in m["quotations"]
    for name in ("quotes.csv", "opened-rows.csv", "population-method.csv", "rechecked-rows.csv",
                 "volume-evidence.csv", "volume-context.csv", "eia-856-evidence.csv", "eia-819-evidence.csv", "workforce-and-loading-evidence.csv"):
        assert name in m["quotations"]
    assert m["decisions"] == [b35.DECISION, b35.POPULATION_DECISION, b35.VOLUME_DECISION,
                              b35.WORKFORCE_LOADING_DECISION, b35.VOLUME_BOUNDARY_DECISION,
                              b35.PURCHASE_SCOPE_DECISION, b35.PURCHASE_EVIDENCE_DECISION,
                              b35.FOREIGN_CRUDE_DECISION, b35.FUEL_ETHANOL_DECISION, b35.FUEL_ETHANOL_SHIPMENT_DECISION, b35.DISPATCH_BOUNDARY_DECISION]
    assert "proposed_decisions" not in m
    assert b35.POPULATION_DECISION not in m["release_gate"]
    assert m["requires"]["party"]["path"] == "ds_business_process/ontology/party/party.ttl"


# The record: every figure computed from the data --------------------------------------------------------------------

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
def counts(outputs, pending, map_rows):
    m = json.loads(outputs["manifest"])["measures"]
    return {**m, "rows": len(map_rows), "missing": len({p["gap_process"] for p in pending})}


def test_the_readme_states_the_figures(counts, core):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"builds N measures", text) == [c["ready"]]
    assert figures(r"N play the typical-KPI role", text) == [c["typical_kpi"]]
    assert figures(r"N operational, N financial, N observation, N market, N risk and N forecast", text) == [
        c["nature_operational"], c["nature_financial"], c["nature_observation"], c["nature_market"],
        c["nature_risk"], c["nature_forecast"]]
    assert figures(r"N links of N measures wait for a process", text) == [c["waiting_links"], c["measures_waiting"]]
    assert figures(r"N missing processes", text) == [c["missing"]]
    assert figures(r"The map has N rows", text) == [c["rows"]]
    active = {r["key"] for r in b35.ready_measures()}
    primary = [r["match_type"] for r in b35.links(core)
               if r["primary"] == "yes" and r["measure_key"] in active]
    assert figures(r"N exact primary links, N intentional roll-ups, and N primary links awaiting", text) == [
        primary.count("exact"), primary.count("parent-rollup"), primary.count("gap")]
    assert figures(r"lists the N source records reviewed for this batch", text) == [len(read_csv(HERE / "sources.csv"))]
    for k in ("K-1", "K-2", "W7-F", "SASB", "Deviations", "Owed"):
        assert k in text


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b35.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"builds N measures", cells[2]) == [166]
    assert "Amend DSBP-DEC-0199 and DSBP-DEC-0110" in row(b35.VOLUME_BOUNDARY_DECISION)
    assert "Drop the inherited marketing-margin input role" in row(b35.PURCHASE_SCOPE_DECISION)
    assert figures(r"N play the typical-KPI role", cells[2]) == [c["typical_kpi"]]
    # The decision records B35 at approval. The current figures are checked against the working README.
    assert figures(r"N links of N measures (?:wait|await)", cells[2]) == [90, 82]
    owner = cells[3]
    assert "KPI is a role" in owner or "Keep KPI a role" in owner
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Applying it: delegated under DSBP-DEC-0040. Independent reviewer:" in owner
         and "On the original branch, d344319 recorded the decision status after that review." in owner)
    assert not re.search(r"\d held", text)
    if cells[2].endswith(" Decided (delegated under DSBP-DEC-0040)."):
        # The reviewer's agreement is quoted word for word, from a quick check that approved it.
        quote = re.search(r'approved it: "(I agree with DSBP-DEC-0110 [^"]+)"', owner)
        assert quote, "the Decided row quotes no agreement"
        review = Path("/mnt/project-files/ds_business_process/reviews/B35/check2.md")
        if review.exists():
            assert quote.group(1) in review.read_text(encoding="utf-8")


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "kpi started: B35 applied as a candidate (DSBP-DEC-0110, " in status
    assert figures(r"B35 applied as a candidate \(DSBP-DEC-0110, [^)]*\): N measures", status) == [counts["ready"]]


# The applied batch: the files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) ------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


# B51, B178 and B181 replace these working files. These hashes pin the current B35 builder output.
B35_PRE_REPOINT_HASHES = {
    "map": "97d13c67216ad4c8b2f67aecc81218cf6e511e0259ca7eb7bda21b87e4758814",
    "shapes": "f0e4516311ec8d79c1f959a406716af8f52a915034c214ead434e458412d5a1e",
    "approved": "9df65eac83288e7235c22d225284a0a58d0d3520dfd230917de939a9a4bb3e9c",
    "answer:q33b-measure-of-process": "d64935443ab1e487d91623575dbcde8c76d02452b0c60a9c1c51fd932ffd5b3f",
    "answer:q33c-waiting-links": "bfb798353fd837aef060b7a8dfc63e87702aff30c284da261a240740a9dda28c",
    "changelog": "556fab5aadbaf4f83cf21564027b9e2d55d9635ae6220d838596f1028aed69ff",
    "links": "80cedeae4c16dc3f5f9abd9608859c10dccb9e459d51b7b1563f5cadf0af91f3",
    "manifest": "2a43baeb3925b0bdd67cda0703c82d4f67d6c8bbaba38dbdf4dd7cccaffee13c",
    "module": "f08dd9c65ee1c72fdc7394212366c5aaf70c11c5caef35427dcba0687fe78c70",
    "pending": "f6912a43aa87e35662be50e4f19080a244ede21de4ab2dab02d3dd042f2a036e",
    "answer:q34b-measure-components": "e42527aeab3263150773db689d99a71e5ea94324d284485ecfd360ce02a064a9",
    "answer:q28-measure-population": "b1e194f4e43e36223951f8a83fb99583139a9c2359ef2caaec5fc7e6034d8255",
    "answer:q13c-measure-natures": "471b6c31c8c249e3ba88dff2cdada824a5fc6e1afd8d55af21181c0ec7e95bf7",
}


@pytest.mark.parametrize("key", sorted(b35.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b35.OUT[key]
    data = (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    if key in B35_PRE_REPOINT_HASHES:
        assert hashlib.sha256(data).hexdigest() == B35_PRE_REPOINT_HASHES[key]
    else:
        assert path.read_bytes() == data
    assert bytes([13]) not in data


def test_the_manifest_hashes_match_the_written_files():
    m = json.loads((KPI_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((KPI_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run(
        [sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True,
    )
    assert "ds_business_process/batches/B35-kpi-module/test_b35_kpi_module.py" in out.stdout.decode().split()


def test_operable_capacity_preserves_the_two_idle_qualification_windows(module, ids):
    subject = b35.m_iri(ids["crude-unit-operable-capacity"])
    definition = str(module.value(subject, SKOS.definition, any=False))
    notes = {str(value) for value in module.objects(subject, SKOS.scopeNote)}
    assert "at the start of the reporting period" in definition and "calendar-day basis" in definition
    assert any("outside active repair that can be placed in operation within 30 days" in note and
               "under active repair that can be completed within 90 days" in note for note in notes)
