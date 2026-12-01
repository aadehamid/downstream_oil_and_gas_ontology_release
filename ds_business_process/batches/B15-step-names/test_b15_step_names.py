"""Tests for batch B15, part 3 of the rewrite of 1.2's editorial notes, the names of 1.2's steps, written before the
release files were rebuilt (validation first, DSBP-DEC-0011).

* rules.csv lists 7 rules, 125 matches: R1 for the 96 names of 1.2's naming pass, R2 and R3 for the 5 of its tree
  pass, R4 for the 4 of the human gate of its definition triangulation, R5 for the 1 cosmetic item of its tree
  reconciliation, R6 and R7 for the 19 bare "3b" of its definition triangulation. The test writes each rule's pattern
  and replacement out itself. Each rule turns its example into its stated result, and the list is refused when a rule breaks its
  rules.
* On the core this batch builds, no editorial note or provenance of a process keeps a match of any rule; every date
  is kept; each changed literal is exactly the old one with the rules applied, and nothing else in it changes, its
  language tag and datatype included.
* removed-steps.csv lists each of the 125 removed step names and is what the script writes; no literal of the built
  core cites a removed step by its number.
* Check V5 does not change: 1,031 before and after.
* No IRI changes, no process is added or removed, and no migration-map row changes.
* Nothing else differs from B14's core: 118 processes change, one value each; all 118 were on the approved list
  already; 556 processes, 19 citing nothing, as before. The README's "Still open" counts are what this batch's core
  holds.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B14's.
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

_spec = importlib.util.spec_from_file_location("b15_build_candidate", HERE / "build_candidate.py")
b15 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b15)

IGNORE = frozenset({SKOS.notation})
V5 = 1031
CHANGED, VALUES, NEWLY_APPROVED, ALREADY_APPROVED = 118, 118, 0, 118
MATCHES = {"R1": (96, 95), "R2": (3, 3), "R3": (2, 2), "R4": (4, 4), "R5": (1, 1), "R6": (18, 18), "R7": (1, 1)}
# Each rule's pattern and replacement, written out here rather than read from rules.csv, so a wrong replacement in
# rules.csv with a matching example still fails.
PINNED = {
    "R1": (r"\bStep 3d naming pass\b", "1.2's naming pass"),
    "R2": (r"\bthe Step 3d tree pass\b", "1.2's tree pass"),
    "R3": (r"\bStep 3d tree pass for 1\.2's change\b", "1.2's tree pass for its change"),
    "R4": (r"\b(The|the) Step 3b human gate\b", r"\1 human gate of 1.2's definition triangulation"),
    "R5": (r"\bcosmetic Step 3d item\b", "cosmetic item of 1.2's tree reconciliation"),
    "R6": (r"\bat 3b\b", "in 1.2's definition triangulation"),
    "R7": (r"\bWorkbook 3b review note\b", "1.2's definition-triangulation review note"),
}
# A step of 1.2 named by its number, in any of the forms the core used: "Step 3d", "step 7", or a bare "3b".
ANY_STEP = re.compile(r"\b(?:[Ss]tep (\d+[a-z]?)|(3[a-d]))\b")
DATE = re.compile(r"20\d\d-\d\d-\d\d")


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b14():
    return b15.B14.build()


@pytest.fixture(scope="module")
def built():
    return b15.build()


@pytest.fixture(scope="module")
def rules():
    return b15.read_rules()


def texts(g: rdflib.Graph):
    """Every editorial note and provenance of a process, as (subject, property, literal)."""
    for s in d.processes(g):
        for pred in b15.FIELDS:
            for o in g.objects(s, pred):
                yield s, pred, o


def test_the_rules_are_the_slice(rules):
    assert [r["id"] for r in rules] == ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]
    assert {r["id"]: (int(r["count"]), int(r["values"])) for r in rules} == MATCHES
    assert sum(int(r["count"]) for r in rules) == 125
    assert {r["id"]: (r["pattern"], r["replacement"]) for r in rules} == PINNED


def test_each_rules_example_gives_its_result(rules):
    for r in rules:
        assert r["rx"].sub(r["replacement"], r["example_old"]) == r["example_new"], r["id"]
        assert DATE.findall(r["example_old"]) == DATE.findall(r["example_new"]), r["id"]


def test_no_match_of_a_rule_is_left(b14, built, rules):
    for r in rules:
        before = sum(len(r["rx"].findall(str(o))) for _, _, o in texts(b14[0]))
        after = sum(len(r["rx"].findall(str(o))) for _, _, o in texts(built[0]))
        assert (before, after) == (MATCHES[r["id"]][0], 0), r["id"]
    # What is left in the notes and provenances names step 7 of a playbook, on two processes, and nothing else.
    left = [(d.local_id(str(s)), m.group(0)) for s, _, o in texts(built[0]) for m in ANY_STEP.finditer(str(o))]
    assert sorted(left) == [("DSBP-P-000109", "step 7"), ("DSBP-P-000118", "step 7")], left


def test_each_changed_literal_is_the_old_one_with_the_rules_applied(b14, built, rules):
    g0, g1 = b14[0], built[0]
    n = 0
    for s in d.processes(g0):
        for pred in b15.FIELDS:
            before = set(g0.objects(s, pred))
            after = set(g1.objects(s, pred))
            expected = set()
            for lit in before:
                # Written out here rather than through the script's rewrite(), so a wrong script fails. The whole
                # literal is compared, its language tag and datatype too.
                text = new = str(lit)
                for pattern, replacement in PINNED.values():
                    new = re.sub(pattern, replacement, new)
                expected.add(Literal(new, lang=lit.language, datatype=lit.datatype))
                if new != text:
                    n += 1
                    assert DATE.findall(new) == DATE.findall(text), d.local_id(str(s))
            assert after == expected, (d.local_id(str(s)), str(pred))
    assert n == VALUES


@pytest.fixture(scope="module")
def steps(b14, rules):
    return b15.removed_steps(b14[0], rules)


def test_the_removed_steps_are_every_match(b14, built, steps):
    for rid, (count, _) in MATCHES.items():
        assert [r["rule"] for r in steps].count(rid) == count, rid
    by_id = {d.local_id(str(s)): s for s in d.processes(b14[0])}
    field = {"editorialNote": SKOS.editorialNote, "provenance": DCTERMS.provenance}
    for r in steps:
        s = by_id[r["id"]]
        old = " ".join(str(o) for o in b14[0].objects(s, field[r["field"]]))
        new = " ".join(str(o) for o in built[0].objects(s, field[r["field"]]))
        assert r["passage"] in old and r["passage"] not in new, r
        assert r["step"] in r["passage"] and ANY_STEP.search(r["passage"]), r
    assert {r["step"] for r in steps} == {"3b", "3d"}


def test_the_removed_steps_file_is_the_list(steps):
    with (HERE / "removed-steps.csv").open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == b15.REMOVED_COLUMNS
        assert list(reader) == steps


def test_no_literal_cites_a_removed_step(built, steps):
    """No anchor leaves the core: the step names this batch removes are cited nowhere else in it. What is left names
    step 4, as the title of a document of 1.2, step 3b, in one class definition, and step 7 of a playbook, four times on
    two processes."""
    left = {}
    for s, p, o in built[0]:
        if isinstance(o, Literal):
            for m in ANY_STEP.finditer(str(o)):
                left.setdefault(m.group(1) or m.group(2), []).append(str(p))
    assert sorted(left) == ["3b", "4", "7"]
    assert left["3b"] == [str(SKOS.definition)]
    assert len(left["7"]) == 4
    assert set(left["4"]) == {str(DCTERMS.bibliographicCitation)} and len(left["4"]) == 16


def test_v5_does_not_change(b14, built):
    before, after = d.company_neutral(b14[0]), d.company_neutral(built[0])
    assert sorted(before) == sorted(after)
    assert len(after) == V5


def test_the_iris_do_not_change(b14, built):
    assert d.processes(b14[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556
    subjects = lambda g: {s for s in g.subjects() if isinstance(s, URIRef)}  # noqa: E731
    assert subjects(b14[0]) == subjects(built[0])


def test_no_map_row_changes(b14, built):
    assert b14[1] == built[1]


def test_only_the_notes_and_change_notes_change_from_b14(b14, built):
    g0, g1 = b14[0], built[0]
    diff = set(g0) ^ set(g1)
    assert {t[1] for t in diff} <= set(b15.FIELDS) | {SKOS.changeNote}
    changed = {t[0] for t in diff}
    assert len(changed) == CHANGED
    added_notes = {t for t in set(g1) - set(g0) if t[1] == SKOS.changeNote}
    note = Literal(f"Revised by batch B15 under {b15.DECISION}.", lang="en")
    assert added_notes == {(s, SKOS.changeNote, note) for s in changed}
    removed = [t for t in set(g0) - set(g1)]
    assert len(removed) == VALUES


def test_the_counts(b14, built):
    assert len(built[2] - b14[2]) == NEWLY_APPROVED
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    changed = {t[0] for t in set(b14[0]) ^ set(built[0])}
    local = {d.local_id(rows[str(s)]["baseline_iri"]) for s in changed}
    assert built[2] == b14[2] | local
    assert len(local & b14[2]) == ALREADY_APPROVED
    assert none_count(built[0]) == 19


STILL_OPEN = {  # the README's "Still open" counts: (pattern, case-insensitive) -> (marks, concepts)
    (r"\bbatch \d+", True): (566, 270),
    (r"\bb\d+\b", False): (239, 113),
    (r"\bStep \d+[a-z]?\b", False): (17, 17),
    (r"\bstep 7\b", False): (4, 2),
    (r"\bOption [A-Z0-9]\b", False): (29, 25),
}


STILL_OPEN_LINES = [  # each count as the README's "Still open" list states it
    r"^- 566 batch numbers on 270 concepts, among",
    r'^- 239 review shorthands such as "b26 precedent" on 113;$',
    r'^- 17 step names \("Step 4 modelling decisions"\) on 17;$',
    r'^- 4 playbook step references \("playbook step 7"\) on 2;$',
    r'^- 29 option letters \("Option A"\) on 25;$',
]


def readme_still_open() -> str:
    text = (HERE / "README.md").read_text(encoding="utf-8")
    return text.split("## Still open", 1)[1].split("\n## ", 1)[0]


def test_the_readme_states_the_still_open_counts():
    section = readme_still_open()
    for line in STILL_OPEN_LINES:
        assert re.search(line, section, re.M), line
    stated = [tuple(int(x.replace(",", "")) for x in m) for m in
              re.findall(r"^- ([\d,]+) [a-z ]+(?:\([^)]*\) |such as \S+ \S+ )?on ([\d,]+)", section, re.M)]
    assert stated == list(STILL_OPEN.values())


def test_the_still_open_counts(built):
    for (pattern, nocase), (marks, concepts) in STILL_OPEN.items():
        rx = re.compile(pattern, re.I if nocase else 0)
        n, subjects = 0, set()
        for s, _, o in built[0]:
            if isinstance(o, Literal):
                found = rx.findall(str(o))
                if found:
                    n += len(found)
                    subjects.add(s)
        assert (n, len(subjects)) == (marks, concepts), pattern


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


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


def test_the_decision_is_recorded_as_delegated():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {b15.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (" in row, "a decided row quotes the independent review"
    assert "rules.csv" in decision


# The list is refused when a rule breaks its rules -----------------------------------------------------------------

def write(tmp_path, rows):
    path = tmp_path / "rules.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b15.COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


def raw():
    with b15.RULES.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.mark.parametrize("change, message", [
    ({"id": "rule 1"}, "an ID of its own"),
    ({"pattern": "Step ("}, "does not compile"),
    ({"pattern": r"^Batch \d+", "replacement": "x"}, "must match a step name"),
    ({"count": "0"}, "whole number of 1 or more"),
    ({"values": "97"}, "more values than"),
    ({"reason": " "}, "needs its reason"),
    ({"example_new": "is a WEAK generic match. 1.2's naming pass — scope-ambiguity Batch 2 (A+B+C"}, "the example gives"),
    ({"replacement": "1.2's step 3d naming pass"}, "the example gives"),
])
def test_a_broken_rule_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        b15.read_rules(write(tmp_path, [dict(raw()[0], **change)]))


def test_an_example_that_keeps_a_number_or_drops_a_date_is_refused(tmp_path):
    row = dict(raw()[0], replacement="1.2's Step 3d pass",
               example_new="is a WEAK generic match. 1.2's Step 3d pass — scope-ambiguity Batch 1 (A+B+C")
    with pytest.raises(ValueError, match="still carries a step number"):
        b15.read_rules(write(tmp_path, [row]))
    row = dict(raw()[2], pattern=r"\bStep 3d tree pass for 1\.2's change that moved nodes out of Refinery Planning "
               r"\(2026-09-21\)", replacement="1.2's tree pass for its change",
               example_new="1.2's tree pass for its change")
    with pytest.raises(ValueError, match="keep the old dates"):
        b15.read_rules(write(tmp_path, [row]))


def test_two_rules_with_one_id_are_refused(tmp_path):
    with pytest.raises(ValueError, match="an ID of its own"):
        b15.read_rules(write(tmp_path, [raw()[0]] * 2))


@pytest.mark.parametrize("change, message", [
    ({"count": "95"}, "matches 96 times in 95 values, not 95 in 95"),
    ({"values": "1"}, "not 96 in 1"),
])
def test_a_rule_that_does_not_match_b14s_core_as_stated_is_refused(b14, rules, change, message):
    g, rows, _ = b14
    g = rdflib.Graph() + g
    with pytest.raises(ValueError, match=message):
        b15.apply(g, [dict(r) for r in rows], [dict(rules[0], **change)])


def test_a_rule_that_changes_a_date_is_refused(b14, rules):
    g, rows, _ = b14
    g = rdflib.Graph() + g
    bad = dict(rules[2], rx=re.compile(r"Step 3d tree pass for 1\.2's change that moved nodes out of Refinery Planning "
                                      r"\(2026-09-21\)"), replacement="1.2's tree pass for its change")
    with pytest.raises(ValueError, match="changed the dates"):
        b15.apply(g, [dict(r) for r in rows], [bad])


# The taxonomy gate (DSBP-DEC-0045), with B7's list of known failures ------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B7-sources" / "taxonomy-known.csv"
CODE_PROPERTIES = (str(d.CORE.evidenceRow), str(d.CORE.sourceRow), str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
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


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--steps-out": HERE / "removed-steps.csv"}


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


def test_the_release_map_has_its_columns_and_unix_line_ends():
    data = RELEASE_FILES["--map-out"].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
