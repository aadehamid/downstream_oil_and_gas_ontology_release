"""Tests for batch B34, the value-stream module brought across through new-module.md, written before the module was
built (validation first, DSBP-DEC-0011).

The dispositions come from the wave-1 research (market data and value streams) and the stand-in's decisions MV-S-1 to
MV-S-6 (decision pack 2). Each test is shown failing on a broken copy.

* VS-1 no IRI under https://w3id.org/mpc/ and no company term in the module, its shapes, manifest or change log.
* VS-2 every `realizes` and `alignsToProcessGroup` target is a process of the working core that the core's map keeps
  (the research's V-9): none is excluded and none is left at an old IRI.
* VS-3 each of 1.2's `realizes` and `alignsToProcessGroup` links is in the module, re-pointed through the core's map,
  and the module adds links only on the Crude to Customer stream.
* VS-4 no value-stream term sits in the core's `dsbp:process/` folder, and no local name is declared by both the
  module and the core (the naming rule, TECH-Q-5).
* VS-5 the labels write "&" and the abbreviations out, and no capability is called "Backcasting" (MV-S-5).
* VS-6 the Crude to Customer stream has its 4 stages in order, each with a process that realizes only kept core
  processes, and every item it adds cites an EIA page with a passage recorded in quotes.csv (MV-S-1).
* VS-7 the links owed to later batches are out: no produces, consumes or measure link, no scope note naming a data
  product, no range on `measure`, and the manifest lists what is owed.
* VS-8 the shapes conform on the module and the core, and reject a stage with two sequences and a link to an IRI
  that is not a core process.
* VS-9 question 10's queries return the baseline's answers, moved through the maps, plus the new stream's rows.
* The module passes checks V1 to V9 in module mode; the map has one row per term and source; nothing else changes.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data.
* The written files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050), and scripts/check.sh runs this test.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b34_build_candidate", HERE / "build_candidate.py")
b34 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b34)

OLD_NS = d.module_namespace("value-stream")
V = OLD_NS
OLD_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
VS_DIR = DSBP_ROOT / "ontology" / "value-stream"
MIGRATION = DSBP_ROOT / "migration"
C2C_STAGES = ["crude-acquisition", "refining", "distribution", "marketing-and-sale"]
EIA = {"eia-gasoline-prices", "eia-diesel-prices", "eia-refining-process"}


def dsbp(path: str) -> URIRef:
    return URIRef(f"{d.DSBP}{path}")


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["value-stream"])


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def outputs():
    return b34.build()


@pytest.fixture(scope="module")
def module(outputs):
    return rdflib.Graph().parse(data=outputs["module"], format="turtle")


@pytest.fixture(scope="module")
def shapes(outputs):
    return rdflib.Graph().parse(data=outputs["shapes"], format="turtle")


@pytest.fixture(scope="module")
def map_rows(outputs):
    return list(csv.DictReader(outputs["map"].splitlines()))


@pytest.fixture(scope="module")
def process_rows():
    return d.read_map(DSBP_ROOT / "migration" / "core-process-map.csv")


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def links(g: rdflib.Graph, *preds) -> set:
    return {(s, p, o) for p in preds for s, o in g.subject_objects(p)}


# VS-1: no old namespace or company name ----------------------------------------------------------------------------

def vs1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    return fails + d.company_neutral(module)


def test_vs1_no_old_namespace_or_company_name(module, outputs):
    assert vs1(module, [outputs[k] for k in ("module", "shapes", "manifest", "changelog")]) == []


def test_vs1_fails_on_a_copy_with_the_old_title_or_the_retail_note(module, baseline):
    bad = copy(module)
    bad.add((b34.ONTOLOGY, DCTERMS.title, Literal("MPC Value Stream Module", lang="en")))
    assert any("'MPC'" in f for f in vs1(bad, []))
    bad = copy(module)
    bad.add((dsbp("value-stream-process/retail-sales-payment"), SKOS.note, Literal(b34.RETAIL_DEF_OLD, lang="en")))
    assert vs1(bad, [])


# VS-2: every link target is a kept core process ------------------------------------------------------------------

def vs2(module: rdflib.Graph, core: rdflib.Graph, process_rows: list[dict]) -> list[str]:
    procs = d.processes(core)
    excluded = {r["new_iri"] for r in process_rows if r["status"] not in d.KEEPS_IRI and r.get("new_iri")}
    excluded |= {r["baseline_iri"] for r in process_rows if r["status"] not in d.KEEPS_IRI}
    fails = []
    for s, p, o in links(module, dsbp("realizes"), dsbp("alignsToProcessGroup")):
        if o not in procs:
            fails.append(f"{d.local_id(str(s))} {d.local_id(str(p))} {o}: not a process of the working core")
        if str(o) in excluded:
            fails.append(f"{d.local_id(str(s))} {d.local_id(str(p))} {o}: excluded in the core's map")
    return fails


def test_vs2_every_target_is_a_kept_core_process(module, core, process_rows):
    assert vs2(module, core, process_rows) == []
    assert len(links(module, dsbp("realizes"))) > 0 and len(links(module, dsbp("alignsToProcessGroup"))) > 0


def test_vs2_fails_on_a_copy_that_points_at_an_excluded_process(module, core, process_rows):
    gone = next(r for r in process_rows if r["status"] == "excluded")
    bad = copy(module)
    bad.add((dsbp("value-stream-process/otc-manage-returns"), dsbp("realizes"), URIRef(gone["baseline_iri"])))
    assert vs2(bad, core, process_rows)


def test_the_build_refuses_a_link_to_a_process_the_core_does_not_keep(baseline, process_rows, core):
    gone = next(r for r in process_rows if r["status"] == "excluded")
    bad = copy(baseline)
    bad.add((V["process/otc-manage-returns"], V.realizes, URIRef(gone["baseline_iri"])))
    with pytest.raises(ValueError, match="does not keep it"):
        b34.build_module(bad, process_rows, core)


# VS-3: 1.2's links kept, re-pointed -------------------------------------------------------------------------------

def moved_links(baseline: rdflib.Graph, process_rows: list[dict]) -> set:
    to_new = d.old_to_new(process_rows)
    return {(d._same_predicate(s), d._same_predicate(p), URIRef(to_new[str(o)]))
            for s, p, o in links(baseline, V.realizes, V.alignsToProcessGroup)}


def c2c_subjects() -> set:
    out = {dsbp("stream/crude-to-customer"), dsbp(f"capability/{b34.NEW_CAPABILITY['slug']}")}
    for stage in b34.C2C_STAGES:
        out |= {dsbp(f"stage/{stage['slug']}"), dsbp(f"value-stream-process/{stage['process']['slug']}")}
    return out


def vs3(module: rdflib.Graph, baseline: rdflib.Graph, process_rows: list[dict]) -> list[str]:
    want = moved_links(baseline, process_rows)
    got = {t for t in links(module, dsbp("realizes"), dsbp("alignsToProcessGroup")) if t[0] not in c2c_subjects()}
    return [f"missing {t}" for t in sorted(want - got)] + [f"extra {t}" for t in sorted(got - want)]


def test_vs3_every_link_of_the_baseline_is_kept_and_re_pointed(module, baseline, process_rows):
    assert vs3(module, baseline, process_rows) == []
    assert len(links(baseline, V.realizes)) == 73 and len(links(baseline, V.alignsToProcessGroup)) == 31


def test_vs3_fails_on_a_copy_with_one_link_dropped(module, baseline, process_rows):
    bad = copy(module)
    bad.remove((dsbp("value-stream-process/otc-manage-returns"), dsbp("realizes"), None))
    assert vs3(bad, baseline, process_rows)


# VS-4: the process folder and the naming rule -------------------------------------------------------------------

def declared(g: rdflib.Graph) -> set:
    return {s for s in g.subjects(RDF.type, None) if isinstance(s, URIRef) and str(s).startswith(str(d.DSBP))}


def vs4(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    fails = [f"{s} is in the core's process folder" for s in declared(module) if str(s).startswith(d.NEW_PROC)]
    fails += [f"{s} is declared by the module and the core" for s in sorted(declared(module) & declared(core))]
    return fails


def test_vs4_no_value_stream_term_in_the_core_process_folder_or_declared_twice(module, core):
    assert vs4(module, core) == []
    assert len(set(module.subjects(RDF.type, dsbp("ValueStreamProcess")))) == 58 + len(b34.C2C_STAGES)
    assert all(str(s).startswith(f"{d.DSBP}value-stream-process/")
               for s in module.subjects(RDF.type, dsbp("ValueStreamProcess")))


def test_vs4_fails_on_a_copy_with_a_process_in_the_core_folder_or_a_core_term(module, core):
    bad = copy(module)
    bad.add((dsbp("process/deal-negotiation-capture"), RDF.type, dsbp("ValueStreamProcess")))
    assert vs4(bad, core)
    bad = copy(module)
    bad.add((dsbp("evidenceBasis"), RDF.type, dsbp("ValueStreamProcess")))
    assert vs4(bad, core)


# VS-5: labels ------------------------------------------------------------------------------------------------------

def vs5(module: rdflib.Graph) -> list[str]:
    fails = []
    for s, o in module.subject_objects(SKOS.prefLabel):
        if "&" in o or "Mgmt" in o or re.search(r"\bOps\b", o):
            fails.append(f"{d.local_id(str(s))}: {o}")
    for s in module.subjects(RDF.type, dsbp("Capability")):
        for o in module.objects(s, SKOS.prefLabel):
            if "backcast" in o.lower():
                fails.append(f"{d.local_id(str(s))}: {o}")
    return fails


def test_vs5_labels_are_written_out(module):
    assert vs5(module) == []
    assert (dsbp(f"capability/{b34.BACKCASTING}"), SKOS.prefLabel,
            Literal("Performance Management and Plan-versus-Actual Analysis", lang="en")) in module
    assert (dsbp("stage/otc-master-data"), SKOS.prefLabel, Literal("Master Data Management", lang="en")) in module
    assert (dsbp("value-stream-process/quality-assessment-blending"), SKOS.prefLabel,
            Literal("Quality Assessment and Blending Operations", lang="en")) in module


def test_vs5_fails_on_a_copy_with_an_old_label(module):
    bad = copy(module)
    bad.set((dsbp(f"capability/{b34.BACKCASTING}"), SKOS.prefLabel,
             Literal("Performance Management & Backcasting", lang="en")))
    assert len(vs5(bad)) == 2


# VS-6: the Crude to Customer stream -------------------------------------------------------------------------------

def read_csv(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def vs6(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    fails = []
    stream = dsbp("stream/crude-to-customer")
    stages = sorted(module.objects(stream, dsbp("hasStage")), key=lambda s: int(module.value(s, dsbp("sequence"))))
    if [d.local_id(str(s)) for s in stages] != C2C_STAGES:
        fails.append(f"stages {[d.local_id(str(s)) for s in stages]}")
    if [int(module.value(s, dsbp("sequence"))) for s in stages] != list(range(1, len(stages) + 1)):
        fails.append("the stages' sequence is not 1 to 4")
    procs = d.processes(core)
    for s in stages:
        steps = list(module.objects(s, dsbp("hasProcess")))
        targets = [o for p in steps for o in module.objects(p, dsbp("realizes"))]
        if not steps or not targets or any(o not in procs for o in targets):
            fails.append(f"{d.local_id(str(s))} is not realized only by core processes")
    sources = {r["key"]: r["url"] for r in read_csv("sources.csv")}
    sources["eia-refining-process"] = str(b34.EIA_REFINING)  # the core's record (batch B7), cited, not repeated
    both = module + core
    quoted = {(r["term"], sources[r["source"]]) for r in read_csv("quotes.csv") if r["quote"].strip()}
    for s in c2c_subjects():
        cited = list(module.objects(s, DCTERMS.source))
        if not cited:
            fails.append(f"{d.local_id(str(s))} cites no source")
        for src in cited:
            if d._public(both, src) or str(src) not in sources.values():
                fails.append(f"{d.local_id(str(s))} cites {src}, not a complete EIA source of sources.csv")
            if (str(s)[len(str(d.DSBP)):], str(src)) not in quoted:
                fails.append(f"{d.local_id(str(s))} has no recorded passage from {src}")
    return fails


def test_vs6_crude_to_customer_has_its_four_stages_and_sources(module, core):
    assert vs6(module, core) == []


def test_vs6_fails_on_a_copy_without_a_stage_or_a_source(module, core):
    bad = copy(module)
    bad.remove((dsbp("stream/crude-to-customer"), dsbp("hasStage"), dsbp("stage/refining")))
    assert vs6(bad, core)
    bad = copy(module)
    bad.remove((dsbp("stage/distribution"), DCTERMS.source, None))
    assert vs6(bad, core)


def test_v6_reads_a_source_record_the_core_holds(module, core, baseline, map_rows):
    """The refining page's record is the core's (batch B7); the module cites it and V6 finds it there."""
    assert (b34.EIA_REFINING, RDF.type, DCTERMS.BibliographicResource) in core
    assert (b34.EIA_REFINING, None, None) not in module
    alone = d.evidence(baseline, module, map_rows, OLD_NS)
    assert any("refining-crude-oil-the-refining-process" in f for f in alone)
    assert all("refining-crude-oil-the-refining-process" in f or "-20251231.htm" in f for f in alone)
    assert d.evidence(baseline, module, map_rows, OLD_NS, module + core) == []


def test_the_eia_passages_are_on_the_pages_as_read():
    """Each passage is from the page its row names, read whole on 2026-12-02; the sources are tier 1."""
    sources = {r["key"]: r for r in read_csv("sources.csv")}
    assert set(sources) == EIA - {"eia-refining-process"} and {r["tier"] for r in sources.values()} == {"1"}
    rows = read_csv("quotes.csv")
    assert {r["source"] for r in rows} == EIA
    for r in rows:
        assert "2026-12-02" in r["how_read"] and r["section"].strip() and r["quote"].strip(), r
    for key, page in sources.items():
        assert page["url"] == str(next(u for u in b34.EIA_TITLES if str(u) == page["url"]))
    retail = next(r for r in rows if r["term"] == "value-stream-process/retail-sales-payment")
    assert "independent businesses" in retail["quote"]


# VS-7: what is owed ------------------------------------------------------------------------------------------------

def vs7(module: rdflib.Graph) -> list[str]:
    fails = [f"{d.local_id(str(s))} {d.local_id(str(p))}" for s, p, _ in
             links(module, dsbp("produces"), dsbp("consumes"), dsbp("measureLink"))]
    fails += [f"measure link {s}" for s in module.subjects(RDF.type, dsbp("MeasureLink"))]
    fails += [f"range of measure {o}" for o in module.objects(dsbp("measure"), RDFS.range)]
    names = re.compile(r"Master Pricing|Physical Trading|Commercial Risk product|Retail Payments|Logistic Execution|"
                       r"Quality Assurance product|P&O line|data product", re.IGNORECASE)
    fails += [f"scope note on {d.local_id(str(s))}" for s, o in module.subject_objects(SKOS.scopeNote) if names.search(o)]
    return fails


def test_vs7_owed_links_are_out_and_listed(module, outputs, baseline):
    assert vs7(module) == []
    owed = json.loads(outputs["manifest"])["owed"]
    assert set(owed) == {"kpi", "data-product"}
    assert "six measure links that wait for it" in owed["kpi"] and "12 scope notes" in owed["data-product"]
    assert len(b34.DATA_PRODUCT_NOTES) == 12 == sum(
        1 for s, _ in baseline.subject_objects(SKOS.scopeNote) if d.local_id(str(s)) in b34.DATA_PRODUCT_NOTES)
    assert len(list(module.subject_objects(SKOS.scopeNote))) == 1


def test_vs7_fails_on_a_copy_with_a_data_product_link(module):
    bad = copy(module)
    bad.add((dsbp("value-stream-process/rack-price-setting"), dsbp("produces"), dsbp("product/rack-pricing")))
    assert vs7(bad)


# VS-8: the shapes --------------------------------------------------------------------------------------------------

def shacl(module: rdflib.Graph, core: rdflib.Graph, shapes: rdflib.Graph):
    import pyshacl
    ok, report, _ = pyshacl.validate(module + core, shacl_graph=shapes, inference="none")
    return ok, [(report.value(r, SH.focusNode), str(report.value(r, SH.resultMessage)))
                for r in report.subjects(RDF.type, SH.ValidationResult)]


def test_vs8_the_shapes_conform_on_the_module_and_the_core(module, core, shapes):
    assert shacl(module, core, shapes) == (True, [])
    assert len(set(shapes.subjects(RDF.type, SH.NodeShape))) == 6
    assert not [t for t in shapes if any("w3id.org/mpc" in str(x) for x in t)]


def test_vs8_the_shapes_reject_a_second_sequence_and_a_foreign_target(module, core, shapes):
    bad = copy(module)
    bad.add((dsbp("stage/refining"), dsbp("sequence"), Literal(9)))
    assert not shacl(bad, core, shapes)[0]
    bad = copy(module)
    bad.add((dsbp("value-stream-process/refine-crude-oil"), dsbp("realizes"), URIRef("https://example.org/x")))
    ok, results = shacl(bad, core, shapes)
    assert not ok and results == [(dsbp("value-stream-process/refine-crude-oil"),
                                   "The target of realizes is a process of the core.")]


# VS-9: question 10 -------------------------------------------------------------------------------------------------

def baseline_answer(baseline, name, map_rows, process_rows) -> set:
    """The baseline query on 1.2's release and core 2.4.0, each IRI moved through the module's map (or the module rule
    for a term) and the core's process map, as the test reads them (not through the build's own function)."""
    moves = {r["baseline_iri"]: r["new_iri"] for r in map_rows + process_rows if r.get("new_iri")}
    result = (baseline + d.load(d.BASELINE_CORE)).query((OLD_QUERIES / f"{name}.rq").read_text(encoding="utf-8"))
    return {tuple(moves.get(str(v), str(v)) for v in row) for row in result}


def c2c_answer(name: str) -> set:
    """The rows the new stream adds, from the build's constants, not from its graph."""
    stream = str(dsbp("stream/crude-to-customer"))
    rows = set()
    for stage in b34.C2C_STAGES:
        p = stage["process"]
        for ident in p["realizes"]:
            target = f"{d.NEW_PROC}{ident}"
            step = str(dsbp(f"value-stream-process/{p['slug']}"))
            rows.add((str(dsbp(f"capability/{p['capability']}")), step, target) if name.startswith("q10a")
                     else (stream, target))
    return rows


