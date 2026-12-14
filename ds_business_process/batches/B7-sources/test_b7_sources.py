"""Tests for batch B7, written before the change (validation first, DSBP-DEC-0011).

* On B6's core, each process changes.csv names cites no source; on the core this batch builds, each cites only
  public sources (check V6's facts, an access date among them), and nothing else differs from B6's core but those
  processes and the sources new to the core. Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test).
* The count of processes that cite nothing falls from B6's 206 by the number of rows.
* The change list is refused when a row breaks the rules of its kind, and the source list as B5 refuses its own.
* The taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test took that
  comparison over from B6's, and handed it on to batch B8's test (DSBP-DEC-0069), which handed it on to batch B9's (DSBP-DEC-0077), which handed it on to batch B10's (DSBP-DEC-0081), which handed it on to batch B11's (DSBP-DEC-0082), which handed it on to batch B12's (DSBP-DEC-0083); B12's test
  also checks that B3's old approved list is gone.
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

# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"

_spec = importlib.util.spec_from_file_location("b7_build_candidate", HERE / "build_candidate.py")
b7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b7)

IGNORE = frozenset({SKOS.notation})


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b6():
    return b7.B6.build()


@pytest.fixture(scope="module")
def built():
    return b7.build()


@pytest.fixture(scope="module")
def changes():
    return b7.read_changes()


def proc(cid: str) -> URIRef:
    return URIRef(d.NEW_PROC + cid)


def counts(g: rdflib.Graph) -> dict[str, int]:
    """How many processes cite a public source, only other sources, or none (B6's own count)."""
    out = {"public": 0, "other": 0, "none": 0}
    for s in {s for s in g.subjects() if str(s).startswith(d.NEW_PROC)}:
        sources = list(g.objects(s, DCTERMS.source))
        key = "none" if not sources else "public" if any(d._public(g, x) == [] for x in sources) else "other"
        out[key] += 1
    return out


# Before and after ---------------------------------------------------------------------------------------------------

def test_each_changed_process_cites_nothing_in_b6s_core(b6, changes):
    assert [c["id"] for c in changes if list(b6[0].objects(proc(c["id"]), DCTERMS.source))] == []


def test_each_changed_process_cites_only_public_sources(built, changes):
    g = built[0]
    for c in changes:
        sources = list(g.objects(proc(c["id"]), DCTERMS.source))
        assert len(sources) == len(b7.source_keys(c)), c["id"]
        assert {str(x): d._public(g, x) for x in sources if d._public(g, x)} == {}, c["id"]


def test_a_rewrite_sets_its_definition_and_a_sources_row_keeps_the_old(b6, built, changes):
    for c in changes:
        before, after = b6[0].value(proc(c["id"]), SKOS.definition), built[0].value(proc(c["id"]), SKOS.definition)
        assert str(after) == (c["definition"] if c["change"] == "rewrite" else str(before)), c["id"]


def test_the_count_that_cites_nothing_falls_by_the_rows(b6, built, changes):
    before, after = counts(b6[0]), counts(built[0])
    assert before == {"public": 230, "other": 273, "none": 206}
    assert after == {"public": 230 + len(changes), "other": 273, "none": 206 - len(changes)}


def test_nothing_else_changes_from_b6(b6, built, changes):
    changed = {proc(c["id"]) for c in changes}
    added = {URIRef(r["url"]) for r in b7.read_sources().values()}
    strays = [t for t in set(b6[0]) ^ set(built[0]) if t[0] not in changed | added]
    assert strays == []
    for src in added:
        assert (src, None, None) not in b6[0] and (src, RDF.type, DCTERMS.BibliographicResource) in built[0]


def test_a_source_already_in_the_core_is_not_changed(b6, built):
    for s in b6[0].subjects(RDF.type, DCTERMS.BibliographicResource):
        assert set(b6[0].triples((s, None, None))) == set(built[0].triples((s, None, None))), s


def test_a_changed_process_differs_only_where_its_row_says(b6, built, changes):
    """Check V3 no longer watches these processes, since they are approved; this test stands in for it."""
    for c in changes:
        s = proc(c["id"])
        allowed = {DCTERMS.source, SKOS.changeNote}
        allowed |= {SKOS.definition} if c["change"] == "rewrite" else set()
        allowed |= {SKOS.scopeNote} if c["scope_mode"] != "none" else set()
        diff = set(b6[0].triples((s, None, None))) ^ set(built[0].triples((s, None, None)))
        assert {p for _, p, _ in diff} <= allowed, c["id"]
        assert set(built[0].triples((None, None, s))) == set(b6[0].triples((None, None, s))), c["id"]
        assert Literal(f"Sources added by batch B7 under {b7.DECISION}.", lang="en") in set(
            built[0].objects(s, SKOS.changeNote)), c["id"]


def test_scope_modes_replace_and_append(b6, changes):
    row = dict(changes[0], change="sources", definition="")
    s = proc(row["id"])
    for mode in ("replace", "append"):
        g = copy(b6[0])
        old = set(g.objects(s, SKOS.scopeNote))
        b7.apply(g, [dict(row, scope_mode=mode, scope_note="A new note.")], b7.read_sources())
        expected = {Literal("A new note.", lang="en")} | (old if mode == "append" else set())
        assert set(g.objects(s, SKOS.scopeNote)) == expected, mode


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows) == []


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


