"""Tests for batch B29, the lane module brought across through new-module.md, written before the module was built
(validation first, DSBP-DEC-0011).

The owner chose "Same shape, new home" (decision card of 2026-12-01): keep the office-lane property and its 4 lanes,
re-point the 7 processes they place, and deprecate nothing. The tests L-1 to L-7 come from the module research
(`research/modules/lane.md`, section 6); each is shown failing on a broken copy.

* L-1 no IRI under https://w3id.org/mpc/ and no company term in the module, its shapes or its manifest.
* L-2 exactly 7 placements, each on a process of the working core, each paired one to one with its baseline placement.
* L-3 each placed process keeps its lane.
* L-4 no descendant of a placed process has a lane (no inheritance), found by following the parent links.
* L-5 each lane has one label, one notation, one definition and a complete public source with a recorded quotation,
  and cites no internal source.
* L-6 the shapes conform on the module and the working core, and reject a process in two lanes.
* L-7 question 9's queries return the lanes and counts the baseline's queries return, moved through the maps.
* The module passes checks V1 to V9 in module mode; the module adds no failure to check_taxonomy.py.
* The README, the decision row, BUILD-STATUS and the source register state the figures, each computed from the data.
* The written files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050), and scripts/check.sh runs this test.
  (Note of 2026-12-03: batch B52's test compares the module and the manifest now, DSBP-DEC-0132; B52's build adds
  one scope note to this build's module. This test still compares the other written files.)
"""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b29_build_candidate", HERE / "build_candidate.py")
b29 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b29)

OLD_NS = d.module_namespace("lane")
OLD_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
LANES = {"front-office": "Front Office", "middle-office": "Middle Office", "back-office": "Back Office",
         "operations": "Operations"}
PLACED = {"DSBP-P-000230": "front-office", "DSBP-P-000263": "middle-office", "DSBP-P-000295": "operations",
          "DSBP-P-000305": "back-office", "DSBP-P-000359": "operations", "DSBP-P-000377": "operations",
          "DSBP-P-000390": "operations"}
CCRO = URIRef("https://www.sec.gov/Archives/edgar/data/67646/000119312503054119/dex991.htm")
QUOTES = {
    "front-office": "The front office (the trading group and any other party that can commit the company to a "
                    "transaction) executes the company’s risk taking and risk mitigation strategies.",
    "middle-office": "The middle office is responsible for maintaining the overall control environment and assessing "
                     "compliance with the risk policy.",
    "back-office": "Back-office functions include processes in support of the front office such as accounting, "
                   "invoicing, dispute resolution, check-outs, actualization, accounts receivable, accounts payable, "
                   "tax reporting, financial reporting (including disclosures), and contract administration.",
    "operations": "The logistics process comprises of scheduling the movement of a physical commodity from point A to "
                  "point B.",
}
TAXONOMY = REPO / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
# B28's taxonomy-known.csv: TX-3's 2 and TX-4's 2. Since B268 (DSBP-DEC-0428) the working Core's creator is an agent,
# not the untagged literal TX-3 counted, so one of TX-3's two is gone.
CORE_TAXONOMY_FAILS = 3


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.MODULE_BASELINES["lane"])


@pytest.fixture(scope="module")
def core():
    return d.load(d.WORKING_CORE)


@pytest.fixture(scope="module")
def outputs():
    return b29.build()


@pytest.fixture(scope="module")
def module(outputs):
    g = rdflib.Graph()
    g.parse(data=outputs["module"], format="turtle")
    return g


@pytest.fixture(scope="module")
def shapes(outputs):
    g = rdflib.Graph()
    g.parse(data=outputs["shapes"], format="turtle")
    return g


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


def lane(slug: str) -> URIRef:
    return URIRef(f"{d.DSBP}lane/{slug}")


def proc(ident: str) -> URIRef:
    return URIRef(f"{d.NEW_PROC}{ident}")


# L-1: no old namespace or company name ----------------------------------------------------------------------------

def l1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    return fails + d.company_neutral(module, register=V5_REGISTER)


def test_l1_no_old_namespace_or_company_name(module, outputs):
    assert l1(module, [outputs["module"], outputs["shapes"], outputs["manifest"]]) == []


