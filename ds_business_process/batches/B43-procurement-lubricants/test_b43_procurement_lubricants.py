"""Tests for batch B43, four new processes for Procurement and for Lubricants & Specialties, written before the build
(validation first, DSBP-DEC-0011).

* Each row of `expected-changes.csv` becomes one new process: the next IDs of the batch's reserved range, DSBP-P-000820
  to 000834, in the file's order, each with its label, definition, scope note, editorial note where given, parent,
  level, scheme, notation, change note and sources. License Engine Oils to Industry Marks sits under the new Market and Distribute Lubricants and
  Specialties.
* An unknown parent, a level that is not the parent's plus one, a label another concept has, a key used twice, a full
  range, an ID the core already uses, a row with no source, a source with no record and no row, and a source row with a blank field are refused.
* Nothing else changes: the core is the previous batch's plus the new processes and the new source records; the
  approved list gains exactly their IDs and addresses; the maps and the removals list are the previous batch's.
* Checks V2 to V4, V6 and V7 pass and V5 stays at 3; the taxonomy gate holds with B28's list.
* The evidence rule (DSBP-DEC-0040, the owner's card of 2026-12-02 on company words): every row rests on a tier-1
  source or on three or more companies clause by clause (each row lists its clauses, each passage the clauses it
  supports), every passage comes from a source this batch cites, and every company source is the company's own site.
  No new label, definition or note names a company or brand.
* The README, the decision row and BUILD-STATUS record the batch.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B41's.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b43_build_candidate", HERE / "build_candidate.py")
b43 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b43)

IGNORE = frozenset({SKOS.notation})
V5 = 3
ADDED = 4
KEYS = ["E-LS3", "E-LS3a", "E-P1", "E-P2"]
PARENTS = {"E-LS3": "DSBP-P-000712", "E-LS3a": "E-LS3", "E-P1": "DSBP-P-000686", "E-P2": "DSBP-P-000686"}
# Each company's own web domain: a company's words count only when read there (the owner's card of 2026-12-02).
OWN_DOMAINS = {"Valero": "valero.com", "Phillips 66": ("phillips66.com", "phillips66lubricants.com"),
               "Marathon Petroleum": ("marathonpetroleum.com", "mpcsupplierrelations.com"),
               "HF Sinclair": "hfsinclair.com", "Chevron": "chevron.com"}
TIER1 = {"api-eolcs"}


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def previous():
    return b43.PREV.build()


@pytest.fixture(scope="module")
def built():
    return b43.build()


def changes() -> list[dict]:
    return b43.read_csv(b43.CHANGES)


def sources() -> list[dict]:
    return b43.read_csv(b43.SOURCES)


def fresh(previous) -> rdflib.Graph:
    """A copy of the previous core, for the tamper tests to change."""
    g = rdflib.Graph()
    for t in previous[0]:
        g.add(t)
    return g


# The rule -------------------------------------------------------------------------------------------------------------

def test_the_file_lists_the_four_rows_in_order():
    assert [r["key"] for r in changes()] == KEYS
    assert {r["key"]: r["new_parent"] for r in changes()} == PARENTS


def test_each_row_becomes_a_process_with_the_next_ids_of_the_range(previous, built):
    g, table = built[0], built[7]
    first = b43.RANGE[0]
    assert b43.RANGE == (820, 834)  # the integrator's reserved range for C10
    assert [d.local_id(t["iri"]) for t in table] == [f"DSBP-P-{first + i:06d}" for i in range(ADDED)]
    new = {t["key"]: URIRef(t["iri"]) for t in table}
    for r in changes():
        s = new[r["key"]]
        parent = new.get(r["new_parent"]) or URIRef(d.NEW_PROC + r["new_parent"])
        assert set(g.objects(s, SKOS.prefLabel)) == {Literal(r["new_label"], lang="en")}
        assert set(g.objects(s, SKOS.definition)) == {Literal(r["draft_definition"], lang="en")}
        assert set(g.objects(s, SKOS.scopeNote)) == {Literal(r["scope_note"], lang="en")}
        note = {Literal(r["editorial_note"], lang="en")} if r["editorial_note"] else set()
        assert set(g.objects(s, SKOS.editorialNote)) == note
        assert set(g.objects(s, SKOS.broader)) == {parent}
        assert d.level(g, s) == int(r["expected_level"]) == d.level(g, parent) + 1
        assert set(g.objects(s, SKOS.inScheme)) == set(g.objects(parent, SKOS.inScheme))
        assert set(g.objects(s, SKOS.notation)) == {Literal(d.local_id(str(s)))}
        assert set(g.objects(s, SKOS.changeNote)) == {Literal("Added by batch B43 under DSBP-DEC-0118.", lang="en")}
        assert set(g.objects(s, DCTERMS.source)) == {URIRef(u) for u in r["sources"].split()}


def test_the_engine_oil_licence_sits_under_the_new_lubricants_marketing_process(built):
    g, new = built[0], {t["key"]: URIRef(t["iri"]) for t in built[7]}
    assert g.value(new["E-LS3a"], SKOS.broader) == new["E-LS3"]
    assert d.level(g, new["E-LS3a"]) == 3


def test_every_cited_source_has_a_complete_record(built):
    g = built[0]
    for r in changes():
        for url in r["sources"].split():
            s = URIRef(url)
            assert (s, RDF.type, DCTERMS.BibliographicResource) in g, url
            for p in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, d.DSBP.accessDate):
                assert g.value(s, p) is not None, (url, p)


# Refusals: each tamper fails -----------------------------------------------------------------------------------------

def tampered(field: str, value: str, key: str = "E-P1") -> list[dict]:
    rows = changes()
    for r in rows:
        if r["key"] == key:
            r[field] = value
    return rows


@pytest.mark.parametrize("rows, message", [
    (tampered("new_parent", "DSBP-P-999999"), "neither a process"),
    (tampered("new_parent", "E-LS3a", "E-LS3"), "neither a process"),  # a later row is not yet a parent
    (tampered("expected_level", "3"), "parent's level plus one"),
    (tampered("new_label", "Procurement & Supply Chain (Goods and Services)"), "already another concept's"),
    (tampered("new_label", "procurement & supply chain (goods and services)"), "already another concept's"),
    (tampered("key", "E-LS3"), "used twice"),
    (tampered("sources", ""), "no source"),
    (tampered("sources", "https://example.org/unrecorded"), "no record in the core and no row"),
])
def test_a_wrong_row_is_refused(previous, rows, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        b43.apply(fresh(previous), rows, sources())


def test_more_rows_than_the_range_holds_are_refused(previous, monkeypatch):
    monkeypatch.setattr(b43, "RANGE", (820, 822))
    with pytest.raises(ValueError, match="range ends at DSBP-P-000822"):
        b43.apply(fresh(previous), changes(), sources())


def test_an_id_the_core_already_uses_is_refused(previous, monkeypatch):
    monkeypatch.setattr(b43, "RANGE", (715, 730))
    with pytest.raises(ValueError, match="DSBP-P-000715 is already a process"):
        b43.apply(fresh(previous), changes(), sources())


@pytest.mark.parametrize("field", ["title", "publisher", "version", "access_date"])
def test_a_source_row_with_a_blank_field_is_refused(previous, field):
    rows = sources()
    for r in rows:
        if r["key"] == "api-eolcs":
            r[field] = " "
    with pytest.raises(ValueError, match="has a blank"):
        b43.apply(fresh(previous), changes(), rows)


# Nothing else changes -------------------------------------------------------------------------------------------------

def test_nothing_else_changes(previous, built):
    before, after = set(previous[0]), set(built[0])
    assert not before - after
    new = {URIRef(t["iri"]) for t in built[7]}
    records = {URIRef(r["url"]) for r in sources()}
    assert {s for s, _, _ in after - before} == new | records
    for i in (1, 3, 4, 5, 6):
        assert built[i] == previous[i], i
    assert set(built[2]) - set(previous[2]) == {d.local_id(str(s)) for s in new} | {str(s) for s in records}
    assert not set(previous[2]) - set(built[2])


def test_only_the_sources_csv_rows_are_new_records(previous):
    held = set(previous[0].subjects(RDF.type, DCTERMS.BibliographicResource))
    assert not {URIRef(r["url"]) for r in sources()} & held
    cited = {URIRef(u) for r in changes() for u in r["sources"].split()}
    assert cited - {URIRef(r["url"]) for r in sources()} <= held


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


def test_the_checks_fail_without_the_approval(baseline, built):
    g, rows, approved = built[0], built[1], set(built[2])
    approved.discard(d.local_id(built[7][0]["iri"]))
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE)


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


# The evidence rule ----------------------------------------------------------------------------------------------------

def evidence() -> list[dict]:
    return b43.read_csv(HERE / "evidence.csv")


def register_urls() -> dict[str, str]:
    """Each source key this batch's evidence names: this batch's sources.csv, then the combined register."""
    keys = {r["key"]: r["address"] for r in b43.read_csv(HERE.parents[1] / "registers" / "sources.csv")}
    keys.update({r["key"]: r["url"] for r in sources()})
    return keys


def domain_of(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def clause_rows(e: dict) -> list[tuple[str, str]]:
    """The (row key, clause) pairs a passage supports, from its `clauses` cell, such as `E-P1/select`."""
    return [tuple(c.split("/", 1)) for c in e["clauses"].split("; ")]


def test_every_passage_comes_from_a_source_its_row_cites():
    urls = register_urls()
    cited = {r["key"]: set(r["sources"].split()) for r in changes()}
    for e in evidence():
        assert e["passage"].strip() and e["read_mode"].startswith("opened"), e["id"]
        url = urls[e["source_key"]]
        for key, _ in clause_rows(e):
            assert url in cited[key], (e["id"], key)


def test_every_passage_names_a_clause_its_row_lists_or_says_it_is_not_claimed():
    listed = {c for r in changes() for c in r["clauses"].split()}
    for e in evidence():
        for key, clause in clause_rows(e):
            assert f"{key}/{clause}" in listed or clause == "not-claimed", (e["id"], key, clause)


def test_every_company_passage_was_read_on_the_companys_own_site():
    urls = register_urls()
    for e in evidence():
        if e["source_key"] in TIER1:
            assert not e["company"]
            continue
        own = OWN_DOMAINS[e["company"]]
        own = own if isinstance(own, tuple) else (own,)
        host = domain_of(urls[e["source_key"]])
        assert any(host == x or host.endswith("." + x) for x in own), (e["id"], host)


def rule_holds(clause: str, rows: list[dict]) -> bool:
    """The evidence rule for one clause: a tier-1 source, or three companies, among the passages that name it."""
    named = [e for e in rows if clause in e["clauses"].split("; ")]
    companies = {e["company"] for e in named if e["company"]}
    return bool({e["source_key"] for e in named} & TIER1) or len(companies) >= 3


def test_every_clause_rests_on_a_tier_1_source_or_three_companies():
    for r in changes():
        assert r["clauses"].split(), r["key"]
        for clause in r["clauses"].split():
            assert rule_holds(clause, evidence()), clause


def test_a_clause_with_two_companies_fails_the_rule():
    """The rule run on a clause read on two companies only: E-P2/safety with one company's passages taken away fails,
    and so does financial standing, which two companies name."""
    rows = evidence()
    assert rule_holds("E-P2/safety", rows)
    dropped = [e for e in rows if not ("E-P2/safety" in e["clauses"].split("; ") and e["company"] == "HF Sinclair")]
    assert not rule_holds("E-P2/safety", dropped)
    financial = [dict(e, clauses="E-P2/financial") for e in rows if e["claim"].startswith("financial")]
    assert len({e["company"] for e in financial}) == 2
    assert not rule_holds("E-P2/financial", financial)


NAMES = ("Valero", "Phillips", "Marathon", "MPC", "Sinclair", "Chevron", "Petro-Canada", "Kendall", "Texaco", "Havoline",
         "ISNetWorld", "Dun & Bradstreet", "Delo", "Ursa", "Techron", "Red Line")


def test_no_new_text_names_a_company_or_brand(built):
    g = built[0]
    for t in built[7]:
        for p in (SKOS.prefLabel, SKOS.definition, SKOS.scopeNote, SKOS.editorialNote):
            for o in g.objects(URIRef(t["iri"]), p):
                assert not [n for n in NAMES if n.lower() in str(o).lower()], (t["key"], str(o))


def test_a_cited_company_page_is_in_the_evidence():
    """No source is cited without a passage read from it."""
    urls = register_urls()
    read = {urls[e["source_key"]] for e in evidence()}
    for r in changes():
        assert set(r["sources"].split()) <= read, r["key"]


# The record -----------------------------------------------------------------------------------------------------------

def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def test_the_readme_names_each_new_process_and_its_id(built):
    text = flat(HERE / "README.md")
    for t, r in zip(built[7], changes()):
        assert f"| {d.local_id(t['iri'])} | {r['new_label']} |" in text
    assert "Add the 29 ready ones now" in text
    assert "DSBP-DEC-0118" in text
    for held in ("Manufacture Base Oils", "Manage Insurance and Risk Transfer",
                 "Evaluate and Execute Acquisitions and Divestitures", "Operate Chemical Plants and Joint Ventures"):
        assert held in text


def test_the_decision_row_records_the_batch():
    r = row("DSBP-DEC-0118")
    assert "batch B43" in r and "Add the 29 ready ones now" in r
    assert ("Proposed (delegated under DSBP-DEC-0040), pending the independent review" in r
            or "Decided (delegated under DSBP-DEC-0040)" in r)
    for t in KEYS:
        assert t in r


def test_build_status_records_the_batch():
    assert "B43" in flat(HERE.parents[1] / "BUILD-STATUS.md")


def test_b41s_record_says_this_batch_takes_the_release_files():
    text = flat(HERE.parent / "B41-hr-it-additions" / "README.md")
    assert "(Note of 2026-12-02: batch B43's test takes the release files over, DSBP-DEC-0118;" in text
    assert "(Note of 2026-12-02: batch B43's test compares the release files now, DSBP-DEC-0118.)" in text
    test = (HERE.parent / "B41-hr-it-additions" / "test_b41_hr_it_additions.py").read_text(encoding="utf-8")
    assert "RELEASE_FILES = {" not in test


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
    """Taken over from B41's test, which took it through B37's, B36's and B28's (DSBP-DEC-0092)."""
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
    """Taken over from B41's test, which took it through B37's, B36's and B28's (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert ("ds_business_process/batches/B43-procurement-lubricants/test_b43_procurement_lubricants.py"
            in out.stdout.decode().split())