def test_v5_does_not_rise(b6, built):
    assert len(d.company_neutral(built[0], register=V5_REGISTER)) <= len(
        d.company_neutral(b6[0], register=V5_REGISTER))


# The change list ----------------------------------------------------------------------------------------------------

def write(tmp_path, rows):
    path = tmp_path / "changes.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("field, value, message", [
    ("change", "exclude", "unknown change"),
    ("scope_mode", "prepend", "unknown change"),
    ("definition", "A definition on a sources row.", "may not carry a definition"),
    ("scope_mode", "append", "needs a scope note"),
    ("scope_note", "A note on a row whose mode is none.", "may not carry a scope note"),
    ("sources", "", "needs at least one source"),
    ("evidence", " ", "needs its evidence"),
])
def test_a_broken_row_is_refused(tmp_path, changes, field, value, message):
    row = dict(dict(changes[0], change="sources", definition=""), **{field: value})
    with pytest.raises(ValueError, match=message):
        b7.read_changes(write(tmp_path, [row]))


def test_a_rewrite_without_a_definition_is_refused(tmp_path, changes):
    row = dict(next(c for c in changes if c["change"] == "rewrite"), definition="")
    with pytest.raises(ValueError, match="needs a definition"):
        b7.read_changes(write(tmp_path, [row]))


def test_two_rows_for_one_process_are_refused(tmp_path, changes):
    with pytest.raises(ValueError, match="two rows"):
        b7.read_changes(write(tmp_path, [changes[0], changes[0]]))


def test_an_unknown_source_key_is_refused(b6, changes):
    row = dict(changes[0], sources="no-such-source")
    g = rdflib.Graph()
    for t in b6[0]:
        g.add(t)
    with pytest.raises(ValueError, match="neither a key"):
        b7.apply(g, [row], b7.read_sources())


def test_an_unread_source_is_refused(b6, changes):
    g = rdflib.Graph()
    for t in b6[0]:
        g.add(t)
    unread = next(s for s in g.subjects(RDF.type, DCTERMS.BibliographicResource)
                  if str(s).startswith("https://") and g.value(s, d.DSBP.accessDate) is None)
    with pytest.raises(ValueError, match="no access date"):
        b7.apply(g, [dict(changes[0], sources=str(unread))], b7.read_sources())


def test_a_process_that_already_cites_a_source_is_refused(b6, changes):
    g = rdflib.Graph()
    for t in b6[0]:
        g.add(t)
    cited = next(s for s in g.subjects(DCTERMS.source, None) if str(s).startswith(d.NEW_PROC))
    row = dict(changes[0], id=d.local_id(str(cited)), label=str(g.value(cited, SKOS.prefLabel)))
    with pytest.raises(ValueError, match="already cites"):
        b7.apply(g, [row], b7.read_sources())


def copy(graph: rdflib.Graph) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in graph:
        g.add(t)
    return g


def test_a_row_whose_label_differs_from_the_core_is_refused(b6, changes):
    with pytest.raises(ValueError, match="in B6's core, not"):
        b7.apply(copy(b6[0]), [dict(changes[0], label="Another label")], b7.read_sources())


def test_a_row_for_no_concept_of_the_core_is_refused(b6, changes):
    with pytest.raises(ValueError, match="is not a concept"):
        b7.apply(copy(b6[0]), [dict(changes[0], id="DSBP-P-999999")], b7.read_sources())


def test_a_new_source_already_in_the_core_is_refused(b6, changes):
    g = copy(b6[0])
    old = next(str(s) for s in g.subjects(RDF.type, DCTERMS.BibliographicResource) if str(s).startswith("https://"))
    key = next(iter(b7.read_sources()))
    sources = dict(b7.read_sources(), **{key: dict(b7.read_sources()[key], url=old)})
    with pytest.raises(ValueError, match="cite it by its B5 key"):
        b7.apply(g, [dict(changes[0], sources=key)], sources)