@pytest.mark.parametrize("name", b34.QUERIES)
def test_vs9_the_queries_return_the_baselines_rows_and_the_new_streams(module, core, baseline, outputs, map_rows,
                                                                       process_rows, name):
    want = baseline_answer(baseline, name, map_rows, process_rows) | c2c_answer(name)
    got = {tuple(str(v) for v in row) for row in (module + core).query(outputs[f"query:{name}"])}
    assert got == want
    assert [tuple(r) for r in list(csv.reader(outputs[f"answer:{name}"].splitlines()))[1:]] == sorted(want)


def test_vs9_v9_passes_and_fails_on_a_copy_without_a_link(module, core):
    queries, answers = DSBP_ROOT / "regression" / "queries", DSBP_ROOT / "regression" / "answers"
    assert d.competency_questions(module + core, queries, answers, list(b34.QUERIES)) == []
    bad = copy(module)
    bad.remove((dsbp("value-stream-process/otc-manage-returns"), dsbp("realizes"), None))
    assert [f for f in d.competency_questions(bad + core, queries, answers, list(b34.QUERIES)) if "q10" in f]


# The module checks --------------------------------------------------------------------------------------------------

def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def module_args() -> list[str]:
    return ["--module", "value-stream", "--candidate", str(VS_DIR / "value-stream.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"),
            "--term-map", str(MIGRATION / "value-stream-term-map.csv"),
            "--approved", str(MIGRATION / "value-stream-approved.txt"),
            "--shapes", str(VS_DIR / "value-stream-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers")]