def test_l1_fails_on_a_copy_with_the_old_title(module, outputs):
    bad = copy(module)
    bad.add((b29.ONTOLOGY, DCTERMS.title, Literal("MPC Lane Module", lang="en")))
    assert any("'MPC'" in f for f in l1(bad, []))
    assert l1(module, [outputs["manifest"].replace(b29.ONTOLOGY, str(OLD_NS).rstrip("/"))])


# L-2: 7 placements, paired one to one -----------------------------------------------------------------------------

def l2(module: rdflib.Graph, core: rdflib.Graph, map_rows: list[dict], baseline: rdflib.Graph) -> list[str]:
    fails = []
    placed = sorted(module.subjects(d.DSBP.officeLane, None), key=str)
    if len(placed) != 7 or len(set(placed)) != 7:
        fails.append(f"{len(placed)} placements, not 7")
    procs = d.processes(core)
    fails += [f"{p} is not a process of the working core" for p in placed if p not in procs]
    rows = [r for r in map_rows if r["baseline_iri"].startswith(d.OLD_PROC)]
    olds = {str(s) for s in baseline.subjects(OLD_NS.officeLane, None)}
    if sorted(r["baseline_iri"] for r in rows) != sorted(olds):
        fails.append("the map's placement rows are not the baseline's placements, one each")
    if sorted(r["new_iri"] for r in rows) != sorted(map(str, placed)):
        fails.append("the map's placement rows are not the module's placements, one each")
    return fails


def test_l2_seven_placements_paired_one_to_one(module, core, map_rows, baseline, process_rows):
    assert l2(module, core, map_rows, baseline) == []
    assert d.placements_moved(baseline, d.split_module_rows(map_rows, OLD_NS)[2], module, process_rows) == []
    assert {str(p) for p in module.subjects(d.DSBP.officeLane, None)} == {str(proc(p)) for p in PLACED}


def test_l2_fails_on_a_copy_with_one_placement_dropped(module, core, map_rows, baseline, process_rows):
    bad = copy(module)
    bad.remove((proc("DSBP-P-000390"), None, None))
    assert "6 placements, not 7" in l2(bad, core, map_rows, baseline)
    assert d.placements_moved(baseline, d.split_module_rows(map_rows, OLD_NS)[2], bad, process_rows)


# L-3: each process keeps its lane ---------------------------------------------------------------------------------

def l3(module: rdflib.Graph, baseline: rdflib.Graph, process_rows: list[dict]) -> list[str]:
    to_new = d.old_to_new(process_rows)
    want = {to_new[str(s)]: str(o).rsplit("/", 1)[1] for s, o in baseline.subject_objects(OLD_NS.officeLane)}
    got = {str(s): str(o).rsplit("/", 1)[1] for s, o in module.subject_objects(d.DSBP.officeLane)}
    return [] if want == got else [f"lanes differ: {sorted(set(want.items()) ^ set(got.items()))}"]


def test_l3_each_process_keeps_its_lane(module, baseline, process_rows):
    assert l3(module, baseline, process_rows) == []
    counts = {}
    for _, o in module.subject_objects(d.DSBP.officeLane):
        counts[str(o).rsplit("/", 1)[1]] = counts.get(str(o).rsplit("/", 1)[1], 0) + 1
    assert counts == {"front-office": 1, "middle-office": 1, "back-office": 1, "operations": 4}


def test_l3_fails_on_a_copy_with_two_lanes_swapped(module, baseline, process_rows):
    bad = copy(module)
    bad.set((proc("DSBP-P-000230"), d.DSBP.officeLane, lane("back-office")))
    bad.set((proc("DSBP-P-000305"), d.DSBP.officeLane, lane("front-office")))
    assert l3(bad, baseline, process_rows)


# L-4: no inheritance ----------------------------------------------------------------------------------------------

def descendants(core: rdflib.Graph, top: URIRef) -> set:
    """Every process below ``top``, by following skos:broader links, never by a code prefix (generalization.md,
    rule 11)."""
    out, todo = set(), [top]
    while todo:
        x = todo.pop()
        for child in core.subjects(SKOS.broader, x):
            if child not in out:
                out.add(child)
                todo.append(child)
    return out


