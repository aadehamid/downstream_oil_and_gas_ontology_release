"""Tests for batch B45 (C9), Marketing's template steps lifted into their parents and two merges, written before the
release files were rebuilt (validation first, DSBP-DEC-0011).

* `lifts.csv` is pinned: 63 processes leave the core, by trim T18 (20), T19 (15), T20 (9) and T21 (19), 61 lifted and
  2 merged. `held.csv` lists the 2 merges the fidelity rule stops and the 4 moves the owner decides one by one, and
  none of them is built: each is still in the core with its children.
* The script refuses a held process, a lift whose survivor is not its parent (or its parent's merge survivor), a
  survivor that is removed or not in the core, a removed process whose child stays, an unknown change and a process
  named twice, each with a tamper test.
* The fidelity rule (integrator's brief of 2026-12-02, points 1 to 4): each removed process's words, the items the
  fidelity table names for it, its sources and APQC elements, and a merged process's flows are on its survivor, and
  the build refuses a broken copy. Each removed process's migration-map row is excluded and its note names its
  survivor's IRI. The README's fidelity table matches `fidelity.csv`.
* Nothing else changes: the core is B28's less the removed processes, plus the survivors' new scope notes, change
  notes, sources, the two widened definitions and the merged flows; the term, source and fact maps and the removals
  list are B28's; the approved list is B28's plus each removed process's old code and each survivor's ID.
* Check V5 stays at 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V7 pass; the taxonomy gate holds
  with B28's `taxonomy-known.csv`.
* The README, the decision row and BUILD-STATUS state the figures, each computed from the data.
* The release files and `fidelity.csv` are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This
  batch's test takes the comparison of the release files over from B28's.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b45_build_candidate", HERE / "build_candidate.py")
b45 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b45)

P = "https://w3id.org/ds-bp/ontology/process/DSBP-P-"
IGNORE = frozenset({SKOS.notation})
V5 = 3
REMOVED, LIFTED, MERGED = 63, 61, 2
PER_TRIM = {"T18": 20, "T19": 15, "T20": 9, "T21": 19}
MERGES = {"000493": "000497", "000512": "000501"}
HELD = {"000406": "merge held by the fidelity rule", "000667": "merge held by the fidelity rule",
        "000663": "move: the owner's call", "000664": "move: the owner's call", "000665": "move: the owner's call",
        "000505": "move: the owner's call"}
KNOWN = HERE.parent / "B28-code-list-notations" / "taxonomy-known.csv"
TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def prev():
    return b45.PREV.build()


@pytest.fixture(scope="module")
def built():
    return b45.build()


def lifts() -> list[dict]:
    return b45.read_csv("lifts.csv")


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    out += g
    return out


# The plan -------------------------------------------------------------------------------------------------------------

def test_lifts_csv_is_pinned():
    rows = lifts()
    assert len(rows) == REMOVED
    assert sum(r["change"] == "lift" for r in rows) == LIFTED
    assert {r["process"][len(P):]: r["survivor"][len(P):] for r in rows if r["change"] == "merge"} == MERGES
    got: dict[str, int] = {}
    for r in rows:
        got[r["trim"]] = got.get(r["trim"], 0) + 1
    assert got == PER_TRIM


def test_held_csv_is_pinned_and_none_of_it_is_built(built):
    held = b45.read_csv("held.csv")
    assert {r["process"][len(P):]: r["kind"] for r in held} == HELD
    assert all(r["reason"].strip() for r in held)
    g = built[0]
    for ident in HELD:
        x = URIRef(P + ident)
        assert x in d.processes(g)
    for ident in ("000406", "000667", "000505"):
        assert len(set(g.subjects(SKOS.broader, URIRef(P + ident)))) == (6 if ident == "000505" else 0)


def tampered(prev, edit, name="lifts.csv"):
    """Run plan() on B28's core with lifts.csv or held.csv edited in memory."""
    original = b45.read_csv

    def fake(n):
        rows = original(n)
        return edit(rows) if n == name else rows
    b45.read_csv = fake
    try:
        return b45.plan(copy(prev[0]))
    finally:
        b45.read_csv = original


def test_the_plan_passes_untouched(prev):
    assert len(tampered(prev, lambda rows: rows)) == REMOVED


@pytest.mark.parametrize("edit, message", [
    (lambda rows: rows + [{"process": P + "000663", "change": "lift", "survivor": P + "000660", "trim": "T20"}],
     "is held"),
    (lambda rows: [dict(r, survivor=P + "000421") if r["process"] == P + "000402" else r for r in rows],
     "must be its parent"),
    (lambda rows: [dict(r, survivor=P + "000402") if r["process"] == P + "000403" else r for r in rows],
     "not a kept process"),
    (lambda rows: [dict(r, survivor=P + "999999") if r["process"] == P + "000403" else r for r in rows],
     "not a kept process"),
    (lambda rows: [r for r in rows if r["process"] != P + "000494"], "that stays"),
    (lambda rows: [dict(r, change="move") if r["process"] == P + "000403" else r for r in rows], "unknown change"),
    (lambda rows: rows + [rows[0]], "twice"),
    (lambda rows: rows + [{"process": P + "999998", "change": "lift", "survivor": P + "000401", "trim": "T18"}],
     "not a process in the core"),
])
def test_a_broken_plan_is_refused(prev, edit, message):
    with pytest.raises(ValueError, match=message):
        tampered(prev, edit)