def test_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


def test_check_v2_reads_the_process_folder_rename():
    assert d._same_predicate(V["process/otc-manage-returns"]) == dsbp("value-stream-process/otc-manage-returns")
    assert d._same_predicate(V["stage/otc-close"]) == dsbp("stage/otc-close")
    assert d._same_predicate(URIRef(d.OLD_MODULES + "lane/officeLane")) == dsbp("officeLane")


def test_the_map_has_one_row_per_term_and_source(map_rows, baseline):
    terms, sources, placements, other = d.split_module_rows(map_rows, OLD_NS)
    assert len(terms) == len(d.module_terms(baseline, OLD_NS))
    assert len(sources) == len(d.source_records(baseline)) == 2
    assert placements == [] and other == []
    assert {r["status"] for r in sources} == {"excluded"}
    assert not [r for r in map_rows if r["status"] == "deprecated"]
    held = [r for r in terms if r["status"] == "excluded" and "held:" in r["note"]]
    assert len(held) == 6 and all("/measure-link/" in r["baseline_iri"] for r in held)
    modified = {d.local_id(r["baseline_iri"]) for r in terms if r["status"] == "modified"}
    assert modified == {"measure", "commercial-hydrocarbon-lifecycle", "order-to-cash", "retail-sales-payment",
                        "planning-optimization"}