def l4(module: rdflib.Graph, core: rdflib.Graph) -> list[str]:
    placed = set(module.subjects(d.DSBP.officeLane, None))
    return [f"{c} inherits a lane from {p}" for p in sorted(placed, key=str) for c in sorted(descendants(core, p), key=str)
            if (c, d.DSBP.officeLane, None) in module]


def test_l4_no_descendant_has_a_lane(module, core):
    assert l4(module, core) == []
    assert sum(len(descendants(core, proc(p))) for p in PLACED) > 0  # the check reads real subtrees


def test_l4_fails_on_a_copy_that_gives_a_child_a_lane(module, core):
    child = sorted(core.subjects(SKOS.broader, proc("DSBP-P-000305")), key=str)[0]
    bad = copy(module)
    bad.add((child, d.DSBP.officeLane, lane("back-office")))
    assert l4(bad, core)


# L-5: each lane's label, notation, definition and public source ---------------------------------------------------

def read_quotes() -> dict:
    with (HERE / "quotes.csv").open(newline="", encoding="utf-8") as fh:
        return {r["lane"]: r for r in csv.DictReader(fh)}


def read_sources() -> dict:
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as fh:
        return {r["key"]: r for r in csv.DictReader(fh)}


def l5(module: rdflib.Graph) -> list[str]:
    fails = []
    quotes, sources = read_quotes(), read_sources()
    for slug, label in LANES.items():
        c = lane(slug)
        for p in (SKOS.prefLabel, SKOS.notation, SKOS.definition):
            if len(list(module.objects(c, p))) != 1:
                fails.append(f"{slug} has {len(list(module.objects(c, p)))} {d.local_id(str(p))}")
        if list(module.objects(c, SKOS.prefLabel)) != [Literal(label, lang="en")]:
            fails.append(f"{slug}'s label changed")
        cited = list(module.objects(c, DCTERMS.source))
        public = [s for s in cited if not d._public(module, s)]
        if not public:
            fails.append(f"{slug} cites no complete public source")
        q = quotes.get(slug)
        if q is None or sources[q["source"]]["url"] not in map(str, public) or not q["quote"].strip():
            fails.append(f"{slug} has no recorded quotation from a source it cites")
        internal = [s for s in cited if str(s).startswith(d.OLD_SOURCE) or d.INTERNAL_IRI.search(str(s))]
        fails += [f"{slug} cites the internal source {s}" for s in internal]
    return fails


def test_l5_each_lane_has_its_label_notation_definition_and_public_source(module):
    assert l5(module) == []


def test_l5_fails_on_a_copy_without_the_ccro_source(module):
    bad = copy(module)
    bad.remove((None, DCTERMS.source, CCRO))
    assert len(l5(bad)) == 2 * len(LANES)


def test_the_quotations_are_pinned_in_full():
    quotes = read_quotes()
    assert {k: r["quote"] for k, r in quotes.items()} == QUOTES
    assert {r["source"] for r in quotes.values()} == {"ccro-gc-2002"}
    assert read_sources()["ccro-gc-2002"]["url"] == str(CCRO)
    for r in quotes.values():
        assert r["section"].strip() and "2026-12-01" in r["how_read"]


# L-6: the shapes ----------------------------------------------------------------------------------------------------

def shacl(module: rdflib.Graph, core: rdflib.Graph, shapes: rdflib.Graph):
    import pyshacl
    ok, report, _ = pyshacl.validate(module + core, shacl_graph=shapes, inference="none")
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    results = [(report.value(r, SH.focusNode), str(report.value(r, SH.resultMessage)), report.value(r, SH.resultSeverity))
               for r in report.subjects(RDF.type, SH.ValidationResult)]
    return ok, results


def test_l6_the_shapes_conform_on_the_module_and_the_core(module, core, shapes):
    assert shacl(module, core, shapes) == (True, [])
    assert len(set(shapes.subjects(RDF.type, rdflib.Namespace("http://www.w3.org/ns/shacl#").NodeShape))) == 3


def test_l6_the_shapes_reject_a_process_in_two_lanes(module, core, shapes):
    bad = copy(module)
    bad.add((proc("DSBP-P-000230"), d.DSBP.officeLane, lane("middle-office")))
    ok, results = shacl(bad, core, shapes)
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    assert not ok
    assert results == [(proc("DSBP-P-000230"), "A process sits in at most one office lane.", SH.Violation)]


# L-7: question 9's answers ----------------------------------------------------------------------------------------

