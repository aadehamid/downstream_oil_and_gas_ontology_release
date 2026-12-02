"""Tests for batch B41 (C6), new Human Resources and Information Technology processes, written before the release
files were rebuilt (validation first, DSBP-DEC-0011).

* The change list keeps its rules, and a tampered row is refused: a change other than `new`, a parent that is missing
  or a later row, a level that is not the parent's plus one, a label another concept has, a row with no source, and a
  source the core holds but never read.
* Each new process has exactly one label, definition, scope note and notation (its ID), its parent and level, its
  parent's scheme and at least one complete public source; its IDs are the first of its reserved range, in order.
* Each row cites a tier 1 source or 3 or more companies and no ISO page, and every source it cites is quoted in
  evidence.md.
* Nothing else changes: the core is B37's plus the new processes and sources, and the maps, the removals list and the
  approved list's other entries are B37's.
* Check V5 stays at 3; checks V2 to V4 and V6 to V8 pass, and the taxonomy gate holds with B28's list.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B37's.
"""
from __future__ import annotations

import csv
import importlib.util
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
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b41_build_candidate", HERE / "build_candidate.py")
b41 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b41)

IGNORE = frozenset({SKOS.notation})
V5 = 3
ADDED, HR, IT = 8, 5, 3
NEW_SOURCES = 5
PROCESSES_BEFORE = 580  # B37's core; 556 on B28, which this batch was built on
HR_ID, IT_ID = "DSBP-P-000680", "DSBP-P-000708"


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def previous():
    return b41.PREVIOUS.build()


@pytest.fixture(scope="module")
def built():
    return b41.build()


def fresh_core(previous):
    g = rdflib.Graph()
    for t in previous[0]:
        g.add(t)
    return g


