"""Tests for batch B24, the first relationship facts restored on public evidence, written before the release files were
rebuilt (validation first, DSBP-DEC-0011).

* `restored.csv` has one row for each restored fact, and is refused when a row breaks a rule, with a tamper test for
  each rule. Each row's quotations are pinned in full.
* The core is B23's plus, for each restored fact, its direct triple and a fact node naming its ends and predicate,
  citing its sources with `dcterms:source` and carrying the change note, plus a record for each source this batch adds,
  and nothing else. No node carries `dsbp:evidenceRow`.
* The fact map is B23's with each restored fact's row retained under its new IRI; the removals list is B23's less each
  restored triple; the process, term and source maps are B23's; the approved list is B23's plus each node and each
  source record added.
* Check V5 stays at 4; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass (V1 is left to its
  pinned test), V2 fails with B23's fact map and V7 passes with B23's removals too; and the taxonomy gate
  (DSBP-DEC-0045) holds with B22's known failures.
* The README, the decision row and BUILD-STATUS state the facts and the figures.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B23's, which keeps comparing its own `removed-passages.csv`.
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
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b24_build_candidate", HERE / "build_candidate.py")
b24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b24)

IGNORE = frozenset({SKOS.notation})
V5 = 4
FACTS = {"DSBP-F-000001": ("DSBP-P-000611", "governedBy", "DSBP-P-000618",
                           "https://w3id.org/mpc/ontology/fact/CM-1-3-7-3--governedBy--CM-1-3-7-4",
                           "CM-1-3-7-3 governedBy CM-1-3-7-4"),
         "DSBP-F-000002": ("DSBP-P-000613", "governedBy", "DSBP-P-000618",
                           "https://w3id.org/mpc/ontology/fact/CM-1-3-7-3-2--governedBy--CM-1-3-7-4",
                           "CM-1-3-7-3-2 governedBy CM-1-3-7-4")}
PSX = "https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm"
SOURCES = {"DSBP-F-000001": ["vlo-gtc-2014", "wfs-gtc-na", "husky-gtc-2021", "ngl-10k", PSX],
           "DSBP-F-000002": ["husky-gtc-2021", "wfs-gtc-na", "vlo-gtc-2014", "ngl-10k"]}
NEW_SOURCES = {"vlo-gtc-2014", "husky-gtc-2021", "wfs-gtc-na", "ngl-10k"}
QUOTES = {
    "DSBP-F-000001": [
        "If sufficient credit for the transactions under the Agreement is not approved by Seller’s credit department, "
        "within seven (7) days before the first delivery date, or thereafter if sufficient credit has been provided and "
        "Buyer either exceeds such credit limit",
        "Any individual transaction not requiring cash in advance shall require credit approval by WFS, which credit "
        "WFS may grant or refuse",
        "Seller may, from time to time, provide a line of credit to Buyer. Seller has absolute discretion to revoke or "
        "reduce any line of credit provided to Buyer, at any time and for any reason without notice.",
        "Procedures and limits for managing credit risk are specified in our credit policy.",
        "We assess each counterparty’s ability to pay for the products we sell by conducting a credit review.",
        "A credit limit is established for each counterparty based on the outcome of this review."],
    "DSBP-F-000002": [
        "Seller may immediately suspend deliveries to Buyer pending receipt of any required Performance Assurance.",
        "WFS may suspend all further deliveries of Products until such security is received.",
        "Seller shall have the option of terminating the Agreement and/or suspending its performance under the "
        "Agreement until the other Party provides such payment.",
        "Credit risk is monitored daily and exposure is minimized through customer deposits, letters of credit, "
        "monitoring customer receivables relative to previously-approved credit limits, restrictions on product "
        "liftings"],
}
# triples a node adds: its type, 3 ends and the change note, plus one dcterms:source for each source
NODE_TRIPLES = {f: 5 + len(SOURCES[f]) for f in FACTS}
SOURCE_TRIPLES = 5 * len(NEW_SOURCES) + 2  # type, title, publisher, version, access date; 2 with an issue date
ADDED = len(FACTS) + sum(NODE_TRIPLES.values()) + SOURCE_TRIPLES


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b23():
    return b24.B23.build()


@pytest.fixture(scope="module")
def built():
    return b24.build()


@pytest.fixture(scope="module")
def restored():
    return b24.read_restored()


def node(f: str) -> URIRef:
    return URIRef(b24.FACT + f)


def proc(x: str) -> URIRef:
    return URIRef(d.NEW_PROC + x)


# The list -----------------------------------------------------------------------------------------------------------

def test_one_row_for_each_restored_fact_with_its_ends_sources_and_quotes(restored):
    assert {r["fact_id"]: (r["subject"], r["predicate"], r["object"], r["baseline_iri"]) for r in restored} == {
        f: v[:4] for f, v in FACTS.items()}
    for r in restored:
        assert b24.source_keys(r) == SOURCES[r["fact_id"]]
        assert b24.QUOTE.findall(r["evidence"]) == QUOTES[r["fact_id"]]
        assert r["term_check"].count("independent companies") == 1


def test_the_sources_are_the_four_read_for_this_batch():
    sources = b24.read_sources()
    assert set(sources) == NEW_SOURCES
    assert {s["access_date"] for s in sources.values()} == {"2026-12-01"}
    assert all(s["url"].startswith("https://") for s in sources.values())


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "restored.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b24.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("fid, change, message", [
    ("DSBP-F-000001", lambda r: r.update(fact_id="F-1"), "neutral ID"),
    ("DSBP-F-000001", lambda r: r.update(baseline_iri=r["baseline_iri"].replace("CM-1-3-7-3-", "CM-1-3-7-2-")),
     "not a fact B22 held"),
    ("DSBP-F-000001", lambda r: r.update(predicate="enabledBy"), "not those of the fact"),
    ("DSBP-F-000001", lambda r: r.update(object="DSBP-P-000619"), "not those of the fact"),
    ("DSBP-F-000001", lambda r: r.update(sources=r["sources"] + "; somewhere"), "neither a key"),
    ("DSBP-F-000002", lambda r: r.update(sources="husky-gtc-2021; wfs-gtc-na",
                                         evidence=" || ".join(r["evidence"].split(" || ")[:2])), "3 or more"),
    ("DSBP-F-000002", lambda r: r.update(evidence=" || ".join(r["evidence"].split(" || ")[:3])), "needs a quotation"),
    ("DSBP-F-000002", lambda r: r.update(evidence=r["evidence"] + ' || psx-10k, Note 7: "credit"'), "needs a quotation"),
    ("DSBP-F-000002", lambda r: r.update(term_check=" "), "term-by-term"),
])
def test_a_broken_row_is_refused(restored, tmp_path, fid, change, message):
    rows = [dict(r) for r in restored]
    change(next(r for r in rows if r["fact_id"] == fid))
    with pytest.raises(ValueError, match=message):
        b24.read_restored(write(tmp_path, rows))


def test_a_repeated_fact_is_refused(restored, tmp_path):
    rows = [dict(r) for r in restored]
    rows[1].update(fact_id=rows[0]["fact_id"])
    with pytest.raises(ValueError, match="neutral ID"):
        b24.read_restored(write(tmp_path, rows))
    rows = [dict(r) for r in restored] + [dict(restored[0], fact_id="DSBP-F-000003")]
    with pytest.raises(ValueError, match="restored twice"):
        b24.read_restored(write(tmp_path, rows))


def test_a_source_key_shared_with_an_earlier_list_is_refused(tmp_path):
    path = tmp_path / "sources.csv"
    text = (HERE / "sources.csv").read_text(encoding="utf-8").replace("ngl-10k,", "psx-10k,")
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="also a key of an earlier list"):
        b24.read_sources(path)


def test_a_row_that_does_not_match_b23s_core_is_refused(b23, restored):
    g = rdflib.Graph()
    for t in b23[0]:
        g.add(t)
    sources = b24.read_sources()
    first = restored[0]
    g.add((proc(first["subject"]), d.DSBP.governedBy, proc(first["object"])))
    with pytest.raises(ValueError, match="already in B23's core"):
        b24.apply(g, restored[:1], sources, b23[5], b23[6])
    with pytest.raises(ValueError, match="removals do not list"):
        b24.apply(b24.B23.build()[0], restored[:1], sources, b23[5], [])


# The core ------------------------------------------------------------------------------------------------------------

def test_each_fact_has_its_direct_triple_and_a_node_citing_its_sources(built):
    g = built[0]
    for f, (s, p, o, _, _) in FACTS.items():
        n = node(f)
        assert (proc(s), d.DSBP[p], proc(o)) in g
        assert set(g.predicate_objects(n)) - {(DCTERMS.source, x) for x in g.objects(n, DCTERMS.source)} == {
            (RDF.type, d.DSBP.CanonicalFact), (d.DSBP.factSubject, proc(s)), (d.DSBP.factPredicate, d.DSBP[p]),
            (d.DSBP.factObject, proc(o)), (SKOS.changeNote, Literal(b24.NOTE, lang="en"))}
        cited = {str(x) for x in g.objects(n, DCTERMS.source)}
        sources = b24.read_sources()
        assert cited == {sources[k]["url"] if k in sources else k for k in SOURCES[f]}
        for x in cited:
            assert g.value(URIRef(x), d.DSBP.accessDate) is not None
        assert g.value(n, d.DSBP.evidenceRow) is None


def test_only_the_facts_nodes_and_source_records_are_added(b23, built):
    added, removed = set(built[0]) - set(b23[0]), set(b23[0]) - set(built[0])
    assert removed == set()
    assert len(added) == ADDED
    sources = {URIRef(s["url"]) for s in b24.read_sources().values()}
    nodes = {node(f) for f in FACTS}
    directs = {(proc(s), d.DSBP[p], proc(o)) for s, p, o, _, _ in FACTS.values()}
    assert {t for t in added if t not in directs} == {t for t in added if t[0] in nodes | sources}


def test_the_maps_and_the_approvals(b23, built):
    assert built[1] == b23[1] and built[3] == b23[3] and built[4] == b23[4]
    old = {r["baseline_iri"]: r for r in b23[5]}
    new = {r["baseline_iri"]: r for r in built[5]}
    assert set(old) == set(new)
    changed = {k for k in old if old[k] != new[k]}
    assert changed == {v[3] for v in FACTS.values()}
    for f, v in FACTS.items():
        assert new[v[3]]["status"] == "retained" and new[v[3]]["new_iri"] == str(node(f))
        assert new[v[3]]["note"].startswith(f"restored as {f} on public evidence: ")
        assert new[v[3]]["note"].endswith("(DSBP-DEC-0095)")
    assert set(b23[6]) - set(built[6]) == {v[4] for v in FACTS.values()}
    assert set(built[6]) < set(b23[6])
    sources = {s["url"] for s in b24.read_sources().values()}
    assert built[2] - b23[2] == {str(node(f)) for f in FACTS} | sources


def test_v5_stays_at_four(built):
    assert len(d.company_neutral(built[0])) == V5


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows, fact_rows, removals = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows, set(removals)) == []


def test_v2_fails_with_b23s_fact_map_and_v7_needs_no_new_removal(baseline, b23, built):
    fails = d.facts_dispositioned(baseline, b23[5], built[0], built[1])
    assert sorted(fails) == sorted(f"V2: fact {d.local_id(v[3])} is excluded but its direct triple is still in the "
                                   f"candidate" for v in FACTS.values())
    assert d.relationships_kept(baseline, built[0], built[1], set(b23[6])) == []


def test_v3_fails_without_the_approvals(baseline, b23, built):
    fails = d.only_approved_changed(baseline, built[0], built[1], b23[2], IGNORE)
    assert {f.split()[1] for f in fails} >= {str(node(f)) for f in FACTS}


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


# The record ----------------------------------------------------------------------------------------------------------

def readme() -> str:
    return " ".join((HERE / "README.md").read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def test_the_readme_states_the_facts_and_figures():
    text = readme()
    for f, (s, p, o, _, _) in FACTS.items():
        assert f"{f} | {s} " in text and f"{p} {o}" in text
    assert "The core gains 43 triples" in text
    assert "V5 stays at 4" in text
    assert "429 held facts" in text
    for k in NEW_SOURCES:
        assert k in text


def test_the_decision_row_holds_the_facts():
    text = row(b24.DECISION)
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    for f, (s, p, o, _, _) in FACTS.items():
        assert f in decision and s in decision and o in decision
    assert "429 stay held" in decision
    assert "restored.csv" in decision and "sources.csv" in decision


def test_build_status_records_the_batch():
    status = (HERE.parents[1] / "BUILD-STATUS.md").read_text(encoding="utf-8")
    assert "B24 applied on top (DSBP-DEC-0095, " in status
    assert "V5's 4 company-term failures" in status


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B22-fact-dispositions" / "taxonomy-known.csv"
DSBP = "https://w3id.org/ds-bp/ontology/"
CODE_PROPERTIES = (DSBP + "evidenceRow", DSBP + "sourceRow", str(DCTERMS.identifier))


def test_the_core_fails_check_taxonomy_only_where_b22s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES),
                          str(path)], capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    unlisted = []
    for failure in fails:
        hits = [r["id"] for r in known if re.fullmatch(r["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {r["id"]: int(r["count"]) for r in known}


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
    """Taken over from B23's test (DSBP-DEC-0092): no source the source map excludes or re-points to a web address is
    in the core under the new source namespace."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)