def baseline_answer(baseline: rdflib.Graph, name: str, map_rows: list[dict], process_rows: list[dict]) -> list:
    """The baseline query on 1.2's lane release and core 2.4.0, each IRI moved through the module's map and the
    core's process map, as the test reads them (not through the build's own function)."""
    moves = {r["baseline_iri"]: r["new_iri"] for r in map_rows + process_rows if r.get("new_iri")}
    result = (baseline + d.load(d.BASELINE_CORE)).query((OLD_QUERIES / f"{name}.rq").read_text(encoding="utf-8"))
    return sorted(tuple(moves.get(str(v), str(v)) for v in row) for row in result)


@pytest.mark.parametrize("name", b29.QUERIES)
def test_l7_the_queries_return_the_baselines_lanes_and_counts(module, core, baseline, outputs, map_rows, process_rows,
                                                              name):
    want = baseline_answer(baseline, name, map_rows, process_rows)
    got = sorted(tuple(str(v) for v in row) for row in (module + core).query(outputs[f"query:{name}"]))
    assert got == want
    assert list(csv.reader(outputs[f"answer:{name}"].splitlines()))[1:] == [list(r) for r in want]


def test_l7_v9_passes_on_the_module_and_fails_on_a_copy_without_a_lane(module, core, tmp_path):
    queries, answers = DSBP_ROOT / "regression" / "queries", DSBP_ROOT / "regression" / "answers"
    # Only the lane's own questions, as its manifest lists them: the folder holds other modules' queries too (B30).
    only = d.module_questions(LANE_DIR / "lane.ttl")
    assert only == sorted(b29.QUERIES)
    assert d.competency_questions(module + core, queries, answers, only) == []
    bad = copy(module)
    bad.remove((lane("middle-office"), None, None))
    fails = d.competency_questions(bad + core, queries, answers, only)
    assert [f for f in fails if "q09b-thin-lanes" in f]


# The module checks --------------------------------------------------------------------------------------------------

def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


LANE_DIR = DSBP_ROOT / "ontology" / "lane"
MIGRATION = DSBP_ROOT / "migration"


def module_args() -> list[str]:
    return ["--module", "lane", "--candidate", str(LANE_DIR / "lane.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"), "--term-map", str(MIGRATION / "lane-term-map.csv"),
            "--approved", str(MIGRATION / "lane-approved.txt"), "--shapes", str(LANE_DIR / "lane-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers")]


def test_the_module_passes_checks_v1_to_v9(capsys):
    skip = [] if java_works() and importlib.util.find_spec("owlready2") else ["--skip", "V8"]
    assert d.main(module_args() + skip) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


def test_the_map_has_one_row_per_term_source_and_placement(map_rows, baseline):
    terms, sources, placements, other = d.split_module_rows(map_rows, OLD_NS)
    assert len(terms) == len(d.module_terms(baseline, OLD_NS)) == 7
    assert len(sources) == len(d.source_records(baseline)) == 1
    assert len(placements) == len(set(baseline.subjects(OLD_NS.officeLane, None))) == len(PLACED)
    assert other == []
    assert [r["status"] for r in sources] == ["excluded"]
    assert {r["status"] for r in terms + placements} == {"retained"}
    assert not [r for r in map_rows if r["status"] == "deprecated"]


def test_nothing_else_changes(module, baseline, map_rows, process_rows):
    """Every baseline statement is in the module, its IRIs moved, except the header, the internal list and the three
    rewritten citations; the module adds only the header, the CCRO record and its citations."""
    moves = {r["baseline_iri"]: r["new_iri"] for r in map_rows + process_rows if r.get("new_iri")}

    def mv(x):
        if isinstance(x, URIRef):
            return URIRef(moves.get(str(x), str(d._same_predicate(x))))
        return x
    before = {(mv(s), mv(p), mv(o)) for s, p, o in baseline
              if s not in (b29.OLD_ONTOLOGY, b29.OLD_SOURCE) and o != b29.OLD_SOURCE
              and p != DCTERMS.bibliographicCitation}
    after = {t for t in module if t[0] not in (b29.ONTOLOGY, CCRO) and t[2] != CCRO
             and t[1] not in (DCTERMS.bibliographicCitation, SKOS.note)}
    assert before == after
    assert not list(baseline.triples((None, SKOS.note, None)))
    cited = set(module.subjects(DCTERMS.source, CCRO))
    assert cited == {lane(s) for s in LANES} | {d.DSBP.OfficeLane, d.DSBP.OfficeLanes}