def write_rows(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b41.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


# The change list ------------------------------------------------------------------------------------------------------

def test_the_change_list_keeps_b3s_columns_first():
    with b41.CHANGES.open(encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    assert header[:len(b41.B3_COLUMNS)] == b41.B3_COLUMNS
    assert header == b41.COLUMNS
    assert len(b41.read_changes()) == ADDED


@pytest.mark.parametrize("field,value,message", [
    ("change", "rename", "only adds"),
    ("baseline_id", "CM-1", "only adds"),
    ("new_parent", "NEW:E-I1b", "not an earlier row"),
    ("new_parent", "000680", "neither a neutral ID"),
    ("sources", "", "at least one source"),
    ("scope_note", " ", "scope_note is blank"),
    ("decision", "DSBP-DEC-0040", "the decision must be"),
])
def test_a_tampered_row_is_refused(tmp_path, field, value, message):
    rows = b41.read_changes()
    target = next(i for i, r in enumerate(rows) if r["key"] == "E-I1a")
    rows[target][field] = value
    with pytest.raises(ValueError, match=message):
        b41.read_changes(write_rows(tmp_path / "x.csv", rows))


def test_a_wrong_level_a_taken_label_and_a_missing_parent_are_refused(previous):
    sources = b41.read_sources()
    for field, value, message in (("expected_level", "3", "expected level"),
                                  ("new_label", "Information Technology", "already labelled"),
                                  ("new_parent", "DSBP-P-999999", "not a process")):
        rows = b41.read_changes()
        rows[0][field] = value
        with pytest.raises(ValueError, match=message):
            b41.apply(fresh_core(previous), rows, sources)


def test_a_source_the_core_never_read_is_refused(previous):
    g = fresh_core(previous)
    rows = b41.read_changes()
    url = URIRef("https://example.org/unread")
    g.add((url, RDF.type, DCTERMS.BibliographicResource))
    rows[0]["sources"] = str(url)
    with pytest.raises(ValueError, match="no access date"):
        b41.apply(g, rows, b41.read_sources())
    rows[0]["sources"] = "no-such-key"
    with pytest.raises(ValueError, match="neither a source key"):
        b41.apply(fresh_core(previous), rows, b41.read_sources())


def test_an_id_the_core_holds_and_a_row_beyond_the_range_are_refused(previous):
    g = fresh_core(previous)
    g.add((URIRef(d.NEW_PROC + "DSBP-P-000781"), RDF.type, SKOS.Concept))
    with pytest.raises(ValueError, match="already holds DSBP-P-000781"):
        b41.apply(g, b41.read_changes(), b41.read_sources())
    with pytest.raises(ValueError, match="do not fit in the reserved range"):
        b41.numbers(fresh_core(previous), 16)
    assert b41.numbers(fresh_core(previous), 15)[-1] == 794


# The new processes ----------------------------------------------------------------------------------------------------

def test_each_new_process_is_complete(built, previous):
    g, table = built[0], built[7]
    assert len(table) == ADDED
    assert b41.RANGE == (780, 794)
    assert [t["id"] for t in table] == [f"DSBP-P-{n:06d}" for n in range(780, 780 + ADDED)]
    assert all(int(t["id"][-6:]) > max(int(d.local_id(str(s))[-6:]) for s in d.processes(previous[0])) for t in table)
    rows = {r["key"]: r for r in b41.read_changes()}
    for t in table:
        s = URIRef(d.NEW_PROC + t["id"])
        r = rows[t["key"]]
        assert list(g.objects(s, SKOS.prefLabel)) == [Literal(r["new_label"], lang="en")]
        assert list(g.objects(s, SKOS.definition)) == [Literal(r["draft_definition"], lang="en")]
        assert list(g.objects(s, SKOS.scopeNote)) == [Literal(r["scope_note"], lang="en")]
        assert list(g.objects(s, SKOS.notation)) == [Literal(t["id"])]
        parent = g.value(s, SKOS.broader)
        assert d.local_id(str(parent)) == t["parent"]
        assert d.level(g, s) == d.level(g, parent) + 1 == int(r["expected_level"])
        assert set(g.objects(s, SKOS.inScheme)) == set(g.objects(parent, SKOS.inScheme)) != set()
        assert list(g.objects(s, SKOS.changeNote)) == [Literal("Added by batch B41 under DSBP-DEC-0116.", lang="en")]
        assert len(list(g.objects(s, DCTERMS.source))) == len(b41.source_keys(r))
    parents = [t["parent"] for t in table]
    assert parents.count(HR_ID) == HR and parents.count(IT_ID) == 1
    it = next(t["id"] for t in table if t["key"] == "E-I1")
    assert parents.count(it) == IT - 1


def test_each_row_rests_on_a_tier_1_source_or_three_companies():
    sources, earlier = b41.read_sources(), b41.earlier_sources()
    for r in b41.read_changes():
        cited = [sources.get(k) or earlier[k] for k in b41.source_keys(r)]
        tier1 = [s for s in cited if s["tier"] == "1"]
        filings = {s["publisher"] for s in cited if "Form 10-K" in s["title"]}
        assert tier1 or len(filings) >= 3, r["key"]


def test_no_row_cites_an_iso_page_and_every_source_is_quoted_in_the_evidence():
    sources, earlier = b41.read_sources(), b41.earlier_sources()
    evidence = (HERE / "evidence.md").read_text(encoding="utf-8")
    for r in b41.read_changes():
        for k in b41.source_keys(r):
            url = (sources.get(k) or earlier[k])["url"]
            assert "iso.org" not in url, r["key"]
            heading = "17 CFR 229.101 (already in the core)" if k == "sec-regsk-101" else f"(`{k}`)"
            assert quotes_under(evidence, heading), (r["key"], k)


def quotes_under(evidence: str, heading: str) -> int:
    """The quoted passages under the one `###` heading that names the source, up to the next heading."""
    parts = re.split(r"^#{2,3} ", evidence, flags=re.MULTILINE)
    found = [p for p in parts if heading in p.splitlines()[0]]
    assert len(found) == 1, heading
    return sum(1 for line in found[0].splitlines() if line.startswith("- ") and re.search(r'"[^"]{20,}"', line))


def test_no_new_process_names_a_company_its_sources_name(built):
    g = built[0]
    sources, earlier = b41.read_sources(), b41.earlier_sources()
    names = set()
    for r in b41.read_changes():
        for k in b41.source_keys(r):
            src = sources.get(k) or earlier[k]
            if "Form 10-K" in src["title"] or src["tier"] == "2":
                names.add(re.split(r",| Corporation| Inc| Energy| Holdings", src["publisher"])[0].strip())
    assert {"Phillips 66", "Valero", "Delek US", "United Steelworkers"} <= names
    names |= {"Delek", "Sinclair", "PBF", "Marathon", "USW", "Steelworkers"}  # the short forms the filings use
    for t in built[7]:
        s = URIRef(d.NEW_PROC + t["id"])
        for p in (SKOS.prefLabel, SKOS.definition, SKOS.scopeNote):
            for text in g.objects(s, p):
                assert not [n for n in names if n.lower() in str(text).lower()], (t["id"], p)


def test_the_new_sources_are_complete_public_records(built):
    g = built[0]
    for src in b41.read_sources().values():
        iri = URIRef(src["url"])
        assert (iri, RDF.type, DCTERMS.BibliographicResource) in g
        for p in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, d.DSBP.accessDate):
            assert g.value(iri, p) is not None, (src["key"], p)


# Nothing else changes -------------------------------------------------------------------------------------------------

def test_nothing_else_changes(previous, built):
    g0, g = previous[0], built[0]
    assert not set(g0) - set(g)
    added = set(g) - set(g0)
    new = {URIRef(d.NEW_PROC + t["id"]) for t in built[7]}
    srcs = {URIRef(s["url"]) for s in b41.read_sources().values()}
    assert {s for s, _, _ in added} == new | srcs
    assert len(d.processes(g)) == len(d.processes(g0)) + ADDED == PROCESSES_BEFORE + ADDED
    for i in (1, 3, 4, 5, 6):
        assert built[i] == previous[i], i
    assert built[2] - previous[2] == {t["id"] for t in built[7]} | {str(s) for s in srcs}
    assert len(built[2] - previous[2]) == ADDED + NEW_SOURCES


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows, set(removals)) == []
    assert len(d.company_neutral(g)) == V5