def test_a_process_another_names_is_refused(prev):
    g = copy(prev[0])
    g.add((URIRef(P + "000426"), d.DSBP.governedBy, URIRef(P + "000404")))
    original = b45.read_csv
    try:
        with pytest.raises(ValueError, match="names DSBP-P-000404"):
            b45.plan(g)
    finally:
        b45.read_csv = original


# The fidelity rule ----------------------------------------------------------------------------------------------------

def test_every_removed_process_lands_in_its_survivor(prev, built):
    assert b45.fidelity_losses(prev[0], built[0], lifts(), built[7]) == []


@pytest.mark.parametrize("ident", ["000404", "000499", "000512", "000670"])
def test_a_broken_copy_fails_the_fidelity_check(prev, built, ident):
    """Drop one sentence of the removed process's words from its survivor: the check fails."""
    after = copy(built[0])
    row = next(r for r in lifts() if r["process"] == P + ident)
    s = URIRef(row["survivor"])
    note = next(o for o in after.objects(s, SKOS.scopeNote) if str(o).startswith("Steps and merged work"))
    definition = str(prev[0].value(URIRef(P + ident), SKOS.definition))
    assert definition in str(note)
    after.remove((s, SKOS.scopeNote, note))
    after.add((s, SKOS.scopeNote, Literal(str(note).replace(definition, "(gone)"), lang="en")))
    assert any(ident in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


def test_a_dropped_source_fails_the_fidelity_check(prev, built):
    after = copy(built[0])
    src = URIRef("https://w3id.org/ds-bp/ontology/source/apqc-pcf-7.2.2/element/20962")
    for s in [URIRef(P + "000401"), URIRef(P + "000406")]:
        after.remove((s, DCTERMS.references, src))
    assert any("element/20962" in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


def test_a_missing_merged_flow_fails_the_fidelity_check(prev, built):
    after = copy(built[0])
    s = URIRef(P + "000501")
    v = next(prev[0].objects(URIRef(P + "000512"), d.DSBP.primaryOutputFlow))
    after.remove((s, d.DSBP.primaryOutputFlow, v))
    assert any("flow" in f for f in b45.fidelity_losses(prev[0], after, lifts(), built[7]))


def test_the_build_refuses_a_loss(prev, monkeypatch):
    real = b45.carried
    monkeypatch.setattr(b45, "carried", lambda g, x, change: real(g, x, change).split(":")[0] + ": (cut)")
    with pytest.raises(ValueError, match="the fidelity rule fails"):
        b45.build()


def test_the_fidelity_table_names_items_for_every_removed_process(built):
    table = built[7]
    assert [t["process"] for t in table] == [r["process"] for r in lifts()]
    assert all(t["distinctive_items"] and t["lands_in"].startswith("skos:scopeNote") for t in table)
    assert all(t["lands_in"].endswith("skos:definition") == (t["change"] == "merge") for t in table)


def test_the_merged_survivors_definitions_name_the_merged_work(built):
    g = built[0]
    d497 = str(g.value(URIRef(P + "000497"), SKOS.definition))
    d501 = str(g.value(URIRef(P + "000501"), SKOS.definition))
    for phrase in ("innovation vision and implementation plans", "market needs and signals", "R&D effort",
                   "ideation from evidenced needs", "regulatory dimensions"):
        assert phrase in d497
    for phrase in ("lifecycle and portfolio", "technology needs", "valuing and assessing portfolio elements",
                   "stage, stop, accelerate, extend, reposition, and retirement recommendations",
                   "regulatory and quality gates"):
        assert phrase in d501


def test_each_removed_process_has_an_excluded_map_row_naming_its_survivor(built):
    rows = {r["baseline_iri"]: r for r in built[1]}
    prev_rows = {r["new_iri"]: r for r in b45.PREV.build()[1] if r["new_iri"]}
    for r in lifts():
        old = prev_rows[r["process"]]["baseline_iri"]
        m = rows[old]
        assert m["status"] == "excluded" and m["new_iri"] == ""
        verb = "lifted into the scope note of" if r["change"] == "lift" else "merged into"
        assert f"{verb} {r['survivor']}, which carries its definition and work (trim {r['trim']}, DSBP-DEC-0120)" \
            in m["note"]


def test_the_readme_fidelity_table_matches_fidelity_csv(built):
    text = (HERE / "README.md").read_text(encoding="utf-8")
    for t in built[7]:
        line = (f"| {t['process'][len(P) - 7:]} {t['label']} | {t['trim']} {t['change']} | {t['distinctive_items']} | "
                f"{t['survivor'][len(P) - 7:]} {t['survivor_label']}: {t['lands_in']} |")
        assert line in text, t["process"]


# Nothing else changes -------------------------------------------------------------------------------------------------

def test_nothing_else_changes(prev, built):
    before, after = prev[0], built[0]
    removed = {URIRef(r["process"]) for r in lifts()}
    survivors = {URIRef(r["survivor"]) for r in lifts()} | {URIRef(r["process"]) for r in b45.read_csv("survivors.csv")}
    gone = set(before) - set(after)
    added = set(after) - set(before)
    assert all(s in removed or o in removed or (s in survivors and p == SKOS.definition) for s, p, o in gone)
    assert {s for s, _, _ in added} == survivors
    assert {p for _, p, _ in added} <= {SKOS.scopeNote, SKOS.changeNote, SKOS.definition, DCTERMS.source,
                                         DCTERMS.references, d.DSBP.keyInputFlow, d.DSBP.primaryOutputFlow}
    assert {s for s, p, _ in gone if p == SKOS.definition and s not in removed} == {URIRef(P + "000497"),
                                                                                    URIRef(P + "000501")}
    for i in (3, 4, 5, 6):
        assert built[i] == prev[i], i
    old = {r["new_iri"]: r["baseline_iri"] for r in prev[1] if r["new_iri"]}
    assert built[2] == prev[2] | {d.local_id(old[r["process"]]) for r in lifts()} | {d.local_id(str(s)) for s in
                                                                                       survivors}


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


def test_the_core_fails_check_taxonomy_only_where_b28s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    assert all(sum(bool(re.fullmatch(r["pattern"], f)) for r in known) == 1 for f in fails)
    assert len(fails) == sum(int(r["count"]) for r in known)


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


@pytest.fixture(scope="module")
def counts(prev, built):
    removed_old = {r["baseline_iri"].rsplit("/", 1)[1] for r in built[1]
                   if r["status"] == "excluded" and "DSBP-DEC-0120" in r["note"]}
    held_facts = [r for r in built[5] if r["note"].startswith("held")
                  and any(end in removed_old for end in r["baseline_iri"].rsplit("/", 1)[1].split("--")[::2])]
    survivors = {r["survivor"] for r in lifts()}
    return {"removed": len(removed_old), "before": len(d.processes(prev[0])), "after": len(d.processes(built[0])),
            "survivors": len(survivors), "held_facts": len(held_facts), "held": len(b45.read_csv("held.csv"))}


def test_the_figures_hold_together(counts):
    c = counts
    assert c["removed"] == REMOVED == sum(PER_TRIM.values()) == LIFTED + MERGED
    assert c["before"] - c["after"] == REMOVED
    assert c["held"] == len(HELD)


def test_the_readme_states_the_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"N processes leave the core: N lifted and N merged", text) == [c["removed"], LIFTED, MERGED]
    assert figures(r"from N processes to N", text) == [c["before"], c["after"]]
    assert figures(r"T18: N; T19: N; T20: N; T21: N", text) == list(PER_TRIM.values())
    assert figures(r"into N survivors", text) == [c["survivors"]]
    assert figures(r"N facts? that waits? for evidence ha(?:s|ve) an end", text) == [c["held_facts"]]


def test_the_decision_row_states_the_figures(counts):
    text, c = row("DSBP-DEC-0120"), counts
    assert "batches/B45-marketing-lifts/" in text
    assert figures(r"N processes leave the core: N lifted and N merged", text) == [c["removed"], LIFTED, MERGED]
    assert figures(r"from N processes to N", text) == [c["before"], c["after"]]
    assert "Merges and lifts; moves one by one" in text
    assert re.search(r"Proposed \(delegated under DSBP-DEC-0040\), pending the independent review|Decided "
                     r"\(delegated under DSBP-DEC-0040\)", text)


def test_build_status_records_the_batch(counts):
    text = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B45" in text and "DSBP-DEC-0120" in text
    assert figures(r"B45 \(C9, DSBP-DEC-0120\)[^.]*?N processes leave the core", text) == [counts["removed"]]


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt",
                 "--fidelity-out": HERE / "fidelity.csv"}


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


def test_the_release_maps_pass_v2(baseline):
    core = d.load(RELEASE_FILES["--out"])
    rows = d.read_map(RELEASE_FILES["--map-out"])
    assert d.nothing_lost(baseline, rows, core) == []
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(RELEASE_FILES["--fact-map-out"]), core, rows) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    """Taken over from B28's test (DSBP-DEC-0092)."""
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
    """Taken over from B28's test (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B45-marketing-lifts/test_b45_marketing_lifts.py" in out.stdout.decode().split()