def test_the_notes_say_what_the_paper_does_and_does_not_support(module):
    """Review round 1, B2: the class, the code list and the operations lane each carry a note on the paper's three
    offices, logistics in the front office and actualization in the back office."""
    notes = {s: str(o) for s, o in module.subject_objects(SKOS.note)}
    assert set(notes) == {d.DSBP.OfficeLane, d.DSBP.OfficeLanes, lane("operations")}
    for note in notes.values():
        assert "three offices" in note or "no operations office" in note
        assert "front office" in note and "back office" in note and "actualization" in note
        assert "the owner's choice recorded in DSBP-DEC-0102" in note and "is owed" in note
    assert "DSBP-P-000295" in notes[lane("operations")] and "below the evidence rule" in notes[d.DSBP.OfficeLane]


def test_the_ccro_paper_is_a_supporting_source_only():
    """Review round 1, B1: the CCRO row has tier 4, as in 1.2's pricing, market data and risk evidence (DP-10)."""
    assert read_sources()["ccro-gc-2002"]["tier"] == "4"
    assert "supporting only" in read_sources()["ccro-gc-2002"]["kind"]
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        assert {r["key"]: r for r in csv.DictReader(fh)}["ccro-gc-2002"]["tier"] == "4"


def read_definition_terms() -> list[dict]:
    with (HERE / "definition-terms.csv").open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_each_lanes_definition_terms_are_checked_against_the_paper(module):
    """Review round 1, M5: every term of each lane's definition, and whether the paper names it for that lane."""
    rows = read_definition_terms()
    assert {r["lane"] for r in rows} == set(LANES)
    for r in rows:
        assert r["named_by_paper"] in {"yes", "no", "another office"}, r
        definition = str(module.value(lane(r["lane"]), SKOS.definition)).lower()
        assert all(w.strip(",") in definition for w in r["term"].lower().split() if len(w) > 3), r["term"]
        if r["named_by_paper"] != "no":
            assert r["where"].strip() and r["passage"].strip(), r


def taxonomy_failures(paths: list[Path]) -> list[str]:
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", *map(str, paths)],
                         capture_output=True, text=True)
    return [line for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_the_module_adds_no_taxonomy_failure():
    assert len(taxonomy_failures([d.WORKING_CORE])) == CORE_TAXONOMY_FAILS
    with_lane = taxonomy_failures([d.WORKING_CORE, LANE_DIR / "lane.ttl"])
    assert sorted(with_lane) == sorted(taxonomy_failures([d.WORKING_CORE]))


def test_the_manifest_names_the_core_and_hashes_its_files(outputs):
    m = json.loads(outputs["manifest"])
    assert m["ontology_iri"] == str(b29.ONTOLOGY) and m["release_candidate"] is True and m["approved_by"] is None
    assert m["requires"]["core"]["path"] == "ds_business_process/ontology/core/core.ttl"
    assert set(m["files"]) == {"lane.ttl", "lane-shapes.ttl"}
    assert "quotes.csv" not in m["files"] and "not CC BY 4.0" in m["quotations"]
    assert m["decisions"] == [b29.DECISION]
    assert m["questions"] == {"9": list(b29.QUERIES)}
    assert m["ontology_iri_status"].startswith("provisional")
    assert "tier 4" in m["evidence"] and "below the evidence rule" in m["evidence"]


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
def counts(module, map_rows, baseline, process_rows, outputs):
    files = list(csv.DictReader(outputs["files"].splitlines()))
    basis = [r["basis"] for r in files]
    placed_new = {r["new_iri"] for r in map_rows if r["baseline_iri"].startswith(d.OLD_PROC)}
    statuses = [r["status"] for r in process_rows if r["new_iri"] in placed_new]
    return {"terms": len(d.module_terms(baseline, OLD_NS)), "lanes": len(LANES),
            "placements": len(placed_new), "rows": len(map_rows), "files": len(files),
            "generalized": sum(r["disposition"] == "migrate-generalized" for r in files),
            "superseded": sum(r["disposition"] == "superseded" for r in files),
            "as_is": sum(r["disposition"] == "migrate-as-is" for r in files),
            "built": sum(b.endswith("(built by batch B29)") for b in basis),
            "later": sum("written with the module's first release" in b for b in basis),
            "history": basis.count("Owner release-history card HC-3 (2026-12-02)"),
            "named": sum(r["named_by_paper"] == "yes" for r in read_definition_terms()),
            "unnamed": sum(r["named_by_paper"] == "no" for r in read_definition_terms()),
            "elsewhere": sum(r["named_by_paper"] == "another office" for r in read_definition_terms()),
            "retained": statuses.count("retained"), "relabeled": statuses.count("relabeled"),
            "operations": sum(1 for _, o in module.subject_objects(d.DSBP.officeLane) if str(o).endswith("operations"))}


DRAFT_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis", "company_terms", "env_names",
                 "old_ns_iris", "credential_like"]  # the header of the full files map's draft (wave 1)