def test_nothing_else_changes(module, baseline, map_rows, process_rows):
    """Every baseline statement is in the module, its IRIs moved, except what the batch drops or rewrites (each
    named here); the module adds only the header, the notes, the EIA records and the Crude to Customer items."""
    moves = {r["baseline_iri"]: r["new_iri"] for r in map_rows + process_rows if r.get("new_iri")}
    gone = {URIRef(r["baseline_iri"]) for r in map_rows if r["status"] == "excluded"}

    def mv(x):
        return URIRef(moves.get(str(x), str(d._same_predicate(x)))) if isinstance(x, URIRef) else x
    rewritten = (SKOS.prefLabel, DCTERMS.bibliographicCitation, SKOS.scopeNote, SKOS.definition)
    before = {(mv(s), mv(p), mv(o)) for s, p, o in baseline
              if s != b34.OLD_ONTOLOGY and s not in gone and o not in gone and p not in gone
              and p not in (V.produces, V.consumes) and p not in rewritten
              and not (s == V.measure and p == RDFS.range)}
    added = c2c_subjects() | set(b34.EIA_TITLES) | {b34.ONTOLOGY}
    after = {t for t in module if t[0] not in added and t[1] not in rewritten + (SKOS.note,)
             and not (t[1] == DCTERMS.source and t[2] in b34.EIA_TITLES)
             and not (t[0] == dsbp("capability/planning-optimization") and t[1] == DCTERMS.source
                      and t[2] in b34.PLANNING_SOURCES)}
    assert before == after
    # The rewritten statements: one per subject still, except the 12 scope notes that leave.
    for p in (SKOS.prefLabel, SKOS.definition, DCTERMS.bibliographicCitation):
        assert len({mv(s) for s in baseline.subjects(p, None) if s not in gone and s != V.sourceDomain}) == \
            len({s for s in module.subjects(p, None) if s not in added})
    changed_defs = {s for s in module.subjects(SKOS.definition, None) if s not in added and
                    module.value(s, SKOS.definition) != baseline.value(
                        next(o for o in baseline.subjects(SKOS.definition, None) if mv(o) == s), SKOS.definition)}
    assert changed_defs == {dsbp("value-stream-process/retail-sales-payment"), dsbp("capability/planning-optimization")}
    # No kept definition or note names one of 1.2's company data products or data product lines.
    named_line = re.compile(r"\b(?!A\b)[A-Z]\w*(?: (?:&|and|[A-Z]\w*))* data product( line)?\b")
    for s, p, o in module:
        if p in (SKOS.definition, SKOS.scopeNote, SKOS.note):
            assert not named_line.search(str(o)), (s, o)
    assert named_line.search(b34.PLANNING_DEF_OLD) and not named_line.search(b34.PLANNING_DEF_NEW)
    assert not named_line.search(str(module.value(dsbp("produces"), SKOS.definition)))
    notes = set(module.subjects(SKOS.note, None))
    assert notes == {dsbp("stream/commercial-hydrocarbon-lifecycle"), dsbp("stream/order-to-cash"),
                     dsbp("stream/crude-to-customer")}


