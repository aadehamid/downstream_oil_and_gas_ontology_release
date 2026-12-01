"""Tests for batch B23, the company passages in seven scope notes become examples, written before the release files
were rebuilt (validation first, DSBP-DEC-0011).

* `texts.csv` has one row for each of the 7 scope notes V5 fails on, and is refused when a row breaks a rule.
* Each scope note is B22's with exactly its row's passage replaced, compared as a whole literal (value, language tag and
  datatype). Each example is its row's text, with the scope note's language tag; 5 are the passage itself, and each
  keeps the citation the passage gave.
* The core is B22's less the 7 old scope notes, plus the 7 new ones, 7 examples and 7 change notes, and nothing else.
  The process map, term map, source map, fact map and removals list are B22's; the approved list is B22's plus the 7
  processes.
* Check V5 falls from 13 to 4, losing exactly the 9 scope-note failures; checks V2 (with the term, source and fact maps)
  to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds with B22's known
  failures.
* The README, the decision row, BUILD-STATUS and the earlier batches' dated notes state the figures.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B22's.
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
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b23_build_candidate", HERE / "build_candidate.py")
b23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b23)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 13, 4
NOTES, FAILURES = 7, 9  # the scope notes and their V5 failures
VERBATIM, RESTATED = 5, 2  # examples that are the passage itself, and those that restate it
OLD_HEADER = 3  # the ontology's own IRI and its 2 version IRIs
PROCESSES = {"DSBP-P-000114", "DSBP-P-000347", "DSBP-P-000359", "DSBP-P-000360", "DSBP-P-000365", "DSBP-P-000473",
             "DSBP-P-000657"}
CITATION = re.compile(r"\((?:[^()]*?, )?((?:MPC|MPLX) [^()]*?)\)")


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b22():
    return b23.B22.build()


@pytest.fixture(scope="module")
def built():
    return b23.build()


@pytest.fixture(scope="module")
def texts():
    return b23.read_texts()


# The list -----------------------------------------------------------------------------------------------------------

def test_one_row_for_each_scope_note_v5_fails_on(b22, texts):
    assert {d.local_id(r["subject"]) for r in texts} == PROCESSES and len(texts) == NOTES
    fails = [f for f in d.company_neutral(b22[0]) if "skos:scopeNote" in f]
    assert len(fails) == FAILURES
    assert {f.split()[1] for f in fails} == PROCESSES


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "texts.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b23.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("change, message", [
    (lambda r: r.update(subject="https://w3id.org/ds-bp/ontology/cadence"), "neutral IRI"),
    (lambda r: r.update(old="no company here"), "names no company term"),
    (lambda r: r.update(new=r["new"] + " MPC"), "keeps"),
    (lambda r: r.update(example=""), "needs"),
    (lambda r: r.update(reason=""), "needs"),
    (lambda r: r.update(new=r["old"]), "needs"),
])
def test_a_broken_row_is_refused(texts, tmp_path, change, message):
    rows = [dict(r) for r in texts]
    change(rows[0])
    with pytest.raises(ValueError, match=message):
        b23.read_texts(write(tmp_path, rows))


def test_a_repeated_subject_is_refused(texts, tmp_path):
    with pytest.raises(ValueError, match="one row for each process"):
        b23.read_texts(write(tmp_path, [dict(r) for r in texts] + [dict(texts[0])]))


def test_an_example_naming_a_company_system_is_refused(texts, tmp_path):
    system = next(t for t, _, kind in d.read_terms() if kind == "system")
    rows = [dict(r) for r in texts]
    rows[0]["example"] += f" {system}"
    with pytest.raises(ValueError, match="company-built system"):
        b23.read_texts(write(tmp_path, rows))


def test_a_dropped_date_is_refused(texts, tmp_path):
    rows = [dict(r) for r in texts]
    rows[0]["old"] += " (the decision of 2026-10-19)"
    with pytest.raises(ValueError, match="drops a date"):
        b23.read_texts(write(tmp_path, rows))


def test_a_row_that_does_not_match_b22s_core_is_refused(b22, texts):
    g = copy(b22[0])
    rows = [dict(r) for r in texts]
    rows[0]["old"] = rows[0]["old"].replace("Gains", "Gain")
    with pytest.raises(ValueError, match="exactly once"):
        b23.apply(g, rows)


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


# The texts ----------------------------------------------------------------------------------------------------------

def test_each_scope_note_is_b22s_with_the_passage_replaced(b22, built, texts):
    before, after = b22[0], built[0]
    for r in texts:
        s = URIRef(r["subject"])
        old = [o for o in before.objects(s, SKOS.scopeNote) if r["old"] in str(o)]
        assert len(old) == 1
        want = Literal(str(old[0]).replace(r["old"], r["new"]), lang=old[0].language, datatype=old[0].datatype)
        others = set(before.objects(s, SKOS.scopeNote)) - {old[0]}
        assert set(after.objects(s, SKOS.scopeNote)) == others | {want}
        assert want.language == "en" and want.datatype is None


def test_each_example_is_its_rows_text_and_keeps_the_citation(built, texts):
    g = built[0]
    verbatim = 0
    for r in texts:
        s = URIRef(r["subject"])
        assert list(g.objects(s, SKOS.example)) == [Literal(r["example"], lang="en")]
        verbatim += r["example"] in r["old"]
        cited = CITATION.findall(r["old"])
        assert cited and all(c in r["example"] for c in cited), d.local_id(r["subject"])
    assert verbatim == VERBATIM and len(texts) - verbatim == RESTATED


def test_only_the_scope_notes_examples_and_change_notes_differ(b22, built, texts):
    before, after = set(b22[0]), set(built[0])
    gone, new = before - after, after - before
    assert len(gone) == NOTES and {p for _, p, _ in gone} == {SKOS.scopeNote}
    assert len(new) == 3 * NOTES
    assert collections_count(new) == {SKOS.scopeNote: NOTES, SKOS.example: NOTES, SKOS.changeNote: NOTES}
    assert {d.local_id(str(s)) for s, _, _ in gone | new} == PROCESSES
    assert {str(o) for _, p, o in new if p == SKOS.changeNote} == {"Revised by batch B23 under DSBP-DEC-0094."}
    assert len(after) - len(before) == 2 * NOTES
    assert len(d.processes(built[0])) == 556 and none_count(built[0]) == 19


def collections_count(triples) -> dict:
    out = {}
    for _, p, _ in triples:
        out[p] = out.get(p, 0) + 1
    return out


def test_the_maps_are_b22s_and_the_approvals_are_the_changes(b22, built):
    for i in (1, 3, 4, 5, 6):
        assert built[i] == b22[i]
    assert built[2] == b22[2] | PROCESSES


def test_v5_loses_only_the_scope_note_failures(b22, built):
    before, after = d.company_neutral(b22[0]), d.company_neutral(built[0])
    assert (len(before), len(after)) == (V5_BEFORE, V5_AFTER)
    assert set(after) < set(before)
    assert len([f for f in before if f not in after]) == FAILURES
    assert all("skos:scopeNote" in f for f in before if f not in after)
    assert len([f for f in after if f.startswith("V5: the IRI https://w3id.org/mpc/")]) == OLD_HEADER
    assert [f for f in after if not f.startswith("V5: the IRI")] == [
        "V5: reference-model-assumption skos:definition contains 'MPC'"]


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


def test_v3_fails_without_the_approvals(baseline, b22, built):
    """Without this batch's approvals, check V3 fails only on the changed processes the earlier batches' approvals do
    not cover: DSBP-P-000114, new to the list, and DSBP-P-000365, on it under its neutral ID alone. The other 5 are
    approved under their old IDs too, from earlier batches."""
    g, rows, approved = built[:3]
    fails = d.only_approved_changed(baseline, g, rows, approved - PROCESSES, IGNORE)
    assert sorted(re.findall(r"\(now (DSBP-P-\d{6})\)", " ".join(fails))) == ["DSBP-P-000114", "DSBP-P-000365"]
    assert len(fails) == 2
    assert d.only_approved_changed(baseline, g, rows, b22[2], IGNORE) == [
        f for f in fails if "DSBP-P-000114" in f]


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


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


# The records state the figures --------------------------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    """Every figure the pattern finds, read as a whole number on word boundaries, so a digit put in front fails."""
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def readme() -> str:
    return (HERE / "README.md").read_text(encoding="utf-8")


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def test_the_readme_states_the_counts(texts):
    text = readme()
    assert figures(r"V5 falls from N to N", text) == [V5_BEFORE, V5_AFTER] * 2
    assert figures(r"check V5 \(company neutrality\) fails on N places", text) == [V5_BEFORE]
    assert figures(r"its N version IRIs", text) == [2, 2]
    assert figures(r"and N failures on N scope notes", text) == [FAILURES, NOTES]
    assert figures(r"Those N scope notes", text) == [NOTES]
    assert figures(r"one row for each of the N scope notes", text) == [NOTES]
    assert figures(r"N examples are the passage itself\. N restate", text) == [VERBATIM, RESTATED]
    assert figures(r"N scope notes gain words", text) == [2]
    assert figures(r"Each of the N processes gets", text) == [NOTES]
    assert figures(r"The core gains N triples, N examples and N change notes, and the N scope notes", text) == [
        2 * NOTES, NOTES, NOTES, NOTES]
    assert figures(r"still has N processes, and N still cite nothing", text) == [556, 19]
    assert figures(r"losing only the N scope-note failures", text) == [FAILURES] * 2
    assert figures(r"N of V5's N failures are the ontology's own IRI", text) == [OLD_HEADER, V5_AFTER]
    table = [line for line in text.splitlines() if line.startswith("| DSBP-P-")]
    assert {line.split()[1] for line in table} == PROCESSES
    assert sum("The passage itself" in line for line in table) == VERBATIM
    assert sum("| Restated:" in line for line in table) == RESTATED
    assert "No verified MPC procedure supports it" in text


def test_the_decision_row_holds_the_rule_and_the_figures():
    text = row(b23.DECISION)
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    if decision.endswith(" Decided (delegated under DSBP-DEC-0040)."):
        assert "Independent reviewer (" in text
    assert figures(r"out of N scope notes, which V5 failed N times", decision) == [NOTES, FAILURES]
    assert {f"DSBP-P-{x}" for x in re.findall(r"(?:DSBP-P-)?(\d{6})", decision)} == PROCESSES
    assert figures(r"N examples are the passage itself; N restate", decision) == [VERBATIM, RESTATED]
    assert figures(r"N gain words", decision) == [2]
    assert figures(r"each of the N processes gets", decision) == [NOTES]
    assert figures(r"gains N triples \(N examples and N change notes\)", decision) == [2 * NOTES, NOTES, NOTES]
    assert figures(r"still has N processes, N citing nothing", decision) == [556, 19]
    assert figures(r"V5 falls from N to N", decision) == [V5_BEFORE, V5_AFTER]
    assert figures(r"losing only the N scope-note failures; N of the N", decision) == [FAILURES, OLD_HEADER, V5_AFTER]
    assert figures(r"its N version IRIs", decision) == [2]
    assert "GOAL.md's done line 4" in decision and "GOAL.md, done line 4" in text
    assert "texts.csv" in decision


def test_build_status_states_the_v5_figure():
    status = (HERE.parents[1] / "BUILD-STATUS.md").read_text(encoding="utf-8")
    assert figures(r"V5's N company-term failures", status) == [V5_AFTER, V5_AFTER]
    assert figures(r"N before batch B23", status) == [V5_BEFORE, V5_BEFORE]
    assert figures(r"so that N of the N are IRIs left under the old namespace", status) == [OLD_HEADER, V5_AFTER]
    assert figures(r"the passages of N scope notes that name one company", status) == [NOTES]
    assert figures(r"the company passages of N scope notes to their processes", status) == [NOTES]
    assert "B23 applied on top (DSBP-DEC-0094, " in status


def test_the_earlier_batches_notes_state_what_remains():
    """The dated notes this batch added to the earlier batches' records."""
    notes = []
    for p in sorted(HERE.parent.glob("B*/README.md")):
        if p.parent == HERE:
            continue
        notes += re.findall(r"batch B23, DSBP-DEC-0094, gives[^)]*", " ".join(p.read_text(encoding="utf-8").split()))
    counts = [figures(r"V5 counts N", n) for n in notes]
    scoped = [figures(r"those N scope notes", n) for n in notes]
    assert sorted(map(tuple, counts)) == sorted([(V5_AFTER,)] * 5 + [()] * 2)
    assert sorted(map(tuple, scoped)) == sorted([(NOTES,)] * 5 + [()] * 2)
    assert len(notes) == 7


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B22-fact-dispositions" / "taxonomy-known.csv"
DSBP = "https://w3id.org/ds-bp/ontology/"
CODE_PROPERTIES = (DSBP + "evidenceRow", DSBP + "sourceRow", str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
    return fails


def test_the_core_fails_check_taxonomy_only_where_b22s_list_says(built, tmp_path):
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    unlisted = []
    for failure in taxonomy_failures(built[0], tmp_path):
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


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)
