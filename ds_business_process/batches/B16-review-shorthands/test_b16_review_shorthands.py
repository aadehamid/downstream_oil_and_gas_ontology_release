"""Tests for batch B16, part 4 of the rewrite of 1.2's editorial notes, the short forms of 1.2's review batches,
written before the release files were rebuilt (validation first, DSBP-DEC-0011).

* rules.csv lists 5 rules, 220 matches: R1 for the 1 list of six batches, R2 for the 6 lists of four, R3 for the 3
  lists of three, R4 for the 29 lists of two, R5 for the 181 single batches. The test writes each rule's pattern and
  replacement out itself. Each rule turns its example into its stated result, and the list is refused when a rule
  breaks its rules.
* On the core this batch builds, no literal keeps a short form, in any letter case ("b26", "B26"), except DSBP's own
  batches ("batch B14"); every number and date is kept; each changed literal is exactly the old one with the rules
  applied, and nothing else in it changes, its language tag and datatype included.
* removed-shorthands.csv lists each of the 220 replaced passages and is what the script writes; every batch number
  they cite resolves through batch B14's removed-labels.csv.
* Check V5 does not change: 1,031 before and after.
* No IRI changes, no process is added or removed, and no migration-map row changes.
* Nothing else differs from B15's core: 113 processes change, in 147 values; all 113 were on the approved list
  already; 556 processes, 19 citing nothing, as before. The README's "Still open" counts are what this batch's core
  holds.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B15's.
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

_spec = importlib.util.spec_from_file_location("b16_build_candidate", HERE / "build_candidate.py")
b16 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b16)

IGNORE = frozenset({SKOS.notation})
V5 = 1031
CHANGED, VALUES, NEWLY_APPROVED, ALREADY_APPROVED = 113, 147, 0, 113
MATCHES = {"R1": (1, 1), "R2": (6, 6), "R3": (3, 3), "R4": (29, 26), "R5": (181, 120)}
# Each rule's pattern and replacement, written out here rather than read from rules.csv, so a wrong replacement in
# rules.csv with a matching example still fails.
_B = r"/b?(\d\d)"
PINNED = {
    "R1": (r"\bb(\d\d)" + _B * 5 + r"\b", r"batches \1/\2/\3/\4/\5/\6"),
    "R2": (r"\bb(\d\d)" + _B * 3 + r"\b", r"batches \1/\2/\3/\4"),
    "R3": (r"\bb(\d\d)" + _B * 2 + r"\b", r"batches \1/\2/\3"),
    "R4": (r"\bb(\d\d)" + _B + r"\b", r"batches \1/\2"),
    "R5": (r"\bb(\d\d)\b", r"batch \1"),
}
# A batch in the short form, in either letter case: "b26", "B26", "b23/24".
ANY_SHORT = re.compile(r"\b[Bb]\d+(?:/[Bb]?\d+)*\b")
NUMBER = re.compile(r"\d+")
FLOW_PREFIX = "1.2's review "
# Matches in key input flows: 11, in 11 values on 10 processes.
FLOW_MATCHES, FLOW_VALUES, FLOW_PROCESSES = 11, 11, 10
FIELD = {name: pred for pred, name in b16.FIELDS.items()}


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b15():
    return b16.B15.build()


@pytest.fixture(scope="module")
def built():
    return b16.build()


@pytest.fixture(scope="module")
def rules():
    return b16.read_rules()


def texts(g: rdflib.Graph):
    """Every scope note, editorial note, provenance and key input flow of a process, as (subject, property, literal)."""
    for s in d.processes(g):
        for pred in b16.FIELDS:
            for o in g.objects(s, pred):
                yield s, pred, o


def test_the_rules_are_the_slice(rules):
    assert [r["id"] for r in rules] == ["R1", "R2", "R3", "R4", "R5"]
    assert {r["id"]: (int(r["count"]), int(r["values"])) for r in rules} == MATCHES
    assert sum(int(r["count"]) for r in rules) == 220
    assert {r["id"]: (r["pattern"], r["replacement"]) for r in rules} == PINNED
    # In a key input flow each rule writes the batch as 1.2's review batch, so "(batch 37)" is not read as a batch of
    # product; written out here too.
    assert {r["id"]: r["flow_replacement"] for r in rules} == {k: FLOW_PREFIX + v for k, (_, v) in PINNED.items()}


def test_each_rules_example_gives_its_result(rules):
    for r in rules:
        assert r["rx"].sub(r["replacement"], r["example_old"]) == r["example_new"], r["id"]
        assert NUMBER.findall(r["example_old"]) == NUMBER.findall(r["example_new"]), r["id"]


def test_no_short_form_is_left(b15, built, rules):
    # The rules run in order, longest list first, so a shorter rule counts only what the longer ones left.
    before = {r["id"]: 0 for r in rules}
    for _, _, o in texts(b15[0]):
        text = str(o)
        for r in rules:
            before[r["id"]] += len(r["rx"].findall(text))
            text = r["rx"].sub(r["replacement"], text)
    assert before == {rid: count for rid, (count, _) in MATCHES.items()}
    for r in rules:
        assert sum(len(r["rx"].findall(str(o))) for _, _, o in texts(built[0])) == 0, r["id"]
    # Before, every short form sat in one of these four fields of a process, and all were lower case; after, a "B"
    # and a number is left only as one of DSBP's own batches, "batch B14", and no short form is left anywhere.
    old = [(s, p) for s, p, o in b15[0] if isinstance(o, Literal) for m in re.finditer(r"\bb\d+", str(o))]
    assert len(old) == 239 and {p for _, p in old} <= set(b16.FIELDS)
    for s, p, o in built[0]:
        if isinstance(o, Literal):
            text = str(o)
            for m in ANY_SHORT.finditer(text):
                assert re.fullmatch(r"B\d+", m.group(0)) and text[:m.start()].endswith("batch "), (str(s), m.group(0))


def test_each_changed_literal_is_the_old_one_with_the_rules_applied(b15, built):
    g0, g1 = b15[0], built[0]
    n = 0
    for s in d.processes(g0):
        for pred in b16.FIELDS:
            before = set(g0.objects(s, pred))
            after = set(g1.objects(s, pred))
            expected = set()
            for lit in before:
                # Written out here rather than through the script's rewrite(), so a wrong script fails. The whole
                # literal is compared, its language tag and datatype too.
                text = new = str(lit)
                flow = pred == FIELD["keyInputFlow"]
                for pattern, replacement in PINNED.values():
                    new = re.sub(pattern, (FLOW_PREFIX if flow else "") + replacement, new)
                expected.add(Literal(new, lang=lit.language, datatype=lit.datatype))
                if new != text:
                    n += 1
                    assert NUMBER.findall(new.replace(FLOW_PREFIX, "")) == NUMBER.findall(text), d.local_id(str(s))
            assert after == expected, (d.local_id(str(s)), str(pred))
    assert n == VALUES


@pytest.fixture(scope="module")
def shorthands(b15, rules):
    return b16.removed_shorthands(b15[0], rules)


def test_the_replaced_short_forms_are_every_match(b15, built, shorthands):
    for rid, (count, _) in MATCHES.items():
        assert [r["rule"] for r in shorthands].count(rid) == count, rid
    by_id = {d.local_id(str(s)): s for s in d.processes(b15[0])}
    for r in shorthands:
        s = by_id[r["id"]]
        old = " ".join(str(o) for o in b15[0].objects(s, FIELD[r["field"]]))
        new = " ".join(str(o) for o in built[0].objects(s, FIELD[r["field"]]))
        assert re.search(rf"\b{re.escape(r['passage'])}\b", old) and not re.search(rf"\b{re.escape(r['passage'])}\b", new), r
        assert r["batches"].split("/") == NUMBER.findall(r["passage"]), r
    assert sum(len(r["batches"].split("/")) for r in shorthands) == 278


def test_the_replaced_short_forms_file_is_the_list(shorthands):
    with (HERE / "removed-shorthands.csv").open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == b16.REMOVED_COLUMNS
        assert list(reader) == shorthands


def test_every_batch_cited_resolves_through_b14s_labels(shorthands):
    """Each batch the short forms cite opened notes of its own in 1.2, and batch B14's removed-labels.csv keeps the
    label it gave them (its rule R1, 1.2's intake review)."""
    with (HERE.parent / "B14-batch-numbers" / "removed-labels.csv").open(newline="", encoding="utf-8") as fh:
        labelled = {r["batch"].zfill(2) for r in csv.DictReader(fh) if r["rule"] == "R1"}
    cited = {n for r in shorthands for n in r["batches"].split("/")}
    assert cited and cited <= labelled, sorted(cited - labelled)


def test_only_the_four_fields_and_change_notes_change_from_b15(b15, built):
    g0, g1 = b15[0], built[0]
    diff = set(g0) ^ set(g1)
    assert {t[1] for t in diff} <= set(b16.FIELDS) | {SKOS.changeNote}
    changed = {t[0] for t in diff}
    assert len(changed) == CHANGED
    added_notes = {t for t in set(g1) - set(g0) if t[1] == SKOS.changeNote}
    note = Literal(f"Revised by batch B16 under {b16.DECISION}.", lang="en")
    assert added_notes == {(s, SKOS.changeNote, note) for s in changed}
    assert len([t for t in set(g0) - set(g1)]) == VALUES


def test_no_key_input_flow_keeps_a_bare_batch_citation(b15, built):
    # A key input flow names what flows in; "Daily reconciled positions (batch 37)" could be read as a batch of
    # product, so every batch it cites is written as 1.2's review batch, in any letter case.
    bare = re.compile(r"(?<!1\.2's review )\bbatch(?:es)? \d", re.I)
    cited = re.compile(r"1\.2's review batch(?:es)? \d")
    flows = [(s, str(o)) for s, p, o in texts(built[0]) if p == FIELD["keyInputFlow"]]
    assert not [(d.local_id(str(s)), t) for s, t in flows if bare.search(t)]
    hits = [(s, t) for s, t in flows if cited.search(t)]
    assert (sum(len(cited.findall(t)) for _, t in hits), len(hits), len({s for s, _ in hits})) == (
        FLOW_MATCHES, FLOW_VALUES, FLOW_PROCESSES)
    assert not any(cited.search(str(o)) for _, p, o in texts(b15[0]) if p == FIELD["keyInputFlow"])


# The README's counts of what changes, outside "Still open", each as its sentence states it.
WHAT_CHANGES = [
    (r"220 matches, citing 278 batch numbers, change 147 values on 113 processes: 111 of the matches sit in scope "
     r"notes, 79 in editorial notes, 19 in provenances and 11 in key input flows\.", None),
    (r"^`removed-shorthands\.csv` records each of the 220 replaced passages,", None),
    (r"All 113 were on the approved list", None),
]


def test_the_readme_states_what_changes(shorthands):
    text = (HERE / "README.md").read_text(encoding="utf-8")
    for line, _ in WHAT_CHANGES:
        assert re.search(line, text, re.M), line
    assert "Daily reconciled positions (1.2's review batch 37)" in text
    # The table: each rule's matches, and its values where they differ, as the build has them.
    for rid, (count, values) in MATCHES.items():
        cell = f"| {rid} | {count} |" if count == values else f"| {rid} | {count}, in {values} values |"
        assert cell in text, rid
    fields = {}
    for row in shorthands:
        fields[row["field"]] = fields.get(row["field"], 0) + 1
    numbers = sum(len(row["batches"].split("/")) for row in shorthands)
    stated = re.search(r"(\d+) matches, citing (\d+) batch numbers, change (\d+) values on (\d+) processes: (\d+) of "
                       r"the matches sit in scope notes, (\d+) in editorial notes, (\d+) in provenances and (\d+) in "
                       r"key input flows", text, re.M).groups()
    assert tuple(map(int, stated)) == (len(shorthands), numbers, VALUES, CHANGED, fields["scopeNote"],
                                       fields["editorialNote"], fields["provenance"], fields["keyInputFlow"])
    assert fields["keyInputFlow"] == FLOW_MATCHES


def test_the_counts(b15, built):
    assert len(built[2] - b15[2]) == NEWLY_APPROVED
    rows = {r["new_iri"]: r for r in built[1] if r["new_iri"]}
    changed = {t[0] for t in set(b15[0]) ^ set(built[0])}
    local = {d.local_id(rows[str(s)]["baseline_iri"]) for s in changed}
    assert built[2] == b15[2] | local
    assert len(local & b15[2]) == ALREADY_APPROVED
    assert none_count(built[0]) == 19


STILL_OPEN = {  # the README's "Still open" counts: (pattern, case-insensitive) -> (marks, concepts)
    (r"\bbatch(?:es)? \d+", True): (804, 339),
    (r"\bStep \d+[a-z]?\b", False): (17, 17),
    (r"\bstep 7\b", False): (4, 2),
    (r"\bOption [A-Z0-9]\b", False): (29, 25),
}


STILL_OPEN_LINES = [  # each count as the README's "Still open" list states it
    r"^- 804 batch citations on 339 concepts, among",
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
              re.findall(r"^- ([\d,]+) [a-z ]+(?:\([^)]*\) )?on ([\d,]+)", section, re.M)]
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


def test_v5_does_not_change(b15, built):
    before, after = d.company_neutral(b15[0]), d.company_neutral(built[0])
    assert sorted(before) == sorted(after)
    assert len(after) == V5


def test_the_iris_do_not_change(b15, built):
    assert d.processes(b15[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556
    subjects = lambda g: {s for s in g.subjects() if isinstance(s, URIRef)}  # noqa: E731
    assert subjects(b15[0]) == subjects(built[0])


def test_no_map_row_changes(b15, built):
    assert b15[1] == built[1]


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
    row = next(line for line in register.splitlines() if line.startswith(f"| {b16.DECISION} |"))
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
        w = csv.DictWriter(fh, fieldnames=b16.COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


def raw():
    with b16.RULES.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.mark.parametrize("change, message", [
    ({"id": "rule 1"}, "an ID of its own"),
    ({"pattern": "b("}, "does not compile"),
    ({"pattern": r"single-lifecycle", "replacement": "x"}, "must match a short form"),
    ({"count": "0"}, "whole number of 1 or more"),
    ({"values": "2"}, "more values than"),
    ({"reason": " "}, "needs its reason"),
    ({"example_new": "ions failing the single-lifecycle test (batches 04/07/11/12/15/22 pattern); horizon continuous."},
     "the example gives"),
    ({"replacement": r"batches \1/\2/\3/\4/\5"}, "the example gives"),
    ({"flow_replacement": r"batches \1/\2/\3/\4/\5/\6"}, "in a key input flow"),
])
def test_a_broken_rule_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        b16.read_rules(write(tmp_path, [dict(raw()[0], **change)]))


def test_an_example_that_keeps_a_short_form_or_drops_a_number_is_refused(tmp_path):
    row = dict(raw()[4], replacement=r"B\1",
               example_new="the lease chain (contract B09, actualization B13, settlemen")
    with pytest.raises(ValueError, match="still carries a short form"):
        b16.read_rules(write(tmp_path, [row]))
    row = dict(raw()[4], replacement="a batch", example_new="the lease chain (contract a batch, actualization a batch, settlemen")
    with pytest.raises(ValueError, match="keep the old numbers"):
        b16.read_rules(write(tmp_path, [row]))


def test_two_rules_with_one_id_are_refused(tmp_path):
    with pytest.raises(ValueError, match="an ID of its own"):
        b16.read_rules(write(tmp_path, [raw()[0]] * 2))


@pytest.mark.parametrize("change, message", [
    ({"count": "2"}, "matches 1 times in 1 values, not 2 in 1"),
    ({"values": "2"}, "not 1 in 2"),
])
def test_a_rule_that_does_not_match_b15s_core_as_stated_is_refused(b15, rules, change, message):
    g, rows, _ = b15
    g = rdflib.Graph() + g
    with pytest.raises(ValueError, match=message):
        b16.apply(g, [dict(r) for r in rows], [dict(rules[0], **change)])


def test_a_rule_that_drops_a_number_is_refused(b15, rules):
    g, rows, _ = b15
    g = rdflib.Graph() + g
    bad = dict(rules[0], replacement="batches 04 and others")
    with pytest.raises(ValueError, match="changed the numbers or dates"):
        b16.apply(g, [dict(r) for r in rows], [bad])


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
                 "--shorthands-out": HERE / "removed-shorthands.csv"}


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