def test_the_files_map_holds_every_lane_file_of_the_baseline(outputs):
    """Review round 1, B3: the module's rows in the draft's columns and disposition values, none pending; each row
    built by this batch names a target that exists, and the protected predecessor retains the release history under owner card HC-3."""
    assert outputs["files"].splitlines()[0].split(",") == DRAFT_COLUMNS
    assert b29.OUT["files"].name == "lane-files.csv" and not (DSBP_ROOT / "migration" / "files.csv").exists()
    rows = list(csv.DictReader(outputs["files"].splitlines()))
    for r in rows:
        assert (REPO / r["path"]).is_file(), r["path"]
        assert r["disposition"] in {"migrate-as-is", "migrate-generalized", "superseded", "exclude"}, r
        assert "pending" not in r["disposition"]
        if r["basis"].endswith("(built by batch B29)"):
            assert (REPO / r["target_path"]).is_file(), r["target_path"]
        history = "/previous/" in r["path"] or r["path"].endswith("releases/lane/CHANGELOG.md")
        assert (r["basis"] == "Owner release-history card HC-3 (2026-12-02)") == history, r["path"]
        assert bool(r["target_path"]) != history and (r["kind"] == "excluded") == (r["disposition"] == "superseded")
    # Review round 2, N2: the process authority's list of the lanes migrates as it is, as the draft has it.
    lanes_json = next(r for r in rows if r["path"].endswith("business_process/office_lanes.json"))
    assert (lanes_json["disposition"], lanes_json["kind"], lanes_json["target_path"]) == (
        "migrate-as-is", "as-is", "ds_business_process/process-authority/office_lanes.json")
    assert "not built by batch B29" in lanes_json["basis"] and "three migrating files read it" in lanes_json["basis"]
    on_disk = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "business_architecture").rglob("*")
                     if p.is_file() and "lane" in p.relative_to(REPO).as_posix().lower())
    assert sorted(r["path"] for r in rows) == on_disk


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert '"Same shape, new home"' in text and '"Generic lane pattern now"' in text
    assert ("Keep the office-lane property and its 4 lanes, re-point the 7 processes they place, and deprecate "
            "nothing.") in text
    assert figures(r"Its N terms move to", text) == [c["terms"]]
    assert figures(r"The N placements move to", text) == [c["placements"]]
    assert figures(r"The core keeps all N processes: N retained and N relabeled", text) == [
        c["placements"], c["retained"], c["relabeled"]]
    assert figures(r"holds the module's N rows: N migrate-generalized, N superseded and N migrate-as-is", text) == [
        c["files"], c["generalized"], c["superseded"], c["as_is"]]
    assert figures(r"N rows name what this batch built, N wait for the module's first release, N migrates as it is "
                   r"with the process authority, and N are 1.2's release history", text) == [
        c["built"], c["later"], c["as_is"], c["history"]]
    assert "The count columns" in text
    assert figures(r"Of the N terms in the lanes' definitions, the paper names N for the lane, N for another office, "
                   r"and N not at all", text) == [c["named"] + c["elsewhere"] + c["unnamed"], c["named"],
                                                   c["elsewhere"], c["unnamed"]]
    for r in read_definition_terms():
        assert f"| {r['term']} |" in text
    assert "below the evidence rule" in text and "Evidence owed for each lane" in text
    assert "ecfr-17-23-600" in text and "Item 7A" in text
    assert "three or more independent companies" in text and "went to the owner in the project thread on 2026-12-01" in text
    assert figures(r"the map has N rows", text) == [c["rows"]]
    for slug in PLACED.values():
        assert slug.replace("-", " ") in text
    for p in PLACED:
        assert f"| {p} |" in text