def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def test_the_built_core_passes_v8(built):
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    assert d.logic(built[0]) == []


TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B28-code-list-notations" / "taxonomy-known.csv"


def test_the_core_fails_check_taxonomy_only_where_b28s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    for failure in fails:
        hits = [r["id"] for r in known if re.fullmatch(r["pattern"], failure)]
        assert len(hits) == 1, failure
        got[hits[0]] += 1
    assert got == {r["id"]: int(r["count"]) for r in known}


# The record: every figure computed from the data ----------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def refiners(r: dict) -> int:
    sources, earlier = b41.read_sources(), b41.earlier_sources()
    return len({(sources.get(k) or earlier[k])["publisher"] for k in b41.source_keys(r)
                if "Form 10-K" in (sources.get(k) or earlier[k])["title"]})


@pytest.fixture(scope="module")
def counts(built):
    table = built[7]
    return {"added": len(table), "first": table[0]["id"], "last": table[-1]["id"],
            "processes": len(d.processes(built[0])), "sources": len(b41.read_sources()),
            "refiners": {r["key"]: refiners(r) for r in b41.read_changes()},
            "all_refiners": len({k for r in b41.read_changes() for k in b41.source_keys(r) if k.endswith("-10k")})}


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"This batch adds N processes below two L1 areas that had none: N under Human Resources and N under "
                   r"Information Technology", text) == [c["added"], HR, IT]
    assert f"They are {c['first']} to {c['last']}" in text
    assert figures(r"The batch adds N sources to the core", text) == [c["sources"]]
    assert figures(r"The core gains N processes, from N to N", text) == [c["added"], PROCESSES_BEFORE, c["processes"]]
    assert figures(r"The approved list gains the N IDs and the N sources", text) == [c["added"], c["sources"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]  # the result and the tests
    for r in b41.read_changes():
        assert f"| {r['key']} | {r['new_label']} | {r['expected_level']} |" in text, r["key"]
        cell = text.split(f"| {r['key']} | {r['new_label']} |", 1)[1].split("| E-", 1)[0]
        n = c["refiners"][r["key"]]
        assert figures(r"N refiner", cell) == ([n] if n else []), r["key"]


def test_the_decision_row_states_the_figures(counts):
    text, c = row(b41.DECISION), counts
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert figures(r"adds N processes below two L1 areas that had none: N under Human Resources", decision) == [
        c["added"], HR]
    assert figures(r"and N under Information Technology", decision) == [IT]
    assert f"from its reserved range ({c['first']} to {c['last']})" in decision
    assert figures(r"the core adds N sources and grows from N to N processes", decision) == [
        c["sources"], PROCESSES_BEFORE, c["processes"]]
    assert figures(r"the 2025 annual reports of N refiners", decision) == [c["all_refiners"]]
    assert figures(r"V5 stays at N", decision) == [V5]
    assert "\"Add the 29 ready ones now\"" in text
    assert "its test takes the byte comparison over from B37's" in decision.replace("This batch's", "its")
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B41 (new Human Resources and Information Technology processes, C6)" in status
    assert figures(r"B41 applied on top \(DSBP-DEC-0116, \w+\): N new processes, N under Human Resources and N under "
                   r"Information Technology", status) == [c["added"], HR, IT]
    assert figures(r"so the core has N processes", status) == [c["processes"]]


def test_b37s_records_hand_the_release_files_over():
    readme = flat(HERE.parent / "B37-core-c2-processes" / "README.md")
    assert "(Note of 2026-12-02: batch B41's test takes the release files over, DSBP-DEC-0116;" in readme
    assert "(Note of 2026-12-02: batch B41's test compares the release files now, DSBP-DEC-0116.)" in readme
    test = (HERE.parent / "B37-core-c2-processes" / "test_b37_core_c2_processes.py").read_text(encoding="utf-8")
    assert "RELEASE_FILES" not in test


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt"}


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    paths = {flag: out / path.name for flag, path in RELEASE_FILES.items()}
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"),
                    *[x for flag, path in paths.items() for x in (flag, str(path))]], check=True, cwd=HERE)
    return paths