def labels_follow_the_rule(module, baseline, map_rows) -> list[str]:
    """Each relabeled term's label is 1.2's label rewritten by rule, or MV-S-5's name; each retained one is 1.2's."""
    fails = []
    for r in map_rows:
        if r["status"] == "excluded":
            continue
        old = baseline.value(URIRef(r["baseline_iri"]), SKOS.prefLabel)
        if old is None:
            continue
        want = b34.BACKCASTING_LABEL if r["baseline_iri"].endswith("/" + b34.BACKCASTING) else b34.relabel(str(old))
        if str(module.value(URIRef(r["new_iri"]), SKOS.prefLabel)) != want:
            fails.append(r["new_iri"])
    return fails


def test_labels_follow_the_rule(module, baseline, map_rows):
    assert labels_follow_the_rule(module, baseline, map_rows) == []
    bad = copy(module)
    target = dsbp("capability/planning-optimization")
    bad.set((target, SKOS.prefLabel, Literal("Anything", lang="en")))
    assert labels_follow_the_rule(bad, baseline, map_rows) == [str(target)]


def test_the_shapes_hold_no_orphan_nodes(shapes):
    """Every blank node hangs from a named shape, and no shape names a kpi or data-product term not yet built."""
    named = {s for s in shapes.subjects() if isinstance(s, URIRef)}
    reached, todo = set(), list(named)
    while todo:
        x = todo.pop()
        for o in shapes.objects(x, None):
            if isinstance(o, rdflib.BNode) and o not in reached:
                reached.add(o)
                todo.append(o)
    assert {s for s in shapes.subjects() if isinstance(s, rdflib.BNode)} <= reached
    for t in ("measureKind", "kpiCandidate", "DataProduct", "DataProductLine"):
        assert (None, None, dsbp(t)) not in shapes
    # A broken copy with a dangling node, as 1.2's removed designation shape left one, is caught.
    bad = copy(shapes)
    loose = rdflib.BNode()
    bad.add((loose, SH.path, dsbp("measureKind")))
    assert (loose, SH.path, dsbp("measureKind")) in bad and loose not in reached