def test_a_web_address_not_in_the_core_is_refused(b6, changes):
    with pytest.raises(ValueError, match="neither a key"):
        b7.apply(copy(b6[0]), [dict(changes[0], sources="https://example.org/no-such-work")], b7.read_sources())


def test_a_source_key_that_is_also_b5s_is_refused(tmp_path):
    rows = list(b7.read_sources().values())
    with (tmp_path / "sources.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerow(dict(rows[0], key=next(iter(b7.B5.read_sources()))))
    with pytest.raises(ValueError, match="also a key of B5's"):
        b7.read_sources(tmp_path / "sources.csv")


def test_every_row_has_its_definition_review_and_its_evidence_file():
    review = (HERE / "definition-review.md").read_text(encoding="utf-8")
    for c in b7.read_changes():
        assert f"| `{c['id']}` {c['label']} (" in review, c["id"]
    evidence = (HERE / "evidence.md").read_text(encoding="utf-8")
    for key in {k for c in b7.read_changes() for k in b7.source_keys(c)}:
        assert f"(`{key}`)" in evidence, key


def test_every_new_source_is_used_and_dated(changes):
    used = {k for c in changes for k in b7.source_keys(c)}
    for key, src in b7.read_sources().items():
        assert key in used, key
        assert d._is_date(src["access_date"]), key


# Part 16 (DSBP-DEC-0099): Finance borrows under its credit facilities ----------------------------------------------

FINANCE = "DSBP-P-000679"
PART16_KEYS = ("pbf-10q-q3-2026", "dk-10q-q3-2026", "sun-10q-q3-2026")
PART16_CLAUSE = ("manage the company's cash, liquidity and debt, such as by arranging credit facilities, issuing notes "
                 "and refinancing debt, and borrow under its credit facilities and repay and redeem its debt;")


def test_part_16_finance_borrows_under_its_credit_facilities(built):
    text = str(built[0].value(proc(FINANCE), SKOS.definition))
    assert PART16_CLAUSE in text
    assert text.count("credit facilities") == 2
    # Investing surplus cash and the word treasury stay out: no filing read states the work or uses the word.
    assert "invest" not in text and "treasury" not in text.lower()


def test_part_16_borrowing_rests_on_three_independent_companies(changes):
    row = next(c for c in changes if c["id"] == FINANCE)
    assert set(PART16_KEYS) <= set(b7.source_keys(row))
    sources = b7.read_sources()
    publishers = {sources[k]["publisher"] for k in PART16_KEYS}
    assert len(publishers) == 3
    assert {sources[k]["tier"] for k in PART16_KEYS} == {"2"}
    assert all("Form 10-Q" in sources[k]["title"] for k in PART16_KEYS)
    assert "Part 16 (DSBP-DEC-0099)" in row["evidence"]


def test_part_16_has_its_evidence_and_review_notes():
    evidence = (HERE / "evidence.md").read_text(encoding="utf-8")
    part = evidence[evidence.index("## Part 16:"):]
    for key in PART16_KEYS:
        assert f"(`{key}`)" in part, key
    for label in ("Proceeds from revolver borrowings", "Proceeds from long-term revolvers", "Credit Facility borrowings"):
        assert f'"{label}"' in part, label
    review = (HERE / "definition-review.md").read_text(encoding="utf-8")
    assert review.startswith("# Definition review: batch B7, parts 1 to 16,")
    assert "Part 16's notes:" in review


def test_part_16_is_recorded_in_the_register_and_build_status():
    root = HERE.parents[1]
    register = (root / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith("| DSBP-DEC-0099 |"))
    assert "(batch B7, part 16)" in row and PART16_CLAUSE.rstrip(";") in row
    status = (root / "BUILD-STATUS.md").read_text(encoding="utf-8")
    assert "part 16 (DSBP-DEC-0099" in status and "B7 parts 1 to 16 applied" in status


# The taxonomy gate (DSBP-DEC-0045) ----------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
CODE_PROPERTIES = (str(d.CORE.evidenceRow), str(d.CORE.sourceRow), str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
    assert out.stderr.strip() == (f"{len(fails)} check(s) failed" if fails else ""), out.stderr
    return fails


def test_the_core_fails_check_taxonomy_only_where_listed(built, tmp_path):
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {row["id"]: 0 for row in known}
    unlisted = []
    for failure in taxonomy_failures(built[0], tmp_path):
        hits = [row["id"] for row in known if re.fullmatch(row["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {row["id"]: int(row["count"]) for row in known}


# The applied batch --------------------------------------------------------------------------------------------------
# Batch B8's script, then batch B9's, B10's and B11's and now batch B12's, writes the release files, and B12's test
# makes the byte comparison (DSBP-DEC-0050).