@pytest.mark.parametrize("flag", sorted(RELEASE_FILES))
def test_the_release_file_is_what_the_script_writes(fresh_build, flag):
    assert RELEASE_FILES[flag].read_bytes() == fresh_build[flag].read_bytes()


@pytest.mark.parametrize("flag", ["--map-out", "--term-map-out", "--source-map-out", "--fact-map-out"])
def test_the_release_maps_have_their_columns_and_unix_line_ends(flag):
    data = RELEASE_FILES[flag].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_the_release_removals_are_the_batch_list(built):
    assert d.read_removals(RELEASE_FILES["--removals-out"]) == set(built[6])


def test_the_release_maps_pass_v2(baseline):
    core = d.load(RELEASE_FILES["--out"])
    rows = d.read_map(RELEASE_FILES["--map-out"])
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(RELEASE_FILES["--fact-map-out"]), core, rows) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    """Taken over from B37's test, which took it through B36's and B28's from B27's (DSBP-DEC-0092): no source the
    source map excludes or re-points to a web address is in the core under the new source namespace."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{d.DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_no_term_b26_dropped_is_named_in_the_release_core():
    """Taken over from B37's test, which took it through B36's and B28's from B27's (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B41-hr-it-additions/test_b41_hr_it_additions.py" in out.stdout.decode().split()