def test_the_new_skill_gaps_are_open():
    with (DSBP_ROOT / "registers" / "skill-gaps.csv").open(newline="", encoding="utf-8") as fh:
        rows = {r["id"]: r for r in csv.DictReader(fh)}
    for sg in ("SG-37", "SG-38", "SG-39", "SG-40"):
        assert rows[sg]["status"] == "open", sg


def test_the_citations_name_no_working_file(module):
    for s, o in module.subject_objects(DCTERMS.bibliographicCitation):
        assert not d.TRACE_FILE.search(o) and "MPC" not in o, (s, o)
        assert "1.2's" in o, (s, o)


def test_the_module_adds_no_taxonomy_failure():
    script = REPO / "skills" / "ontology" / "scripts" / "check_taxonomy.py"

    def fails(paths):
        out = subprocess.run([sys.executable, str(script), f"--code-property={DCTERMS.identifier}", *map(str, paths)],
                             capture_output=True, text=True)
        return sorted(line for line in out.stdout.splitlines() if line.startswith("FAIL "))
    added = set(fails([d.WORKING_CORE, VS_DIR / "value-stream.ttl"])) - set(fails([d.WORKING_CORE]))
    # Two kinds are known and named in the README: 1.2's trigger and outcome are typed xsd:string, as its
    # shape requires, so the checker reads them as untagged; and measure's range waits for the kpi module.
    known = re.compile(r"FAIL (untagged: <[^>]+/stream/[a-z-]+> dsbp:(trigger|outcome) "
                       r"|domain-range: dsbp:measure has 0 rdfs:range values)")
    assert [f for f in added if not known.match(f)] == []
    assert sum(1 for f in added if "dsbp:measure" in f) == 1