def test_the_decision_row_holds_the_choice_and_figures(counts):
    text, c = row(b29.DECISION), counts
    cells = text.split(" | ")
    assert cells[2].endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    owner = cells[3]
    assert owner.startswith('Owner, on the decision card of 2026-12-01 in the project thread: chose "Same shape, new '
                            'home" to the question "How should the lane module come across to the new namespace?"')
    assert ('"Keep the office-lane property and its 4 lanes, re-point the 7 processes they place, and deprecate '
            'nothing."') in owner
    # Once decided, the independent reviewer's record follows the owner's words (DSBP-DEC-0055).
    assert owner.endswith("Applying it: delegated under DSBP-DEC-0040.") or \
        ("Applying it: delegated under DSBP-DEC-0040. Independent reviewer (Claude Fable 5.2):" in owner
         and "The merge follow-up recorded the decision status" in owner
         and "card HC-3 later supplied the release-history disposition" in owner)
    assert figures(r"moves the module's N terms", cells[2]) == [c["terms"]]
    assert figures(r"re-points its N placements", cells[2]) == [c["placements"]]
    assert figures(r"`migration/lane-term-map.csv` has N rows", cells[2]) == [c["rows"]]
    assert figures(r"`migration/lane-files.csv` holds the module's N rows: N migrate-generalized, N superseded and "
                   r"N migrate-as-is", cells[2]) == [c["files"], c["generalized"], c["superseded"], c["as_is"]]
    assert figures(r"N of them stay in the protected predecessor under owner card HC-3", cells[2]) == [c["history"]]
    assert "below the evidence rule" in cells[2] and "Same shape, new home" in cells[2]
    assert "three offices" in cells[2] and "DSBP-P-000295" in cells[2] and "provisional" in cells[2]
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert "lane started: B29 applied as a candidate (DSBP-DEC-0102, " in status
    assert figures(r"the module's N terms move to the new namespace and its N placements are re-pointed",
                   status) == [counts["terms"], counts["placements"]]
    assert "`migration/lane-files.csv`" in status and "`migration/files.csv` starts" not in status
    assert "below the evidence rule" in status
    assert "went to the owner in the project thread on 2026-12-01" in status


def test_the_source_register_lists_the_ccro_paper_with_its_citations(module):
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        rows = {r["key"]: r for r in csv.DictReader(fh)}
    assert rows["ccro-gc-2002"]["address"] == str(CCRO)
    assert int(rows["ccro-gc-2002"]["cited_by"]) >= len(set(module.subjects(DCTERMS.source, CCRO))) > 0


# The applied batch: the files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) ------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


HISTORICAL_MIGRATION_HASHES = {
    "approved": "c63b8de5c16cfc38973d4271184f114367f7e1600f9ba4ee9456ec836e2039ff",
    "map": "d6dea6c959a3f401a6dd3b0de83ebf168b8f87327150ffe79b596756a5e12c72",
}


# The module and the manifest: batch B52's test compares the module and the manifest now (DSBP-DEC-0132).
@pytest.mark.parametrize("key", sorted(set(b29.OUT) - {"module", "manifest"}))
def test_the_written_file_is_what_the_script_writes(fresh, key):
    path = b29.OUT[key]
    data = (fresh / path.relative_to(DSBP_ROOT)).read_bytes()
    if key in HISTORICAL_MIGRATION_HASHES:
        import hashlib

        assert hashlib.sha256(data).hexdigest() == HISTORICAL_MIGRATION_HASHES[key]
    else:
        assert path.read_bytes() == data
    assert b"\r" not in path.read_bytes()


def test_the_manifest_hashes_match_the_written_files():
    import hashlib
    m = json.loads((LANE_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, want in m["files"].items():
        assert hashlib.sha256((LANE_DIR / name).read_bytes()).hexdigest() == want


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (REPO / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B29-lane-module/test_b29_lane_module.py" in out.stdout.decode().split()