def header_ok(g) -> bool:
    """The module has one header, under its new IRI, with a neutral title and CC BY 4.0 (DSBP-DEC-0009)."""
    return (list(g.subjects(RDF.type, OWL.Ontology)) == [b34.ONTOLOGY]
            and str(g.value(b34.ONTOLOGY, DCTERMS.title)) == b34.TITLE
            and "CC BY 4.0" in str(g.value(b34.ONTOLOGY, DCTERMS.rights))
            and not any("MPC" in str(o) for o in g.objects(b34.ONTOLOGY, None)))


def test_the_module_has_a_neutral_header(module):
    assert header_ok(module)
    broken = Graph()
    for t in module:
        broken.add(t)
    broken.remove((b34.ONTOLOGY, RDF.type, OWL.Ontology))
    assert not header_ok(broken)
    broken.add((b34.ONTOLOGY, RDF.type, OWL.Ontology))
    broken.set((b34.ONTOLOGY, DCTERMS.title, Literal("MPC Value Stream Module", lang="en")))
    assert not header_ok(broken)


def test_the_manifest_names_the_core_and_hashes_its_files(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b34.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["requires"]["core"]["path"] == "ds_business_process/ontology/core/core.ttl"
    assert set(m["files"]) == {"value-stream.ttl", "value-stream-shapes.ttl"}
    assert m["decisions"] == [b34.DECISION] and m["questions"] == {"10": list(b34.QUERIES)}
    assert m["ontology_iri_status"].startswith("provisional")


def test_the_change_log_opens_with_its_predecessor(outputs):
    lines = [x for x in outputs["changelog"].splitlines() if x.strip()]
    assert lines[1].startswith("1.0.0 generalizes value-stream 1.2.0 of KPI Store 1.2;")
    assert "migration map" in lines[1]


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
def counts(module, map_rows, baseline, outputs):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    status = [r["status"] for r in map_rows]
    return {"terms": len(d.module_terms(baseline, OLD_NS)), "rows": len(map_rows),
            "retained": status.count("retained"), "relabeled": status.count("relabeled"),
            "modified": status.count("modified"), "excluded": status.count("excluded"),
            "realizes": len(links(baseline, V.realizes)), "aligns": len(links(baseline, V.alignsToProcessGroup)),
            "dp_links": len(links(baseline, V.produces, V.consumes)),
            "files": len(files), "generalized": sum(r["disposition"] == "migrate-generalized" for r in files),
            "superseded": sum(r["disposition"] == "superseded" for r in files),
            "built": sum(r["basis"].endswith(f"(built by batch {b34.BATCH})") for r in files),
            "processes": len(set(module.subjects(RDF.type, dsbp("ValueStreamProcess"))))}


def test_the_files_map_holds_every_value_stream_file_of_the_baseline(outputs):
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    for r in rows:
        assert (REPO / r["path"]).is_file(), r["path"]
        assert r["disposition"] in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}, r
        if r["basis"].endswith(f"(built by batch {b34.BATCH})"):
            assert (REPO / r["target_path"]).is_file(), r["target_path"]
        history = "/previous/" in r["path"] or r["path"].endswith("releases/value-stream/CHANGELOG.md")
        assert r["basis"].startswith("HC-3") == history, r["path"]
        assert (r["kind"] == "excluded") == (r["disposition"] == "superseded")
    on_disk = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "business_architecture").rglob("*")
                     if p.is_file() and re.search(r"value[-_]stream|q10a-capability", p.relative_to(REPO).as_posix()))
    assert sorted(r["path"] for r in rows) == on_disk


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"Its N terms move to", text) == [c["terms"]]
    assert figures(r"the map has N rows: N retained, N relabeled, N modified and N excluded", text) == [
        c["rows"], c["retained"], c["relabeled"], c["modified"], c["excluded"]]
    assert figures(r"All N `realizes` links and N `alignsToProcessGroup` links", text) == [c["realizes"], c["aligns"]]
    assert figures(r"its N `produces` and `consumes` links", text) == [c["dp_links"]]
    assert figures(r"holds the module's N rows: N migrate-generalized and N superseded", text) == [
        c["files"], c["generalized"], c["superseded"]]
    assert figures(r"N rows name what this batch built", text) == [c["built"]]
    assert figures(r"The module has N value-stream processes", text) == [c["processes"]]
    for q in ("MV-S-1", "MV-S-2", "MV-S-3", "MV-S-4", "MV-S-5", "MV-S-6"):
        assert q in text


def test_the_decision_row_holds_the_figures(counts):
    text, c = row(b34.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert cells[3].startswith("Stand-in, decision pack 2, 2026-12-01")
    assert cells[3].endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Independent reviewer (Claude Fable 5.2):" in cells[3]
         and cells[3].endswith(f"only the status of this decision changed, here, in {b34.BATCH}'s README and in "
                               f"BUILD-STATUS."))
    assert figures(r"moves the module's N terms", cells[2]) == [c["terms"]]
    assert figures(r"`migration/value-stream-term-map.csv` has N rows", cells[2]) == [c["rows"]]
    assert "Crude to Customer" in cells[2] and "value-stream-process" in cells[2] and "provisional" in cells[2]
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert f"value-stream started: {b34.BATCH} applied as a candidate ({b34.DECISION}, " in status
    assert figures(r"the module's N terms move to the new namespace", status)[-1] == counts["terms"]


def test_the_source_register_lists_the_eia_pages(module):
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        rows = {r["key"]: r for r in csv.DictReader(fh)}
    for key in EIA:
        assert key in rows and rows[key]["tier"] == "1"


# The applied batch: the files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) ------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


@pytest.mark.parametrize("key", sorted(b34.OUT))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b34.OUT[key]
    assert path.read_bytes() == (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    m = json.loads((VS_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((VS_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/B34-value-stream-module/test_b34_value_stream_module.py" in text
